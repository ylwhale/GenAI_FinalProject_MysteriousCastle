#!/bin/sh
# Downloads the CC0 KayKit assets used by the game (one-time, needs internet).
# Assets are committed to the repository afterwards, so players never run this.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
DEST="$ROOT/godot/assets/kaykit"
RAW=https://raw.githubusercontent.com/KayKit-Game-Assets
mkdir -p "$DEST/characters" "$DEST/dungeon"
fetch() { curl -fsSL --retry 3 -o "$2" "$1"; }
ADV=$RAW/KayKit-Character-Pack-Adventures-1.0/main/addons/kaykit_character_pack_adventures
for f in Knight.glb Rogue_Hooded.glb Mage.glb Barbarian.glb knight_texture.png rogue_texture.png mage_texture.png barbarian_texture.png; do
  fetch "$ADV/Characters/gltf/$f" "$DEST/characters/$f"
done
fetch "$ADV/LICENSE.txt" "$DEST/LICENSE_Adventurers.txt"
SKL=$RAW/KayKit-Character-Pack-Skeletons-1.0/main/addons/kaykit_character_pack_skeletons
fetch "$SKL/Characters/gltf/Skeleton_Mage.glb" "$DEST/characters/Skeleton_Mage.glb"
fetch "$SKL/Characters/gltf/skeleton_texture.png" "$DEST/characters/skeleton_texture.png" || true
# The Hollow Knight (v3): the skeleton warrior, and the blade it holds (a separate model; uses skeleton_texture.png).
fetch "$SKL/Characters/gltf/Skeleton_Warrior.glb" "$DEST/characters/Skeleton_Warrior.glb"
fetch "$SKL/Assets/gltf/Skeleton_Blade.gltf" "$DEST/characters/Skeleton_Blade.gltf"
fetch "$SKL/Assets/gltf/Skeleton_Blade.bin" "$DEST/characters/Skeleton_Blade.bin"
fetch "$SKL/LICENSE.txt" "$DEST/LICENSE_Skeletons.txt"
DUN=$RAW/KayKit-Dungeon-Remastered-1.0/main/addons/kaykit_dungeon_remastered
for f in wall wall_doorway wall_arched wall_corner wall_window_open wall_gated wall_half wall_pillar wall_shelves wall_cracked wall_broken \
         floor_tile_large floor_tile_large_rocks floor_tile_small_weeds_A floor_tile_small_weeds_B floor_dirt_large floor_dirt_large_rocky floor_wood_large \
         pillar pillar_decorated column torch_mounted torch_lit chest chest_gold key keyring_hanging \
         barrel_large barrel_small_stack box_stacked crates_stacked banner_red banner_patternA_red banner_shield_red banner_thin_blue \
         shelves shelf_large shelf_small_candles table_long table_long_decorated_A table_medium chair candle_lit candle_triple \
         stairs stairs_wide rubble_large rubble_half trunk_large_A sword_shield bottle_A_green bottle_B_brown coin_stack_small barrier_column \
         wall_archedwindow_open floor_wood_large_dark banner_yellow banner_patternA_yellow banner_patternB_red barrier \
         bed_decorated bed_floor table_long_tablecloth table_long_tablecloth_decorated_A table_small stool trunk_medium_A \
         bottle_A_labeled_brown bottle_C_green candle_thin_lit; do
  for suffix in .gltf.glb .glb; do
    if curl -fsSL --retry 3 -o "$DEST/dungeon/$f.glb" "$DUN/Assets/gltf/$f$suffix" 2>/dev/null; then break; fi
  done
done
fetch "$DUN/Assets/gltf/dungeon_texture.png" "$DEST/dungeon/dungeon_texture.png" || fetch "$DUN/Assets/texture/dungeon_texture.png" "$DEST/dungeon/dungeon_texture.png"
fetch "$DUN/../../LICENSE.txt" "$DEST/LICENSE_Dungeon.txt" 2>/dev/null || fetch "$RAW/KayKit-Dungeon-Remastered-1.0/main/LICENSE.txt" "$DEST/LICENSE_Dungeon.txt"
echo "done: $(find "$DEST" -type f | wc -l) files"
