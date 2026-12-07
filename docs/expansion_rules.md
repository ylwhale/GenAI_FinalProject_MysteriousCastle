# Rules contract for the three-level expansion (v3)

The source of truth for the engine (`backend/engine`), the Dafny model (`verification/`), the dialogue policy (`backend/ai`) and the client (`godot/`). SPEC.md §2.3–§2.6 summarises it.

All ids are final. Existing ids are kept where the meaning is kept.

## Locations (id, display name, level, neighbours)
Level I, ground floor (floor y = 0):
- castle_gate  "Castle Entrance"     L1  neighbours: courtyard [door courtyard_gate], barracks
- barracks     "Guard Barracks"      L1  neighbours: castle_gate
- courtyard    "Central Courtyard"   L1  neighbours: castle_gate [courtyard_gate], library [library_door], chapel, east_stair [stair_seal]
- library      "Great Library"       L1  neighbours: courtyard [library_door]
- chapel       "Abandoned Chapel"    L1  neighbours: courtyard, catacombs [chapel_trapdoor]
- east_stair   "Eastern Staircase"   L1  neighbours: courtyard [stair_seal], royal_gallery
Level II, upper floor (floor y = 9):
- royal_gallery    "Royal Galleries"    L2  neighbours: east_stair, royal_hall, alchemy_lab, hall_of_memories, throne_room
- royal_hall       "Royal Hall"         L2  neighbours: royal_gallery, bedchamber
- bedchamber       "Royal Bedchamber"   L2  neighbours: royal_hall
- alchemy_lab      "Alchemy Laboratory" L2  neighbours: royal_gallery
- hall_of_memories "Hall of Memories"   L2  neighbours: royal_gallery
- throne_room      "Throne Room"        L2  neighbours: royal_gallery, hidden_stair [hidden_door]
- hidden_stair     "Hidden Staircase"   L2  neighbours: throne_room [hidden_door], catacombs
Level III, underground (floor y = -9):
- catacombs      "Ancient Catacombs"      L3  neighbours: hidden_stair, chapel [chapel_trapdoor], lost_souls, guardians_hall
- lost_souls     "Chamber of Lost Souls"  L3  neighbours: catacombs
- guardians_hall "Hall of Guardians"      L3  neighbours: catacombs, crypt [prison_gate]
- crypt          "Corvin's Prison"        L3  neighbours: guardians_hall [prison_gate], heart_chamber [heart_door]
- heart_chamber  "Heart of Dawn Chamber"  L3  neighbours: crypt [heart_door]
Start location: castle_gate.

## Doors (id, between, flag, opening rule)
- courtyard_gate  castle_gate|courtyard  gate_open      requires item iron_key (unchanged)
- library_door    courtyard|library      library_open   requires item brass_key (unchanged)
- stair_seal      courtyard|east_stair   stair_open     requires item magical_rune (the sun seal; replaces the old crypt_seal). Its open message is followed by the scripted voice line (effects.voice).
- hidden_door     throne_room|hidden_stair  hidden_open requires items isolde_journal, memory_crystal, royal_decree AND an Aldric verdict (aldric_forgiven or aldric_condemned or aldric_enlisted). May only be opened from throne_room.
- chapel_trapdoor chapel|catacombs       shortcut_open  may only be opened from catacombs (a lever); no item.
- prison_gate     guardians_hall|crypt   prison_open    requires guardians_overcome. May only be opened from guardians_hall.
- heart_door      crypt|heart_chamber    heart_open     requires shadow_hp == 0 OR (seal_truth AND seal_courage). May only be opened from crypt.
The old door crypt_seal (courtyard|crypt) and the flag crypt_open are removed (old saves are migrated, see Saves).
Doors never close (flags monotonic).

