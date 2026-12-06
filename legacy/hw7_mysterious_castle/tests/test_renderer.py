
from io import BytesIO

from PIL import Image

from game.state import new_game
from ui.renderer import render_game_screen


def test_renderer_without_scene():
    game = new_game()

    result = render_game_screen(game)

    image = Image.open(BytesIO(result))

    assert image.format == "PNG"
    assert image.size == (1536, 864)


def test_renderer_with_scene():
    game = new_game()

    game["location"] = "crypt"
    game["health"] = 85
    game["shadow_hp"] = 40
    game["inventory"] = ["iron_key"]

    # Make a fake background without using AI.
    background = Image.new(
        "RGB",
        (800, 450),
        (30, 60, 90),
    )

    buffer = BytesIO()
    background.save(buffer, format="PNG")

    result = render_game_screen(
        game,
        buffer.getvalue(),
    )

    image = Image.open(BytesIO(result))

    assert image.format == "PNG"
    assert image.size == (1536, 864)
