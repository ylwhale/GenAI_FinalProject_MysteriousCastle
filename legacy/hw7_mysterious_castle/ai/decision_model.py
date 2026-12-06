"""HW 7 extra credit: SemIf conditional option scoring for player commands.

Runs the professor's pinned SemIf command-line tool through a separate virtual
    environment. It never executes model-generated commands or changes game state.
The scores are conditional option probabilities, NOT calibrated confidence.
"""

import json
import math
import os
import subprocess
import tempfile
import time
from pathlib import Path

from dotenv import load_dotenv

from game.rules import ACTION_LABELS, get_available_actions
from game.world import LOCATIONS

REJECT = "unsupported"
DEFAULT_REVISION = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"


def build_decision_request(game, command):
    """Return one SemIf JSONL row with only currently valid action options."""
    available = get_available_actions(game)
    if not available:
        raise ValueError("No actions are available after the game ends.")
    if not command or not command.strip():
        raise ValueError("Please enter a player instruction.")

    options = [
        {
            "id": action,
            "description": f"Player intends to: {ACTION_LABELS[action]}.",
        }
        for action in available
    ]
    options.append({
        "id": REJECT,
        "description": "Command is unclear or does not match any available action.",
    })

    location = LOCATIONS[game["location"]]["name"]
    game_context = (
        f"Adventure game: The Mysterious Castle. Current location: {location}. "
        f"Player HP: {game['health']}. Inventory: {', '.join(game['inventory']) or 'none'}. "
        f"Current player instruction: {command.strip()}"
    )
    return {
        "id": "castle-action-intent",
        "state": game_context,
        "question": (
            "Which allowed game action best represents the player's intended "
            "instruction? If none match, choose unsupported."
        ),
        "options": options,
    }


def interpret_decision_result(row, available_actions):
    """Strictly validate model output before accepting its selected option."""
    option_ids = row.get("option_ids")
    probabilities = row.get("probabilities")
    if not isinstance(option_ids, list) or not isinstance(probabilities, list):
        raise ValueError("SemIf output must contain option_ids and probabilities.")
    if not option_ids or len(option_ids) != len(probabilities):
        raise ValueError("Invalid SemIf option-score alignment.")

    expected = set(available_actions) | {REJECT}
    if set(option_ids) != expected or len(option_ids) != len(expected):
        raise ValueError("SemIf output did not match the permitted action list.")
    if not all(
        isinstance(v, (int, float)) and math.isfinite(v) and 0 <= v <= 1
        for v in probabilities
    ):
        raise ValueError("SemIf output contains invalid probabilities.")
    index = max(range(len(probabilities)), key=probabilities.__getitem__)
    chosen = option_ids[index]

    return {
        "action": None if chosen == REJECT else chosen,
        "decision_metadata": {
            "engine": "SemIf (local GGUF via llama.cpp)",
            "selected_option": chosen,
            "option_scores": dict(zip(option_ids, probabilities)),
            "note": "Conditional option scores; not calibrated confidence.",
        },
    }


def decide_player_action(game, command):
    """Call the local SemIf CLI and select one of the legal action IDs."""
    load_dotenv()
    executable = os.getenv("SEMIF_SCORE_EXECUTABLE", "semif-score")
    gguf_path = os.getenv("SEMIF_GGUF_PATH")
    if not gguf_path:
        raise RuntimeError("Set SEMIF_GGUF_PATH to the downloaded local GGUF file.")
    model_path = Path(gguf_path).expanduser().resolve()
    if not model_path.is_file():
        raise RuntimeError(f"SemIf model file was not found: {model_path}")

    request = build_decision_request(game, command)
    available = get_available_actions(game)
    with tempfile.TemporaryDirectory(prefix="castle_semif_") as temp_dir:
        directory = Path(temp_dir)
        input_path = directory / "input.jsonl"
        output_path = directory / "output.jsonl"
        input_path.write_text(json.dumps(request) + "\n", encoding="utf-8")

        args = [
            executable,
            "--mode", "direct",
            "--backend", "llamacpp",
            "--gguf", str(model_path),
            "--model", "Qwen/Qwen3.5-4B",
            "--revision", DEFAULT_REVISION,
            "--input", str(input_path),
            "--output", str(output_path),
        ]
        started = time.perf_counter()
        try:
            subprocess.run(
                args, check=True, capture_output=True, text=True, timeout=240,
            )
        except FileNotFoundError as e:
            raise RuntimeError(
                "semif-score executable not found; set SEMIF_SCORE_EXECUTABLE."
            ) from e
        except subprocess.CalledProcessError as e:
            raise RuntimeError(
                f"SemIf CLI failed: {(e.stderr or '')[-600:]}"
            ) from e
        except subprocess.TimeoutExpired as e:
            raise RuntimeError("SemIf CLI exceeded the 240-second limit.") from e

        rows = output_path.read_text(encoding="utf-8").splitlines()
        if len(rows) != 1:
            raise ValueError("SemIf CLI did not return exactly one decision row.")
        answer = json.loads(rows[0])
        result = interpret_decision_result(answer, available)
        result["decision_metadata"]["elapsed_seconds"] = round(
            time.perf_counter() - started, 3
        )
        return result