## Items (id, name, single source)
- iron_key "Iron Key" (Aldric: give_iron_key or steal_key) unchanged
- brass_key "Brass Library Key" (search_fountain) unchanged
- healing_potion "Healing Potion" (open_chest OR search_shelf in alchemy_lab; at most one held at a time because items are unique; each source gives it once)
- magical_rune "Rune of Dawn" (take_rune) unchanged; consumed only by the peaceful ending
- isolde_journal "Isolde's Journal" (search_desk) – evidence fragment I, never removed
- memory_crystal "Memory Crystal" (use_reagent with the right vial) – evidence fragment II, never removed
- royal_decree "Royal Decree" (take_decree) – evidence fragment III, never removed

## Documents (books): id, title, location, effect when read
Readable with read_book only in their location:
- chronicle "Chronicle of Morvane" (library): official account blaming Corvin. Note book:chronicle.
- hollow_night "A Hidden Account of the Hollow Night" (library): Elowen's account, Corvin bound the darkness. Note book:hollow_night.
- vigil_verse "The Vigil Verse" (library): sets knows_brazier_order (unchanged)
- guard_roll "Roll of the Morvane Guard" (barracks): sets knows_knight_name (Captain Sir Gareth Vane)
- guard_oath "Oath of the Morvane Guard" (barracks): sets knows_guard_oath
- watch_log "Sir Aldric's Watch Log" (barracks): flavour, hints that Aldric barred the crypt on the council's order
- book_of_the_lost "Book of the Lost" (chapel): sets knows_lost_names (Bran the mason, Maelis the healer, Edwin the page)
- isolde_portrait "Portrait of Lady Isolde" (royal_hall): sets read_portrait (the inscription tells where the desk opens)
- lab_notes "The Alchemist's Notes" (alchemy_lab): sets knows_reagent (silver vial, "tears of the moon")
Readable anywhere once held: isolde_journal, memory_crystal is not a book, royal_decree (read_book with book = the item id requires the item in the inventory; no flag).
found_contradiction is set (by read_book) as soon as both chronicle and hollow_night have been read.

## State (GameState) additions
- flags (all monotonic False -> True except the mood flag aldric_offended):
  met_hollow_knight, visited_<every new location> (visited_barracks, visited_chapel, visited_east_stair, visited_royal_gallery, visited_royal_hall, visited_bedchamber, visited_alchemy_lab, visited_hall_of_memories, visited_throne_room, visited_hidden_stair, visited_catacombs, visited_lost_souls, visited_guardians_hall, visited_heart_chamber; visited_courtyard/library/crypt kept),
  stair_open, hidden_open, shortcut_open, prison_open, heart_open,
  found_contradiction, knows_knight_name, knows_guard_oath, knows_lost_names, read_portrait, knows_reagent,
  desk_searched, crystal_awakened, shelf_searched, memory_seen, decree_taken,
  hollow_knight_redeemed, aldric_confessed, aldric_forgiven, aldric_condemned, aldric_enlisted, tomas_passage_hint,
  oath_recited, guardians_overcome, souls_remembered, corvin_understood,
  seal_truth, seal_courage, seal_mercy, heart_destroyed, vigil_taken.
  Removed: crypt_open.
- knight_hp: int in [0, 60], starts 60 (the Hollow Knight)
- guardians_hp: int in [0, 40], starts 40 (the two stone guardians share one pool)
- endings: peaceful_victory, combat_victory, eternal_guardian, defeat
- constants: HOLLOW_KNIGHT_MAX_HP 60, KNIGHT_ATTACK 12, GUARDIANS_MAX_HP 40, GUARDIAN_ATTACK 10, REAGENT_DAMAGE 10; PLAYER_ATTACK 20, SHADOW_ATTACK 15, FAILED_PEACE_DAMAGE 15, POTION_HEAL 30, STEAL_DAMAGE 10 unchanged.

