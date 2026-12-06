
# The Mysterious Castle - Game World

# Define all game locations
LOCATIONS = {
    "castle_gate": {
        "name": "Castle Gate",
        "description": (
            "An ancient castle entrance surrounded by "
            "thick fog. A mysterious knight guards "
            "the enormous stone gates."
        ),
        "visual_description": (
            "A medieval castle entrance at night, "
            "massive stone gates, burning torches, "
            "moonlight, thick fog, dark fantasy atmosphere."
        ),
        "characters": ["knight"]
    },

    "courtyard": {
        "name": "Courtyard",
        "description": (
            "An abandoned courtyard filled with "
            "overgrown plants and a broken fountain. "
            "Ancient treasures may be hidden here."
        ),
        "visual_description": (
            "An abandoned medieval castle courtyard, "
            "broken stone fountain, overgrown vines, "
            "crumbling walls, cinematic moonlight."
        ),
        "characters": []
    },

    "crypt": {
        "name": "Crypt",
        "description": (
            "A dark underground chamber where an "
            "ancient shadow creature waits among "
            "stone pillars and magical runes."
        ),
        "visual_description": (
            "A dark underground medieval crypt, "
            "stone pillars, glowing violet runes, "
            "ominous shadows, mysterious magical light."
        ),
        "characters": ["shadow"]
    }
}


# Define game characters
CHARACTERS = {
    "player": {
        "name": "Adventurer",
        "visual_description": (
            "A hooded adventurer wearing a dark "
            "green cloak, leather armor, and "
            "carrying a worn sword."
        )
    },

    "knight": {
        "name": "Castle Knight",
        "visual_description": (
            "A mysterious medieval guardian wearing "
            "silver armor and a weathered blue cloak."
        )
    },

    "shadow": {
        "name": "Shadow Creature",
        "visual_description": (
            "A tall shadow-like creature made of "
            "dark smoke, with glowing violet eyes "
            "and long clawed hands."
        )
    }
}


# Define collectible items
ITEMS = {
    "iron_key": {
        "name": "Iron Key",
        "description": "Opens the way into the courtyard."
    },

    "healing_potion": {
        "name": "Healing Potion",
        "description": "Restores up to 30 health points."
    },

    "magical_rune": {
        "name": "Magical Rune",
        "description": (
            "An ancient magical item that may help "
            "resolve the conflict with the shadow."
        )
    }
}
