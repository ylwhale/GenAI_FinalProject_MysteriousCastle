# LEVEL DESIGN: the three floors of Castle Morvane

This file is the physical plan of the castle: floor layouts, room connections, interactive
objects, quests per floor and the visual design. The story behind it is in STORY.md, the
rules in SPEC.md §2.3–§2.6. Coordinates are in metres, Y up, **−Z is north**, as in the code
(`godot/scripts/world/castle_builder.gd`). The outer gate is at the south edge (z = 24).

## 1. Storeys and heights

| Level | Name | Floor surface y | Walls | Ceiling | Character |
|---|---|---|---|---|---|
| I | Ground Floor: The Silent Kingdom | 0 | 0 → 8 (two 4 m stacks) | 8 (tiles face down; the floor slab fills 8 → 9) | moonlit courtyard, blue stone, warm torches |
| II | Upper Floor: The Forgotten Truth | 9 | 9 → 17 | 17 | red and gold, stained glass, ghostly blue memories |
| III | Underground: The Heart of Darkness | −9 | −9 → −1 | −1 (under the ground floor's slab) | dark stone, violet magic, crystals, runes |

The 1 m band between Level I's ceiling and Level II's floor is the floor slab, shown on the
courtyard façades as a stone string course. Ceilings and beams are on the ceiling collision
layer (player and camera only); every walkable floor is on layer 1 and in the navigation
mesh. Stairs are ramps of at most 30° for the body and the navigation mesh, drawn as steps.

## 2. Plan

The castle is a ring of buildings around the courtyard. Each block has one room per floor;
the courtyard's centre is open to the sky.

```
                 x=-32   -28    -16  -12   -8     0     8    12   16   20   28  32
  z=-36                         +-----------------------+----+
                                |  L1 Chapel            |hid-|
                                |  L2 Throne Room       |den |   (hidden stair tower,
                                |  L3 Catacombs         |stair  levels II -> III)
  z=-20          +--------------+--+-----+-----+-----+--+----+-----------+
                 | L1 Library      |     |     |     |  | L1 (walled)      |
                 | L2 Alchemy Lab  | W   |open | E   |  | L2 Hall of       |
                 |                 | gal.| sky | gal.|  |    Memories      |
  z=0            +-----------------+ L1  |     | L1  |  +------------------+
                                   |cloi-| L1  |cloi-|
                                   |ster | court ster|
  z=8                     +--------+-----+-----+-----+----+------------+
                          | L1 Guard Barracks|  L1 Castle   | L1/L2      |
                          | L2 Royal         |  Entrance    | Eastern    |
                          |    Bedchamber    |  L2 Royal    | Staircase  |
                          |                  |     Hall     | (tower)    |
  z=24                    +------------------+------(outer gate)--------+
```

Level III lies under the north and centre: the catacombs under the chapel, the Chamber of Lost
Souls and the Hall of Guardians under the courtyard, Corvin's Prison under the courtyard's
south half, and the Heart of Dawn Chamber under the entrance.

## 3. Rooms

### Level I: The Silent Kingdom (floor 0)

| Location id | Name | x | z | Connections (door) | Contents |
|---|---|---|---|---|---|
| `castle_gate` | Castle Entrance | −12..12 | 8..24 | courtyard (portcullis `courtyard_gate`, iron key), barracks (open archway in the west wall) | Sir Aldric; the closed outer gate; banners, torches, crates; player spawn (0, 0.1, 20) |
| `barracks` | Guard Barracks | −28..−12 | 8..24 | castle_gate | bunks, weapon racks, a long table; **Roll of the Morvane Guard** (lectern), **Oath of the Guard** (wall plaque), **Sir Aldric's Watch Log** (desk) |
| `courtyard` | Central Courtyard | −16..16 | −20..8 | castle_gate (portcullis), library (`library_door`, brass key), chapel (open arch in the north wall), east_stair (`stair_seal`, the sun seal, Rune of Dawn) | open to the moonlit sky in the centre (x −8..8); roofed cloister walks along the west and east sides under the Level II galleries; broken fountain (brass key), chest (healing potion), Old Tomas |
| `library` | Great Library | −32..−16 | −20..0 | courtyard (library door) | Archivist Elowen; shelves; **Chronicle of Morvane**, **A Hidden Account of the Hollow Night**, **The Vigil Verse**; the Sun, Moon and Star braziers; the reliquary with the **Rune of Dawn** |
| `chapel` | Abandoned Chapel | −12..12 | −36..−20 | courtyard, catacombs (`chapel_trapdoor`, opened from below) | pews, altar, candles, stained glass; **Book of the Lost**; the closed trapdoor in the floor |
| `east_stair` | Eastern Staircase | 12..28 | 8..24 (tower, floors I and II) | courtyard (sun seal, in the courtyard wall at z = 8), royal_gallery (upper door at y = 9) | two flights and a landing from y 0 to y 9 |
| — | (walled store) | 16..32 | −20..0 | none | the old one-level crypt block, walled up; it carries the Hall of Memories |

### Level II: The Forgotten Truth (floor 9)

| Location id | Name | x | z | Connections | Contents |
|---|---|---|---|---|---|
| `royal_gallery` | Royal Galleries | −16..−8 and 8..16 | −20..8 | east_stair (east gallery, south end), royal_hall (both galleries, south end), alchemy_lab (west gallery), hall_of_memories (east gallery), throne_room (both galleries, north end) | two galleries above the cloister walks, with a balustrade over the open courtyard (blocked to above head height so nobody can jump down) and arcades up to the ceiling |
| `royal_hall` | Royal Hall | −12..12 | 8..24 | royal_gallery, bedchamber | red and gold banners, long tables with cloths, portraits; the **Portrait of Lady Isolde** with its inscription |
| `bedchamber` | Royal Bedchamber | −28..−12 | 8..24 | royal_hall | canopy bed, trunks, mirror; **Isolde's writing desk** (secret drawer: Isolde's Journal) |
| `alchemy_lab` | Alchemy Laboratory | −32..−16 | −20..0 | royal_gallery (west gallery) | the council's apparatus with the dormant **Memory Crystal**; three vials (silver, crimson, violet); **The Alchemist's Notes**; a shelf with a healing potion; violet glow |
| `hall_of_memories` | Hall of Memories | 16..32 | −20..0 | royal_gallery (east gallery) | the **memory pedestal**; ghostly blue figures; a stained-glass window |
| `throne_room` | Throne Room | −12..12 | −36..−20 | royal_gallery (both galleries), hidden_stair (`hidden_door` behind a tapestry in the east wall) | the broken throne; the **Hollow Knight**; the lectern with the **Royal Decree**; stained-glass windows facing the courtyard |
| `hidden_stair` | Hidden Staircase | 12..20 | −36..−20 (tower, floors II to III) | throne_room (hidden door, y = 9), catacombs (bottom door, y = −9) | a narrow switchback stair, unlit but for a few candles; walled off from the chapel on the ground floor |

