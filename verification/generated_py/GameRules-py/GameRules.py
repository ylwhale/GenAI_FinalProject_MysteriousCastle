import sys
from typing import Callable, Any, TypeVar, NamedTuple
from math import floor
from itertools import count

import module_ as module_
import _dafny as _dafny
import System_ as System_

# Module: GameRules

class default__:
    def  __init__(self):
        pass

    @staticmethod
    def Init():
        return State_State(Loc_Gate(), default__.MAX__HEALTH, _dafny.SeqWithoutIsStrInference([]), _dafny.Set({}), default__.SHADOW__MAX__HP, default__.HOLLOW__KNIGHT__MAX__HP, default__.GUARDIANS__MAX__HP, _dafny.SeqWithoutIsStrInference([]), _dafny.Set({}), Option_None(), 0)

    @staticmethod
    def Has(s, i):
        return (i) in ((s).inv)

    @staticmethod
    def F(s, f):
        return (f) in ((s).flags)

    @staticmethod
    def Max(a, b):
        if (a) >= (b):
            return a
        elif True:
            return b

    @staticmethod
    def Min(a, b):
        if (a) <= (b):
            return a
        elif True:
            return b

    @staticmethod
    def NoDup(xs):
        def lambda0_(forall_var_0_):
            def lambda1_(forall_var_1_):
                d_1_j_: int = forall_var_1_
                return not ((((0) <= (d_0_i_)) and ((d_0_i_) < (d_1_j_))) and ((d_1_j_) < (len(xs)))) or (((xs)[d_0_i_]) != ((xs)[d_1_j_]))

            d_0_i_: int = forall_var_0_
            return _dafny.quantifier(_dafny.IntegerRange((d_0_i_) + (1), len(xs)), True, lambda1_)

        return _dafny.quantifier(_dafny.IntegerRange(0, len(xs)), True, lambda0_)

    @staticmethod
    def Remove(xs, x):
        d_0___accumulator_ = _dafny.SeqWithoutIsStrInference([])
        while True:
            with _dafny.label():
                if (len(xs)) == (0):
                    return (d_0___accumulator_) + (_dafny.SeqWithoutIsStrInference([]))
                elif ((xs)[0]) == (x):
                    in0_ = _dafny.SeqWithoutIsStrInference((xs)[1::])
                    in1_ = x
                    xs = in0_
                    x = in1_
                    raise _dafny.TailCall()
                elif True:
                    d_0___accumulator_ = (d_0___accumulator_) + (_dafny.SeqWithoutIsStrInference([(xs)[0]]))
                    in2_ = _dafny.SeqWithoutIsStrInference((xs)[1::])
                    in3_ = x
                    xs = in2_
                    x = in3_
                    raise _dafny.TailCall()
                break

    @staticmethod
    def NpcLoc(n):
        source0_ = n
        if True:
            if source0_.is_Aldric:
                return Loc_Gate()
        if True:
            if source0_.is_Tomas:
                return Loc_Courtyard()
        if True:
            if source0_.is_Elowen:
                return Loc_Library()
        if True:
            if source0_.is_Shadow:
                return Loc_Crypt()
        if True:
            return Loc_ThroneRoom()

    @staticmethod
    def MetFlag(n):
        source0_ = n
        if True:
            if source0_.is_Aldric:
                return Flag_MetAldric()
        if True:
            if source0_.is_Tomas:
                return Flag_MetTomas()
        if True:
            if source0_.is_Elowen:
                return Flag_MetElowen()
        if True:
            if source0_.is_Shadow:
                return Flag_MetShadow()
        if True:
            return Flag_MetHollowKnight()

    @staticmethod
    def DoorFlag(d):
        source0_ = d
        if True:
            if source0_.is_CourtyardGate:
                return Flag_GateOpen()
        if True:
            if source0_.is_LibraryDoor:
                return Flag_LibraryOpen()
        if True:
            if source0_.is_StairSeal:
                return Flag_StairOpen()
        if True:
            if source0_.is_HiddenDoor:
                return Flag_HiddenOpen()
        if True:
            if source0_.is_ChapelTrapdoor:
                return Flag_ShortcutOpen()
        if True:
            if source0_.is_PrisonGate:
                return Flag_PrisonOpen()
        if True:
            return Flag_HeartOpen()

    @staticmethod
    def DoorSideA(d):
        source0_ = d
        if True:
            if source0_.is_CourtyardGate:
                return Loc_Gate()
        if True:
            if source0_.is_LibraryDoor:
                return Loc_Courtyard()
        if True:
            if source0_.is_StairSeal:
                return Loc_Courtyard()
        if True:
            if source0_.is_HiddenDoor:
                return Loc_ThroneRoom()
        if True:
            if source0_.is_ChapelTrapdoor:
                return Loc_Chapel()
        if True:
            if source0_.is_PrisonGate:
                return Loc_GuardiansHall()
        if True:
            return Loc_Crypt()

    @staticmethod
    def DoorSideB(d):
        source0_ = d
        if True:
            if source0_.is_CourtyardGate:
                return Loc_Courtyard()
        if True:
            if source0_.is_LibraryDoor:
                return Loc_Library()
        if True:
            if source0_.is_StairSeal:
                return Loc_EastStair()
        if True:
            if source0_.is_HiddenDoor:
                return Loc_HiddenStair()
        if True:
            if source0_.is_ChapelTrapdoor:
                return Loc_Catacombs()
        if True:
            if source0_.is_PrisonGate:
                return Loc_Crypt()
        if True:
            return Loc_HeartChamber()

    @staticmethod
    def OpensFrom(d, l):
        source0_ = d
        if True:
            if source0_.is_CourtyardGate:
                return ((l) == (Loc_Gate())) or ((l) == (Loc_Courtyard()))
        if True:
            if source0_.is_LibraryDoor:
                return ((l) == (Loc_Courtyard())) or ((l) == (Loc_Library()))
        if True:
            if source0_.is_StairSeal:
                return ((l) == (Loc_Courtyard())) or ((l) == (Loc_EastStair()))
        if True:
            if source0_.is_HiddenDoor:
                return (l) == (Loc_ThroneRoom())
        if True:
            if source0_.is_ChapelTrapdoor:
                return (l) == (Loc_Catacombs())
        if True:
            if source0_.is_PrisonGate:
                return (l) == (Loc_GuardiansHall())
        if True:
            return (l) == (Loc_Crypt())

    @staticmethod
    def DoorItemsHeld(s, d):
        source0_ = d
        if True:
            if source0_.is_CourtyardGate:
                return default__.Has(s, Item_IronKey())
        if True:
            if source0_.is_LibraryDoor:
                return default__.Has(s, Item_BrassKey())
        if True:
            if source0_.is_StairSeal:
                return default__.Has(s, Item_Rune())
        if True:
            if source0_.is_HiddenDoor:
                return default__.Evidence(s)
        if True:
            if source0_.is_ChapelTrapdoor:
                return True
        if True:
            if source0_.is_PrisonGate:
                return True
        if True:
            return True

    @staticmethod
    def DoorCondition(s, d):
        source0_ = d
        if True:
            if source0_.is_CourtyardGate:
                return True
        if True:
            if source0_.is_LibraryDoor:
                return True
        if True:
            if source0_.is_StairSeal:
                return True
        if True:
            if source0_.is_HiddenDoor:
                return default__.HasVerdict(s)
        if True:
            if source0_.is_ChapelTrapdoor:
                return True
        if True:
            if source0_.is_PrisonGate:
                return default__.F(s, Flag_GuardiansOvercome())
        if True:
            return (((s).shadowHp) == (0)) or ((default__.F(s, Flag_SealTruth())) and (default__.F(s, Flag_SealCourage())))

    @staticmethod
    def Link(a, b):
        return (((((((((((((((((((a) == (Loc_Gate())) and ((b) == (Loc_Courtyard()))) or (((a) == (Loc_Gate())) and ((b) == (Loc_Barracks())))) or (((a) == (Loc_Courtyard())) and ((b) == (Loc_Library())))) or (((a) == (Loc_Courtyard())) and ((b) == (Loc_Chapel())))) or (((a) == (Loc_Courtyard())) and ((b) == (Loc_EastStair())))) or (((a) == (Loc_Chapel())) and ((b) == (Loc_Catacombs())))) or (((a) == (Loc_EastStair())) and ((b) == (Loc_RoyalGallery())))) or (((a) == (Loc_RoyalGallery())) and ((b) == (Loc_RoyalHall())))) or (((a) == (Loc_RoyalGallery())) and ((b) == (Loc_AlchemyLab())))) or (((a) == (Loc_RoyalGallery())) and ((b) == (Loc_HallOfMemories())))) or (((a) == (Loc_RoyalGallery())) and ((b) == (Loc_ThroneRoom())))) or (((a) == (Loc_RoyalHall())) and ((b) == (Loc_Bedchamber())))) or (((a) == (Loc_ThroneRoom())) and ((b) == (Loc_HiddenStair())))) or (((a) == (Loc_HiddenStair())) and ((b) == (Loc_Catacombs())))) or (((a) == (Loc_Catacombs())) and ((b) == (Loc_LostSouls())))) or (((a) == (Loc_Catacombs())) and ((b) == (Loc_GuardiansHall())))) or (((a) == (Loc_GuardiansHall())) and ((b) == (Loc_Crypt())))) or (((a) == (Loc_Crypt())) and ((b) == (Loc_HeartChamber())))

    @staticmethod
    def Adjacent(a, b):
        return (default__.Link(a, b)) or (default__.Link(b, a))

    @staticmethod
    def DoorBetween(a, b):
        if (((a) == (Loc_Gate())) and ((b) == (Loc_Courtyard()))) or (((a) == (Loc_Courtyard())) and ((b) == (Loc_Gate()))):
            return Option_Some(Door_CourtyardGate())
        elif (((a) == (Loc_Courtyard())) and ((b) == (Loc_Library()))) or (((a) == (Loc_Library())) and ((b) == (Loc_Courtyard()))):
            return Option_Some(Door_LibraryDoor())
        elif (((a) == (Loc_Courtyard())) and ((b) == (Loc_EastStair()))) or (((a) == (Loc_EastStair())) and ((b) == (Loc_Courtyard()))):
            return Option_Some(Door_StairSeal())
        elif (((a) == (Loc_ThroneRoom())) and ((b) == (Loc_HiddenStair()))) or (((a) == (Loc_HiddenStair())) and ((b) == (Loc_ThroneRoom()))):
            return Option_Some(Door_HiddenDoor())
        elif (((a) == (Loc_Chapel())) and ((b) == (Loc_Catacombs()))) or (((a) == (Loc_Catacombs())) and ((b) == (Loc_Chapel()))):
            return Option_Some(Door_ChapelTrapdoor())
        elif (((a) == (Loc_GuardiansHall())) and ((b) == (Loc_Crypt()))) or (((a) == (Loc_Crypt())) and ((b) == (Loc_GuardiansHall()))):
            return Option_Some(Door_PrisonGate())
        elif (((a) == (Loc_Crypt())) and ((b) == (Loc_HeartChamber()))) or (((a) == (Loc_HeartChamber())) and ((b) == (Loc_Crypt()))):
            return Option_Some(Door_HeartDoor())
        elif True:
            return Option_None()

    @staticmethod
    def VisitFlag(l):
        source0_ = l
        if True:
            if source0_.is_Gate:
                return Option_None()
        if True:
            if source0_.is_Barracks:
                return Option_Some(Flag_VisitedBarracks())
        if True:
            if source0_.is_Courtyard:
                return Option_Some(Flag_VisitedCourtyard())
        if True:
            if source0_.is_Library:
                return Option_Some(Flag_VisitedLibrary())
        if True:
            if source0_.is_Chapel:
                return Option_Some(Flag_VisitedChapel())
        if True:
            if source0_.is_EastStair:
                return Option_Some(Flag_VisitedEastStair())
        if True:
            if source0_.is_RoyalGallery:
                return Option_Some(Flag_VisitedRoyalGallery())
        if True:
            if source0_.is_RoyalHall:
                return Option_Some(Flag_VisitedRoyalHall())
        if True:
            if source0_.is_Bedchamber:
                return Option_Some(Flag_VisitedBedchamber())
        if True:
            if source0_.is_AlchemyLab:
                return Option_Some(Flag_VisitedAlchemyLab())
        if True:
            if source0_.is_HallOfMemories:
                return Option_Some(Flag_VisitedHallOfMemories())
        if True:
            if source0_.is_ThroneRoom:
                return Option_Some(Flag_VisitedThroneRoom())
        if True:
            if source0_.is_HiddenStair:
                return Option_Some(Flag_VisitedHiddenStair())
        if True:
            if source0_.is_Catacombs:
                return Option_Some(Flag_VisitedCatacombs())
        if True:
            if source0_.is_LostSouls:
                return Option_Some(Flag_VisitedLostSouls())
        if True:
            if source0_.is_GuardiansHall:
                return Option_Some(Flag_VisitedGuardiansHall())
        if True:
            if source0_.is_Crypt:
                return Option_Some(Flag_VisitedCrypt())
        if True:
            return Option_Some(Flag_VisitedHeartChamber())

    @staticmethod
    def Level(l):
        source0_ = l
        if True:
            if source0_.is_Gate:
                return 1
        if True:
            if source0_.is_Barracks:
                return 1
        if True:
            if source0_.is_Courtyard:
                return 1
        if True:
            if source0_.is_Library:
                return 1
        if True:
            if source0_.is_Chapel:
                return 1
        if True:
            if source0_.is_EastStair:
                return 1
        if True:
            if source0_.is_RoyalGallery:
                return 2
        if True:
            if source0_.is_RoyalHall:
                return 2
        if True:
            if source0_.is_Bedchamber:
                return 2
        if True:
            if source0_.is_AlchemyLab:
                return 2
        if True:
            if source0_.is_HallOfMemories:
                return 2
        if True:
            if source0_.is_ThroneRoom:
                return 2
        if True:
            if source0_.is_HiddenStair:
                return 2
        if True:
            if source0_.is_Catacombs:
                return 3
        if True:
            if source0_.is_LostSouls:
                return 3
        if True:
            if source0_.is_GuardiansHall:
                return 3
        if True:
            if source0_.is_Crypt:
                return 3
        if True:
            return 3

    @staticmethod
    def CanRead(s, b):
        source0_ = b
        if True:
            if source0_.is_Chronicle:
                return ((s).loc) == (Loc_Library())
        if True:
            if source0_.is_HollowNight:
                return ((s).loc) == (Loc_Library())
        if True:
            if source0_.is_VigilVerse:
                return ((s).loc) == (Loc_Library())
        if True:
            if source0_.is_GuardRoll:
                return ((s).loc) == (Loc_Barracks())
        if True:
            if source0_.is_GuardOath:
                return ((s).loc) == (Loc_Barracks())
        if True:
            if source0_.is_WatchLog:
                return ((s).loc) == (Loc_Barracks())
        if True:
            if source0_.is_BookOfTheLost:
                return ((s).loc) == (Loc_Chapel())
        if True:
            if source0_.is_IsoldePortrait:
                return ((s).loc) == (Loc_RoyalHall())
        if True:
            if source0_.is_LabNotes:
                return ((s).loc) == (Loc_AlchemyLab())
        if True:
            if source0_.is_JournalText:
                return default__.Has(s, Item_Journal())
        if True:
            return default__.Has(s, Item_Decree())

    @staticmethod
    def BookFlag(b):
        source0_ = b
        if True:
            if source0_.is_VigilVerse:
                return Option_Some(Flag_KnowsBrazierOrder())
        if True:
            if source0_.is_GuardRoll:
                return Option_Some(Flag_KnowsKnightName())
        if True:
            if source0_.is_GuardOath:
                return Option_Some(Flag_KnowsGuardOath())
        if True:
            if source0_.is_BookOfTheLost:
                return Option_Some(Flag_KnowsLostNames())
        if True:
            if source0_.is_IsoldePortrait:
                return Option_Some(Flag_ReadPortrait())
        if True:
            if source0_.is_LabNotes:
                return Option_Some(Flag_KnowsReagent())
        if True:
            if source0_.is_Chronicle:
                return Option_None()
        if True:
            if source0_.is_HollowNight:
                return Option_None()
        if True:
            if source0_.is_WatchLog:
                return Option_None()
        if True:
            if source0_.is_JournalText:
                return Option_None()
        if True:
            return Option_None()

    @staticmethod
    def SealLoc(x):
        source0_ = x
        if True:
            if source0_.is_Truth:
                return Loc_Catacombs()
        if True:
            if source0_.is_Courage:
                return Loc_GuardiansHall()
        if True:
            return Loc_LostSouls()

    @staticmethod
    def SealFlag(x):
        source0_ = x
        if True:
            if source0_.is_Truth:
                return Flag_SealTruth()
        if True:
            if source0_.is_Courage:
                return Flag_SealCourage()
        if True:
            return Flag_SealMercy()

    @staticmethod
    def Evidence(s):
        return ((default__.Has(s, Item_Journal())) and (default__.Has(s, Item_Crystal()))) and (default__.Has(s, Item_Decree()))

    @staticmethod
    def HasVerdict(s):
        return ((default__.F(s, Flag_AldricForgiven())) or (default__.F(s, Flag_AldricCondemned()))) or (default__.F(s, Flag_AldricEnlisted()))

    @staticmethod
    def OneVerdict(s):
        return ((not((default__.F(s, Flag_AldricForgiven())) and (default__.F(s, Flag_AldricCondemned())))) and (not((default__.F(s, Flag_AldricForgiven())) and (default__.F(s, Flag_AldricEnlisted()))))) and (not((default__.F(s, Flag_AldricCondemned())) and (default__.F(s, Flag_AldricEnlisted()))))

    @staticmethod
    def MercyShown(s):
        return ((default__.F(s, Flag_HollowKnightRedeemed())) or (default__.F(s, Flag_AldricForgiven()))) or (default__.F(s, Flag_AldricEnlisted()))

    @staticmethod
    def AllSeals(s):
        return ((default__.F(s, Flag_SealTruth())) and (default__.F(s, Flag_SealCourage()))) and (default__.F(s, Flag_SealMercy()))

    @staticmethod
    def SealReady(s, x, ans):
        source0_ = x
        if True:
            if source0_.is_Truth:
                return ((default__.Evidence(s)) and (default__.F(s, Flag_MemorySeen()))) and ((ans) == (default__.TRUTH__ANSWER))
        if True:
            if source0_.is_Courage:
                return default__.F(s, Flag_GuardiansOvercome())
        if True:
            return ((default__.F(s, Flag_SoulsRemembered())) and (default__.F(s, Flag_CorvinUnderstood()))) and (default__.MercyShown(s))

    @staticmethod
    def UpperOpen(s):
        return (default__.F(s, Flag_GateOpen())) and (default__.F(s, Flag_StairOpen()))

    @staticmethod
    def LowerOpen(s):
        return (default__.UpperOpen(s)) and (default__.F(s, Flag_HiddenOpen()))

    @staticmethod
    def PathOpen(s, l):
        source0_ = l
        if True:
            if source0_.is_Gate:
                return True
        if True:
            if source0_.is_Barracks:
                return True
        if True:
            if source0_.is_Courtyard:
                return default__.F(s, Flag_GateOpen())
        if True:
            if source0_.is_Chapel:
                return default__.F(s, Flag_GateOpen())
        if True:
            if source0_.is_Library:
                return (default__.F(s, Flag_GateOpen())) and (default__.F(s, Flag_LibraryOpen()))
        if True:
            if source0_.is_EastStair:
                return default__.UpperOpen(s)
        if True:
            if source0_.is_RoyalGallery:
                return default__.UpperOpen(s)
        if True:
            if source0_.is_RoyalHall:
                return default__.UpperOpen(s)
        if True:
            if source0_.is_Bedchamber:
                return default__.UpperOpen(s)
        if True:
            if source0_.is_AlchemyLab:
                return default__.UpperOpen(s)
        if True:
            if source0_.is_HallOfMemories:
                return default__.UpperOpen(s)
        if True:
            if source0_.is_ThroneRoom:
                return default__.UpperOpen(s)
        if True:
            if source0_.is_HiddenStair:
                return default__.LowerOpen(s)
        if True:
            if source0_.is_Catacombs:
                return default__.LowerOpen(s)
        if True:
            if source0_.is_LostSouls:
                return default__.LowerOpen(s)
        if True:
            if source0_.is_GuardiansHall:
                return default__.LowerOpen(s)
        if True:
            if source0_.is_Crypt:
                return (default__.LowerOpen(s)) and (default__.F(s, Flag_PrisonOpen()))
        if True:
            return ((default__.LowerOpen(s)) and (default__.F(s, Flag_PrisonOpen()))) and (default__.F(s, Flag_HeartOpen()))

    @staticmethod
    def VisitedOk(s, l):
        return not (((default__.VisitFlag(l)).is_Some) and (default__.F(s, (default__.VisitFlag(l)).value))) or (default__.PathOpen(s, l))

    @staticmethod
    def Owner(a):
        source0_ = a
        if True:
            if source0_.is_GiveIronKey:
                return Option_Some(Npc_Aldric())
        if True:
            if source0_.is_StealKey:
                return Option_Some(Npc_Aldric())
        if True:
            if source0_.is_OffendAldric:
                return Option_Some(Npc_Aldric())
        if True:
            if source0_.is_ForgivePlayer:
                return Option_Some(Npc_Aldric())
        if True:
            if source0_.is_AldricConfesses:
                return Option_Some(Npc_Aldric())
        if True:
            if source0_.is_ForgiveAldric:
                return Option_Some(Npc_Aldric())
        if True:
            if source0_.is_CondemnAldric:
                return Option_Some(Npc_Aldric())
        if True:
            if source0_.is_EnlistAldric:
                return Option_Some(Npc_Aldric())
        if True:
            if source0_.is_RevealFountainHint:
                return Option_Some(Npc_Tomas())
        if True:
            if source0_.is_RevealPassage:
                return Option_Some(Npc_Tomas())
        if True:
            if source0_.is_RevealBrazierOrder:
                return Option_Some(Npc_Elowen())
        if True:
            if source0_.is_HollowKnightRemembers:
                return Option_Some(Npc_HollowKnight())
        if True:
            if source0_.is_FightHollowKnight:
                return Option_Some(Npc_HollowKnight())
        if True:
            if source0_.is_NegotiateShadow:
                return Option_Some(Npc_Shadow())
        if True:
            if source0_.is_FightShadow:
                return Option_Some(Npc_Shadow())
        if True:
            if source0_.is_AcknowledgeSacrifice:
                return Option_Some(Npc_Shadow())
        if True:
            if source0_.is_TalkTo:
                return Option_None()
        if True:
            if source0_.is_EnterArea:
                return Option_None()
        if True:
            if source0_.is_OpenDoor:
                return Option_None()
        if True:
            if source0_.is_SearchFountain:
                return Option_None()
        if True:
            if source0_.is_OpenChest:
                return Option_None()
        if True:
            if source0_.is_ReadBook:
                return Option_None()
        if True:
            if source0_.is_LightBrazier:
                return Option_None()
        if True:
            if source0_.is_TakeRune:
                return Option_None()
        if True:
            if source0_.is_DrinkPotion:
                return Option_None()
        if True:
            if source0_.is_SearchDesk:
                return Option_None()
        if True:
            if source0_.is_UseReagent:
                return Option_None()
        if True:
            if source0_.is_SearchShelf:
                return Option_None()
        if True:
            if source0_.is_ViewMemory:
                return Option_None()
        if True:
            if source0_.is_TakeDecree:
                return Option_None()
        if True:
            if source0_.is_FightGuardians:
                return Option_None()
        if True:
            if source0_.is_ReciteOath:
                return Option_None()
        if True:
            if source0_.is_RememberSouls:
                return Option_None()
        if True:
            if source0_.is_ActivateSeal:
                return Option_None()
        if True:
            if source0_.is_DestroyHeart:
                return Option_None()
        if True:
            return Option_None()

    @staticmethod
    def WorldAction(a):
        source0_ = a
        if True:
            if source0_.is_TalkTo:
                return True
        if True:
            if source0_.is_EnterArea:
                return True
        if True:
            if source0_.is_OpenDoor:
                return True
        if True:
            if source0_.is_SearchFountain:
                return True
        if True:
            if source0_.is_OpenChest:
                return True
        if True:
            if source0_.is_ReadBook:
                return True
        if True:
            if source0_.is_LightBrazier:
                return True
        if True:
            if source0_.is_TakeRune:
                return True
        if True:
            if source0_.is_DrinkPotion:
                return True
        if True:
            if source0_.is_FightShadow:
                return True
        if True:
            if source0_.is_SearchDesk:
                return True
        if True:
            if source0_.is_UseReagent:
                return True
        if True:
            if source0_.is_SearchShelf:
                return True
        if True:
            if source0_.is_ViewMemory:
                return True
        if True:
            if source0_.is_FightHollowKnight:
                return True
        if True:
            if source0_.is_TakeDecree:
                return True
        if True:
            if source0_.is_FightGuardians:
                return True
        if True:
            if source0_.is_ReciteOath:
                return True
        if True:
            if source0_.is_RememberSouls:
                return True
        if True:
            if source0_.is_ActivateSeal:
                return True
        if True:
            if source0_.is_DestroyHeart:
                return True
        if True:
            if source0_.is_TakeUpVigil:
                return True
        if True:
            if source0_.is_GiveIronKey:
                return False
        if True:
            if source0_.is_StealKey:
                return False
        if True:
            if source0_.is_OffendAldric:
                return False
        if True:
            if source0_.is_ForgivePlayer:
                return False
        if True:
            if source0_.is_AldricConfesses:
                return False
        if True:
            if source0_.is_ForgiveAldric:
                return False
        if True:
            if source0_.is_CondemnAldric:
                return False
        if True:
            if source0_.is_EnlistAldric:
                return False
        if True:
            if source0_.is_RevealFountainHint:
                return False
        if True:
            if source0_.is_RevealPassage:
                return False
        if True:
            if source0_.is_RevealBrazierOrder:
                return False
        if True:
            if source0_.is_HollowKnightRemembers:
                return False
        if True:
            if source0_.is_NegotiateShadow:
                return False
        if True:
            return False

    @staticmethod
    def Authorized(actor, a):
        source0_ = actor
        if True:
            if source0_.is_Player:
                return default__.WorldAction(a)
        if True:
            d_0_n_ = source0_.npc
            return (default__.Owner(a)) == (Option_Some(d_0_n_))

    @staticmethod
    def InvBounds(s):
        return ((((((0) <= ((s).health)) and (((s).health) <= (default__.MAX__HEALTH))) and (((0) <= ((s).shadowHp)) and (((s).shadowHp) <= (default__.SHADOW__MAX__HP)))) and (((0) <= ((s).knightHp)) and (((s).knightHp) <= (default__.HOLLOW__KNIGHT__MAX__HP)))) and (((0) <= ((s).guardiansHp)) and (((s).guardiansHp) <= (default__.GUARDIANS__MAX__HP)))) and (default__.NoDup((s).inv))

    @staticmethod
    def InvReach(s):
        return ((((((((((((((((((default__.PathOpen(s, (s).loc)) and (not ((default__.VisitFlag((s).loc)).is_Some) or (default__.F(s, (default__.VisitFlag((s).loc)).value)))) and (default__.VisitedOk(s, Loc_Barracks()))) and (default__.VisitedOk(s, Loc_Courtyard()))) and (default__.VisitedOk(s, Loc_Library()))) and (default__.VisitedOk(s, Loc_Chapel()))) and (default__.VisitedOk(s, Loc_EastStair()))) and (default__.VisitedOk(s, Loc_RoyalGallery()))) and (default__.VisitedOk(s, Loc_RoyalHall()))) and (default__.VisitedOk(s, Loc_Bedchamber()))) and (default__.VisitedOk(s, Loc_AlchemyLab()))) and (default__.VisitedOk(s, Loc_HallOfMemories()))) and (default__.VisitedOk(s, Loc_ThroneRoom()))) and (default__.VisitedOk(s, Loc_HiddenStair()))) and (default__.VisitedOk(s, Loc_Catacombs()))) and (default__.VisitedOk(s, Loc_LostSouls()))) and (default__.VisitedOk(s, Loc_GuardiansHall()))) and (default__.VisitedOk(s, Loc_Crypt()))) and (default__.VisitedOk(s, Loc_HeartChamber()))

    @staticmethod
    def InvDoors(s):
        return ((((((((((not (default__.F(s, Flag_GateOpen())) or (default__.Has(s, Item_IronKey()))) and (not (default__.F(s, Flag_LibraryOpen())) or (default__.Has(s, Item_BrassKey())))) and (not (default__.F(s, Flag_StairOpen())) or (default__.F(s, Flag_RuneTaken())))) and (not (default__.F(s, Flag_HiddenOpen())) or ((default__.Evidence(s)) and (default__.HasVerdict(s))))) and (not (default__.F(s, Flag_PrisonOpen())) or (default__.F(s, Flag_GuardiansOvercome())))) and (not (default__.F(s, Flag_HeartOpen())) or ((((s).shadowHp) == (0)) or ((default__.F(s, Flag_SealTruth())) and (default__.F(s, Flag_SealCourage())))))) and (not (default__.F(s, Flag_ShortcutOpen())) or (default__.F(s, Flag_VisitedCatacombs())))) and (not ((default__.F(s, Flag_LibraryOpen())) or (default__.F(s, Flag_StairOpen()))) or (default__.F(s, Flag_GateOpen())))) and (not (default__.F(s, Flag_HiddenOpen())) or (default__.F(s, Flag_StairOpen())))) and (not (default__.F(s, Flag_PrisonOpen())) or (default__.F(s, Flag_HiddenOpen())))) and (not (default__.F(s, Flag_HeartOpen())) or (default__.F(s, Flag_PrisonOpen())))

    @staticmethod
    def InvItems(s):
        return (((((((((((((default__.Has(s, Item_IronKey())) == ((default__.F(s, Flag_KnightTrust())) or (default__.F(s, Flag_KeyStolen())))) and ((default__.Has(s, Item_BrassKey())) == (default__.F(s, Flag_FountainSearched())))) and (not (default__.Has(s, Item_Potion())) or ((default__.F(s, Flag_ChestOpened())) or (default__.F(s, Flag_ShelfSearched()))))) and (not (default__.Has(s, Item_Rune())) or (default__.F(s, Flag_RuneTaken())))) and (not (default__.F(s, Flag_RuneTaken())) or (default__.F(s, Flag_ReliquaryOpen())))) and ((default__.Has(s, Item_Journal())) == (default__.F(s, Flag_DeskSearched())))) and (not (default__.F(s, Flag_DeskSearched())) or (default__.F(s, Flag_ReadPortrait())))) and ((default__.Has(s, Item_Crystal())) == (default__.F(s, Flag_CrystalAwakened())))) and ((default__.Has(s, Item_Decree())) == (default__.F(s, Flag_DecreeTaken())))) and (not (default__.F(s, Flag_DecreeTaken())) or ((((s).knightHp) == (0)) or (default__.F(s, Flag_HollowKnightRedeemed()))))) and (((s).lit) <= (default__.SOLUTION))) and (not (default__.F(s, Flag_ReliquaryOpen())) or (((s).lit) == (default__.SOLUTION)))) and ((default__.F(s, Flag_FoundContradiction())) == (((Book_Chronicle()) in ((s).read)) and ((Book_HollowNight()) in ((s).read))))

    @staticmethod
    def InvStory(s):
        return ((((((((((((not (default__.F(s, Flag_HollowKnightRedeemed())) or (((((s).knightHp) > (0)) and (default__.F(s, Flag_KnowsKnightName()))) and (default__.F(s, Flag_MemorySeen())))) and ((default__.F(s, Flag_GuardiansOvercome())) == ((((s).guardiansHp) == (0)) or (default__.F(s, Flag_OathRecited()))))) and (not (default__.F(s, Flag_OathRecited())) or (default__.F(s, Flag_KnowsGuardOath())))) and (default__.OneVerdict(s))) and (not (default__.HasVerdict(s)) or (default__.F(s, Flag_AldricConfessed())))) and (not (default__.F(s, Flag_AldricConfessed())) or (default__.Evidence(s)))) and (not (default__.F(s, Flag_AldricEnlisted())) or (default__.F(s, Flag_KnowsGuardOath())))) and (not (default__.F(s, Flag_MemorySeen())) or (default__.Has(s, Item_Crystal())))) and (not (default__.F(s, Flag_CorvinUnderstood())) or (default__.F(s, Flag_MemorySeen())))) and (not (default__.F(s, Flag_SealTruth())) or ((default__.Evidence(s)) and (default__.F(s, Flag_MemorySeen()))))) and (not (default__.F(s, Flag_SealCourage())) or (default__.F(s, Flag_GuardiansOvercome())))) and (not (default__.F(s, Flag_SealMercy())) or (((default__.F(s, Flag_SoulsRemembered())) and (default__.F(s, Flag_CorvinUnderstood()))) and (default__.MercyShown(s))))) and (not (default__.F(s, Flag_SoulsRemembered())) or (default__.F(s, Flag_KnowsLostNames())))

    @staticmethod
    def InvProgress(s):
        return (((((not ((((((default__.F(s, Flag_MetTomas())) or (default__.F(s, Flag_TomasHint()))) or (default__.F(s, Flag_FountainSearched()))) or (default__.F(s, Flag_ChestOpened()))) or (default__.F(s, Flag_TomasPassageHint()))) or (default__.F(s, Flag_KnowsLostNames()))) or (default__.F(s, Flag_GateOpen()))) and (not ((((default__.F(s, Flag_MetElowen())) or (default__.F(s, Flag_KnowsBrazierOrder()))) or (default__.F(s, Flag_ReliquaryOpen()))) or (default__.F(s, Flag_FoundContradiction()))) or (default__.F(s, Flag_LibraryOpen())))) and (not ((((((((((default__.F(s, Flag_MetHollowKnight())) or (default__.F(s, Flag_ReadPortrait()))) or (default__.F(s, Flag_KnowsReagent()))) or (default__.F(s, Flag_DeskSearched()))) or (default__.F(s, Flag_CrystalAwakened()))) or (default__.F(s, Flag_ShelfSearched()))) or (default__.F(s, Flag_MemorySeen()))) or (default__.F(s, Flag_DecreeTaken()))) or (default__.F(s, Flag_HollowKnightRedeemed()))) or (((s).knightHp) < (default__.HOLLOW__KNIGHT__MAX__HP))) or (default__.F(s, Flag_StairOpen())))) and (not (((((((default__.F(s, Flag_SoulsRemembered())) or (default__.F(s, Flag_OathRecited()))) or (default__.F(s, Flag_GuardiansOvercome()))) or (((s).guardiansHp) < (default__.GUARDIANS__MAX__HP))) or (default__.F(s, Flag_SealTruth()))) or (default__.F(s, Flag_SealCourage()))) or (default__.F(s, Flag_SealMercy()))) or (default__.F(s, Flag_HiddenOpen())))) and (not (((default__.F(s, Flag_MetShadow())) or (default__.F(s, Flag_CorvinUnderstood()))) or (((s).shadowHp) < (default__.SHADOW__MAX__HP))) or (default__.F(s, Flag_PrisonOpen())))) and (not ((default__.F(s, Flag_HeartDestroyed())) or (default__.F(s, Flag_VigilTaken()))) or (default__.F(s, Flag_HeartOpen())))

    @staticmethod
    def InvEndings(s):
        return (((((not (((s).ending) == (Option_Some(Ending_Peaceful()))) or ((((default__.AllSeals(s)) and (default__.F(s, Flag_RuneTaken()))) and (not(default__.Has(s, Item_Rune())))) and (((s).shadowHp) > (0)))) and ((((s).ending) == (Option_Some(Ending_CombatVictory()))) == (default__.F(s, Flag_HeartDestroyed())))) and (not (default__.F(s, Flag_HeartDestroyed())) or (((s).shadowHp) == (0)))) and ((((s).ending) == (Option_Some(Ending_EternalGuardian()))) == (default__.F(s, Flag_VigilTaken())))) and (not (default__.F(s, Flag_VigilTaken())) or ((((default__.F(s, Flag_SealTruth())) and (default__.F(s, Flag_SealCourage()))) and (default__.F(s, Flag_CorvinUnderstood()))) and (((s).shadowHp) > (0))))) and ((((s).ending) == (Option_Some(Ending_Defeat()))) == (((s).health) == (0)))

    @staticmethod
    def Inv(s):
        return ((((((default__.InvBounds(s)) and (default__.InvReach(s))) and (default__.InvDoors(s))) and (default__.InvItems(s))) and (default__.InvStory(s))) and (default__.InvProgress(s))) and (default__.InvEndings(s))

    @staticmethod
    def Pre(s, a):
        def lambda0_():
            source0_ = a
            if True:
                if source0_.is_TalkTo:
                    d_0_n_ = source0_.npc
                    return (default__.NpcLoc(d_0_n_)) == ((s).loc)
            if True:
                if source0_.is_EnterArea:
                    d_1_area_ = source0_.area
                    return (((d_1_area_) != ((s).loc)) and (default__.Adjacent((s).loc, d_1_area_))) and (((default__.DoorBetween((s).loc, d_1_area_)).is_None) or (default__.F(s, default__.DoorFlag((default__.DoorBetween((s).loc, d_1_area_)).value))))
            if True:
                if source0_.is_OpenDoor:
                    d_2_d_ = source0_.door
                    return (((((((s).loc) == (default__.DoorSideA(d_2_d_))) or (((s).loc) == (default__.DoorSideB(d_2_d_)))) and (not(default__.F(s, default__.DoorFlag(d_2_d_))))) and (default__.OpensFrom(d_2_d_, (s).loc))) and (default__.DoorItemsHeld(s, d_2_d_))) and (default__.DoorCondition(s, d_2_d_))
            if True:
                if source0_.is_SearchFountain:
                    return (((s).loc) == (Loc_Courtyard())) and (not(default__.F(s, Flag_FountainSearched())))
            if True:
                if source0_.is_OpenChest:
                    return ((((s).loc) == (Loc_Courtyard())) and (not(default__.F(s, Flag_ChestOpened())))) and (not(default__.Has(s, Item_Potion())))
            if True:
                if source0_.is_ReadBook:
                    d_3_b_ = source0_.book
                    return default__.CanRead(s, d_3_b_)
            if True:
                if source0_.is_LightBrazier:
                    d_4_b_ = source0_.brazier
                    return ((((s).loc) == (Loc_Library())) and (not(default__.F(s, Flag_ReliquaryOpen())))) and ((d_4_b_) not in ((s).lit))
            if True:
                if source0_.is_TakeRune:
                    return ((((s).loc) == (Loc_Library())) and (default__.F(s, Flag_ReliquaryOpen()))) and (not(default__.F(s, Flag_RuneTaken())))
            if True:
                if source0_.is_DrinkPotion:
                    return (default__.Has(s, Item_Potion())) and (((s).health) < (default__.MAX__HEALTH))
            if True:
                if source0_.is_FightShadow:
                    return (((s).loc) == (Loc_Crypt())) and (((s).shadowHp) > (0))
            if True:
                if source0_.is_SearchDesk:
                    return ((((s).loc) == (Loc_Bedchamber())) and (not(default__.F(s, Flag_DeskSearched())))) and (default__.F(s, Flag_ReadPortrait()))
            if True:
                if source0_.is_UseReagent:
                    return (((s).loc) == (Loc_AlchemyLab())) and (not(default__.F(s, Flag_CrystalAwakened())))
            if True:
                if source0_.is_SearchShelf:
                    return ((((s).loc) == (Loc_AlchemyLab())) and (not(default__.F(s, Flag_ShelfSearched())))) and (not(default__.Has(s, Item_Potion())))
            if True:
                if source0_.is_ViewMemory:
                    return ((((s).loc) == (Loc_HallOfMemories())) and (default__.Has(s, Item_Crystal()))) and (not(default__.F(s, Flag_MemorySeen())))
            if True:
                if source0_.is_FightHollowKnight:
                    return ((((s).loc) == (Loc_ThroneRoom())) and (not(default__.F(s, Flag_HollowKnightRedeemed())))) and (((s).knightHp) > (0))
            if True:
                if source0_.is_TakeDecree:
                    return ((((s).loc) == (Loc_ThroneRoom())) and (not(default__.F(s, Flag_DecreeTaken())))) and ((((s).knightHp) == (0)) or (default__.F(s, Flag_HollowKnightRedeemed())))
            if True:
                if source0_.is_FightGuardians:
                    return ((((s).loc) == (Loc_GuardiansHall())) and (not(default__.F(s, Flag_GuardiansOvercome())))) and (((s).guardiansHp) > (0))
            if True:
                if source0_.is_ReciteOath:
                    return ((((s).loc) == (Loc_GuardiansHall())) and (not(default__.F(s, Flag_GuardiansOvercome())))) and (default__.F(s, Flag_KnowsGuardOath()))
            if True:
                if source0_.is_RememberSouls:
                    return ((((s).loc) == (Loc_LostSouls())) and (not(default__.F(s, Flag_SoulsRemembered())))) and (default__.F(s, Flag_KnowsLostNames()))
            if True:
                if source0_.is_ActivateSeal:
                    d_5_x_ = source0_.seal
                    d_6_ans_ = source0_.answer
                    return ((((s).loc) == (default__.SealLoc(d_5_x_))) and (not(default__.F(s, default__.SealFlag(d_5_x_))))) and (default__.SealReady(s, d_5_x_, d_6_ans_))
            if True:
                if source0_.is_DestroyHeart:
                    return (((s).loc) == (Loc_HeartChamber())) and (((s).shadowHp) == (0))
            if True:
                if source0_.is_TakeUpVigil:
                    return ((((((s).loc) == (Loc_HeartChamber())) and (((s).shadowHp) > (0))) and (default__.F(s, Flag_SealTruth()))) and (default__.F(s, Flag_SealCourage()))) and (default__.F(s, Flag_CorvinUnderstood()))
            if True:
                if source0_.is_GiveIronKey:
                    return ((((s).loc) == (Loc_Gate())) and (not(default__.Has(s, Item_IronKey())))) and (not(default__.F(s, Flag_AldricOffended())))
            if True:
                if source0_.is_StealKey:
                    return (((s).loc) == (Loc_Gate())) and (not(default__.Has(s, Item_IronKey())))
            if True:
                if source0_.is_OffendAldric:
                    return ((((s).loc) == (Loc_Gate())) and (not(default__.F(s, Flag_AldricOffended())))) and (not(default__.F(s, Flag_KnightTrust())))
            if True:
                if source0_.is_ForgivePlayer:
                    return (((s).loc) == (Loc_Gate())) and (default__.F(s, Flag_AldricOffended()))
            if True:
                if source0_.is_AldricConfesses:
                    return ((((s).loc) == (Loc_Gate())) and (not(default__.F(s, Flag_AldricConfessed())))) and (default__.Evidence(s))
            if True:
                if source0_.is_ForgiveAldric:
                    return ((((s).loc) == (Loc_Gate())) and (not(default__.HasVerdict(s)))) and (default__.F(s, Flag_AldricConfessed()))
            if True:
                if source0_.is_CondemnAldric:
                    return ((((s).loc) == (Loc_Gate())) and (not(default__.HasVerdict(s)))) and (default__.F(s, Flag_AldricConfessed()))
            if True:
                if source0_.is_EnlistAldric:
                    return ((((s).loc) == (Loc_Gate())) and (not(default__.HasVerdict(s)))) and (default__.F(s, Flag_AldricConfessed()))
            if True:
                if source0_.is_RevealFountainHint:
                    return (((s).loc) == (Loc_Courtyard())) and (not(default__.F(s, Flag_TomasHint())))
            if True:
                if source0_.is_RevealPassage:
                    return ((((s).loc) == (Loc_Courtyard())) and (not(default__.F(s, Flag_TomasPassageHint())))) and (default__.Has(s, Item_Decree()))
            if True:
                if source0_.is_RevealBrazierOrder:
                    return (((s).loc) == (Loc_Library())) and (not(default__.F(s, Flag_KnowsBrazierOrder())))
            if True:
                if source0_.is_HollowKnightRemembers:
                    return ((((((s).loc) == (Loc_ThroneRoom())) and (not(default__.F(s, Flag_HollowKnightRedeemed())))) and (((s).knightHp) > (0))) and (default__.F(s, Flag_KnowsKnightName()))) and (default__.F(s, Flag_MemorySeen()))
            if True:
                if source0_.is_NegotiateShadow:
                    return (((s).loc) == (Loc_Crypt())) and (((s).shadowHp) > (0))
            if True:
                return (((((s).loc) == (Loc_Crypt())) and (((s).shadowHp) > (0))) and (not(default__.F(s, Flag_CorvinUnderstood())))) and (default__.F(s, Flag_MemorySeen()))

        return (((s).ending).is_None) and (lambda0_())

    @staticmethod
    def ReadEffect(s, b):
        d_0_r_ = ((s).read) | (_dafny.Set({b}))
        d_1_f_ = (((s).flags) | (_dafny.Set({(default__.BookFlag(b)).value})) if (default__.BookFlag(b)).is_Some else (s).flags)
        d_2_c_ = ((((b) == (Book_Chronicle())) or ((b) == (Book_HollowNight()))) and ((Book_Chronicle()) in (d_0_r_))) and ((Book_HollowNight()) in (d_0_r_))
        d_3_dt__update__tmp_h0_ = s
        d_4_dt__update_hflags_h0_ = ((d_1_f_) | (_dafny.Set({Flag_FoundContradiction()})) if d_2_c_ else d_1_f_)
        d_5_dt__update_hread_h0_ = d_0_r_
        return State_State((d_3_dt__update__tmp_h0_).loc, (d_3_dt__update__tmp_h0_).health, (d_3_dt__update__tmp_h0_).inv, d_4_dt__update_hflags_h0_, (d_3_dt__update__tmp_h0_).shadowHp, (d_3_dt__update__tmp_h0_).knightHp, (d_3_dt__update__tmp_h0_).guardiansHp, (d_3_dt__update__tmp_h0_).lit, d_5_dt__update_hread_h0_, (d_3_dt__update__tmp_h0_).ending, (d_3_dt__update__tmp_h0_).turn)

    @staticmethod
    def Do(s, a):
        source0_ = a
        if True:
            if source0_.is_TalkTo:
                d_0_n_ = source0_.npc
                d_1_dt__update__tmp_h0_ = s
                d_2_dt__update_hflags_h0_ = ((s).flags) | (_dafny.Set({default__.MetFlag(d_0_n_)}))
                return State_State((d_1_dt__update__tmp_h0_).loc, (d_1_dt__update__tmp_h0_).health, (d_1_dt__update__tmp_h0_).inv, d_2_dt__update_hflags_h0_, (d_1_dt__update__tmp_h0_).shadowHp, (d_1_dt__update__tmp_h0_).knightHp, (d_1_dt__update__tmp_h0_).guardiansHp, (d_1_dt__update__tmp_h0_).lit, (d_1_dt__update__tmp_h0_).read, (d_1_dt__update__tmp_h0_).ending, (d_1_dt__update__tmp_h0_).turn)
        if True:
            if source0_.is_EnterArea:
                d_3_area_ = source0_.area
                d_4_dt__update__tmp_h1_ = s
                d_5_dt__update_hflags_h1_ = (((s).flags) | (_dafny.Set({(default__.VisitFlag(d_3_area_)).value})) if (default__.VisitFlag(d_3_area_)).is_Some else (s).flags)
                d_6_dt__update_hloc_h0_ = d_3_area_
                return State_State(d_6_dt__update_hloc_h0_, (d_4_dt__update__tmp_h1_).health, (d_4_dt__update__tmp_h1_).inv, d_5_dt__update_hflags_h1_, (d_4_dt__update__tmp_h1_).shadowHp, (d_4_dt__update__tmp_h1_).knightHp, (d_4_dt__update__tmp_h1_).guardiansHp, (d_4_dt__update__tmp_h1_).lit, (d_4_dt__update__tmp_h1_).read, (d_4_dt__update__tmp_h1_).ending, (d_4_dt__update__tmp_h1_).turn)
        if True:
            if source0_.is_OpenDoor:
                d_7_d_ = source0_.door
                d_8_dt__update__tmp_h2_ = s
                d_9_dt__update_hflags_h2_ = ((s).flags) | (_dafny.Set({default__.DoorFlag(d_7_d_)}))
                return State_State((d_8_dt__update__tmp_h2_).loc, (d_8_dt__update__tmp_h2_).health, (d_8_dt__update__tmp_h2_).inv, d_9_dt__update_hflags_h2_, (d_8_dt__update__tmp_h2_).shadowHp, (d_8_dt__update__tmp_h2_).knightHp, (d_8_dt__update__tmp_h2_).guardiansHp, (d_8_dt__update__tmp_h2_).lit, (d_8_dt__update__tmp_h2_).read, (d_8_dt__update__tmp_h2_).ending, (d_8_dt__update__tmp_h2_).turn)
        if True:
            if source0_.is_SearchFountain:
                d_10_dt__update__tmp_h3_ = s
                d_11_dt__update_hinv_h0_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_BrassKey()]))
                d_12_dt__update_hflags_h3_ = ((s).flags) | (_dafny.Set({Flag_FountainSearched()}))
                return State_State((d_10_dt__update__tmp_h3_).loc, (d_10_dt__update__tmp_h3_).health, d_11_dt__update_hinv_h0_, d_12_dt__update_hflags_h3_, (d_10_dt__update__tmp_h3_).shadowHp, (d_10_dt__update__tmp_h3_).knightHp, (d_10_dt__update__tmp_h3_).guardiansHp, (d_10_dt__update__tmp_h3_).lit, (d_10_dt__update__tmp_h3_).read, (d_10_dt__update__tmp_h3_).ending, (d_10_dt__update__tmp_h3_).turn)
        if True:
            if source0_.is_OpenChest:
                d_13_dt__update__tmp_h4_ = s
                d_14_dt__update_hinv_h1_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_Potion()]))
                d_15_dt__update_hflags_h4_ = ((s).flags) | (_dafny.Set({Flag_ChestOpened()}))
                return State_State((d_13_dt__update__tmp_h4_).loc, (d_13_dt__update__tmp_h4_).health, d_14_dt__update_hinv_h1_, d_15_dt__update_hflags_h4_, (d_13_dt__update__tmp_h4_).shadowHp, (d_13_dt__update__tmp_h4_).knightHp, (d_13_dt__update__tmp_h4_).guardiansHp, (d_13_dt__update__tmp_h4_).lit, (d_13_dt__update__tmp_h4_).read, (d_13_dt__update__tmp_h4_).ending, (d_13_dt__update__tmp_h4_).turn)
        if True:
            if source0_.is_ReadBook:
                d_16_b_ = source0_.book
                return default__.ReadEffect(s, d_16_b_)
        if True:
            if source0_.is_LightBrazier:
                d_17_b_ = source0_.brazier
                d_18_attempt_ = ((s).lit) + (_dafny.SeqWithoutIsStrInference([d_17_b_]))
                if not((d_18_attempt_) <= (default__.SOLUTION)):
                    d_19_dt__update__tmp_h5_ = s
                    d_20_dt__update_hlit_h0_ = _dafny.SeqWithoutIsStrInference([])
                    return State_State((d_19_dt__update__tmp_h5_).loc, (d_19_dt__update__tmp_h5_).health, (d_19_dt__update__tmp_h5_).inv, (d_19_dt__update__tmp_h5_).flags, (d_19_dt__update__tmp_h5_).shadowHp, (d_19_dt__update__tmp_h5_).knightHp, (d_19_dt__update__tmp_h5_).guardiansHp, d_20_dt__update_hlit_h0_, (d_19_dt__update__tmp_h5_).read, (d_19_dt__update__tmp_h5_).ending, (d_19_dt__update__tmp_h5_).turn)
                elif (d_18_attempt_) == (default__.SOLUTION):
                    d_21_dt__update__tmp_h6_ = s
                    d_22_dt__update_hflags_h5_ = ((s).flags) | (_dafny.Set({Flag_ReliquaryOpen()}))
                    d_23_dt__update_hlit_h1_ = d_18_attempt_
                    return State_State((d_21_dt__update__tmp_h6_).loc, (d_21_dt__update__tmp_h6_).health, (d_21_dt__update__tmp_h6_).inv, d_22_dt__update_hflags_h5_, (d_21_dt__update__tmp_h6_).shadowHp, (d_21_dt__update__tmp_h6_).knightHp, (d_21_dt__update__tmp_h6_).guardiansHp, d_23_dt__update_hlit_h1_, (d_21_dt__update__tmp_h6_).read, (d_21_dt__update__tmp_h6_).ending, (d_21_dt__update__tmp_h6_).turn)
                elif True:
                    d_24_dt__update__tmp_h7_ = s
                    d_25_dt__update_hlit_h2_ = d_18_attempt_
                    return State_State((d_24_dt__update__tmp_h7_).loc, (d_24_dt__update__tmp_h7_).health, (d_24_dt__update__tmp_h7_).inv, (d_24_dt__update__tmp_h7_).flags, (d_24_dt__update__tmp_h7_).shadowHp, (d_24_dt__update__tmp_h7_).knightHp, (d_24_dt__update__tmp_h7_).guardiansHp, d_25_dt__update_hlit_h2_, (d_24_dt__update__tmp_h7_).read, (d_24_dt__update__tmp_h7_).ending, (d_24_dt__update__tmp_h7_).turn)
        if True:
            if source0_.is_TakeRune:
                d_26_dt__update__tmp_h8_ = s
                d_27_dt__update_hinv_h2_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_Rune()]))
                d_28_dt__update_hflags_h6_ = ((s).flags) | (_dafny.Set({Flag_RuneTaken()}))
                return State_State((d_26_dt__update__tmp_h8_).loc, (d_26_dt__update__tmp_h8_).health, d_27_dt__update_hinv_h2_, d_28_dt__update_hflags_h6_, (d_26_dt__update__tmp_h8_).shadowHp, (d_26_dt__update__tmp_h8_).knightHp, (d_26_dt__update__tmp_h8_).guardiansHp, (d_26_dt__update__tmp_h8_).lit, (d_26_dt__update__tmp_h8_).read, (d_26_dt__update__tmp_h8_).ending, (d_26_dt__update__tmp_h8_).turn)
        if True:
            if source0_.is_DrinkPotion:
                d_29_dt__update__tmp_h9_ = s
                d_30_dt__update_hhealth_h0_ = default__.Min(default__.MAX__HEALTH, ((s).health) + (default__.POTION__HEAL))
                d_31_dt__update_hinv_h3_ = default__.Remove((s).inv, Item_Potion())
                return State_State((d_29_dt__update__tmp_h9_).loc, d_30_dt__update_hhealth_h0_, d_31_dt__update_hinv_h3_, (d_29_dt__update__tmp_h9_).flags, (d_29_dt__update__tmp_h9_).shadowHp, (d_29_dt__update__tmp_h9_).knightHp, (d_29_dt__update__tmp_h9_).guardiansHp, (d_29_dt__update__tmp_h9_).lit, (d_29_dt__update__tmp_h9_).read, (d_29_dt__update__tmp_h9_).ending, (d_29_dt__update__tmp_h9_).turn)
        if True:
            if source0_.is_FightShadow:
                d_32_hp_ = default__.Max(0, ((s).shadowHp) - (default__.PLAYER__ATTACK))
                if (d_32_hp_) > (0):
                    d_33_dt__update__tmp_h10_ = s
                    d_34_dt__update_hhealth_h1_ = default__.Max(0, ((s).health) - (default__.SHADOW__ATTACK))
                    d_35_dt__update_hshadowHp_h0_ = d_32_hp_
                    return State_State((d_33_dt__update__tmp_h10_).loc, d_34_dt__update_hhealth_h1_, (d_33_dt__update__tmp_h10_).inv, (d_33_dt__update__tmp_h10_).flags, d_35_dt__update_hshadowHp_h0_, (d_33_dt__update__tmp_h10_).knightHp, (d_33_dt__update__tmp_h10_).guardiansHp, (d_33_dt__update__tmp_h10_).lit, (d_33_dt__update__tmp_h10_).read, (d_33_dt__update__tmp_h10_).ending, (d_33_dt__update__tmp_h10_).turn)
                elif True:
                    d_36_dt__update__tmp_h11_ = s
                    d_37_dt__update_hshadowHp_h1_ = d_32_hp_
                    return State_State((d_36_dt__update__tmp_h11_).loc, (d_36_dt__update__tmp_h11_).health, (d_36_dt__update__tmp_h11_).inv, (d_36_dt__update__tmp_h11_).flags, d_37_dt__update_hshadowHp_h1_, (d_36_dt__update__tmp_h11_).knightHp, (d_36_dt__update__tmp_h11_).guardiansHp, (d_36_dt__update__tmp_h11_).lit, (d_36_dt__update__tmp_h11_).read, (d_36_dt__update__tmp_h11_).ending, (d_36_dt__update__tmp_h11_).turn)
        if True:
            if source0_.is_SearchDesk:
                d_38_dt__update__tmp_h12_ = s
                d_39_dt__update_hinv_h4_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_Journal()]))
                d_40_dt__update_hflags_h7_ = ((s).flags) | (_dafny.Set({Flag_DeskSearched()}))
                return State_State((d_38_dt__update__tmp_h12_).loc, (d_38_dt__update__tmp_h12_).health, d_39_dt__update_hinv_h4_, d_40_dt__update_hflags_h7_, (d_38_dt__update__tmp_h12_).shadowHp, (d_38_dt__update__tmp_h12_).knightHp, (d_38_dt__update__tmp_h12_).guardiansHp, (d_38_dt__update__tmp_h12_).lit, (d_38_dt__update__tmp_h12_).read, (d_38_dt__update__tmp_h12_).ending, (d_38_dt__update__tmp_h12_).turn)
        if True:
            if source0_.is_UseReagent:
                d_41_v_ = source0_.vial
                if (d_41_v_) == (default__.VIAL__SOLUTION):
                    d_42_dt__update__tmp_h13_ = s
                    d_43_dt__update_hinv_h5_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_Crystal()]))
                    d_44_dt__update_hflags_h8_ = ((s).flags) | (_dafny.Set({Flag_CrystalAwakened()}))
                    return State_State((d_42_dt__update__tmp_h13_).loc, (d_42_dt__update__tmp_h13_).health, d_43_dt__update_hinv_h5_, d_44_dt__update_hflags_h8_, (d_42_dt__update__tmp_h13_).shadowHp, (d_42_dt__update__tmp_h13_).knightHp, (d_42_dt__update__tmp_h13_).guardiansHp, (d_42_dt__update__tmp_h13_).lit, (d_42_dt__update__tmp_h13_).read, (d_42_dt__update__tmp_h13_).ending, (d_42_dt__update__tmp_h13_).turn)
                elif True:
                    d_45_dt__update__tmp_h14_ = s
                    d_46_dt__update_hhealth_h2_ = default__.Max(0, ((s).health) - (default__.REAGENT__DAMAGE))
                    return State_State((d_45_dt__update__tmp_h14_).loc, d_46_dt__update_hhealth_h2_, (d_45_dt__update__tmp_h14_).inv, (d_45_dt__update__tmp_h14_).flags, (d_45_dt__update__tmp_h14_).shadowHp, (d_45_dt__update__tmp_h14_).knightHp, (d_45_dt__update__tmp_h14_).guardiansHp, (d_45_dt__update__tmp_h14_).lit, (d_45_dt__update__tmp_h14_).read, (d_45_dt__update__tmp_h14_).ending, (d_45_dt__update__tmp_h14_).turn)
        if True:
            if source0_.is_SearchShelf:
                d_47_dt__update__tmp_h15_ = s
                d_48_dt__update_hinv_h6_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_Potion()]))
                d_49_dt__update_hflags_h9_ = ((s).flags) | (_dafny.Set({Flag_ShelfSearched()}))
                return State_State((d_47_dt__update__tmp_h15_).loc, (d_47_dt__update__tmp_h15_).health, d_48_dt__update_hinv_h6_, d_49_dt__update_hflags_h9_, (d_47_dt__update__tmp_h15_).shadowHp, (d_47_dt__update__tmp_h15_).knightHp, (d_47_dt__update__tmp_h15_).guardiansHp, (d_47_dt__update__tmp_h15_).lit, (d_47_dt__update__tmp_h15_).read, (d_47_dt__update__tmp_h15_).ending, (d_47_dt__update__tmp_h15_).turn)
        if True:
            if source0_.is_ViewMemory:
                d_50_dt__update__tmp_h16_ = s
                d_51_dt__update_hflags_h10_ = ((s).flags) | (_dafny.Set({Flag_MemorySeen()}))
                return State_State((d_50_dt__update__tmp_h16_).loc, (d_50_dt__update__tmp_h16_).health, (d_50_dt__update__tmp_h16_).inv, d_51_dt__update_hflags_h10_, (d_50_dt__update__tmp_h16_).shadowHp, (d_50_dt__update__tmp_h16_).knightHp, (d_50_dt__update__tmp_h16_).guardiansHp, (d_50_dt__update__tmp_h16_).lit, (d_50_dt__update__tmp_h16_).read, (d_50_dt__update__tmp_h16_).ending, (d_50_dt__update__tmp_h16_).turn)
        if True:
            if source0_.is_FightHollowKnight:
                d_52_hp_ = default__.Max(0, ((s).knightHp) - (default__.PLAYER__ATTACK))
                if (d_52_hp_) > (0):
                    d_53_dt__update__tmp_h17_ = s
                    d_54_dt__update_hhealth_h3_ = default__.Max(0, ((s).health) - (default__.KNIGHT__ATTACK))
                    d_55_dt__update_hknightHp_h0_ = d_52_hp_
                    return State_State((d_53_dt__update__tmp_h17_).loc, d_54_dt__update_hhealth_h3_, (d_53_dt__update__tmp_h17_).inv, (d_53_dt__update__tmp_h17_).flags, (d_53_dt__update__tmp_h17_).shadowHp, d_55_dt__update_hknightHp_h0_, (d_53_dt__update__tmp_h17_).guardiansHp, (d_53_dt__update__tmp_h17_).lit, (d_53_dt__update__tmp_h17_).read, (d_53_dt__update__tmp_h17_).ending, (d_53_dt__update__tmp_h17_).turn)
                elif True:
                    d_56_dt__update__tmp_h18_ = s
                    d_57_dt__update_hknightHp_h1_ = d_52_hp_
                    return State_State((d_56_dt__update__tmp_h18_).loc, (d_56_dt__update__tmp_h18_).health, (d_56_dt__update__tmp_h18_).inv, (d_56_dt__update__tmp_h18_).flags, (d_56_dt__update__tmp_h18_).shadowHp, d_57_dt__update_hknightHp_h1_, (d_56_dt__update__tmp_h18_).guardiansHp, (d_56_dt__update__tmp_h18_).lit, (d_56_dt__update__tmp_h18_).read, (d_56_dt__update__tmp_h18_).ending, (d_56_dt__update__tmp_h18_).turn)
        if True:
            if source0_.is_TakeDecree:
                d_58_dt__update__tmp_h19_ = s
                d_59_dt__update_hinv_h7_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_Decree()]))
                d_60_dt__update_hflags_h11_ = ((s).flags) | (_dafny.Set({Flag_DecreeTaken()}))
                return State_State((d_58_dt__update__tmp_h19_).loc, (d_58_dt__update__tmp_h19_).health, d_59_dt__update_hinv_h7_, d_60_dt__update_hflags_h11_, (d_58_dt__update__tmp_h19_).shadowHp, (d_58_dt__update__tmp_h19_).knightHp, (d_58_dt__update__tmp_h19_).guardiansHp, (d_58_dt__update__tmp_h19_).lit, (d_58_dt__update__tmp_h19_).read, (d_58_dt__update__tmp_h19_).ending, (d_58_dt__update__tmp_h19_).turn)
        if True:
            if source0_.is_FightGuardians:
                d_61_hp_ = default__.Max(0, ((s).guardiansHp) - (default__.PLAYER__ATTACK))
                if (d_61_hp_) > (0):
                    d_62_dt__update__tmp_h20_ = s
                    d_63_dt__update_hhealth_h4_ = default__.Max(0, ((s).health) - (default__.GUARDIAN__ATTACK))
                    d_64_dt__update_hguardiansHp_h0_ = d_61_hp_
                    return State_State((d_62_dt__update__tmp_h20_).loc, d_63_dt__update_hhealth_h4_, (d_62_dt__update__tmp_h20_).inv, (d_62_dt__update__tmp_h20_).flags, (d_62_dt__update__tmp_h20_).shadowHp, (d_62_dt__update__tmp_h20_).knightHp, d_64_dt__update_hguardiansHp_h0_, (d_62_dt__update__tmp_h20_).lit, (d_62_dt__update__tmp_h20_).read, (d_62_dt__update__tmp_h20_).ending, (d_62_dt__update__tmp_h20_).turn)
                elif True:
                    d_65_dt__update__tmp_h21_ = s
                    d_66_dt__update_hflags_h12_ = ((s).flags) | (_dafny.Set({Flag_GuardiansOvercome()}))
                    d_67_dt__update_hguardiansHp_h1_ = d_61_hp_
                    return State_State((d_65_dt__update__tmp_h21_).loc, (d_65_dt__update__tmp_h21_).health, (d_65_dt__update__tmp_h21_).inv, d_66_dt__update_hflags_h12_, (d_65_dt__update__tmp_h21_).shadowHp, (d_65_dt__update__tmp_h21_).knightHp, d_67_dt__update_hguardiansHp_h1_, (d_65_dt__update__tmp_h21_).lit, (d_65_dt__update__tmp_h21_).read, (d_65_dt__update__tmp_h21_).ending, (d_65_dt__update__tmp_h21_).turn)
        if True:
            if source0_.is_ReciteOath:
                d_68_dt__update__tmp_h22_ = s
                d_69_dt__update_hflags_h13_ = ((s).flags) | (_dafny.Set({Flag_OathRecited(), Flag_GuardiansOvercome()}))
                return State_State((d_68_dt__update__tmp_h22_).loc, (d_68_dt__update__tmp_h22_).health, (d_68_dt__update__tmp_h22_).inv, d_69_dt__update_hflags_h13_, (d_68_dt__update__tmp_h22_).shadowHp, (d_68_dt__update__tmp_h22_).knightHp, (d_68_dt__update__tmp_h22_).guardiansHp, (d_68_dt__update__tmp_h22_).lit, (d_68_dt__update__tmp_h22_).read, (d_68_dt__update__tmp_h22_).ending, (d_68_dt__update__tmp_h22_).turn)
        if True:
            if source0_.is_RememberSouls:
                d_70_dt__update__tmp_h23_ = s
                d_71_dt__update_hflags_h14_ = ((s).flags) | (_dafny.Set({Flag_SoulsRemembered()}))
                return State_State((d_70_dt__update__tmp_h23_).loc, (d_70_dt__update__tmp_h23_).health, (d_70_dt__update__tmp_h23_).inv, d_71_dt__update_hflags_h14_, (d_70_dt__update__tmp_h23_).shadowHp, (d_70_dt__update__tmp_h23_).knightHp, (d_70_dt__update__tmp_h23_).guardiansHp, (d_70_dt__update__tmp_h23_).lit, (d_70_dt__update__tmp_h23_).read, (d_70_dt__update__tmp_h23_).ending, (d_70_dt__update__tmp_h23_).turn)
        if True:
            if source0_.is_ActivateSeal:
                d_72_x_ = source0_.seal
                d_73_dt__update__tmp_h24_ = s
                d_74_dt__update_hflags_h15_ = ((s).flags) | (_dafny.Set({default__.SealFlag(d_72_x_)}))
                return State_State((d_73_dt__update__tmp_h24_).loc, (d_73_dt__update__tmp_h24_).health, (d_73_dt__update__tmp_h24_).inv, d_74_dt__update_hflags_h15_, (d_73_dt__update__tmp_h24_).shadowHp, (d_73_dt__update__tmp_h24_).knightHp, (d_73_dt__update__tmp_h24_).guardiansHp, (d_73_dt__update__tmp_h24_).lit, (d_73_dt__update__tmp_h24_).read, (d_73_dt__update__tmp_h24_).ending, (d_73_dt__update__tmp_h24_).turn)
        if True:
            if source0_.is_DestroyHeart:
                d_75_dt__update__tmp_h25_ = s
                d_76_dt__update_hending_h0_ = Option_Some(Ending_CombatVictory())
                d_77_dt__update_hflags_h16_ = ((s).flags) | (_dafny.Set({Flag_HeartDestroyed()}))
                return State_State((d_75_dt__update__tmp_h25_).loc, (d_75_dt__update__tmp_h25_).health, (d_75_dt__update__tmp_h25_).inv, d_77_dt__update_hflags_h16_, (d_75_dt__update__tmp_h25_).shadowHp, (d_75_dt__update__tmp_h25_).knightHp, (d_75_dt__update__tmp_h25_).guardiansHp, (d_75_dt__update__tmp_h25_).lit, (d_75_dt__update__tmp_h25_).read, d_76_dt__update_hending_h0_, (d_75_dt__update__tmp_h25_).turn)
        if True:
            if source0_.is_TakeUpVigil:
                d_78_dt__update__tmp_h26_ = s
                d_79_dt__update_hending_h1_ = Option_Some(Ending_EternalGuardian())
                d_80_dt__update_hflags_h17_ = ((s).flags) | (_dafny.Set({Flag_VigilTaken()}))
                return State_State((d_78_dt__update__tmp_h26_).loc, (d_78_dt__update__tmp_h26_).health, (d_78_dt__update__tmp_h26_).inv, d_80_dt__update_hflags_h17_, (d_78_dt__update__tmp_h26_).shadowHp, (d_78_dt__update__tmp_h26_).knightHp, (d_78_dt__update__tmp_h26_).guardiansHp, (d_78_dt__update__tmp_h26_).lit, (d_78_dt__update__tmp_h26_).read, d_79_dt__update_hending_h1_, (d_78_dt__update__tmp_h26_).turn)
        if True:
            if source0_.is_GiveIronKey:
                d_81_dt__update__tmp_h27_ = s
                d_82_dt__update_hflags_h18_ = ((s).flags) | (_dafny.Set({Flag_KnightTrust()}))
                d_83_dt__update_hinv_h8_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_IronKey()]))
                return State_State((d_81_dt__update__tmp_h27_).loc, (d_81_dt__update__tmp_h27_).health, d_83_dt__update_hinv_h8_, d_82_dt__update_hflags_h18_, (d_81_dt__update__tmp_h27_).shadowHp, (d_81_dt__update__tmp_h27_).knightHp, (d_81_dt__update__tmp_h27_).guardiansHp, (d_81_dt__update__tmp_h27_).lit, (d_81_dt__update__tmp_h27_).read, (d_81_dt__update__tmp_h27_).ending, (d_81_dt__update__tmp_h27_).turn)
        if True:
            if source0_.is_StealKey:
                d_84_dt__update__tmp_h28_ = s
                d_85_dt__update_hhealth_h5_ = default__.Max(0, ((s).health) - (default__.STEAL__DAMAGE))
                d_86_dt__update_hflags_h19_ = ((s).flags) | (_dafny.Set({Flag_KeyStolen(), Flag_AldricOffended()}))
                d_87_dt__update_hinv_h9_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_IronKey()]))
                return State_State((d_84_dt__update__tmp_h28_).loc, d_85_dt__update_hhealth_h5_, d_87_dt__update_hinv_h9_, d_86_dt__update_hflags_h19_, (d_84_dt__update__tmp_h28_).shadowHp, (d_84_dt__update__tmp_h28_).knightHp, (d_84_dt__update__tmp_h28_).guardiansHp, (d_84_dt__update__tmp_h28_).lit, (d_84_dt__update__tmp_h28_).read, (d_84_dt__update__tmp_h28_).ending, (d_84_dt__update__tmp_h28_).turn)
        if True:
            if source0_.is_OffendAldric:
                d_88_dt__update__tmp_h29_ = s
                d_89_dt__update_hflags_h20_ = ((s).flags) | (_dafny.Set({Flag_AldricOffended()}))
                return State_State((d_88_dt__update__tmp_h29_).loc, (d_88_dt__update__tmp_h29_).health, (d_88_dt__update__tmp_h29_).inv, d_89_dt__update_hflags_h20_, (d_88_dt__update__tmp_h29_).shadowHp, (d_88_dt__update__tmp_h29_).knightHp, (d_88_dt__update__tmp_h29_).guardiansHp, (d_88_dt__update__tmp_h29_).lit, (d_88_dt__update__tmp_h29_).read, (d_88_dt__update__tmp_h29_).ending, (d_88_dt__update__tmp_h29_).turn)
        if True:
            if source0_.is_ForgivePlayer:
                d_90_f_ = ((s).flags) - (_dafny.Set({Flag_AldricOffended()}))
                d_91_dt__update__tmp_h30_ = s
                d_92_dt__update_hflags_h21_ = ((d_90_f_) | (_dafny.Set({Flag_KnightTrust()})) if ((Flag_KeyStolen()) in ((s).flags)) and ((Flag_KnightTrust()) not in ((s).flags)) else d_90_f_)
                return State_State((d_91_dt__update__tmp_h30_).loc, (d_91_dt__update__tmp_h30_).health, (d_91_dt__update__tmp_h30_).inv, d_92_dt__update_hflags_h21_, (d_91_dt__update__tmp_h30_).shadowHp, (d_91_dt__update__tmp_h30_).knightHp, (d_91_dt__update__tmp_h30_).guardiansHp, (d_91_dt__update__tmp_h30_).lit, (d_91_dt__update__tmp_h30_).read, (d_91_dt__update__tmp_h30_).ending, (d_91_dt__update__tmp_h30_).turn)
        if True:
            if source0_.is_AldricConfesses:
                d_93_dt__update__tmp_h31_ = s
                d_94_dt__update_hflags_h22_ = ((s).flags) | (_dafny.Set({Flag_AldricConfessed()}))
                return State_State((d_93_dt__update__tmp_h31_).loc, (d_93_dt__update__tmp_h31_).health, (d_93_dt__update__tmp_h31_).inv, d_94_dt__update_hflags_h22_, (d_93_dt__update__tmp_h31_).shadowHp, (d_93_dt__update__tmp_h31_).knightHp, (d_93_dt__update__tmp_h31_).guardiansHp, (d_93_dt__update__tmp_h31_).lit, (d_93_dt__update__tmp_h31_).read, (d_93_dt__update__tmp_h31_).ending, (d_93_dt__update__tmp_h31_).turn)
        if True:
            if source0_.is_ForgiveAldric:
                d_95_dt__update__tmp_h32_ = s
                d_96_dt__update_hflags_h23_ = ((s).flags) | (_dafny.Set({Flag_AldricForgiven()}))
                return State_State((d_95_dt__update__tmp_h32_).loc, (d_95_dt__update__tmp_h32_).health, (d_95_dt__update__tmp_h32_).inv, d_96_dt__update_hflags_h23_, (d_95_dt__update__tmp_h32_).shadowHp, (d_95_dt__update__tmp_h32_).knightHp, (d_95_dt__update__tmp_h32_).guardiansHp, (d_95_dt__update__tmp_h32_).lit, (d_95_dt__update__tmp_h32_).read, (d_95_dt__update__tmp_h32_).ending, (d_95_dt__update__tmp_h32_).turn)
        if True:
            if source0_.is_CondemnAldric:
                d_97_dt__update__tmp_h33_ = s
                d_98_dt__update_hflags_h24_ = ((s).flags) | (_dafny.Set({Flag_AldricCondemned()}))
                return State_State((d_97_dt__update__tmp_h33_).loc, (d_97_dt__update__tmp_h33_).health, (d_97_dt__update__tmp_h33_).inv, d_98_dt__update_hflags_h24_, (d_97_dt__update__tmp_h33_).shadowHp, (d_97_dt__update__tmp_h33_).knightHp, (d_97_dt__update__tmp_h33_).guardiansHp, (d_97_dt__update__tmp_h33_).lit, (d_97_dt__update__tmp_h33_).read, (d_97_dt__update__tmp_h33_).ending, (d_97_dt__update__tmp_h33_).turn)
        if True:
            if source0_.is_EnlistAldric:
                d_99_dt__update__tmp_h34_ = s
                d_100_dt__update_hflags_h25_ = ((s).flags) | (_dafny.Set({Flag_AldricEnlisted(), Flag_KnowsGuardOath()}))
                return State_State((d_99_dt__update__tmp_h34_).loc, (d_99_dt__update__tmp_h34_).health, (d_99_dt__update__tmp_h34_).inv, d_100_dt__update_hflags_h25_, (d_99_dt__update__tmp_h34_).shadowHp, (d_99_dt__update__tmp_h34_).knightHp, (d_99_dt__update__tmp_h34_).guardiansHp, (d_99_dt__update__tmp_h34_).lit, (d_99_dt__update__tmp_h34_).read, (d_99_dt__update__tmp_h34_).ending, (d_99_dt__update__tmp_h34_).turn)
        if True:
            if source0_.is_RevealFountainHint:
                d_101_dt__update__tmp_h35_ = s
                d_102_dt__update_hflags_h26_ = ((s).flags) | (_dafny.Set({Flag_TomasHint()}))
                return State_State((d_101_dt__update__tmp_h35_).loc, (d_101_dt__update__tmp_h35_).health, (d_101_dt__update__tmp_h35_).inv, d_102_dt__update_hflags_h26_, (d_101_dt__update__tmp_h35_).shadowHp, (d_101_dt__update__tmp_h35_).knightHp, (d_101_dt__update__tmp_h35_).guardiansHp, (d_101_dt__update__tmp_h35_).lit, (d_101_dt__update__tmp_h35_).read, (d_101_dt__update__tmp_h35_).ending, (d_101_dt__update__tmp_h35_).turn)
        if True:
            if source0_.is_RevealPassage:
                d_103_dt__update__tmp_h36_ = s
                d_104_dt__update_hflags_h27_ = ((s).flags) | (_dafny.Set({Flag_TomasPassageHint()}))
                return State_State((d_103_dt__update__tmp_h36_).loc, (d_103_dt__update__tmp_h36_).health, (d_103_dt__update__tmp_h36_).inv, d_104_dt__update_hflags_h27_, (d_103_dt__update__tmp_h36_).shadowHp, (d_103_dt__update__tmp_h36_).knightHp, (d_103_dt__update__tmp_h36_).guardiansHp, (d_103_dt__update__tmp_h36_).lit, (d_103_dt__update__tmp_h36_).read, (d_103_dt__update__tmp_h36_).ending, (d_103_dt__update__tmp_h36_).turn)
        if True:
            if source0_.is_RevealBrazierOrder:
                d_105_dt__update__tmp_h37_ = s
                d_106_dt__update_hflags_h28_ = ((s).flags) | (_dafny.Set({Flag_KnowsBrazierOrder()}))
                return State_State((d_105_dt__update__tmp_h37_).loc, (d_105_dt__update__tmp_h37_).health, (d_105_dt__update__tmp_h37_).inv, d_106_dt__update_hflags_h28_, (d_105_dt__update__tmp_h37_).shadowHp, (d_105_dt__update__tmp_h37_).knightHp, (d_105_dt__update__tmp_h37_).guardiansHp, (d_105_dt__update__tmp_h37_).lit, (d_105_dt__update__tmp_h37_).read, (d_105_dt__update__tmp_h37_).ending, (d_105_dt__update__tmp_h37_).turn)
        if True:
            if source0_.is_HollowKnightRemembers:
                d_107_dt__update__tmp_h38_ = s
                d_108_dt__update_hflags_h29_ = ((s).flags) | (_dafny.Set({Flag_HollowKnightRedeemed()}))
                return State_State((d_107_dt__update__tmp_h38_).loc, (d_107_dt__update__tmp_h38_).health, (d_107_dt__update__tmp_h38_).inv, d_108_dt__update_hflags_h29_, (d_107_dt__update__tmp_h38_).shadowHp, (d_107_dt__update__tmp_h38_).knightHp, (d_107_dt__update__tmp_h38_).guardiansHp, (d_107_dt__update__tmp_h38_).lit, (d_107_dt__update__tmp_h38_).read, (d_107_dt__update__tmp_h38_).ending, (d_107_dt__update__tmp_h38_).turn)
        if True:
            if source0_.is_NegotiateShadow:
                if (default__.AllSeals(s)) and (default__.Has(s, Item_Rune())):
                    d_109_dt__update__tmp_h39_ = s
                    d_110_dt__update_hending_h2_ = Option_Some(Ending_Peaceful())
                    d_111_dt__update_hinv_h10_ = default__.Remove((s).inv, Item_Rune())
                    return State_State((d_109_dt__update__tmp_h39_).loc, (d_109_dt__update__tmp_h39_).health, d_111_dt__update_hinv_h10_, (d_109_dt__update__tmp_h39_).flags, (d_109_dt__update__tmp_h39_).shadowHp, (d_109_dt__update__tmp_h39_).knightHp, (d_109_dt__update__tmp_h39_).guardiansHp, (d_109_dt__update__tmp_h39_).lit, (d_109_dt__update__tmp_h39_).read, d_110_dt__update_hending_h2_, (d_109_dt__update__tmp_h39_).turn)
                elif True:
                    d_112_dt__update__tmp_h40_ = s
                    d_113_dt__update_hhealth_h6_ = default__.Max(0, ((s).health) - (default__.FAILED__PEACE__DAMAGE))
                    return State_State((d_112_dt__update__tmp_h40_).loc, d_113_dt__update_hhealth_h6_, (d_112_dt__update__tmp_h40_).inv, (d_112_dt__update__tmp_h40_).flags, (d_112_dt__update__tmp_h40_).shadowHp, (d_112_dt__update__tmp_h40_).knightHp, (d_112_dt__update__tmp_h40_).guardiansHp, (d_112_dt__update__tmp_h40_).lit, (d_112_dt__update__tmp_h40_).read, (d_112_dt__update__tmp_h40_).ending, (d_112_dt__update__tmp_h40_).turn)
        if True:
            d_114_dt__update__tmp_h41_ = s
            d_115_dt__update_hflags_h30_ = ((s).flags) | (_dafny.Set({Flag_CorvinUnderstood()}))
            return State_State((d_114_dt__update__tmp_h41_).loc, (d_114_dt__update__tmp_h41_).health, (d_114_dt__update__tmp_h41_).inv, d_115_dt__update_hflags_h30_, (d_114_dt__update__tmp_h41_).shadowHp, (d_114_dt__update__tmp_h41_).knightHp, (d_114_dt__update__tmp_h41_).guardiansHp, (d_114_dt__update__tmp_h41_).lit, (d_114_dt__update__tmp_h41_).read, (d_114_dt__update__tmp_h41_).ending, (d_114_dt__update__tmp_h41_).turn)

    @staticmethod
    def Finish(s):
        if ((s).health) <= (0):
            d_0_dt__update__tmp_h0_ = s
            d_1_dt__update_hending_h0_ = Option_Some(Ending_Defeat())
            d_2_dt__update_hhealth_h0_ = 0
            return State_State((d_0_dt__update__tmp_h0_).loc, d_2_dt__update_hhealth_h0_, (d_0_dt__update__tmp_h0_).inv, (d_0_dt__update__tmp_h0_).flags, (d_0_dt__update__tmp_h0_).shadowHp, (d_0_dt__update__tmp_h0_).knightHp, (d_0_dt__update__tmp_h0_).guardiansHp, (d_0_dt__update__tmp_h0_).lit, (d_0_dt__update__tmp_h0_).read, d_1_dt__update_hending_h0_, (d_0_dt__update__tmp_h0_).turn)
        elif True:
            return s

    @staticmethod
    def Apply(s, actor, a):
        pat_let_tv0_ = s
        if (default__.Authorized(actor, a)) and (default__.Pre(s, a)):
            def iife0_(_pat_let0_0):
                def iife1_(d_0_dt__update__tmp_h0_):
                    def iife2_(_pat_let1_0):
                        def iife3_(d_1_dt__update_hturn_h0_):
                            return State_State((d_0_dt__update__tmp_h0_).loc, (d_0_dt__update__tmp_h0_).health, (d_0_dt__update__tmp_h0_).inv, (d_0_dt__update__tmp_h0_).flags, (d_0_dt__update__tmp_h0_).shadowHp, (d_0_dt__update__tmp_h0_).knightHp, (d_0_dt__update__tmp_h0_).guardiansHp, (d_0_dt__update__tmp_h0_).lit, (d_0_dt__update__tmp_h0_).read, (d_0_dt__update__tmp_h0_).ending, d_1_dt__update_hturn_h0_)
                        return iife3_(_pat_let1_0)
                    return iife2_(((pat_let_tv0_).turn) + (1))
                return iife1_(_pat_let0_0)
            return (iife0_(default__.Finish(default__.Do(s, a))), True)
        elif True:
            return (s, False)

    @staticmethod
    def Run(s, steps):
        if (len(steps)) == (0):
            return s
        elif True:
            return (default__.Apply(default__.Run(s, _dafny.SeqWithoutIsStrInference((steps)[:(len(steps)) - (1):])), ((steps)[(len(steps)) - (1)])[0], ((steps)[(len(steps)) - (1)])[1]))[0]

    @staticmethod
    def RewardFlag(i):
        source0_ = i
        if True:
            if source0_.is_IronKey:
                return Option_None()
        if True:
            if source0_.is_Potion:
                return Option_None()
        if True:
            if source0_.is_BrassKey:
                return Option_Some(Flag_FountainSearched())
        if True:
            if source0_.is_Rune:
                return Option_Some(Flag_RuneTaken())
        if True:
            if source0_.is_Journal:
                return Option_Some(Flag_DeskSearched())
        if True:
            if source0_.is_Crystal:
                return Option_Some(Flag_CrystalAwakened())
        if True:
            return Option_Some(Flag_DecreeTaken())

    @staticmethod
    def AldricFlag(f):
        return ((((((((f) == (Flag_KnightTrust())) or ((f) == (Flag_KeyStolen()))) or ((f) == (Flag_AldricOffended()))) or ((f) == (Flag_AldricConfessed()))) or ((f) == (Flag_AldricForgiven()))) or ((f) == (Flag_AldricCondemned()))) or ((f) == (Flag_AldricEnlisted()))) or ((f) == (Flag_KnowsGuardOath()))

    @staticmethod
    def AllPlayer(steps):
        def lambda0_(forall_var_0_):
            d_0_k_: int = forall_var_0_
            return not (((0) <= (d_0_k_)) and ((d_0_k_) < (len(steps)))) or ((((steps)[d_0_k_])[0]) == (Actor_Player()))

        return _dafny.quantifier(_dafny.IntegerRange(0, len(steps)), True, lambda0_)

    @staticmethod
    def NpcOnly(f):
        return ((((((((((f) == (Flag_KnightTrust())) or ((f) == (Flag_KeyStolen()))) or ((f) == (Flag_AldricConfessed()))) or ((f) == (Flag_AldricForgiven()))) or ((f) == (Flag_AldricCondemned()))) or ((f) == (Flag_AldricEnlisted()))) or ((f) == (Flag_TomasHint()))) or ((f) == (Flag_TomasPassageHint()))) or ((f) == (Flag_HollowKnightRedeemed()))) or ((f) == (Flag_CorvinUnderstood()))

    @staticmethod
    def Reach(s0, r, k):
        return default__.Run(s0, _dafny.SeqWithoutIsStrInference((r)[:k:]))

    @staticmethod
    def Accepts(cur, step, eff):
        return ((default__.Authorized((step)[0], (step)[1])) and (default__.Pre(cur, (step)[1]))) and ((default__.Finish(default__.Do(cur, (step)[1]))) == (eff))

    @staticmethod
    def LevelOne():
        return (default__.LevelOne1()) + (default__.LevelOne2())

    @staticmethod
    def LevelOne1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_TalkTo(Npc_Aldric())), (Actor_NpcActor(Npc_Aldric()), Action_GiveIronKey()), (Actor_Player(), Action_OpenDoor(Door_CourtyardGate())), (Actor_Player(), Action_EnterArea(Loc_Courtyard())), (Actor_Player(), Action_OpenChest()), (Actor_NpcActor(Npc_Tomas()), Action_RevealFountainHint()), (Actor_Player(), Action_SearchFountain())])

    @staticmethod
    def LevelOneMidway1():
        return State_State(Loc_Courtyard(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey()]), _dafny.Set({Flag_ChestOpened(), Flag_FountainSearched(), Flag_GateOpen(), Flag_KnightTrust(), Flag_MetAldric(), Flag_TomasHint(), Flag_VisitedCourtyard()}), 60, 60, 40, _dafny.SeqWithoutIsStrInference([]), _dafny.Set({}), Option_None(), 7)

    @staticmethod
    def LevelOne2():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_OpenDoor(Door_LibraryDoor())), (Actor_Player(), Action_EnterArea(Loc_Library())), (Actor_NpcActor(Npc_Elowen()), Action_RevealBrazierOrder()), (Actor_Player(), Action_LightBrazier(Brazier_Sun())), (Actor_Player(), Action_LightBrazier(Brazier_Moon())), (Actor_Player(), Action_LightBrazier(Brazier_Star())), (Actor_Player(), Action_TakeRune())])

    @staticmethod
    def RuneHeld():
        return State_State(Loc_Library(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune()]), ((default__.LevelOneMidway1()).flags) | (_dafny.Set({Flag_KnowsBrazierOrder(), Flag_LibraryOpen(), Flag_ReliquaryOpen(), Flag_RuneTaken(), Flag_VisitedLibrary()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({}), Option_None(), 14)

    @staticmethod
    def PeaceAccounts():
        return (default__.PeaceAccounts1()) + (default__.PeaceAccounts2())

    @staticmethod
    def PeaceAccounts1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_ReadBook(Book_Chronicle())), (Actor_Player(), Action_ReadBook(Book_HollowNight())), (Actor_Player(), Action_EnterArea(Loc_Courtyard())), (Actor_Player(), Action_EnterArea(Loc_Chapel())), (Actor_Player(), Action_ReadBook(Book_BookOfTheLost())), (Actor_Player(), Action_EnterArea(Loc_Courtyard())), (Actor_Player(), Action_EnterArea(Loc_Gate()))])

    @staticmethod
    def PeaceAccountsMidway1():
        return State_State(Loc_Gate(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune()]), ((default__.RuneHeld()).flags) | (_dafny.Set({Flag_FoundContradiction(), Flag_KnowsLostNames(), Flag_VisitedChapel()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_BookOfTheLost(), Book_Chronicle(), Book_HollowNight()}), Option_None(), 21)

    @staticmethod
    def PeaceAccounts2():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_Barracks())), (Actor_Player(), Action_ReadBook(Book_GuardRoll())), (Actor_Player(), Action_ReadBook(Book_GuardOath())), (Actor_Player(), Action_ReadBook(Book_WatchLog())), (Actor_Player(), Action_EnterArea(Loc_Gate())), (Actor_Player(), Action_EnterArea(Loc_Courtyard())), (Actor_Player(), Action_OpenDoor(Door_StairSeal()))])

    @staticmethod
    def PeaceStairOpen():
        return State_State(Loc_Courtyard(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune()]), ((default__.PeaceAccountsMidway1()).flags) | (_dafny.Set({Flag_KnowsGuardOath(), Flag_KnowsKnightName(), Flag_StairOpen(), Flag_VisitedBarracks()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_BookOfTheLost(), Book_Chronicle(), Book_GuardOath(), Book_GuardRoll(), Book_HollowNight(), Book_WatchLog()}), Option_None(), 28)

    @staticmethod
    def PeaceFragments():
        return (default__.PeaceFragments1()) + (default__.PeaceFragments2())

    @staticmethod
    def PeaceFragments1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_EastStair())), (Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_RoyalHall())), (Actor_Player(), Action_ReadBook(Book_IsoldePortrait())), (Actor_Player(), Action_EnterArea(Loc_Bedchamber())), (Actor_Player(), Action_SearchDesk())])

    @staticmethod
    def PeaceFragmentsMidway1():
        return State_State(Loc_Bedchamber(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal()]), ((default__.PeaceStairOpen()).flags) | (_dafny.Set({Flag_DeskSearched(), Flag_ReadPortrait(), Flag_VisitedBedchamber(), Flag_VisitedEastStair(), Flag_VisitedRoyalGallery(), Flag_VisitedRoyalHall()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_BookOfTheLost(), Book_Chronicle(), Book_GuardOath(), Book_GuardRoll(), Book_HollowNight(), Book_IsoldePortrait(), Book_WatchLog()}), Option_None(), 34)

    @staticmethod
    def PeaceFragments2():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_ReadBook(Book_JournalText())), (Actor_Player(), Action_EnterArea(Loc_RoyalHall())), (Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_AlchemyLab())), (Actor_Player(), Action_ReadBook(Book_LabNotes())), (Actor_Player(), Action_UseReagent(Vial_Silver()))])

    @staticmethod
    def PeaceCrystal():
        return State_State(Loc_AlchemyLab(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal()]), ((default__.PeaceFragmentsMidway1()).flags) | (_dafny.Set({Flag_CrystalAwakened(), Flag_KnowsReagent(), Flag_VisitedAlchemyLab()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_BookOfTheLost(), Book_Chronicle(), Book_GuardOath(), Book_GuardRoll(), Book_HollowNight(), Book_IsoldePortrait(), Book_JournalText(), Book_LabNotes(), Book_WatchLog()}), Option_None(), 40)

    @staticmethod
    def PeaceMemory():
        return (default__.PeaceMemory1()) + (default__.PeaceMemory2())

    @staticmethod
    def PeaceMemory1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_HallOfMemories())), (Actor_Player(), Action_ViewMemory()), (Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_ThroneRoom()))])

    @staticmethod
    def PeaceMemoryMidway1():
        return State_State(Loc_ThroneRoom(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal()]), ((default__.PeaceCrystal()).flags) | (_dafny.Set({Flag_MemorySeen(), Flag_VisitedHallOfMemories(), Flag_VisitedThroneRoom()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_BookOfTheLost(), Book_Chronicle(), Book_GuardOath(), Book_GuardRoll(), Book_HollowNight(), Book_IsoldePortrait(), Book_JournalText(), Book_LabNotes(), Book_WatchLog()}), Option_None(), 45)

    @staticmethod
    def PeaceMemory2():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_TalkTo(Npc_HollowKnight())), (Actor_NpcActor(Npc_HollowKnight()), Action_HollowKnightRemembers()), (Actor_Player(), Action_TakeDecree()), (Actor_Player(), Action_ReadBook(Book_DecreeText()))])

    @staticmethod
    def PeaceDecree():
        return State_State(Loc_ThroneRoom(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]), ((default__.PeaceMemoryMidway1()).flags) | (_dafny.Set({Flag_DecreeTaken(), Flag_HollowKnightRedeemed(), Flag_MetHollowKnight()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_BookOfTheLost(), Book_Chronicle(), Book_DecreeText(), Book_GuardOath(), Book_GuardRoll(), Book_HollowNight(), Book_IsoldePortrait(), Book_JournalText(), Book_LabNotes(), Book_WatchLog()}), Option_None(), 49)

    @staticmethod
    def PeaceVerdict():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_EastStair())), (Actor_Player(), Action_EnterArea(Loc_Courtyard())), (Actor_NpcActor(Npc_Tomas()), Action_RevealPassage()), (Actor_Player(), Action_EnterArea(Loc_Gate())), (Actor_NpcActor(Npc_Aldric()), Action_AldricConfesses()), (Actor_NpcActor(Npc_Aldric()), Action_ForgiveAldric())])

    @staticmethod
    def PeaceForgiven():
        return State_State(Loc_Gate(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]), ((default__.PeaceDecree()).flags) | (_dafny.Set({Flag_AldricConfessed(), Flag_AldricForgiven(), Flag_TomasPassageHint()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_BookOfTheLost(), Book_Chronicle(), Book_DecreeText(), Book_GuardOath(), Book_GuardRoll(), Book_HollowNight(), Book_IsoldePortrait(), Book_JournalText(), Book_LabNotes(), Book_WatchLog()}), Option_None(), 56)

    @staticmethod
    def PeaceDescent():
        return (default__.PeaceDescent1()) + (default__.PeaceDescent2())

    @staticmethod
    def PeaceDescent1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_Courtyard())), (Actor_Player(), Action_EnterArea(Loc_EastStair())), (Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_ThroneRoom())), (Actor_Player(), Action_OpenDoor(Door_HiddenDoor()))])

    @staticmethod
    def PeaceDescentMidway1():
        return State_State(Loc_ThroneRoom(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]), ((default__.PeaceForgiven()).flags) | (_dafny.Set({Flag_HiddenOpen()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_BookOfTheLost(), Book_Chronicle(), Book_DecreeText(), Book_GuardOath(), Book_GuardRoll(), Book_HollowNight(), Book_IsoldePortrait(), Book_JournalText(), Book_LabNotes(), Book_WatchLog()}), Option_None(), 61)

    @staticmethod
    def PeaceDescent2():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_HiddenStair())), (Actor_Player(), Action_EnterArea(Loc_Catacombs())), (Actor_Player(), Action_ActivateSeal(Seal_Truth(), Answer_AnswerCouncil())), (Actor_Player(), Action_OpenDoor(Door_ChapelTrapdoor()))])

    @staticmethod
    def PeaceTruth():
        return State_State(Loc_Catacombs(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]), ((default__.PeaceDescentMidway1()).flags) | (_dafny.Set({Flag_SealTruth(), Flag_ShortcutOpen(), Flag_VisitedCatacombs(), Flag_VisitedHiddenStair()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_BookOfTheLost(), Book_Chronicle(), Book_DecreeText(), Book_GuardOath(), Book_GuardRoll(), Book_HollowNight(), Book_IsoldePortrait(), Book_JournalText(), Book_LabNotes(), Book_WatchLog()}), Option_None(), 65)

    @staticmethod
    def PeaceCourage():
        return (default__.PeaceCourage1()) + (default__.PeaceCourage2())

    @staticmethod
    def PeaceCourage1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_LostSouls())), (Actor_Player(), Action_RememberSouls()), (Actor_Player(), Action_EnterArea(Loc_Catacombs())), (Actor_Player(), Action_EnterArea(Loc_GuardiansHall())), (Actor_Player(), Action_ReciteOath())])

    @staticmethod
    def PeaceCourageMidway1():
        return State_State(Loc_GuardiansHall(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]), ((default__.PeaceTruth()).flags) | (_dafny.Set({Flag_GuardiansOvercome(), Flag_OathRecited(), Flag_SoulsRemembered(), Flag_VisitedGuardiansHall(), Flag_VisitedLostSouls()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_BookOfTheLost(), Book_Chronicle(), Book_DecreeText(), Book_GuardOath(), Book_GuardRoll(), Book_HollowNight(), Book_IsoldePortrait(), Book_JournalText(), Book_LabNotes(), Book_WatchLog()}), Option_None(), 70)

    @staticmethod
    def PeaceCourage2():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_ActivateSeal(Seal_Courage(), Answer_NoAnswer())), (Actor_Player(), Action_OpenDoor(Door_PrisonGate())), (Actor_Player(), Action_EnterArea(Loc_Crypt())), (Actor_Player(), Action_TalkTo(Npc_Shadow())), (Actor_NpcActor(Npc_Shadow()), Action_AcknowledgeSacrifice())])

    @staticmethod
    def PeaceUnderstood():
        return State_State(Loc_Crypt(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]), ((default__.PeaceCourageMidway1()).flags) | (_dafny.Set({Flag_CorvinUnderstood(), Flag_MetShadow(), Flag_PrisonOpen(), Flag_SealCourage(), Flag_VisitedCrypt()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_BookOfTheLost(), Book_Chronicle(), Book_DecreeText(), Book_GuardOath(), Book_GuardRoll(), Book_HollowNight(), Book_IsoldePortrait(), Book_JournalText(), Book_LabNotes(), Book_WatchLog()}), Option_None(), 75)

    @staticmethod
    def PeaceMercy():
        return (default__.PeaceMercy1()) + (default__.PeaceMercy2())

    @staticmethod
    def PeaceMercy1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_GuardiansHall())), (Actor_Player(), Action_EnterArea(Loc_Catacombs())), (Actor_Player(), Action_EnterArea(Loc_LostSouls())), (Actor_Player(), Action_ActivateSeal(Seal_Mercy(), Answer_NoAnswer()))])

    @staticmethod
    def PeaceMercyMidway1():
        return State_State(Loc_LostSouls(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]), ((default__.PeaceUnderstood()).flags) | (_dafny.Set({Flag_SealMercy()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_BookOfTheLost(), Book_Chronicle(), Book_DecreeText(), Book_GuardOath(), Book_GuardRoll(), Book_HollowNight(), Book_IsoldePortrait(), Book_JournalText(), Book_LabNotes(), Book_WatchLog()}), Option_None(), 79)

    @staticmethod
    def PeaceMercy2():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_Catacombs())), (Actor_Player(), Action_EnterArea(Loc_GuardiansHall())), (Actor_Player(), Action_EnterArea(Loc_Crypt())), (Actor_NpcActor(Npc_Shadow()), Action_NegotiateShadow())])

    @staticmethod
    def PeaceEnd():
        return State_State(Loc_Crypt(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Journal(), Item_Crystal(), Item_Decree()]), (default__.PeaceMercyMidway1()).flags, 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_BookOfTheLost(), Book_Chronicle(), Book_DecreeText(), Book_GuardOath(), Book_GuardRoll(), Book_HollowNight(), Book_IsoldePortrait(), Book_JournalText(), Book_LabNotes(), Book_WatchLog()}), Option_Some(Ending_Peaceful()), 83)

    @staticmethod
    def UpToTheLab():
        return (default__.UpToTheLab1()) + (default__.UpToTheLab2())

    @staticmethod
    def UpToTheLab1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_Courtyard())), (Actor_Player(), Action_OpenDoor(Door_StairSeal())), (Actor_Player(), Action_EnterArea(Loc_EastStair())), (Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_RoyalHall())), (Actor_Player(), Action_ReadBook(Book_IsoldePortrait()))])

    @staticmethod
    def UpToTheLabMidway1():
        return State_State(Loc_RoyalHall(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune()]), ((default__.RuneHeld()).flags) | (_dafny.Set({Flag_ReadPortrait(), Flag_StairOpen(), Flag_VisitedEastStair(), Flag_VisitedRoyalGallery(), Flag_VisitedRoyalHall()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 20)

    @staticmethod
    def UpToTheLab2():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_Bedchamber())), (Actor_Player(), Action_SearchDesk()), (Actor_Player(), Action_EnterArea(Loc_RoyalHall())), (Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_AlchemyLab()))])

    @staticmethod
    def AtTheLab():
        return State_State(Loc_AlchemyLab(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal()]), ((default__.UpToTheLabMidway1()).flags) | (_dafny.Set({Flag_DeskSearched(), Flag_VisitedAlchemyLab(), Flag_VisitedBedchamber()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 25)

    @staticmethod
    def CombatKnight():
        return (default__.CombatKnight1()) + (default__.CombatKnight2())

    @staticmethod
    def CombatKnight1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_UseReagent(Vial_Crimson())), (Actor_Player(), Action_UseReagent(Vial_Silver())), (Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_ThroneRoom())), (Actor_Player(), Action_FightHollowKnight())])

    @staticmethod
    def CombatKnightMidway1():
        return State_State(Loc_ThroneRoom(), 78, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal()]), ((default__.AtTheLab()).flags) | (_dafny.Set({Flag_CrystalAwakened(), Flag_VisitedThroneRoom()})), 60, 40, 40, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 30)

    @staticmethod
    def CombatKnight2():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_FightHollowKnight()), (Actor_Player(), Action_FightHollowKnight()), (Actor_Player(), Action_TakeDecree()), (Actor_Player(), Action_DrinkPotion())])

    @staticmethod
    def CombatDecree():
        return State_State(Loc_ThroneRoom(), 96, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]), ((default__.CombatKnightMidway1()).flags) | (_dafny.Set({Flag_DecreeTaken()})), 60, 0, 40, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 34)

    @staticmethod
    def CombatVerdict():
        return (default__.CombatVerdict1()) + (default__.CombatVerdict2())

    @staticmethod
    def CombatVerdict1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_AlchemyLab())), (Actor_Player(), Action_SearchShelf()), (Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_EastStair()))])

    @staticmethod
    def CombatVerdictMidway1():
        return State_State(Loc_EastStair(), 96, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree(), Item_Potion()]), ((default__.CombatDecree()).flags) | (_dafny.Set({Flag_ShelfSearched()})), 60, 0, 40, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 39)

    @staticmethod
    def CombatVerdict2():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_Courtyard())), (Actor_Player(), Action_EnterArea(Loc_Gate())), (Actor_NpcActor(Npc_Aldric()), Action_AldricConfesses()), (Actor_NpcActor(Npc_Aldric()), Action_CondemnAldric())])

    @staticmethod
    def CombatCondemned():
        return State_State(Loc_Gate(), 96, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree(), Item_Potion()]), ((default__.CombatVerdictMidway1()).flags) | (_dafny.Set({Flag_AldricCondemned(), Flag_AldricConfessed()})), 60, 0, 40, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 43)

    @staticmethod
    def CombatGuardians():
        return (default__.CombatGuardians1()) + (default__.CombatGuardians2())

    @staticmethod
    def CombatGuardians1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_Courtyard())), (Actor_Player(), Action_EnterArea(Loc_EastStair())), (Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_ThroneRoom())), (Actor_Player(), Action_OpenDoor(Door_HiddenDoor()))])

    @staticmethod
    def CombatGuardiansMidway1():
        return State_State(Loc_ThroneRoom(), 96, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree(), Item_Potion()]), ((default__.CombatCondemned()).flags) | (_dafny.Set({Flag_HiddenOpen()})), 60, 0, 40, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 48)

    @staticmethod
    def CombatGuardians2():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_HiddenStair())), (Actor_Player(), Action_EnterArea(Loc_Catacombs())), (Actor_Player(), Action_EnterArea(Loc_GuardiansHall())), (Actor_Player(), Action_FightGuardians()), (Actor_Player(), Action_FightGuardians())])

    @staticmethod
    def CombatGuardiansDown():
        return State_State(Loc_GuardiansHall(), 86, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree(), Item_Potion()]), ((default__.CombatGuardiansMidway1()).flags) | (_dafny.Set({Flag_GuardiansOvercome(), Flag_VisitedCatacombs(), Flag_VisitedGuardiansHall(), Flag_VisitedHiddenStair()})), 60, 0, 0, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 53)

    @staticmethod
    def CombatHeart():
        return (default__.CombatHeart1()) + (default__.CombatHeart2())

    @staticmethod
    def CombatHeart1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_OpenDoor(Door_PrisonGate())), (Actor_Player(), Action_EnterArea(Loc_Crypt())), (Actor_Player(), Action_FightShadow()), (Actor_Player(), Action_FightShadow())])

    @staticmethod
    def CombatHeartMidway1():
        return State_State(Loc_Crypt(), 56, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree(), Item_Potion()]), ((default__.CombatGuardiansDown()).flags) | (_dafny.Set({Flag_PrisonOpen(), Flag_VisitedCrypt()})), 20, 0, 0, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 57)

    @staticmethod
    def CombatHeart2():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_FightShadow()), (Actor_Player(), Action_OpenDoor(Door_HeartDoor())), (Actor_Player(), Action_EnterArea(Loc_HeartChamber())), (Actor_Player(), Action_DestroyHeart())])

    @staticmethod
    def CombatEnd():
        return State_State(Loc_HeartChamber(), 56, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree(), Item_Potion()]), ((default__.CombatHeartMidway1()).flags) | (_dafny.Set({Flag_HeartDestroyed(), Flag_HeartOpen(), Flag_VisitedHeartChamber()})), 0, 0, 0, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_Some(Ending_CombatVictory()), 61)

    @staticmethod
    def VigilKnight():
        return (default__.VigilKnight1()) + (default__.VigilKnight2())

    @staticmethod
    def VigilKnight1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_UseReagent(Vial_Silver())), (Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_HallOfMemories())), (Actor_Player(), Action_ViewMemory()), (Actor_Player(), Action_EnterArea(Loc_RoyalGallery()))])

    @staticmethod
    def VigilKnightMidway1():
        return State_State(Loc_RoyalGallery(), 100, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal()]), ((default__.AtTheLab()).flags) | (_dafny.Set({Flag_CrystalAwakened(), Flag_MemorySeen(), Flag_VisitedHallOfMemories()})), 60, 60, 40, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 30)

    @staticmethod
    def VigilKnight2():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_ThroneRoom())), (Actor_NpcActor(Npc_HollowKnight()), Action_FightHollowKnight()), (Actor_Player(), Action_FightHollowKnight()), (Actor_Player(), Action_FightHollowKnight()), (Actor_Player(), Action_TakeDecree())])

    @staticmethod
    def VigilDecree():
        return State_State(Loc_ThroneRoom(), 76, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]), ((default__.VigilKnightMidway1()).flags) | (_dafny.Set({Flag_DecreeTaken(), Flag_VisitedThroneRoom()})), 60, 0, 40, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 35)

    @staticmethod
    def VigilVerdict():
        return (default__.VigilVerdict1()) + (default__.VigilVerdict2())

    @staticmethod
    def VigilVerdict1():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_EastStair())), (Actor_Player(), Action_EnterArea(Loc_Courtyard())), (Actor_Player(), Action_EnterArea(Loc_Gate())), (Actor_NpcActor(Npc_Aldric()), Action_AldricConfesses())])

    @staticmethod
    def VigilVerdictMidway1():
        return State_State(Loc_Gate(), 76, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]), ((default__.VigilDecree()).flags) | (_dafny.Set({Flag_AldricConfessed()})), 60, 0, 40, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 40)

    @staticmethod
    def VigilVerdict2():
        return _dafny.SeqWithoutIsStrInference([(Actor_NpcActor(Npc_Aldric()), Action_EnlistAldric()), (Actor_Player(), Action_EnterArea(Loc_Courtyard())), (Actor_Player(), Action_EnterArea(Loc_EastStair())), (Actor_Player(), Action_EnterArea(Loc_RoyalGallery())), (Actor_Player(), Action_EnterArea(Loc_ThroneRoom()))])

    @staticmethod
    def VigilEnlisted():
        return State_State(Loc_ThroneRoom(), 76, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]), ((default__.VigilVerdictMidway1()).flags) | (_dafny.Set({Flag_AldricEnlisted(), Flag_KnowsGuardOath()})), 60, 0, 40, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 45)

    @staticmethod
    def VigilSeals():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_OpenDoor(Door_HiddenDoor())), (Actor_Player(), Action_EnterArea(Loc_HiddenStair())), (Actor_Player(), Action_EnterArea(Loc_Catacombs())), (Actor_Player(), Action_ActivateSeal(Seal_Truth(), Answer_AnswerCouncil())), (Actor_Player(), Action_EnterArea(Loc_GuardiansHall())), (Actor_Player(), Action_ReciteOath()), (Actor_Player(), Action_ActivateSeal(Seal_Courage(), Answer_NoAnswer()))])

    @staticmethod
    def VigilSealsLit():
        return State_State(Loc_GuardiansHall(), 76, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]), ((default__.VigilEnlisted()).flags) | (_dafny.Set({Flag_GuardiansOvercome(), Flag_HiddenOpen(), Flag_OathRecited(), Flag_SealCourage(), Flag_SealTruth(), Flag_VisitedCatacombs(), Flag_VisitedGuardiansHall(), Flag_VisitedHiddenStair()})), 60, 0, 40, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_None(), 52)

    @staticmethod
    def VigilHeart():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_OpenDoor(Door_PrisonGate())), (Actor_Player(), Action_EnterArea(Loc_Crypt())), (Actor_NpcActor(Npc_Shadow()), Action_AcknowledgeSacrifice()), (Actor_Player(), Action_OpenDoor(Door_HeartDoor())), (Actor_Player(), Action_EnterArea(Loc_HeartChamber())), (Actor_Player(), Action_TakeUpVigil())])

    @staticmethod
    def VigilEnd():
        return State_State(Loc_HeartChamber(), 76, _dafny.SeqWithoutIsStrInference([Item_IronKey(), Item_Potion(), Item_BrassKey(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]), ((default__.VigilSealsLit()).flags) | (_dafny.Set({Flag_CorvinUnderstood(), Flag_HeartOpen(), Flag_PrisonOpen(), Flag_VigilTaken(), Flag_VisitedCrypt(), Flag_VisitedHeartChamber()})), 60, 0, 40, default__.SOLUTION, _dafny.Set({Book_IsoldePortrait()}), Option_Some(Ending_EternalGuardian()), 58)

    @staticmethod
    def PeacefulRoute():
        return (((((((default__.LevelOne()) + (default__.PeaceAccounts())) + (default__.PeaceFragments())) + (default__.PeaceMemory())) + (default__.PeaceVerdict())) + (default__.PeaceDescent())) + (default__.PeaceCourage())) + (default__.PeaceMercy())

    @staticmethod
    def CombatRoute():
        return (((((default__.LevelOne()) + (default__.UpToTheLab())) + (default__.CombatKnight())) + (default__.CombatVerdict())) + (default__.CombatGuardians())) + (default__.CombatHeart())

    @staticmethod
    def VigilRoute():
        return (((((default__.LevelOne()) + (default__.UpToTheLab())) + (default__.VigilKnight())) + (default__.VigilVerdict())) + (default__.VigilSeals())) + (default__.VigilHeart())

    @_dafny.classproperty
    def SOLUTION(instance):
        return _dafny.SeqWithoutIsStrInference([Brazier_Sun(), Brazier_Moon(), Brazier_Star()])
    @_dafny.classproperty
    def VIAL__SOLUTION(instance):
        return Vial_Silver()
    @_dafny.classproperty
    def TRUTH__ANSWER(instance):
        return Answer_AnswerCouncil()
    @_dafny.classproperty
    def MAX__HEALTH(instance):
        return 100
    @_dafny.classproperty
    def SHADOW__MAX__HP(instance):
        return 60
    @_dafny.classproperty
    def HOLLOW__KNIGHT__MAX__HP(instance):
        return 60
    @_dafny.classproperty
    def GUARDIANS__MAX__HP(instance):
        return 40
    @_dafny.classproperty
    def POTION__HEAL(instance):
        return 30
    @_dafny.classproperty
    def PLAYER__ATTACK(instance):
        return 20
    @_dafny.classproperty
    def SHADOW__ATTACK(instance):
        return 15
    @_dafny.classproperty
    def REAGENT__DAMAGE(instance):
        return 10
    @_dafny.classproperty
    def KNIGHT__ATTACK(instance):
        return 12
    @_dafny.classproperty
    def GUARDIAN__ATTACK(instance):
        return 10
    @_dafny.classproperty
    def STEAL__DAMAGE(instance):
        return 10
    @_dafny.classproperty
    def FAILED__PEACE__DAMAGE(instance):
        return 15

class Loc:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Loc_Gate(), Loc_Barracks(), Loc_Courtyard(), Loc_Library(), Loc_Chapel(), Loc_EastStair(), Loc_RoyalGallery(), Loc_RoyalHall(), Loc_Bedchamber(), Loc_AlchemyLab(), Loc_HallOfMemories(), Loc_ThroneRoom(), Loc_HiddenStair(), Loc_Catacombs(), Loc_LostSouls(), Loc_GuardiansHall(), Loc_Crypt(), Loc_HeartChamber()]
    @classmethod
    def default(cls, ):
        return lambda: Loc_Gate()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_Gate(self) -> bool:
        return isinstance(self, Loc_Gate)
    @property
    def is_Barracks(self) -> bool:
        return isinstance(self, Loc_Barracks)
    @property
    def is_Courtyard(self) -> bool:
        return isinstance(self, Loc_Courtyard)
    @property
    def is_Library(self) -> bool:
        return isinstance(self, Loc_Library)
    @property
    def is_Chapel(self) -> bool:
        return isinstance(self, Loc_Chapel)
    @property
    def is_EastStair(self) -> bool:
        return isinstance(self, Loc_EastStair)
    @property
    def is_RoyalGallery(self) -> bool:
        return isinstance(self, Loc_RoyalGallery)
    @property
    def is_RoyalHall(self) -> bool:
        return isinstance(self, Loc_RoyalHall)
    @property
    def is_Bedchamber(self) -> bool:
        return isinstance(self, Loc_Bedchamber)
    @property
    def is_AlchemyLab(self) -> bool:
        return isinstance(self, Loc_AlchemyLab)
    @property
    def is_HallOfMemories(self) -> bool:
        return isinstance(self, Loc_HallOfMemories)
    @property
    def is_ThroneRoom(self) -> bool:
        return isinstance(self, Loc_ThroneRoom)
    @property
    def is_HiddenStair(self) -> bool:
        return isinstance(self, Loc_HiddenStair)
    @property
    def is_Catacombs(self) -> bool:
        return isinstance(self, Loc_Catacombs)
    @property
    def is_LostSouls(self) -> bool:
        return isinstance(self, Loc_LostSouls)
    @property
    def is_GuardiansHall(self) -> bool:
        return isinstance(self, Loc_GuardiansHall)
    @property
    def is_Crypt(self) -> bool:
        return isinstance(self, Loc_Crypt)
    @property
    def is_HeartChamber(self) -> bool:
        return isinstance(self, Loc_HeartChamber)

