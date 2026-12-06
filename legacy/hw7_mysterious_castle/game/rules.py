
from copy import deepcopy


ACTION_LABELS = {
    "talk_knight": "Talk to the Knight",
    "steal_key": "Steal the Key",
    "enter_courtyard": "Enter Courtyard",
    "search_courtyard": "Search Courtyard",
    "drink_potion": "Drink Healing Potion",
    "enter_crypt": "Enter Crypt",
    "return_gate": "Return to Castle Gate",
    "fight_shadow": "Fight the Shadow",
    "negotiate_shadow": "Negotiate with Shadow",
    "retreat": "Retreat"
}


def get_available_actions(state):
    if state["ending"] is not None:
        return []

    location = state["location"]
    inventory = state["inventory"]

    if location == "castle_gate":
        actions = []

        if "iron_key" not in inventory:
            actions.extend(["talk_knight", "steal_key"])
        else:
            actions.append("enter_courtyard")

        return actions

    if location == "courtyard":
        actions = []

        if not state["courtyard_searched"]:
            actions.append("search_courtyard")

        if (
            "healing_potion" in inventory
            and state["health"] < state["max_health"]
        ):
            actions.append("drink_potion")

        actions.extend(["enter_crypt", "return_gate"])
        return actions

    if location == "crypt":
        return ["fight_shadow", "negotiate_shadow", "retreat"]

    raise ValueError("Unknown location")


def validate_action(state, action):
    return action in get_available_actions(state)


def check_ending(state):
    if state["health"] <= 0:
        return "defeat"

    if state["ending"] == "peaceful_victory":
        return "peaceful_victory"

    if state["shadow_hp"] <= 0:
        return "combat_victory"

    return None


def apply_action(state, action):
    if not validate_action(state, action):
        raise ValueError(f"Invalid action: {action}")

    updated = deepcopy(state)

    if action == "talk_knight":
        updated["knight_trust"] = True
        updated["inventory"].append("iron_key")

        event = (
            "The knight trusts you and gives you "
            "an iron key."
        )

    elif action == "steal_key":
        updated["inventory"].append("iron_key")
        updated["health"] = max(0, updated["health"] - 10)

        event = (
            "You steal the iron key, but the knight "
            "wounds you. You lose 10 HP."
        )

    elif action == "enter_courtyard":
        updated["location"] = "courtyard"
        event = "You enter the abandoned courtyard."

    elif action == "search_courtyard":
        updated["courtyard_searched"] = True
        updated["inventory"].extend([
            "healing_potion",
            "magical_rune"
        ])

        event = (
            "You search the courtyard and find "
            "a healing potion and a magical rune."
        )

    elif action == "drink_potion":
        updated["inventory"].remove("healing_potion")

        updated["health"] = min(
            updated["max_health"],
            updated["health"] + 30
        )

        event = "You drink a healing potion."

    elif action == "enter_crypt":
        updated["location"] = "crypt"
        event = "You enter the dark underground crypt."

    elif action == "return_gate":
        updated["location"] = "castle_gate"
        event = "You return to the castle gate."

    elif action == "retreat":
        updated["location"] = "courtyard"
        event = "You retreat from the crypt."

    elif action == "fight_shadow":
        updated["shadow_hp"] = max(
            0,
            updated["shadow_hp"] - 20
        )

        if updated["shadow_hp"] > 0:
            updated["health"] = max(
                0,
                updated["health"] - 15
            )

            event = (
                "You deal 20 damage to the shadow. "
                "It strikes back, dealing 15 damage."
            )
        else:
            event = (
                "You deliver the final blow "
                "and defeat the shadow creature."
            )

    elif action == "negotiate_shadow":
        has_rune = "magical_rune" in updated["inventory"]

        if updated["knight_trust"] and has_rune:
            updated["inventory"].remove("magical_rune")
            updated["ending"] = "peaceful_victory"

            event = (
                "The magical rune glows. "
                "The shadow accepts your offer of peace."
            )
        else:
            updated["health"] = max(
                0,
                updated["health"] - 15
            )

            event = (
                "The shadow rejects your offer "
                "and attacks you for 15 damage."
            )

    updated["ending"] = check_ending(updated)

    updated["turn"] += 1
    updated["history"].append(event)

    return updated, event