### Level III: The Heart of Darkness (floor −9)

| Location id | Name | x | z | Connections | Contents |
|---|---|---|---|---|---|
| `catacombs` | Ancient Catacombs | −12..12 | −36..−20 | hidden_stair, chapel (stair up to the trapdoor, with the lever), lost_souls, guardians_hall | wall niches with tombs, candles; the **Seal of Truth** altar |
| `lost_souls` | Chamber of Lost Souls | −16..0 | −20..−4 | catacombs | three ghostly souls (Bran, Maelis, Edwin) over their tombs, the **remembrance altar**, the **Seal of Mercy** |
| `guardians_hall` | Hall of Guardians | 0..16 | −20..−4 | catacombs, crypt (`prison_gate`) | two stone guardians with swords; the **Oath Stone**; the **Seal of Courage**; the prison gate |
| `crypt` | Corvin's Prison | −8..8 | −4..12 | guardians_hall (prison gate), heart_chamber (`heart_door`) | the Shadow; broken pillars; chains of violet light; runes on the floor |
| `heart_chamber` | Heart of Dawn Chamber | −8..8 | 12..24 | crypt (heart door) | the **Heart of Dawn** crystal on a stepped dais in a ritual circle |

Doors and archways sit in 4 m wall slots on the 4 m grid. Every physical crossing between two
locations is a neighbour pair in `content/world.json`, and every locked crossing is a door
there with the same id. The positions in the tables are the plan; the builder is the
reference for exact coordinates.

## 4. Interactive objects

