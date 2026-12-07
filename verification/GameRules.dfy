// GameRules.dfy - formal model of the authoritative rules engine
// (backend/engine/rules.py) for Mysterious Castle: The Curse of Morvane (v3,
// docs/expansion_rules.md): three storeys, eighteen locations, seven doors, the
// three fragments of the truth, the Hollow Knight, the stone guardians, Sir
// Aldric's confession and verdict, the three seals and four endings.
//
// The model has every flag of state.py ALL_FLAGS, the four HP values (player,
// Shadow, Hollow Knight, stone guardians), the inventory, the braziers, the set
// of books read (found_contradiction depends on it), the ending and the turn;
// every action of NPC_ACTIONS and WORLD_ACTIONS with the engine's preconditions
// and effects; the adjacency, the doors (sides, keys, conditions) and the endings.
//
// What is VERIFIED here (by Dafny/Z3, for every state and every action):
//   * Inv - the state invariant of the rules contract (S10), in seven groups:
//     bounds, reachability, doors, item sources, story (the Hollow Knight, the
//     guardians, Sir Aldric, the memory, the seals), progress and endings - holds
//     initially and is preserved by every action from every actor, including
//     any action an AI component might propose (DoPreservesInv, StepPreservesInv,
//     RunPreservesInv, ReachableStatesAreValid). Inv implies the engine's
//     check_invariants and is stronger (two-way item sources, door order,
//     progress strengthenings).
//   * Transition safety: progress flags are monotonic, the Shadow, the Hollow
//     Knight and the stone guardians never heal, turns advance by exactly one,
//     nothing happens after an ending, rejected or unauthorized actions leave
//     the state unchanged, no reward is granted twice, at most one item is
//     gained per step, the keys and the three fragments of the truth are never
//     lost, and each victory comes only from its own action (TransitionSafety).
//   * Authority: an NPC actor can only cause its own actions; no NPC moves the
//     player, opens a door, lights a seal or reads a book; Tomas, Elowen and the
//     Hollow Knight never change the inventory; the player alone (without the
//     NPCs) can never obtain the iron key, Sir Aldric's trust, confession or
//     verdict, Tomas's hints, the Hollow Knight's redemption, Corvin's trust or
//     the peaceful ending (NpcAuthority, PlayerAloneNeverGetsIronKey,
//     PlayerAloneNeverGetsNpcFlags, PlayerAloneNeverMakesPeace).
//   * Endings: endings are absorbing; each ending implies its conditions, e.g.
//     a peaceful victory implies all three seals, an act of mercy and the rune
//     spent; standing on a level implies the levels above it were cleared
//     (EndingIsAbsorbing, EndingConditions, ReachableEndingConditions,
//     Consequences).
//   * Winnability: concrete runs from a new game reach each of the three
//     victories, every step accepted (PeacefulRouteWins, CombatRouteWins,
//     VigilRouteWins). The routes are proved in segments of at most seven steps
//     joined by RunConcat, so that verification stays fast.
//
// What is NOT verified: that the Python engine implements this model. That link
// is *tested* (tests/test_dafny_differential.py runs random action sequences
// and the three routes through this model compiled to Python and through the
// real engine, compares the results, and checks these world tables against
// content/world.json). Text, reasons, effects, NPC memory, history, quests,
// notes (except which books were read), saves and the server are not modelled.
module GameRules {

  // ------------------------------------------------------------------ world
  datatype Loc =
    // Level I, the ground floor
    | Gate | Barracks | Courtyard | Library | Chapel | EastStair
    // Level II, the upper floor
    | RoyalGallery | RoyalHall | Bedchamber | AlchemyLab | HallOfMemories | ThroneRoom | HiddenStair
    // Level III, underground
    | Catacombs | LostSouls | GuardiansHall | Crypt | HeartChamber
  datatype Item = IronKey | BrassKey | Potion | Rune | Journal | Crystal | Decree
  datatype Npc = Aldric | Tomas | Elowen | Shadow | HollowKnight
  datatype Door = CourtyardGate | LibraryDoor | StairSeal | HiddenDoor | ChapelTrapdoor | PrisonGate | HeartDoor
  datatype Brazier = Sun | Moon | Star
  // JournalText and DecreeText are the two readable fragments (read anywhere once held).
  datatype Book = Chronicle | HollowNight | VigilVerse | GuardRoll | GuardOath | WatchLog | BookOfTheLost
                | IsoldePortrait | LabNotes | JournalText | DecreeText
  datatype Vial = Silver | Crimson | Violet
  datatype Seal = Truth | Courage | Mercy
  // Answers to the Seal of Truth ("Who brought the night upon Morvane?"); NoAnswer when none is given.
  datatype Answer = NoAnswer | AnswerCorvin | AnswerCouncil | AnswerAldric
  datatype Ending = Peaceful | CombatVictory | EternalGuardian | Defeat
  // Every flag of state.py ALL_FLAGS (the names are the CamelCase of the engine ids).
  datatype Flag =
    | MetAldric | MetTomas | MetElowen | MetShadow
    | KnightTrust | KeyStolen
    | GateOpen | VisitedCourtyard
    | TomasHint | FountainSearched | ChestOpened
    | LibraryOpen | VisitedLibrary | KnowsBrazierOrder
    | ReliquaryOpen | RuneTaken
    | VisitedCrypt
    | MetHollowKnight
    | VisitedBarracks | VisitedChapel | VisitedEastStair
    | VisitedRoyalGallery | VisitedRoyalHall | VisitedBedchamber | VisitedAlchemyLab
    | VisitedHallOfMemories | VisitedThroneRoom | VisitedHiddenStair
    | VisitedCatacombs | VisitedLostSouls | VisitedGuardiansHall | VisitedHeartChamber
    | StairOpen | HiddenOpen | ShortcutOpen | PrisonOpen | HeartOpen
    | FoundContradiction | KnowsKnightName | KnowsGuardOath | KnowsLostNames | ReadPortrait | KnowsReagent
    | DeskSearched | CrystalAwakened | ShelfSearched | MemorySeen | DecreeTaken
    | HollowKnightRedeemed | AldricConfessed | AldricForgiven | AldricCondemned | AldricEnlisted
    | TomasPassageHint
    | OathRecited | GuardiansOvercome | SoulsRemembered | CorvinUnderstood
    | SealTruth | SealCourage | SealMercy | HeartDestroyed | VigilTaken
    | AldricOffended            // the only flag that may be cleared again
  datatype Option<T> = None | Some(value: T)

  datatype Actor = Player | NpcActor(npc: Npc)

  datatype Action =
    // world actions (the player)
    | TalkTo(npc: Npc) | EnterArea(area: Loc) | OpenDoor(door: Door)
    | SearchFountain | OpenChest | ReadBook(book: Book) | LightBrazier(brazier: Brazier)
    | TakeRune | DrinkPotion | FightShadow
    | SearchDesk | UseReagent(vial: Vial) | SearchShelf | ViewMemory | FightHollowKnight | TakeDecree
    | FightGuardians | ReciteOath | RememberSouls | ActivateSeal(seal: Seal, answer: Answer)
    | DestroyHeart | TakeUpVigil
    // NPC actions (proposed by the dialogue workflow)
    | GiveIronKey | StealKey | OffendAldric | ForgivePlayer
    | AldricConfesses | ForgiveAldric | CondemnAldric | EnlistAldric
    | RevealFountainHint | RevealPassage | RevealBrazierOrder
    | HollowKnightRemembers | NegotiateShadow | AcknowledgeSacrifice

  const MAX_HEALTH: int := 100
  const SHADOW_MAX_HP: int := 60
  const HOLLOW_KNIGHT_MAX_HP: int := 60
  const GUARDIANS_MAX_HP: int := 40
  const POTION_HEAL: int := 30
  const STEAL_DAMAGE: int := 10
  const PLAYER_ATTACK: int := 20
  const SHADOW_ATTACK: int := 15
  const KNIGHT_ATTACK: int := 12
  const GUARDIAN_ATTACK: int := 10
  const REAGENT_DAMAGE: int := 10
  const FAILED_PEACE_DAMAGE: int := 15
  const SOLUTION: seq<Brazier> := [Sun, Moon, Star]
  const VIAL_SOLUTION: Vial := Silver
  const TRUTH_ANSWER: Answer := AnswerCouncil

  // `read` is the set of books read so far (the engine's `book:<id>` notes); found_contradiction depends on it.
  datatype State = State(loc: Loc, health: int, inv: seq<Item>, flags: set<Flag>,
                         shadowHp: int, knightHp: int, guardiansHp: int,
                         lit: seq<Brazier>, read: set<Book>, ending: Option<Ending>, turn: nat)

  function Init(): State {
    State(Gate, MAX_HEALTH, [], {}, SHADOW_MAX_HP, HOLLOW_KNIGHT_MAX_HP, GUARDIANS_MAX_HP, [], {}, None, 0)
  }

  predicate Has(s: State, i: Item) { i in s.inv }
  predicate F(s: State, f: Flag) { f in s.flags }
  function Max(a: int, b: int): int { if a >= b then a else b }
  function Min(a: int, b: int): int { if a <= b then a else b }

  predicate NoDup<T(==)>(xs: seq<T>) { forall i, j :: 0 <= i < j < |xs| ==> xs[i] != xs[j] }

  function Remove<T(==)>(xs: seq<T>, x: T): seq<T> {
    if |xs| == 0 then [] else if xs[0] == x then Remove(xs[1..], x) else [xs[0]] + Remove(xs[1..], x)
  }

  // --------------------------------------------------------- world tables
  // Each table mirrors content/world.json; tests/test_dafny_differential.py checks them against it.
  function NpcLoc(n: Npc): Loc {
    match n
    case Aldric => Gate case Tomas => Courtyard case Elowen => Library case Shadow => Crypt
    case HollowKnight => ThroneRoom
  }
  function MetFlag(n: Npc): Flag {
    match n
    case Aldric => MetAldric case Tomas => MetTomas case Elowen => MetElowen case Shadow => MetShadow
    case HollowKnight => MetHollowKnight
  }
  function DoorFlag(d: Door): Flag {
    match d
    case CourtyardGate => GateOpen case LibraryDoor => LibraryOpen case StairSeal => StairOpen
    case HiddenDoor => HiddenOpen case ChapelTrapdoor => ShortcutOpen case PrisonGate => PrisonOpen
    case HeartDoor => HeartOpen
  }
  function DoorSideA(d: Door): Loc {
    match d
    case CourtyardGate => Gate case LibraryDoor => Courtyard case StairSeal => Courtyard
    case HiddenDoor => ThroneRoom case ChapelTrapdoor => Chapel case PrisonGate => GuardiansHall
    case HeartDoor => Crypt
  }
  function DoorSideB(d: Door): Loc {
    match d
    case CourtyardGate => Courtyard case LibraryDoor => Library case StairSeal => EastStair
    case HiddenDoor => HiddenStair case ChapelTrapdoor => Catacombs case PrisonGate => Crypt
    case HeartDoor => HeartChamber
  }
  // world.json doors.*.open_from: four doors open from one side only.
  predicate OpensFrom(d: Door, l: Loc) {
    match d
    case CourtyardGate => l == Gate || l == Courtyard
    case LibraryDoor => l == Courtyard || l == Library
    case StairSeal => l == Courtyard || l == EastStair
    case HiddenDoor => l == ThroneRoom
    case ChapelTrapdoor => l == Catacombs
    case PrisonGate => l == GuardiansHall
    case HeartDoor => l == Crypt
  }
  // world.json doors.*.requires_items
  predicate DoorItemsHeld(s: State, d: Door) {
    match d
    case CourtyardGate => Has(s, IronKey)
    case LibraryDoor => Has(s, BrassKey)
    case StairSeal => Has(s, Rune)
    case HiddenDoor => Evidence(s)
    case ChapelTrapdoor => true
    case PrisonGate => true
    case HeartDoor => true
  }
  // world.json doors.*.condition (rules.py DOOR_CONDITIONS)
  predicate DoorCondition(s: State, d: Door) {
    match d
    case CourtyardGate => true
    case LibraryDoor => true
    case StairSeal => true
    case HiddenDoor => HasVerdict(s)                                         // aldric_verdict
    case ChapelTrapdoor => true
    case PrisonGate => F(s, GuardiansOvercome)                                // guardians_overcome
    case HeartDoor => s.shadowHp == 0 || (F(s, SealTruth) && F(s, SealCourage)) // shadow_defeated_or_truth_and_courage
  }
  // world.json locations.*.neighbors, one direction per link (Adjacent is symmetric).
  predicate Link(a: Loc, b: Loc) {
    (a == Gate && b == Courtyard) || (a == Gate && b == Barracks)
    || (a == Courtyard && b == Library) || (a == Courtyard && b == Chapel) || (a == Courtyard && b == EastStair)
    || (a == Chapel && b == Catacombs) || (a == EastStair && b == RoyalGallery)
    || (a == RoyalGallery && b == RoyalHall) || (a == RoyalGallery && b == AlchemyLab)
    || (a == RoyalGallery && b == HallOfMemories) || (a == RoyalGallery && b == ThroneRoom)
    || (a == RoyalHall && b == Bedchamber) || (a == ThroneRoom && b == HiddenStair)
    || (a == HiddenStair && b == Catacombs) || (a == Catacombs && b == LostSouls)
    || (a == Catacombs && b == GuardiansHall) || (a == GuardiansHall && b == Crypt)
    || (a == Crypt && b == HeartChamber)
  }
  predicate Adjacent(a: Loc, b: Loc) { Link(a, b) || Link(b, a) }
  function DoorBetween(a: Loc, b: Loc): Option<Door> {
    if (a == Gate && b == Courtyard) || (a == Courtyard && b == Gate) then Some(CourtyardGate)
    else if (a == Courtyard && b == Library) || (a == Library && b == Courtyard) then Some(LibraryDoor)
    else if (a == Courtyard && b == EastStair) || (a == EastStair && b == Courtyard) then Some(StairSeal)
    else if (a == ThroneRoom && b == HiddenStair) || (a == HiddenStair && b == ThroneRoom) then Some(HiddenDoor)
    else if (a == Chapel && b == Catacombs) || (a == Catacombs && b == Chapel) then Some(ChapelTrapdoor)
    else if (a == GuardiansHall && b == Crypt) || (a == Crypt && b == GuardiansHall) then Some(PrisonGate)
    else if (a == Crypt && b == HeartChamber) || (a == HeartChamber && b == Crypt) then Some(HeartDoor)
    else None
  }
  // The engine sets visited_<area> only for the areas that have such a flag (not the castle gate).
  function VisitFlag(l: Loc): Option<Flag> {
    match l
    case Gate => None
    case Barracks => Some(VisitedBarracks) case Courtyard => Some(VisitedCourtyard)
    case Library => Some(VisitedLibrary) case Chapel => Some(VisitedChapel) case EastStair => Some(VisitedEastStair)
    case RoyalGallery => Some(VisitedRoyalGallery) case RoyalHall => Some(VisitedRoyalHall)
    case Bedchamber => Some(VisitedBedchamber) case AlchemyLab => Some(VisitedAlchemyLab)
    case HallOfMemories => Some(VisitedHallOfMemories) case ThroneRoom => Some(VisitedThroneRoom)
    case HiddenStair => Some(VisitedHiddenStair) case Catacombs => Some(VisitedCatacombs)
    case LostSouls => Some(VisitedLostSouls) case GuardiansHall => Some(VisitedGuardiansHall)
    case Crypt => Some(VisitedCrypt) case HeartChamber => Some(VisitedHeartChamber)
  }
  function Level(l: Loc): int {
    match l
    case Gate => 1 case Barracks => 1 case Courtyard => 1 case Library => 1 case Chapel => 1 case EastStair => 1
    case RoyalGallery => 2 case RoyalHall => 2 case Bedchamber => 2 case AlchemyLab => 2
    case HallOfMemories => 2 case ThroneRoom => 2 case HiddenStair => 2
    case Catacombs => 3 case LostSouls => 3 case GuardiansHall => 3 case Crypt => 3 case HeartChamber => 3
  }
  // Documents are read where they lie; the two readable fragments anywhere once held (world.json books).
  predicate CanRead(s: State, b: Book) {
    match b
    case Chronicle => s.loc == Library case HollowNight => s.loc == Library case VigilVerse => s.loc == Library
    case GuardRoll => s.loc == Barracks case GuardOath => s.loc == Barracks case WatchLog => s.loc == Barracks
    case BookOfTheLost => s.loc == Chapel case IsoldePortrait => s.loc == RoyalHall
    case LabNotes => s.loc == AlchemyLab
    case JournalText => Has(s, Journal) case DecreeText => Has(s, Decree)
  }
  // rules.py BOOK_FLAGS
  function BookFlag(b: Book): Option<Flag> {
    match b
    case VigilVerse => Some(KnowsBrazierOrder) case GuardRoll => Some(KnowsKnightName)
    case GuardOath => Some(KnowsGuardOath) case BookOfTheLost => Some(KnowsLostNames)
    case IsoldePortrait => Some(ReadPortrait) case LabNotes => Some(KnowsReagent)
    case Chronicle => None case HollowNight => None case WatchLog => None
    case JournalText => None case DecreeText => None
  }
  function SealLoc(x: Seal): Loc { match x case Truth => Catacombs case Courage => GuardiansHall case Mercy => LostSouls }
  function SealFlag(x: Seal): Flag { match x case Truth => SealTruth case Courage => SealCourage case Mercy => SealMercy }

