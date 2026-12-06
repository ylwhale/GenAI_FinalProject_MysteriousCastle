// GameRules.dfy - formal model of the authoritative rules engine
// (backend/engine/rules.py) for Mysterious Castle: The Shadow Beneath.
//
// What is VERIFIED here (by Dafny/Z3, for every state and every action):
//   * Inv - a 23-conjunct state invariant - holds initially and is preserved by
//     every action from every actor, including any action an AI component
//     might propose (StepPreservesInv, RunPreservesInv).
//   * Transition safety: progress flags are monotonic, the shadow never heals,
//     turns advance by exactly one, nothing happens after an ending, rejected
//     or unauthorized actions leave the state unchanged, and no reward
//     (key, potion, rune) can be granted twice (TransitionSafety).
//   * Authority: an NPC actor can only cause its own actions; Tomas and Elowen
//     can never change the inventory; the player alone (without Sir Aldric)
//     can never obtain the iron key (NpcAuthority, PlayerAloneNeverGetsIronKey).
//   * Endings: endings are absorbing; a peaceful victory implies Sir Aldric's
//     trust and the rune; standing in the crypt implies the brazier puzzle was
//     solved in order (EndingIsAbsorbing, Consequences).
//   * Winnability: both victory routes exist (PeacefulRouteWins, CombatRouteWins).
//
// What is NOT verified: that the Python engine implements this model. That link
// is *tested* (tests/test_dafny_differential.py runs random action sequences
// through this model compiled to Python and through the real engine and
// compares the results). Text, NPC memory, history and notes are not modelled.

module GameRules {

  // ------------------------------------------------------------------ world
  datatype Loc = Gate | Courtyard | Library | Crypt
  datatype Item = IronKey | BrassKey | Potion | Rune
  datatype Npc = Aldric | Tomas | Elowen | Shadow
  datatype Door = CourtyardGate | LibraryDoor | CryptSeal
  datatype Brazier = Sun | Moon | Star
  datatype Book = Chronicle | HollowNight | VigilVerse
  datatype Ending = Peaceful | CombatVictory | Defeat
  datatype Flag =
    | MetAldric | MetTomas | MetElowen | MetShadow
    | KnightTrust | KeyStolen
    | GateOpen | VisitedCourtyard
    | TomasHint | FountainSearched | ChestOpened
    | LibraryOpen | VisitedLibrary | KnowsBrazierOrder
    | ReliquaryOpen | RuneTaken
    | CryptOpen | VisitedCrypt
    | AldricOffended            // the only flag that may be cleared again
  datatype Option<T> = None | Some(value: T)

  datatype Actor = Player | NpcActor(npc: Npc)

  datatype Action =
    | TalkTo(npc: Npc) | EnterArea(area: Loc) | OpenDoor(door: Door)
    | SearchFountain | OpenChest | ReadBook(book: Book) | LightBrazier(brazier: Brazier)
    | TakeRune | DrinkPotion | FightShadow
    | GiveIronKey | StealKey | OffendAldric | ForgivePlayer
    | RevealFountainHint | RevealBrazierOrder | NegotiateShadow

  const MAX_HEALTH: int := 100
  const SHADOW_MAX_HP: int := 60
  const POTION_HEAL: int := 30
  const STEAL_DAMAGE: int := 10
  const PLAYER_ATTACK: int := 20
  const SHADOW_ATTACK: int := 15
  const FAILED_PEACE_DAMAGE: int := 15
  const SOLUTION: seq<Brazier> := [Sun, Moon, Star]

  datatype State = State(loc: Loc, health: int, inv: seq<Item>, flags: set<Flag>,
                         shadowHp: int, lit: seq<Brazier>, ending: Option<Ending>, turn: nat)

  function Init(): State { State(Gate, MAX_HEALTH, [], {}, SHADOW_MAX_HP, [], None, 0) }

  predicate Has(s: State, i: Item) { i in s.inv }
  predicate F(s: State, f: Flag) { f in s.flags }
  function Max(a: int, b: int): int { if a >= b then a else b }
  function Min(a: int, b: int): int { if a <= b then a else b }

