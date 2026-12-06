
import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

from game.world import LOCATIONS, CHARACTERS


def _narration_messages(game, event):
    """
    Generate a fantasy story based on the current
    game state and the player's latest action.
    """

    # Retrieve the current location.
    location = LOCATIONS[game["location"]]

    # Identify NPCs physically present in this location.
    present_npcs = [
        CHARACTERS[character_id]["name"]
        for character_id in location["characters"]
    ]

    # Prepare a readable NPC list.
    present_npcs_text = (
        ", ".join(present_npcs)
        if present_npcs
        else "None"
    )

    # Get recent history, excluding the current event.
    previous_events = game["history"][-6:-1]

    # Prepare the context for the model.
    context = f"""
Current location:
{location["name"]}

Location description:
{location["description"]}

NPCs physically present in this location:
{present_npcs_text}

The player character is also present.

Confirmed game event:
{event}

Player health: {game["health"]}
Player inventory: {game["inventory"]}
Knight trust: {game["knight_trust"]}
Shadow health: {game["shadow_hp"]}
Game ending: {game["ending"]}

Previous events:
{previous_events}
"""

    # Generate the story.
    return [
        (
            "system",
            """
You are the narrator of a dark fantasy
adventure game called The Mysterious Castle.

Write an immersive fantasy scene of approximately
80 to 130 words.

Include natural NPC dialogue when appropriate.

The story must reflect the player's previous
decisions and the confirmed game event.

Character consistency rules:

1. Only NPCs listed as physically present in the
   current location may appear, speak, or act there.

2. Do not introduce characters from other locations
   unless a confirmed game event explicitly establishes
   that they have arrived or communicated.

3. Characters from previous locations may be mentioned
   as memories or past events, but they cannot suddenly
   appear or speak in the current scene.

4. Do not invent distant voices, magical communications,
   or character movements that have not been established
   by the game state.

5. Respect the current location, NPC presence, and all
   established character relationships.

6. If an NPC has been defeated, do not portray that NPC
   as still fighting or speaking unless the confirmed
   game event establishes otherwise.

Game state consistency rules:

1. Never change player health or inventory.

2. Never change the player's location.

3. Never change quest progress or the confirmed ending.

4. Do not invent items, rewards, or game events that
   have not occurred.

5. Respect the confirmed event provided by the game.

6. The confirmed game event takes priority over
   creative storytelling.

Return only the story narration.
"""
        ),
        ("human", context),
    ]



def generate_narration(game, event):
    """The unchanged Week 6 baseline, using OpenAI directly."""
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is missing.")

    model = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        temperature=0.7,
        max_tokens=350,
        timeout=40,
        max_retries=1,
    )
    response = model.invoke(_narration_messages(game, event))
    story = response.content
    if not isinstance(story, str) or not story.strip():
        raise RuntimeError("AI returned empty narration.")
    return story.strip()


def generate_narration_via_router(game, event):
    """Week 7: route this LangGraph narration call through OpenRouter Auto.

    Returns (story, metrics). The selected model is the real API response model.
    """
    import time
    from openai import OpenAI

    load_dotenv()
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is missing.")

    tier = os.getenv("OPENROUTER_COST_TIER", "default").strip().lower()
    if tier not in {"default", "low", "medium", "high"}:
        raise ValueError(
            "OPENROUTER_COST_TIER must be default, low, medium, or high."
        )

    # LangChain accepts "human" as a role, but OpenRouter's Chat Completions
    # API requires the equivalent role name "user".
    messages = [
        {"role": "user" if role == "human" else role, "content": content}
        for role, content in _narration_messages(game, event)
    ]
    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
        timeout=60,
        max_retries=1,
    )

    started = time.perf_counter()
    # Default deliberately matches the exact simple request verified working
    # with the professor's key. A forced cost tier is optional, not required
    # for model routing (and high is restricted for this key).
    request_options = {}
    if tier != "default":
        request_options["extra_body"] = {
            "plugins": [{"id": "auto-router", "cost_tier": tier}]
        }

    result = client.chat.completions.create(
        model="openrouter/auto",
        messages=messages,
        max_tokens=350,
        **request_options,
    )
    elapsed = time.perf_counter() - started
    story = (result.choices[0].message.content or "").strip()
    if not story:
        raise RuntimeError("OpenRouter returned empty narration.")

    result_dict = result.model_dump()
    usage = result_dict.get("usage") or {}
    metrics = {
        "route": "openrouter/auto",
        "selected_model": result.model,
        "cost_tier": tier,
        "elapsed_seconds": round(elapsed, 3),
        "total_tokens": usage.get("total_tokens"),
        "cost_usd": usage.get("cost"),
    }
    return story, metrics