  // ---------------------------------------------------------- derived facts
  // The three fragments of the truth are held (rules.py has_evidence).
  predicate Evidence(s: State) { Has(s, Journal) && Has(s, Crystal) && Has(s, Decree) }
  predicate HasVerdict(s: State) { F(s, AldricForgiven) || F(s, AldricCondemned) || F(s, AldricEnlisted) }
  predicate OneVerdict(s: State) {
    !(F(s, AldricForgiven) && F(s, AldricCondemned)) && !(F(s, AldricForgiven) && F(s, AldricEnlisted))
    && !(F(s, AldricCondemned) && F(s, AldricEnlisted))
  }
  // One act of mercy: the Hollow Knight redeemed, or Sir Aldric forgiven or enlisted (rules.py mercy_shown).
  predicate MercyShown(s: State) { F(s, HollowKnightRedeemed) || F(s, AldricForgiven) || F(s, AldricEnlisted) }
  predicate AllSeals(s: State) { F(s, SealTruth) && F(s, SealCourage) && F(s, SealMercy) }
  predicate SealReady(s: State, x: Seal, ans: Answer) {
    match x
    case Truth => Evidence(s) && F(s, MemorySeen) && ans == TRUTH_ANSWER
    case Courage => F(s, GuardiansOvercome)
    case Mercy => F(s, SoulsRemembered) && F(s, CorvinUnderstood) && MercyShown(s)
  }
  // Reachability (rules.py LOCATION_REQUIRES): the door flags every path from the start to l crosses.
  predicate UpperOpen(s: State) { F(s, GateOpen) && F(s, StairOpen) }
  predicate LowerOpen(s: State) { UpperOpen(s) && F(s, HiddenOpen) }
  predicate PathOpen(s: State, l: Loc) {
    match l
    case Gate => true
    case Barracks => true
    case Courtyard => F(s, GateOpen)
    case Chapel => F(s, GateOpen)
    case Library => F(s, GateOpen) && F(s, LibraryOpen)
    case EastStair => UpperOpen(s)
    case RoyalGallery => UpperOpen(s)
    case RoyalHall => UpperOpen(s)
    case Bedchamber => UpperOpen(s)
    case AlchemyLab => UpperOpen(s)
    case HallOfMemories => UpperOpen(s)
    case ThroneRoom => UpperOpen(s)
    case HiddenStair => LowerOpen(s)
    case Catacombs => LowerOpen(s)
    case LostSouls => LowerOpen(s)
    case GuardiansHall => LowerOpen(s)
    case Crypt => LowerOpen(s) && F(s, PrisonOpen)
    case HeartChamber => LowerOpen(s) && F(s, PrisonOpen) && F(s, HeartOpen)
  }
  // A visited place was reachable when it was visited (doors never close).
  predicate VisitedOk(s: State, l: Loc) {
    VisitFlag(l).Some? && F(s, VisitFlag(l).value) ==> PathOpen(s, l)
  }

  // --------------------------------------------------------- authorization
  // Mirrors NPC_ACTIONS / WORLD_ACTIONS in rules.py (every action is listed: no default case).
  function Owner(a: Action): Option<Npc> {
    match a
    case GiveIronKey => Some(Aldric) case StealKey => Some(Aldric)
    case OffendAldric => Some(Aldric) case ForgivePlayer => Some(Aldric)
    case AldricConfesses => Some(Aldric) case ForgiveAldric => Some(Aldric)
    case CondemnAldric => Some(Aldric) case EnlistAldric => Some(Aldric)
    case RevealFountainHint => Some(Tomas) case RevealPassage => Some(Tomas)
    case RevealBrazierOrder => Some(Elowen)
    case HollowKnightRemembers => Some(HollowKnight) case FightHollowKnight => Some(HollowKnight)
    case NegotiateShadow => Some(Shadow) case FightShadow => Some(Shadow) case AcknowledgeSacrifice => Some(Shadow)
    case TalkTo(_) => None case EnterArea(_) => None case OpenDoor(_) => None
    case SearchFountain => None case OpenChest => None case ReadBook(_) => None case LightBrazier(_) => None
    case TakeRune => None case DrinkPotion => None
    case SearchDesk => None case UseReagent(_) => None case SearchShelf => None case ViewMemory => None
    case TakeDecree => None case FightGuardians => None case ReciteOath => None case RememberSouls => None
    case ActivateSeal(_, _) => None case DestroyHeart => None case TakeUpVigil => None
  }
  predicate WorldAction(a: Action) {
    match a
    case TalkTo(_) => true case EnterArea(_) => true case OpenDoor(_) => true
    case SearchFountain => true case OpenChest => true case ReadBook(_) => true case LightBrazier(_) => true
    case TakeRune => true case DrinkPotion => true case FightShadow => true
    case SearchDesk => true case UseReagent(_) => true case SearchShelf => true case ViewMemory => true
    case FightHollowKnight => true case TakeDecree => true case FightGuardians => true case ReciteOath => true
    case RememberSouls => true case ActivateSeal(_, _) => true case DestroyHeart => true case TakeUpVigil => true
    case GiveIronKey => false case StealKey => false case OffendAldric => false case ForgivePlayer => false
    case AldricConfesses => false case ForgiveAldric => false case CondemnAldric => false case EnlistAldric => false
    case RevealFountainHint => false case RevealPassage => false case RevealBrazierOrder => false
    case HollowKnightRemembers => false case NegotiateShadow => false case AcknowledgeSacrifice => false
  }
  predicate Authorized(actor: Actor, a: Action) {
    match actor
    case Player => WorldAction(a)
    case NpcActor(n) => Owner(a) == Some(n)
  }

  // ------------------------------------------------------------- invariant
  // The engine's check_invariants (rules.py) is implied by Inv; Inv is stronger (the item sources are
  // two-way, and InvProgress and the door order are inductive strengthenings that exist only here).
  opaque predicate InvBounds(s: State) {
    0 <= s.health <= MAX_HEALTH && 0 <= s.shadowHp <= SHADOW_MAX_HP
    && 0 <= s.knightHp <= HOLLOW_KNIGHT_MAX_HP && 0 <= s.guardiansHp <= GUARDIANS_MAX_HP
    // inventory holds each item at most once
    && NoDup(s.inv)
  }

  // Reachability: you can only stand, or have stood, where the doors allow.
  opaque predicate InvReach(s: State) {
    PathOpen(s, s.loc)
    && (VisitFlag(s.loc).Some? ==> F(s, VisitFlag(s.loc).value))
    && VisitedOk(s, Barracks) && VisitedOk(s, Courtyard) && VisitedOk(s, Library) && VisitedOk(s, Chapel)
    && VisitedOk(s, EastStair) && VisitedOk(s, RoyalGallery) && VisitedOk(s, RoyalHall) && VisitedOk(s, Bedchamber)
    && VisitedOk(s, AlchemyLab) && VisitedOk(s, HallOfMemories) && VisitedOk(s, ThroneRoom)
    && VisitedOk(s, HiddenStair) && VisitedOk(s, Catacombs) && VisitedOk(s, LostSouls)
    && VisitedOk(s, GuardiansHall) && VisitedOk(s, Crypt) && VisitedOk(s, HeartChamber)
  }

  // Doors open only under their rule, and in order (keys and fragments are never lost).
  opaque predicate InvDoors(s: State) {
    (F(s, GateOpen) ==> Has(s, IronKey))
    && (F(s, LibraryOpen) ==> Has(s, BrassKey))
    && (F(s, StairOpen) ==> F(s, RuneTaken))
    && (F(s, HiddenOpen) ==> Evidence(s) && HasVerdict(s))
    && (F(s, PrisonOpen) ==> F(s, GuardiansOvercome))
    && (F(s, HeartOpen) ==> s.shadowHp == 0 || (F(s, SealTruth) && F(s, SealCourage)))
    && (F(s, ShortcutOpen) ==> F(s, VisitedCatacombs))
    && (F(s, LibraryOpen) || F(s, StairOpen) ==> F(s, GateOpen))
    && (F(s, HiddenOpen) ==> F(s, StairOpen))
    && (F(s, PrisonOpen) ==> F(s, HiddenOpen))
    && (F(s, HeartOpen) ==> F(s, PrisonOpen))
  }

  // Each item has exactly one source (the potion two, each once); the puzzles.
  opaque predicate InvItems(s: State) {
    (Has(s, IronKey) <==> F(s, KnightTrust) || F(s, KeyStolen))
    && (Has(s, BrassKey) <==> F(s, FountainSearched))
    && (Has(s, Potion) ==> F(s, ChestOpened) || F(s, ShelfSearched))
    && (Has(s, Rune) ==> F(s, RuneTaken))
    && (F(s, RuneTaken) ==> F(s, ReliquaryOpen))
    && (Has(s, Journal) <==> F(s, DeskSearched))
    && (F(s, DeskSearched) ==> F(s, ReadPortrait))
    && (Has(s, Crystal) <==> F(s, CrystalAwakened))
    && (Has(s, Decree) <==> F(s, DecreeTaken))
    && (F(s, DecreeTaken) ==> s.knightHp == 0 || F(s, HollowKnightRedeemed))
    // lit braziers always form a prefix of the solution
    && s.lit <= SOLUTION
    && (F(s, ReliquaryOpen) ==> s.lit == SOLUTION)
    // the contradiction is found exactly when both accounts of the Hollow Night have been read
    && (F(s, FoundContradiction) <==> Chronicle in s.read && HollowNight in s.read)
  }

  // The Hollow Knight, the stone guardians, Sir Aldric, the memory and the seals.
  opaque predicate InvStory(s: State) {
    (F(s, HollowKnightRedeemed) ==> s.knightHp > 0 && F(s, KnowsKnightName) && F(s, MemorySeen))
    && (F(s, GuardiansOvercome) <==> s.guardiansHp == 0 || F(s, OathRecited))
    && (F(s, OathRecited) ==> F(s, KnowsGuardOath))
    && OneVerdict(s)
    && (HasVerdict(s) ==> F(s, AldricConfessed))
    && (F(s, AldricConfessed) ==> Evidence(s))
    && (F(s, AldricEnlisted) ==> F(s, KnowsGuardOath))
    && (F(s, MemorySeen) ==> Has(s, Crystal))
    && (F(s, CorvinUnderstood) ==> F(s, MemorySeen))
    && (F(s, SealTruth) ==> Evidence(s) && F(s, MemorySeen))
    && (F(s, SealCourage) ==> F(s, GuardiansOvercome))
    && (F(s, SealMercy) ==> F(s, SoulsRemembered) && F(s, CorvinUnderstood) && MercyShown(s))
    && (F(s, SoulsRemembered) ==> F(s, KnowsLostNames))
  }

  // Inductive strengthening: what can only be earned behind a door implies that door.
  opaque predicate InvProgress(s: State) {
    ((F(s, MetTomas) || F(s, TomasHint) || F(s, FountainSearched) || F(s, ChestOpened) || F(s, TomasPassageHint)
      || F(s, KnowsLostNames)) ==> F(s, GateOpen))
    && ((F(s, MetElowen) || F(s, KnowsBrazierOrder) || F(s, ReliquaryOpen) || F(s, FoundContradiction))
        ==> F(s, LibraryOpen))
    && ((F(s, MetHollowKnight) || F(s, ReadPortrait) || F(s, KnowsReagent) || F(s, DeskSearched)
         || F(s, CrystalAwakened) || F(s, ShelfSearched) || F(s, MemorySeen) || F(s, DecreeTaken)
         || F(s, HollowKnightRedeemed) || s.knightHp < HOLLOW_KNIGHT_MAX_HP) ==> F(s, StairOpen))
    && ((F(s, SoulsRemembered) || F(s, OathRecited) || F(s, GuardiansOvercome) || s.guardiansHp < GUARDIANS_MAX_HP
         || F(s, SealTruth) || F(s, SealCourage) || F(s, SealMercy)) ==> F(s, HiddenOpen))
    && ((F(s, MetShadow) || F(s, CorvinUnderstood) || s.shadowHp < SHADOW_MAX_HP) ==> F(s, PrisonOpen))
    && ((F(s, HeartDestroyed) || F(s, VigilTaken)) ==> F(s, HeartOpen))
  }

  // Endings only under their conditions.
  opaque predicate InvEndings(s: State) {
    (s.ending == Some(Peaceful) ==> AllSeals(s) && F(s, RuneTaken) && !Has(s, Rune) && s.shadowHp > 0)
    && (s.ending == Some(CombatVictory) <==> F(s, HeartDestroyed))
    && (F(s, HeartDestroyed) ==> s.shadowHp == 0)
    && (s.ending == Some(EternalGuardian) <==> F(s, VigilTaken))
    && (F(s, VigilTaken) ==> F(s, SealTruth) && F(s, SealCourage) && F(s, CorvinUnderstood) && s.shadowHp > 0)
    && (s.ending == Some(Defeat) <==> s.health == 0)
  }

  predicate Inv(s: State) {
    InvBounds(s) && InvReach(s) && InvDoors(s) && InvItems(s) && InvStory(s) && InvProgress(s) && InvEndings(s)
  }