## World actions (actor = player)
Unchanged: talk_to, enter_area, open_door (rules above), search_fountain, open_chest, light_brazier, take_rune, drink_potion, fight_shadow (now: does not end the game when the Shadow falls; see endings).
- read_book(book): as above.
- search_desk: at bedchamber; requires read_portrait; once -> desk_searched, +isolde_journal. Without read_portrait: rejected "the desk's drawers hold nothing but dust" (reason needs_clue).
- use_reagent(vial in {silver, crimson, violet}): at alchemy_lab; requires not crystal_awakened. silver -> crystal_awakened, +memory_crystal. Other vial -> REAGENT_DAMAGE to health, no flag (may be retried).
- search_shelf: at alchemy_lab; once -> shelf_searched, +healing_potion; rejected if the player already holds a potion (reason not_needed) so the second potion is not lost.
- view_memory: at hall_of_memories; requires memory_crystal; once -> memory_seen. Effects carry the memory text.
- fight_hollow_knight: at throne_room; requires knight_hp > 0 and not hollow_knight_redeemed. knight_hp -= 20 (floor 0); if still > 0 the Knight strikes back KNIGHT_ATTACK. Swing numbers as fight_shadow.
- take_decree: at throne_room; requires (knight_hp == 0 or hollow_knight_redeemed) and not decree_taken -> decree_taken, +royal_decree.
- fight_guardians: at guardians_hall; requires guardians_hp > 0 and not guardians_overcome. guardians_hp -= 20; if > 0 they strike back GUARDIAN_ATTACK; at 0 -> guardians_overcome. Swing numbers.
- recite_oath: at guardians_hall; requires knows_guard_oath and not guardians_overcome -> oath_recited, guardians_overcome (no damage dealt).
- remember_souls: at lost_souls; requires knows_lost_names; once -> souls_remembered.
- activate_seal(seal in {truth, courage, mercy}, answer?):
  - truth: at catacombs; requires isolde_journal, memory_crystal, royal_decree held, memory_seen, and answer == "council" (choices: "corvin", "council", "aldric"). A wrong or missing answer is rejected (reason wrong_answer), no damage.
  - courage: at guardians_hall; requires guardians_overcome.
  - mercy: at lost_souls; requires souls_remembered AND corvin_understood AND mercy_shown, where mercy_shown := hollow_knight_redeemed OR aldric_forgiven OR aldric_enlisted.
  - each seal once (already_done).
- destroy_heart: at heart_chamber; requires shadow_hp == 0 -> heart_destroyed, ending combat_victory.
- take_up_vigil: at heart_chamber; requires seal_truth, seal_courage, corvin_understood, shadow_hp > 0 -> vigil_taken, ending eternal_guardian. (The client asks for an explicit confirmation before sending it.)

## NPC actions (actor = the owning NPC, proposed by the dialogue workflow)
Unchanged: give_iron_key, steal_key, forgive_player, offend_aldric (aldric); reveal_fountain_hint (tomas); reveal_brazier_order (elowen); fight_shadow (shadow, via the attack intent).
- aldric_confesses (aldric): at castle_gate; requires isolde_journal, memory_crystal, royal_decree held and not aldric_confessed -> aldric_confessed.
- forgive_aldric / condemn_aldric / enlist_aldric (aldric): at castle_gate; require aldric_confessed and no verdict yet -> aldric_forgiven / aldric_condemned / aldric_enlisted. enlist_aldric also sets knows_guard_oath ("he teaches you the Oath of the Guard"). Consequential (confirmation required).
- reveal_passage (tomas): at courtyard; requires royal_decree held and not tomas_passage_hint -> tomas_passage_hint, note hint:hidden_stair.
- hollow_knight_remembers (hollow_knight): at throne_room; requires knight_hp > 0 and not redeemed. If knows_knight_name and memory_seen -> hollow_knight_redeemed. Otherwise no state change except the turn (outcome ok=false? NO: the action is rejected with reason needs_evidence and a message; nothing changes).
- fight_hollow_knight is also proposable by hollow_knight for the attack intent (like fight_shadow by the shadow).
- acknowledge_sacrifice (shadow): at crypt; requires shadow_hp > 0, memory_seen, not corvin_understood -> corvin_understood. Without memory_seen: rejected needs_evidence.
- negotiate_shadow (shadow): at crypt; requires shadow_hp > 0. Succeeds iff seal_truth AND seal_courage AND seal_mercy AND magical_rune held -> rune removed, ending peaceful_victory. Otherwise the Shadow strikes for FAILED_PEACE_DAMAGE (unchanged mechanic) with a message naming what is missing (no dawn / the seals are dark).

