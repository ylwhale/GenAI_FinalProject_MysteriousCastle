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
        return State_State(Loc_Gate(), default__.MAX__HEALTH, _dafny.SeqWithoutIsStrInference([]), _dafny.Set({}), default__.SHADOW__MAX__HP, _dafny.SeqWithoutIsStrInference([]), Option_None(), 0)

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
            return Loc_Crypt()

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
            return Flag_MetShadow()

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
            return Flag_CryptOpen()

    @staticmethod
    def DoorItem(d):
        source0_ = d
        if True:
            if source0_.is_CourtyardGate:
                return Item_IronKey()
        if True:
            if source0_.is_LibraryDoor:
                return Item_BrassKey()
        if True:
            return Item_Rune()

    @staticmethod
    def DoorSideA(d):
        source0_ = d
        if True:
            if source0_.is_CourtyardGate:
                return Loc_Gate()
        if True:
            return Loc_Courtyard()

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
            return Loc_Crypt()

    @staticmethod
    def DoorBetween(a, b):
        if (((a) == (Loc_Gate())) and ((b) == (Loc_Courtyard()))) or (((a) == (Loc_Courtyard())) and ((b) == (Loc_Gate()))):
            return Option_Some(Door_CourtyardGate())
        elif (((a) == (Loc_Library())) and ((b) == (Loc_Courtyard()))) or (((a) == (Loc_Courtyard())) and ((b) == (Loc_Library()))):
            return Option_Some(Door_LibraryDoor())
        elif (((a) == (Loc_Crypt())) and ((b) == (Loc_Courtyard()))) or (((a) == (Loc_Courtyard())) and ((b) == (Loc_Crypt()))):
            return Option_Some(Door_CryptSeal())
        elif True:
            return Option_None()

    @staticmethod
    def VisitFlag(l):
        source0_ = l
        if True:
            if source0_.is_Gate:
                return Option_None()
        if True:
            if source0_.is_Courtyard:
                return Option_Some(Flag_VisitedCourtyard())
        if True:
            if source0_.is_Library:
                return Option_Some(Flag_VisitedLibrary())
        if True:
            return Option_Some(Flag_VisitedCrypt())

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
            if source0_.is_RevealFountainHint:
                return Option_Some(Npc_Tomas())
        if True:
            if source0_.is_RevealBrazierOrder:
                return Option_Some(Npc_Elowen())
        if True:
            if source0_.is_NegotiateShadow:
                return Option_Some(Npc_Shadow())
        if True:
            if source0_.is_FightShadow:
                return Option_Some(Npc_Shadow())
        if True:
            return Option_None()

    @staticmethod
    def WorldAction(a):
        return ((((((((((a).is_TalkTo) or ((a).is_EnterArea)) or ((a).is_OpenDoor)) or ((a).is_SearchFountain)) or ((a).is_OpenChest)) or ((a).is_ReadBook)) or ((a).is_LightBrazier)) or ((a).is_TakeRune)) or ((a).is_DrinkPotion)) or ((a).is_FightShadow)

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
    def Inv(s):
        return ((((((((((((((((((((((((0) <= ((s).health)) and (((s).health) <= (default__.MAX__HEALTH))) and (((0) <= ((s).shadowHp)) and (((s).shadowHp) <= (default__.SHADOW__MAX__HP)))) and (default__.NoDup((s).inv))) and (not (((s).loc) == (Loc_Courtyard())) or (default__.F(s, Flag_GateOpen())))) and (not (((s).loc) == (Loc_Library())) or (default__.F(s, Flag_LibraryOpen())))) and (not (((s).loc) == (Loc_Crypt())) or (default__.F(s, Flag_CryptOpen())))) and (not (((((((default__.F(s, Flag_MetTomas())) or (default__.F(s, Flag_VisitedCourtyard()))) or (default__.F(s, Flag_TomasHint()))) or (default__.F(s, Flag_FountainSearched()))) or (default__.F(s, Flag_ChestOpened()))) or (default__.F(s, Flag_LibraryOpen()))) or (default__.F(s, Flag_CryptOpen()))) or (default__.F(s, Flag_GateOpen())))) and (not ((((default__.F(s, Flag_MetElowen())) or (default__.F(s, Flag_VisitedLibrary()))) or (default__.F(s, Flag_KnowsBrazierOrder()))) or (default__.F(s, Flag_ReliquaryOpen()))) or (default__.F(s, Flag_LibraryOpen())))) and (not ((default__.F(s, Flag_MetShadow())) or (default__.F(s, Flag_VisitedCrypt()))) or (default__.F(s, Flag_CryptOpen())))) and (not (default__.F(s, Flag_GateOpen())) or (default__.Has(s, Item_IronKey())))) and (not (default__.F(s, Flag_LibraryOpen())) or (default__.Has(s, Item_BrassKey())))) and (not (default__.F(s, Flag_CryptOpen())) or (default__.F(s, Flag_RuneTaken())))) and ((default__.Has(s, Item_IronKey())) == ((default__.F(s, Flag_KnightTrust())) or (default__.F(s, Flag_KeyStolen()))))) and ((default__.Has(s, Item_BrassKey())) == (default__.F(s, Flag_FountainSearched())))) and (not (default__.Has(s, Item_Potion())) or (default__.F(s, Flag_ChestOpened())))) and (not (default__.Has(s, Item_Rune())) or (default__.F(s, Flag_RuneTaken())))) and (not (default__.F(s, Flag_RuneTaken())) or (default__.F(s, Flag_ReliquaryOpen())))) and (((s).lit) <= (default__.SOLUTION))) and (not (default__.F(s, Flag_ReliquaryOpen())) or (((s).lit) == (default__.SOLUTION)))) and (not (((s).ending) == (Option_Some(Ending_Peaceful()))) or (((default__.F(s, Flag_KnightTrust())) and (default__.F(s, Flag_RuneTaken()))) and (not(default__.Has(s, Item_Rune())))))) and (not (((s).ending) == (Option_Some(Ending_CombatVictory()))) or (((s).shadowHp) == (0)))) and ((((s).ending) == (Option_Some(Ending_Defeat()))) == (((s).health) == (0)))) and (not (((s).shadowHp) == (0)) or (((s).ending) == (Option_Some(Ending_CombatVictory()))))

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
                    return (((d_1_area_) != ((s).loc)) and ((default__.DoorBetween((s).loc, d_1_area_)).is_Some)) and (default__.F(s, default__.DoorFlag((default__.DoorBetween((s).loc, d_1_area_)).value)))
            if True:
                if source0_.is_OpenDoor:
                    d_2_d_ = source0_.door
                    return (((((s).loc) == (default__.DoorSideA(d_2_d_))) or (((s).loc) == (default__.DoorSideB(d_2_d_)))) and (not(default__.F(s, default__.DoorFlag(d_2_d_))))) and (default__.Has(s, default__.DoorItem(d_2_d_)))
            if True:
                if source0_.is_SearchFountain:
                    return (((s).loc) == (Loc_Courtyard())) and (not(default__.F(s, Flag_FountainSearched())))
            if True:
                if source0_.is_OpenChest:
                    return (((s).loc) == (Loc_Courtyard())) and (not(default__.F(s, Flag_ChestOpened())))
            if True:
                if source0_.is_ReadBook:
                    return ((s).loc) == (Loc_Library())
            if True:
                if source0_.is_LightBrazier:
                    d_3_b_ = source0_.brazier
                    return ((((s).loc) == (Loc_Library())) and (not(default__.F(s, Flag_ReliquaryOpen())))) and ((d_3_b_) not in ((s).lit))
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
                if source0_.is_RevealFountainHint:
                    return (((s).loc) == (Loc_Courtyard())) and (not(default__.F(s, Flag_TomasHint())))
            if True:
                if source0_.is_RevealBrazierOrder:
                    return (((s).loc) == (Loc_Library())) and (not(default__.F(s, Flag_KnowsBrazierOrder())))
            if True:
                return (((s).loc) == (Loc_Crypt())) and (((s).shadowHp) > (0))

        return (((s).ending).is_None) and (lambda0_())

    @staticmethod
    def Do(s, a):
        source0_ = a
        if True:
            if source0_.is_TalkTo:
                d_0_n_ = source0_.npc
                d_1_dt__update__tmp_h0_ = s
                d_2_dt__update_hflags_h0_ = ((s).flags) | (_dafny.Set({default__.MetFlag(d_0_n_)}))
                return State_State((d_1_dt__update__tmp_h0_).loc, (d_1_dt__update__tmp_h0_).health, (d_1_dt__update__tmp_h0_).inv, d_2_dt__update_hflags_h0_, (d_1_dt__update__tmp_h0_).shadowHp, (d_1_dt__update__tmp_h0_).lit, (d_1_dt__update__tmp_h0_).ending, (d_1_dt__update__tmp_h0_).turn)
        if True:
            if source0_.is_EnterArea:
                d_3_area_ = source0_.area
                d_4_dt__update__tmp_h1_ = s
                d_5_dt__update_hflags_h1_ = (((s).flags) | (_dafny.Set({(default__.VisitFlag(d_3_area_)).value})) if (default__.VisitFlag(d_3_area_)).is_Some else (s).flags)
                d_6_dt__update_hloc_h0_ = d_3_area_
                return State_State(d_6_dt__update_hloc_h0_, (d_4_dt__update__tmp_h1_).health, (d_4_dt__update__tmp_h1_).inv, d_5_dt__update_hflags_h1_, (d_4_dt__update__tmp_h1_).shadowHp, (d_4_dt__update__tmp_h1_).lit, (d_4_dt__update__tmp_h1_).ending, (d_4_dt__update__tmp_h1_).turn)
        if True:
            if source0_.is_OpenDoor:
                d_7_d_ = source0_.door
                d_8_dt__update__tmp_h2_ = s
                d_9_dt__update_hflags_h2_ = ((s).flags) | (_dafny.Set({default__.DoorFlag(d_7_d_)}))
                return State_State((d_8_dt__update__tmp_h2_).loc, (d_8_dt__update__tmp_h2_).health, (d_8_dt__update__tmp_h2_).inv, d_9_dt__update_hflags_h2_, (d_8_dt__update__tmp_h2_).shadowHp, (d_8_dt__update__tmp_h2_).lit, (d_8_dt__update__tmp_h2_).ending, (d_8_dt__update__tmp_h2_).turn)
        if True:
            if source0_.is_SearchFountain:
                d_10_dt__update__tmp_h3_ = s
                d_11_dt__update_hinv_h0_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_BrassKey()]))
                d_12_dt__update_hflags_h3_ = ((s).flags) | (_dafny.Set({Flag_FountainSearched()}))
                return State_State((d_10_dt__update__tmp_h3_).loc, (d_10_dt__update__tmp_h3_).health, d_11_dt__update_hinv_h0_, d_12_dt__update_hflags_h3_, (d_10_dt__update__tmp_h3_).shadowHp, (d_10_dt__update__tmp_h3_).lit, (d_10_dt__update__tmp_h3_).ending, (d_10_dt__update__tmp_h3_).turn)
        if True:
            if source0_.is_OpenChest:
                d_13_dt__update__tmp_h4_ = s
                d_14_dt__update_hinv_h1_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_Potion()]))
                d_15_dt__update_hflags_h4_ = ((s).flags) | (_dafny.Set({Flag_ChestOpened()}))
                return State_State((d_13_dt__update__tmp_h4_).loc, (d_13_dt__update__tmp_h4_).health, d_14_dt__update_hinv_h1_, d_15_dt__update_hflags_h4_, (d_13_dt__update__tmp_h4_).shadowHp, (d_13_dt__update__tmp_h4_).lit, (d_13_dt__update__tmp_h4_).ending, (d_13_dt__update__tmp_h4_).turn)
        if True:
            if source0_.is_ReadBook:
                d_16_b_ = source0_.book
                if (d_16_b_) == (Book_VigilVerse()):
                    d_17_dt__update__tmp_h5_ = s
                    d_18_dt__update_hflags_h5_ = ((s).flags) | (_dafny.Set({Flag_KnowsBrazierOrder()}))
                    return State_State((d_17_dt__update__tmp_h5_).loc, (d_17_dt__update__tmp_h5_).health, (d_17_dt__update__tmp_h5_).inv, d_18_dt__update_hflags_h5_, (d_17_dt__update__tmp_h5_).shadowHp, (d_17_dt__update__tmp_h5_).lit, (d_17_dt__update__tmp_h5_).ending, (d_17_dt__update__tmp_h5_).turn)
                elif True:
                    return s
        if True:
            if source0_.is_LightBrazier:
                d_19_b_ = source0_.brazier
                d_20_attempt_ = ((s).lit) + (_dafny.SeqWithoutIsStrInference([d_19_b_]))
                if not((d_20_attempt_) <= (default__.SOLUTION)):
                    d_21_dt__update__tmp_h6_ = s
                    d_22_dt__update_hlit_h0_ = _dafny.SeqWithoutIsStrInference([])
                    return State_State((d_21_dt__update__tmp_h6_).loc, (d_21_dt__update__tmp_h6_).health, (d_21_dt__update__tmp_h6_).inv, (d_21_dt__update__tmp_h6_).flags, (d_21_dt__update__tmp_h6_).shadowHp, d_22_dt__update_hlit_h0_, (d_21_dt__update__tmp_h6_).ending, (d_21_dt__update__tmp_h6_).turn)
                elif (d_20_attempt_) == (default__.SOLUTION):
                    d_23_dt__update__tmp_h7_ = s
                    d_24_dt__update_hflags_h6_ = ((s).flags) | (_dafny.Set({Flag_ReliquaryOpen()}))
                    d_25_dt__update_hlit_h1_ = d_20_attempt_
                    return State_State((d_23_dt__update__tmp_h7_).loc, (d_23_dt__update__tmp_h7_).health, (d_23_dt__update__tmp_h7_).inv, d_24_dt__update_hflags_h6_, (d_23_dt__update__tmp_h7_).shadowHp, d_25_dt__update_hlit_h1_, (d_23_dt__update__tmp_h7_).ending, (d_23_dt__update__tmp_h7_).turn)
                elif True:
                    d_26_dt__update__tmp_h8_ = s
                    d_27_dt__update_hlit_h2_ = d_20_attempt_
                    return State_State((d_26_dt__update__tmp_h8_).loc, (d_26_dt__update__tmp_h8_).health, (d_26_dt__update__tmp_h8_).inv, (d_26_dt__update__tmp_h8_).flags, (d_26_dt__update__tmp_h8_).shadowHp, d_27_dt__update_hlit_h2_, (d_26_dt__update__tmp_h8_).ending, (d_26_dt__update__tmp_h8_).turn)
        if True:
            if source0_.is_TakeRune:
                d_28_dt__update__tmp_h9_ = s
                d_29_dt__update_hinv_h2_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_Rune()]))
                d_30_dt__update_hflags_h7_ = ((s).flags) | (_dafny.Set({Flag_RuneTaken()}))
                return State_State((d_28_dt__update__tmp_h9_).loc, (d_28_dt__update__tmp_h9_).health, d_29_dt__update_hinv_h2_, d_30_dt__update_hflags_h7_, (d_28_dt__update__tmp_h9_).shadowHp, (d_28_dt__update__tmp_h9_).lit, (d_28_dt__update__tmp_h9_).ending, (d_28_dt__update__tmp_h9_).turn)
        if True:
            if source0_.is_DrinkPotion:
                d_31_dt__update__tmp_h10_ = s
                d_32_dt__update_hhealth_h0_ = default__.Min(default__.MAX__HEALTH, ((s).health) + (default__.POTION__HEAL))
                d_33_dt__update_hinv_h3_ = default__.Remove((s).inv, Item_Potion())
                return State_State((d_31_dt__update__tmp_h10_).loc, d_32_dt__update_hhealth_h0_, d_33_dt__update_hinv_h3_, (d_31_dt__update__tmp_h10_).flags, (d_31_dt__update__tmp_h10_).shadowHp, (d_31_dt__update__tmp_h10_).lit, (d_31_dt__update__tmp_h10_).ending, (d_31_dt__update__tmp_h10_).turn)
        if True:
            if source0_.is_FightShadow:
                d_34_hp_ = default__.Max(0, ((s).shadowHp) - (default__.PLAYER__ATTACK))
                if (d_34_hp_) > (0):
                    d_35_dt__update__tmp_h11_ = s
                    d_36_dt__update_hhealth_h1_ = default__.Max(0, ((s).health) - (default__.SHADOW__ATTACK))
                    d_37_dt__update_hshadowHp_h0_ = d_34_hp_
                    return State_State((d_35_dt__update__tmp_h11_).loc, d_36_dt__update_hhealth_h1_, (d_35_dt__update__tmp_h11_).inv, (d_35_dt__update__tmp_h11_).flags, d_37_dt__update_hshadowHp_h0_, (d_35_dt__update__tmp_h11_).lit, (d_35_dt__update__tmp_h11_).ending, (d_35_dt__update__tmp_h11_).turn)
                elif True:
                    d_38_dt__update__tmp_h12_ = s
                    d_39_dt__update_hshadowHp_h1_ = d_34_hp_
                    return State_State((d_38_dt__update__tmp_h12_).loc, (d_38_dt__update__tmp_h12_).health, (d_38_dt__update__tmp_h12_).inv, (d_38_dt__update__tmp_h12_).flags, d_39_dt__update_hshadowHp_h1_, (d_38_dt__update__tmp_h12_).lit, (d_38_dt__update__tmp_h12_).ending, (d_38_dt__update__tmp_h12_).turn)
        if True:
            if source0_.is_GiveIronKey:
                d_40_dt__update__tmp_h13_ = s
                d_41_dt__update_hflags_h8_ = ((s).flags) | (_dafny.Set({Flag_KnightTrust()}))
                d_42_dt__update_hinv_h4_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_IronKey()]))
                return State_State((d_40_dt__update__tmp_h13_).loc, (d_40_dt__update__tmp_h13_).health, d_42_dt__update_hinv_h4_, d_41_dt__update_hflags_h8_, (d_40_dt__update__tmp_h13_).shadowHp, (d_40_dt__update__tmp_h13_).lit, (d_40_dt__update__tmp_h13_).ending, (d_40_dt__update__tmp_h13_).turn)
        if True:
            if source0_.is_StealKey:
                d_43_dt__update__tmp_h14_ = s
                d_44_dt__update_hhealth_h2_ = default__.Max(0, ((s).health) - (default__.STEAL__DAMAGE))
                d_45_dt__update_hflags_h9_ = ((s).flags) | (_dafny.Set({Flag_KeyStolen(), Flag_AldricOffended()}))
                d_46_dt__update_hinv_h5_ = ((s).inv) + (_dafny.SeqWithoutIsStrInference([Item_IronKey()]))
                return State_State((d_43_dt__update__tmp_h14_).loc, d_44_dt__update_hhealth_h2_, d_46_dt__update_hinv_h5_, d_45_dt__update_hflags_h9_, (d_43_dt__update__tmp_h14_).shadowHp, (d_43_dt__update__tmp_h14_).lit, (d_43_dt__update__tmp_h14_).ending, (d_43_dt__update__tmp_h14_).turn)
        if True:
            if source0_.is_OffendAldric:
                d_47_dt__update__tmp_h15_ = s
                d_48_dt__update_hflags_h10_ = ((s).flags) | (_dafny.Set({Flag_AldricOffended()}))
                return State_State((d_47_dt__update__tmp_h15_).loc, (d_47_dt__update__tmp_h15_).health, (d_47_dt__update__tmp_h15_).inv, d_48_dt__update_hflags_h10_, (d_47_dt__update__tmp_h15_).shadowHp, (d_47_dt__update__tmp_h15_).lit, (d_47_dt__update__tmp_h15_).ending, (d_47_dt__update__tmp_h15_).turn)
        if True:
            if source0_.is_ForgivePlayer:
                d_49_f_ = ((s).flags) - (_dafny.Set({Flag_AldricOffended()}))
                d_50_dt__update__tmp_h16_ = s
                d_51_dt__update_hflags_h11_ = ((d_49_f_) | (_dafny.Set({Flag_KnightTrust()})) if ((Flag_KeyStolen()) in ((s).flags)) and ((Flag_KnightTrust()) not in ((s).flags)) else d_49_f_)
                return State_State((d_50_dt__update__tmp_h16_).loc, (d_50_dt__update__tmp_h16_).health, (d_50_dt__update__tmp_h16_).inv, d_51_dt__update_hflags_h11_, (d_50_dt__update__tmp_h16_).shadowHp, (d_50_dt__update__tmp_h16_).lit, (d_50_dt__update__tmp_h16_).ending, (d_50_dt__update__tmp_h16_).turn)
        if True:
            if source0_.is_RevealFountainHint:
                d_52_dt__update__tmp_h17_ = s
                d_53_dt__update_hflags_h12_ = ((s).flags) | (_dafny.Set({Flag_TomasHint()}))
                return State_State((d_52_dt__update__tmp_h17_).loc, (d_52_dt__update__tmp_h17_).health, (d_52_dt__update__tmp_h17_).inv, d_53_dt__update_hflags_h12_, (d_52_dt__update__tmp_h17_).shadowHp, (d_52_dt__update__tmp_h17_).lit, (d_52_dt__update__tmp_h17_).ending, (d_52_dt__update__tmp_h17_).turn)
        if True:
            if source0_.is_RevealBrazierOrder:
                d_54_dt__update__tmp_h18_ = s
                d_55_dt__update_hflags_h13_ = ((s).flags) | (_dafny.Set({Flag_KnowsBrazierOrder()}))
                return State_State((d_54_dt__update__tmp_h18_).loc, (d_54_dt__update__tmp_h18_).health, (d_54_dt__update__tmp_h18_).inv, d_55_dt__update_hflags_h13_, (d_54_dt__update__tmp_h18_).shadowHp, (d_54_dt__update__tmp_h18_).lit, (d_54_dt__update__tmp_h18_).ending, (d_54_dt__update__tmp_h18_).turn)
        if True:
            if (default__.F(s, Flag_KnightTrust())) and (default__.Has(s, Item_Rune())):
                d_56_dt__update__tmp_h19_ = s
                d_57_dt__update_hending_h0_ = Option_Some(Ending_Peaceful())
                d_58_dt__update_hinv_h6_ = default__.Remove((s).inv, Item_Rune())
                return State_State((d_56_dt__update__tmp_h19_).loc, (d_56_dt__update__tmp_h19_).health, d_58_dt__update_hinv_h6_, (d_56_dt__update__tmp_h19_).flags, (d_56_dt__update__tmp_h19_).shadowHp, (d_56_dt__update__tmp_h19_).lit, d_57_dt__update_hending_h0_, (d_56_dt__update__tmp_h19_).turn)
            elif True:
                d_59_dt__update__tmp_h20_ = s
                d_60_dt__update_hhealth_h3_ = default__.Max(0, ((s).health) - (default__.FAILED__PEACE__DAMAGE))
                return State_State((d_59_dt__update__tmp_h20_).loc, d_60_dt__update_hhealth_h3_, (d_59_dt__update__tmp_h20_).inv, (d_59_dt__update__tmp_h20_).flags, (d_59_dt__update__tmp_h20_).shadowHp, (d_59_dt__update__tmp_h20_).lit, (d_59_dt__update__tmp_h20_).ending, (d_59_dt__update__tmp_h20_).turn)

    @staticmethod
    def Finish(s):
        if ((s).health) <= (0):
            d_0_dt__update__tmp_h0_ = s
            d_1_dt__update_hending_h0_ = Option_Some(Ending_Defeat())
            d_2_dt__update_hhealth_h0_ = 0
            return State_State((d_0_dt__update__tmp_h0_).loc, d_2_dt__update_hhealth_h0_, (d_0_dt__update__tmp_h0_).inv, (d_0_dt__update__tmp_h0_).flags, (d_0_dt__update__tmp_h0_).shadowHp, (d_0_dt__update__tmp_h0_).lit, d_1_dt__update_hending_h0_, (d_0_dt__update__tmp_h0_).turn)
        elif ((s).ending) == (Option_Some(Ending_Peaceful())):
            return s
        elif ((s).shadowHp) <= (0):
            d_3_dt__update__tmp_h1_ = s
            d_4_dt__update_hending_h1_ = Option_Some(Ending_CombatVictory())
            d_5_dt__update_hshadowHp_h0_ = 0
            return State_State((d_3_dt__update__tmp_h1_).loc, (d_3_dt__update__tmp_h1_).health, (d_3_dt__update__tmp_h1_).inv, (d_3_dt__update__tmp_h1_).flags, d_5_dt__update_hshadowHp_h0_, (d_3_dt__update__tmp_h1_).lit, d_4_dt__update_hending_h1_, (d_3_dt__update__tmp_h1_).turn)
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
                            return State_State((d_0_dt__update__tmp_h0_).loc, (d_0_dt__update__tmp_h0_).health, (d_0_dt__update__tmp_h0_).inv, (d_0_dt__update__tmp_h0_).flags, (d_0_dt__update__tmp_h0_).shadowHp, (d_0_dt__update__tmp_h0_).lit, (d_0_dt__update__tmp_h0_).ending, d_1_dt__update_hturn_h0_)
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
                return Flag_KnightTrust()
        if True:
            if source0_.is_BrassKey:
                return Flag_FountainSearched()
        if True:
            if source0_.is_Potion:
                return Flag_ChestOpened()
        if True:
            return Flag_RuneTaken()

    @staticmethod
    def AllPlayer(steps):
        def lambda0_(forall_var_0_):
            d_0_k_: int = forall_var_0_
            return not (((0) <= (d_0_k_)) and ((d_0_k_) < (len(steps)))) or ((((steps)[d_0_k_])[0]) == (Actor_Player()))

        return _dafny.quantifier(_dafny.IntegerRange(0, len(steps)), True, lambda0_)

    @staticmethod
    def PeacefulRoute():
        return _dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_TalkTo(Npc_Aldric())), (Actor_NpcActor(Npc_Aldric()), Action_GiveIronKey()), (Actor_Player(), Action_OpenDoor(Door_CourtyardGate())), (Actor_Player(), Action_EnterArea(Loc_Courtyard())), (Actor_Player(), Action_OpenChest()), (Actor_NpcActor(Npc_Tomas()), Action_RevealFountainHint()), (Actor_Player(), Action_SearchFountain()), (Actor_Player(), Action_OpenDoor(Door_LibraryDoor())), (Actor_Player(), Action_EnterArea(Loc_Library())), (Actor_NpcActor(Npc_Elowen()), Action_RevealBrazierOrder()), (Actor_Player(), Action_LightBrazier(Brazier_Sun())), (Actor_Player(), Action_LightBrazier(Brazier_Moon())), (Actor_Player(), Action_LightBrazier(Brazier_Star())), (Actor_Player(), Action_TakeRune()), (Actor_Player(), Action_EnterArea(Loc_Courtyard())), (Actor_Player(), Action_OpenDoor(Door_CryptSeal())), (Actor_Player(), Action_EnterArea(Loc_Crypt())), (Actor_NpcActor(Npc_Shadow()), Action_NegotiateShadow())])

    @staticmethod
    def CombatRoute():
        return (_dafny.SeqWithoutIsStrInference((default__.PeacefulRoute())[:17:])) + (_dafny.SeqWithoutIsStrInference([(Actor_Player(), Action_FightShadow()), (Actor_Player(), Action_FightShadow()), (Actor_Player(), Action_FightShadow())]))

    @_dafny.classproperty
    def SOLUTION(instance):
        return _dafny.SeqWithoutIsStrInference([Brazier_Sun(), Brazier_Moon(), Brazier_Star()])
    @_dafny.classproperty
    def MAX__HEALTH(instance):
        return 100
    @_dafny.classproperty
    def SHADOW__MAX__HP(instance):
        return 60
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
    def STEAL__DAMAGE(instance):
        return 10
    @_dafny.classproperty
    def FAILED__PEACE__DAMAGE(instance):
        return 15