  // ----------------------------------------------------------- transitions
  predicate Pre(s: State, a: Action) {
    s.ending.None? &&
    match a
    case TalkTo(n) => NpcLoc(n) == s.loc
    case EnterArea(area) =>
      area != s.loc && Adjacent(s.loc, area)
      && (DoorBetween(s.loc, area).None? || F(s, DoorFlag(DoorBetween(s.loc, area).value)))
    case OpenDoor(d) =>
      (s.loc == DoorSideA(d) || s.loc == DoorSideB(d)) && !F(s, DoorFlag(d)) && OpensFrom(d, s.loc)
      && DoorItemsHeld(s, d) && DoorCondition(s, d)
    case SearchFountain => s.loc == Courtyard && !F(s, FountainSearched)
    // the engine has no explicit potion check here: a second potion is refused by its rollback (inventory_unique)
    case OpenChest => s.loc == Courtyard && !F(s, ChestOpened) && !Has(s, Potion)
    case ReadBook(b) => CanRead(s, b)
    case LightBrazier(b) => s.loc == Library && !F(s, ReliquaryOpen) && b !in s.lit
    case TakeRune => s.loc == Library && F(s, ReliquaryOpen) && !F(s, RuneTaken)
    case DrinkPotion => Has(s, Potion) && s.health < MAX_HEALTH
    case FightShadow => s.loc == Crypt && s.shadowHp > 0
    case SearchDesk => s.loc == Bedchamber && !F(s, DeskSearched) && F(s, ReadPortrait)
    case UseReagent(_) => s.loc == AlchemyLab && !F(s, CrystalAwakened)
    case SearchShelf => s.loc == AlchemyLab && !F(s, ShelfSearched) && !Has(s, Potion)
    case ViewMemory => s.loc == HallOfMemories && Has(s, Crystal) && !F(s, MemorySeen)
    case FightHollowKnight => s.loc == ThroneRoom && !F(s, HollowKnightRedeemed) && s.knightHp > 0
    case TakeDecree => s.loc == ThroneRoom && !F(s, DecreeTaken) && (s.knightHp == 0 || F(s, HollowKnightRedeemed))
    case FightGuardians => s.loc == GuardiansHall && !F(s, GuardiansOvercome) && s.guardiansHp > 0
    case ReciteOath => s.loc == GuardiansHall && !F(s, GuardiansOvercome) && F(s, KnowsGuardOath)
    case RememberSouls => s.loc == LostSouls && !F(s, SoulsRemembered) && F(s, KnowsLostNames)
    case ActivateSeal(x, ans) => s.loc == SealLoc(x) && !F(s, SealFlag(x)) && SealReady(s, x, ans)
    case DestroyHeart => s.loc == HeartChamber && s.shadowHp == 0
    case TakeUpVigil =>
      s.loc == HeartChamber && s.shadowHp > 0 && F(s, SealTruth) && F(s, SealCourage) && F(s, CorvinUnderstood)
    case GiveIronKey => s.loc == Gate && !Has(s, IronKey) && !F(s, AldricOffended)
    case StealKey => s.loc == Gate && !Has(s, IronKey)
    case OffendAldric => s.loc == Gate && !F(s, AldricOffended) && !F(s, KnightTrust)
    case ForgivePlayer => s.loc == Gate && F(s, AldricOffended)
    case AldricConfesses => s.loc == Gate && !F(s, AldricConfessed) && Evidence(s)
    case ForgiveAldric => s.loc == Gate && !HasVerdict(s) && F(s, AldricConfessed)
    case CondemnAldric => s.loc == Gate && !HasVerdict(s) && F(s, AldricConfessed)
    case EnlistAldric => s.loc == Gate && !HasVerdict(s) && F(s, AldricConfessed)
    case RevealFountainHint => s.loc == Courtyard && !F(s, TomasHint)
    case RevealPassage => s.loc == Courtyard && !F(s, TomasPassageHint) && Has(s, Decree)
    case RevealBrazierOrder => s.loc == Library && !F(s, KnowsBrazierOrder)
    case HollowKnightRemembers =>
      s.loc == ThroneRoom && !F(s, HollowKnightRedeemed) && s.knightHp > 0
      && F(s, KnowsKnightName) && F(s, MemorySeen)
    case NegotiateShadow => s.loc == Crypt && s.shadowHp > 0
    case AcknowledgeSacrifice => s.loc == Crypt && s.shadowHp > 0 && !F(s, CorvinUnderstood) && F(s, MemorySeen)
  }

  // Reading: a document may teach a flag; both accounts of the Hollow Night together reveal the contradiction.
  function ReadEffect(s: State, b: Book): State {
    var r := s.read + {b};
    var f := if BookFlag(b).Some? then s.flags + {BookFlag(b).value} else s.flags;
    var c := (b == Chronicle || b == HollowNight) && Chronicle in r && HollowNight in r;
    s.(read := r, flags := if c then f + {FoundContradiction} else f)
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
    case ReadBook(b) => ReadEffect(s, b)
    case LightBrazier(b) =>
      var attempt := s.lit + [b];
      if !(attempt <= SOLUTION) then s.(lit := [])                       // wrong order: all flames die
      else if attempt == SOLUTION then s.(lit := attempt, flags := s.flags + {ReliquaryOpen})
      else s.(lit := attempt)
    case TakeRune => s.(flags := s.flags + {RuneTaken}, inv := s.inv + [Rune])
    case DrinkPotion => s.(inv := Remove(s.inv, Potion), health := Min(MAX_HEALTH, s.health + POTION_HEAL))
    case FightShadow =>
      // v3: the Shadow's fall ends nothing by itself; it opens the way to the Heart.
      var hp := Max(0, s.shadowHp - PLAYER_ATTACK);
      if hp > 0 then s.(shadowHp := hp, health := Max(0, s.health - SHADOW_ATTACK)) else s.(shadowHp := hp)
    case SearchDesk => s.(flags := s.flags + {DeskSearched}, inv := s.inv + [Journal])
    case UseReagent(v) =>
      if v == VIAL_SOLUTION then s.(flags := s.flags + {CrystalAwakened}, inv := s.inv + [Crystal])
      else s.(health := Max(0, s.health - REAGENT_DAMAGE))           // a wrong vial; may be retried
    case SearchShelf => s.(flags := s.flags + {ShelfSearched}, inv := s.inv + [Potion])
    case ViewMemory => s.(flags := s.flags + {MemorySeen})
    case FightHollowKnight =>
      var hp := Max(0, s.knightHp - PLAYER_ATTACK);
      if hp > 0 then s.(knightHp := hp, health := Max(0, s.health - KNIGHT_ATTACK)) else s.(knightHp := hp)
    case TakeDecree => s.(flags := s.flags + {DecreeTaken}, inv := s.inv + [Decree])
    case FightGuardians =>
      var hp := Max(0, s.guardiansHp - PLAYER_ATTACK);
      if hp > 0 then s.(guardiansHp := hp, health := Max(0, s.health - GUARDIAN_ATTACK))
      else s.(guardiansHp := hp, flags := s.flags + {GuardiansOvercome})
    case ReciteOath => s.(flags := s.flags + {OathRecited, GuardiansOvercome})
    case RememberSouls => s.(flags := s.flags + {SoulsRemembered})
    case ActivateSeal(x, _) => s.(flags := s.flags + {SealFlag(x)})
    case DestroyHeart => s.(flags := s.flags + {HeartDestroyed}, ending := Some(CombatVictory))
    case TakeUpVigil => s.(flags := s.flags + {VigilTaken}, ending := Some(EternalGuardian))
    case GiveIronKey => s.(inv := s.inv + [IronKey], flags := s.flags + {KnightTrust})
    case StealKey =>
      s.(inv := s.inv + [IronKey], flags := s.flags + {KeyStolen, AldricOffended}, health := Max(0, s.health - STEAL_DAMAGE))
    case OffendAldric => s.(flags := s.flags + {AldricOffended})
    case ForgivePlayer =>
      var f := s.flags - {AldricOffended};
      s.(flags := if KeyStolen in s.flags && KnightTrust !in s.flags then f + {KnightTrust} else f)
    case AldricConfesses => s.(flags := s.flags + {AldricConfessed})
    case ForgiveAldric => s.(flags := s.flags + {AldricForgiven})
    case CondemnAldric => s.(flags := s.flags + {AldricCondemned})
    case EnlistAldric => s.(flags := s.flags + {AldricEnlisted, KnowsGuardOath})   // he teaches the oath
    case RevealFountainHint => s.(flags := s.flags + {TomasHint})
    case RevealPassage => s.(flags := s.flags + {TomasPassageHint})
    case RevealBrazierOrder => s.(flags := s.flags + {KnowsBrazierOrder})
    case HollowKnightRemembers => s.(flags := s.flags + {HollowKnightRedeemed})
    case NegotiateShadow =>
      if AllSeals(s) && Has(s, Rune) then s.(inv := Remove(s.inv, Rune), ending := Some(Peaceful))
      else s.(health := Max(0, s.health - FAILED_PEACE_DAMAGE))
    case AcknowledgeSacrifice => s.(flags := s.flags + {CorvinUnderstood})
  }