## Endings
- peaceful_victory "The Dawn of Redemption": only via negotiate_shadow as above.
- combat_victory "Victory at a Cost": only via destroy_heart (shadow_hp == 0 first). shadow_hp reaching 0 no longer ends the game by itself; it opens the way (heart_door may then be opened).
- eternal_guardian "The Eternal Guardian": only via take_up_vigil.
- defeat: health 0 (any action that reduces health), unchanged.
No actions after an ending (unchanged).

## Invariants (check_invariants), in addition to the unchanged ones
Reachability: courtyard and every location behind it requires gate_open; library requires library_open; east_stair and every Level II/III location requires stair_open; hidden_stair and every Level III location requires hidden_open; crypt and heart_chamber require prison_open; heart_chamber requires heart_open. (The chapel requires gate_open only.)
Doors: gate_open -> iron_key held; library_open -> brass_key held; stair_open -> rune_taken; hidden_open -> the three fragments held AND a verdict; prison_open -> guardians_overcome; heart_open -> shadow_hp == 0 OR (seal_truth AND seal_courage); shortcut_open -> visited_catacombs.
Sources: isolde_journal -> desk_searched; desk_searched -> read_portrait; memory_crystal -> crystal_awakened; royal_decree -> decree_taken; decree_taken -> (knight_hp == 0 OR hollow_knight_redeemed); healing_potion -> chest_opened OR shelf_searched.
Knight: knight_hp in [0, 60]; hollow_knight_redeemed -> knight_hp > 0 is NOT required (redeemed after some blows is fine) but redeemed AND knight_hp == 0 is impossible; hollow_knight_redeemed -> knows_knight_name AND memory_seen.
Guardians: guardians_hp in [0, 40]; guardians_overcome <-> (guardians_hp == 0 OR oath_recited); oath_recited -> knows_guard_oath.
Aldric: at most one verdict; any verdict -> aldric_confessed; aldric_confessed -> the three fragments held. aldric_enlisted -> knows_guard_oath.
Memory: memory_seen -> memory_crystal held; corvin_understood -> memory_seen.
Seals: seal_truth -> fragments held AND memory_seen; seal_courage -> guardians_overcome; seal_mercy -> souls_remembered AND corvin_understood AND mercy_shown. souls_remembered -> knows_lost_names.
Endings: peaceful_victory -> all seals AND rune_taken AND rune not held AND shadow_hp > 0; combat_victory <-> heart_destroyed; combat_victory -> shadow_hp == 0; eternal_guardian <-> vigil_taken; eternal_guardian -> seal_truth AND seal_courage AND corvin_understood AND shadow_hp > 0; health == 0 <-> ending == defeat (unchanged). heart_destroyed -> shadow_hp == 0.
Removed invariant: "dead_shadow_is_combat_victory" (shadow_hp == 0 now only enables destroy_heart).
Transition: monotonic progress flags; knight_hp and guardians_hp never increase; no duplicate rewards for the new items (isolde_journal, memory_crystal, royal_decree, healing_potion per source).

## Quest stages (objective / journal)
Three chains, shown as the journal's sections:
Level I "The Sealed Staircase": speak_with_knight, open_gate, find_library_key, read_accounts (found_contradiction), solve_braziers, take_rune, open_stair.
Level II "The Three Fragments of Truth": find_journal, find_crystal (+ view the memory), find_decree (the Hollow Knight), confront_aldric (confession + verdict), open_hidden_stair.
Level III "Breaking the Eternal Curse": seal_truth, seal_courage, seal_mercy, face_shadow, ended.
Objective text gives the next concrete hint (as today).

## Saves
Bump the save format. Old saves (before the expansion) are migrated when possible: missing new flags False, knight_hp 60, guardians_hp 40; crypt_open -> stair_open; location crypt in an old save -> east_stair; the old peaceful/combat endings keep their ids. A migrated state must pass check_invariants or the load is rejected with a clear reason.

## Server
Swing numbers apply to fight_shadow, fight_hollow_knight and fight_guardians (one shared counter).
