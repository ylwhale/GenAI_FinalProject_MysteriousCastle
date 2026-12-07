"""Deterministic game rules: the only code allowed to change GameState.

Every action has a precondition (`_pre_*`, returns a rejection reason or None)
and an effect (`_do_*`, mutates a *copy* of the state). `Engine.apply` runs
both, then checks the state invariants and the transition invariants; if any
fails, the copy is discarded (rollback) and the action is reported as
rejected. This is the runtime counterpart of verification/GameRules.dfy.

Combat, potion, key and peace rules are inherited unchanged from HW7
`game/rules.py`: talk -> key + trust; steal -> key, -10 HP; potion +30 capped;
attack deals 20, shadow strikes back 15 while alive; a failed offer of peace
costs 15 HP and spends nothing.

v3 ("The Curse of Morvane") implements docs/expansion_rules.md: three levels,
seven doors (some open from one side only), the three fragments of the truth,
the Hollow Knight and the stone guardians, Sir Aldric's confession and verdict,
the Seals of Truth, Courage and Mercy, and three endings. The Shadow's fall no
longer ends the game: it opens the way to the Heart of Dawn (destroy_heart).
Peace now needs the three seals and the Rune of Dawn (no longer the knight's trust).
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field

from .state import (
    ALL_FLAGS, ENDINGS, GUARDIANS_MAX_HP, HISTORY_LIMIT, HOLLOW_KNIGHT_MAX_HP, MAX_HEALTH, MEMORY_LIMIT,
    PROGRESS_FLAGS, SHADOW_MAX_HP, VICTORIES, GameState,
)
from .world import World, load_world

POTION_HEAL = 30
STEAL_DAMAGE = 10
PLAYER_ATTACK = 20
SHADOW_ATTACK = 15
FAILED_PEACE_DAMAGE = 15
KNIGHT_ATTACK = 12       # the Hollow Knight answers each blow that does not fell him
GUARDIAN_ATTACK = 10     # the stone guardians answer while they stand
REAGENT_DAMAGE = 10      # a wrong vial bursts in the player's face

# Actions that only an NPC policy (dialogue) may propose, with the NPC that owns them.
NPC_ACTIONS: dict[str, str] = {
    "give_iron_key": "aldric",
    "steal_key": "aldric",
    "forgive_player": "aldric",
    "offend_aldric": "aldric",
    "aldric_confesses": "aldric",
    "forgive_aldric": "aldric",
    "condemn_aldric": "aldric",
    "enlist_aldric": "aldric",
    "reveal_fountain_hint": "tomas",
    "reveal_passage": "tomas",
    "reveal_brazier_order": "elowen",
    "hollow_knight_remembers": "hollow_knight",
    "fight_hollow_knight": "hollow_knight",
    "negotiate_shadow": "shadow",
    "fight_shadow": "shadow",
    "acknowledge_sacrifice": "shadow",
}
# Actions the player can trigger directly through world interaction.
WORLD_ACTIONS: frozenset[str] = frozenset({
    "talk_to", "enter_area", "open_door", "search_fountain", "open_chest", "read_book",
    "light_brazier", "take_rune", "drink_potion", "fight_shadow",
    "search_desk", "use_reagent", "search_shelf", "view_memory", "fight_hollow_knight", "take_decree",
    "fight_guardians", "recite_oath", "remember_souls", "activate_seal", "destroy_heart", "take_up_vigil",
})
ALL_ACTIONS: frozenset[str] = frozenset(NPC_ACTIONS) | WORLD_ACTIONS
# Left-click combat: each blow carries a swing number (server.py applies one swing once, one shared counter).
COMBAT_ACTIONS: frozenset[str] = frozenset({"fight_shadow", "fight_hollow_knight", "fight_guardians"})

EVIDENCE: tuple[str, ...] = ("isolde_journal", "memory_crystal", "royal_decree")   # the three fragments, never removed
VERDICTS: dict[str, str] = {"aldric_forgiven": "forgiven", "aldric_condemned": "condemned", "aldric_enlisted": "enlisted"}
VERDICT_ACTIONS: dict[str, str] = {"forgive_aldric": "aldric_forgiven", "condemn_aldric": "aldric_condemned",
                                   "enlist_aldric": "aldric_enlisted"}
SEALS: tuple[str, ...] = ("truth", "courage", "mercy")
SEAL_LOCATIONS: dict[str, str] = {"truth": "catacombs", "courage": "guardians_hall", "mercy": "lost_souls"}
TRUTH_CHOICES: tuple[str, ...] = ("corvin", "council", "aldric")   # "Who brought the night upon Morvane?"
TRUTH_ANSWER = "council"
# Documents that teach something when read (read_book); found_contradiction needs both accounts.
BOOK_FLAGS: dict[str, str] = {
    "vigil_verse": "knows_brazier_order",
    "guard_roll": "knows_knight_name",
    "guard_oath": "knows_guard_oath",
    "book_of_the_lost": "knows_lost_names",
    "isolde_portrait": "read_portrait",
    "lab_notes": "knows_reagent",
}
CONTRADICTION_BOOKS: tuple[str, ...] = ("chronicle", "hollow_night")

# Reachability: the door flags every path from the start to a location crosses (doors never close).
_INNER = ("gate_open",)
_LEVEL2 = ("gate_open", "stair_open")
_LEVEL3 = ("gate_open", "stair_open", "hidden_open")
LOCATION_REQUIRES: dict[str, tuple[str, ...]] = {
    "castle_gate": (), "barracks": (),
    "courtyard": _INNER, "chapel": _INNER, "library": _INNER + ("library_open",),
    "east_stair": _LEVEL2, "royal_gallery": _LEVEL2, "royal_hall": _LEVEL2, "bedchamber": _LEVEL2,
    "alchemy_lab": _LEVEL2, "hall_of_memories": _LEVEL2, "throne_room": _LEVEL2,
    "hidden_stair": _LEVEL3, "catacombs": _LEVEL3, "lost_souls": _LEVEL3, "guardians_hall": _LEVEL3,
    "crypt": _LEVEL3 + ("prison_open",), "heart_chamber": _LEVEL3 + ("prison_open", "heart_open"),
}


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


# ============================================================== derived facts
def has_evidence(s: GameState) -> bool:
    """The three fragments of the truth are held."""
    return all(s.has(i) for i in EVIDENCE)


def verdict(s: GameState) -> str | None:
    """Sir Aldric's verdict: None, "forgiven", "condemned" or "enlisted"."""
    given = [v for f, v in VERDICTS.items() if s.flag(f)]
    return given[0] if given else None