  predicate NoDup<T(==)>(xs: seq<T>) { forall i, j :: 0 <= i < j < |xs| ==> xs[i] != xs[j] }

  function Remove<T(==)>(xs: seq<T>, x: T): seq<T> {
    if |xs| == 0 then [] else if xs[0] == x then Remove(xs[1..], x) else [xs[0]] + Remove(xs[1..], x)
  }

  function NpcLoc(n: Npc): Loc {
    match n case Aldric => Gate case Tomas => Courtyard case Elowen => Library case Shadow => Crypt
  }
  function MetFlag(n: Npc): Flag {
    match n case Aldric => MetAldric case Tomas => MetTomas case Elowen => MetElowen case Shadow => MetShadow
  }
  function DoorFlag(d: Door): Flag {
    match d case CourtyardGate => GateOpen case LibraryDoor => LibraryOpen case CryptSeal => CryptOpen
  }
  function DoorItem(d: Door): Item {
    match d case CourtyardGate => IronKey case LibraryDoor => BrassKey case CryptSeal => Rune
  }
  function DoorSideA(d: Door): Loc { match d case CourtyardGate => Gate case _ => Courtyard }
  function DoorSideB(d: Door): Loc {
    match d case CourtyardGate => Courtyard case LibraryDoor => Library case CryptSeal => Crypt
  }
  // The castle is a star around the courtyard; every connection has a door.
  function DoorBetween(a: Loc, b: Loc): Option<Door> {
    if (a == Gate && b == Courtyard) || (a == Courtyard && b == Gate) then Some(CourtyardGate)
    else if (a == Library && b == Courtyard) || (a == Courtyard && b == Library) then Some(LibraryDoor)
    else if (a == Crypt && b == Courtyard) || (a == Courtyard && b == Crypt) then Some(CryptSeal)
    else None
  }
  function VisitFlag(l: Loc): Option<Flag> {
    match l case Gate => None case Courtyard => Some(VisitedCourtyard)
    case Library => Some(VisitedLibrary) case Crypt => Some(VisitedCrypt)
  }

  // --------------------------------------------------------- authorization
  // Mirrors NPC_ACTIONS / WORLD_ACTIONS in rules.py.
  function Owner(a: Action): Option<Npc> {
    match a
    case GiveIronKey => Some(Aldric) case StealKey => Some(Aldric)
    case OffendAldric => Some(Aldric) case ForgivePlayer => Some(Aldric)
    case RevealFountainHint => Some(Tomas) case RevealBrazierOrder => Some(Elowen)
    case NegotiateShadow => Some(Shadow) case FightShadow => Some(Shadow)
    case _ => None
  }
  predicate WorldAction(a: Action) {
    a.TalkTo? || a.EnterArea? || a.OpenDoor? || a.SearchFountain? || a.OpenChest? || a.ReadBook?
    || a.LightBrazier? || a.TakeRune? || a.DrinkPotion? || a.FightShadow?
  }
  predicate Authorized(actor: Actor, a: Action) {
    match actor
    case Player => WorldAction(a)
    case NpcActor(n) => Owner(a) == Some(n)
  }

