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
| I | The Sealed Staircase | meet Sir Aldric → explore → the brass key → the Great Library → the two accounts of the Hollow Night → the braziers → the Rune of Dawn → the sun seal of the Eastern Staircase (the voice speaks). Talking to Tomas and Elowen is encouraged by the hints and the objective text, but it is not a tracked or required step (see below). |
| II | The Three Fragments of Truth | Isolde's portrait and desk → the journal; the notes and the vials → the crystal → the memory; the Hollow Knight → the decree; back to Sir Aldric: confession and verdict → the hidden door |
| III | Breaking the Eternal Curse | the Seal of Truth; the guardians and the Seal of Courage; the Shadow; the souls and the Seal of Mercy; the ending at the Heart of Dawn |

Optional: the barracks' and chapel's books (needed for the peaceful Hollow Knight, the oath
and the souls), the second potion, Tomas's account of the hidden stair, the chapel shortcut.

Tomas and Elowen on Level I: the request's step 3 is "Speak with Elowen and Tomas". In the game,
the objective text points to them ("perhaps the groundskeeper knows something" while the player
looks for the library key, "ask Elowen or read the library books" at the braziers), and they give hints:
Tomas tells where the brass key lies, Elowen recites the Vigil Verse. But talking to them is not
a tracked step (`QUESTS` in `backend/engine/rules.py`), and no step needs it. The fountain can be
searched without Tomas's hint, and the Vigil Verse can be read in the library. The combat and
vigil autoplay routes never talk to Tomas, and no route talks to Elowen. SPEC.md lists this as a
deviation (§2.3, after Q1-Q5).

## 6. Visual design

The request came with three concept images, one per level, as the visual reference. Its text
also names each level's palette: Level I cool moonlight, blue stone and warm torchlight; Level II
royal red and gold, stained glass and ghostly blue memories; Level III dark underground stone,
violet magic and glowing supernatural effects. The images and this text guided the lighting and
materials of each level: the ambient light and fog per storey in
`godot/scripts/world/level_atmosphere.gd`, and the lights, materials and props in the builders
(`castle_builder.gd`, `level_two.gd`, `level_three.gd`). The images are not stored in the
repository. No human visual review compared the built levels with them.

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

## 7. As built

The builder (`godot/scripts/world/castle_builder.gd` for Level I and the shared helpers,
`level_two.gd`, `level_three.gd`, `castle_stairs.gd`, `level_atmosphere.gd`) follows the plan
above; `godot/scripts/game.gd` handles the player's lighting and the navigation mesh at run
time. These are the values in the code (`CastleBuilder.REGION_TABLE`, `NPC_TABLE`); they are
checked by `godot/tests/test_levels.gd`.

Regions: rect x, z, width, depth; floor y; height. A point belongs to a region when its y is
in [floor − 0.5, floor + height − 0.5) and it lies inside the rect shrunk by 0.6 m (the band
at walls and doorways belongs to no region).

| Region | Level | Rect (x, z, w, d) | Floor | Height |
|---|---|---|---|---|
| castle_gate | I | (−12, 8, 24, 16) | 0 | 9 |
| barracks | I | (−28, 8, 16, 16) | 0 | 9 |
| courtyard | I | (−16, −20, 32, 28); open to the sky for \|x\| < 8 | 0 | 9 |
| library | I | (−32, −20, 16, 20) | 0 | 9 |
| chapel | I | (−12, −36, 24, 16) | 0 | 9 |
| east_stair | I | (12, 8, 16, 16) | 0 | 18 (both flights) |
| royal_gallery | II | (−16, −20, 8, 28) and (8, −20, 8, 28) | 9 | 9 |
| royal_hall | II | (−12, 8, 24, 16) | 9 | 9 |
| bedchamber | II | (−28, 8, 16, 16) | 9 | 9 |
| alchemy_lab | II | (−32, −20, 16, 20) | 9 | 9 |
| hall_of_memories | II | (16, −20, 16, 20) | 9 | 9 |
| throne_room | II | (−12, −36, 24, 16) | 9 | 9 |
| hidden_stair | II | (12, −36, 8, 16) | −9 | 27 (the whole shaft) |
| catacombs | III | (−12, −36, 24, 16) | −9 | 9 |
| lost_souls | III | (−16, −20, 16, 16) | −9 | 9 |
| guardians_hall | III | (0, −20, 16, 16) | −9 | 9 |
| crypt | III | (−8, −4, 16, 16) | −9 | 9 |
| heart_chamber | III | (−8, 12, 16, 12) | −9 | 9 |

