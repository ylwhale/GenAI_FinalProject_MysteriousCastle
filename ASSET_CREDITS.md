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
| KayKit Character Pack: Adventurers | 1.0 | player (`Rogue_Hooded`), Sir Aldric (`Knight`), Old Tomas (`Barbarian`), Archivist Elowen (`Mage`), the two Stone Guardians (`Knight`, greyed to stone in code, shields hidden), the ghosts of the Hall of Memories, the throne room and the Hall of Lost Souls (`Knight`, `Mage`, `Barbarian`, `Rogue_Hooded`, drawn translucent in code), including their rigs and animations | `LICENSE_Adventurers.txt` |
| KayKit Character Pack: Skeletons | 1.0 | the Shadow (`Skeleton_Mage`, tinted and lit violet in code); the Hollow Knight (`Skeleton_Warrior`, holding `Skeleton_Blade`) | `LICENSE_Skeletons.txt` |

## 2D icons and portraits (AI-generated, inherited from HW6/HW7)

`godot/assets/icons/*.png` (iron key, healing potion, magical rune, and the
player, knight and shadow portraits) are 256×256 downscaled copies of the six
images in `legacy/hw7_mysterious_castle/assets/`. Those were **generated with
the OpenAI Images API** by the HW6/HW7 script
`legacy/hw7_mysterious_castle/ai/asset_generator.py`, using the prompts in that
file. They were generated during the earlier homework. No image generation
happens in this project or at runtime, and the game makes no API calls.

## Other

| Asset | Source |
|---|---|
| App/project icon `godot/assets/icon.svg` | Drawn by hand for this project (simple SVG castle silhouette). |
| Fonts | Godot's built-in default font. No external fonts. |
| Audio | None. The game ships no sound effects or music. |
| Language model | Qwen3.5-4B Q4_K_M GGUF, Apache-2.0. See `models/README.md`. |
| Story text, knowledge base, dialogue fallbacks, prompts | Written for this project, extending the HW6/HW7 story (`content/`). |

## Software (not bundled as assets, listed for completeness)

Godot Engine 4.7.2 (MIT). llama.cpp / llama-cpp-python (MIT). LangGraph and
langchain-core (MIT). pydantic (MIT). PyYAML (MIT). NumPy (BSD-3-Clause).
PyInstaller (GPL-2.0 with the bootloader exception that permits bundling).
Dafny (MIT, used for verification only). The SemIf direct-scoring protocol is
re-implemented from SemIf-OpenJev (MIT, TheoLeeCJ); no SemIf code is bundled.