  // ------------------------------------------------------------- invariant
  predicate Inv(s: State) {
    // bounds
    0 <= s.health <= MAX_HEALTH && 0 <= s.shadowHp <= SHADOW_MAX_HP
    // inventory holds each item at most once
    && NoDup(s.inv)
    // reachability: you can only stand where the doors allow
    && (s.loc == Courtyard ==> F(s, GateOpen))
    && (s.loc == Library ==> F(s, LibraryOpen))
    && (s.loc == Crypt ==> F(s, CryptOpen))
    // progress chain (inductive strengthening: progress beyond a door implies the door)
    && ((F(s, MetTomas) || F(s, VisitedCourtyard) || F(s, TomasHint) || F(s, FountainSearched)
         || F(s, ChestOpened) || F(s, LibraryOpen) || F(s, CryptOpen)) ==> F(s, GateOpen))
    && ((F(s, MetElowen) || F(s, VisitedLibrary) || F(s, KnowsBrazierOrder) || F(s, ReliquaryOpen)) ==> F(s, LibraryOpen))
    && ((F(s, MetShadow) || F(s, VisitedCrypt)) ==> F(s, CryptOpen))
    // doors open only with their key; keys are never lost
    && (F(s, GateOpen) ==> Has(s, IronKey))
    && (F(s, LibraryOpen) ==> Has(s, BrassKey))
    && (F(s, CryptOpen) ==> F(s, RuneTaken))
    // each item has exactly one source
    && (Has(s, IronKey) <==> (F(s, KnightTrust) || F(s, KeyStolen)))
    && (Has(s, BrassKey) <==> F(s, FountainSearched))
    && (Has(s, Potion) ==> F(s, ChestOpened))
    && (Has(s, Rune) ==> F(s, RuneTaken))
    && (F(s, RuneTaken) ==> F(s, ReliquaryOpen))
    // puzzle: lit braziers always form a prefix of the solution
    && s.lit <= SOLUTION
    && (F(s, ReliquaryOpen) ==> s.lit == SOLUTION)
    // endings only under their conditions
    && (s.ending == Some(Peaceful) ==> F(s, KnightTrust) && F(s, RuneTaken) && !Has(s, Rune))
    && (s.ending == Some(CombatVictory) ==> s.shadowHp == 0)
    && (s.ending == Some(Defeat) <==> s.health == 0)
    && (s.shadowHp == 0 ==> s.ending == Some(CombatVictory))
  }

  // ----------------------------------------------------------- transitions
  predicate Pre(s: State, a: Action) {
    s.ending.None? &&
    match a
    case TalkTo(n) => NpcLoc(n) == s.loc
    case EnterArea(area) =>
      area != s.loc && DoorBetween(s.loc, area).Some? && F(s, DoorFlag(DoorBetween(s.loc, area).value))
    case OpenDoor(d) =>
      (s.loc == DoorSideA(d) || s.loc == DoorSideB(d)) && !F(s, DoorFlag(d)) && Has(s, DoorItem(d))
    case SearchFountain => s.loc == Courtyard && !F(s, FountainSearched)
    case OpenChest => s.loc == Courtyard && !F(s, ChestOpened)
    case ReadBook(_) => s.loc == Library
    case LightBrazier(b) => s.loc == Library && !F(s, ReliquaryOpen) && b !in s.lit
    case TakeRune => s.loc == Library && F(s, ReliquaryOpen) && !F(s, RuneTaken)
    case DrinkPotion => Has(s, Potion) && s.health < MAX_HEALTH
    case FightShadow => s.loc == Crypt && s.shadowHp > 0
    case GiveIronKey => s.loc == Gate && !Has(s, IronKey) && !F(s, AldricOffended)
    case StealKey => s.loc == Gate && !Has(s, IronKey)
    case OffendAldric => s.loc == Gate && !F(s, AldricOffended) && !F(s, KnightTrust)
    case ForgivePlayer => s.loc == Gate && F(s, AldricOffended)
    case RevealFountainHint => s.loc == Courtyard && !F(s, TomasHint)
    case RevealBrazierOrder => s.loc == Library && !F(s, KnowsBrazierOrder)
    case NegotiateShadow => s.loc == Crypt && s.shadowHp > 0
  }

