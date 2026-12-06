
# The Mysterious Castle - Game State


def new_game():
    """
    Create a fresh game state for a new player.
    """

    return {
        # Player information
        "health": 100,
        "max_health": 100,
        "location": "castle_gate",

        # Items the player has collected
        "inventory": [],

        # Story and quest progress
        "knight_trust": False,
        "courtyard_searched": False,

        # Enemy information
        "shadow_hp": 60,

        # Game progress
        "turn": 0,
        "history": [],
        "ending": None
    }
