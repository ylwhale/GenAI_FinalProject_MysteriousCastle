
import os
import base64
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from game.world import LOCATIONS, CHARACTERS


ROOT = Path(__file__).resolve().parents[1]


ART_STYLE = """
Cinematic dark fantasy adventure game concept art.
Detailed medieval architecture and environments.
Painterly digital illustration, realistic proportions.
Dramatic lighting, atmospheric fog, magical effects.
Consistent character appearances across scenes.
Wide 16:9 landscape composition.

Do not include text, subtitles, buttons, inventory,
health bars, frames, or user interface elements.
"""


def generate_scene_image(scene_description, game):
    """
    Generate an illustration for the current game scene.

    The game state is used as visual context only.
    This function does not modify gameplay values.
    """

    load_dotenv(ROOT / ".env")

    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is missing.")

    location = LOCATIONS[game["location"]]

    player = CHARACTERS["player"]["visual_description"]

    present_characters = [
        CHARACTERS[character_id]["visual_description"]
        for character_id in location["characters"]
    ]

    characters_text = (
        "\n".join(present_characters)
        if present_characters
        else "No NPCs are present."
    )

    prompt = f"""
Create one cinematic illustration for a fantasy game.

ART STYLE:
{ART_STYLE}

CURRENT LOCATION:
{location["name"]}

ENVIRONMENT:
{location["visual_description"]}

PLAYER:
{player}

NPCs PRESENT IN THIS LOCATION:
{characters_text}

CONFIRMED SCENE:
{scene_description}

GAME ENDING:
{game["ending"]}

IMPORTANT:
Illustrate the confirmed scene and its current action.

Show only characters established in this location.
Do not introduce characters from other locations.

Respect the confirmed event and game outcome.
If a character was defeated, portray that outcome.

Keep the lower portion of the illustration suitable
for adding an inventory and player status overlay.
"""

    client = OpenAI()

    response = client.images.generate(
        model=os.getenv(
            "OPENAI_IMAGE_MODEL",
            "gpt-image-2.5-flare",
        ),
        prompt=prompt,
        size="1536x864",
        quality=os.getenv(
            "OPENAI_IMAGE_QUALITY",
            "high",
        ),
        background="opaque",
        output_format="png",
    )

    if not response.data or not response.data[0].b64_json:
        raise RuntimeError("Image API returned no image.")

    return base64.b64decode(
        response.data[0].b64_json
    )