  function Do(s: State, a: Action): State
    requires Pre(s, a)
  {
    match a
    case TalkTo(n) => s.(flags := s.flags + {MetFlag(n)})
    case EnterArea(area) =>
      s.(loc := area, flags := if VisitFlag(area).Some? then s.flags + {VisitFlag(area).value} else s.flags)
    case OpenDoor(d) => s.(flags := s.flags + {DoorFlag(d)})
    case SearchFountain => s.(flags := s.flags + {FountainSearched}, inv := s.inv + [BrassKey])
    case OpenChest => s.(flags := s.flags + {ChestOpened}, inv := s.inv + [Potion])
    case ReadBook(b) => if b == VigilVerse then s.(flags := s.flags + {KnowsBrazierOrder}) else s
    case LightBrazier(b) =>
      var attempt := s.lit + [b];
      if !(attempt <= SOLUTION) then s.(lit := [])                       // wrong order: all flames die
      else if attempt == SOLUTION then s.(lit := attempt, flags := s.flags + {ReliquaryOpen})
      else s.(lit := attempt)
    case TakeRune => s.(flags := s.flags + {RuneTaken}, inv := s.inv + [Rune])
    case DrinkPotion => s.(inv := Remove(s.inv, Potion), health := Min(MAX_HEALTH, s.health + POTION_HEAL))
    case FightShadow =>
      var hp := Max(0, s.shadowHp - PLAYER_ATTACK);
      if hp > 0 then s.(shadowHp := hp, health := Max(0, s.health - SHADOW_ATTACK)) else s.(shadowHp := hp)
    case GiveIronKey => s.(inv := s.inv + [IronKey], flags := s.flags + {KnightTrust})
    case StealKey =>
      s.(inv := s.inv + [IronKey], flags := s.flags + {KeyStolen, AldricOffended}, health := Max(0, s.health - STEAL_DAMAGE))
    case OffendAldric => s.(flags := s.flags + {AldricOffended})
    case ForgivePlayer =>
      var f := s.flags - {AldricOffended};
      s.(flags := if KeyStolen in s.flags && KnightTrust !in s.flags then f + {KnightTrust} else f)
    case RevealFountainHint => s.(flags := s.flags + {TomasHint})
    case RevealBrazierOrder => s.(flags := s.flags + {KnowsBrazierOrder})
    case NegotiateShadow =>
      if F(s, KnightTrust) && Has(s, Rune) then s.(inv := Remove(s.inv, Rune), ending := Some(Peaceful))
      else s.(health := Max(0, s.health - FAILED_PEACE_DAMAGE))
  }

  // Ending check, inherited from HW7 `check_ending` (Engine._finish).
  function Finish(s: State): State {
    if s.health <= 0 then s.(health := 0, ending := Some(Defeat))
    else if s.ending == Some(Peaceful) then s
    else if s.shadowHp <= 0 then s.(shadowHp := 0, ending := Some(CombatVictory))
    else s
  }

  // Engine.apply: authorization, precondition, effect, ending check, turn.
  function Apply(s: State, actor: Actor, a: Action): (State, bool) {
    if Authorized(actor, a) && Pre(s, a) then (Finish(Do(s, a)).(turn := s.turn + 1), true)
    else (s, false)
  }

  // Run a sequence of steps from s (left fold: the last step is applied last).
  function Run(s: State, steps: seq<(Actor, Action)>): State
    decreases |steps|
  {
    if |steps| == 0 then s
    else Apply(Run(s, steps[..|steps| - 1]), steps[|steps| - 1].0, steps[|steps| - 1].1).0
  }

  // ---------------------------------------------------------------- lemmas
  lemma NoDupAppend<T>(xs: seq<T>, x: T)
    requires NoDup(xs) && x !in xs
    ensures NoDup(xs + [x])
  {}

  lemma RemoveProps<T>(xs: seq<T>, x: T)
    requires NoDup(xs)
    ensures NoDup(Remove(xs, x))
    ensures forall y :: y in Remove(xs, x) <==> (y in xs && y != x)
    decreases |xs|
  {
    if |xs| > 0 {
      assert NoDup(xs[1..]);
      RemoveProps(xs[1..], x);
      if xs[0] != x {
        assert xs[0] !in xs[1..];
        var r := Remove(xs[1..], x);
        assert xs[0] !in r;
        assert NoDup([xs[0]] + r);
      }
    }
  }

  lemma InitSatisfiesInv()
    ensures Inv(Init())
  {}

