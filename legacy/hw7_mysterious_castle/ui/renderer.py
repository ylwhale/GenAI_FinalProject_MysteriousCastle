
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from game.world import LOCATIONS, CHARACTERS, ITEMS


ROOT = Path(__file__).resolve().parents[1]

WIDTH = 1536
HEIGHT = 864


# --------------------------------------------------
# Load a readable font
# --------------------------------------------------

def load_font(size, bold=False):
    name = "Arial Bold.ttf" if bold else "Arial.ttf"

    candidates = [
        Path("/System/Library/Fonts/Supplemental") / name,
        Path("/Library/Fonts") / name,
        Path("/usr/share/fonts/truetype/dejavu") / (
            "DejaVuSans-Bold.ttf"
            if bold
            else "DejaVuSans.ttf"
        ),
    ]

    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)

    return ImageFont.load_default()


# --------------------------------------------------
# Draw a health bar
# --------------------------------------------------

def draw_health_bar(draw, box, value, maximum, color):
    x0, y0, x1, y1 = box

    draw.rounded_rectangle(
        box,
        radius=10,
        fill=(48, 62, 78, 255),
    )

    fraction = (
        max(0.0, min(1.0, value / maximum))
        if maximum > 0
        else 0
    )

    filled = int((x1 - x0) * fraction)

    if filled:
        draw.rounded_rectangle(
            (x0, y0, x0 + filled, y1),
            radius=min(10, filled // 2),
            fill=color,
        )


# --------------------------------------------------
# Draw a reusable character portrait
# --------------------------------------------------

def draw_portrait(canvas, character_id, x, y, size):
    path = (
        ROOT
        / "assets"
        / "characters"
        / f"{character_id}.png"
    )

    if not path.exists():
        draw = ImageDraw.Draw(canvas)
        draw.rounded_rectangle(
            (x, y, x + size, y + size),
            radius=16,
            fill=(56, 72, 90, 255),
        )
        return

    with Image.open(path) as source:
        portrait = ImageOps.fit(
            source.convert("RGBA"),
            (size, size),
            method=Image.Resampling.LANCZOS,
        )

    mask = Image.new("L", (size, size), 0)

    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size - 1, size - 1),
        radius=16,
        fill=255,
    )

    canvas.paste(portrait, (x, y), mask)

    ImageDraw.Draw(canvas).rounded_rectangle(
        (x, y, x + size, y + size),
        radius=16,
        outline=(150, 174, 194, 255),
        width=2,
    )


# --------------------------------------------------
# Draw one inventory slot
# --------------------------------------------------

def draw_item(canvas, item_id, x, y, owned):
    draw = ImageDraw.Draw(canvas)

    draw.rounded_rectangle(
        (x, y, x + 88, y + 88),
        radius=12,
        fill=(
            (43, 58, 74, 255)
            if owned
            else (27, 39, 53, 255)
        ),
        outline=(
            (121, 146, 168, 255)
            if owned
            else (60, 76, 91, 255)
        ),
        width=2,
    )

    if not owned:
        return

    path = (
        ROOT
        / "assets"
        / "items"
        / f"{item_id}.png"
    )

    if path.exists():
        with Image.open(path) as source:
            icon = source.convert("RGBA")

        icon.thumbnail(
            (76, 76),
            Image.Resampling.LANCZOS,
        )

        canvas.alpha_composite(
            icon,
            (
                x + (88 - icon.width) // 2,
                y + (88 - icon.height) // 2,
            ),
        )


# --------------------------------------------------
# Compose the complete game screen
# --------------------------------------------------