| Level | Object (client id) | Engine action | Needs |
|---|---|---|---|
| I | fountain | `search_fountain` | (Tomas's hint helps) |
| I | chest | `open_chest` | — |
| I | books in the library, barracks and chapel | `read_book` | being in the room |
| I | braziers sun / moon / star | `light_brazier` | the Vigil Verse order |
| I | reliquary | `take_rune` | the three braziers lit |
| I | portcullis, library door, sun seal | `open_door` | iron key, brass key, Rune of Dawn |
| II | Isolde's portrait | `read_book isolde_portrait` | — |
| II | Isolde's writing desk | `search_desk` | the portrait read |
| II | Alchemist's notes | `read_book lab_notes` | — |
| II | vials silver / crimson / violet | `use_reagent` | (the notes name the silver one; a wrong vial hurts) |
| II | potion shelf | `search_shelf` | not already holding a potion |
| II | memory pedestal | `view_memory` | the Memory Crystal |
| II | decree lectern | `take_decree` | the Hollow Knight defeated or redeemed |
| II | hidden door | `open_door hidden_door` | the three fragments and Aldric's verdict |
| III | Seal of Truth | `activate_seal truth` (with an answer chosen in a menu) | the three fragments, the memory seen, the right answer |
| III | trapdoor lever | `open_door chapel_trapdoor` | being in the catacombs |
| III | remembrance altar | `remember_souls` | the Book of the Lost read |
| III | Seal of Mercy | `activate_seal mercy` | souls remembered, Corvin's trust, an act of mercy |
| III | Oath Stone | `recite_oath` | the Oath of the Guard known |
| III | stone guardians (left click) | `fight_guardians` | — |
| III | Seal of Courage | `activate_seal courage` | the guardians overcome |
| III | prison gate | `open_door prison_gate` | the guardians overcome |
| III | heart door | `open_door heart_door` | the Shadow defeated, or the Seals of Truth and Courage |
| III | Heart of Dawn | `destroy_heart` or `take_up_vigil` (confirmed in a menu) | see SPEC §2.6 |

Characters: Sir Aldric (castle_gate), Old Tomas (courtyard), Archivist Elowen (library),
the Hollow Knight (throne_room, Talk or Attack before a fight), the Shadow (crypt, Talk or
Attack before a fight). The stone guardians can only be fought; the oath is spoken at the
Oath Stone.

## 5. Quests per floor

| Level | Quest | Steps |
|---|---|---|
| I | The Sealed Staircase | meet Sir Aldric → explore → Tomas and Elowen → the brass key → the Great Library → the two accounts of the Hollow Night → the braziers → the Rune of Dawn → the sun seal of the Eastern Staircase (the voice speaks) |
| II | The Three Fragments of Truth | Isolde's portrait and desk → the journal; the notes and the vials → the crystal → the memory; the Hollow Knight → the decree; back to Sir Aldric: confession and verdict → the hidden door |
| III | Breaking the Eternal Curse | the Seal of Truth; the guardians and the Seal of Courage; the Shadow; the souls and the Seal of Mercy; the ending at the Heart of Dawn |

Optional: the barracks' and chapel's books (needed for the peaceful Hollow Knight, the oath
and the souls), the second potion, Tomas's account of the hidden stair, the chapel shortcut.

## 6. Visual design

| Level | Light | Materials and props | Effects |
|---|---|---|---|
| I | a cool blue moon (directional, with shadows) over the open courtyard; warm torches and chandeliers inside | blue-grey stone, red banners, wooden furniture, bookshelves, the fountain | fog in the courtyard, flickering torches |
| II | warm gold candelabras; light through red, gold and violet stained glass | red and gold banners, cloth-covered tables, canopy bed, portraits, alchemy glassware, broken furniture | translucent blue ghostly figures in the Hall of Memories and the throne room; a glowing crystal |
| III | violet and cold blue point lights; candles in niches | dark stone, broken pillars, tombs, crystals | glowing floor runes, a ritual circle, violet crystals, rising soul particles, the pulsing Heart |

The endings change the scene before the ending screen:
* **A:** golden light floods the Heart chamber and souls rise.
* **B:** the Heart shatters in red and violet sparks, and the crypt goes grey.
* **C:** a violet aura binds the traveller to the Heart; then the camera cuts to the castle
  gate, where a new traveller arrives.