def mercy_shown(s: GameState) -> bool:
    """One act of mercy (the Seal of Mercy needs it): the Hollow Knight redeemed, or Sir Aldric forgiven or enlisted."""
    return s.flag("hollow_knight_redeemed") or s.flag("aldric_forgiven") or s.flag("aldric_enlisted")


def mercy_impossible(s: GameState) -> bool:
    """No act of mercy can be shown any more: the Hollow Knight has fallen and Sir Aldric was condemned."""
    return not mercy_shown(s) and s.knight_hp == 0 and s.flag("aldric_condemned")


DOOR_CONDITIONS = {
    "aldric_verdict": lambda s: verdict(s) is not None,
    "guardians_overcome": lambda s: s.flag("guardians_overcome"),
    "shadow_defeated_or_truth_and_courage": lambda s: s.shadow_hp == 0 or (s.flag("seal_truth") and s.flag("seal_courage")),
}


# ============================================================== invariants
def check_invariants(s: GameState, world: World) -> list[str]:
    """Return the list of violated state invariants (empty == valid)."""
    v: list[str] = []
    f = s.flag
    if not 0 <= s.health <= s.max_health or s.max_health != MAX_HEALTH:
        v.append("health_bounds")
    if not 0 <= s.shadow_hp <= SHADOW_MAX_HP:
        v.append("shadow_hp_bounds")
    if not 0 <= s.knight_hp <= HOLLOW_KNIGHT_MAX_HP:
        v.append("knight_hp_bounds")
    if not 0 <= s.guardians_hp <= GUARDIANS_MAX_HP:
        v.append("guardians_hp_bounds")
    if len(set(s.inventory)) != len(s.inventory):
        v.append("inventory_unique")
    if any(i not in world.items for i in s.inventory):
        v.append("inventory_registered")
    if s.location not in world.locations:
        v.append("location_valid")
    if set(s.flags) != set(ALL_FLAGS):
        v.append("flags_known")
    # Reachability: you can only stand where the doors allow, and only have visited such places.
    for flag in LOCATION_REQUIRES.get(s.location, ()):
        if not f(flag):
            v.append(f"{s.location}_requires_{flag}")
    for loc, needed in LOCATION_REQUIRES.items():
        if f(f"visited_{loc}"):
            v.extend(f"visited_{loc}_requires_{flag}" for flag in needed if not f(flag))
    # A foe is only wounded where it stands (found in review: a save could begin with the Shadow fallen).
    if s.shadow_hp < SHADOW_MAX_HP and not f("visited_crypt"):
        v.append("wounded_shadow_needs_crypt")
    if s.knight_hp < HOLLOW_KNIGHT_MAX_HP and not f("visited_throne_room"):
        v.append("wounded_knight_needs_throne_room")
    if s.guardians_hp < GUARDIANS_MAX_HP and not f("visited_guardians_hall"):
        v.append("wounded_guardians_need_their_hall")
    # Doors open only under their rule (keys and fragments are never removed once obtained).
    if f("gate_open") and not s.has("iron_key"):
        v.append("gate_needs_iron_key")
    if f("library_open") and not s.has("brass_key"):
        v.append("library_needs_brass_key")
    if f("stair_open") and not f("rune_taken"):
        v.append("stair_needs_rune")
    if f("hidden_open") and not (has_evidence(s) and verdict(s) is not None):
        v.append("hidden_door_needs_fragments_and_verdict")
    if f("prison_open") and not f("guardians_overcome"):
        v.append("prison_needs_guardians_overcome")
    if f("heart_open") and not (s.shadow_hp == 0 or (f("seal_truth") and f("seal_courage"))):
        v.append("heart_door_needs_shadow_or_seals")
    if f("shortcut_open") and not f("visited_catacombs"):
        v.append("shortcut_opened_from_below")
    # Items only come from their single source.
    if s.has("iron_key") and not (f("knight_trust") or f("key_stolen")):
        v.append("iron_key_source")
    if s.has("brass_key") and not f("fountain_searched"):
        v.append("brass_key_source")
    if s.has("healing_potion") and not (f("chest_opened") or f("shelf_searched")):
        v.append("potion_source")
    if s.has("magical_rune") and not f("rune_taken"):
        v.append("rune_source")
    if f("rune_taken") and not f("reliquary_open"):
        v.append("rune_needs_reliquary")
    if s.has("isolde_journal") != f("desk_searched"):
        v.append("journal_source")            # held <-> found (never removed)
    if f("desk_searched") and not f("read_portrait"):
        v.append("desk_needs_portrait")
    if s.has("memory_crystal") != f("crystal_awakened"):
        v.append("crystal_source")
    if s.has("royal_decree") != f("decree_taken"):
        v.append("decree_source")
    if f("decree_taken") and not (s.knight_hp == 0 or f("hollow_knight_redeemed")):
        v.append("decree_needs_knight_resolved")
    # Puzzle: lit braziers always form a prefix of the solution.
    sol = world.brazier_solution
    if s.braziers_lit != sol[: len(s.braziers_lit)]:
        v.append("braziers_prefix")
    if f("reliquary_open") and s.braziers_lit != sol:
        v.append("reliquary_needs_solution")
    # The Hollow Knight.
    if f("hollow_knight_redeemed") and s.knight_hp == 0:
        v.append("redeemed_knight_lives")
    if f("hollow_knight_redeemed") and not (f("knows_knight_name") and f("memory_seen")):
        v.append("redemption_needs_name_and_memory")
    # The stone guardians.
    if f("guardians_overcome") != (s.guardians_hp == 0 or f("oath_recited")):
        v.append("guardians_overcome_by_blade_or_oath")
    if f("oath_recited") and not f("knows_guard_oath"):
        v.append("oath_needs_knowledge")
    # Sir Aldric: at most one verdict, only after the confession, the confession only with the fragments.
    given = [flag for flag in VERDICTS if f(flag)]
    if len(given) > 1:
        v.append("one_verdict")
    if given and not f("aldric_confessed"):
        v.append("verdict_needs_confession")
    if f("aldric_confessed") and not has_evidence(s):
        v.append("confession_needs_fragments")
    if f("aldric_enlisted") and not f("knows_guard_oath"):
        v.append("enlisted_teaches_oath")
    # Memory and Corvin.
    if f("memory_seen") and not s.has("memory_crystal"):
        v.append("memory_needs_crystal")
    if f("corvin_understood") and not f("memory_seen"):
        v.append("understanding_needs_memory")
    # Seals.
    if f("seal_truth") and not (has_evidence(s) and f("memory_seen")):
        v.append("seal_truth_conditions")
    if f("seal_courage") and not f("guardians_overcome"):
        v.append("seal_courage_conditions")
    if f("seal_mercy") and not (f("souls_remembered") and f("corvin_understood") and mercy_shown(s)):
        v.append("seal_mercy_conditions")
    if f("souls_remembered") and not f("knows_lost_names"):
        v.append("souls_need_names")
    # Endings only under their conditions.
    if s.ending is not None and s.ending not in ENDINGS:
        v.append("ending_known")
    if s.ending == "peaceful_victory" and not (all(f(f"seal_{x}") for x in SEALS) and f("rune_taken")
                                               and not s.has("magical_rune") and s.shadow_hp > 0):
        v.append("peaceful_conditions")
    if (s.ending == "combat_victory") != f("heart_destroyed"):
        v.append("combat_victory_is_heart_destroyed")
    if s.ending == "combat_victory" and s.shadow_hp != 0:
        v.append("combat_conditions")
    if f("heart_destroyed") and s.shadow_hp != 0:
        v.append("heart_needs_shadow_defeated")
    if (s.ending == "eternal_guardian") != f("vigil_taken"):
        v.append("eternal_guardian_is_vigil")
    if s.ending == "eternal_guardian" and not (f("seal_truth") and f("seal_courage") and f("corvin_understood")
                                               and s.shadow_hp > 0):
        v.append("eternal_guardian_conditions")
    if s.ending == "defeat" and s.health != 0:
        v.append("defeat_conditions")
    if s.health == 0 and s.ending != "defeat":
        v.append("zero_health_is_defeat")
    return v