def render_game_screen(game, scene_image_bytes=None):
    """
    Combine scene artwork, player information,
    inventory, and character portraits.

    Returns PNG bytes for Streamlit.

    This function does not modify the game state
    or call the image-generation API.
    """

    location = LOCATIONS[game["location"]]

    # ----------------------------------------------
    # Prepare the background
    # ----------------------------------------------

    if scene_image_bytes is not None:

        with Image.open(
            BytesIO(scene_image_bytes)
        ) as source:

            canvas = ImageOps.fit(
                source.convert("RGBA"),
                (WIDTH, HEIGHT),
                method=Image.Resampling.LANCZOS,
            )

    else:

        canvas = Image.new(
            "RGBA",
            (WIDTH, HEIGHT),
            (18, 30, 45, 255),
        )

        draw = ImageDraw.Draw(canvas)

        draw.text(
            (54, 300),
            "Your scene illustration will appear here",
            font=load_font(36, True),
            fill=(175, 192, 206, 255),
        )

    # ----------------------------------------------
    # Draw translucent interface panels
    # ----------------------------------------------

    overlay = Image.new(
        "RGBA",
        (WIDTH, HEIGHT),
        (0, 0, 0, 0),
    )

    draw = ImageDraw.Draw(overlay)

    # Location title panel.
    draw.rounded_rectangle(
        (24, 24, 705, 110),
        radius=18,
        fill=(6, 17, 30, 220),
    )

    # Turn counter panel.
    draw.rounded_rectangle(
        (1290, 24, 1512, 110),
        radius=18,
        fill=(6, 17, 30, 220),
    )

    # Bottom game information panel.
    draw.rounded_rectangle(
        (24, 620, 1512, 842),
        radius=22,
        fill=(6, 17, 30, 234),
        outline=(125, 148, 170, 150),
        width=2,
    )

    # Section dividers.
    draw.line(
        (612, 650, 612, 814),
        fill=(122, 146, 168, 135),
        width=2,
    )

    draw.line(
        (1084, 650, 1084, 814),
        fill=(122, 146, 168, 135),
        width=2,
    )

    canvas = Image.alpha_composite(
        canvas,
        overlay,
    )

    draw = ImageDraw.Draw(canvas)

    # ----------------------------------------------
    # Draw location and turn
    # ----------------------------------------------

    draw.text(
        (50, 42),
        location["name"].upper(),
        font=load_font(42, True),
        fill=(241, 247, 251, 255),
    )

    draw.text(
        (1318, 49),
        f"TURN {game['turn']}",
        font=load_font(30, True),
        fill=(241, 247, 251, 255),
    )

    # ----------------------------------------------
    # Player information
    # ----------------------------------------------

    draw_portrait(
        canvas,
        "player",
        48,
        660,
        140,
    )

    draw.text(
        (210, 656),
        "ADVENTURER",
        font=load_font(28, True),
        fill=(240, 245, 250, 255),
    )

    draw.text(
        (210, 714),
        f"Health  {game['health']} / {game['max_health']}",
        font=load_font(24),
        fill=(226, 234, 243, 255),
    )

    draw_health_bar(
        draw,
        (210, 767, 579, 789),
        game["health"],
        game["max_health"],
        (201, 86, 96, 255),
    )

    # ----------------------------------------------
    # Inventory icons
    # ----------------------------------------------

    draw.text(
        (648, 655),
        "INVENTORY",
        font=load_font(28, True),
        fill=(240, 245, 250, 255),
    )

    item_slots = [
        "iron_key",
        "healing_potion",
        "magical_rune",
    ]

    for index, item_id in enumerate(item_slots):

        x = 644 + index * 136

        owned = item_id in game["inventory"]

        draw_item(
            canvas,
            item_id,
            x,
            702,
            owned,
        )

        label = (
            ITEMS[item_id]["name"]
            if owned
            else "Empty"
        )

        label_font = load_font(17)

        bounds = draw.textbbox(
            (0, 0),
            label,
            font=label_font,
        )

        text_width = bounds[2] - bounds[0]

        draw.text(
            (x + (88 - text_width) // 2, 800),
            label,
            font=label_font,
            fill=(210, 225, 237, 255),
        )

    # ----------------------------------------------
    # Current NPC information
    # ----------------------------------------------

    npc_list = location.get("characters", [])

    npc_id = npc_list[0] if npc_list else None

    # A defeated shadow must not appear as alive.
    if (
        npc_id == "shadow"
        and game.get("ending") == "combat_victory"
    ):
        npc_id = None

    if npc_id in ("knight", "shadow"):

        draw_portrait(
            canvas,
            npc_id,
            1108,
            679,
            116,
        )

        draw.text(
            (1241, 682),
            CHARACTERS[npc_id]["name"],
            font=load_font(23, True),
            fill=(240, 245, 250, 255),
        )

        if npc_id == "shadow":

            shadow_hp = max(
                0,
                game["shadow_hp"],
            )

            draw.text(
                (1241, 721),
                f"HP {shadow_hp} / 60",
                font=load_font(23),
                fill=(220, 231, 242, 255),
            )

            draw_health_bar(
                draw,
                (1241, 765, 1477, 785),
                shadow_hp,
                60,
                (156, 92, 205, 255),
            )

        else:

            relationship = (
                "Trusted ally"
                if game["knight_trust"]
                else "Castle guardian"
            )

            draw.text(
                (1241, 732),
                relationship,
                font=load_font(22),
                fill=(220, 231, 242, 255),
            )

    else:

        draw.text(
            (1118, 698),
            "NO NPC PRESENT",
            font=load_font(25, True),
            fill=(233, 240, 247, 255),
        )

        draw.text(
            (1118, 749),
            location["name"],
            font=load_font(22),
            fill=(193, 211, 226, 255),
        )

    # ----------------------------------------------
    # Export the final PNG
    # ----------------------------------------------

    output = BytesIO()

    canvas.convert("RGB").save(
        output,
        format="PNG",
    )

    return output.getvalue()
