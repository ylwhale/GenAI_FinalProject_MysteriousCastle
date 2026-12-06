"""Deterministic game rules: the only code allowed to change GameState.

Every action has a precondition (`_pre_*`, returns a rejection reason or None)
and an effect (`_do_*`, mutates a *copy* of the state). `Engine.apply` runs
both, then checks the state invariants and the transition invariants; if any
fails, the copy is discarded (rollback) and the action is reported as
rejected. This is the runtime counterpart of verification/GameRules.dfy.

Combat, potion, key and peace rules are inherited unchanged from HW7
`game/rules.py`: talk -> key + trust; steal -> key, -10 HP; potion +30 capped;
attack deals 20, shadow strikes back 15 while alive; negotiation succeeds only
with knight trust and the rune (rune consumed), otherwise -15 HP.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field

from .state import (
    ALL_FLAGS, ENDINGS, HISTORY_LIMIT, MAX_HEALTH, MEMORY_LIMIT, PROGRESS_FLAGS,
    SHADOW_MAX_HP, GameState,
)
from .world import World, load_world

POTION_HEAL = 30
STEAL_DAMAGE = 10
PLAYER_ATTACK = 20
SHADOW_ATTACK = 15
FAILED_PEACE_DAMAGE = 15

# Actions that only an NPC policy (dialogue) may propose, with the NPC that owns them.
NPC_ACTIONS: dict[str, str] = {
    "give_iron_key": "aldric",
    "steal_key": "aldric",
    "forgive_player": "aldric",
    "offend_aldric": "aldric",
    "reveal_fountain_hint": "tomas",
    "reveal_brazier_order": "elowen",
    "negotiate_shadow": "shadow",
    "fight_shadow": "shadow",
}
# Actions the player can trigger directly through world interaction.
WORLD_ACTIONS: frozenset[str] = frozenset({
    "talk_to", "enter_area", "open_door", "search_fountain", "open_chest", "read_book",
    "light_brazier", "take_rune", "drink_potion", "fight_shadow",
})
ALL_ACTIONS: frozenset[str] = frozenset(NPC_ACTIONS) | WORLD_ACTIONS


@dataclass
class Outcome:
    ok: bool
    action: str
    args: dict = field(default_factory=dict)
    reason: str = ""            # machine-readable rejection code
    message: str = ""           # player-facing text
    effects: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"ok": self.ok, "action": self.action, "args": self.args,
                "reason": self.reason, "message": self.message, "effects": self.effects}


class Rejected(Exception):
    def __init__(self, reason: str, message: str):
        super().__init__(message)
        self.reason = reason
        self.message = message


# ============================================================== invariants
def check_invariants(s: GameState, world: World) -> list[str]:
    """Return the list of violated state invariants (empty == valid)."""
    v: list[str] = []
    f = s.flag
    if not 0 <= s.health <= s.max_health or s.max_health != MAX_HEALTH:
        v.append("health_bounds")
    if not 0 <= s.shadow_hp <= SHADOW_MAX_HP:
        v.append("shadow_hp_bounds")
    if len(set(s.inventory)) != len(s.inventory):
        v.append("inventory_unique")
    if any(i not in world.items for i in s.inventory):
        v.append("inventory_registered")
    if s.location not in world.locations:
        v.append("location_valid")
    if set(s.flags) != set(ALL_FLAGS):
        v.append("flags_known")
    # Reachability: you can only stand where the doors allow.
    if s.location == "courtyard" and not f("gate_open"):
        v.append("courtyard_requires_gate")
    if s.location == "library" and not f("library_open"):
        v.append("library_requires_door")
    if s.location == "crypt" and not f("crypt_open"):
        v.append("crypt_requires_seal")
    # Doors open only with their key (keys are never removed once obtained).
    if f("gate_open") and not s.has("iron_key"):
        v.append("gate_needs_iron_key")
    if f("library_open") and not s.has("brass_key"):
        v.append("library_needs_brass_key")
    if f("crypt_open") and not f("rune_taken"):
        v.append("crypt_needs_rune")
    # Items only come from their single source.
    if s.has("iron_key") and not (f("knight_trust") or f("key_stolen")):
        v.append("iron_key_source")
    if s.has("brass_key") and not f("fountain_searched"):
        v.append("brass_key_source")
    if s.has("healing_potion") and not f("chest_opened"):
        v.append("potion_source")
    if s.has("magical_rune") and not f("rune_taken"):
        v.append("rune_source")
    if f("rune_taken") and not f("reliquary_open"):
        v.append("rune_needs_reliquary")
    # Puzzle: lit braziers always form a prefix of the solution.
    sol = world.brazier_solution
    if s.braziers_lit != sol[: len(s.braziers_lit)]:
        v.append("braziers_prefix")
    if f("reliquary_open") and s.braziers_lit != sol:
        v.append("reliquary_needs_solution")
    # Endings only under their conditions.
    if s.ending is not None and s.ending not in ENDINGS:
        v.append("ending_known")
    if s.ending == "peaceful_victory" and not (f("knight_trust") and f("rune_taken") and not s.has("magical_rune")):
        v.append("peaceful_conditions")
    if s.ending == "combat_victory" and s.shadow_hp != 0:
        v.append("combat_conditions")
    if s.ending == "defeat" and s.health != 0:
        v.append("defeat_conditions")
    if s.health == 0 and s.ending != "defeat":
        v.append("zero_health_is_defeat")
    if s.shadow_hp == 0 and s.ending not in ("combat_victory",):
        v.append("dead_shadow_is_combat_victory")
    return v


def check_transition(before: GameState, after: GameState) -> list[str]:
    """Invariants that relate two consecutive states."""
    v: list[str] = []
    for name in PROGRESS_FLAGS:
        if before.flag(name) and not after.flag(name):
            v.append(f"monotonic:{name}")
    if before.ending is not None:
        v.append("no_actions_after_ending")
    if after.turn != before.turn + 1:
        v.append("turn_increment")
    if after.shadow_hp > before.shadow_hp:
        v.append("shadow_never_heals")
    gained = set(after.inventory) - set(before.inventory)
    reward_flag = {"iron_key": None, "brass_key": "fountain_searched", "healing_potion": "chest_opened", "magical_rune": "rune_taken"}
    for item in gained:
        flag = reward_flag.get(item)
        if flag and before.flag(flag):
            v.append(f"duplicate_reward:{item}")
        if item == "iron_key" and (before.flag("knight_trust") or before.flag("key_stolen")):
            v.append("duplicate_reward:iron_key")
    return v


# ============================================================== quest view
STAGES = [
    ("speak_with_knight", "Speak with Sir Aldric at the Castle Gate"),
    ("open_gate", "Open the courtyard portcullis with the iron key"),
    ("find_library_key", "Find a way into the Great Library"),
    ("solve_braziers", "Light the library braziers in the right order"),
    ("take_rune", "Take the Rune of Dawn from the reliquary"),
    ("open_crypt", "Open the crypt seal with the Rune of Dawn"),
    ("confront_shadow", "Face the Shadow in the crypt"),
    ("ended", "The tale is over"),
]


def quest_stage(s: GameState) -> str:
    f = s.flag
    if s.ending:
        return "ended"
    if not s.has("iron_key"):
        return "speak_with_knight"
    if not f("gate_open"):
        return "open_gate"
    if not f("library_open"):
        return "find_library_key"
    if not f("reliquary_open"):
        return "solve_braziers"
    if not f("rune_taken"):
        return "take_rune"
    if not f("crypt_open"):
        return "open_crypt"
    return "confront_shadow"


def stage_index(stage: str) -> int:
    return [k for k, _ in STAGES].index(stage)


def objective(s: GameState) -> str:
    stage = quest_stage(s)
    text = dict(STAGES)[stage]
    f = s.flag
    if stage == "speak_with_knight" and f("aldric_offended"):
        text += " (he is offended - an apology may help)"
    if stage == "find_library_key" and not f("tomas_hint") and not f("fountain_searched"):
        text += " - perhaps the groundskeeper knows something"
    if stage == "find_library_key" and (f("tomas_hint") or f("fountain_searched")) and not s.has("brass_key"):
        text += " - search the broken fountain"
    if stage == "solve_braziers" and not f("knows_brazier_order"):
        text += " - ask Elowen or read the library books"
    if stage == "confront_shadow" and not f("knight_trust"):
        text += " - without Sir Aldric's trust, peace may fail"
    return text


# ============================================================== engine
class Engine:
    """Owns one GameState. All mutation goes through `apply` under a lock."""

    def __init__(self, world: World | None = None, state: GameState | None = None):
        self.world = world or load_world()
        self.state = state or GameState()
        self.lock = threading.RLock()

    # ------------------------------------------------------------- public
    def new_game(self, player_name: str | None = None) -> GameState:
        """Start over. `player_name` must already be sanitised (names.sanitize_player_name); None keeps the default."""
        with self.lock:
            self.state = GameState() if player_name is None else GameState(player_name=player_name)
            return self.state

    def replace_state(self, new_state: GameState) -> None:
        violations = check_invariants(new_state, self.world)
        if violations:
            raise ValueError(f"state violates invariants: {violations}")
        with self.lock:
            self.state = new_state

    def check(self, action: str, args: dict | None = None, state: GameState | None = None) -> Outcome:
        """Precondition check only (no mutation)."""
        args = dict(args or {})
        s = state or self.state
        try:
            self._precondition(s, action, args)
        except Rejected as r:
            return Outcome(False, action, args, r.reason, r.message)
        return Outcome(True, action, args)

    def apply(self, action: str, args: dict | None = None, *, actor: str = "player") -> Outcome:
        """Validate and atomically apply one action; returns the outcome.

        `actor` is "player" for world interactions, or an NPC id for actions
        proposed by the dialogue workflow. NPC-owned actions are rejected for
        any other actor (action allowlist per NPC).
        """
        args = dict(args or {})
        with self.lock:
            before = self.state
            try:
                if action not in ALL_ACTIONS:
                    raise Rejected("unknown_action", "That is not something you can do.")
                owner = NPC_ACTIONS.get(action)
                if actor == "player" and action not in WORLD_ACTIONS:
                    raise Rejected("not_player_action", "That cannot be done directly.")
                if actor != "player" and owner != actor:
                    raise Rejected("not_allowed_for_actor", f"{actor} cannot perform {action}.")
                self._precondition(before, action, args)
                after = before.clone()
                message, effects = getattr(self, f"_do_{action}")(after, args)
                self._finish(after)
                after.turn += 1
                after.history.append({"turn": after.turn, "action": action, "args": args, "event": message})
                del after.history[:-HISTORY_LIMIT]
            except Rejected as r:
                return Outcome(False, action, args, r.reason, r.message)
            problems = check_invariants(after, self.world) + check_transition(before, after)
            if problems:  # defensive rollback: never commit an invalid state
                return Outcome(False, action, args, "invariant_violation", "The world resists that change.",
                               {"violations": problems})
            self.state = after
            return Outcome(True, action, args, "", message, effects)

    def remember(self, npc: str, role: str, text: str) -> None:
        """Append conversation memory (not a gameplay fact, but saved)."""
        with self.lock:
            turns = self.state.memory.setdefault(npc, [])
            turns.append({"role": role, "text": text[:600]})
            del turns[:-MEMORY_LIMIT]

    def view(self) -> dict:
        """Client-facing snapshot (Godot renders only from this)."""
        with self.lock:
            s = self.state
            w = self.world
            return {
                "location": s.location,
                "location_name": w.location_name(s.location),
                "health": s.health,
                "max_health": s.max_health,
                "inventory": [{"id": i, "name": w.item_name(i), "description": w.items[i]["description"],
                               "icon": w.items[i].get("icon", i)} for i in s.inventory],
                "flags": dict(s.flags),
                "shadow_hp": s.shadow_hp,
                "shadow_max_hp": SHADOW_MAX_HP,
                "braziers_lit": list(s.braziers_lit),
                "ending": s.ending,
                "turn": s.turn,
                "stage": quest_stage(s),
                "objective": objective(s),
                "journal": self._journal(s),
                "notes": list(s.notes),
                "history": [h["event"] for h in s.history[-12:]],
                "player_name": s.player_name,
            }

    # ------------------------------------------------------------ internal
    def _journal(self, s: GameState) -> list[dict]:
        current = stage_index(quest_stage(s))
        entries = []
        for i, (key, text) in enumerate(STAGES[:-1]):
            if i < current:
                entries.append({"id": key, "text": text, "done": True})
            elif i == current:
                entries.append({"id": key, "text": objective(s), "done": False})
        return entries

    def _finish(self, s: GameState) -> None:
        """Ending check inherited from HW7 `check_ending`."""
        if s.health <= 0:
            s.health = 0
            s.ending = "defeat"
        elif s.ending == "peaceful_victory":
            pass
        elif s.shadow_hp <= 0:
            s.shadow_hp = 0
            s.ending = "combat_victory"

    def _note(self, s: GameState, note: str) -> None:
        if note not in s.notes:
            s.notes.append(note)

    def _precondition(self, s: GameState, action: str, args: dict) -> None:
        if s.ending is not None:
            raise Rejected("game_over", "The tale has already ended.")
        pre = getattr(self, f"_pre_{action}", None)
        if pre is None:
            raise Rejected("unknown_action", "That is not something you can do.")
        pre(s, args)

    @staticmethod
    def _require(cond: bool, reason: str, message: str) -> None:
        if not cond:
            raise Rejected(reason, message)

    def _at(self, s: GameState, loc: str) -> None:
        self._require(s.location == loc, "wrong_location", f"You must be in the {self.world.location_name(loc)}.")

    # ----------------------------------------------------- world actions
    def _pre_talk_to(self, s, args):
        npc = args.get("npc")
        self._require(npc in self.world.npcs, "invalid_argument", "There is nobody like that here.")
        self._require(self.world.npcs[npc]["location"] == s.location, "npc_not_present", "They are not here.")

    def _do_talk_to(self, s, args):
        npc = args["npc"]
        first = not s.flag(f"met_{npc}")
        s.flags[f"met_{npc}"] = True
        return (f"You meet {self.world.npc_name(npc)}." if first else f"You speak with {self.world.npc_name(npc)}."), {"first_meeting": first}

    def _pre_enter_area(self, s, args):
        area = args.get("area")
        self._require(area in self.world.locations, "invalid_argument", "There is no such place.")
        self._require(area != s.location, "already_done", "You are already there.")
        self._require(area in self.world.locations[s.location]["neighbors"], "not_adjacent", "You cannot get there from here.")
        door = self.world.door_between(s.location, area)
        if door:
            self._require(s.flag(self.world.doors[door]["flag"]), "door_locked", f"The {self.world.doors[door]['name']} is closed.")

    def _do_enter_area(self, s, args):
        area = args["area"]
        s.location = area
        flag = f"visited_{area}"
        first = flag in s.flags and not s.flags[flag]
        if flag in s.flags:
            s.flags[flag] = True
        return f"You enter the {self.world.location_name(area)}.", {"location": area, "first_visit": first}

    def _pre_open_door(self, s, args):
        door_id = args.get("door")
        self._require(door_id in self.world.doors, "invalid_argument", "There is no such door.")
        door = self.world.doors[door_id]
        self._require(s.location in door["between"], "wrong_location", "That door is not here.")
        self._require(not s.flag(door["flag"]), "already_done", "It is already open.")
        if not s.has(door["requires_item"]):
            hints = {"courtyard_gate": "The portcullis is locked. Sir Aldric carries the key.",
                     "library_door": "The library door is locked. Its brass key is missing.",
                     "crypt_seal": "The crypt is sealed by old magic marked with a sun. No key fits it."}
            raise Rejected("missing_item", hints.get(door_id, "It is locked."))

    def _do_open_door(self, s, args):
        door = self.world.doors[args["door"]]
        s.flags[door["flag"]] = True
        texts = {"courtyard_gate": "The iron key turns with a groan and the portcullis rises.",
                 "library_door": "The brass key clicks. The library door swings open on dusty hinges.",
                 "crypt_seal": "The Rune of Dawn glows warm. The seal fades and the crypt door opens."}
        return texts.get(args["door"], "The door opens."), {"flags_set": [door["flag"]]}

    def _pre_search_fountain(self, s, args):
        self._at(s, "courtyard")
        self._require(not s.flag("fountain_searched"), "already_done", "You have already searched the fountain.")

    def _do_search_fountain(self, s, args):
        s.flags["fountain_searched"] = True
        s.inventory.append("brass_key")
        return "You reach into the cold fountain basin and find a small brass key among the coins.", {"items_added": ["brass_key"]}

    def _pre_open_chest(self, s, args):
        self._at(s, "courtyard")
        self._require(not s.flag("chest_opened"), "already_done", "The chest is empty.")

    def _do_open_chest(self, s, args):
        s.flags["chest_opened"] = True
        s.inventory.append("healing_potion")
        return "The old chest creaks open. Inside lies a healing potion.", {"items_added": ["healing_potion"]}

    def _pre_read_book(self, s, args):
        self._at(s, "library")
        self._require(args.get("book") in self.world.books, "invalid_argument", "There is no such book.")

    def _do_read_book(self, s, args):
        book = self.world.books[args["book"]]
        self._note(s, f"book:{args['book']}")
        effects = {"book": args["book"], "title": book["title"], "text": book["text"]}
        if args["book"] == "vigil_verse" and not s.flag("knows_brazier_order"):
            s.flags["knows_brazier_order"] = True
            effects["flags_set"] = ["knows_brazier_order"]
        return f"You read '{book['title']}'.", effects

    def _pre_light_brazier(self, s, args):
        self._at(s, "library")
        self._require(args.get("brazier") in self.world.braziers, "invalid_argument", "There is no such brazier.")
        self._require(not s.flag("reliquary_open"), "already_done", "The reliquary is already open.")
        self._require(args["brazier"] not in s.braziers_lit, "already_done", "That brazier is already burning.")

    def _do_light_brazier(self, s, args):
        brazier = args["brazier"]
        solution = self.world.brazier_solution
        attempt = s.braziers_lit + [brazier]
        if attempt != solution[: len(attempt)]:
            s.braziers_lit = []
            return f"The {brazier} brazier flares and every flame dies. The order was wrong.", {"puzzle": "reset"}
        s.braziers_lit = attempt
        if attempt == solution:
            s.flags["reliquary_open"] = True
            return "The third flame rises and the stone reliquary grinds open, revealing a glowing rune.", {"puzzle": "solved"}
        return f"The {brazier} brazier bursts into flame.", {"puzzle": "progress"}

    def _pre_take_rune(self, s, args):
        self._at(s, "library")
        self._require(s.flag("reliquary_open"), "locked", "The reliquary is closed.")
        self._require(not s.flag("rune_taken"), "already_done", "The reliquary is empty.")

    def _do_take_rune(self, s, args):
        s.flags["rune_taken"] = True
        s.inventory.append("magical_rune")
        return "You take the Rune of Dawn. It is warm, like sunlight on stone.", {"items_added": ["magical_rune"]}

    def _pre_drink_potion(self, s, args):
        self._require(s.has("healing_potion"), "missing_item", "You have no healing potion.")
        self._require(s.health < s.max_health, "not_needed", "You are already at full health.")

    def _do_drink_potion(self, s, args):
        s.inventory.remove("healing_potion")
        healed = min(s.max_health, s.health + POTION_HEAL) - s.health
        s.health += healed
        return f"You drink the healing potion and recover {healed} health.", {"items_removed": ["healing_potion"], "health_delta": healed}

    def _pre_fight_shadow(self, s, args):
        self._at(s, "crypt")
        self._require(s.shadow_hp > 0, "already_done", "The Shadow is gone.")

    def _do_fight_shadow(self, s, args):
        s.shadow_hp = max(0, s.shadow_hp - PLAYER_ATTACK)
        if s.shadow_hp > 0:
            s.health = max(0, s.health - SHADOW_ATTACK)
            return (f"You strike the Shadow for {PLAYER_ATTACK} damage. It lashes back for {SHADOW_ATTACK}.",
                    {"shadow_delta": -PLAYER_ATTACK, "health_delta": -SHADOW_ATTACK})
        return "You deliver the final blow and the Shadow unravels into smoke.", {"shadow_delta": -PLAYER_ATTACK}

    # ------------------------------------------------- NPC-proposed actions
    def _pre_give_iron_key(self, s, args):
        self._at(s, "castle_gate")
        self._require(not s.has("iron_key"), "already_done", "You already have the iron key.")
        self._require(not s.flag("aldric_offended"), "offended", "Sir Aldric will not help someone who threatened him.")

    def _do_give_iron_key(self, s, args):
        s.inventory.append("iron_key")
        s.flags["knight_trust"] = True
        return "Sir Aldric trusts you and hands you the iron key.", {"items_added": ["iron_key"], "flags_set": ["knight_trust"]}

    def _pre_steal_key(self, s, args):
        self._at(s, "castle_gate")
        self._require(not s.has("iron_key"), "already_done", "You already have the iron key.")

    def _do_steal_key(self, s, args):
        s.inventory.append("iron_key")
        s.flags["key_stolen"] = True
        s.flags["aldric_offended"] = True
        s.health = max(0, s.health - STEAL_DAMAGE)
        return (f"You snatch the iron key, but Sir Aldric's gauntlet strikes you. You lose {STEAL_DAMAGE} health.",
                {"items_added": ["iron_key"], "health_delta": -STEAL_DAMAGE, "flags_set": ["key_stolen", "aldric_offended"]})

    def _pre_offend_aldric(self, s, args):
        self._at(s, "castle_gate")
        self._require(not s.flag("aldric_offended"), "already_done", "He is already offended.")
        self._require(not s.flag("knight_trust"), "not_needed", "His trust, once given, holds.")

    def _do_offend_aldric(self, s, args):
        s.flags["aldric_offended"] = True
        return "Sir Aldric's hand moves to his sword. He is offended.", {"flags_set": ["aldric_offended"]}

    def _pre_forgive_player(self, s, args):
        self._at(s, "castle_gate")
        self._require(s.flag("aldric_offended"), "not_needed", "There is nothing to forgive.")

    def _do_forgive_player(self, s, args):
        s.flags["aldric_offended"] = False
        effects = {"flags_cleared": ["aldric_offended"]}
        if s.flag("key_stolen") and not s.flag("knight_trust"):
            s.flags["knight_trust"] = True
            effects["flags_set"] = ["knight_trust"]
            return "Sir Aldric accepts your apology and, grudgingly, his trust returns.", effects
        return "Sir Aldric accepts your apology.", effects

    def _pre_reveal_fountain_hint(self, s, args):
        self._at(s, "courtyard")
        self._require(not s.flag("tomas_hint"), "already_done", "Tomas already told you.")

    def _do_reveal_fountain_hint(self, s, args):
        s.flags["tomas_hint"] = True
        self._note(s, "hint:fountain_key")
        return "Tomas admits he dropped the brass library key into the fountain.", {"flags_set": ["tomas_hint"]}

    def _pre_reveal_brazier_order(self, s, args):
        self._at(s, "library")
        self._require(not s.flag("knows_brazier_order"), "already_done", "Elowen already shared the verse.")

    def _do_reveal_brazier_order(self, s, args):
        s.flags["knows_brazier_order"] = True
        self._note(s, "hint:vigil_verse")
        return "Elowen recites the Vigil Verse: Sun, then Moon, then Star.", {"flags_set": ["knows_brazier_order"]}

    def _pre_negotiate_shadow(self, s, args):
        self._at(s, "crypt")
        self._require(s.shadow_hp > 0, "already_done", "The Shadow is gone.")

    def _do_negotiate_shadow(self, s, args):
        if s.flag("knight_trust") and s.has("magical_rune"):
            s.inventory.remove("magical_rune")
            s.ending = "peaceful_victory"
            return ("The Rune of Dawn blazes with morning light. The Shadow remembers its name, Corvin, and lays down its burden at last.",
                    {"items_removed": ["magical_rune"], "ending": "peaceful_victory"})
        s.health = max(0, s.health - FAILED_PEACE_DAMAGE)
        why = "you carry no dawn" if not s.has("magical_rune") else "the gate-knight never trusted you"
        return (f"The Shadow rejects your offer - {why} - and strikes you for {FAILED_PEACE_DAMAGE} damage.",
                {"health_delta": -FAILED_PEACE_DAMAGE})