class Loc:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Loc_Gate(), Loc_Courtyard(), Loc_Library(), Loc_Crypt()]
    @classmethod
    def default(cls, ):
        return lambda: Loc_Gate()
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_Gate(self) -> bool:
        return isinstance(self, Loc_Gate)
    @property
    def is_Courtyard(self) -> bool:
        return isinstance(self, Loc_Courtyard)
    @property
    def is_Library(self) -> bool:
        return isinstance(self, Loc_Library)
    @property
    def is_Crypt(self) -> bool:
        return isinstance(self, Loc_Crypt)

class Loc_Gate(Loc, NamedTuple('Gate', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.Gate'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_Gate)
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

class Loc_Crypt(Loc, NamedTuple('Crypt', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Loc.Crypt'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Loc_Crypt)
    def __hash__(self) -> int:
        return super().__hash__()


class Item:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Item_IronKey(), Item_BrassKey(), Item_Potion(), Item_Rune()]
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


class Npc:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Npc_Aldric(), Npc_Tomas(), Npc_Elowen(), Npc_Shadow()]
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


class Door:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Door_CourtyardGate(), Door_LibraryDoor(), Door_CryptSeal()]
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
    def is_CryptSeal(self) -> bool:
        return isinstance(self, Door_CryptSeal)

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

class Door_CryptSeal(Door, NamedTuple('CryptSeal', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Door.CryptSeal'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Door_CryptSeal)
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
        return [Book_Chronicle(), Book_HollowNight(), Book_VigilVerse()]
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


class Ending:
    @_dafny.classproperty
    def AllSingletonConstructors(cls):
        return [Ending_Peaceful(), Ending_CombatVictory(), Ending_Defeat()]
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
        return [Flag_MetAldric(), Flag_MetTomas(), Flag_MetElowen(), Flag_MetShadow(), Flag_KnightTrust(), Flag_KeyStolen(), Flag_GateOpen(), Flag_VisitedCourtyard(), Flag_TomasHint(), Flag_FountainSearched(), Flag_ChestOpened(), Flag_LibraryOpen(), Flag_VisitedLibrary(), Flag_KnowsBrazierOrder(), Flag_ReliquaryOpen(), Flag_RuneTaken(), Flag_CryptOpen(), Flag_VisitedCrypt(), Flag_AldricOffended()]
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
    def is_CryptOpen(self) -> bool:
        return isinstance(self, Flag_CryptOpen)
    @property
    def is_VisitedCrypt(self) -> bool:
        return isinstance(self, Flag_VisitedCrypt)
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

class Flag_CryptOpen(Flag, NamedTuple('CryptOpen', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.CryptOpen'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_CryptOpen)
    def __hash__(self) -> int:
        return super().__hash__()

class Flag_VisitedCrypt(Flag, NamedTuple('VisitedCrypt', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Flag.VisitedCrypt'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Flag_VisitedCrypt)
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
    def is_RevealFountainHint(self) -> bool:
        return isinstance(self, Action_RevealFountainHint)
    @property
    def is_RevealBrazierOrder(self) -> bool:
        return isinstance(self, Action_RevealBrazierOrder)
    @property
    def is_NegotiateShadow(self) -> bool:
        return isinstance(self, Action_NegotiateShadow)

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

class Action_RevealFountainHint(Action, NamedTuple('RevealFountainHint', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.RevealFountainHint'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_RevealFountainHint)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_RevealBrazierOrder(Action, NamedTuple('RevealBrazierOrder', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.RevealBrazierOrder'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_RevealBrazierOrder)
    def __hash__(self) -> int:
        return super().__hash__()

class Action_NegotiateShadow(Action, NamedTuple('NegotiateShadow', [])):
    def __dafnystr__(self) -> str:
        return f'GameRules.Action.NegotiateShadow'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, Action_NegotiateShadow)
    def __hash__(self) -> int:
        return super().__hash__()


class State:
    @classmethod
    def default(cls, ):
        return lambda: State_State(Loc.default()(), int(0), _dafny.Seq({}), _dafny.Set({}), int(0), _dafny.Seq({}), Option.default()(), int(0))
    def __ne__(self, __o: object) -> bool:
        return not self.__eq__(__o)
    @property
    def is_State(self) -> bool:
        return isinstance(self, State_State)

class State_State(State, NamedTuple('State', [('loc', Any), ('health', Any), ('inv', Any), ('flags', Any), ('shadowHp', Any), ('lit', Any), ('ending', Any), ('turn', Any)])):
    def __dafnystr__(self) -> str:
        return f'GameRules.State.State({_dafny.string_of(self.loc)}, {_dafny.string_of(self.health)}, {_dafny.string_of(self.inv)}, {_dafny.string_of(self.flags)}, {_dafny.string_of(self.shadowHp)}, {_dafny.string_of(self.lit)}, {_dafny.string_of(self.ending)}, {_dafny.string_of(self.turn)})'
    def __eq__(self, __o: object) -> bool:
        return isinstance(__o, State_State) and self.loc == __o.loc and self.health == __o.health and self.inv == __o.inv and self.flags == __o.flags and self.shadowHp == __o.shadowHp and self.lit == __o.lit and self.ending == __o.ending and self.turn == __o.turn
    def __hash__(self) -> int:
        return super().__hash__()