class Loc_Gate(Loc, NamedTuple('Gate', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.Gate'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_Gate)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_Barracks(Loc, NamedTuple('Barracks', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.Barracks'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_Barracks)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_Courtyard(Loc, NamedTuple('Courtyard', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.Courtyard'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_Courtyard)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_Library(Loc, NamedTuple('Library', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.Library'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_Library)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_Chapel(Loc, NamedTuple('Chapel', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.Chapel'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_Chapel)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_EastStair(Loc, NamedTuple('EastStair', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.EastStair'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_EastStair)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_RoyalGallery(Loc, NamedTuple('RoyalGallery', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.RoyalGallery'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_RoyalGallery)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_RoyalHall(Loc, NamedTuple('RoyalHall', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.RoyalHall'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_RoyalHall)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_Bedchamber(Loc, NamedTuple('Bedchamber', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.Bedchamber'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_Bedchamber)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_AlchemyLab(Loc, NamedTuple('AlchemyLab', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.AlchemyLab'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_AlchemyLab)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_HallOfMemories(Loc, NamedTuple('HallOfMemories', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.HallOfMemories'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_HallOfMemories)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_ThroneRoom(Loc, NamedTuple('ThroneRoom', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.ThroneRoom'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_ThroneRoom)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_HiddenStair(Loc, NamedTuple('HiddenStair', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.HiddenStair'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_HiddenStair)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_Catacombs(Loc, NamedTuple('Catacombs', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.Catacombs'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_Catacombs)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_LostSouls(Loc, NamedTuple('LostSouls', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.LostSouls'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_LostSouls)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_GuardiansHall(Loc, NamedTuple('GuardiansHall', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.GuardiansHall'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_GuardiansHall)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_Crypt(Loc, NamedTuple('Crypt', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.Crypt'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_Crypt)
    def __hash__(self) -> int:
        return super().__hash__()

class Loc_HeartChamber(Loc, NamedTuple('HeartChamber', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.HeartChamber'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_HeartChamber)
    def __hash__(self) -> int:
        return super().__hash__()


class Item:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Item_IronKey(), Item_BrassKey(), Item_Potion(), Item_Rune(), Item_Journal(), Item_Crystal(), Item_Decree()]
    @classmethod
    def default(cls, ):
        return lambda: Item_IronKey()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_IronKey(self) -> bool:
        return isinstance(self, Item_IronKey)
    @property
    def is_BrassKey(self) -> bool:
        return isinstance(self, Item_BrassKey)
    @property
    def is_Potion(self) -> bool:
        return isinstance(self, Item_Potion)
    @property
    def is_Rune(self) -> bool:
        return isinstance(self, Item_Rune)
    @property
    def is_Journal(self) -> bool:
        return isinstance(self, Item_Journal)
    @property
    def is_Crystal(self) -> bool:
        return isinstance(self, Item_Crystal)
    @property
    def is_Decree(self) -> bool:
        return isinstance(self, Item_Decree)

class Item_IronKey(Item, NamedTuple('IronKey', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Item.IronKey'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Item_IronKey)
    def __hash__(self) -> int:
        return super().__hash__()

class Item_BrassKey(Item, NamedTuple('BrassKey', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Item.BrassKey'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Item_BrassKey)
    def __hash__(self) -> int:
        return super().__hash__()

class Item_Potion(Item, NamedTuple('Potion', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Item.Potion'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Item_Potion)
    def __hash__(self) -> int:
        return super().__hash__()

class Item_Rune(Item, NamedTuple('Rune', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Item.Rune'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Item_Rune)
    def __hash__(self) -> int:
        return super().__hash__()

class Item_Journal(Item, NamedTuple('Journal', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Item.Journal'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Item_Journal)
    def __hash__(self) -> int:
        return super().__hash__()

class Item_Crystal(Item, NamedTuple('Crystal', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Item.Crystal'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Item_Crystal)
    def __hash__(self) -> int:
        return super().__hash__()

class Item_Decree(Item, NamedTuple('Decree', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Item.Decree'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Item_Decree)
    def __hash__(self) -> int:
        return super().__hash__()


class Npc:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Npc_Aldric(), Npc_Tomas(), Npc_Elowen(), Npc_Shadow(), Npc_HollowKnight()]
    @classmethod
    def default(cls, ):
        return lambda: Npc_Aldric()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_Aldric(self) -> bool:
        return isinstance(self, Npc_Aldric)
    @property
    def is_Tomas(self) -> bool:
        return isinstance(self, Npc_Tomas)
    @property
    def is_Elowen(self) -> bool:
        return isinstance(self, Npc_Elowen)
    @property
    def is_Shadow(self) -> bool:
        return isinstance(self, Npc_Shadow)
    @property
    def is_HollowKnight(self) -> bool:
        return isinstance(self, Npc_HollowKnight)

class Npc_Aldric(Npc, NamedTuple('Aldric', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Npc.Aldric'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Npc_Aldric)
    def __hash__(self) -> int:
        return super().__hash__()

class Npc_Tomas(Npc, NamedTuple('Tomas', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Npc.Tomas'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Npc_Tomas)
    def __hash__(self) -> int:
        return super().__hash__()

class Npc_Elowen(Npc, NamedTuple('Elowen', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Npc.Elowen'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Npc_Elowen)
    def __hash__(self) -> int:
        return super().__hash__()

class Npc_Shadow(Npc, NamedTuple('Shadow', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Npc.Shadow'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Npc_Shadow)
    def __hash__(self) -> int:
        return super().__hash__()

class Npc_HollowKnight(Npc, NamedTuple('HollowKnight', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Npc.HollowKnight'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Npc_HollowKnight)
    def __hash__(self) -> int:
        return super().__hash__()


class Door:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Door_CourtyardGate(), Door_LibraryDoor(), Door_StairSeal(), Door_HiddenDoor(), Door_ChapelTrapdoor(), Door_PrisonGate(), Door_HeartDoor()]
    @classmethod
    def default(cls, ):
        return lambda: Door_CourtyardGate()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_CourtyardGate(self) -> bool:
        return isinstance(self, Door_CourtyardGate)
    @property
    def is_LibraryDoor(self) -> bool:
        return isinstance(self, Door_LibraryDoor)
    @property
    def is_StairSeal(self) -> bool:
        return isinstance(self, Door_StairSeal)
    @property
    def is_HiddenDoor(self) -> bool:
        return isinstance(self, Door_HiddenDoor)
    @property
    def is_ChapelTrapdoor(self) -> bool:
        return isinstance(self, Door_ChapelTrapdoor)
    @property
    def is_PrisonGate(self) -> bool:
        return isinstance(self, Door_PrisonGate)
    @property
    def is_HeartDoor(self) -> bool:
        return isinstance(self, Door_HeartDoor)

class Door_CourtyardGate(Door, NamedTuple('CourtyardGate', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Door.CourtyardGate'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Door_CourtyardGate)
    def __hash__(self) -> int:
        return super().__hash__()

class Door_LibraryDoor(Door, NamedTuple('LibraryDoor', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Door.LibraryDoor'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Door_LibraryDoor)
    def __hash__(self) -> int:
        return super().__hash__()

class Door_StairSeal(Door, NamedTuple('StairSeal', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Door.StairSeal'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Door_StairSeal)
    def __hash__(self) -> int:
        return super().__hash__()

class Door_HiddenDoor(Door, NamedTuple('HiddenDoor', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Door.HiddenDoor'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Door_HiddenDoor)
    def __hash__(self) -> int:
        return super().__hash__()

class Door_ChapelTrapdoor(Door, NamedTuple('ChapelTrapdoor', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Door.ChapelTrapdoor'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Door_ChapelTrapdoor)
    def __hash__(self) -> int:
        return super().__hash__()

class Door_PrisonGate(Door, NamedTuple('PrisonGate', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Door.PrisonGate'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Door_PrisonGate)
    def __hash__(self) -> int:
        return super().__hash__()

class Door_HeartDoor(Door, NamedTuple('HeartDoor', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Door.HeartDoor'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Door_HeartDoor)
    def __hash__(self) -> int:
        return super().__hash__()


class Brazier:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Brazier_Sun(), Brazier_Moon(), Brazier_Star()]
    @classmethod
    def default(cls, ):
        return lambda: Brazier_Sun()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_Sun(self) -> bool:
        return isinstance(self, Brazier_Sun)
    @property
    def is_Moon(self) -> bool:
        return isinstance(self, Brazier_Moon)
    @property
    def is_Star(self) -> bool:
        return isinstance(self, Brazier_Star)

class Brazier_Sun(Brazier, NamedTuple('Sun', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Brazier.Sun'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Brazier_Sun)
    def __hash__(self) -> int:
        return super().__hash__()

class Brazier_Moon(Brazier, NamedTuple('Moon', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Brazier.Moon'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Brazier_Moon)
    def __hash__(self) -> int:
        return super().__hash__()

class Brazier_Star(Brazier, NamedTuple('Star', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Brazier.Star'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Brazier_Star)
    def __hash__(self) -> int:
        return super().__hash__()


class Book:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Book_Chronicle(), Book_HollowNight(), Book_VigilVerse(), Book_GuardRoll(), Book_GuardOath(), Book_WatchLog(), Book_BookOfTheLost(), Book_IsoldePortrait(), Book_LabNotes(), Book_JournalText(), Book_DecreeText()]
    @classmethod
    def default(cls, ):
        return lambda: Book_Chronicle()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_Chronicle(self) -> bool:
        return isinstance(self, Book_Chronicle)
    @property
    def is_HollowNight(self) -> bool:
        return isinstance(self, Book_HollowNight)
    @property
    def is_VigilVerse(self) -> bool:
        return isinstance(self, Book_VigilVerse)
    @property
    def is_GuardRoll(self) -> bool:
        return isinstance(self, Book_GuardRoll)
    @property
    def is_GuardOath(self) -> bool:
        return isinstance(self, Book_GuardOath)
    @property
    def is_WatchLog(self) -> bool:
        return isinstance(self, Book_WatchLog)
    @property
    def is_BookOfTheLost(self) -> bool:
        return isinstance(self, Book_BookOfTheLost)
    @property
    def is_IsoldePortrait(self) -> bool:
        return isinstance(self, Book_IsoldePortrait)
    @property
    def is_LabNotes(self) -> bool:
        return isinstance(self, Book_LabNotes)
    @property
    def is_JournalText(self) -> bool:
        return isinstance(self, Book_JournalText)
    @property
    def is_DecreeText(self) -> bool:
        return isinstance(self, Book_DecreeText)

class Book_Chronicle(Book, NamedTuple('Chronicle', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Book.Chronicle'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Book_Chronicle)
    def __hash__(self) -> int:
        return super().__hash__()

class Book_HollowNight(Book, NamedTuple('HollowNight', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Book.HollowNight'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Book_HollowNight)
    def __hash__(self) -> int:
        return super().__hash__()

class Book_VigilVerse(Book, NamedTuple('VigilVerse', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Book.VigilVerse'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Book_VigilVerse)
    def __hash__(self) -> int:
        return super().__hash__()

class Book_GuardRoll(Book, NamedTuple('GuardRoll', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Book.GuardRoll'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Book_GuardRoll)
    def __hash__(self) -> int:
        return super().__hash__()

class Book_GuardOath(Book, NamedTuple('GuardOath', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Book.GuardOath'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Book_GuardOath)
    def __hash__(self) -> int:
        return super().__hash__()

class Book_WatchLog(Book, NamedTuple('WatchLog', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Book.WatchLog'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Book_WatchLog)
    def __hash__(self) -> int:
        return super().__hash__()

class Book_BookOfTheLost(Book, NamedTuple('BookOfTheLost', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Book.BookOfTheLost'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Book_BookOfTheLost)
    def __hash__(self) -> int:
        return super().__hash__()

class Book_IsoldePortrait(Book, NamedTuple('IsoldePortrait', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Book.IsoldePortrait'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Book_IsoldePortrait)
    def __hash__(self) -> int:
        return super().__hash__()

class Book_LabNotes(Book, NamedTuple('LabNotes', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Book.LabNotes'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Book_LabNotes)
    def __hash__(self) -> int:
        return super().__hash__()

class Book_JournalText(Book, NamedTuple('JournalText', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Book.JournalText'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Book_JournalText)
    def __hash__(self) -> int:
        return super().__hash__()

class Book_DecreeText(Book, NamedTuple('DecreeText', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Book.DecreeText'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Book_DecreeText)
    def __hash__(self) -> int:
        return super().__hash__()


class Vial:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Vial_Silver(), Vial_Crimson(), Vial_Violet()]
    @classmethod
    def default(cls, ):
        return lambda: Vial_Silver()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_Silver(self) -> bool:
        return isinstance(self, Vial_Silver)
    @property
    def is_Crimson(self) -> bool:
        return isinstance(self, Vial_Crimson)
    @property
    def is_Violet(self) -> bool:
        return isinstance(self, Vial_Violet)

class Vial_Silver(Vial, NamedTuple('Silver', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Vial.Silver'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Vial_Silver)
    def __hash__(self) -> int:
        return super().__hash__()

class Vial_Crimson(Vial, NamedTuple('Crimson', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Vial.Crimson'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Vial_Crimson)
    def __hash__(self) -> int:
        return super().__hash__()

class Vial_Violet(Vial, NamedTuple('Violet', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Vial.Violet'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Vial_Violet)
    def __hash__(self) -> int:
        return super().__hash__()


class Seal:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Seal_Truth(), Seal_Courage(), Seal_Mercy()]
    @classmethod
    def default(cls, ):
        return lambda: Seal_Truth()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_Truth(self) -> bool:
        return isinstance(self, Seal_Truth)
    @property
    def is_Courage(self) -> bool:
        return isinstance(self, Seal_Courage)
    @property
    def is_Mercy(self) -> bool:
        return isinstance(self, Seal_Mercy)

class Seal_Truth(Seal, NamedTuple('Truth', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Seal.Truth'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Seal_Truth)
    def __hash__(self) -> int:
        return super().__hash__()

class Seal_Courage(Seal, NamedTuple('Courage', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Seal.Courage'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Seal_Courage)
    def __hash__(self) -> int:
        return super().__hash__()

class Seal_Mercy(Seal, NamedTuple('Mercy', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Seal.Mercy'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Seal_Mercy)
    def __hash__(self) -> int:
        return super().__hash__()


class Answer:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Answer_NoAnswer(), Answer_AnswerCorvin(), Answer_AnswerCouncil(), Answer_AnswerAldric()]
    @classmethod
    def default(cls, ):
        return lambda: Answer_NoAnswer()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_NoAnswer(self) -> bool:
        return isinstance(self, Answer_NoAnswer)
    @property
    def is_AnswerCorvin(self) -> bool:
        return isinstance(self, Answer_AnswerCorvin)
    @property
    def is_AnswerCouncil(self) -> bool:
        return isinstance(self, Answer_AnswerCouncil)
    @property
    def is_AnswerAldric(self) -> bool:
        return isinstance(self, Answer_AnswerAldric)

class Answer_NoAnswer(Answer, NamedTuple('NoAnswer', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Answer.NoAnswer'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Answer_NoAnswer)
    def __hash__(self) -> int:
        return super().__hash__()

class Answer_AnswerCorvin(Answer, NamedTuple('AnswerCorvin', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Answer.AnswerCorvin'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Answer_AnswerCorvin)
    def __hash__(self) -> int:
        return super().__hash__()

class Answer_AnswerCouncil(Answer, NamedTuple('AnswerCouncil', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Answer.AnswerCouncil'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Answer_AnswerCouncil)
    def __hash__(self) -> int:
        return super().__hash__()

class Answer_AnswerAldric(Answer, NamedTuple('AnswerAldric', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Answer.AnswerAldric'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Answer_AnswerAldric)
    def __hash__(self) -> int:
        return super().__hash__()


class Ending:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Ending_Peaceful(), Ending_CombatVictory(), Ending_EternalGuardian(), Ending_Defeat()]
    @classmethod
    def default(cls, ):
        return lambda: Ending_Peaceful()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_Peaceful(self) -> bool:
        return isinstance(self, Ending_Peaceful)
    @property
    def is_CombatVictory(self) -> bool:
        return isinstance(self, Ending_CombatVictory)
    @property
    def is_EternalGuardian(self) -> bool:
        return isinstance(self, Ending_EternalGuardian)
    @property
    def is_Defeat(self) -> bool:
        return isinstance(self, Ending_Defeat)

class Ending_Peaceful(Ending, NamedTuple('Peaceful', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Ending.Peaceful'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Ending_Peaceful)
    def __hash__(self) -> int:
        return super().__hash__()

class Ending_CombatVictory(Ending, NamedTuple('CombatVictory', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Ending.CombatVictory'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Ending_CombatVictory)
    def __hash__(self) -> int:
        return super().__hash__()

class Ending_EternalGuardian(Ending, NamedTuple('EternalGuardian', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Ending.EternalGuardian'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Ending_EternalGuardian)
    def __hash__(self) -> int:
        return super().__hash__()

class Ending_Defeat(Ending, NamedTuple('Defeat', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Ending.Defeat'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Ending_Defeat)
    def __hash__(self) -> int:
        return super().__hash__()


class Flag:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Flag_MetAldric(), Flag_MetTomas(), Flag_MetElowen(), Flag_MetShadow(), Flag_KnightTrust(), Flag_KeyStolen(), Flag_GateOpen(), Flag_VisitedCourtyard(), Flag_TomasHint(), Flag_FountainSearched(), Flag_ChestOpened(), Flag_LibraryOpen(), Flag_VisitedLibrary(), Flag_KnowsBrazierOrder(), Flag_ReliquaryOpen(), Flag_RuneTaken(), Flag_VisitedCrypt(), Flag_MetHollowKnight(), Flag_VisitedBarracks(), Flag_VisitedChapel(), Flag_VisitedEastStair(), Flag_VisitedRoyalGallery(), Flag_VisitedRoyalHall(), Flag_VisitedBedchamber(), Flag_VisitedAlchemyLab(), Flag_VisitedHallOfMemories(), Flag_VisitedThroneRoom(), Flag_VisitedHiddenStair(), Flag_VisitedCatacombs(), Flag_VisitedLostSouls(), Flag_VisitedGuardiansHall(), Flag_VisitedHeartChamber(), Flag_StairOpen(), Flag_HiddenOpen(), Flag_ShortcutOpen(), Flag_PrisonOpen(), Flag_HeartOpen(), Flag_FoundContradiction(), Flag_KnowsKnightName(), Flag_KnowsGuardOath(), Flag_KnowsLostNames(), Flag_ReadPortrait(), Flag_KnowsReagent(), Flag_DeskSearched(), Flag_CrystalAwakened(), Flag_ShelfSearched(), Flag_MemorySeen(), Flag_DecreeTaken(), Flag_HollowKnightRedeemed(), Flag_AldricConfessed(), Flag_AldricForgiven(), Flag_AldricCondemned(), Flag_AldricEnlisted(), Flag_TomasPassageHint(), Flag_OathRecited(), Flag_GuardiansOvercome(), Flag_SoulsRemembered(), Flag_CorvinUnderstood(), Flag_SealTruth(), Flag_SealCourage(), Flag_SealMercy(), Flag_HeartDestroyed(), Flag_VigilTaken(), Flag_AldricOffended()]
    @classmethod
    def default(cls, ):
        return lambda: Flag_MetAldric()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_MetAldric(self) -> bool:
        return isinstance(self, Flag_MetAldric)
    @property
    def is_MetTomas(self) -> bool:
        return isinstance(self, Flag_MetTomas)
    @property
    def is_MetElowen(self) -> bool:
        return isinstance(self, Flag_MetElowen)
    @property
    def is_MetShadow(self) -> bool:
        return isinstance(self, Flag_MetShadow)
    @property
    def is_KnightTrust(self) -> bool:
        return isinstance(self, Flag_KnightTrust)
    @property
    def is_KeyStolen(self) -> bool:
        return isinstance(self, Flag_KeyStolen)
    @property
    def is_GateOpen(self) -> bool:
        return isinstance(self, Flag_GateOpen)
    @property
    def is_VisitedCourtyard(self) -> bool:
        return isinstance(self, Flag_VisitedCourtyard)
    @property
    def is_TomasHint(self) -> bool:
        return isinstance(self, Flag_TomasHint)
    @property
    def is_FountainSearched(self) -> bool:
        return isinstance(self, Flag_FountainSearched)
    @property
    def is_ChestOpened(self) -> bool:
        return isinstance(self, Flag_ChestOpened)
    @property
    def is_LibraryOpen(self) -> bool:
        return isinstance(self, Flag_LibraryOpen)
    @property
    def is_VisitedLibrary(self) -> bool:
        return isinstance(self, Flag_VisitedLibrary)
    @property
    def is_KnowsBrazierOrder(self) -> bool:
        return isinstance(self, Flag_KnowsBrazierOrder)
    @property
    def is_ReliquaryOpen(self) -> bool:
        return isinstance(self, Flag_ReliquaryOpen)
    @property
    def is_RuneTaken(self) -> bool:
        return isinstance(self, Flag_RuneTaken)
    @property
    def is_VisitedCrypt(self) -> bool:
        return isinstance(self, Flag_VisitedCrypt)
    @property
    def is_MetHollowKnight(self) -> bool:
        return isinstance(self, Flag_MetHollowKnight)
    @property
    def is_VisitedBarracks(self) -> bool:
        return isinstance(self, Flag_VisitedBarracks)
    @property
    def is_VisitedChapel(self) -> bool:
        return isinstance(self, Flag_VisitedChapel)
    @property
    def is_VisitedEastStair(self) -> bool:
        return isinstance(self, Flag_VisitedEastStair)
    @property
    def is_VisitedRoyalGallery(self) -> bool:
        return isinstance(self, Flag_VisitedRoyalGallery)
    @property
    def is_VisitedRoyalHall(self) -> bool:
        return isinstance(self, Flag_VisitedRoyalHall)
    @property
    def is_VisitedBedchamber(self) -> bool:
        return isinstance(self, Flag_VisitedBedchamber)
    @property
    def is_VisitedAlchemyLab(self) -> bool:
        return isinstance(self, Flag_VisitedAlchemyLab)
    @property
    def is_VisitedHallOfMemories(self) -> bool:
        return isinstance(self, Flag_VisitedHallOfMemories)
    @property
    def is_VisitedThroneRoom(self) -> bool:
        return isinstance(self, Flag_VisitedThroneRoom)
    @property
    def is_VisitedHiddenStair(self) -> bool:
        return isinstance(self, Flag_VisitedHiddenStair)
    @property
    def is_VisitedCatacombs(self) -> bool:
        return isinstance(self, Flag_VisitedCatacombs)
    @property
    def is_VisitedLostSouls(self) -> bool:
        return isinstance(self, Flag_VisitedLostSouls)
    @property
    def is_VisitedGuardiansHall(self) -> bool:
        return isinstance(self, Flag_VisitedGuardiansHall)
    @property
    def is_VisitedHeartChamber(self) -> bool:
        return isinstance(self, Flag_VisitedHeartChamber)
    @property
    def is_StairOpen(self) -> bool:
        return isinstance(self, Flag_StairOpen)
    @property
    def is_HiddenOpen(self) -> bool:
        return isinstance(self, Flag_HiddenOpen)
    @property
    def is_ShortcutOpen(self) -> bool:
        return isinstance(self, Flag_ShortcutOpen)
    @property
    def is_PrisonOpen(self) -> bool:
        return isinstance(self, Flag_PrisonOpen)
    @property
    def is_HeartOpen(self) -> bool:
        return isinstance(self, Flag_HeartOpen)
    @property
    def is_FoundContradiction(self) -> bool:
        return isinstance(self, Flag_FoundContradiction)
    @property
    def is_KnowsKnightName(self) -> bool:
        return isinstance(self, Flag_KnowsKnightName)
    @property
    def is_KnowsGuardOath(self) -> bool:
        return isinstance(self, Flag_KnowsGuardOath)
    @property
    def is_KnowsLostNames(self) -> bool:
        return isinstance(self, Flag_KnowsLostNames)
    @property
    def is_ReadPortrait(self) -> bool:
        return isinstance(self, Flag_ReadPortrait)
    @property
    def is_KnowsReagent(self) -> bool:
        return isinstance(self, Flag_KnowsReagent)
    @property
    def is_DeskSearched(self) -> bool:
        return isinstance(self, Flag_DeskSearched)
    @property
    def is_CrystalAwakened(self) -> bool:
        return isinstance(self, Flag_CrystalAwakened)
    @property
    def is_ShelfSearched(self) -> bool:
        return isinstance(self, Flag_ShelfSearched)
    @property
    def is_MemorySeen(self) -> bool:
        return isinstance(self, Flag_MemorySeen)
    @property
    def is_DecreeTaken(self) -> bool:
        return isinstance(self, Flag_DecreeTaken)
    @property
    def is_HollowKnightRedeemed(self) -> bool:
        return isinstance(self, Flag_HollowKnightRedeemed)
    @property
    def is_AldricConfessed(self) -> bool:
        return isinstance(self, Flag_AldricConfessed)
    @property
    def is_AldricForgiven(self) -> bool:
        return isinstance(self, Flag_AldricForgiven)
    @property
    def is_AldricCondemned(self) -> bool:
        return isinstance(self, Flag_AldricCondemned)
    @property
    def is_AldricEnlisted(self) -> bool:
        return isinstance(self, Flag_AldricEnlisted)
    @property
    def is_TomasPassageHint(self) -> bool:
        return isinstance(self, Flag_TomasPassageHint)
    @property
    def is_OathRecited(self) -> bool:
        return isinstance(self, Flag_OathRecited)
    @property
    def is_GuardiansOvercome(self) -> bool:
        return isinstance(self, Flag_GuardiansOvercome)
    @property
    def is_SoulsRemembered(self) -> bool:
        return isinstance(self, Flag_SoulsRemembered)
    @property
    def is_CorvinUnderstood(self) -> bool:
        return isinstance(self, Flag_CorvinUnderstood)
    @property
    def is_SealTruth(self) -> bool:
        return isinstance(self, Flag_SealTruth)
    @property
    def is_SealCourage(self) -> bool:
        return isinstance(self, Flag_SealCourage)
    @property
    def is_SealMercy(self) -> bool:
        return isinstance(self, Flag_SealMercy)
    @property
    def is_HeartDestroyed(self) -> bool:
        return isinstance(self, Flag_HeartDestroyed)
    @property
    def is_VigilTaken(self) -> bool:
        return isinstance(self, Flag_VigilTaken)
    @property
    def is_AldricOffended(self) -> bool:
        return isinstance(self, Flag_AldricOffended)

class Flag_MetAldric(Flag, NamedTuple('MetAldric', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.MetAldric'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_MetAldric)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_MetTomas(Flag, NamedTuple('MetTomas', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.MetTomas'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_MetTomas)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_MetElowen(Flag, NamedTuple('MetElowen', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.MetElowen'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_MetElowen)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_MetShadow(Flag, NamedTuple('MetShadow', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.MetShadow'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_MetShadow)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_KnightTrust(Flag, NamedTuple('KnightTrust', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.KnightTrust'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_KnightTrust)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_KeyStolen(Flag, NamedTuple('KeyStolen', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.KeyStolen'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_KeyStolen)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_GateOpen(Flag, NamedTuple('GateOpen', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.GateOpen'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_GateOpen)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedCourtyard(Flag, NamedTuple('VisitedCourtyard', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedCourtyard'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedCourtyard)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_TomasHint(Flag, NamedTuple('TomasHint', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.TomasHint'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_TomasHint)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_FountainSearched(Flag, NamedTuple('FountainSearched', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.FountainSearched'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_FountainSearched)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_ChestOpened(Flag, NamedTuple('ChestOpened', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.ChestOpened'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_ChestOpened)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_LibraryOpen(Flag, NamedTuple('LibraryOpen', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.LibraryOpen'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_LibraryOpen)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedLibrary(Flag, NamedTuple('VisitedLibrary', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedLibrary'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedLibrary)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_KnowsBrazierOrder(Flag, NamedTuple('KnowsBrazierOrder', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.KnowsBrazierOrder'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_KnowsBrazierOrder)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_ReliquaryOpen(Flag, NamedTuple('ReliquaryOpen', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.ReliquaryOpen'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_ReliquaryOpen)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_RuneTaken(Flag, NamedTuple('RuneTaken', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.RuneTaken'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_RuneTaken)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedCrypt(Flag, NamedTuple('VisitedCrypt', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedCrypt'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedCrypt)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_MetHollowKnight(Flag, NamedTuple('MetHollowKnight', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.MetHollowKnight'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_MetHollowKnight)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedBarracks(Flag, NamedTuple('VisitedBarracks', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedBarracks'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedBarracks)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedChapel(Flag, NamedTuple('VisitedChapel', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedChapel'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedChapel)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedEastStair(Flag, NamedTuple('VisitedEastStair', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedEastStair'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedEastStair)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedRoyalGallery(Flag, NamedTuple('VisitedRoyalGallery', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedRoyalGallery'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedRoyalGallery)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedRoyalHall(Flag, NamedTuple('VisitedRoyalHall', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedRoyalHall'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedRoyalHall)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedBedchamber(Flag, NamedTuple('VisitedBedchamber', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedBedchamber'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedBedchamber)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedAlchemyLab(Flag, NamedTuple('VisitedAlchemyLab', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedAlchemyLab'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedAlchemyLab)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedHallOfMemories(Flag, NamedTuple('VisitedHallOfMemories', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedHallOfMemories'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedHallOfMemories)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedThroneRoom(Flag, NamedTuple('VisitedThroneRoom', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedThroneRoom'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedThroneRoom)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedHiddenStair(Flag, NamedTuple('VisitedHiddenStair', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedHiddenStair'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedHiddenStair)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedCatacombs(Flag, NamedTuple('VisitedCatacombs', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedCatacombs'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedCatacombs)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedLostSouls(Flag, NamedTuple('VisitedLostSouls', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedLostSouls'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedLostSouls)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedGuardiansHall(Flag, NamedTuple('VisitedGuardiansHall', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedGuardiansHall'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedGuardiansHall)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedHeartChamber(Flag, NamedTuple('VisitedHeartChamber', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedHeartChamber'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedHeartChamber)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_StairOpen(Flag, NamedTuple('StairOpen', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.StairOpen'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_StairOpen)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_HiddenOpen(Flag, NamedTuple('HiddenOpen', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.HiddenOpen'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_HiddenOpen)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_ShortcutOpen(Flag, NamedTuple('ShortcutOpen', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.ShortcutOpen'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_ShortcutOpen)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_PrisonOpen(Flag, NamedTuple('PrisonOpen', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.PrisonOpen'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_PrisonOpen)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_HeartOpen(Flag, NamedTuple('HeartOpen', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.HeartOpen'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_HeartOpen)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_FoundContradiction(Flag, NamedTuple('FoundContradiction', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.FoundContradiction'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_FoundContradiction)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_KnowsKnightName(Flag, NamedTuple('KnowsKnightName', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.KnowsKnightName'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_KnowsKnightName)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_KnowsGuardOath(Flag, NamedTuple('KnowsGuardOath', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.KnowsGuardOath'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_KnowsGuardOath)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_KnowsLostNames(Flag, NamedTuple('KnowsLostNames', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.KnowsLostNames'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_KnowsLostNames)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_ReadPortrait(Flag, NamedTuple('ReadPortrait', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.ReadPortrait'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_ReadPortrait)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_KnowsReagent(Flag, NamedTuple('KnowsReagent', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.KnowsReagent'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_KnowsReagent)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_DeskSearched(Flag, NamedTuple('DeskSearched', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.DeskSearched'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_DeskSearched)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_CrystalAwakened(Flag, NamedTuple('CrystalAwakened', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.CrystalAwakened'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_CrystalAwakened)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_ShelfSearched(Flag, NamedTuple('ShelfSearched', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.ShelfSearched'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_ShelfSearched)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_MemorySeen(Flag, NamedTuple('MemorySeen', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.MemorySeen'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_MemorySeen)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_DecreeTaken(Flag, NamedTuple('DecreeTaken', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.DecreeTaken'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_DecreeTaken)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_HollowKnightRedeemed(Flag, NamedTuple('HollowKnightRedeemed', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.HollowKnightRedeemed'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_HollowKnightRedeemed)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_AldricConfessed(Flag, NamedTuple('AldricConfessed', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.AldricConfessed'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_AldricConfessed)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_AldricForgiven(Flag, NamedTuple('AldricForgiven', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.AldricForgiven'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_AldricForgiven)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_AldricCondemned(Flag, NamedTuple('AldricCondemned', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.AldricCondemned'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_AldricCondemned)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_AldricEnlisted(Flag, NamedTuple('AldricEnlisted', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.AldricEnlisted'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_AldricEnlisted)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_TomasPassageHint(Flag, NamedTuple('TomasPassageHint', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.TomasPassageHint'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_TomasPassageHint)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_OathRecited(Flag, NamedTuple('OathRecited', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.OathRecited'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_OathRecited)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_GuardiansOvercome(Flag, NamedTuple('GuardiansOvercome', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.GuardiansOvercome'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_GuardiansOvercome)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_SoulsRemembered(Flag, NamedTuple('SoulsRemembered', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.SoulsRemembered'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_SoulsRemembered)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_CorvinUnderstood(Flag, NamedTuple('CorvinUnderstood', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.CorvinUnderstood'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_CorvinUnderstood)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_SealTruth(Flag, NamedTuple('SealTruth', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.SealTruth'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_SealTruth)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_SealCourage(Flag, NamedTuple('SealCourage', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.SealCourage'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_SealCourage)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_SealMercy(Flag, NamedTuple('SealMercy', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.SealMercy'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_SealMercy)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_HeartDestroyed(Flag, NamedTuple('HeartDestroyed', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.HeartDestroyed'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_HeartDestroyed)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VigilTaken(Flag, NamedTuple('VigilTaken', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VigilTaken'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VigilTaken)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_AldricOffended(Flag, NamedTuple('AldricOffended', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.AldricOffended'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_AldricOffended)
    def __hash__(self) -> int:
        return super().__hash__()


class Option:
    @classmethod
    def default(cls, ):
        return lambda: Option_None()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_None(self) -> bool:
        return isinstance(self, Option_None)
    @property
    def is_Some(self) -> bool:
        return isinstance(self, Option_Some)

class Option_None(Option, NamedTuple('None_', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Option.None'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Option_None)
    def __hash__(self) -> int:
        return super().__hash__()

class Option_Some(Option, NamedTuple('Some', [('value', Any)])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Option.Some({_dafny.string_of(self.value)})'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Option_Some) and self.value == __o.value
    def __hash__(self) -> int:
        return super().__hash__()


class Actor:
    @classmethod
    def default(cls, ):
        return lambda: Actor_Player()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_Player(self) -> bool:
        return isinstance(self, Actor_Player)
    @property
    def is_NpcActor(self) -> bool:
        return isinstance(self, Actor_NpcActor)

class Actor_Player(Actor, NamedTuple('Player', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Actor.Player'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Actor_Player)
    def __hash__(self) -> int:
        return super().__hash__()

class Actor_NpcActor(Actor, NamedTuple('NpcActor', [('npc', Any)])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Actor.NpcActor({_dafny.string_of(self.npc)})'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Actor_NpcActor) and self.npc == __o.npc
    def __hash__(self) -> int:
        return super().__hash__()


class Action:
    @classmethod
    def default(cls, ):
        return lambda: Action_TalkTo(Npc.default()())
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_TalkTo(self) -> bool:
        return isinstance(self, Action_TalkTo)
    @property
    def is_EnterArea(self) -> bool:
        return isinstance(self, Action_EnterArea)
    @property
    def is_OpenDoor(self) -> bool:
        return isinstance(self, Action_OpenDoor)
    @property
    def is_SearchFountain(self) -> bool:
        return isinstance(self, Action_SearchFountain)
    @property
    def is_OpenChest(self) -> bool:
        return isinstance(self, Action_OpenChest)
    @property
    def is_ReadBook(self) -> bool:
        return isinstance(self, Action_ReadBook)
    @property
    def is_LightBrazier(self) -> bool:
        return isinstance(self, Action_LightBrazier)
    @property
    def is_TakeRune(self) -> bool:
        return isinstance(self, Action_TakeRune)
    @property
    def is_DrinkPotion(self) -> bool:
        return isinstance(self, Action_DrinkPotion)
    @property
    def is_FightShadow(self) -> bool:
        return isinstance(self, Action_FightShadow)
    @property
    def is_SearchDesk(self) -> bool:
        return isinstance(self, Action_SearchDesk)
    @property
    def is_UseReagent(self) -> bool:
        return isinstance(self, Action_UseReagent)
    @property
    def is_SearchShelf(self) -> bool:
        return isinstance(self, Action_SearchShelf)
    @property
    def is_ViewMemory(self) -> bool:
        return isinstance(self, Action_ViewMemory)
    @property
    def is_FightHollowKnight(self) -> bool:
        return isinstance(self, Action_FightHollowKnight)
    @property
    def is_TakeDecree(self) -> bool:
        return isinstance(self, Action_TakeDecree)
    @property
    def is_FightGuardians(self) -> bool:
        return isinstance(self, Action_FightGuardians)
    @property
    def is_ReciteOath(self) -> bool:
        return isinstance(self, Action_ReciteOath)
    @property
    def is_RememberSouls(self) -> bool:
        return isinstance(self, Action_RememberSouls)
    @property
    def is_ActivateSeal(self) -> bool:
        return isinstance(self, Action_ActivateSeal)
    @property
    def is_DestroyHeart(self) -> bool:
        return isinstance(self, Action_DestroyHeart)
    @property
    def is_TakeUpVigil(self) -> bool:
        return isinstance(self, Action_TakeUpVigil)
    @property
    def is_GiveIronKey(self) -> bool:
        return isinstance(self, Action_GiveIronKey)
    @property
    def is_StealKey(self) -> bool:
        return isinstance(self, Action_StealKey)
    @property
    def is_OffendAldric(self) -> bool:
        return isinstance(self, Action_OffendAldric)
    @property
    def is_ForgivePlayer(self) -> bool:
        return isinstance(self, Action_ForgivePlayer)
    @property
    def is_AldricConfesses(self) -> bool:
        return isinstance(self, Action_AldricConfesses)
    @property
    def is_ForgiveAldric(self) -> bool:
        return isinstance(self, Action_ForgiveAldric)
    @property
    def is_CondemnAldric(self) -> bool:
        return isinstance(self, Action_CondemnAldric)
    @property
    def is_EnlistAldric(self) -> bool:
        return isinstance(self, Action_EnlistAldric)
    @property
    def is_RevealFountainHint(self) -> bool:
        return isinstance(self, Action_RevealFountainHint)
    @property
    def is_RevealPassage(self) -> bool:
        return isinstance(self, Action_RevealPassage)
    @property
    def is_RevealBrazierOrder(self) -> bool:
        return isinstance(self, Action_RevealBrazierOrder)
    @property
    def is_HollowKnightRemembers(self) -> bool:
        return isinstance(self, Action_HollowKnightRemembers)
    @property
    def is_NegotiateShadow(self) -> bool:
        return isinstance(self, Action_NegotiateShadow)
    @property
    def is_AcknowledgeSacrifice(self) -> bool:
        return isinstance(self, Action_AcknowledgeSacrifice)

class Action_TalkTo(Action, NamedTuple('TalkTo', [('npc', Any)])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.TalkTo({_dafny.string_of(self.npc)})'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_TalkTo) and self.npc == __o.npc
    def __hash__(self) -> int:
        return super().__hash__()

class Action_EnterArea(Action, NamedTuple('EnterArea', [('area', Any)])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.EnterArea({_dafny.string_of(self.area)})'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_EnterArea) and self.area == __o.area
    def __hash__(self) -> int:
        return super().__hash__()

class Action_OpenDoor(Action, NamedTuple('OpenDoor', [('door', Any)])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.OpenDoor({_dafny.string_of(self.door)})'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_OpenDoor) and self.door == __o.door
    def __hash__(self) -> int:
        return super().__hash__()

class Action_SearchFountain(Action, NamedTuple('SearchFountain', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.SearchFountain'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_SearchFountain)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_OpenChest(Action, NamedTuple('OpenChest', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.OpenChest'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_OpenChest)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_ReadBook(Action, NamedTuple('ReadBook', [('book', Any)])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.ReadBook({_dafny.string_of(self.book)})'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_ReadBook) and self.book == __o.book
    def __hash__(self) -> int:
        return super().__hash__()

class Action_LightBrazier(Action, NamedTuple('LightBrazier', [('brazier', Any)])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.LightBrazier({_dafny.string_of(self.brazier)})'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_LightBrazier) and self.brazier == __o.brazier
    def __hash__(self) -> int:
        return super().__hash__()

class Action_TakeRune(Action, NamedTuple('TakeRune', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.TakeRune'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_TakeRune)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_DrinkPotion(Action, NamedTuple('DrinkPotion', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.DrinkPotion'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_DrinkPotion)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_FightShadow(Action, NamedTuple('FightShadow', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.FightShadow'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_FightShadow)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_SearchDesk(Action, NamedTuple('SearchDesk', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.SearchDesk'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_SearchDesk)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_UseReagent(Action, NamedTuple('UseReagent', [('vial', Any)])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.UseReagent({_dafny.string_of(self.vial)})'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_UseReagent) and self.vial == __o.vial
    def __hash__(self) -> int:
        return super().__hash__()

class Action_SearchShelf(Action, NamedTuple('SearchShelf', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.SearchShelf'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_SearchShelf)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_ViewMemory(Action, NamedTuple('ViewMemory', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.ViewMemory'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_ViewMemory)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_FightHollowKnight(Action, NamedTuple('FightHollowKnight', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.FightHollowKnight'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_FightHollowKnight)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_TakeDecree(Action, NamedTuple('TakeDecree', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.TakeDecree'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_TakeDecree)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_FightGuardians(Action, NamedTuple('FightGuardians', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.FightGuardians'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_FightGuardians)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_ReciteOath(Action, NamedTuple('ReciteOath', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.ReciteOath'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_ReciteOath)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_RememberSouls(Action, NamedTuple('RememberSouls', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.RememberSouls'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_RememberSouls)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_ActivateSeal(Action, NamedTuple('ActivateSeal', [('seal', Any), ('answer', Any)])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.ActivateSeal({_dafny.string_of(self.seal)}, {_dafny.string_of(self.answer)})'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_ActivateSeal) and self.seal == __o.seal and self.answer == __o.answer
    def __hash__(self) -> int:
        return super().__hash__()

class Action_DestroyHeart(Action, NamedTuple('DestroyHeart', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.DestroyHeart'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_DestroyHeart)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_TakeUpVigil(Action, NamedTuple('TakeUpVigil', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.TakeUpVigil'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_TakeUpVigil)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_GiveIronKey(Action, NamedTuple('GiveIronKey', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.GiveIronKey'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_GiveIronKey)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_StealKey(Action, NamedTuple('StealKey', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.StealKey'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_StealKey)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_OffendAldric(Action, NamedTuple('OffendAldric', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.OffendAldric'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_OffendAldric)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_ForgivePlayer(Action, NamedTuple('ForgivePlayer', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.ForgivePlayer'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_ForgivePlayer)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_AldricConfesses(Action, NamedTuple('AldricConfesses', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.AldricConfesses'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_AldricConfesses)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_ForgiveAldric(Action, NamedTuple('ForgiveAldric', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.ForgiveAldric'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_ForgiveAldric)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_CondemnAldric(Action, NamedTuple('CondemnAldric', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.CondemnAldric'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_CondemnAldric)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_EnlistAldric(Action, NamedTuple('EnlistAldric', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.EnlistAldric'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_EnlistAldric)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_RevealFountainHint(Action, NamedTuple('RevealFountainHint', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.RevealFountainHint'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_RevealFountainHint)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_RevealPassage(Action, NamedTuple('RevealPassage', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.RevealPassage'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_RevealPassage)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_RevealBrazierOrder(Action, NamedTuple('RevealBrazierOrder', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.RevealBrazierOrder'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_RevealBrazierOrder)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_HollowKnightRemembers(Action, NamedTuple('HollowKnightRemembers', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.HollowKnightRemembers'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_HollowKnightRemembers)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_NegotiateShadow(Action, NamedTuple('NegotiateShadow', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.NegotiateShadow'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_NegotiateShadow)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_AcknowledgeSacrifice(Action, NamedTuple('AcknowledgeSacrifice', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.AcknowledgeSacrifice'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_AcknowledgeSacrifice)
    def __hash__(self) -> int:
        return super().__hash__()


class State:
    @classmethod
    def default(cls, ):
        return lambda: State_State(Loc.default()(), int(0), _dafny.Seq({}), _dafny.Set({}), int(0), int(0), int(0), _dafny.Seq({}), _dafny.Set({}), Option.default()(), int(0))
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_State(self) -> bool:
        return isinstance(self, State_State)

class State_State(State, NamedTuple('State', [('loc', Any), ('health', Any), ('inv', Any), ('flags', Any), ('shadowHp', Any), ('knightHp', Any), ('guardiansHp', Any), ('lit', Any), ('read', Any), ('ending', Any), ('turn', Any)])):
    def __dafnystr__(self) -> str:
        return f'GameRules.State.State({_dafny.string_of(self.loc)}, {_dafny.string_of(self.health)}, {_dafny.string_of(self.inv)}, {_dafny.string_of(self.flags)}, {_dafny.string_of(self.shadowHp)}, {_dafny.string_of(self.knightHp)}, {_dafny.string_of(self.guardiansHp)}, {_dafny.string_of(self.lit)}, {_dafny.string_of(self.read)}, {_dafny.string_of(self.ending)}, {_dafny.string_of(self.turn)})'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, State_State) and self.loc == __o.loc and self.health == __o.health and self.inv == __o.inv and self.flags == __o.flags and self.shadowHp == __o.shadowHp and self.knightHp == __o.knightHp and self.guardiansHp == __o.guardiansHp and self.lit == __o.lit and self.read == __o.read and self.ending == __o.ending and self.turn == __o.turn
    def __hash__(self) -> int:
        return super().__hash__()

