
import os
import sys
import base64
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI


# Project root directory.
ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT / ".env")


# Shared visual style for all game artwork.
ART_STYLE = """
Dark fantasy role-playing game concept art.
Detailed, painterly digital illustration.
Cinematic lighting and atmospheric shadows.
Consistent medieval fantasy art direction.
No text, labels, watermarks, or interface elements.
"""


# Assets we want to generate.
ASSETS = {
    "player": {
        "folder": "characters",
        "background": "opaque",
        "prompt": (
            "Portrait of a hooded fantasy adventurer "
            "wearing a dark green cloak, leather armor, "
            "and carrying a worn sword."
        ),
    },
    "knight": {
        "folder": "characters",
        "background": "opaque",
        "prompt": (
            "Portrait of a mysterious medieval guardian "
            "wearing silver armor and a weathered blue cloak."
        ),
    },
    "shadow": {
        "folder": "characters",
        "background": "opaque",
        "prompt": (
            "Portrait of a tall creature made of dark smoke "
            "with glowing violet eyes and long claws."
        ),
    },
    "iron_key": {
        "folder": "items",
        "background": "transparent",
        "prompt": (
            "A single ornate medieval iron key. "
            "Centered fantasy game inventory icon. "
            "Isolated object, no scenery."
        ),
    },
    "healing_potion": {
        "folder": "items",
        "background": "transparent",
        "prompt": (
            "A single glass bottle filled with glowing red "
            "healing liquid. Fantasy RPG inventory icon. "
            "Centered, isolated, no scenery."
        ),
    },
    "magical_rune": {
        "folder": "items",
        "background": "transparent",
        "prompt": (
            "A single ancient violet magical rune crystal. "
            "Fantasy RPG inventory icon. "
            "Centered, isolated, no scenery."
        ),
    },
}


def generate_asset(asset_name):
    if asset_name not in ASSETS:
        raise ValueError(
            f"Unknown asset: {asset_name}. "
            f"Choose from: {', '.join(ASSETS)}"
        )

    asset = ASSETS[asset_name]

    output_dir = ROOT / "assets" / asset["folder"]
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"{asset_name}.png"

    # Avoid accidentally paying for duplicate images.
    if output_path.exists():
        print(f"Already exists: {output_path}")
        return

    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is missing.")

    client = OpenAI()

    prompt = f"{ART_STYLE}\n\n{asset['prompt']}"

    print(f"Generating {asset_name}...")

    response = client.images.generate(
        model=os.getenv(
            "OPENAI_IMAGE_MODEL",
            "gpt-image-2.5-flare",
        ),
        prompt=prompt,
        size="1024x1024",
        quality=os.getenv(
            "OPENAI_IMAGE_QUALITY",
            "high",
        ),
        background=asset["background"],
        output_format="png",
    )

    if not response.data or not response.data[0].b64_json:
        raise RuntimeError("Image API returned no image data.")

    image_bytes = base64.b64decode(
        response.data[0].b64_json
    )

    output_path.write_bytes(image_bytes)

    print(f"Saved: {output_path}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m ai.asset_generator ASSET_NAME")
        print("Available assets:", ", ".join(ASSETS))
        sys.exit(1)

    generate_asset(sys.argv[1])