# Items with a single source and the flag that records it (the potion has two sources, checked below).
REWARD_FLAGS: dict[str, str] = {
    "brass_key": "fountain_searched", "magical_rune": "rune_taken", "isolde_journal": "desk_searched",
    "memory_crystal": "crystal_awakened", "royal_decree": "decree_taken",
}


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
    if after.knight_hp > before.knight_hp:
        v.append("knight_never_heals")
    if after.guardians_hp > before.guardians_hp:
        v.append("guardians_never_heal")
    gained = set(after.inventory) - set(before.inventory)
    for item in gained:
        flag = REWARD_FLAGS.get(item)
        if flag and before.flag(flag):
            v.append(f"duplicate_reward:{item}")
        if item == "iron_key" and (before.flag("knight_trust") or before.flag("key_stolen")):
            v.append("duplicate_reward:iron_key")
        if item == "healing_potion" and not any(not before.flag(src) and after.flag(src)
                                                for src in ("chest_opened", "shelf_searched")):
            v.append("duplicate_reward:healing_potion")   # each source gives its potion once
    for item in EVIDENCE:
        if before.has(item) and not after.has(item):
            v.append(f"evidence_removed:{item}")
    return v


# ============================================================== quest view
STAGES = [
    # Level I: The Sealed Staircase
    ("speak_with_knight", "Speak with Sir Aldric at the Castle Entrance"),
    ("open_gate", "Open the courtyard portcullis with the iron key"),
    ("find_library_key", "Find a way into the Great Library"),
    ("read_accounts", "Read both accounts of the Hollow Night in the Great Library"),
    ("solve_braziers", "Light the library braziers in the right order"),
    ("take_rune", "Take the Rune of Dawn from the reliquary"),
    ("open_stair", "Open the sun seal of the Eastern Staircase with the Rune of Dawn"),
    # Level II: The Three Fragments of Truth
    ("find_journal", "Find Isolde's Journal in the royal chambers"),
    ("find_crystal", "Wake the Memory Crystal and view its memory in the Hall of Memories"),
    ("find_decree", "Recover the Royal Decree from the Throne Room"),
    ("confront_aldric", "Confront Sir Aldric with the three fragments of the truth"),
    ("open_hidden_stair", "Open the hidden door behind the throne"),
    # Level III: Breaking the Eternal Curse
    ("seal_truth", "Light the Seal of Truth in the Ancient Catacombs"),
    ("seal_courage", "Light the Seal of Courage in the Hall of Guardians"),
    ("seal_mercy", "Light the Seal of Mercy in the Chamber of Lost Souls"),
    ("face_shadow", "Face the Shadow in Corvin's Prison"),
    ("ended", "Decide the fate of the Heart of Dawn"),
]
QUESTS = [
    ("sealed_staircase", "The Sealed Staircase", 1,
     ("speak_with_knight", "open_gate", "find_library_key", "read_accounts", "solve_braziers", "take_rune", "open_stair")),
    ("fragments_of_truth", "The Three Fragments of Truth", 2,
     ("find_journal", "find_crystal", "find_decree", "confront_aldric", "open_hidden_stair")),
    ("eternal_curse", "Breaking the Eternal Curse", 3,
     ("seal_truth", "seal_courage", "seal_mercy", "face_shadow", "ended")),
]

# A step is done when its fact holds (shown as done in the journal).
_STEP_DONE = {
    "speak_with_knight": lambda s: s.has("iron_key"),
    "open_gate": lambda s: s.flag("gate_open"),
    "find_library_key": lambda s: s.flag("library_open"),
    "read_accounts": lambda s: s.flag("found_contradiction"),
    "solve_braziers": lambda s: s.flag("reliquary_open"),
    "take_rune": lambda s: s.flag("rune_taken"),
    "open_stair": lambda s: s.flag("stair_open"),
    "find_journal": lambda s: s.flag("desk_searched"),
    "find_crystal": lambda s: s.flag("crystal_awakened") and s.flag("memory_seen"),
    "find_decree": lambda s: s.flag("decree_taken"),
    "confront_aldric": lambda s: verdict(s) is not None,
    "open_hidden_stair": lambda s: s.flag("hidden_open"),
    "seal_truth": lambda s: s.flag("seal_truth"),
    "seal_courage": lambda s: s.flag("seal_courage"),
    "seal_mercy": lambda s: s.flag("seal_mercy"),
    "face_shadow": lambda s: s.shadow_hp == 0 or s.ending in ("peaceful_victory", "eternal_guardian"),
    "ended": lambda s: s.ending in VICTORIES,
}
# A step is passed when the objective may move on: done, or an optional step the player has gone beyond
# (the accounts once the stair is open, the memory once the decree is taken, the seals once the
# Shadow has fallen, the Seal of Mercy once no act of mercy is possible any more).
_STEP_PASSED = {
    **_STEP_DONE,
    "read_accounts": lambda s: s.flag("found_contradiction") or s.flag("stair_open"),
    "find_crystal": lambda s: s.flag("crystal_awakened") and (s.flag("memory_seen") or s.flag("decree_taken")),
    "seal_truth": lambda s: s.flag("seal_truth") or s.shadow_hp == 0,
    "seal_courage": lambda s: s.flag("seal_courage") or s.shadow_hp == 0,
    "seal_mercy": lambda s: s.flag("seal_mercy") or s.shadow_hp == 0 or mercy_impossible(s),
    "face_shadow": lambda s: s.ending is not None,   # stays the current stage until the tale ends
    "ended": lambda s: s.ending is not None,
}


