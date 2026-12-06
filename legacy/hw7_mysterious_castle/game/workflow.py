
import logging
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from game.rules import validate_action, apply_action
from game.world import LOCATIONS

from ai.narration import generate_narration, generate_narration_via_router
from ai.decision_model import decide_player_action
from ai.image_generator import generate_scene_image


# --------------------------------------------------
# LangGraph shared state
# --------------------------------------------------

class TurnState(TypedDict, total=False):
    game: dict
    action: str
    command: str
    use_semif: bool
    decision_metadata: dict | None
    use_router: bool
    router_metadata: dict | None

    # Optional AI features
    use_ai_narration: bool
    generate_image: bool

    # Action processing
    valid: bool
    error: str
    event: str

    # Narration
    story: str
    narration_error: str | None

    # Image generation
    scene_description: str
    image_bytes: bytes | None
    image_error: str | None


# --------------------------------------------------
# Week 7: Optional decision model, BEFORE action validation.
# Action buttons supply an existing action ID and bypass the model.
# Free-text actions must be mapped by SemIf to a legal ID.
# --------------------------------------------------

def interpret_command_node(state: TurnState) -> dict:
    command = (state.get("command") or "").strip()
    if not command:
        return {"decision_metadata": None}

    if not state.get("use_semif", False):
        return {
            "action": "",
            "valid": False,
            "error": "Enable SemIf to interpret natural-language commands.",
        }
    try:
        decision = decide_player_action(state["game"], command)
        action = decision["action"]
        if action is None:
            return {
                "action": "",
                "valid": False,
                "error": "SemIf could not match your command to an available action.",
                "decision_metadata": decision["decision_metadata"],
            }
        return {
            "action": action,
            "decision_metadata": decision["decision_metadata"],
        }
    except Exception as exc:
        logging.exception("SemIf action interpretation failed")
        return {
            "action": "",
            "valid": False,
            "error": f"SemIf could not process this command: {exc}",
        }


def route_after_interpretation(state: TurnState) -> str:
    return "validate" if state.get("action") else END


# --------------------------------------------------
# Node 1: Validate the player's action
# --------------------------------------------------

def validate_turn(state: TurnState) -> dict:
    action = state["action"]
    game = state["game"]

    if not validate_action(game, action):
        return {
            "valid": False,
            "error": f"Invalid action: {action}",
        }

    return {
        "valid": True,
        "error": "",
    }


# --------------------------------------------------
# Node 2: Apply the existing Python game rules
# --------------------------------------------------

def apply_rules_node(state: TurnState) -> dict:
    updated_game, event = apply_action(
        state["game"],
        state["action"],
    )

    return {
        "game": updated_game,
        "event": event,
    }


# --------------------------------------------------
# Node 3: Generate story narration
# --------------------------------------------------

def narrate_node(state: TurnState) -> dict:
    event = state["event"]

    # Use scripted narration when AI is disabled.
    if not state.get("use_ai_narration", False):
        return {
            "story": event,
            "narration_error": None,
            "router_metadata": None,
        }

    # Generate AI narration when enabled.
    try:
        if state.get("use_router", False):
            story, metadata = generate_narration_via_router(
                state["game"], event,
            )
        else:
            story = generate_narration(state["game"], event)
            metadata = {"route": "baseline", "selected_model": "fixed OpenAI model"}

        return {
            "story": story,
            "narration_error": None,
            "router_metadata": metadata,
        }

    except Exception:
        logging.exception("AI narration failed")

        # Fall back to the original game event.
        return {
            "story": event,
            "router_metadata": None,
            "narration_error": (
                "AI narration failed. "
                "Showing the original game event."
            ),
        }


# --------------------------------------------------
# Node 4: Prepare the visual scene description
# --------------------------------------------------

def describe_scene_node(state: TurnState) -> dict:
    game = state["game"]

    location = LOCATIONS[game["location"]]

    description = (
        f"Location: {location['name']}\n"
        f"Environment: {location['visual_description']}\n"
        f"Current event: {state['event']}"
    )

    return {
        "scene_description": description,
    }


# --------------------------------------------------
# Node 5: Generate AI scene illustration
# --------------------------------------------------

def illustrate_node(state: TurnState) -> dict:
    """
    Generate an illustration using the current
    scene description and updated game state.

    Image generation failures must not interrupt
    the player's game progress.
    """

    try:
        image_bytes = generate_scene_image(
            state["scene_description"],
            state["game"],
        )

        return {
            "image_bytes": image_bytes,
            "image_error": None,
        }

    except Exception:
        logging.exception("Scene image generation failed")

        # Continue gameplay without a new image.
        return {
            "image_bytes": None,
            "image_error": (
                "Image generation failed. "
                "Gameplay will continue without a new image."
            ),
        }


# --------------------------------------------------
# Conditional routing after validation
# --------------------------------------------------

def route_after_validation(state: TurnState) -> str:
    if state["valid"]:
        return "apply_rules"

    return END


# --------------------------------------------------
# Conditional routing after scene description
# --------------------------------------------------

def route_after_scene(state: TurnState) -> str:
    if state.get("generate_image", False):
        return "illustrate"

    return END


# --------------------------------------------------
# Construct the LangGraph workflow
# --------------------------------------------------

builder = StateGraph(TurnState)

# Register graph nodes.
builder.add_node("interpret", interpret_command_node)
builder.add_node("validate", validate_turn)
builder.add_node("apply_rules", apply_rules_node)
builder.add_node("narrate", narrate_node)
builder.add_node("describe_scene", describe_scene_node)
builder.add_node("illustrate", illustrate_node)

# Week 7: interpret optional free text before validating a legal game action.
builder.add_edge(START, "interpret")
builder.add_conditional_edges(
    "interpret",
    route_after_interpretation,
    {"validate": "validate", END: END},
)

# Continue only if the action is valid.
builder.add_conditional_edges(
    "validate",
    route_after_validation,
    {
        "apply_rules": "apply_rules",
        END: END,
    },
)

# Process the action and generate narration.
builder.add_edge("apply_rules", "narrate")
builder.add_edge("narrate", "describe_scene")

# Generate an image only when enabled.
builder.add_conditional_edges(
    "describe_scene",
    route_after_scene,
    {
        "illustrate": "illustrate",
        END: END,
    },
)

# Finish after image generation.
builder.add_edge("illustrate", END)

# Compile the graph.
game_graph = builder.compile()