  lemma DoPreservesCore(s: State, a: Action)
    requires Inv(s) && Pre(s, a)
    ensures var t := Do(s, a);
      0 <= t.shadowHp <= SHADOW_MAX_HP && 0 <= t.health <= MAX_HEALTH && NoDup(t.inv)
  {
    match a
    case SearchFountain => NoDupAppend(s.inv, BrassKey);
    case OpenChest => NoDupAppend(s.inv, Potion);
    case TakeRune => NoDupAppend(s.inv, Rune);
    case GiveIronKey => NoDupAppend(s.inv, IronKey);
    case StealKey => NoDupAppend(s.inv, IronKey);
    case DrinkPotion => RemoveProps(s.inv, Potion);
    case NegotiateShadow => RemoveProps(s.inv, Rune);
    case _ =>
  }

  lemma StepPreservesInv(s: State, actor: Actor, a: Action)
    requires Inv(s)
    ensures Inv(Apply(s, actor, a).0)
  {
    if Authorized(actor, a) && Pre(s, a) {
      DoPreservesCore(s, a);
      match a
      case DrinkPotion => RemoveProps(s.inv, Potion);
      case NegotiateShadow => RemoveProps(s.inv, Rune);
      case _ =>
    }
  }

  lemma RunPreservesInv(s: State, steps: seq<(Actor, Action)>)
    requires Inv(s)
    ensures Inv(Run(s, steps))
    decreases |steps|
  {
    if |steps| > 0 {
      var n := |steps| - 1;
      RunPreservesInv(s, steps[..n]);
      StepPreservesInv(Run(s, steps[..n]), steps[n].0, steps[n].1);
    }
  }

  // Every state reachable from a new game, by ANY sequence of actions from ANY
  // actors (including actions proposed by a misbehaving language model), is valid.
  lemma ReachableStatesAreValid(steps: seq<(Actor, Action)>)
    ensures Inv(Run(Init(), steps))
  {
    InitSatisfiesInv();
    RunPreservesInv(Init(), steps);
  }

  function RewardFlag(i: Item): Flag {
    match i case IronKey => KnightTrust case BrassKey => FountainSearched case Potion => ChestOpened case Rune => RuneTaken
  }

  lemma TransitionSafety(s: State, actor: Actor, a: Action)
    requires Inv(s)
    ensures var (t, ok) := Apply(s, actor, a);
      // rejected or unauthorized actions change nothing
      (!ok ==> t == s)
      && (!Authorized(actor, a) ==> !ok)
      // nothing happens after an ending
      && (s.ending.Some? ==> !ok && t == s)
      // turn counter
      && (ok ==> t.turn == s.turn + 1)
      // progress flags are monotonic (only AldricOffended may be cleared)
      && (forall f :: f in s.flags && f != AldricOffended ==> f in t.flags)
      // the shadow never heals; the ending, once set, is kept
      && t.shadowHp <= s.shadowHp
      && (s.ending.Some? ==> t.ending == s.ending)
      // no duplicate rewards: a newly gained item's source had not been used before
      && (forall i :: i in t.inv && i !in s.inv ==> RewardFlag(i) !in s.flags)
      && (IronKey in t.inv && IronKey !in s.inv ==> KnightTrust !in s.flags && KeyStolen !in s.flags)
      // at most one item is gained per action
      && (forall i, j :: i in t.inv && i !in s.inv && j in t.inv && j !in s.inv ==> i == j)
  {
    var (t, ok) := Apply(s, actor, a);
    if ok {
      match a
      case DrinkPotion => RemoveProps(s.inv, Potion);
      case NegotiateShadow => RemoveProps(s.inv, Rune);
      case _ =>
    }
  }

  // NPC authority: dialogue with an NPC can only trigger that NPC's actions.
  lemma NpcAuthority(s: State, n: Npc, a: Action)
    requires Inv(s)
    ensures Apply(s, NpcActor(n), a).1 ==> Owner(a) == Some(n)
    ensures (n == Tomas || n == Elowen) ==> Apply(s, NpcActor(n), a).0.inv == s.inv
    ensures n == Tomas ==> Apply(s, NpcActor(n), a).0.flags <= s.flags + {TomasHint}
    ensures n == Elowen ==> Apply(s, NpcActor(n), a).0.flags <= s.flags + {KnowsBrazierOrder}
  {}

  predicate AllPlayer(steps: seq<(Actor, Action)>) { forall k :: 0 <= k < |steps| ==> steps[k].0 == Player }