Doors (centre, style): `courtyard_gate` (0, 0, 8) portcullis; `library_door` (−16, 0, −10)
hinged; `stair_seal` (14, 0, 8) slab with the sun sigil; `chapel_trapdoor` (6, 0, −33.75), a
hatch in the chapel floor, with its lever on the catacombs' north wall at (−10, −9, −35.45)
(interaction point (−10, −7.8, −34.8)); `hidden_door` (12, 9, −34) hinged, behind a tapestry
that rolls up; `prison_gate` (6, −9, −4) portcullis; `heart_door` (0, −9, 12) slab with the
heart sigil. Open archways join the other neighbours: 20 crossings in all cover the 18
neighbour pairs of `content/world.json` (some pairs have two openings, e.g. both galleries
into the royal hall and the throne room).

Stairs (seven flights, each one convex ramp collider of at most 29.4°, drawn with the stairs
pieces): the Eastern Staircase climbs 0 → 4.5 → 9 in two flights around a solid core; the
Hidden Staircase descends 9 → −9 in four flights in two lanes; the chapel stair rises from the
catacombs (−9) to the trapdoor (0) along the catacombs' north wall, with a railing.

Characters: Sir Aldric (3.2, 0, 10.6), Old Tomas (5, 0, −2.5), Archivist Elowen (−19.6, 0, −6),
the Hollow Knight (0, 9, −28.5; KayKit Skeleton_Warrior with a blade), the Shadow
(0, −8.7, 4.5; Skeleton_Mage, translucent and violet), the two stone guardians (4.3, −9, −5.8)
and (7.7, −9, −5.8), one combat target (`guardians`).

Lights: 38 on Level I, 20 on Level II, 24 on Level III, 9 in the stair towers (3 in the
Eastern Staircase, 4 in the Hidden Staircase, 2 on the chapel stair) and the moon; three cast
shadows (the moon and the two torches beside the portcullis).

* Render layers: each storey's meshes are on its own layer (bit values 1, 4 and 8); a stair
  tower's meshes are on the layers of every storey it spans (the Hidden Staircase, whose shaft
  runs from −9 to 18, is on all three). The player's meshes are on layer value 2.
* Each storey light lights the meshes of its own storey (a tower's lights, those of the storeys
  it spans). The three soft key lights over Sir Aldric, Tomas and Elowen are added after their
  storey's layers are set, so they keep Godot's default mask (all layers); their range is 4.5 m.
* A light lights the player only while the player is on that light's storey. `game.gd`
  (`_light_player_storey`) changes the cull masks whenever the storey of the player's chest
  changes. This replaced the first build, where every light also lit the player through the
  floor slabs (review GEO-3: the Heart chamber's violet light reached the player at the castle
  gate). A stair tower's lights light the player on every storey the tower spans, so the
  switch shows as a small change of light on a stair.
* The moon is not one of these lights: its cull mask holds Levels I and II and the player on
  every storey, and it casts shadows.
* The player carries a fill light that lights only the player, without a shadow (energy 0.3 on
  Levels I and II, 0.6 on Level III, set when the storey changes).
* The fog and ambient light follow the camera's storey (`level_atmosphere.gd`).

Navigation: one navigation mesh covers the whole castle. It is rebuilt whenever a door
finishes moving and when the stone guardians are overcome. The colliders are read on the main
thread and the bake runs on a worker thread (review GEO-4: before, each rebuild stalled a
frame); the game waits for it after at most 4 physics frames, and until the new mesh is in use
a click waits for it. In the final run (`docs/runs/v3_final/logs/godot_test_levels.txt`), the
game's navigation bake of the three storeys took 25.8 ms, and the full bake on one thread took
47.2 ms.

Known limitations of the build:

* Level III is dark by design: violet ambient light, candles, and violet and cold blue point
  lights. The player's fill light keeps the player readable there.
* The three storeys raised the draw calls. In the final visual probe
  (`docs/runs/v3_final/logs/visual_probe.txt`, 39 poses), a pose needs up to 2279 draw calls,
  and the GPU frame time is 5.34-8.09 ms.
* In windowed debug runs, Godot prints "BUG, indexing did not unpair geometries from light"
  when the game closes. The exported release app does not print it.
