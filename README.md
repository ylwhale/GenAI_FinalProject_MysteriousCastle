# Mysterious Castle: The Curse of Morvane

University of Chicago · Generative AI · Final project

*Mysterious Castle* is an offline, third-person 3D RPG for Apple Silicon Macs. Explore 18 locations across three levels, question five characters in natural language, and gather evidence about the night Castle Morvane fell. The player's discoveries and choices open three winning endings through persuasion, combat, or taking up the vigil. The v4 release adds semantic retrieval, few-shot intent routing, and an optional developer inspector to the three-level game introduced in v3.

## Screenshots and video

| Castle Entrance | Sir Aldric with the F3 AI overlay |
|---|---|
| ![Third-person view of the player at the Castle Entrance](docs/screenshots/peaceful_01_castle_gate.png) | ![Sir Aldric's dialogue and the in-game AI trace](docs/screenshots/peaceful_03_ai_debug_overlay.png) |
| **Royal Galleries** | **Ancient Catacombs** |
| ![The Royal Galleries on Level II](docs/screenshots/peaceful_18_royal_gallery.png) | ![The Ancient Catacombs on Level III](docs/screenshots/peaceful_40_catacombs.png) |

These screenshots were captured in the exported v3 game during an offline playthrough. v4 retains the same visuals and adds semantic retrieval and few-shot intent examples to the dialogue pipeline. [Full screenshot set](docs/screenshots/)

- **Demo video:** Pending. Add the recording link and verify that the grader can view it.
- **GitHub repository:** No URL is configured in this checkout. If submitting a GitHub link, add the URL and share the repository with [mspertus](https://github.com/mspertus).

## Install and launch

The recorded environment was Apple Silicon macOS 26.6.2 on an M4 with 24 GB RAM. The exported app occupies about 3.2 GB. For a source launch, install Godot 4.7.2, Python 3.13, and the macOS C/C++ build tools. Use the matching Godot macOS export templates if you build the standalone app.

If you already have the exported app, run `open build/MysteriousCastle.app` from the project root. The app is ad-hoc signed. If Gatekeeper intervenes, use the macOS **Open Anyway** option for the trusted build. For a source checkout, run the following from the project root.

```bash
python3.13 -m venv .venv
CMAKE_ARGS="-DGGML_METAL=on" .venv/bin/pip install -r requirements.txt
.venv/bin/pip install huggingface_hub
.venv/bin/hf download bartowski/Qwen_Qwen3.5-4B-GGUF Qwen_Qwen3.5-4B-Q4_K_M.gguf --local-dir models
.venv/bin/hf download CompendiumLabs/bge-small-en-v1.5-gguf bge-small-en-v1.5-q8_0.gguf --local-dir models/embeddings
shasum -a 256 models/Qwen_Qwen3.5-4B-Q4_K_M.gguf models/embeddings/bge-small-en-v1.5-q8_0.gguf
godot --path godot
```

Before launching, compare the printed hashes with [the model manifest and setup guide](models/README.md). The downloads and dependency installation need internet once. Godot starts the local backend automatically. Select **New Game**, enter a name or choose **Use "Traveler"**, and wait for the model status to show readiness before demonstrating AI dialogue. Missing dialogue weights trigger scripted replies. Missing embedding weights or FAISS trigger BM25 retrieval. For a standalone export, install the packaging dependencies with `CMAKE_ARGS="-DGGML_METAL=on" .venv/bin/pip install -r requirements-dev.txt` and run `tools/build_app.sh`.

### Controls

| Input | Action |
|---|---|
| WASD or arrow keys · Shift · Space | Move · run · jump |
| Hold right mouse button and drag · mouse wheel | Orbit camera · zoom |
| Left-click a character or object · E | Walk to and interact · interact in reach |
| Type and press Enter or click **Send** | Speak to the current character |
| F · Q | Strike nearest foe in reach · use a healing potion |
| I or Tab · J · Esc | Inventory · journal · close panel or pause |
| F3 · F5 · F9 | AI trace · quick save · quick load |

For a quick demonstration, press **F3**, click Sir Aldric at the Castle Entrance, and ask “Good evening, Sir Aldric. I have come to lift the curse on this castle. Would you trust me with the gate key?” Look for the retrieved passages, proposed and applied action, and the **scripted outcome + local AI** tag. The [AI inspector](tools/dashboard/README.md) can compare retrieval modes and prompts or replay a consequential turn from a named state without a full playthrough. [Spoiler-free gameplay guide](GAMEPLAY_GUIDE.md)

## Architecture and course techniques

The Godot 3D client launches a Python backend over authenticated loopback HTTP. On a dialogue turn, LangGraph guards the input, routes the intent, retrieves permitted knowledge, proposes and validates an action, then generates and checks the reply. The Python engine owns inventory, combat, quest state, saves, and endings. The model can supply language and scores for allowed decisions. The engine alone applies validated actions, with a player confirmation for verdicts and for restoring Aldric's trust after theft. [Architecture and repository layout](ARCHITECTURE.md)

| Technique | Application | Lecture slides |
|---|---|---|
| Local autoregressive generation | Quantized Qwen3.5-4B via llama.cpp and Metal generates NPC dialogue, introductions, and epilogue framing. | L2 35–37, 57–61; L3 67–73; L7 12 |
| Structured and few-shot prompts | Delimited player input, NPC persona, quest phase, and recent turns. Gated examples for intent. Dialogue replies use zero-shot prompts. | L4a 43–44; L5 79–92, 96–97; L8 47 |
| Gated RAG and vector retrieval | Character and progression gates precede ranking. Dialogue uses BGE embeddings with a FAISS index. BM25 serves the narrator and fallback. Hybrid ranking remains available for comparison. | L3 5–7; L5 102–123; L8 55–64 |
| SemIf scoring and routing | Rules, scores over phase-appropriate options, a keyword fallback, and a second yes/no score for consequential intents. | L7 6–12, 15–16; L8 72 |
| LangGraph orchestration | Conditional paths run templates, generation, validation, retries, and fallback. | L6 6–13, 15 |
| Constrained decoding and checked generation | JSON grammar constrains reply format. Validation gives retry feedback. Fixed text states applied outcomes and recaps recorded events. | L5 88, 92; L8 verification deck 8–12, 31–40, 50–55, 83–89 |
| Responsible AI and formal verification | Reply provenance and local processing, evaluation datasheets, player confirmation, rule-model proofs and differential tests. | L4b 7–8, 19–20, 50–52, 71–74; L8 74 and verification deck 55–64, 97–103 |
| Developer tools and experiments | Streamlit inspection, AI-assisted development with Claude Code, and an independent encoder fine-tuning experiment including LoRA. | L4a 69–75, 84–85, 98–105; L5 43–45; L6 2–4, 15; L8 41–42, 66–68 |

Slide numbers are one-based PDF pages. The verification deck is *Generation You Can Verify*. [Course alignment and source evidence](COURSE_ALIGNMENT.md) · [Prompt versions and AI assistance disclosure](PROMPT_LOG.md)

## Experimental results and design decisions

| Recorded comparison | Result and decision |
|---|---|
| v4 E12 · BM25, semantic, and hybrid retrieval | Hit@3 was 50/87, **65/87**, and 56/87, respectively. Semantic also improved blind-rated answer correctness over BM25 on paired items. Adopted semantic for dialogue and kept BM25 for narration and fallback. |
| v4 E13 · Zero-shot vs. few-shot | Router accuracy rose from 189/240 to **204/240**, with about 0.57 s extra median decision time. Reply validation was 66/70 in both arms. Adopted examples for intent and kept zero-shot replies. |
| v4 E14 · Frozen probe, LoRA, and full fine-tuning | Mean held-out accuracy was 73.8%, 75.1%, and 74.4%, versus **85.0%** for the few-shot router. The trained variants also produced more false consequential intents. Kept the router. |
| v3 E11 · LLM action proposals, engine-only validation, and full pipeline | Unauthorized changes were 72/103, 17/103, and **0/103**, respectively. The engine filters invalid actions and the full pipeline also checks the player's intent. |
| v2 E4d and E6 · Fixed action text and grounded epilogue | Blind-labelled action contradictions fell from 12/51 to **0/51**. Epilogues with event errors fell from 20/24 to **6/24**. The model supplies dialogue and framing while recorded facts anchor outcomes. |

The project chose local inference over the earlier OpenRouter-backed narration for offline play and privacy, and Godot over the earlier Streamlit interface for 3D exploration. The direct LLM action route and a model judge alone both allowed unauthorized outcomes in controlled comparisons. AI can add variety to the delivery while the same quest rules apply on every route. [Concise evaluation tables](EVALUATION_SUMMARY.md) · [Full methods and recorded evidence](EVALUATION.md) · [Development decisions](DEVELOPMENT_LOG.md)

## Responsible AI, verification, and testing

Gameplay uses local models and has no telemetry or API-key requirement. Reply labels identify local AI, scripted text, or a combination. The F3 overlay exposes scores, retrieval, prompt and validation diagnostics. The retriever filters hidden knowledge and the output checker looks for leakage, invented entities, and unsupported state claims. Player menus confirm selected lasting choices. [Threat model and residual risks](RESPONSIBLE_AI.md)

Dafny proves invariant preservation, NPC authority, and specific winning routes in the rule model. Differential tests compare the compiled model and the Python engine. Generated dialogue, the Godot client, and the end-to-end application are covered by tests and evaluation within their respective scopes. [Dafny rule model](verification/GameRules.dfy) · [Verification scope](ARCHITECTURE.md#14-dafny-model-v3)

| Recorded final v4 run, 2026-12-09 | Result |
|---|---|
| Python tests | 1,689 passed |
| Dafny 4.11.0 | 198 verified, 0 errors |
| Godot script, client, interaction, and level checks | 37 scripts loaded, 329 client, 241 interaction, and 139 level checks passed |
| Windowed input with real backend and model | 65 passed |
| Exported app with outbound network denied | Peaceful, combat, and vigil routes reached their endings. Zero non-loopback endpoints were observed. |
| Frozen backend smoke checks | Bundled semantic retrieval and the post-theft trust confirmation passed. |

[Final run logs](docs/runs/v4_final_run4/README.md) · [Test report and earlier runs](TEST_REPORT.md)

### Known limitations

- Dialogue can invent details, repeat hints, contradict state, or leak paraphrased clues. E10's reviewed sample identified two leak cases in 90 lines, one borderline. The journal and engine messages are authoritative.
- The intent router can misread indirect requests or apologies. Confirmation intercepts some lasting outcomes. The v4 trust check still found the original apology misclassification.
- Full offline routes and windowed input were automated. Human playtesting, broader hardware compatibility, and generalization beyond the project's English evaluation inputs remain unverified. Full v4 dialogue turns took about 8 seconds at the median across the recorded exported routes.
- The shipped build targets Apple Silicon macOS and has no sound.

## Credits and submission files

The 3D art and animations are from Kay Lousberg's KayKit packs (CC0). Six 2D icons and portraits are inherited from OpenAI Images API generation in HW6/HW7. Three evidence icons were drawn in code. The local models are Qwen3.5-4B Q4_K_M (Apache-2.0, GGUF by bartowski) and BAAI bge-small-en-v1.5 Q8_0 (MIT, GGUF by CompendiumLabs). [Asset and software credits](ASSET_CREDITS.md) · [Model sources, licences, and hashes](models/README.md)

For the Gradescope ZIP, include the current source, screenshots, this README, and recorded evaluation evidence. Exclude the exported app, model weights and checkpoints, virtual environments, and other large local artifacts. The model download instructions above are available for both game models.

| Large file | University cluster location |
|---|---|
| Dialogue GGUF, about 3.01 GB | Unknown. Add the verified cluster path if staged. |
| Embedding GGUF, about 36.8 MB | Unknown. Add the verified cluster path if staged. |
| Exported macOS app, about 3.2 GB | Unknown. The local build, when present, is `build/MysteriousCastle.app`. |
| Optional E14 base weights and checkpoints | Unknown. E14 downloads are documented in the [fine-tuning guide](tools/finetune/README.md). |

[Project specification](SPEC.md) · [Story and endings (spoilers)](STORY.md) · [Level design](LEVEL_DESIGN.md) · [AI inspector instructions](tools/dashboard/README.md)