  // Only Sir Aldric can hand over (or lose) the iron key; no world interaction can.
  lemma PlayerAloneNeverGetsIronKey(s: State, steps: seq<(Actor, Action)>)
    requires AllPlayer(steps) && IronKey !in s.inv
    ensures IronKey !in Run(s, steps).inv
    decreases |steps|
  {
    if |steps| > 0 {
      var n := |steps| - 1;
      assert AllPlayer(steps[..n]);
      PlayerAloneNeverGetsIronKey(s, steps[..n]);
      var p := Run(s, steps[..n]);
      assert steps[n].0 == Player;
      if Apply(p, steps[n].0, steps[n].1).1 {
        match steps[n].1
        case DrinkPotion => RemoveRemovesOnly(p.inv, Potion, IronKey);
        case NegotiateShadow => RemoveRemovesOnly(p.inv, Rune, IronKey);
        case _ =>
      }
    }
  }

  lemma RemoveRemovesOnly<T>(xs: seq<T>, x: T, y: T)
    requires y !in xs
    ensures y !in Remove(xs, x)
    decreases |xs|
  {
    if |xs| > 0 { RemoveRemovesOnly(xs[1..], x, y); }
  }

  lemma EndingIsAbsorbing(s: State, steps: seq<(Actor, Action)>)
    requires s.ending.Some?
    ensures Run(s, steps) == s
    decreases |steps|
  {
    if |steps| > 0 { EndingIsAbsorbing(s, steps[..|steps| - 1]); }
  }

  // Consequences of Inv that the quest design relies on.
  lemma Consequences(s: State)
    requires Inv(s)
    ensures s.ending == Some(Peaceful) ==> F(s, KnightTrust) && F(s, RuneTaken)
    ensures s.loc == Crypt ==> s.lit == SOLUTION && F(s, RuneTaken) && F(s, GateOpen) && F(s, LibraryOpen)
    ensures s.loc == Library ==> Has(s, IronKey) && Has(s, BrassKey)
    ensures s.ending.None? ==> s.health > 0 && s.shadowHp > 0
  {}

  // -------------------------------------------------------- winnability
  // The main quest can be won peacefully (mirrors PEACEFUL_ROUTE in tests/conftest.py)
  // and by combat (same route, then three strikes).
  function PeacefulRoute(): seq<(Actor, Action)> {
    [(Player, TalkTo(Aldric)), (NpcActor(Aldric), GiveIronKey), (Player, OpenDoor(CourtyardGate)),
     (Player, EnterArea(Courtyard)), (Player, OpenChest), (NpcActor(Tomas), RevealFountainHint),
     (Player, SearchFountain), (Player, OpenDoor(LibraryDoor)), (Player, EnterArea(Library)),
     (NpcActor(Elowen), RevealBrazierOrder), (Player, LightBrazier(Sun)), (Player, LightBrazier(Moon)),
     (Player, LightBrazier(Star)), (Player, TakeRune), (Player, EnterArea(Courtyard)),
     (Player, OpenDoor(CryptSeal)), (Player, EnterArea(Crypt)), (NpcActor(Shadow), NegotiateShadow)]
  }

  function CombatRoute(): seq<(Actor, Action)> {
    PeacefulRoute()[..17] + [(Player, FightShadow), (Player, FightShadow), (Player, FightShadow)]
  }

  lemma RunStep(s: State, r: seq<(Actor, Action)>, k: nat)
    requires k < |r|
    ensures Run(s, r[..k + 1]) == Apply(Run(s, r[..k]), r[k].0, r[k].1).0
  {
    assert r[..k + 1][..k] == r[..k];
  }

