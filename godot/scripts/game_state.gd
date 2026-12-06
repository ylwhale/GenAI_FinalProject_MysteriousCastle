extends RefCounted
## Single authority for gameplay facts. An LLM cannot mutate this object.

const SAVE_FILE: String = "user://mysterious_castle_save.json"

var inventory: Array[String] = []
var flags: Dictionary = {"met_knight": false, "crypt_open": false, "shadow_defeated": false}
var quest_stage: String = "talk_to_knight"


func meet_knight() -> bool:
    if bool(flags.get("met_knight", false)):
        return false
    flags["met_knight"] = true
    grant_item("iron_key")
    quest_stage = "investigate_crypt"
    return true


func unlock_crypt() -> bool:
    if bool(flags.get("crypt_open", false)) or not has_item("iron_key"):
        return false
    flags["crypt_open"] = true
    quest_stage = "explore_crypt"
    return true


func collect_rune() -> bool:
    if not bool(flags.get("crypt_open", false)) or has_item("magical_rune"):
        return false
    grant_item("magical_rune")
    quest_stage = "rune_found"
    return true


func grant_item(item_id: String) -> void:
    if item_id not in inventory:
        inventory.append(item_id)


func has_item(item_id: String) -> bool:
    return item_id in inventory


func to_dictionary() -> Dictionary:
    return {
        "inventory": inventory.duplicate(),
        "flags": flags.duplicate(true),
        "quest_stage": quest_stage
    }


func save_game(player_position: Vector3) -> bool:
    var file := FileAccess.open(SAVE_FILE, FileAccess.WRITE)
    if file == null:
        return false
    var data := to_dictionary()
    data["player_position"] = [player_position.x, player_position.y, player_position.z]
    file.store_string(JSON.stringify(data, "  "))
    return true


func load_game() -> Dictionary:
    if not FileAccess.file_exists(SAVE_FILE):
        return {}
    var file := FileAccess.open(SAVE_FILE, FileAccess.READ)
    if file == null:
        return {}
    var raw: Variant = JSON.parse_string(file.get_as_text())
    if not raw is Dictionary:
        return {}
    if not (raw.get("inventory", []) is Array) or not (raw.get("flags", {}) is Dictionary):
        return {}

    inventory.clear()
    for entry in raw["inventory"]:
        if entry is String and entry.length() < 100:
            grant_item(entry)
    flags = raw["flags"].duplicate(true)
    quest_stage = str(raw.get("quest_stage", "talk_to_knight"))
    return raw