  // Ending check (Engine._finish): since v3 only defeat is decided here; the victories are set by
  // their actions (negotiate_shadow, destroy_heart, take_up_vigil).
  function Finish(s: State): State {
    if s.health <= 0 then s.(health := 0, ending := Some(Defeat)) else s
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
  // The invariant groups are opaque: every proof reveals only the groups it needs. That keeps both the
  // translation and the solver fast (an exposed 100-conjunct invariant is re-expanded at every use).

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

  lemma RemoveRemovesOnly<T>(xs: seq<T>, x: T, y: T)
    requires y !in xs
    ensures y !in Remove(xs, x)
    decreases |xs|
  {
    if |xs| > 0 { RemoveRemovesOnly(xs[1..], x, y); }
  }

  lemma RemoveAbsent<T>(xs: seq<T>, x: T)
    requires x !in xs
    ensures Remove(xs, x) == xs
    decreases |xs|
  {
    if |xs| > 0 { RemoveAbsent(xs[1..], x); assert [xs[0]] + xs[1..] == xs; }
  }

  // Removing an item from a known inventory (used by the routes).
  lemma RemoveSplit<T>(a: seq<T>, x: T, b: seq<T>)
    requires x !in a && x !in b
    ensures Remove(a + [x] + b, x) == a + b
    decreases |a|
  {
    if |a| == 0 {
      assert a + [x] + b == [x] + b;
      assert ([x] + b)[1..] == b;
      RemoveAbsent(b, x);
    } else {
      assert (a + [x] + b)[0] == a[0];
      assert (a + [x] + b)[1..] == a[1..] + [x] + b;
      RemoveSplit(a[1..], x, b);
      assert [a[0]] + (a[1..] + b) == a + b;
    }
  }

  lemma InitSatisfiesInv()
    ensures Inv(Init())
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  // The world tables are consistent: every door joins two neighbouring places and opens from one of them.
  lemma DoorsJoinNeighbours(d: Door, l: Loc)
    ensures Adjacent(DoorSideA(d), DoorSideB(d)) && DoorBetween(DoorSideA(d), DoorSideB(d)) == Some(d)
    ensures OpensFrom(d, l) ==> l == DoorSideA(d) || l == DoorSideB(d)
  {}

  // One lemma per action: the effect of an accepted action (followed by the ending check) keeps Inv.
  lemma InvTalkTo(s: State, n: Npc)
    requires Inv(s) && Pre(s, TalkTo(n))
    ensures Inv(Finish(Do(s, TalkTo(n))))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvEnterArea(s: State, area: Loc)
    requires Inv(s) && Pre(s, EnterArea(area))
    ensures Inv(Finish(Do(s, EnterArea(area))))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvOpenDoor(s: State, d: Door)
    requires Inv(s) && Pre(s, OpenDoor(d))
    ensures Inv(Finish(Do(s, OpenDoor(d))))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvSearchFountain(s: State)
    requires Inv(s) && Pre(s, SearchFountain)
    ensures Inv(Finish(Do(s, SearchFountain)))
  {
    reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings();
    NoDupAppend(s.inv, BrassKey);
  }

  lemma InvOpenChest(s: State)
    requires Inv(s) && Pre(s, OpenChest)
    ensures Inv(Finish(Do(s, OpenChest)))
  {
    reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings();
    NoDupAppend(s.inv, Potion);
  }

  lemma InvReadBook(s: State, b: Book)
    requires Inv(s) && Pre(s, ReadBook(b))
    ensures Inv(Finish(Do(s, ReadBook(b))))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvLightBrazier(s: State, b: Brazier)
    requires Inv(s) && Pre(s, LightBrazier(b))
    ensures Inv(Finish(Do(s, LightBrazier(b))))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvTakeRune(s: State)
    requires Inv(s) && Pre(s, TakeRune)
    ensures Inv(Finish(Do(s, TakeRune)))
  {
    reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings();
    NoDupAppend(s.inv, Rune);
  }

  lemma InvDrinkPotion(s: State)
    requires Inv(s) && Pre(s, DrinkPotion)
    ensures Inv(Finish(Do(s, DrinkPotion)))
  {
    reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings();
    RemoveProps(s.inv, Potion);
  }

  lemma InvFightShadow(s: State)
    requires Inv(s) && Pre(s, FightShadow)
    ensures Inv(Finish(Do(s, FightShadow)))
  {
    reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings();
    var hp := Max(0, s.shadowHp - PLAYER_ATTACK);
    if hp > 0 {
      assert Do(s, FightShadow) == s.(shadowHp := hp, health := Max(0, s.health - SHADOW_ATTACK));
    } else {
      assert Do(s, FightShadow) == s.(shadowHp := 0);
    }
  }

  lemma InvSearchDesk(s: State)
    requires Inv(s) && Pre(s, SearchDesk)
    ensures Inv(Finish(Do(s, SearchDesk)))
  {
    reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings();
    NoDupAppend(s.inv, Journal);
  }

  lemma InvUseReagent(s: State, v: Vial)
    requires Inv(s) && Pre(s, UseReagent(v))
    ensures Inv(Finish(Do(s, UseReagent(v))))
  {
    reveal InvBounds(), InvItems(), InvEndings();
    if v == VIAL_SOLUTION {
      NoDupAppend(s.inv, Crystal);
      InvRightVial(s, s.(flags := s.flags + {CrystalAwakened}, inv := s.inv + [Crystal]));
    } else {
      InvWrongVial(s, s.(health := Max(0, s.health - REAGENT_DAMAGE)));
    }
  }

  lemma InvRightVial(s: State, t: State)
    requires Inv(s) && s.loc == AlchemyLab && !F(s, CrystalAwakened) && s.ending.None? && NoDup(t.inv) && t.health > 0
    requires t == s.(flags := s.flags + {CrystalAwakened}, inv := s.inv + [Crystal])
    ensures Inv(Finish(t))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvWrongVial(s: State, t: State)
    requires Inv(s) && s.loc == AlchemyLab && !F(s, CrystalAwakened) && s.ending.None?
    requires t == s.(health := Max(0, s.health - REAGENT_DAMAGE))
    ensures Inv(Finish(t))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvSearchShelf(s: State)
    requires Inv(s) && Pre(s, SearchShelf)
    ensures Inv(Finish(Do(s, SearchShelf)))
  {
    reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings();
    NoDupAppend(s.inv, Potion);
  }

  lemma InvViewMemory(s: State)
    requires Inv(s) && Pre(s, ViewMemory)
    ensures Inv(Finish(Do(s, ViewMemory)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvFightHollowKnight(s: State)
    requires Inv(s) && Pre(s, FightHollowKnight)
    ensures Inv(Finish(Do(s, FightHollowKnight)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvTakeDecree(s: State)
    requires Inv(s) && Pre(s, TakeDecree)
    ensures Inv(Finish(Do(s, TakeDecree)))
  {
    reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings();
    NoDupAppend(s.inv, Decree);
  }

  lemma InvFightGuardians(s: State)
    requires Inv(s) && Pre(s, FightGuardians)
    ensures Inv(Finish(Do(s, FightGuardians)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvReciteOath(s: State)
    requires Inv(s) && Pre(s, ReciteOath)
    ensures Inv(Finish(Do(s, ReciteOath)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvRememberSouls(s: State)
    requires Inv(s) && Pre(s, RememberSouls)
    ensures Inv(Finish(Do(s, RememberSouls)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvActivateSeal(s: State, x: Seal, ans: Answer)
    requires Inv(s) && Pre(s, ActivateSeal(x, ans))
    ensures Inv(Finish(Do(s, ActivateSeal(x, ans))))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvDestroyHeart(s: State)
    requires Inv(s) && Pre(s, DestroyHeart)
    ensures Inv(Finish(Do(s, DestroyHeart)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvTakeUpVigil(s: State)
    requires Inv(s) && Pre(s, TakeUpVigil)
    ensures Inv(Finish(Do(s, TakeUpVigil)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvGiveIronKey(s: State)
    requires Inv(s) && Pre(s, GiveIronKey)
    ensures Inv(Finish(Do(s, GiveIronKey)))
  {
    reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings();
    NoDupAppend(s.inv, IronKey);
  }

  lemma InvStealKey(s: State)
    requires Inv(s) && Pre(s, StealKey)
    ensures Inv(Finish(Do(s, StealKey)))
  {
    reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings();
    NoDupAppend(s.inv, IronKey);
  }

  lemma InvOffendAldric(s: State)
    requires Inv(s) && Pre(s, OffendAldric)
    ensures Inv(Finish(Do(s, OffendAldric)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvForgivePlayer(s: State)
    requires Inv(s) && Pre(s, ForgivePlayer)
    ensures Inv(Finish(Do(s, ForgivePlayer)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvAldricConfesses(s: State)
    requires Inv(s) && Pre(s, AldricConfesses)
    ensures Inv(Finish(Do(s, AldricConfesses)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvForgiveAldric(s: State)
    requires Inv(s) && Pre(s, ForgiveAldric)
    ensures Inv(Finish(Do(s, ForgiveAldric)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvCondemnAldric(s: State)
    requires Inv(s) && Pre(s, CondemnAldric)
    ensures Inv(Finish(Do(s, CondemnAldric)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvEnlistAldric(s: State)
    requires Inv(s) && Pre(s, EnlistAldric)
    ensures Inv(Finish(Do(s, EnlistAldric)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvRevealFountainHint(s: State)
    requires Inv(s) && Pre(s, RevealFountainHint)
    ensures Inv(Finish(Do(s, RevealFountainHint)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvRevealPassage(s: State)
    requires Inv(s) && Pre(s, RevealPassage)
    ensures Inv(Finish(Do(s, RevealPassage)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvRevealBrazierOrder(s: State)
    requires Inv(s) && Pre(s, RevealBrazierOrder)
    ensures Inv(Finish(Do(s, RevealBrazierOrder)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvHollowKnightRemembers(s: State)
    requires Inv(s) && Pre(s, HollowKnightRemembers)
    ensures Inv(Finish(Do(s, HollowKnightRemembers)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma InvNegotiateShadow(s: State)
    requires Inv(s) && Pre(s, NegotiateShadow)
    ensures Inv(Finish(Do(s, NegotiateShadow)))
  {
    reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings();
    RemoveProps(s.inv, Rune);
  }

  lemma InvAcknowledgeSacrifice(s: State)
    requires Inv(s) && Pre(s, AcknowledgeSacrifice)
    ensures Inv(Finish(Do(s, AcknowledgeSacrifice)))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  // (a) Every accepted action preserves the invariant.
  lemma DoPreservesInv(s: State, a: Action)
    requires Inv(s) && Pre(s, a)
    ensures Inv(Finish(Do(s, a)))
  {
    match a
    case TalkTo(n) => InvTalkTo(s, n);
    case EnterArea(area) => InvEnterArea(s, area);
    case OpenDoor(d) => InvOpenDoor(s, d);
    case SearchFountain => InvSearchFountain(s);
    case OpenChest => InvOpenChest(s);
    case ReadBook(b) => InvReadBook(s, b);
    case LightBrazier(b) => InvLightBrazier(s, b);
    case TakeRune => InvTakeRune(s);
    case DrinkPotion => InvDrinkPotion(s);
    case FightShadow => InvFightShadow(s);
    case SearchDesk => InvSearchDesk(s);
    case UseReagent(v) => InvUseReagent(s, v);
    case SearchShelf => InvSearchShelf(s);
    case ViewMemory => InvViewMemory(s);
    case FightHollowKnight => InvFightHollowKnight(s);
    case TakeDecree => InvTakeDecree(s);
    case FightGuardians => InvFightGuardians(s);
    case ReciteOath => InvReciteOath(s);
    case RememberSouls => InvRememberSouls(s);
    case ActivateSeal(x, ans) => InvActivateSeal(s, x, ans);
    case DestroyHeart => InvDestroyHeart(s);
    case TakeUpVigil => InvTakeUpVigil(s);
    case GiveIronKey => InvGiveIronKey(s);
    case StealKey => InvStealKey(s);
    case OffendAldric => InvOffendAldric(s);
    case ForgivePlayer => InvForgivePlayer(s);
    case AldricConfesses => InvAldricConfesses(s);
    case ForgiveAldric => InvForgiveAldric(s);
    case CondemnAldric => InvCondemnAldric(s);
    case EnlistAldric => InvEnlistAldric(s);
    case RevealFountainHint => InvRevealFountainHint(s);
    case RevealPassage => InvRevealPassage(s);
    case RevealBrazierOrder => InvRevealBrazierOrder(s);
    case HollowKnightRemembers => InvHollowKnightRemembers(s);
    case NegotiateShadow => InvNegotiateShadow(s);
    case AcknowledgeSacrifice => InvAcknowledgeSacrifice(s);
  }

  lemma InvIgnoresTurn(s: State, n: nat)
    requires Inv(s)
    ensures Inv(s.(turn := n))
  { reveal InvBounds(), InvReach(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings(); }

  lemma StepPreservesInv(s: State, actor: Actor, a: Action)
    requires Inv(s)
    ensures Inv(Apply(s, actor, a).0)
  {
    if Authorized(actor, a) && Pre(s, a) {
      DoPreservesInv(s, a);
      InvIgnoresTurn(Finish(Do(s, a)), s.turn + 1);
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

  // ------------------------------------------------------- transition safety
  // Items with a single source and the flag that records it (rules.py REWARD_FLAGS); the iron key
  // (two sources, one key) and the healing potion (two sources, one potion each) are stated separately.
  function RewardFlag(i: Item): Option<Flag> {
    match i
    case IronKey => None case Potion => None
    case BrassKey => Some(FountainSearched) case Rune => Some(RuneTaken)
    case Journal => Some(DeskSearched) case Crystal => Some(CrystalAwakened) case Decree => Some(DecreeTaken)
  }

  // (b) What one step can and cannot do.
  lemma TransitionSafety(s: State, actor: Actor, a: Action)
    requires Inv(s)
    ensures var (t, ok) := Apply(s, actor, a);
      // rejected or unauthorized actions change nothing; nothing happens after an ending
      (!ok ==> t == s)
      && (!Authorized(actor, a) ==> !ok)
      && (s.ending.Some? ==> !ok && t == s)
      && (ok ==> t.turn == s.turn + 1)
      // progress flags are monotonic (only the mood flag AldricOffended may be cleared)
      && (forall f :: f in s.flags && f != AldricOffended ==> f in t.flags)
      && s.read <= t.read
      // the Shadow, the Hollow Knight and the stone guardians never heal
      && t.shadowHp <= s.shadowHp && t.knightHp <= s.knightHp && t.guardiansHp <= s.guardiansHp
      // no duplicate rewards: a newly gained item's source had not been used before
      && (forall i :: i in t.inv && i !in s.inv && RewardFlag(i).Some? ==> RewardFlag(i).value !in s.flags)
      && (IronKey in t.inv && IronKey !in s.inv ==> KnightTrust !in s.flags && KeyStolen !in s.flags)
      && (Potion in t.inv && Potion !in s.inv ==>
            (ChestOpened !in s.flags && ChestOpened in t.flags) || (ShelfSearched !in s.flags && ShelfSearched in t.flags))
      // at most one item is gained per action
      && (forall i, j :: i in t.inv && i !in s.inv && j in t.inv && j !in s.inv ==> i == j)
      // only a drunk potion and the rune spent on peace ever leave the inventory: the keys and the
      // three fragments of the truth are never lost
      && (forall i :: i in s.inv && i !in t.inv ==>
            (i == Potion && a == DrinkPotion) || (i == Rune && a == NegotiateShadow && t.ending == Some(Peaceful)))
      // each victory comes only from its own action
      && (s.ending.None? && t.ending == Some(Peaceful) ==> a == NegotiateShadow && actor == NpcActor(Shadow))
      && (s.ending.None? && t.ending == Some(CombatVictory) ==> a == DestroyHeart && actor == Player)
      && (s.ending.None? && t.ending == Some(EternalGuardian) ==> a == TakeUpVigil && actor == Player)
  {
    reveal InvBounds(), InvItems(), InvEndings();
    if Authorized(actor, a) && Pre(s, a) {
      match a
      case DrinkPotion => RemoveProps(s.inv, Potion);
      case NegotiateShadow => RemoveProps(s.inv, Rune);
      case _ =>
    }
  }

  // ------------------------------------------------------------- authority
  // Sir Aldric's own flags: his trust, the stolen key, his mood, his confession and the verdict on him
  // (enlisting him teaches the Oath of the Guard).
  predicate AldricFlag(f: Flag) {
    f == KnightTrust || f == KeyStolen || f == AldricOffended || f == AldricConfessed || f == AldricForgiven
    || f == AldricCondemned || f == AldricEnlisted || f == KnowsGuardOath
  }

  // Dialogue with an NPC can only trigger that NPC's own actions, and each NPC only touches its own part of
  // the state: no NPC moves the player, opens a door, lights a seal, reads or lights a brazier.
  lemma NpcAuthority(s: State, n: Npc, a: Action)
    ensures var (t, ok) := Apply(s, NpcActor(n), a);
      (ok ==> Owner(a) == Some(n))
      && t.loc == s.loc && t.lit == s.lit && t.read == s.read
      && (forall d: Door :: DoorFlag(d) in t.flags ==> DoorFlag(d) in s.flags)
      && (forall x: Seal :: SealFlag(x) in t.flags ==> SealFlag(x) in s.flags)
      && (n != Aldric && n != Shadow ==> t.inv == s.inv)
      && (n == Aldric ==> forall f :: f in t.flags && f !in s.flags ==> AldricFlag(f))
      && (n == Tomas ==> t.flags <= s.flags + {TomasHint, TomasPassageHint})
      && (n == Elowen ==> t.flags <= s.flags + {KnowsBrazierOrder})
      && (n == HollowKnight ==> t.flags <= s.flags + {HollowKnightRedeemed} && t.shadowHp == s.shadowHp
                                && t.guardiansHp == s.guardiansHp)
      && (n == Shadow ==> t.flags <= s.flags + {CorvinUnderstood} && t.knightHp == s.knightHp
                          && t.guardiansHp == s.guardiansHp && (forall i :: i in t.inv ==> i in s.inv))
  {
    if Apply(s, NpcActor(n), a).1 && a == NegotiateShadow {
      if AllSeals(s) && Has(s, Rune) {
        forall i | i in Remove(s.inv, Rune) ensures i in s.inv { RemoveRemovesOnlyRev(s.inv, Rune, i); }
      }
    }
  }

  lemma RemoveRemovesOnlyRev<T>(xs: seq<T>, x: T, y: T)
    requires y in Remove(xs, x)
    ensures y in xs
    decreases |xs|
  {
    if |xs| > 0 && xs[0] != y { RemoveRemovesOnlyRev(xs[1..], x, y); }
  }

  predicate AllPlayer(steps: seq<(Actor, Action)>) { forall k :: 0 <= k < |steps| ==> steps[k].0 == Player }

  // Flags that only an NPC's own action can set.
  predicate NpcOnly(f: Flag) {
    f == KnightTrust || f == KeyStolen || f == AldricConfessed || f == AldricForgiven || f == AldricCondemned
    || f == AldricEnlisted || f == TomasHint || f == TomasPassageHint || f == HollowKnightRedeemed
    || f == CorvinUnderstood
  }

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
        case _ =>
      }
    }
  }

  // The player alone (without the NPCs) can never obtain Sir Aldric's trust, confession or verdict,
  // Tomas's hints, the Hollow Knight's redemption or Corvin's trust.
  lemma PlayerAloneNeverGetsNpcFlags(s: State, steps: seq<(Actor, Action)>, f: Flag)
    requires AllPlayer(steps) && NpcOnly(f) && f !in s.flags
    ensures f !in Run(s, steps).flags
    decreases |steps|
  {
    if |steps| > 0 {
      var n := |steps| - 1;
      assert AllPlayer(steps[..n]);
      PlayerAloneNeverGetsNpcFlags(s, steps[..n], f);
      assert steps[n].0 == Player;
    }
  }

  // ... nor make peace: only the Shadow accepts an offer of peace.
  lemma PlayerAloneNeverMakesPeace(s: State, steps: seq<(Actor, Action)>)
    requires AllPlayer(steps) && s.ending != Some(Peaceful)
    ensures Run(s, steps).ending != Some(Peaceful)
    decreases |steps|
  {
    if |steps| > 0 {
      var n := |steps| - 1;
      assert AllPlayer(steps[..n]);
      PlayerAloneNeverMakesPeace(s, steps[..n]);
      assert steps[n].0 == Player;
    }
  }

  // ---------------------------------------------------------------- endings
  lemma EndingIsAbsorbing(s: State, steps: seq<(Actor, Action)>)
    requires s.ending.Some?
    ensures Run(s, steps) == s
    decreases |steps|
  {
    if |steps| > 0 { EndingIsAbsorbing(s, steps[..|steps| - 1]); }
  }

  // (d) Each ending implies its conditions (for every valid, hence every reachable, state).
  lemma EndingConditions(s: State)
    requires Inv(s)
    // The Dawn of Redemption: the three seals (truth, courage, mercy), an act of mercy, the lost souls
    // remembered, Corvin understood and the Rune of Dawn spent, with the Shadow still standing.
    ensures s.ending == Some(Peaceful) ==>
      AllSeals(s) && MercyShown(s) && F(s, SoulsRemembered) && F(s, CorvinUnderstood) && F(s, MemorySeen)
      && Evidence(s) && F(s, GuardiansOvercome) && F(s, RuneTaken) && !Has(s, Rune) && s.shadowHp > 0
      && F(s, HiddenOpen) && F(s, PrisonOpen)
    // Victory at a Cost: the Shadow struck down and the Heart destroyed, behind every door.
    ensures s.ending == Some(CombatVictory) ==>
      F(s, HeartDestroyed) && s.shadowHp == 0 && F(s, HeartOpen) && F(s, PrisonOpen) && F(s, GuardiansOvercome)
      && F(s, HiddenOpen) && Evidence(s) && HasVerdict(s) && F(s, AldricConfessed) && F(s, StairOpen)
    // The Eternal Guardian: the Seals of Truth and Courage, Corvin understood and the vigil taken.
    ensures s.ending == Some(EternalGuardian) ==>
      F(s, VigilTaken) && F(s, SealTruth) && F(s, SealCourage) && F(s, CorvinUnderstood) && F(s, MemorySeen)
      && Evidence(s) && s.shadowHp > 0 && F(s, HeartOpen) && F(s, PrisonOpen) && F(s, GuardiansOvercome)
    ensures s.ending == Some(Defeat) <==> s.health == 0
    ensures s.ending.None? ==> s.health > 0 && !F(s, HeartDestroyed) && !F(s, VigilTaken)
    ensures OneVerdict(s)
  {
    reveal InvBounds(), InvDoors(), InvItems(), InvStory(), InvProgress(), InvEndings();
  }

  // (d) for reachable states: e.g. a run that ends in peace has lit all three seals.
  lemma ReachableEndingConditions(steps: seq<(Actor, Action)>)
    ensures var s := Run(Init(), steps);
      (s.ending == Some(Peaceful) ==> AllSeals(s) && MercyShown(s) && F(s, CorvinUnderstood) && !Has(s, Rune))
      && (s.ending == Some(CombatVictory) ==> F(s, HeartDestroyed) && s.shadowHp == 0 && HasVerdict(s))
      && (s.ending == Some(EternalGuardian) ==> F(s, SealTruth) && F(s, SealCourage) && F(s, CorvinUnderstood)
                                                && s.shadowHp > 0)
      && (s.ending == Some(Defeat) <==> s.health == 0)
  {
    ReachableStatesAreValid(steps);
    EndingConditions(Run(Init(), steps));
  }

  // Consequences of Inv that the level design relies on.
  lemma Consequences(s: State)
    requires Inv(s)
    // standing on Level II or III: Level I was cleared (the braziers solved, the rune taken, the stair open)
    ensures Level(s.loc) >= 2 ==> F(s, GateOpen) && F(s, StairOpen) && F(s, RuneTaken) && s.lit == SOLUTION
    // standing on Level III: Level II was cleared (the three fragments held, Aldric confessed and judged,
    // the Hollow Knight redeemed or fallen)
    ensures Level(s.loc) == 3 ==> F(s, HiddenOpen) && Evidence(s) && F(s, AldricConfessed) && HasVerdict(s)
                                  && (s.knightHp == 0 || F(s, HollowKnightRedeemed))
    ensures s.loc == Crypt || s.loc == HeartChamber ==> F(s, GuardiansOvercome)
    ensures s.loc == HeartChamber ==> s.shadowHp == 0 || (F(s, SealTruth) && F(s, SealCourage))
    ensures s.loc == Library ==> Has(s, IronKey) && Has(s, BrassKey)
    ensures F(s, SealMercy) ==> MercyShown(s)
    ensures F(s, HollowKnightRedeemed) ==> s.knightHp > 0
  {
    reveal InvReach(), InvDoors(), InvItems(), InvStory();
    match s.loc
    case _ =>
  }

  // ----------------------------------------------------------- winnability
  // (c) Concrete runs from a new game reach each of the three victories. They mirror PEACEFUL_ROUTE,
  // COMBAT_ROUTE and VIGIL_ROUTE in tests/conftest.py step for step (the differential test checks that).
  // Each route is cut into segments, and each segment into parts of at most seven steps. A part is proved on
  // its own from one checkpoint state to the next, one step at a time (Next); Then and RunConcat join the
  // parts and the segments. The Level I segment is shared by all three routes, the next one by the combat
  // and vigil routes. (The segment lemmas were written with the help of a script that replays
  // tests/conftest.py through the compiled model; Dafny checks every step.)

  lemma RunConcat(s: State, a: seq<(Actor, Action)>, b: seq<(Actor, Action)>)
    ensures Run(s, a + b) == Run(Run(s, a), b)
    decreases |b|
  {
    if |b| == 0 {
      assert a + b == a;
    } else {
      var n := |b| - 1;
      assert (a + b)[..|a + b| - 1] == a + b[..n];
      RunConcat(s, a, b[..n]);
    }
  }

  lemma Then(s: State, a: seq<(Actor, Action)>, b: seq<(Actor, Action)>, mid: State, end: State)
    requires Run(s, a) == mid && Run(mid, b) == end
    ensures Run(s, a + b) == end
  {
    RunConcat(s, a, b);
  }

  // Run(s0, r[..k]), hidden so that the solver does not unfold the run again at every step of a segment.
  opaque function Reach(s0: State, r: seq<(Actor, Action)>, k: nat): State
    requires k <= |r|
  {
    Run(s0, r[..k])
  }

  // The step is accepted in cur and its effect (with the ending check) is eff. Opaque, so that Dafny
  // does not expand Pre at every one of the route's steps; the segment lemmas reveal it.
  opaque predicate Accepts(cur: State, step: (Actor, Action), eff: State) {
    Authorized(step.0, step.1) && Pre(cur, step.1) && Finish(Do(cur, step.1)) == eff
  }

  // One accepted step of a route: the k-th step of r turns cur into eff (the turn then advances by one).
  lemma Next(s0: State, r: seq<(Actor, Action)>, k: nat, cur: State, eff: State) returns (out: State, k': nat)
    requires k < |r| && Reach(s0, r, k) == cur && Accepts(cur, r[k], eff)
    ensures out == eff.(turn := cur.turn + 1) && k' == k + 1 && k' <= |r| && Reach(s0, r, k') == out
  {
    reveal Reach(), Accepts();
    assert r[..k + 1][..k] == r[..k];
    out, k' := eff.(turn := cur.turn + 1), k + 1;
  }

  lemma ReachStart(s0: State, r: seq<(Actor, Action)>)
    ensures Reach(s0, r, 0) == s0
  {
    reveal Reach();
    assert r[..0] == [];
  }

  lemma ReachEnd(s0: State, r: seq<(Actor, Action)>, k: nat)
    requires k == |r|
    ensures Reach(s0, r, k) == Run(s0, r)
  {
    reveal Reach();
    assert r[..k] == r;
  }

  // Steps 0..14: Level I to the Rune of Dawn (all three routes).
  function LevelOne(): seq<(Actor, Action)> { LevelOne1() + LevelOne2() }
  function LevelOne1(): seq<(Actor, Action)> {
    [(Player, TalkTo(Aldric)), (NpcActor(Aldric), GiveIronKey), (Player, OpenDoor(CourtyardGate)),
     (Player, EnterArea(Courtyard)), (Player, OpenChest), (NpcActor(Tomas), RevealFountainHint),
     (Player, SearchFountain)]
  }
  function LevelOneMidway1(): State {
    State(Courtyard, 100, [IronKey, Potion, BrassKey],
          {ChestOpened, FountainSearched, GateOpen, KnightTrust, MetAldric, TomasHint, VisitedCourtyard},
          60, 60, 40, [], {}, None, 7)
  }
  lemma LevelOne1Ok()
    ensures Run(Init(), LevelOne1()) == LevelOneMidway1()
  {
    var r, s0 := LevelOne1(), Init();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {MetAldric}));
    s, k := Next(s0, r, k, s, s.(inv := s.inv + [IronKey], flags := s.flags + {KnightTrust}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {GateOpen}));
    s, k := Next(s0, r, k, s, s.(loc := Courtyard, flags := s.flags + {VisitedCourtyard}));
    s, k := Next(s0, r, k, s, s.(inv := s.inv + [Potion], flags := s.flags + {ChestOpened}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {TomasHint}));
    s, k := Next(s0, r, k, s, s.(inv := s.inv + [BrassKey], flags := s.flags + {FountainSearched}));
    ReachEnd(s0, r, k);
  }
  function LevelOne2(): seq<(Actor, Action)> {
    [(Player, OpenDoor(LibraryDoor)), (Player, EnterArea(Library)), (NpcActor(Elowen), RevealBrazierOrder),
     (Player, LightBrazier(Sun)), (Player, LightBrazier(Moon)), (Player, LightBrazier(Star)),
     (Player, TakeRune)]
  }
  function RuneHeld(): State {
    State(Library, 100, [IronKey, Potion, BrassKey, Rune],
          LevelOneMidway1().flags + {KnowsBrazierOrder, LibraryOpen, ReliquaryOpen, RuneTaken, VisitedLibrary},
          60, 60, 40, SOLUTION, {}, None, 14)
  }
  lemma LevelOne2Ok()
    ensures Run(LevelOneMidway1(), LevelOne2()) == RuneHeld()
  {
    var r, s0 := LevelOne2(), LevelOneMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {LibraryOpen}));
    s, k := Next(s0, r, k, s, s.(loc := Library, flags := s.flags + {VisitedLibrary}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {KnowsBrazierOrder}));
    s, k := Next(s0, r, k, s, s.(lit := [Sun]));
    s, k := Next(s0, r, k, s, s.(lit := [Sun, Moon]));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {ReliquaryOpen}, lit := SOLUTION));
    s, k := Next(s0, r, k, s, s.(inv := s.inv + [Rune], flags := s.flags + {RuneTaken}));
    ReachEnd(s0, r, k);
  }
  lemma LevelOneOk()
    ensures Run(Init(), LevelOne()) == RuneHeld()
  {
    LevelOne1Ok(); LevelOne2Ok();
    Then(Init(), LevelOne1(), LevelOne2(), LevelOneMidway1(), RuneHeld());
  }

  // Steps 14..28: both accounts, the Book of the Lost, the guard roll and oath, the sun seal.
  function PeaceAccounts(): seq<(Actor, Action)> { PeaceAccounts1() + PeaceAccounts2() }
  function PeaceAccounts1(): seq<(Actor, Action)> {
    [(Player, ReadBook(Chronicle)), (Player, ReadBook(HollowNight)), (Player, EnterArea(Courtyard)),
     (Player, EnterArea(Chapel)), (Player, ReadBook(BookOfTheLost)), (Player, EnterArea(Courtyard)),
     (Player, EnterArea(Gate))]
  }
  function PeaceAccountsMidway1(): State {
    State(Gate, 100, [IronKey, Potion, BrassKey, Rune],
          RuneHeld().flags + {FoundContradiction, KnowsLostNames, VisitedChapel},
          60, 60, 40, SOLUTION, {BookOfTheLost, Chronicle, HollowNight}, None, 21)
  }
  lemma PeaceAccounts1Ok()
    ensures Run(RuneHeld(), PeaceAccounts1()) == PeaceAccountsMidway1()
  {
    var r, s0 := PeaceAccounts1(), RuneHeld();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(read := s.read + {Chronicle}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {FoundContradiction}, read := s.read + {HollowNight}));
    s, k := Next(s0, r, k, s, s.(loc := Courtyard));
    s, k := Next(s0, r, k, s, s.(loc := Chapel, flags := s.flags + {VisitedChapel}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {KnowsLostNames}, read := s.read + {BookOfTheLost}));
    s, k := Next(s0, r, k, s, s.(loc := Courtyard));
    s, k := Next(s0, r, k, s, s.(loc := Gate));
    ReachEnd(s0, r, k);
  }
  function PeaceAccounts2(): seq<(Actor, Action)> {
    [(Player, EnterArea(Barracks)), (Player, ReadBook(GuardRoll)), (Player, ReadBook(GuardOath)),
     (Player, ReadBook(WatchLog)), (Player, EnterArea(Gate)), (Player, EnterArea(Courtyard)),
     (Player, OpenDoor(StairSeal))]
  }
  function PeaceStairOpen(): State {
    State(Courtyard, 100, [IronKey, Potion, BrassKey, Rune],
          PeaceAccountsMidway1().flags + {KnowsGuardOath, KnowsKnightName, StairOpen, VisitedBarracks},
          60, 60, 40, SOLUTION,
          {BookOfTheLost, Chronicle, GuardOath, GuardRoll, HollowNight, WatchLog}, None, 28)
  }
  lemma PeaceAccounts2Ok()
    ensures Run(PeaceAccountsMidway1(), PeaceAccounts2()) == PeaceStairOpen()
  {
    var r, s0 := PeaceAccounts2(), PeaceAccountsMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := Barracks, flags := s.flags + {VisitedBarracks}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {KnowsKnightName}, read := s.read + {GuardRoll}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {KnowsGuardOath}, read := s.read + {GuardOath}));
    s, k := Next(s0, r, k, s, s.(read := s.read + {WatchLog}));
    s, k := Next(s0, r, k, s, s.(loc := Gate));
    s, k := Next(s0, r, k, s, s.(loc := Courtyard));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {StairOpen}));
    ReachEnd(s0, r, k);
  }
  lemma PeaceAccountsOk()
    ensures Run(RuneHeld(), PeaceAccounts()) == PeaceStairOpen()
  {
    PeaceAccounts1Ok(); PeaceAccounts2Ok();
    Then(RuneHeld(), PeaceAccounts1(), PeaceAccounts2(), PeaceAccountsMidway1(), PeaceStairOpen());
  }

  // Steps 28..40: the portrait, Isolde's journal, the notes and the silver vial.
  function PeaceFragments(): seq<(Actor, Action)> { PeaceFragments1() + PeaceFragments2() }
  function PeaceFragments1(): seq<(Actor, Action)> {
    [(Player, EnterArea(EastStair)), (Player, EnterArea(RoyalGallery)), (Player, EnterArea(RoyalHall)),
     (Player, ReadBook(IsoldePortrait)), (Player, EnterArea(Bedchamber)), (Player, SearchDesk)]
  }
  function PeaceFragmentsMidway1(): State {
    State(Bedchamber, 100, [IronKey, Potion, BrassKey, Rune, Journal],
          PeaceStairOpen().flags + {DeskSearched, ReadPortrait, VisitedBedchamber, VisitedEastStair,
                                    VisitedRoyalGallery, VisitedRoyalHall},
          60, 60, 40, SOLUTION,
          {BookOfTheLost, Chronicle, GuardOath, GuardRoll, HollowNight, IsoldePortrait, WatchLog}, None, 34)
  }
  lemma PeaceFragments1Ok()
    ensures Run(PeaceStairOpen(), PeaceFragments1()) == PeaceFragmentsMidway1()
  {
    var r, s0 := PeaceFragments1(), PeaceStairOpen();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := EastStair, flags := s.flags + {VisitedEastStair}));
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery, flags := s.flags + {VisitedRoyalGallery}));
    s, k := Next(s0, r, k, s, s.(loc := RoyalHall, flags := s.flags + {VisitedRoyalHall}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {ReadPortrait}, read := s.read + {IsoldePortrait}));
    s, k := Next(s0, r, k, s, s.(loc := Bedchamber, flags := s.flags + {VisitedBedchamber}));
    s, k := Next(s0, r, k, s, s.(inv := s.inv + [Journal], flags := s.flags + {DeskSearched}));
    ReachEnd(s0, r, k);
  }
  function PeaceFragments2(): seq<(Actor, Action)> {
    [(Player, ReadBook(JournalText)), (Player, EnterArea(RoyalHall)), (Player, EnterArea(RoyalGallery)),
     (Player, EnterArea(AlchemyLab)), (Player, ReadBook(LabNotes)), (Player, UseReagent(Silver))]
  }
  function PeaceCrystal(): State {
    State(AlchemyLab, 100, [IronKey, Potion, BrassKey, Rune, Journal, Crystal],
          PeaceFragmentsMidway1().flags + {CrystalAwakened, KnowsReagent, VisitedAlchemyLab},
          60, 60, 40, SOLUTION,
          {BookOfTheLost, Chronicle, GuardOath, GuardRoll, HollowNight, IsoldePortrait, JournalText, LabNotes,
           WatchLog}, None, 40)
  }
  lemma PeaceFragments2Ok()
    ensures Run(PeaceFragmentsMidway1(), PeaceFragments2()) == PeaceCrystal()
  {
    var r, s0 := PeaceFragments2(), PeaceFragmentsMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(read := s.read + {JournalText}));
    s, k := Next(s0, r, k, s, s.(loc := RoyalHall));
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    s, k := Next(s0, r, k, s, s.(loc := AlchemyLab, flags := s.flags + {VisitedAlchemyLab}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {KnowsReagent}, read := s.read + {LabNotes}));
    s, k := Next(s0, r, k, s, s.(inv := s.inv + [Crystal], flags := s.flags + {CrystalAwakened}));
    ReachEnd(s0, r, k);
  }
  lemma PeaceFragmentsOk()
    ensures Run(PeaceStairOpen(), PeaceFragments()) == PeaceCrystal()
  {
    PeaceFragments1Ok(); PeaceFragments2Ok();
    Then(PeaceStairOpen(), PeaceFragments1(), PeaceFragments2(), PeaceFragmentsMidway1(), PeaceCrystal());
  }

  // Steps 40..49: the memory, the Hollow Knight remembers his name, the decree.
  function PeaceMemory(): seq<(Actor, Action)> { PeaceMemory1() + PeaceMemory2() }
  function PeaceMemory1(): seq<(Actor, Action)> {
    [(Player, EnterArea(RoyalGallery)), (Player, EnterArea(HallOfMemories)), (Player, ViewMemory),
     (Player, EnterArea(RoyalGallery)), (Player, EnterArea(ThroneRoom))]
  }
  function PeaceMemoryMidway1(): State {
    State(ThroneRoom, 100, [IronKey, Potion, BrassKey, Rune, Journal, Crystal],
          PeaceCrystal().flags + {MemorySeen, VisitedHallOfMemories, VisitedThroneRoom},
          60, 60, 40, SOLUTION,
          {BookOfTheLost, Chronicle, GuardOath, GuardRoll, HollowNight, IsoldePortrait, JournalText, LabNotes,
           WatchLog}, None, 45)
  }
  lemma PeaceMemory1Ok()
    ensures Run(PeaceCrystal(), PeaceMemory1()) == PeaceMemoryMidway1()
  {
    var r, s0 := PeaceMemory1(), PeaceCrystal();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    s, k := Next(s0, r, k, s, s.(loc := HallOfMemories, flags := s.flags + {VisitedHallOfMemories}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {MemorySeen}));
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    s, k := Next(s0, r, k, s, s.(loc := ThroneRoom, flags := s.flags + {VisitedThroneRoom}));
    ReachEnd(s0, r, k);
  }
  function PeaceMemory2(): seq<(Actor, Action)> {
    [(Player, TalkTo(HollowKnight)), (NpcActor(HollowKnight), HollowKnightRemembers), (Player, TakeDecree),
     (Player, ReadBook(DecreeText))]
  }
  function PeaceDecree(): State {
    State(ThroneRoom, 100, [IronKey, Potion, BrassKey, Rune, Journal, Crystal, Decree],
          PeaceMemoryMidway1().flags + {DecreeTaken, HollowKnightRedeemed, MetHollowKnight},
          60, 60, 40, SOLUTION,
          {BookOfTheLost, Chronicle, DecreeText, GuardOath, GuardRoll, HollowNight, IsoldePortrait,
           JournalText, LabNotes, WatchLog}, None, 49)
  }
  lemma PeaceMemory2Ok()
    ensures Run(PeaceMemoryMidway1(), PeaceMemory2()) == PeaceDecree()
  {
    var r, s0 := PeaceMemory2(), PeaceMemoryMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {MetHollowKnight}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {HollowKnightRedeemed}));
    s, k := Next(s0, r, k, s, s.(inv := s.inv + [Decree], flags := s.flags + {DecreeTaken}));
    s, k := Next(s0, r, k, s, s.(read := s.read + {DecreeText}));
    ReachEnd(s0, r, k);
  }
  lemma PeaceMemoryOk()
    ensures Run(PeaceCrystal(), PeaceMemory()) == PeaceDecree()
  {
    PeaceMemory1Ok(); PeaceMemory2Ok();
    Then(PeaceCrystal(), PeaceMemory1(), PeaceMemory2(), PeaceMemoryMidway1(), PeaceDecree());
  }

  // Steps 49..56: Tomas's passage hint, Sir Aldric confesses and is forgiven.
  function PeaceVerdict(): seq<(Actor, Action)> {
    [(Player, EnterArea(RoyalGallery)), (Player, EnterArea(EastStair)), (Player, EnterArea(Courtyard)),
     (NpcActor(Tomas), RevealPassage), (Player, EnterArea(Gate)), (NpcActor(Aldric), AldricConfesses),
     (NpcActor(Aldric), ForgiveAldric)]
  }
  function PeaceForgiven(): State {
    State(Gate, 100, [IronKey, Potion, BrassKey, Rune, Journal, Crystal, Decree],
          PeaceDecree().flags + {AldricConfessed, AldricForgiven, TomasPassageHint},
          60, 60, 40, SOLUTION,
          {BookOfTheLost, Chronicle, DecreeText, GuardOath, GuardRoll, HollowNight, IsoldePortrait,
           JournalText, LabNotes, WatchLog}, None, 56)
  }
  lemma PeaceVerdictOk()
    ensures Run(PeaceDecree(), PeaceVerdict()) == PeaceForgiven()
  {
    var r, s0 := PeaceVerdict(), PeaceDecree();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    s, k := Next(s0, r, k, s, s.(loc := EastStair));
    s, k := Next(s0, r, k, s, s.(loc := Courtyard));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {TomasPassageHint}));
    s, k := Next(s0, r, k, s, s.(loc := Gate));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {AldricConfessed}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {AldricForgiven}));
    ReachEnd(s0, r, k);
  }

  // Steps 56..65: the hidden stair, the Seal of Truth, the trapdoor lever.
  function PeaceDescent(): seq<(Actor, Action)> { PeaceDescent1() + PeaceDescent2() }
  function PeaceDescent1(): seq<(Actor, Action)> {
    [(Player, EnterArea(Courtyard)), (Player, EnterArea(EastStair)), (Player, EnterArea(RoyalGallery)),
     (Player, EnterArea(ThroneRoom)), (Player, OpenDoor(HiddenDoor))]
  }
  function PeaceDescentMidway1(): State {
    State(ThroneRoom, 100, [IronKey, Potion, BrassKey, Rune, Journal, Crystal, Decree],
          PeaceForgiven().flags + {HiddenOpen},
          60, 60, 40, SOLUTION,
          {BookOfTheLost, Chronicle, DecreeText, GuardOath, GuardRoll, HollowNight, IsoldePortrait,
           JournalText, LabNotes, WatchLog}, None, 61)
  }
  lemma PeaceDescent1Ok()
    ensures Run(PeaceForgiven(), PeaceDescent1()) == PeaceDescentMidway1()
  {
    var r, s0 := PeaceDescent1(), PeaceForgiven();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := Courtyard));
    s, k := Next(s0, r, k, s, s.(loc := EastStair));
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    s, k := Next(s0, r, k, s, s.(loc := ThroneRoom));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {HiddenOpen}));
    ReachEnd(s0, r, k);
  }
  function PeaceDescent2(): seq<(Actor, Action)> {
    [(Player, EnterArea(HiddenStair)), (Player, EnterArea(Catacombs)),
     (Player, ActivateSeal(Truth, AnswerCouncil)), (Player, OpenDoor(ChapelTrapdoor))]
  }
  function PeaceTruth(): State {
    State(Catacombs, 100, [IronKey, Potion, BrassKey, Rune, Journal, Crystal, Decree],
          PeaceDescentMidway1().flags + {SealTruth, ShortcutOpen, VisitedCatacombs, VisitedHiddenStair},
          60, 60, 40, SOLUTION,
          {BookOfTheLost, Chronicle, DecreeText, GuardOath, GuardRoll, HollowNight, IsoldePortrait,
           JournalText, LabNotes, WatchLog}, None, 65)
  }
  lemma PeaceDescent2Ok()
    ensures Run(PeaceDescentMidway1(), PeaceDescent2()) == PeaceTruth()
  {
    var r, s0 := PeaceDescent2(), PeaceDescentMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := HiddenStair, flags := s.flags + {VisitedHiddenStair}));
    s, k := Next(s0, r, k, s, s.(loc := Catacombs, flags := s.flags + {VisitedCatacombs}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {SealTruth}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {ShortcutOpen}));
    ReachEnd(s0, r, k);
  }
  lemma PeaceDescentOk()
    ensures Run(PeaceForgiven(), PeaceDescent()) == PeaceTruth()
  {
    PeaceDescent1Ok(); PeaceDescent2Ok();
    Then(PeaceForgiven(), PeaceDescent1(), PeaceDescent2(), PeaceDescentMidway1(), PeaceTruth());
  }

  // Steps 65..75: the souls remembered, the oath, the Seal of Courage, Corvin understood.
  function PeaceCourage(): seq<(Actor, Action)> { PeaceCourage1() + PeaceCourage2() }
  function PeaceCourage1(): seq<(Actor, Action)> {
    [(Player, EnterArea(LostSouls)), (Player, RememberSouls), (Player, EnterArea(Catacombs)),
     (Player, EnterArea(GuardiansHall)), (Player, ReciteOath)]
  }
  function PeaceCourageMidway1(): State {
    State(GuardiansHall, 100, [IronKey, Potion, BrassKey, Rune, Journal, Crystal, Decree],
          PeaceTruth().flags + {GuardiansOvercome, OathRecited, SoulsRemembered, VisitedGuardiansHall,
                                VisitedLostSouls},
          60, 60, 40, SOLUTION,
          {BookOfTheLost, Chronicle, DecreeText, GuardOath, GuardRoll, HollowNight, IsoldePortrait,
           JournalText, LabNotes, WatchLog}, None, 70)
  }
  lemma PeaceCourage1Ok()
    ensures Run(PeaceTruth(), PeaceCourage1()) == PeaceCourageMidway1()
  {
    var r, s0 := PeaceCourage1(), PeaceTruth();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := LostSouls, flags := s.flags + {VisitedLostSouls}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {SoulsRemembered}));
    s, k := Next(s0, r, k, s, s.(loc := Catacombs));
    s, k := Next(s0, r, k, s, s.(loc := GuardiansHall, flags := s.flags + {VisitedGuardiansHall}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {GuardiansOvercome, OathRecited}));
    ReachEnd(s0, r, k);
  }
  function PeaceCourage2(): seq<(Actor, Action)> {
    [(Player, ActivateSeal(Courage, NoAnswer)), (Player, OpenDoor(PrisonGate)), (Player, EnterArea(Crypt)),
     (Player, TalkTo(Shadow)), (NpcActor(Shadow), AcknowledgeSacrifice)]
  }
  function PeaceUnderstood(): State {
    State(Crypt, 100, [IronKey, Potion, BrassKey, Rune, Journal, Crystal, Decree],
          PeaceCourageMidway1().flags + {CorvinUnderstood, MetShadow, PrisonOpen, SealCourage, VisitedCrypt},
          60, 60, 40, SOLUTION,
          {BookOfTheLost, Chronicle, DecreeText, GuardOath, GuardRoll, HollowNight, IsoldePortrait,
           JournalText, LabNotes, WatchLog}, None, 75)
  }
  lemma PeaceCourage2Ok()
    ensures Run(PeaceCourageMidway1(), PeaceCourage2()) == PeaceUnderstood()
  {
    var r, s0 := PeaceCourage2(), PeaceCourageMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {SealCourage}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {PrisonOpen}));
    s, k := Next(s0, r, k, s, s.(loc := Crypt, flags := s.flags + {VisitedCrypt}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {MetShadow}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {CorvinUnderstood}));
    ReachEnd(s0, r, k);
  }
  lemma PeaceCourageOk()
    ensures Run(PeaceTruth(), PeaceCourage()) == PeaceUnderstood()
  {
    PeaceCourage1Ok(); PeaceCourage2Ok();
    Then(PeaceTruth(), PeaceCourage1(), PeaceCourage2(), PeaceCourageMidway1(), PeaceUnderstood());
  }

  // Steps 75..83: the Seal of Mercy and the offer of peace.
  function PeaceMercy(): seq<(Actor, Action)> { PeaceMercy1() + PeaceMercy2() }
  function PeaceMercy1(): seq<(Actor, Action)> {
    [(Player, EnterArea(GuardiansHall)), (Player, EnterArea(Catacombs)), (Player, EnterArea(LostSouls)),
     (Player, ActivateSeal(Mercy, NoAnswer))]
  }
  function PeaceMercyMidway1(): State {
    State(LostSouls, 100, [IronKey, Potion, BrassKey, Rune, Journal, Crystal, Decree],
          PeaceUnderstood().flags + {SealMercy},
          60, 60, 40, SOLUTION,
          {BookOfTheLost, Chronicle, DecreeText, GuardOath, GuardRoll, HollowNight, IsoldePortrait,
           JournalText, LabNotes, WatchLog}, None, 79)
  }
  lemma PeaceMercy1Ok()
    ensures Run(PeaceUnderstood(), PeaceMercy1()) == PeaceMercyMidway1()
  {
    var r, s0 := PeaceMercy1(), PeaceUnderstood();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := GuardiansHall));
    s, k := Next(s0, r, k, s, s.(loc := Catacombs));
    s, k := Next(s0, r, k, s, s.(loc := LostSouls));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {SealMercy}));
    ReachEnd(s0, r, k);
  }
  function PeaceMercy2(): seq<(Actor, Action)> {
    [(Player, EnterArea(Catacombs)), (Player, EnterArea(GuardiansHall)), (Player, EnterArea(Crypt)),
     (NpcActor(Shadow), NegotiateShadow)]
  }
  function PeaceEnd(): State {
    State(Crypt, 100, [IronKey, Potion, BrassKey, Journal, Crystal, Decree],
          PeaceMercyMidway1().flags,
          60, 60, 40, SOLUTION,
          {BookOfTheLost, Chronicle, DecreeText, GuardOath, GuardRoll, HollowNight, IsoldePortrait,
           JournalText, LabNotes, WatchLog}, Some(Peaceful), 83)
  }
  lemma PeaceMercy2Ok()
    ensures Run(PeaceMercyMidway1(), PeaceMercy2()) == PeaceEnd()
  {
    var r, s0 := PeaceMercy2(), PeaceMercyMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := Catacombs));
    s, k := Next(s0, r, k, s, s.(loc := GuardiansHall));
    s, k := Next(s0, r, k, s, s.(loc := Crypt));
    assert s.inv == [IronKey, Potion, BrassKey] + [Rune] + [Journal, Crystal, Decree];
    RemoveSplit([IronKey, Potion, BrassKey], Rune, [Journal, Crystal, Decree]);
    s, k := Next(s0, r, k, s, s.(inv := [IronKey, Potion, BrassKey] + [Journal, Crystal, Decree],
                                 ending := Some(Peaceful)));
    ReachEnd(s0, r, k);
  }
  lemma PeaceMercyOk()
    ensures Run(PeaceUnderstood(), PeaceMercy()) == PeaceEnd()
  {
    PeaceMercy1Ok(); PeaceMercy2Ok();
    Then(PeaceUnderstood(), PeaceMercy1(), PeaceMercy2(), PeaceMercyMidway1(), PeaceEnd());
  }

  // Steps 14..25: the sun seal, the portrait and Isolde's journal (combat and vigil routes).
  function UpToTheLab(): seq<(Actor, Action)> { UpToTheLab1() + UpToTheLab2() }
  function UpToTheLab1(): seq<(Actor, Action)> {
    [(Player, EnterArea(Courtyard)), (Player, OpenDoor(StairSeal)), (Player, EnterArea(EastStair)),
     (Player, EnterArea(RoyalGallery)), (Player, EnterArea(RoyalHall)), (Player, ReadBook(IsoldePortrait))]
  }
  function UpToTheLabMidway1(): State {
    State(RoyalHall, 100, [IronKey, Potion, BrassKey, Rune],
          RuneHeld().flags + {ReadPortrait, StairOpen, VisitedEastStair, VisitedRoyalGallery, VisitedRoyalHall},
          60, 60, 40, SOLUTION, {IsoldePortrait}, None, 20)
  }
  lemma UpToTheLab1Ok()
    ensures Run(RuneHeld(), UpToTheLab1()) == UpToTheLabMidway1()
  {
    var r, s0 := UpToTheLab1(), RuneHeld();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := Courtyard));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {StairOpen}));
    s, k := Next(s0, r, k, s, s.(loc := EastStair, flags := s.flags + {VisitedEastStair}));
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery, flags := s.flags + {VisitedRoyalGallery}));
    s, k := Next(s0, r, k, s, s.(loc := RoyalHall, flags := s.flags + {VisitedRoyalHall}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {ReadPortrait}, read := s.read + {IsoldePortrait}));
    ReachEnd(s0, r, k);
  }
  function UpToTheLab2(): seq<(Actor, Action)> {
    [(Player, EnterArea(Bedchamber)), (Player, SearchDesk), (Player, EnterArea(RoyalHall)),
     (Player, EnterArea(RoyalGallery)), (Player, EnterArea(AlchemyLab))]
  }
  function AtTheLab(): State {
    State(AlchemyLab, 100, [IronKey, Potion, BrassKey, Rune, Journal],
          UpToTheLabMidway1().flags + {DeskSearched, VisitedAlchemyLab, VisitedBedchamber},
          60, 60, 40, SOLUTION, {IsoldePortrait}, None, 25)
  }
  lemma UpToTheLab2Ok()
    ensures Run(UpToTheLabMidway1(), UpToTheLab2()) == AtTheLab()
  {
    var r, s0 := UpToTheLab2(), UpToTheLabMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := Bedchamber, flags := s.flags + {VisitedBedchamber}));
    s, k := Next(s0, r, k, s, s.(inv := s.inv + [Journal], flags := s.flags + {DeskSearched}));
    s, k := Next(s0, r, k, s, s.(loc := RoyalHall));
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    s, k := Next(s0, r, k, s, s.(loc := AlchemyLab, flags := s.flags + {VisitedAlchemyLab}));
    ReachEnd(s0, r, k);
  }
  lemma UpToTheLabOk()
    ensures Run(RuneHeld(), UpToTheLab()) == AtTheLab()
  {
    UpToTheLab1Ok(); UpToTheLab2Ok();
    Then(RuneHeld(), UpToTheLab1(), UpToTheLab2(), UpToTheLabMidway1(), AtTheLab());
  }

  // Steps 25..34: a wrong vial, the silver vial, the Hollow Knight struck down, the decree, a potion.
  function CombatKnight(): seq<(Actor, Action)> { CombatKnight1() + CombatKnight2() }
  function CombatKnight1(): seq<(Actor, Action)> {
    [(Player, UseReagent(Crimson)), (Player, UseReagent(Silver)), (Player, EnterArea(RoyalGallery)),
     (Player, EnterArea(ThroneRoom)), (Player, FightHollowKnight)]
  }
  function CombatKnightMidway1(): State {
    State(ThroneRoom, 78, [IronKey, Potion, BrassKey, Rune, Journal, Crystal],
          AtTheLab().flags + {CrystalAwakened, VisitedThroneRoom},
          60, 40, 40, SOLUTION, {IsoldePortrait}, None, 30)
  }
  lemma CombatKnight1Ok()
    ensures Run(AtTheLab(), CombatKnight1()) == CombatKnightMidway1()
  {
    var r, s0 := CombatKnight1(), AtTheLab();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(health := 90));
    s, k := Next(s0, r, k, s, s.(inv := s.inv + [Crystal], flags := s.flags + {CrystalAwakened}));
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    s, k := Next(s0, r, k, s, s.(loc := ThroneRoom, flags := s.flags + {VisitedThroneRoom}));
    s, k := Next(s0, r, k, s, s.(health := 78, knightHp := 40));
    ReachEnd(s0, r, k);
  }
  function CombatKnight2(): seq<(Actor, Action)> {
    [(Player, FightHollowKnight), (Player, FightHollowKnight), (Player, TakeDecree), (Player, DrinkPotion)]
  }
  function CombatDecree(): State {
    State(ThroneRoom, 96, [IronKey, BrassKey, Rune, Journal, Crystal, Decree],
          CombatKnightMidway1().flags + {DecreeTaken},
          60, 0, 40, SOLUTION, {IsoldePortrait}, None, 34)
  }
  lemma CombatKnight2Ok()
    ensures Run(CombatKnightMidway1(), CombatKnight2()) == CombatDecree()
  {
    var r, s0 := CombatKnight2(), CombatKnightMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(health := 66, knightHp := 20));
    s, k := Next(s0, r, k, s, s.(knightHp := 0));
    s, k := Next(s0, r, k, s, s.(inv := s.inv + [Decree], flags := s.flags + {DecreeTaken}));
    assert s.inv == [IronKey] + [Potion] + [BrassKey, Rune, Journal, Crystal, Decree];
    RemoveSplit([IronKey], Potion, [BrassKey, Rune, Journal, Crystal, Decree]);
    s, k := Next(s0, r, k, s, s.(health := 96, inv := [IronKey] + [BrassKey, Rune, Journal, Crystal, Decree]));
    ReachEnd(s0, r, k);
  }
  lemma CombatKnightOk()
    ensures Run(AtTheLab(), CombatKnight()) == CombatDecree()
  {
    CombatKnight1Ok(); CombatKnight2Ok();
    Then(AtTheLab(), CombatKnight1(), CombatKnight2(), CombatKnightMidway1(), CombatDecree());
  }

  // Steps 34..43: the second potion, Sir Aldric confesses and is condemned.
  function CombatVerdict(): seq<(Actor, Action)> { CombatVerdict1() + CombatVerdict2() }
  function CombatVerdict1(): seq<(Actor, Action)> {
    [(Player, EnterArea(RoyalGallery)), (Player, EnterArea(AlchemyLab)), (Player, SearchShelf),
     (Player, EnterArea(RoyalGallery)), (Player, EnterArea(EastStair))]
  }
  function CombatVerdictMidway1(): State {
    State(EastStair, 96, [IronKey, BrassKey, Rune, Journal, Crystal, Decree, Potion],
          CombatDecree().flags + {ShelfSearched},
          60, 0, 40, SOLUTION, {IsoldePortrait}, None, 39)
  }
  lemma CombatVerdict1Ok()
    ensures Run(CombatDecree(), CombatVerdict1()) == CombatVerdictMidway1()
  {
    var r, s0 := CombatVerdict1(), CombatDecree();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    s, k := Next(s0, r, k, s, s.(loc := AlchemyLab));
    s, k := Next(s0, r, k, s, s.(inv := s.inv + [Potion], flags := s.flags + {ShelfSearched}));
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    s, k := Next(s0, r, k, s, s.(loc := EastStair));
    ReachEnd(s0, r, k);
  }
  function CombatVerdict2(): seq<(Actor, Action)> {
    [(Player, EnterArea(Courtyard)), (Player, EnterArea(Gate)), (NpcActor(Aldric), AldricConfesses),
     (NpcActor(Aldric), CondemnAldric)]
  }
  function CombatCondemned(): State {
    State(Gate, 96, [IronKey, BrassKey, Rune, Journal, Crystal, Decree, Potion],
          CombatVerdictMidway1().flags + {AldricCondemned, AldricConfessed},
          60, 0, 40, SOLUTION, {IsoldePortrait}, None, 43)
  }
  lemma CombatVerdict2Ok()
    ensures Run(CombatVerdictMidway1(), CombatVerdict2()) == CombatCondemned()
  {
    var r, s0 := CombatVerdict2(), CombatVerdictMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := Courtyard));
    s, k := Next(s0, r, k, s, s.(loc := Gate));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {AldricConfessed}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {AldricCondemned}));
    ReachEnd(s0, r, k);
  }
  lemma CombatVerdictOk()
    ensures Run(CombatDecree(), CombatVerdict()) == CombatCondemned()
  {
    CombatVerdict1Ok(); CombatVerdict2Ok();
    Then(CombatDecree(), CombatVerdict1(), CombatVerdict2(), CombatVerdictMidway1(), CombatCondemned());
  }

  // Steps 43..53: the hidden stair and the stone guardians struck down.
  function CombatGuardians(): seq<(Actor, Action)> { CombatGuardians1() + CombatGuardians2() }
  function CombatGuardians1(): seq<(Actor, Action)> {
    [(Player, EnterArea(Courtyard)), (Player, EnterArea(EastStair)), (Player, EnterArea(RoyalGallery)),
     (Player, EnterArea(ThroneRoom)), (Player, OpenDoor(HiddenDoor))]
  }
  function CombatGuardiansMidway1(): State {
    State(ThroneRoom, 96, [IronKey, BrassKey, Rune, Journal, Crystal, Decree, Potion],
          CombatCondemned().flags + {HiddenOpen},
          60, 0, 40, SOLUTION, {IsoldePortrait}, None, 48)
  }
  lemma CombatGuardians1Ok()
    ensures Run(CombatCondemned(), CombatGuardians1()) == CombatGuardiansMidway1()
  {
    var r, s0 := CombatGuardians1(), CombatCondemned();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := Courtyard));
    s, k := Next(s0, r, k, s, s.(loc := EastStair));
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    s, k := Next(s0, r, k, s, s.(loc := ThroneRoom));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {HiddenOpen}));
    ReachEnd(s0, r, k);
  }
  function CombatGuardians2(): seq<(Actor, Action)> {
    [(Player, EnterArea(HiddenStair)), (Player, EnterArea(Catacombs)), (Player, EnterArea(GuardiansHall)),
     (Player, FightGuardians), (Player, FightGuardians)]
  }
  function CombatGuardiansDown(): State {
    State(GuardiansHall, 86, [IronKey, BrassKey, Rune, Journal, Crystal, Decree, Potion],
          CombatGuardiansMidway1().flags + {GuardiansOvercome, VisitedCatacombs, VisitedGuardiansHall,
                                            VisitedHiddenStair},
          60, 0, 0, SOLUTION, {IsoldePortrait}, None, 53)
  }
  lemma CombatGuardians2Ok()
    ensures Run(CombatGuardiansMidway1(), CombatGuardians2()) == CombatGuardiansDown()
  {
    var r, s0 := CombatGuardians2(), CombatGuardiansMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := HiddenStair, flags := s.flags + {VisitedHiddenStair}));
    s, k := Next(s0, r, k, s, s.(loc := Catacombs, flags := s.flags + {VisitedCatacombs}));
    s, k := Next(s0, r, k, s, s.(loc := GuardiansHall, flags := s.flags + {VisitedGuardiansHall}));
    s, k := Next(s0, r, k, s, s.(health := 86, guardiansHp := 20));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {GuardiansOvercome}, guardiansHp := 0));
    ReachEnd(s0, r, k);
  }
  lemma CombatGuardiansOk()
    ensures Run(CombatCondemned(), CombatGuardians()) == CombatGuardiansDown()
  {
    CombatGuardians1Ok(); CombatGuardians2Ok();
    Then(CombatCondemned(), CombatGuardians1(), CombatGuardians2(), CombatGuardiansMidway1(), CombatGuardiansDown());
  }

  // Steps 53..61: the prison gate, the Shadow struck down, the Heart destroyed.
  function CombatHeart(): seq<(Actor, Action)> { CombatHeart1() + CombatHeart2() }
  function CombatHeart1(): seq<(Actor, Action)> {
    [(Player, OpenDoor(PrisonGate)), (Player, EnterArea(Crypt)), (Player, FightShadow), (Player, FightShadow)]
  }
  function CombatHeartMidway1(): State {
    State(Crypt, 56, [IronKey, BrassKey, Rune, Journal, Crystal, Decree, Potion],
          CombatGuardiansDown().flags + {PrisonOpen, VisitedCrypt},
          20, 0, 0, SOLUTION, {IsoldePortrait}, None, 57)
  }
  lemma CombatHeart1Ok()
    ensures Run(CombatGuardiansDown(), CombatHeart1()) == CombatHeartMidway1()
  {
    var r, s0 := CombatHeart1(), CombatGuardiansDown();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {PrisonOpen}));
    s, k := Next(s0, r, k, s, s.(loc := Crypt, flags := s.flags + {VisitedCrypt}));
    s, k := Next(s0, r, k, s, s.(health := 71, shadowHp := 40));
    s, k := Next(s0, r, k, s, s.(health := 56, shadowHp := 20));
    ReachEnd(s0, r, k);
  }
  function CombatHeart2(): seq<(Actor, Action)> {
    [(Player, FightShadow), (Player, OpenDoor(HeartDoor)), (Player, EnterArea(HeartChamber)),
     (Player, DestroyHeart)]
  }
  function CombatEnd(): State {
    State(HeartChamber, 56, [IronKey, BrassKey, Rune, Journal, Crystal, Decree, Potion],
          CombatHeartMidway1().flags + {HeartDestroyed, HeartOpen, VisitedHeartChamber},
          0, 0, 0, SOLUTION, {IsoldePortrait}, Some(CombatVictory), 61)
  }
  lemma CombatHeart2Ok()
    ensures Run(CombatHeartMidway1(), CombatHeart2()) == CombatEnd()
  {
    var r, s0 := CombatHeart2(), CombatHeartMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(shadowHp := 0));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {HeartOpen}));
    s, k := Next(s0, r, k, s, s.(loc := HeartChamber, flags := s.flags + {VisitedHeartChamber}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {HeartDestroyed}, ending := Some(CombatVictory)));
    ReachEnd(s0, r, k);
  }
  lemma CombatHeartOk()
    ensures Run(CombatGuardiansDown(), CombatHeart()) == CombatEnd()
  {
    CombatHeart1Ok(); CombatHeart2Ok();
    Then(CombatGuardiansDown(), CombatHeart1(), CombatHeart2(), CombatHeartMidway1(), CombatEnd());
  }

  // Steps 25..35: the silver vial, the memory, the Hollow Knight struck down, the decree.
  function VigilKnight(): seq<(Actor, Action)> { VigilKnight1() + VigilKnight2() }
  function VigilKnight1(): seq<(Actor, Action)> {
    [(Player, UseReagent(Silver)), (Player, EnterArea(RoyalGallery)), (Player, EnterArea(HallOfMemories)),
     (Player, ViewMemory), (Player, EnterArea(RoyalGallery))]
  }
  function VigilKnightMidway1(): State {
    State(RoyalGallery, 100, [IronKey, Potion, BrassKey, Rune, Journal, Crystal],
          AtTheLab().flags + {CrystalAwakened, MemorySeen, VisitedHallOfMemories},
          60, 60, 40, SOLUTION, {IsoldePortrait}, None, 30)
  }
  lemma VigilKnight1Ok()
    ensures Run(AtTheLab(), VigilKnight1()) == VigilKnightMidway1()
  {
    var r, s0 := VigilKnight1(), AtTheLab();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(inv := s.inv + [Crystal], flags := s.flags + {CrystalAwakened}));
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    s, k := Next(s0, r, k, s, s.(loc := HallOfMemories, flags := s.flags + {VisitedHallOfMemories}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {MemorySeen}));
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    ReachEnd(s0, r, k);
  }
  function VigilKnight2(): seq<(Actor, Action)> {
    [(Player, EnterArea(ThroneRoom)), (NpcActor(HollowKnight), FightHollowKnight), (Player, FightHollowKnight),
     (Player, FightHollowKnight), (Player, TakeDecree)]
  }
  function VigilDecree(): State {
    State(ThroneRoom, 76, [IronKey, Potion, BrassKey, Rune, Journal, Crystal, Decree],
          VigilKnightMidway1().flags + {DecreeTaken, VisitedThroneRoom},
          60, 0, 40, SOLUTION, {IsoldePortrait}, None, 35)
  }
  lemma VigilKnight2Ok()
    ensures Run(VigilKnightMidway1(), VigilKnight2()) == VigilDecree()
  {
    var r, s0 := VigilKnight2(), VigilKnightMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := ThroneRoom, flags := s.flags + {VisitedThroneRoom}));
    s, k := Next(s0, r, k, s, s.(health := 88, knightHp := 40));
    s, k := Next(s0, r, k, s, s.(health := 76, knightHp := 20));
    s, k := Next(s0, r, k, s, s.(knightHp := 0));
    s, k := Next(s0, r, k, s, s.(inv := s.inv + [Decree], flags := s.flags + {DecreeTaken}));
    ReachEnd(s0, r, k);
  }
  lemma VigilKnightOk()
    ensures Run(AtTheLab(), VigilKnight()) == VigilDecree()
  {
    VigilKnight1Ok(); VigilKnight2Ok();
    Then(AtTheLab(), VigilKnight1(), VigilKnight2(), VigilKnightMidway1(), VigilDecree());
  }

  // Steps 35..45: Sir Aldric confesses and is enlisted (he teaches the oath).
  function VigilVerdict(): seq<(Actor, Action)> { VigilVerdict1() + VigilVerdict2() }
  function VigilVerdict1(): seq<(Actor, Action)> {
    [(Player, EnterArea(RoyalGallery)), (Player, EnterArea(EastStair)), (Player, EnterArea(Courtyard)),
     (Player, EnterArea(Gate)), (NpcActor(Aldric), AldricConfesses)]
  }
  function VigilVerdictMidway1(): State {
    State(Gate, 76, [IronKey, Potion, BrassKey, Rune, Journal, Crystal, Decree],
          VigilDecree().flags + {AldricConfessed},
          60, 0, 40, SOLUTION, {IsoldePortrait}, None, 40)
  }
  lemma VigilVerdict1Ok()
    ensures Run(VigilDecree(), VigilVerdict1()) == VigilVerdictMidway1()
  {
    var r, s0 := VigilVerdict1(), VigilDecree();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    s, k := Next(s0, r, k, s, s.(loc := EastStair));
    s, k := Next(s0, r, k, s, s.(loc := Courtyard));
    s, k := Next(s0, r, k, s, s.(loc := Gate));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {AldricConfessed}));
    ReachEnd(s0, r, k);
  }
  function VigilVerdict2(): seq<(Actor, Action)> {
    [(NpcActor(Aldric), EnlistAldric), (Player, EnterArea(Courtyard)), (Player, EnterArea(EastStair)),
     (Player, EnterArea(RoyalGallery)), (Player, EnterArea(ThroneRoom))]
  }
  function VigilEnlisted(): State {
    State(ThroneRoom, 76, [IronKey, Potion, BrassKey, Rune, Journal, Crystal, Decree],
          VigilVerdictMidway1().flags + {AldricEnlisted, KnowsGuardOath},
          60, 0, 40, SOLUTION, {IsoldePortrait}, None, 45)
  }
  lemma VigilVerdict2Ok()
    ensures Run(VigilVerdictMidway1(), VigilVerdict2()) == VigilEnlisted()
  {
    var r, s0 := VigilVerdict2(), VigilVerdictMidway1();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {AldricEnlisted, KnowsGuardOath}));
    s, k := Next(s0, r, k, s, s.(loc := Courtyard));
    s, k := Next(s0, r, k, s, s.(loc := EastStair));
    s, k := Next(s0, r, k, s, s.(loc := RoyalGallery));
    s, k := Next(s0, r, k, s, s.(loc := ThroneRoom));
    ReachEnd(s0, r, k);
  }
  lemma VigilVerdictOk()
    ensures Run(VigilDecree(), VigilVerdict()) == VigilEnlisted()
  {
    VigilVerdict1Ok(); VigilVerdict2Ok();
    Then(VigilDecree(), VigilVerdict1(), VigilVerdict2(), VigilVerdictMidway1(), VigilEnlisted());
  }

  // Steps 45..52: the hidden stair, the Seals of Truth and Courage.
  function VigilSeals(): seq<(Actor, Action)> {
    [(Player, OpenDoor(HiddenDoor)), (Player, EnterArea(HiddenStair)), (Player, EnterArea(Catacombs)),
     (Player, ActivateSeal(Truth, AnswerCouncil)), (Player, EnterArea(GuardiansHall)), (Player, ReciteOath),
     (Player, ActivateSeal(Courage, NoAnswer))]
  }
  function VigilSealsLit(): State {
    State(GuardiansHall, 76, [IronKey, Potion, BrassKey, Rune, Journal, Crystal, Decree],
          VigilEnlisted().flags + {GuardiansOvercome, HiddenOpen, OathRecited, SealCourage, SealTruth,
                                   VisitedCatacombs, VisitedGuardiansHall, VisitedHiddenStair},
          60, 0, 40, SOLUTION, {IsoldePortrait}, None, 52)
  }
  lemma VigilSealsOk()
    ensures Run(VigilEnlisted(), VigilSeals()) == VigilSealsLit()
  {
    var r, s0 := VigilSeals(), VigilEnlisted();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {HiddenOpen}));
    s, k := Next(s0, r, k, s, s.(loc := HiddenStair, flags := s.flags + {VisitedHiddenStair}));
    s, k := Next(s0, r, k, s, s.(loc := Catacombs, flags := s.flags + {VisitedCatacombs}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {SealTruth}));
    s, k := Next(s0, r, k, s, s.(loc := GuardiansHall, flags := s.flags + {VisitedGuardiansHall}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {GuardiansOvercome, OathRecited}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {SealCourage}));
    ReachEnd(s0, r, k);
  }

  // Steps 52..58: Corvin understood, the Heart's door and the vigil.
  function VigilHeart(): seq<(Actor, Action)> {
    [(Player, OpenDoor(PrisonGate)), (Player, EnterArea(Crypt)), (NpcActor(Shadow), AcknowledgeSacrifice),
     (Player, OpenDoor(HeartDoor)), (Player, EnterArea(HeartChamber)), (Player, TakeUpVigil)]
  }
  function VigilEnd(): State {
    State(HeartChamber, 76, [IronKey, Potion, BrassKey, Rune, Journal, Crystal, Decree],
          VigilSealsLit().flags + {CorvinUnderstood, HeartOpen, PrisonOpen, VigilTaken, VisitedCrypt,
                                   VisitedHeartChamber},
          60, 0, 40, SOLUTION, {IsoldePortrait}, Some(EternalGuardian), 58)
  }
  lemma VigilHeartOk()
    ensures Run(VigilSealsLit(), VigilHeart()) == VigilEnd()
  {
    var r, s0 := VigilHeart(), VigilSealsLit();
    var s, k := s0, 0;
    reveal Accepts();
    ReachStart(s0, r);
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {PrisonOpen}));
    s, k := Next(s0, r, k, s, s.(loc := Crypt, flags := s.flags + {VisitedCrypt}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {CorvinUnderstood}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {HeartOpen}));
    s, k := Next(s0, r, k, s, s.(loc := HeartChamber, flags := s.flags + {VisitedHeartChamber}));
    s, k := Next(s0, r, k, s, s.(flags := s.flags + {VigilTaken}, ending := Some(EternalGuardian)));
    ReachEnd(s0, r, k);
  }

  function PeacefulRoute(): seq<(Actor, Action)> {
    LevelOne() + PeaceAccounts() + PeaceFragments() + PeaceMemory() + PeaceVerdict() + PeaceDescent()
    + PeaceCourage() + PeaceMercy()
  }

  function CombatRoute(): seq<(Actor, Action)> {
    LevelOne() + UpToTheLab() + CombatKnight() + CombatVerdict() + CombatGuardians() + CombatHeart()
  }

  function VigilRoute(): seq<(Actor, Action)> {
    LevelOne() + UpToTheLab() + VigilKnight() + VigilVerdict() + VigilSeals() + VigilHeart()
  }

  // The Dawn of Redemption: every step accepted, no blow struck on either side.
  lemma PeacefulRouteWins()
    ensures Run(Init(), PeacefulRoute()) == PeaceEnd()
    ensures Run(Init(), PeacefulRoute()).ending == Some(Peaceful)
    ensures Run(Init(), PeacefulRoute()).turn == |PeacefulRoute()|
    ensures Run(Init(), PeacefulRoute()).health == MAX_HEALTH
    ensures Run(Init(), PeacefulRoute()).shadowHp == SHADOW_MAX_HP
    ensures Run(Init(), PeacefulRoute()).knightHp == HOLLOW_KNIGHT_MAX_HP
    ensures Run(Init(), PeacefulRoute()).guardiansHp == GUARDIANS_MAX_HP
  {
    LevelOneOk(); PeaceAccountsOk(); PeaceFragmentsOk(); PeaceMemoryOk(); PeaceVerdictOk(); PeaceDescentOk();
    PeaceCourageOk(); PeaceMercyOk();
    var r := LevelOne();
    Then(Init(), r, PeaceAccounts(), RuneHeld(), PeaceStairOpen()); r := r + PeaceAccounts();
    Then(Init(), r, PeaceFragments(), PeaceStairOpen(), PeaceCrystal()); r := r + PeaceFragments();
    Then(Init(), r, PeaceMemory(), PeaceCrystal(), PeaceDecree()); r := r + PeaceMemory();
    Then(Init(), r, PeaceVerdict(), PeaceDecree(), PeaceForgiven()); r := r + PeaceVerdict();
    Then(Init(), r, PeaceDescent(), PeaceForgiven(), PeaceTruth()); r := r + PeaceDescent();
    Then(Init(), r, PeaceCourage(), PeaceTruth(), PeaceUnderstood()); r := r + PeaceCourage();
    Then(Init(), r, PeaceMercy(), PeaceUnderstood(), PeaceEnd()); r := r + PeaceMercy();
    assert r == PeacefulRoute();
  }

  // Victory at a Cost: a wrong vial, the Hollow Knight, the guardians and the Shadow struck down, two potions.
  lemma CombatRouteWins()
    ensures Run(Init(), CombatRoute()) == CombatEnd()
    ensures Run(Init(), CombatRoute()).ending == Some(CombatVictory)
    ensures Run(Init(), CombatRoute()).turn == |CombatRoute()|
    ensures Run(Init(), CombatRoute()).health
              == MAX_HEALTH - REAGENT_DAMAGE - 2 * KNIGHT_ATTACK + POTION_HEAL - GUARDIAN_ATTACK - 2 * SHADOW_ATTACK
    ensures Run(Init(), CombatRoute()).shadowHp == 0
  {
    LevelOneOk(); UpToTheLabOk(); CombatKnightOk(); CombatVerdictOk(); CombatGuardiansOk(); CombatHeartOk();
    var r := LevelOne();
    Then(Init(), r, UpToTheLab(), RuneHeld(), AtTheLab()); r := r + UpToTheLab();
    Then(Init(), r, CombatKnight(), AtTheLab(), CombatDecree()); r := r + CombatKnight();
    Then(Init(), r, CombatVerdict(), CombatDecree(), CombatCondemned()); r := r + CombatVerdict();
    Then(Init(), r, CombatGuardians(), CombatCondemned(), CombatGuardiansDown()); r := r + CombatGuardians();
    Then(Init(), r, CombatHeart(), CombatGuardiansDown(), CombatEnd()); r := r + CombatHeart();
    assert r == CombatRoute();
  }

  // The Eternal Guardian: the Hollow Knight struck down, Sir Aldric enlisted, the Shadow unharmed.
  lemma VigilRouteWins()
    ensures Run(Init(), VigilRoute()) == VigilEnd()
    ensures Run(Init(), VigilRoute()).ending == Some(EternalGuardian)
    ensures Run(Init(), VigilRoute()).turn == |VigilRoute()|
    ensures Run(Init(), VigilRoute()).health == MAX_HEALTH - 2 * KNIGHT_ATTACK
    ensures Run(Init(), VigilRoute()).shadowHp == SHADOW_MAX_HP
  {
    LevelOneOk(); UpToTheLabOk(); VigilKnightOk(); VigilVerdictOk(); VigilSealsOk(); VigilHeartOk();
    var r := LevelOne();
    Then(Init(), r, UpToTheLab(), RuneHeld(), AtTheLab()); r := r + UpToTheLab();
    Then(Init(), r, VigilKnight(), AtTheLab(), VigilDecree()); r := r + VigilKnight();
    Then(Init(), r, VigilVerdict(), VigilDecree(), VigilEnlisted()); r := r + VigilVerdict();
    Then(Init(), r, VigilSeals(), VigilEnlisted(), VigilSealsLit()); r := r + VigilSeals();
    Then(Init(), r, VigilHeart(), VigilSealsLit(), VigilEnd()); r := r + VigilHeart();
    assert r == VigilRoute();
  }
}