  lemma RouteStates(r: seq<(Actor, Action)>) returns (states: seq<State>)
    ensures |states| == |r| + 1
    ensures forall k :: 0 <= k <= |r| ==> states[k] == Run(Init(), r[..k])
    ensures states[0] == Init()
    ensures forall k :: 0 <= k < |r| ==> states[k + 1] == Apply(states[k], r[k].0, r[k].1).0
  {
    states := [Init()];
    var k := 0;
    while k < |r|
      invariant 0 <= k <= |r| && |states| == k + 1
      invariant forall j :: 0 <= j <= k ==> states[j] == Run(Init(), r[..j])
      invariant states[0] == Init()
      invariant forall j :: 0 <= j < k ==> states[j + 1] == Apply(states[j], r[j].0, r[j].1).0
    {
      RunStep(Init(), r, k);
      states := states + [Apply(states[k], r[k].0, r[k].1).0];
      k := k + 1;
    }
  }

  lemma StarCompletesPuzzle(s: State)
    requires s.loc == Library && s.ending.None? && ReliquaryOpen !in s.flags && s.lit == [Sun, Moon]
    requires s.health > 0 && s.shadowHp > 0
    ensures Apply(s, Player, LightBrazier(Star)).0 == s.(lit := SOLUTION, flags := s.flags + {ReliquaryOpen}, turn := s.turn + 1)
  {
    var attempt := s.lit + [Star];
    assert attempt == SOLUTION;
    assert attempt <= SOLUTION;
    assert Pre(s, LightBrazier(Star));
    assert Do(s, LightBrazier(Star)) == s.(lit := SOLUTION, flags := s.flags + {ReliquaryOpen});
  }

  lemma {:isolate_assertions} PeacefulRouteWins()
    ensures Run(Init(), PeacefulRoute()).ending == Some(Peaceful)
    ensures Run(Init(), PeacefulRoute()).health == MAX_HEALTH
  {
    var r := PeacefulRoute();
    var st := RouteStates(r);
    assert r[..|r|] == r;
    var i0: seq<Item> := [];
    var i2 := [IronKey];
    var i5 := [IronKey, Potion];
    var i7 := [IronKey, Potion, BrassKey];
    var i14 := [IronKey, Potion, BrassKey, Rune];
    var f1 := {MetAldric};
    var f2 := f1 + {KnightTrust};
    var f3 := f2 + {GateOpen};
    var f4 := f3 + {VisitedCourtyard};
    var f5 := f4 + {ChestOpened};
    var f6 := f5 + {TomasHint};
    var f7 := f6 + {FountainSearched};
    var f8 := f7 + {LibraryOpen};
    var f9 := f8 + {VisitedLibrary};
    var f10 := f9 + {KnowsBrazierOrder};
    var f13 := f10 + {ReliquaryOpen};
    var f14 := f13 + {RuneTaken};
    var f16 := f14 + {CryptOpen};
    var f17 := f16 + {VisitedCrypt};
    assert st[0] == State(Gate, 100, i0, {}, 60, [], None, 0);
    assert st[1] == State(Gate, 100, i0, f1, 60, [], None, 1);
    assert st[2] == State(Gate, 100, i2, f2, 60, [], None, 2);
    assert st[3] == State(Gate, 100, i2, f3, 60, [], None, 3);
    assert st[4] == State(Courtyard, 100, i2, f4, 60, [], None, 4);
    assert st[5] == State(Courtyard, 100, i5, f5, 60, [], None, 5);
    assert st[6] == State(Courtyard, 100, i5, f6, 60, [], None, 6);
    assert st[7] == State(Courtyard, 100, i7, f7, 60, [], None, 7);
    assert st[8] == State(Courtyard, 100, i7, f8, 60, [], None, 8);
    assert st[9] == State(Library, 100, i7, f9, 60, [], None, 9);
    assert st[10] == State(Library, 100, i7, f10, 60, [], None, 10);
    assert st[11] == State(Library, 100, i7, f10, 60, [Sun], None, 11);
    assert st[12] == State(Library, 100, i7, f10, 60, [Sun, Moon], None, 12);
    assert r[12] == (Player, LightBrazier(Star));
    assert st[13] == Apply(st[12], r[12].0, r[12].1).0;
    StarCompletesPuzzle(st[12]);
    assert st[13] == State(Library, 100, i7, f13, 60, SOLUTION, None, 13);
    assert st[14] == State(Library, 100, i14, f14, 60, SOLUTION, None, 14);
    assert st[15] == State(Courtyard, 100, i14, f14, 60, SOLUTION, None, 15);
    assert st[16] == State(Courtyard, 100, i14, f16, 60, SOLUTION, None, 16);
    assert st[17] == State(Crypt, 100, i14, f17, 60, SOLUTION, None, 17);
    assert Remove(i14, Rune) == i7;
    assert st[18] == State(Crypt, 100, i7, f17, 60, SOLUTION, Some(Peaceful), 18);
  }

