"""Helper: generate the route segments of verification/GameRules.dfy from the routes in tests/conftest.py.

Usage: .venv/bin/python tools/gen_dafny_routes.py > segments.dfy  (then replace the segment section of GameRules.dfy, between
`lemma ReachEnd` and `function PeacefulRoute`, with the output, and run tools/verify.sh).

It runs each route through the compiled model (verification/generated_py/GameRules-py, made by tools/verify.sh) to compute every step's effect, then
prints, per segment, the step list, the checkpoint state at its end and a lemma that walks through the
segment step by step (one `Next` call per step).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "verification" / "generated_py" / "GameRules-py"))   # the compiled model
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import _dafny  # noqa: E402
import GameRules as D  # noqa: E402
from conftest import COMBAT_ROUTE, LEVEL1_TO_RUNE, PEACEFUL_ROUTE, VIGIL_ROUTE  # noqa: E402

M = D.default__


def camel(x):
    return "".join(p.capitalize() for p in x.split("_"))


LOCN = {"castle_gate": "Gate"}
BOOKN = {"isolde_journal": "JournalText", "royal_decree": "DecreeText"}
ANSN = {None: "NoAnswer", "corvin": "AnswerCorvin", "council": "AnswerCouncil", "aldric": "AnswerAldric"}


def ctor(x):
    return type(x).__name__.split("_", 1)[1]


def act_text(a, args):
    if a == "talk_to":
        return f"TalkTo({camel(args['npc'])})"
    if a == "enter_area":
        return f"EnterArea({LOCN.get(args['area'], camel(args['area']))})"
    if a == "open_door":
        return f"OpenDoor({camel(args['door'])})"
    if a == "read_book":
        return f"ReadBook({BOOKN.get(args['book'], camel(args['book']))})"
    if a == "light_brazier":
        return f"LightBrazier({camel(args['brazier'])})"
    if a == "use_reagent":
        return f"UseReagent({camel(args['vial'])})"
    if a == "activate_seal":
        return f"ActivateSeal({camel(args['seal'])}, {ANSN[args.get('answer')]})"
    assert not args, (a, args)
    return camel(a)


def actor_text(w):
    return "Player" if w == "player" else f"NpcActor({camel(w)})"


def obj(text):
    """Dafny constructor text -> compiled Python value."""
    text = text.strip()
    if "(" in text:
        head, rest = text.split("(", 1)
        args = [a for a in split_args(rest[:-1])]
        cls = getattr(D, ("Actor_" if head == "NpcActor" else "Action_") + head)
        return cls(*[obj(a) for a in args])
    for prefix in ("Actor_", "Npc_", "Loc_", "Door_", "Book_", "Brazier_", "Vial_", "Seal_", "Answer_", "Action_"):
        if hasattr(D, prefix + text):
            return getattr(D, prefix + text)()
    raise KeyError(text)


def split_args(s):
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
            continue
        depth += ch in "([{"
        depth -= ch in ")]}"
        cur += ch
    if cur.strip():
        out.append(cur)
    return out


def seq_text(xs):
    return "[" + ", ".join(ctor(x) for x in xs) + "]"


def set_text(xs):
    return "{" + ", ".join(sorted(ctor(x) for x in xs)) + "}"


def lit_text(xs):
    t = seq_text(xs)
    return "SOLUTION" if t == "[Sun, Moon, Star]" else t


def ending_text(e):
    return "None" if e.is_None else f"Some({ctor(e.value)})"


def delta(p, q):
    """The effect of one step as an update of the previous state `s` (turn excluded), plus hint lines."""
    parts, hints = [], []
    if q.loc != p.loc:
        parts.append(f"loc := {ctor(q.loc)}")
    if q.health != p.health:
        parts.append(f"health := {q.health}")
    pi, qi = list(p.inv), list(q.inv)
    if qi != pi:
        if len(qi) == len(pi) + 1 and qi[:-1] == pi:
            parts.append(f"inv := s.inv + [{ctor(qi[-1])}]")
        else:
            gone = [x for x in pi if x not in qi]
            assert len(gone) == 1 and [x for x in pi if x != gone[0]] == qi, (pi, qi)
            k = pi.index(gone[0])
            a, b = seq_text(pi[:k]), seq_text(pi[k + 1:])
            hints.append(f"assert s.inv == {a} + [{ctor(gone[0])}] + {b};")
            hints.append(f"RemoveSplit({a}, {ctor(gone[0])}, {b});")
            parts.append(f"inv := {a} + {b}")
    pf, qf = set(p.flags.Elements), set(q.flags.Elements)
    assert pf <= qf, "a route never clears a flag"
    if qf != pf:
        parts.append(f"flags := s.flags + {set_text(qf - pf)}")
    for fld in ("shadowHp", "knightHp", "guardiansHp"):
        if getattr(q, fld) != getattr(p, fld):
            parts.append(f"{fld} := {getattr(q, fld)}")
    if list(q.lit) != list(p.lit):
        parts.append(f"lit := {lit_text(q.lit)}")
    pr, qr = set(p.read.Elements), set(q.read.Elements)
    if qr != pr:
        parts.append(f"read := s.read + {set_text(qr - pr)}")
    if q.ending != p.ending:
        parts.append(f"ending := {ending_text(q.ending)}")
    return ("s.(" + ", ".join(parts) + ")" if parts else "s"), hints


def wrap(items, indent, width=112):
    lines, cur = [], indent
    for i, it in enumerate(items):
        piece = it + ("," if i < len(items) - 1 else "")
        if len(cur) + len(piece) + 1 > width and cur.strip():
            lines.append(cur.rstrip())
            cur = indent
        cur += piece + " "
    lines.append(cur.rstrip())
    return "\n".join(lines)


# (segment function, checkpoint function, start checkpoint, comment, route, start, end)
SEGMENTS = [
    ("LevelOne", "RuneHeld", "Init", "Level I to the Rune of Dawn (all three routes)", PEACEFUL_ROUTE, 0, 14),
    ("PeaceAccounts", "PeaceStairOpen", "RuneHeld",
     "both accounts, the Book of the Lost, the guard roll and oath, the sun seal", PEACEFUL_ROUTE, 14, 28),
    ("PeaceFragments", "PeaceCrystal", "PeaceStairOpen",
     "the portrait, Isolde's journal, the notes and the silver vial", PEACEFUL_ROUTE, 28, 40),
    ("PeaceMemory", "PeaceDecree", "PeaceCrystal",
     "the memory, the Hollow Knight remembers his name, the decree", PEACEFUL_ROUTE, 40, 49),
    ("PeaceVerdict", "PeaceForgiven", "PeaceDecree",
     "Tomas's passage hint, Sir Aldric confesses and is forgiven", PEACEFUL_ROUTE, 49, 56),
    ("PeaceDescent", "PeaceTruth", "PeaceForgiven",
     "the hidden stair, the Seal of Truth, the trapdoor lever", PEACEFUL_ROUTE, 56, 65),
    ("PeaceCourage", "PeaceUnderstood", "PeaceTruth",
     "the souls remembered, the oath, the Seal of Courage, Corvin understood", PEACEFUL_ROUTE, 65, 75),
    ("PeaceMercy", "PeaceEnd", "PeaceUnderstood", "the Seal of Mercy and the offer of peace", PEACEFUL_ROUTE, 75, 83),
    ("UpToTheLab", "AtTheLab", "RuneHeld",
     "the sun seal, the portrait and Isolde's journal (combat and vigil routes)", COMBAT_ROUTE, 14, 25),
    ("CombatKnight", "CombatDecree", "AtTheLab",
     "a wrong vial, the silver vial, the Hollow Knight struck down, the decree, a potion", COMBAT_ROUTE, 25, 34),
    ("CombatVerdict", "CombatCondemned", "CombatDecree",
     "the second potion, Sir Aldric confesses and is condemned", COMBAT_ROUTE, 34, 43),
    ("CombatGuardians", "CombatGuardiansDown", "CombatCondemned",
     "the hidden stair and the stone guardians struck down", COMBAT_ROUTE, 43, 53),
    ("CombatHeart", "CombatEnd", "CombatGuardiansDown",
     "the prison gate, the Shadow struck down, the Heart destroyed", COMBAT_ROUTE, 53, 61),
    ("VigilKnight", "VigilDecree", "AtTheLab",
     "the silver vial, the memory, the Hollow Knight struck down, the decree", VIGIL_ROUTE, 25, 35),
    ("VigilVerdict", "VigilEnlisted", "VigilDecree",
     "Sir Aldric confesses and is enlisted (he teaches the oath)", VIGIL_ROUTE, 35, 45),
    ("VigilSeals", "VigilSealsLit", "VigilEnlisted", "the hidden stair, the Seals of Truth and Courage",
     VIGIL_ROUTE, 45, 52),
    ("VigilHeart", "VigilEnd", "VigilSealsLit", "Corvin understood, the Heart's door and the vigil", VIGIL_ROUTE, 52, 58),
]
ROUTES = [
    ("PeacefulRoute", PEACEFUL_ROUTE, ["LevelOne", "PeaceAccounts", "PeaceFragments", "PeaceMemory", "PeaceVerdict",
                                       "PeaceDescent", "PeaceCourage", "PeaceMercy"]),
    ("CombatRoute", COMBAT_ROUTE, ["LevelOne", "UpToTheLab", "CombatKnight", "CombatVerdict", "CombatGuardians",
                                   "CombatHeart"]),
    ("VigilRoute", VIGIL_ROUTE, ["LevelOne", "UpToTheLab", "VigilKnight", "VigilVerdict", "VigilSeals", "VigilHeart"]),
]


def run_route(route):
    states = [M.Init()]
    for a, args, w in route:
        t, ok = M.Apply(states[-1], obj(actor_text(w)), obj(act_text(a, args)))
        assert ok, (a, args, w)
        states.append(t)
    return states


MAXPART = 7


def parts_of(a, b):
    n = -(-(b - a) // MAXPART)
    size, extra = divmod(b - a, n)
    cuts, pos = [], a
    for i in range(n):
        nxt = pos + size + (1 if i < extra else 0)
        cuts.append((pos, nxt))
        pos = nxt
    return cuts


def fmt_set(names, indent, first_prefix=""):
    items = sorted(names)
    if not items:
        return first_prefix + "{}"
    text = wrap(items, indent + " ")
    return first_prefix + "{" + text[len(indent) + 1:] + "}"


ABSOLUTE = False


def fmt_state(p0, pn, start):
    newf = {ctor(x) for x in set(pn.flags.Elements) - set(p0.flags.Elements)}
    if ABSOLUTE:
        newf, start = {ctor(x) for x in pn.flags.Elements}, "Init"
    ind = "          "
    base = "" if start == "Init" else f"{start}().flags + "
    flags = fmt_set(newf, ind + " " * len(base), ind + base) if newf or not base else ind + base[:-3]
    read = "{" + ", ".join(sorted(ctor(x) for x in pn.read.Elements)) + "}"
    tail = f"{pn.shadowHp}, {pn.knightHp}, {pn.guardiansHp}, {lit_text(pn.lit)}, {read}, {ending_text(pn.ending)}, {pn.turn})"
    if len(ind) + len(tail) > 112:
        tail = (f"{pn.shadowHp}, {pn.knightHp}, {pn.guardiansHp}, {lit_text(pn.lit)},\n"
                + wrap_read(read, ind) + f", {ending_text(pn.ending)}, {pn.turn})")
    else:
        tail = ind + tail
    return f"    State({ctor(pn.loc)}, {pn.health}, {seq_text(pn.inv)},\n{flags},\n" + (tail if tail.startswith(ind) else ind + tail)


def wrap_read(read, ind):
    if len(ind) + len(read) < 100:
        return ind + read
    items = read[1:-1].split(", ")
    return ind + "{" + wrap(items, ind + " ")[len(ind) + 1:] + "}"


def main():
    assert PEACEFUL_ROUTE[:14] == LEVEL1_TO_RUNE == COMBAT_ROUTE[:14] == VIGIL_ROUTE[:14]
    assert COMBAT_ROUTE[14:25] == VIGIL_ROUTE[14:25]
    states = {id(r): run_route(r) for _, r, _ in ROUTES}
    seg_of = {s[0]: s for s in SEGMENTS}
    for name, route, segs in ROUTES:   # the segments tile each route exactly
        pos = 0
        for sg in segs:
            _, _, _, _, r, a, b = seg_of[sg]
            assert a == pos and r[a:b] == route[a:b], (name, sg)
            pos = b
        assert pos == len(route), name
    out = []
    for seg, chk, start, comment, route, a, b in SEGMENTS:
        st = states[id(route)]
        cuts = parts_of(a, b)
        names = [seg] if len(cuts) == 1 else [f"{seg}{i + 1}" for i in range(len(cuts))]
        chks = [chk] if len(cuts) == 1 else [f"{seg}Midway{i + 1}" for i in range(len(cuts) - 1)] + [chk]
        starts = [start] + chks[:-1]
        out.append(f"  // Steps {a}..{b}: {comment}.")
        if len(cuts) > 1:
            out.append(f"  function {seg}(): seq<(Actor, Action)> {{ " + " + ".join(f"{n}()" for n in names) + " }")
        for (pa, pb), nm, ck, sc in zip(cuts, names, chks, starts):
            steps = route[pa:pb]
            items = [f"({actor_text(w)}, {act_text(x, args)})" for x, args, w in steps]
            out.append(f"  function {nm}(): seq<(Actor, Action)> {{")
            out.append("    [" + wrap(items, "     ")[5:] + "]")
            out.append("  }")
            out.append(f"  function {ck}(): State {{")
            out.append(fmt_state(st[pa], st[pb], sc))
            out.append("  }")
            out.append(f"  lemma {nm}Ok()")
            out.append(f"    ensures Run({sc}(), {nm}()) == {ck}()")
            out.append("  {")
            out.append(f"    var r, s0 := {nm}(), {sc}();")
            out.append("    var s, k := s0, 0;")
            out.append("    reveal Accepts();")
            out.append("    ReachStart(s0, r);")
            for i in range(pa, pb):
                eff, hints = delta(st[i], st[i + 1])
                for h in hints:
                    out.append("    " + h)
                line = f"    s, k := Next(s0, r, k, s, {eff});"
                if len(line) > 112:
                    head, rest = eff.split("(", 1)
                    pieces = split_args(rest[:-1])
                    line = (f"    s, k := Next(s0, r, k, s, {head}(" + pieces[0].strip() + ",\n"
                            + ",\n".join(" " * 33 + p.strip() for p in pieces[1:]) + "));")
                out.append(line)
            out.append("    ReachEnd(s0, r, k);")
            out.append("  }")
        if len(cuts) > 1:
            out.append(f"  lemma {seg}Ok()")
            out.append(f"    ensures Run({start}(), {seg}()) == {chk}()")
            out.append("  {")
            out.append("    " + " ".join(f"{n}Ok();" for n in names))
            acc = names[0] + "()"
            for k in range(1, len(names)):
                out.append(f"    Then({start}(), {acc}, {names[k]}(), {chks[k - 1]}(), {chks[k]}());")
                acc = f"{acc} + {names[k]}()"
            out.append("  }")
        out.append("")
    print("\n".join(out))


def split_top(state):
    """Split 'State(a, b, ...)' into wrap-able pieces at top-level commas."""
    inner = state[len("State("):-1]
    parts = [p.strip() for p in split_args(inner)]
    parts[0] = "State(" + parts[0]
    parts[-1] = parts[-1] + ")"
    return parts


if __name__ == "__main__":
    main()