def step_done(s: GameState, step: str) -> bool:
    return bool(_STEP_DONE[step](s))


def quest_stage(s: GameState) -> str:
    if s.ending:
        return "ended"
    for key, _ in STAGES[:-1]:
        if not _STEP_PASSED[key](s):
            return key
    return "face_shadow"


def stage_index(stage: str) -> int:
    return [k for k, _ in STAGES].index(stage)


def quest_of(stage: str) -> str:
    return next(qid for qid, _, _, steps in QUESTS if stage in steps)


def objective(s: GameState) -> str:
    stage = quest_stage(s)
    if stage == "ended":
        return "The tale is over"
    text = dict(STAGES)[stage]
    f = s.flag
    if stage == "speak_with_knight" and f("aldric_offended"):
        text += " (he is offended - an apology may help)"
    if stage == "find_library_key" and not f("tomas_hint") and not f("fountain_searched"):
        text += " - perhaps the groundskeeper knows something"
    if stage == "find_library_key" and (f("tomas_hint") or f("fountain_searched")) and not s.has("brass_key"):
        text += " - search the broken fountain"
    if stage == "read_accounts":
        unread = [title for b, title in (("chronicle", "the Chronicle of Morvane"),
                                         ("hollow_night", "A Hidden Account of the Hollow Night"))
                  if f"book:{b}" not in s.notes]
        text += " - " + " and ".join(unread) if unread else ""
    if stage == "solve_braziers" and not f("knows_brazier_order"):
        text += " - ask Elowen or read the library books"
    if stage == "find_journal":
        text += (" - the inscription on Lady Isolde's portrait in the Royal Hall may help" if not f("read_portrait")
                 else " - search her writing desk in the Royal Bedchamber")
    if stage == "find_crystal":
        if not f("crystal_awakened"):
            text = "Wake the Memory Crystal in the Alchemy Laboratory"
            text += " - the alchemist's notes name the reagent" if not f("knows_reagent") else " - use the silver vial"
        else:
            text = "Place the Memory Crystal on the pedestal in the Hall of Memories"
    if stage == "find_decree":
        if s.knight_hp > 0 and not f("hollow_knight_redeemed"):
            text = "Recover the Royal Decree guarded by the Hollow Knight in the Throne Room"
            if not f("knows_knight_name"):
                text += " - the guard roll in the barracks may tell who he once was"
            elif not f("memory_seen"):
                text += " - see the memory of the Hollow Night before you remind him of his name"
            else:
                text += " - remind him of his name, or fight him"
        else:
            text = "Take the Royal Decree from the lectern in the Throne Room"
    if stage == "confront_aldric":   # the three fragments are held here (the earlier steps are passed)
        if not f("aldric_confessed"):
            text = "Bring the three fragments of the truth to Sir Aldric at the Castle Entrance"
        else:
            text = "Give your verdict on Sir Aldric: forgive him, condemn him, or ask for his help"
    if stage == "open_hidden_stair" and not f("tomas_passage_hint"):
        text += " - Old Tomas may know where the council's stair runs"
    if stage == "seal_truth" and not f("memory_seen"):
        text += " - first view the memory in the Hall of Memories"
    if stage == "seal_courage" and not f("guardians_overcome"):
        text = "Overcome the stone guardians and light the Seal of Courage in the Hall of Guardians"
        if f("knows_guard_oath"):
            text += " - the Oath of the Guard may move them"
    if stage == "seal_mercy":
        missing = [part for cond, part in ((f("souls_remembered"), "remember the lost souls by name"),
                                           (f("corvin_understood"), "show the Shadow you understand his sacrifice"),
                                           (mercy_shown(s), "show mercy to the Hollow Knight or Sir Aldric"))
                   if not cond]
        if missing:
            text += " - " + "; ".join(missing)
    if stage == "face_shadow":
        if s.shadow_hp == 0:
            text = "The Shadow has fallen: open the chamber of the Heart of Dawn and destroy the Heart"
        elif all(f(f"seal_{x}") for x in SEALS) and s.has("magical_rune"):
            text += " - offer him peace with the Rune of Dawn"
        elif f("seal_truth") and f("seal_courage") and f("corvin_understood"):
            text += " - or take up his vigil at the Heart of Dawn"
    return text


def _enemy(hp: int, max_hp: int, redeemed: bool) -> dict:
    status = ("redeemed" if redeemed else "defeated" if hp == 0 else "fighting" if hp < max_hp else "dormant")
    return {"hp": hp, "max_hp": max_hp, "status": status}


def enemies(s: GameState) -> dict:
    """The three foes for the health bars: status dormant (never fought), fighting (hurt), defeated (hp 0) or
    redeemed (the Hollow Knight remembered, the guardians overcome by the oath, the Shadow at peace)."""
    return {
        "hollow_knight": _enemy(s.knight_hp, HOLLOW_KNIGHT_MAX_HP, s.flag("hollow_knight_redeemed")),
        "guardians": _enemy(s.guardians_hp, GUARDIANS_MAX_HP, s.flag("oath_recited")),
        "shadow": _enemy(s.shadow_hp, SHADOW_MAX_HP, s.ending in ("peaceful_victory", "eternal_guardian")),
    }