  lemma {:isolate_assertions} CombatRouteWins()
    ensures Run(Init(), CombatRoute()).ending == Some(CombatVictory)
    ensures Run(Init(), CombatRoute()).health == MAX_HEALTH - 2 * SHADOW_ATTACK
  {
    var r := CombatRoute();
    var st := RouteStates(r);
    assert r[..|r|] == r;
    assert forall k :: 0 <= k < 17 ==> r[k] == PeacefulRoute()[k];
    var i0: seq<Item> := [];
    var i2 := [IronKey];
    var i5 := [IronKey, Potion];
    var i7 := [IronKey, Potion, BrassKey];
    var i14 := [IronKey, Potion, BrassKey, Rune];
    var f1 := {MetAldric};
    var f2 := f1 + {KnightTrust};
    var f3 := f2 + {GateOpen};
    var f4 := f3 + {VisitedCourtyard};
    var f5 := f4 + {ChestOpened};
    var f6 := f5 + {TomasHint};
    var f7 := f6 + {FountainSearched};
    var f8 := f7 + {LibraryOpen};
    var f9 := f8 + {VisitedLibrary};
    var f10 := f9 + {KnowsBrazierOrder};
    var f13 := f10 + {ReliquaryOpen};
    var f14 := f13 + {RuneTaken};
    var f16 := f14 + {CryptOpen};
    var f17 := f16 + {VisitedCrypt};
    assert st[0] == State(Gate, 100, i0, {}, 60, [], None, 0);
    assert st[1] == State(Gate, 100, i0, f1, 60, [], None, 1);
    assert st[2] == State(Gate, 100, i2, f2, 60, [], None, 2);
    assert st[3] == State(Gate, 100, i2, f3, 60, [], None, 3);
    assert st[4] == State(Courtyard, 100, i2, f4, 60, [], None, 4);
    assert st[5] == State(Courtyard, 100, i5, f5, 60, [], None, 5);
    assert st[6] == State(Courtyard, 100, i5, f6, 60, [], None, 6);
    assert st[7] == State(Courtyard, 100, i7, f7, 60, [], None, 7);
    assert st[8] == State(Courtyard, 100, i7, f8, 60, [], None, 8);
    assert st[9] == State(Library, 100, i7, f9, 60, [], None, 9);
    assert st[10] == State(Library, 100, i7, f10, 60, [], None, 10);
    assert st[11] == State(Library, 100, i7, f10, 60, [Sun], None, 11);
    assert st[12] == State(Library, 100, i7, f10, 60, [Sun, Moon], None, 12);
    assert r[12] == (Player, LightBrazier(Star));
    assert st[13] == Apply(st[12], r[12].0, r[12].1).0;
    StarCompletesPuzzle(st[12]);
    assert st[13] == State(Library, 100, i7, f13, 60, SOLUTION, None, 13);
    assert st[14] == State(Library, 100, i14, f14, 60, SOLUTION, None, 14);
    assert st[15] == State(Courtyard, 100, i14, f14, 60, SOLUTION, None, 15);
    assert st[16] == State(Courtyard, 100, i14, f16, 60, SOLUTION, None, 16);
    assert st[17] == State(Crypt, 100, i14, f17, 60, SOLUTION, None, 17);
    assert st[18] == State(Crypt, 85, i14, f17, 40, SOLUTION, None, 18);
    assert st[19] == State(Crypt, 70, i14, f17, 20, SOLUTION, None, 19);
    assert st[20] == State(Crypt, 70, i14, f17, 0, SOLUTION, Some(CombatVictory), 20);
  }
}
