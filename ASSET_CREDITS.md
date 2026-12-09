# Asset credits and licences

Every third-party or generated asset shipped in the game or the exported app is
listed here. Nothing is downloaded at runtime.

## 3D models and textures (CC0)

All 3D geometry, characters, animations and their textures are by **Kay Lousberg
(KayKit, www.kaylousberg.com)**, licensed **Creative Commons Zero (CC0 1.0)**.
The licence files are kept next to the assets in `godot/assets/kaykit/`.
They were fetched once with `tools/fetch_assets.sh` from the official
`KayKit-Game-Assets` GitHub repositories and committed. They are not modified
except for Godot's import.

| Pack | Version | Used for | Licence file |
|---|---|---|---|
| KayKit Dungeon Remastered | 1.0 | walls, arched windows, floors, doorways, gates, pillars, stairs, balustrades (`barrier`), torches, candles, banners, shelves, tables (with tablecloths), beds, stools, chests, trunks, barrels, crates, rubble, keys, bottles, coins (70 pieces; list in `tools/fetch_assets.sh`) | `LICENSE_Dungeon.txt` |
| KayKit Character Pack: Adventurers | 1.0 | player (`Rogue_Hooded`), Sir Aldric (`Knight`), Old Tomas (`Barbarian`), Archivist Elowen (`Mage`), the two Stone Guardians (`Knight`, greyed to stone in code, shields hidden), the ghosts of the Hall of Memories, the throne room and the Chamber of Lost Souls (`Knight`, `Mage`, `Barbarian`, `Rogue_Hooded`, drawn translucent in code), the new traveller in the scene of the Eternal Guardian ending (`Rogue_Hooded`), including their rigs and animations | `LICENSE_Adventurers.txt` |
| KayKit Character Pack: Skeletons | 1.0 | the Shadow (`Skeleton_Mage`, tinted and lit violet in code); the Hollow Knight (`Skeleton_Warrior`, holding `Skeleton_Blade`) | `LICENSE_Skeletons.txt` |

v2 shipped 54 Dungeon pieces, the four Adventurers characters and `Skeleton_Mage`. The
three-level expansion (v3) added, from the same packs and under the same CC0 licence:

* Dungeon Remastered, 16 pieces: `wall_archedwindow_open`, `floor_wood_large_dark`,
  `banner_yellow`, `banner_patternA_yellow`, `banner_patternB_red`, `barrier`,
  `bed_decorated`, `bed_floor`, `table_long_tablecloth`,
  `table_long_tablecloth_decorated_A`, `table_small`, `stool`, `trunk_medium_A`,
  `bottle_A_labeled_brown`, `bottle_C_green`, `candle_thin_lit`;
* Skeletons: `Skeleton_Warrior.glb` and `Skeleton_Blade` (`.gltf` and `.bin`, textured with
  the pack's `skeleton_texture.png`).

`tools/fetch_assets.sh` fetches exactly these files (70 Dungeon pieces in all). The
`<model>_<texture>.png` files next to the characters and pieces are the textures Godot's
import extracts from the models.

## 2D icons and portraits (AI-generated, inherited from HW6/HW7)

Six files in `godot/assets/icons/` (`iron_key`, `healing_potion`, `magical_rune`,
and the `portrait_player`, `portrait_knight` and `portrait_shadow` portraits) are
256×256 downscaled copies of the six images in
`legacy/hw7_mysterious_castle/assets/`. Those were **generated with
the OpenAI Images API** by the HW6/HW7 script
`legacy/hw7_mysterious_castle/ai/asset_generator.py`, using the prompts in that
file. They were generated during the earlier homework. No image generation
happens in this project or at runtime, and the game makes no API calls.

## 2D icons of the evidence (drawn in code, v3)

`godot/assets/icons/isolde_journal.png`, `memory_crystal.png` and `royal_decree.png`
(the inventory icons of the three fragments of the truth) were drawn for this project
by a one-off Godot script that paints shapes into an image (512 px, scaled down to
256×256). No image model, no network and no outside files were used. The script was a
build tool and is not part of the repository; the three PNG files are committed.

## Other

| Asset | Source |
|---|---|
| App/project icon `godot/assets/icon.svg` | Drawn by hand for this project (simple SVG castle silhouette). |
| Procedural geometry and effects | Built in code for this project from Godot's primitive meshes, materials and particles: the fountain, arches, beams, stained glass, seals and sigils, runes, the Heart of Dawn, sparks and motes. No files. |
| Fonts | No font files are shipped. The interface asks the operating system for installed fonts by name (`godot/scripts/ui/ui_theme.gd`: Palatino, Book Antiqua, Georgia, Times New Roman or any serif; Avenir Next, Helvetica Neue, Segoe UI, Arial or any sans-serif). |
| Audio | None. The game ships no sound effects or music. |
| Language model | Qwen3.5-4B Q4_K_M GGUF, Apache-2.0. See `models/README.md`. |
| Embedding model (v4) | BAAI bge-small-en-v1.5 as the Q8_0 GGUF conversion by CompendiumLabs (`models/embeddings/bge-small-en-v1.5-q8_0.gguf`), MIT, used as published for semantic retrieval; embedded in the app when present. See `models/README.md`. |
| Few-shot examples, the knowledge-base index (v4) | Written or built for this project: `content/fewshot/` by hand, `content/index/` by `tools/build_index.py` from `content/knowledge/` with the embedding model above. |
| Story text, knowledge base, dialogue fallbacks, prompts | Written for this project, extending the HW6/HW7 story (`content/`). |

## Software (not bundled as assets, listed for completeness)

Godot Engine 4.7.2 (MIT). llama.cpp / llama-cpp-python (MIT). LangGraph and
langchain-core (MIT). pydantic (MIT). PyYAML (MIT). NumPy (BSD-3-Clause).
PyInstaller (GPL-2.0 with the bootloader exception that permits bundling).
Dafny (MIT, used for verification only). The SemIf direct-scoring protocol is
re-implemented from SemIf-OpenJev (MIT, TheoLeeCJ); no SemIf code is bundled.
v4: faiss-cpu 1.16.1 (MIT; bundled in the frozen backend for the vector index). For
optional developer tools only, never bundled in the app: Streamlit 1.68.0 (Apache-2.0;
`tools/dashboard`, `requirements-dashboard.txt`), and for the separate fine-tuning
experiment PyTorch 2.11.0 (BSD-3-Clause) and Transformers 5.27.0 (Apache-2.0) with the
original BAAI/bge-small-en-v1.5 weights (MIT; `tools/finetune`, `requirements-finetune.txt`).
The licences are those in each package's metadata.