def quests(s: GameState) -> list[dict]:
    """The three quest chains as journal sections."""
    current = quest_stage(s)
    text = dict(STAGES)
    out = []
    for qid, title, level, steps in QUESTS:
        out.append({"id": qid, "title": title, "level": level,
                    "steps": [{"id": k, "text": text[k], "done": step_done(s, k)} for k in steps],
                    "done": step_done(s, steps[-1]),
                    "active": s.ending is None and current in steps})
    return out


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
                if not isinstance(action, str) or action not in ALL_ACTIONS:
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
            level = w.locations[s.location].get("level", 1)
            level_info = w.raw.get("levels", {}).get(str(level), {})
            return {
                "location": s.location,
                "location_name": w.location_name(s.location),
                "level": level,
                "level_name": level_info.get("name", ""),
                "level_title": level_info.get("title", ""),
                "health": s.health,
                "max_health": s.max_health,
                "inventory": [{"id": i, "name": w.item_name(i), "description": w.items[i]["description"],
                               "icon": w.items[i].get("icon", i), "evidence": i in EVIDENCE,
                               "readable": i in w.books} for i in s.inventory],
                "flags": dict(s.flags),
                "shadow_hp": s.shadow_hp,
                "shadow_max_hp": SHADOW_MAX_HP,
                "knight_hp": s.knight_hp,
                "knight_max_hp": HOLLOW_KNIGHT_MAX_HP,
                "guardians_hp": s.guardians_hp,
                "guardians_max_hp": GUARDIANS_MAX_HP,
                "enemies": enemies(s),
                "seals": {x: s.flag(f"seal_{x}") for x in SEALS},
                "verdict": verdict(s),
                "evidence": [i for i in EVIDENCE if s.has(i)],
                "braziers_lit": list(s.braziers_lit),
                "ending": s.ending,
                "turn": s.turn,
                "stage": quest_stage(s),
                "objective": objective(s),
                "journal": self._journal(s),
                "quests": quests(s),
                "notes": list(s.notes),
                "history": [h["event"] for h in s.history[-12:]],
                "player_name": s.player_name,
            }

    # ------------------------------------------------------------ internal
    def _journal(self, s: GameState) -> list[dict]:
        """The v2 journal shape: every step done so far, then the current one (its text is the objective)."""
        current = quest_stage(s)
        entries = []
        for key, text in STAGES[:-1]:
            if key == current:
                entries.append({"id": key, "text": objective(s), "done": False, "quest": quest_of(key)})
            elif step_done(s, key):
                entries.append({"id": key, "text": text, "done": True, "quest": quest_of(key)})
        return entries

    def _finish(self, s: GameState) -> None:
        """Ending check inherited from HW7 `check_ending`. Since v3 only defeat is decided here: the other
        endings are set by their actions (negotiate_shadow, destroy_heart, take_up_vigil), and the Shadow's
        fall no longer ends the game."""
        if s.health <= 0:
            s.health = 0
            s.ending = "defeat"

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

    def _place(self, loc: str) -> str:
        """The location's name with its article: "the Throne Room", but "Corvin's Prison"."""
        name = self.world.location_name(loc)
        return name if "'s " in name else f"the {name}"

    def _at(self, s: GameState, loc: str) -> None:
        self._require(s.location == loc, "wrong_location", f"You must be in {self._place(loc)}.")

    # ----------------------------------------------------- world actions
    def _pre_talk_to(self, s, args):
        npc = args.get("npc")
        self._require(isinstance(npc, str) and npc in self.world.npcs, "invalid_argument", "There is nobody like that here.")
        self._require(self.world.npcs[npc]["location"] == s.location, "npc_not_present", "They are not here.")

    def _do_talk_to(self, s, args):
        npc = args["npc"]
        first = not s.flag(f"met_{npc}")
        s.flags[f"met_{npc}"] = True
        return (f"You meet {self.world.npc_name(npc)}." if first else f"You speak with {self.world.npc_name(npc)}."), {"first_meeting": first}

    def _pre_enter_area(self, s, args):
        area = args.get("area")
        self._require(isinstance(area, str) and area in self.world.locations, "invalid_argument", "There is no such place.")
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
        return f"You enter {self._place(area)}.", {"location": area, "first_visit": first,
                                                   "level": self.world.locations[area].get("level", 1)}

    # Door texts: why a door stays shut (missing item / wrong side / unmet condition) and how it opens.
    _DOOR_MISSING = {
        "courtyard_gate": "The portcullis is locked. Sir Aldric carries the key.",
        "library_door": "The library door is locked. Its brass key is missing.",
        "stair_seal": "The staircase is sealed by old magic marked with a sun. No key fits it.",
        "hidden_door": "The wall behind the tapestry will not yield. You do not yet hold the whole truth of the Hollow Night.",
    }
    _DOOR_SIDE = {
        "hidden_door": "The hidden door is shut fast from the other side.",
        "chapel_trapdoor": "The trapdoor is shut fast from below.",
        "prison_gate": "The prison gate does not open from this side.",
        "heart_door": "The door does not open from this side.",
    }
    _DOOR_LOCKED = {
        "hidden_door": "The wall behind the tapestry will not yield while Sir Aldric's part in the Hollow Night stands unjudged.",
        "prison_gate": "The prison gate will not move while the stone guardians stand against you.",
        "heart_door": "Corvin's chains bind the door of the Heart. Defeat the Shadow, or light the Seals of Truth and Courage.",
    }
    _DOOR_OPEN = {
        "courtyard_gate": "The iron key turns with a groan and the portcullis rises.",
        "library_door": "The brass key clicks. The library door swings open on dusty hinges.",
        "stair_seal": "The Rune of Dawn glows warm. The sun seal fades and the way up the Eastern Staircase opens.",
        "hidden_door": "You press the stone behind the tapestry. With a grinding sigh the wall swings inward onto a narrow stair that winds down into the dark.",
        "chapel_trapdoor": "You pull the lever. Above you the chapel trapdoor swings open: a short way back up to the ground floor.",
        "prison_gate": "The prison gate grinds open. Beyond it, chains of violet light glow in the dark.",
        "heart_door": "The chains on the door fall slack, and it opens onto the chamber of the Heart of Dawn.",
    }

    def _pre_open_door(self, s, args):
        door_id = args.get("door")
        self._require(isinstance(door_id, str) and door_id in self.world.doors, "invalid_argument", "There is no such door.")
        door = self.world.doors[door_id]
        self._require(s.location in door["between"], "wrong_location", "That door is not here.")
        self._require(not s.flag(door["flag"]), "already_done", "It is already open.")
        self._require(s.location in door.get("open_from", door["between"]), "wrong_side",
                      self._DOOR_SIDE.get(door_id, "It does not open from this side."))
        if not all(s.has(item) for item in door.get("requires_items", [])):
            raise Rejected("missing_item", self._DOOR_MISSING.get(door_id, "It is locked."))
        condition = door.get("condition")
        if condition and not DOOR_CONDITIONS.get(condition, lambda _s: False)(s):  # an unknown condition never opens
            raise Rejected("locked", self._DOOR_LOCKED.get(door_id, "It is locked."))

    def _do_open_door(self, s, args):
        door = self.world.doors[args["door"]]
        s.flags[door["flag"]] = True
        effects = {"flags_set": [door["flag"]]}
        if door.get("voice"):  # the stair seal: the Shadow's voice rises from below (STORY.md §5)
            effects["voice"] = door["voice"]
            effects["voice_speaker"] = "shadow"
        return self._DOOR_OPEN.get(args["door"], "The door opens."), effects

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
        self._require(not s.has("healing_potion"), "not_needed",
                      "You already carry a healing potion. Better leave this one in the chest for now.")

    def _do_open_chest(self, s, args):
        s.flags["chest_opened"] = True
        s.inventory.append("healing_potion")
        return "The old chest creaks open. Inside lies a healing potion.", {"items_added": ["healing_potion"]}

    def _pre_read_book(self, s, args):
        book_id = args.get("book")
        self._require(isinstance(book_id, str) and book_id in self.world.books, "invalid_argument", "There is no such book.")
        book = self.world.books[book_id]
        if book.get("item"):  # an evidence fragment: readable anywhere once held
            self._require(s.has(book["item"]), "missing_item", f"You do not have {self.world.item_name(book['item'])}.")
        else:                 # a document: readable only where it lies
            self._at(s, book["location"])

    def _do_read_book(self, s, args):
        book_id = args["book"]
        book = self.world.books[book_id]
        self._note(s, f"book:{book_id}")
        effects = {"book": book_id, "title": book["title"], "text": book["text"]}
        message = f"You read '{book['title']}'."
        flags_set = []
        flag = BOOK_FLAGS.get(book_id)
        if flag and not s.flag(flag):
            s.flags[flag] = True
            flags_set.append(flag)
        if (book_id in CONTRADICTION_BOOKS and not s.flag("found_contradiction")
                and all(f"book:{b}" in s.notes for b in CONTRADICTION_BOOKS)):
            s.flags["found_contradiction"] = True
            flags_set.append("found_contradiction")
            message += " The two accounts of the Hollow Night cannot both be true."
        if flags_set:
            effects["flags_set"] = flags_set
        return message, effects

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
                    {"shadow_delta": -PLAYER_ATTACK, "health_delta": -SHADOW_ATTACK,
                     "enemy": "shadow", "enemy_delta": -PLAYER_ATTACK})
        # v3: the Shadow's fall ends nothing by itself; it opens the way to the Heart (heart_door, destroy_heart).
        return ("You deliver the final blow and the Shadow unravels into smoke. Its chains fall slack: "
                "the way to the Heart of Dawn lies open.",
                {"shadow_delta": -PLAYER_ATTACK, "enemy": "shadow", "enemy_delta": -PLAYER_ATTACK, "defeated": "shadow"})

    # ---------------------------------------------- Level II: the three fragments
    def _pre_search_desk(self, s, args):
        self._at(s, "bedchamber")
        self._require(not s.flag("desk_searched"), "already_done", "The secret drawer is empty.")
        self._require(s.flag("read_portrait"), "needs_clue", "The desk's drawers hold nothing but dust.")

    def _do_search_desk(self, s, args):
        s.flags["desk_searched"] = True
        s.inventory.append("isolde_journal")
        return ("You press the third star carved into the desk. A hidden drawer slides open: Lady Isolde's journal.",
                {"items_added": ["isolde_journal"], "flags_set": ["desk_searched"]})

    def _pre_use_reagent(self, s, args):
        self._at(s, "alchemy_lab")
        self._require(args.get("vial") in self.world.raw.get("vials", []), "invalid_argument", "There is no such vial.")
        self._require(not s.flag("crystal_awakened"), "already_done", "The crystal is already awake.")

    def _do_use_reagent(self, s, args):
        vial = args["vial"]
        if vial == self.world.raw.get("vial_solution"):
            s.flags["crystal_awakened"] = True
            s.inventory.append("memory_crystal")
            return ("You pour three drops from the silver vial into the apparatus. The crystal wakes with a soft blue "
                    "light, and you lift the Memory Crystal free.",
                    {"items_added": ["memory_crystal"], "flags_set": ["crystal_awakened"], "reagent": "right"})
        s.health = max(0, s.health - REAGENT_DAMAGE)  # may be retried
        return (f"The {vial} reagent hisses and bursts in a cloud of stinging vapour. You lose {REAGENT_DAMAGE} health.",
                {"health_delta": -REAGENT_DAMAGE, "reagent": "wrong"})

    def _pre_search_shelf(self, s, args):
        self._at(s, "alchemy_lab")
        self._require(not s.flag("shelf_searched"), "already_done", "The shelf is empty.")
        self._require(not s.has("healing_potion"), "not_needed",
                      "You already carry a healing potion. Better leave this one on the shelf for now.")

    def _do_search_shelf(self, s, args):
        s.flags["shelf_searched"] = True
        s.inventory.append("healing_potion")
        return "Behind the jars on the shelf you find a healing potion.", {"items_added": ["healing_potion"],
                                                                         "flags_set": ["shelf_searched"]}

    def _pre_view_memory(self, s, args):
        self._at(s, "hall_of_memories")
        self._require(s.has("memory_crystal"), "missing_item", "The pedestal is empty. It waits for a crystal.")
        self._require(not s.flag("memory_seen"), "already_done", "You have already seen the memory.")

    def _do_view_memory(self, s, args):
        s.flags["memory_seen"] = True
        self._note(s, "memory:hollow_night")
        memory = self.world.raw.get("memory", {})
        return ("You set the Memory Crystal on the pedestal and the Hall of Memories fills with blue light.",
                {"memory": "hollow_night", "title": memory.get("title", ""), "text": memory.get("text", ""),
                 "flags_set": ["memory_seen"]})

    def _pre_fight_hollow_knight(self, s, args):
        self._at(s, "throne_room")
        self._require(not s.flag("hollow_knight_redeemed"), "not_needed",
                      "Sir Gareth has lowered his sword. There is nothing left to fight.")
        self._require(s.knight_hp > 0, "already_done", "The Hollow Knight has fallen.")

    def _do_fight_hollow_knight(self, s, args):
        s.knight_hp = max(0, s.knight_hp - PLAYER_ATTACK)
        if s.knight_hp > 0:
            s.health = max(0, s.health - KNIGHT_ATTACK)
            return (f"You strike the Hollow Knight for {PLAYER_ATTACK} damage. His blade answers for {KNIGHT_ATTACK}.",
                    {"knight_delta": -PLAYER_ATTACK, "health_delta": -KNIGHT_ATTACK,
                     "enemy": "hollow_knight", "enemy_delta": -PLAYER_ATTACK})
        return ("The Hollow Knight sinks to one knee and his empty armour falls still. The lectern is unguarded.",
                {"knight_delta": -PLAYER_ATTACK, "enemy": "hollow_knight", "enemy_delta": -PLAYER_ATTACK,
                 "defeated": "hollow_knight"})

    def _pre_take_decree(self, s, args):
        self._at(s, "throne_room")
        self._require(not s.flag("decree_taken"), "already_done", "The lectern is empty.")
        self._require(s.knight_hp == 0 or s.flag("hollow_knight_redeemed"), "guarded",
                      "The Hollow Knight bars the way to the lectern.")

    def _do_take_decree(self, s, args):
        s.flags["decree_taken"] = True
        s.inventory.append("royal_decree")
        return ("You take the Royal Decree from the lectern. The council's seal is still unbroken on its ribbon.",
                {"items_added": ["royal_decree"], "flags_set": ["decree_taken"]})

    # ---------------------------------------------- Level III: guardians, souls, seals, the Heart
    def _pre_fight_guardians(self, s, args):
        self._at(s, "guardians_hall")
        self._require(not s.flag("guardians_overcome") and s.guardians_hp > 0, "already_done",
                      "The stone guardians have stood aside.")

    def _do_fight_guardians(self, s, args):
        s.guardians_hp = max(0, s.guardians_hp - PLAYER_ATTACK)
        if s.guardians_hp > 0:
            s.health = max(0, s.health - GUARDIAN_ATTACK)
            return (f"You strike the stone guardians for {PLAYER_ATTACK} damage. A stone blade answers for {GUARDIAN_ATTACK}.",
                    {"guardians_delta": -PLAYER_ATTACK, "health_delta": -GUARDIAN_ATTACK,
                     "enemy": "guardians", "enemy_delta": -PLAYER_ATTACK})
        s.flags["guardians_overcome"] = True
        return ("The stone guardians crack and crumble. The way to the prison gate is clear.",
                {"guardians_delta": -PLAYER_ATTACK, "enemy": "guardians", "enemy_delta": -PLAYER_ATTACK,
                 "defeated": "guardians", "flags_set": ["guardians_overcome"]})

    def _pre_recite_oath(self, s, args):
        self._at(s, "guardians_hall")
        self._require(not s.flag("guardians_overcome"), "already_done", "The stone guardians have stood aside.")
        self._require(s.flag("knows_guard_oath"), "needs_clue", "You do not know the words the guardians were made to answer.")

    def _do_recite_oath(self, s, args):
        s.flags["oath_recited"] = True
        s.flags["guardians_overcome"] = True
        return ("You speak the Oath of the Morvane Guard at the Oath Stone. The stone guardians lower their swords and step aside.",
                {"flags_set": ["oath_recited", "guardians_overcome"]})

    def _pre_remember_souls(self, s, args):
        self._at(s, "lost_souls")
        self._require(not s.flag("souls_remembered"), "already_done", "The souls already know that they are remembered.")
        self._require(s.flag("knows_lost_names"), "needs_clue", "The souls drift past you. You do not know their names.")

    def _do_remember_souls(self, s, args):
        s.flags["souls_remembered"] = True
        return ("At the remembrance altar you speak their names: Bran the mason, Maelis the healer, Edwin the page. "
                "The three souls turn toward you and their light grows warm.", {"flags_set": ["souls_remembered"]})

    def _pre_activate_seal(self, s, args):
        seal = args.get("seal")
        self._require(seal in SEALS, "invalid_argument", "There is no such seal.")
        self._at(s, SEAL_LOCATIONS[seal])
        self._require(not s.flag(f"seal_{seal}"), "already_done", "That seal is already lit.")
        if seal == "truth":
            self._require(has_evidence(s), "missing_item",
                          "The Seal of Truth stays dark. You do not hold the three fragments of the truth.")
            self._require(s.flag("memory_seen"), "needs_evidence",
                          "The Seal of Truth stays dark. You have not seen what happened on the Hollow Night.")
            self._require(args.get("answer") == TRUTH_ANSWER, "wrong_answer",  # no damage: the seal simply stays dark
                          "The Seal of Truth stays dark. That is not who brought the night upon Morvane.")
        elif seal == "courage":
            self._require(s.flag("guardians_overcome"), "not_ready",
                          "The Seal of Courage stays dark while the stone guardians stand.")
        else:
            missing = [part for cond, part in ((s.flag("souls_remembered"), "the lost souls are not remembered by name"),
                                               (s.flag("corvin_understood"), "the Shadow's sacrifice is not acknowledged"),
                                               (mercy_shown(s), "no act of mercy has been shown"))
                       if not cond]
            self._require(not missing, "not_ready", "The Seal of Mercy stays dark: " + "; ".join(missing) + ".")

    _SEAL_TEXT = {
        "truth": "You name the royal council. The Seal of Truth blazes white: the lie of three hundred years is broken.",
        "courage": "The Seal of Courage kindles with a steady golden flame.",
        "mercy": "The Seal of Mercy glows softly, and the lost souls bow their heads.",
    }

    def _do_activate_seal(self, s, args):
        seal = args["seal"]
        s.flags[f"seal_{seal}"] = True
        return self._SEAL_TEXT[seal], {"seal": seal, "flags_set": [f"seal_{seal}"]}

    def _pre_destroy_heart(self, s, args):
        self._at(s, "heart_chamber")
        self._require(s.shadow_hp == 0, "not_ready",
                      "Corvin's binding still holds the Heart of Dawn. While the Shadow stands, it cannot be broken.")

    def _do_destroy_heart(self, s, args):
        s.flags["heart_destroyed"] = True
        s.ending = "combat_victory"
        return ("You bring your blade down on the Heart of Dawn. It shatters in red and violet sparks, and every memory "
                "and soul inside it is lost with it. The curse is broken.",
                {"ending": "combat_victory", "flags_set": ["heart_destroyed"]})

    def _pre_take_up_vigil(self, s, args):
        self._at(s, "heart_chamber")
        self._require(s.shadow_hp > 0, "not_ready", "Corvin is gone. There is no burden left to take from him.")
        missing = [part for cond, part in ((s.flag("seal_truth"), "the Seal of Truth is dark"),
                                           (s.flag("seal_courage"), "the Seal of Courage is dark"),
                                           (s.flag("corvin_understood"), "Corvin does not trust you"))
                   if not cond]
        self._require(not missing, "not_ready", "You cannot take up the vigil: " + "; ".join(missing) + ".")

    def _do_take_up_vigil(self, s, args):
        s.flags["vigil_taken"] = True
        s.ending = "eternal_guardian"
        return ("You lay your hands on the Heart of Dawn and take its hunger into yourself. Corvin's chains fall away "
                "and he is free at last. The vigil is yours now.",
                {"ending": "eternal_guardian", "flags_set": ["vigil_taken"]})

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

    def _pre_aldric_confesses(self, s, args):
        self._at(s, "castle_gate")
        self._require(not s.flag("aldric_confessed"), "already_done", "Sir Aldric has already confessed.")
        self._require(has_evidence(s), "needs_evidence", "Sir Aldric holds to the council's story. You have no proof to set before him.")

    def _do_aldric_confesses(self, s, args):
        s.flags["aldric_confessed"] = True
        return ("Faced with the journal, the crystal and the decree, Sir Aldric confesses: on the council's order he "
                "burned the warden's letters and barred the stair.", {"flags_set": ["aldric_confessed"]})

    def _pre_verdict(self, s):
        self._at(s, "castle_gate")
        self._require(verdict(s) is None, "already_done", "Your verdict on Sir Aldric has already been given.")
        self._require(s.flag("aldric_confessed"), "not_ready", "Sir Aldric has confessed nothing for you to judge.")

    def _pre_forgive_aldric(self, s, args):
        self._pre_verdict(s)

    def _do_forgive_aldric(self, s, args):
        s.flags["aldric_forgiven"] = True
        return ("You forgive Sir Aldric. For the first time in three hundred years the old knight weeps.",
                {"flags_set": ["aldric_forgiven"], "verdict": "forgiven"})

    def _pre_condemn_aldric(self, s, args):
        self._pre_verdict(s)

    def _do_condemn_aldric(self, s, args):
        s.flags["aldric_condemned"] = True
        return ("You condemn Sir Aldric for his part in the lie. He bows his head and does not argue.",
                {"flags_set": ["aldric_condemned"], "verdict": "condemned"})

    def _pre_enlist_aldric(self, s, args):
        self._pre_verdict(s)

    def _do_enlist_aldric(self, s, args):
        s.flags["aldric_enlisted"] = True
        flags_set = ["aldric_enlisted"]
        if not s.flag("knows_guard_oath"):
            s.flags["knows_guard_oath"] = True
            flags_set.append("knows_guard_oath")
        return ("You ask Sir Aldric to help end what he helped to hide. He agrees, and teaches you the Oath of the "
                "Morvane Guard.", {"flags_set": flags_set, "verdict": "enlisted"})

    def _pre_reveal_fountain_hint(self, s, args):
        self._at(s, "courtyard")
        self._require(not s.flag("tomas_hint"), "already_done", "Tomas already told you.")

    def _do_reveal_fountain_hint(self, s, args):
        s.flags["tomas_hint"] = True
        self._note(s, "hint:fountain_key")
        return "Tomas admits he dropped the brass library key into the fountain.", {"flags_set": ["tomas_hint"]}

    def _pre_reveal_passage(self, s, args):
        self._at(s, "courtyard")
        self._require(not s.flag("tomas_passage_hint"), "already_done", "Tomas has already told you about the stair.")
        self._require(s.has("royal_decree"), "needs_evidence", "Tomas mutters something about his father and changes the subject.")

    def _do_reveal_passage(self, s, args):
        s.flags["tomas_passage_hint"] = True
        self._note(s, "hint:hidden_stair")
        return ("Shown the decree, Tomas admits that his father Bran built the council's stair behind the throne, "
                "hidden behind the tapestry in the east wall.", {"flags_set": ["tomas_passage_hint"]})

    def _pre_reveal_brazier_order(self, s, args):
        self._at(s, "library")
        self._require(not s.flag("knows_brazier_order"), "already_done", "Elowen already shared the verse.")

    def _do_reveal_brazier_order(self, s, args):
        s.flags["knows_brazier_order"] = True
        self._note(s, "hint:vigil_verse")
        return "Elowen recites the Vigil Verse: Sun, then Moon, then Star.", {"flags_set": ["knows_brazier_order"]}

    def _pre_hollow_knight_remembers(self, s, args):
        self._at(s, "throne_room")
        self._require(not s.flag("hollow_knight_redeemed"), "already_done", "He already remembers who he was.")
        self._require(s.knight_hp > 0, "already_done", "The Hollow Knight has fallen.")
        # Without both the name and the memory nothing changes (the dialogue turn still happens).
        self._require(s.flag("knows_knight_name"), "needs_evidence",
                      "You have no name to give him. 'The captain... is gone,' he says.")
        self._require(s.flag("memory_seen"), "needs_evidence",
                      "He hears the name, but it means nothing to him. You have not seen what he lost on the Hollow Night.")

    def _do_hollow_knight_remembers(self, s, args):
        s.flags["hollow_knight_redeemed"] = True
        return ("'Gareth... Gareth Vane.' The Hollow Knight lowers his sword. He remembers the warden, the night and his "
                "own name.", {"flags_set": ["hollow_knight_redeemed"]})

    def _pre_negotiate_shadow(self, s, args):
        self._at(s, "crypt")
        self._require(s.shadow_hp > 0, "already_done", "The Shadow is gone.")

    def _do_negotiate_shadow(self, s, args):
        dark = [x.capitalize() for x in SEALS if not s.flag(f"seal_{x}")]
        if not dark and s.has("magical_rune"):
            s.inventory.remove("magical_rune")
            s.ending = "peaceful_victory"
            return ("The three seals blaze and the Rune of Dawn fills the prison with morning light. The Shadow remembers "
                    "its name, Corvin, and lays down its burden at last.",
                    {"items_removed": ["magical_rune"], "ending": "peaceful_victory"})
        s.health = max(0, s.health - FAILED_PEACE_DAMAGE)
        why = []
        if not s.has("magical_rune"):
            why.append("you carry no dawn")
        if len(dark) == len(SEALS):
            why.append("the seals are dark")
        elif dark:
            why.append("the Seal" + ("s" if len(dark) > 1 else "") + " of " + " and ".join(dark)
                       + (" are" if len(dark) > 1 else " is") + " dark")
        return (f"The Shadow rejects your offer - {' and '.join(why)} - and strikes you for {FAILED_PEACE_DAMAGE} damage.",
                {"health_delta": -FAILED_PEACE_DAMAGE, "missing": why})

    def _pre_acknowledge_sacrifice(self, s, args):
        self._at(s, "crypt")
        self._require(s.shadow_hp > 0, "already_done", "The Shadow is gone.")
        self._require(not s.flag("corvin_understood"), "already_done", "He knows that you understand.")
        self._require(s.flag("memory_seen"), "needs_evidence", "The Shadow does not believe you. You have not seen what he did that night.")

    def _do_acknowledge_sacrifice(self, s, args):
        s.flags["corvin_understood"] = True
        return ("You tell the Shadow what you saw in the memory: that he bound the Heart to save them all. For a moment "
                "he is Corvin again, and he trusts you.", {"flags_set": ["corvin_understood"]})
