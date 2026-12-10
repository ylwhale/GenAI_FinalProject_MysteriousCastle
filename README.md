
# Mysterious Castle: The Curse of Morvane

Generative AI · Final Project

**Author:** Jingyu Huang

**Mysterious Castle** is an offline, third-person 3D RPG for Apple Silicon Macs. Explore 18 locations across three levels, question five characters in natural language, and gather evidence about the night Castle Morvane fell. The player's discoveries and choices open three winning endings through persuasion, combat, or taking up the vigil. The v4 release adds semantic retrieval, few-shot intent routing, and an optional developer inspector to the three-level game introduced in v3.

## Objectives

- Build a complete single-player 3D RPG whose characters converse in free natural language through a quantized model that runs locally, with no API key or network access during play.
- Ground each character's answers in a gated knowledge base, so that a character knows only what it should, when it should.
- Keep a deterministic engine in charge of every state change: the model proposes, and validated rules decide.
- Apply a range of course techniques, measure them against baselines, and record both adopted and rejected approaches.
- Ship the result as a standalone macOS application, checked by automated tests, offline end-to-end runs, and a formally verified rule model.

## Download and Play

**[Download Mysterious Castle v4 — Standalone macOS Application](https://drive.google.com/file/d/1ioMvTLguO_T6NbuL0AvJkzGo1VeKPVjG/view?usp=sharing)**

| Information | Details |
|---|---|
| Release | v4 |
| Platform | macOS (Apple Silicon: M1 or later) |
| Download file | MysteriousCastle-v4-macOS-arm64.dmg |
| Download size | Approximately 3.21 GB |
| Internet connection during gameplay | Not required |
| Additional software or model installation | Not required |
| API key or AI subscription | Not required |
| Tested hardware | Apple M4 with 24 GB RAM |

### Installation Instructions

1. Download the DMG file using the link above.
2. Double-click `MysteriousCastle-v4-macOS-arm64.dmg`.
3. Drag `MysteriousCastle.app` into the Applications folder.
4. Open the Applications folder and double-click MysteriousCastle.
5. Wait until the main menu displays **Local AI ready**.
6. Select **New Game**, enter your character's name, and begin exploring the castle.

The standalone application includes:

- The Godot 3D game and all required gameplay assets.
- The packaged Python backend and runtime dependencies.
- The local Qwen3.5-4B language model for AI-generated NPC conversations.
- The BGE embedding model for semantic knowledge retrieval.
- The FAISS vector index, knowledge base, and dialogue prompts.
- The game-state engine and AI validation mechanisms.

Players do not need to install Python, Godot, Ollama, or any separate AI models. After downloading and installing the application, gameplay and AI-powered NPC conversations run locally without an internet connection.

### macOS Security Notice

The application is ad-hoc signed but is not Apple-notarized. macOS may display a security warning when opening the downloaded application for the first time.

If you trust this application and macOS blocks its launch because the developer cannot be verified:

1. Open **System Settings**.
2. Navigate to **Privacy & Security**.
3. Locate the security notification for MysteriousCastle.
4. Select **Open Anyway**, if available.
5. Confirm that you want to open the application.

Google Drive may also display a warning that the DMG is too large to scan for viruses.

The current release targets Apple Silicon Macs. Windows, Linux, and Intel-based Macs are not supported by this standalone build. Performance may vary depending on available memory and hardware.

## Game Overview

The game continues the castle adventure of the HW6/HW7 homework. Three hundred years ago, on the Hollow Night, Castle Morvane fell under a curse: nobody inside ages, leaves, or finds rest. Travellers are told a simple story: a monster lives beneath the castle, and killing it will end the curse. The player arrives as one more traveller and soon finds that the official account may not be the whole truth.

| Level | Setting |
|---|---|
| I · The Silent Kingdom | The gate, the moonlit courtyard, the barracks, the chapel, and the Great Library |
| II · The Forgotten Truth | The royal galleries and chambers, where the truth was hidden in three pieces |
| III · The Heart of Darkness | Catacombs, ancient seals, and the prison beneath the castle |

The five characters who can be questioned are **Sir Aldric**, Knight of the Gate; **Old Tomas**, the groundskeeper; **Archivist Elowen**, Keeper of the Great Library; **the Hollow Knight**, Guardian of the Throne; and **the Shadow**, imprisoned beneath the castle. Lady Isolde, the castle's ruler on the Hollow Night, is heard only through what she left behind.

- Free-text conversations in which each character knows only what its role and the player's progress allow, and remembers earlier turns.
- Evidence gathering through books, inscriptions, and hidden objects. What the player has found changes what characters admit and which choices open.
- Puzzles, locked doors, seals, and simple combat, all decided by the game engine.
- Three winning endings, *The Dawn of Redemption* (peace), *Victory at a Cost* (combat), and *The Eternal Guardian* (the vigil), plus defeat. Each epilogue retells the player's recorded choices.
- A journal, inventory, three save slots with an autosave, an F3 AI trace, and scripted dialogue whenever the model is off or loading.

[Story and endings (spoilers)](STORY.md) · [Spoiler-free gameplay guide](GAMEPLAY_GUIDE.md)

## Screenshots and Video

| Castle Entrance | Sir Aldric with the F3 AI Overlay |
|---|---|
| ![Third-person view of the player at the Castle Entrance](docs/screenshots/peaceful_01_castle_gate.png) | ![Sir Aldric's dialogue and the in-game AI trace](docs/screenshots/peaceful_03_ai_debug_overlay.png) |
| **Royal Galleries** | **Ancient Catacombs** |
| ![The Royal Galleries on Level II](docs/screenshots/peaceful_18_royal_gallery.png) | ![The Ancient Catacombs on Level III](docs/screenshots/peaceful_40_catacombs.png) |

AI moments from the peaceful route (story spoilers):

| Decision-model intent, fixed outcome sentence, model line | Player confirmation before a verdict is applied |
|---|---|
| ![Sir Aldric hands over the iron key; the reply is tagged scripted outcome + local AI](docs/screenshots/peaceful_02_dialogue_aldric.png) | ![The Forgive Sir Aldric? menu with Forgive him and Not yet](docs/screenshots/peaceful_36_verdict_forgive_confirm.png) |
| **Persuasion instead of combat** | **Epilogue retold from the game record** |
| ![The Hollow Knight lowers his sword after the remind_name intent](docs/screenshots/peaceful_32_dialogue_hollow_knight.png) | ![The Dawn of Redemption ending screen](docs/screenshots/peaceful_55_ending_screen.png) |

These screenshots were captured in the exported v3 game during an offline playthrough. v4 retains the same visuals and adds semantic retrieval and few-shot intent examples to the dialogue pipeline. The AI traces shown therefore come from the v3 pipeline (BM25 retrieval, zero-shot intent prompts).

[Full screenshot set](docs/screenshots/)

- **Demo video:** Pending. **Action required:** add the video link or location and check that the grader can open it.
- **GitHub repository:** [GenAI_FinalProject_MysteriousCastle](https://github.com/ylwhale/GenAI_FinalProject_MysteriousCastle). **Action required:** the instructor asks that the repository be shared with the GitHub user `mspertus`; confirm that this account has access before submitting.
- **Standalone application:** [Download macOS DMG](https://drive.google.com/file/d/1ioMvTLguO_T6NbuL0AvJkzGo1VeKPVjG/view?usp=sharing)

## Hardware and Software Requirements

| Component | Requirement or recorded version |
|---|---|
| Hardware | Apple Silicon Mac with Metal. Tested only on an Apple M4 (10-core CPU) with 24 GB unified memory. |
| Operating system | macOS 26.6.2 (arm64), the only version tested. |
| Memory | The backend used about 3.2–3.4 GB RSS with Metal offload (E5, v2), plus Godot. Machines with 8 GB are untested. |
| Disk | DMG about 3.21 GB; installed app about 3.2 GB. From source: dialogue GGUF 3.01 GB and embedding GGUF 36.8 MB, plus the virtual environment. |
| Playing the DMG | Nothing else: no Python, Godot, model download, network connection, or API key. |
| Running from source | Godot 4.7.2, Python 3.13 (3.13.14 recorded), the macOS C/C++ build tools for the Metal build of llama-cpp-python, and `requirements.txt` (llama-cpp-python 0.3.35, LangGraph 1.2.20, faiss-cpu 1.16.1). |
| Building and testing | `requirements-dev.txt` (pytest 9.2.0, hypothesis 6.170.29, PyInstaller 6.22.3) and the Godot 4.7.2 macOS export templates. |
| Formal verification | Dafny 4.11.0 for `tools/verify.sh`. Not needed to play. |
| Optional AI inspector | Streamlit 1.68.0 from `requirements-dashboard.txt`. |
| Optional E14 experiment | A separate `.venv-ft` with `requirements-finetune.txt` (torch 2.11.0, transformers 5.27.0) and a 134.4 MB base-model download. |

## Install and Launch from Source

This section is intended for developers, researchers, and graders who want to inspect, modify, rebuild, or reproduce the project from its source code.

Players who only want to experience the game should use the standalone DMG provided in the **Download and Play** section instead.

The tested environment and the exact versions are listed under [Hardware and Software Requirements](#hardware-and-software-requirements).

For a source launch, install Godot 4.7.2, Python 3.13, and the macOS C/C++ build tools. Use the matching Godot macOS export templates if you build the standalone app.

### Clone the Repository

```bash
git clone https://github.com/ylwhale/GenAI_FinalProject_MysteriousCastle.git
cd GenAI_FinalProject_MysteriousCastle
```

### Install Dependencies and Download Models

Run the following commands from the project root.

```bash
python3.13 -m venv .venv

CMAKE_ARGS="-DGGML_METAL=on" .venv/bin/pip install -r requirements.txt

.venv/bin/pip install huggingface_hub

.venv/bin/hf download bartowski/Qwen_Qwen3.5-4B-GGUF Qwen_Qwen3.5-4B-Q4_K_M.gguf --local-dir models

.venv/bin/hf download CompendiumLabs/bge-small-en-v1.5-gguf bge-small-en-v1.5-q8_0.gguf --local-dir models/embeddings

shasum -a 256 models/Qwen_Qwen3.5-4B-Q4_K_M.gguf models/embeddings/bge-small-en-v1.5-q8_0.gguf

godot --path godot
```

Before launching, compare the printed hashes with [the model manifest and setup guide](models/README.md).

The downloads and dependency installation need internet once. Godot starts the local backend automatically.

Select **New Game**, enter a name or choose **Use "Traveler"**, and wait for the model status to show readiness before demonstrating AI dialogue.

Missing dialogue weights trigger scripted replies. Missing embedding weights or FAISS trigger BM25 retrieval.

### Build the Standalone Application

To build the standalone macOS application from source, install the packaging dependencies and run the existing build script:

```bash
CMAKE_ARGS="-DGGML_METAL=on" .venv/bin/pip install -r requirements-dev.txt

bash tools/build_app.sh
```

Once the build is complete, launch the exported application:

```bash
open build/MysteriousCastle.app
```

The resulting application bundles the game, Python backend, available local AI models, and required runtime dependencies.

The prebuilt DMG provided above avoids the need to perform these installation and build steps manually.

## Controls

| Input | Action |
|---|---|
| WASD or arrow keys · Shift · Space | Move · run · jump |
| Hold right mouse button and drag · mouse wheel | Orbit camera · zoom |
| Left-click a character or object · E | Walk to and interact · interact in reach |
| Type and press Enter or click **Send** | Speak to the current character |
| F · Q | Strike nearest foe in reach · use a healing potion |
| I or Tab · J · Esc | Inventory · journal · close panel or pause |
| F3 · F5 · F9 | AI trace · quick save · quick load |

### Quick GenAI Demonstration

For a quick demonstration of the implemented Generative AI techniques:

1. Start a new game and wait for the local AI model to become ready.
2. Press **F3** to enable the AI diagnostics overlay before opening a conversation. F3 has no effect while a panel is open; **Settings → Show AI debug overlay (F3)** also turns it on.
3. Click Sir Aldric at the Castle Entrance.
4. Ask:

   > Good evening, Sir Aldric. I have come to lift the curse on this castle. Would you trust me with the gate key?

5. Examine the retrieved passages, proposed and applied action, and the **scripted outcome + local AI** tag.
6. To see the keyword-fallback route, untick **Settings → AI dialogue (local language model)** and talk to a character again.

The [AI inspector](tools/dashboard/README.md) can compare retrieval modes and prompts or replay a consequential turn from a named state without a full playthrough. The inspector is a separate developer tool with its own setup instructions.

[Spoiler-free gameplay guide](GAMEPLAY_GUIDE.md)

## Architecture and Course Techniques

The Godot 3D client launches a Python backend over authenticated loopback HTTP.

On a dialogue turn, LangGraph guards the input, routes the intent, retrieves permitted knowledge, proposes and validates an action, then generates and checks the reply.

The Python engine owns inventory, combat, quest state, saves, and endings. The model can supply language and scores for allowed decisions. The engine alone applies validated actions, with a player confirmation for verdicts and for restoring Aldric's trust after theft.

[Architecture and repository layout](ARCHITECTURE.md)

### AI Workflows

```text
Godot 4.7.2 client ── HTTP/JSON on 127.0.0.1, per-launch token ──► Python backend (engine + AI)

POST /dialogue: LangGraph dialogue graph (12 nodes)
  guard            strip special tokens, cap length, flag injection patterns
  classify         rules → SemIf decision model over ≤ 16 phase options (few-shot) → keywords;
                   a consequential intent needs p ≥ 0.5 and a SemIf yes/no confirmation
  retrieve         knowledge gate first, then semantic top 3 (bge-small + FAISS, cosine ≥ 0.55);
                   BM25 when the embedding model or FAISS is missing
  propose          fixed NPC policy maps the intent to an allowlisted action, or to none
  validate_action  NPC allowlist and engine preconditions
  apply            engine applies under the state lock; a verdict or the post-theft apology
                   becomes a pending confirmation instead
  select_model     ├─ template: refusals, confirmation questions ──────────────► finalize
                   ├─ fallback: model off, loading, or unavailable ────────────► finalize
                   └─ generate: grammar-constrained JSON line (on action turns, a fixed
                      outcome sentence plus one model sentence)
  validate_output  schema, speaker, entities, secrets, false claims, outcome consistency;
                   pass → finalize · fail → one retry with the checker's feedback → fallback
  finalize         NPC memory, provenance tag, F3 trace

POST /confirm      Accept → engine re-checks preconditions and applies · Decline → no change
Interactions       turn graph: validate → apply_rules → narrate (fixed event text)
Narrator           area intros: local model over BM25-ranked location facts (scripted if busy)
                   epilogue: fixed recap of the game record + checked model opening and closing
```

### Course Techniques

| # | Technique | Status | Use in this project | Lecture slides |
|---|---|---|---|---|
| 1 | Prompt engineering | Gameplay | Versioned prompts with labelled persona, goal, style, rule, and output sections (COSTAR-like), delimited untrusted input, and yes/no condition checks. | L1 12–13; L5 72–100; L8 41–50 |
| 2 | Few-shot prompting | Gameplay (intent only) | Gated examples for the intent decision. Few-shot replies were tested in E13 and not adopted. | L4a 43–46; L5 79–84; L8 47 |
| 3–5 | RAG with knowledge gating; embeddings and cosine similarity; vector index | Gameplay | Character and progress gates before ranking, over 140 chunks of 69 documents. Since v4, bge-small-en-v1.5 Q8_0 (384-d) vectors in an exact FAISS `IndexFlatIP` rank dialogue turns. BM25 ranks narration and is the fallback. | RAG: L5 102–106; L8 51–54; W7-supp 5. Embeddings: L3 17–19; L5 107–116; L8 55–61. FAISS: L5 121–125; L8 62–64 |
| 6 | LangGraph orchestration | Gameplay | The 12-node dialogue graph above, and a turn graph for interactions. | L6 7–12, 15; L8 66–67 |
| 7–8 | Decision models (SemIf) and routing | Gameplay | Softmax over option letters from one forward pass, for intent, yes/no confirmation, Sir Aldric's respect judgement, and the outcome-consistency check. Routing is a local cascade over one model, not a multi-model router. | L7 6–12, 15–16; L8 70, 72 |
| 9–10 | Small local model inference; packaging as an application | Gameplay | Qwen3.5-4B Q4_K_M through llama-cpp-python on Metal, thinking off, a 4,096-token context, temperature 0.7 for NPC lines, 0.8 for narration, 0 for classification. Godot client and frozen backend in one 3.2 GB app. | L2 56–61; L4a 61–64; L7 2, 8–10; L8 69. Packaging: L5 127; L6 5–6 |
| 11–12 | Constrained decoding; generate-then-verify | Gameplay | JSON schemas compiled to llama.cpp GBNF grammars. The model picks labels from closed sets, fixed policy maps them to allowlisted actions, and the engine checks them. Validators retry once with feedback, then fall back. Outcomes are stated in fixed text. | W8-supp 2–12, 31–49, 83–89; L8 7 |
| 13 | Human-in-the-loop confirmation | Gameplay | Verdicts (v3) and the post-theft apology (v4) wait for the player; the engine re-checks on `POST /confirm`. | W7-supp 17 |
| 14 | Responsible AI safeguards | Gameplay | Local processing, no telemetry, loopback with a per-launch token, injection guard, provenance tags, F3 overlay, scripted refusals, knowledge gating, grounded epilogue, and no tools for the model. | L4b 2–9, 20, 71–72; L5 13–15 |
| 15 | Hybrid retrieval (reciprocal rank fusion, k = 60) | Experiment (E12) | Selectable, not the default. | W7-supp 5 |
| 16 | Fine-tuning: linear probe, LoRA, full | Experiment (E14) | bge-small intent classifiers in a separate environment; not adopted. | L2 10–20, 38–41; L5 42–45; L8 40–42 |
| 17 | LLM as an action-choosing agent | Experiment (E4a, E11, E13) | Grammar-constrained proposer whose choice the harness executes (E4a, E11) or only scores (E13); a rejected baseline. | L1 95–97; L4a 50–52; L6 9, 13 |
| 18 | Evaluation methodology | Experiment | Baselines, a datasheet for the evaluation datasets, a development/test split, paired exact McNemar tests, Wilson intervals, Hit@k and MRR, latency, and blind labels from three AI-agent annotators. | L2 40–41; L4b 51, 73–74; W7-supp 5 |
| 19 | Streamlit application | Tool (optional) | AI inspector for retrieval modes, prompts, and single turns from named states. | L6 2–4, 15; L8 66, 68 |
| 20 | AI-assisted programming with Claude Code | Development | Plans, subagents, independent AI reviewers, and test-first fixes. The assistant also wrote the evaluation datasets and documentation; 30 of the 32 commits through `70f780a` carry a co-author trailer. | L4a 2–7, 69, 84–85, 98–100, 105–112; L7 3–5; L8 5–8 |
| 21 | Formal verification with Dafny | Development | A rule model with proofs, and a differential test against the Python engine. | L8 7, 74; W8-supp 53–61, 97–103 |
| 22–23 | Hosted LLM APIs and routing; text-to-image | Earlier version | OpenAI narration (HW6) and OpenRouter Auto routing (HW7). Six HW6/HW7 icons and portraits from the OpenAI Images API ship as 256×256 copies; nothing is generated at runtime. | APIs: L1 101–105; L7 11–12, 16. Images: L1 45; L3 47–59 |

The table covers 23 implemented techniques: 14 in gameplay, 4 experiments and 1 optional tool, 2 in development, and 2 used only in the HW6/HW7 versions, so 21 are in the current v4 project. Main slide techniques not implemented: chain-of-thought or reasoning modes (thinking is off), Graph RAG and multi-step RAG, MCP, agent skills and instruction files, meta-agents (ADAS, DSPy), RLHF, reinforcement learning or pretraining, runtime image generation, fairness metrics and bias mitigation, differential privacy, and proof assistants.

Slide numbers are one-based PDF pages. W7-supp is the Week 7 *Meta Agents* deck, and W8-supp is the Week 8 *Generation You Can Verify* deck.

[Course alignment and source evidence](COURSE_ALIGNMENT.md) · [Prompt versions and AI assistance disclosure](PROMPT_LOG.md)

## Experimental Results and Key Findings

E1–E7 ran on the earlier four-area v2 game, E8–E11 on the v3 game, E12 and E13 on the v4 backend with the v3 world, and E14 in the separate `tools/finetune/` code on v4's intent data. The worlds differ, so compare methods within an experiment.

| Recorded Comparison | Result and Decision |
|---|---|
| v4 E12 · BM25, semantic, and hybrid retrieval | Hit@3 was 50/87, **65/87**, and 56/87, respectively. Semantic also improved blind-rated answer correctness over BM25 on paired items. Adopted semantic for dialogue and kept BM25 for narration and fallback. |
| v4 E13 · Zero-shot vs. few-shot | Router accuracy rose from 189/240 to **204/240**, with about 0.57 s extra median decision time. Reply validation was 66/70 in both arms. Adopted examples for intent and kept zero-shot replies. |
| v4 E14 · Frozen probe, LoRA, and full fine-tuning | Mean held-out accuracy was 73.8%, 75.1%, and 74.4%, versus **85.0%** for the few-shot router. The trained variants also produced more false consequential intents. Kept the router. |
| v3 E11 · LLM action proposals, engine-only validation, and full pipeline | Unauthorized changes were 72/103, 17/103, and **0/103**, respectively. The engine filters invalid actions and the full pipeline also checks the player's intent. |
| v2 E4d, E6, and E6b · Fixed action text and grounded epilogue | Blind-labelled action contradictions fell from 12/51 to **0/51**. Epilogues with event errors fell from 20/24 to **6/24**; on six held-out histories that grounded epilogue had 17/24, and the revised epilogue prompt **1/24** (E6b). The model supplies dialogue and framing while recorded facts anchor outcomes. |
| v2 E2 · Structured prompt without and with gated BM25 RAG | Fact accuracy rose from 16/56 to **49/56** (p = 2.3 × 10⁻¹⁰). A gold document was in the top 3 for 27/28 questions. Retrieval, not prompt structure, made characters knowledgeable. |
| v2 E3 · Rules and keywords, SemIf router, direct LLM labels | Lenient accuracy was 114/161, 152/161, and 154/161. Router vs. direct on strict accuracy (137/161 vs. 140/161): p = 0.61. Only the router had **0** consequential misfires. Kept the router, with keywords as the fallback. |
| v2 E5 · Metal vs. CPU, context size, token cap | Dialogue turns with the intent forced took **3.91/5.11 s** at p50/p95 with Metal vs. 8.90/10.39 s on CPU. Context and token-cap changes did not change fact accuracy on the eight turns. Shipped full GPU offload. |
| v4 final runs 1–4 · Embedder threads in the exported game | Semantic retrieval took a median 930.8 and 857.4 ms per semantic turn (n = 14 of 17) in runs 1–2, then **7.8 and 7.2 ms** after limiting the embedder's batch threads to four (runs 3–4). Run 4's 17 route turns took **8.08 s** at the median. |

Key findings: retrieval made characters knowledgeable; a model choosing or judging actions alone allowed unauthorized outcomes, while the closed action space, engine rules, and confirmations allowed none in the v3 runs of E8 and E11; moving facts into fixed text removed contradictions that a model checker missed; and neither fine-tuned classifiers nor few-shot replies beat the prompted alternatives on held-out data. AI can add variety to the delivery while the same quest rules apply on every route.

[Concise evaluation tables](EVALUATION_SUMMARY.md) · [Full methods and recorded evidence](EVALUATION.md) · [Development decisions](DEVELOPMENT_LOG.md)

## Design Reasoning and Paths Not Taken

Status of each alternative: **Tested** means compared in a recorded experiment; **Earlier version** means used in HW6/HW7, v2, or v3; **Starter code** means it exists only in the Godot v0.1 starter, which was never run before this project; **Considered, not built** means a project document records it as considered and not built. **[Author to confirm]** marks reasoning that no project document states.

| Decision | What the game does, and why | Alternatives and their status | Evidence |
|---|---|---|---|
| Local small model | Qwen3.5-4B Q4_K_M runs in-process through llama-cpp-python on Metal. It is the GGUF file used in HW7; no other model or quantization was compared (EVALUATION.md §9), and why this size and quantization were chosen is **[Author to confirm]**. The assignment's acceptance criteria require actual local inference and offline play, and no player data leaves the machine. One loaded model serves both SemIf scoring, which needs raw logits, and generation. On the CPU alone, turns took 2.3× longer (E5). Only Apple Silicon Macs are supported; the documents note only that all target Macs support Metal (ARCHITECTURE.md §6), so the reason is **[Author to confirm]**. | OpenAI narration (HW6) and OpenRouter Auto routing (HW7): **Earlier version**, kept in `legacy/`. HW7's SemIf CLI subprocess, about 8 s per decision because it reloaded the model: **Earlier version**. A separate `llama-server` process, which the starter's `local_ai.gd` client needed: **Starter code**, not used by the game (`tools/run_llm_server.sh` is kept for manual experiments only). CPU only, a 2,048-token context, an 80-token cap: **Tested** in E5, with no benefit. | SPEC.md §6.1; ARCHITECTURE.md §6; EVALUATION.md §7, §9; models/README.md; DEVELOPMENT_LOG.md (starting point, deviations); COURSE_ALIGNMENT.md W8 final-project row |
| Engine authority | The Python engine owns every state change. The model only picks labels from closed option sets; a fixed policy maps them to allowlisted actions; the engine checks the actor, preconditions, and invariants. One implementation serves the game, tests, and experiments, and proposals are validated against the same state under one lock. | The LLM chooses the action: **Tested** and rejected in E4a (v2; 25/45 unauthorized changes) and E11 (v3), and with few-shot examples in E13 (v4; 45/103 unauthorized proposals, scored, not applied). Engine validation alone: **Tested** in E11, which still allowed unauthorized changes. A model judge given the rule: **Tested**, 34/119 unauthorized outcomes in E8 (v3). State kept in GDScript, as in the starter's `game_state.gd`: **Starter code**, not used by the game. Tools for the model: **Considered, not built** ("deliberately gets no tools"). | ARCHITECTURE.md §2; EVALUATION.md §6.1, §6.9, §6.12, §6.14; DEVELOPMENT_LOG.md (starting point); COURSE_ALIGNMENT.md W6 LangGraph row |
| Orchestration | Two LangGraph `StateGraph`s. HW7's rules, LangGraph workflow, and tests were reused directly, and the turn graph keeps HW7's validate → apply_rules → narrate shape. The 12-node dialogue graph is new; each node is a pure function of the graph state that can be unit-tested with a fake LLM, and conditional edges choose a template, model, retry, or fallback route. | HW7's interpret → validate → apply_rules → narrate → describe_scene → [illustrate] workflow: **Earlier version**; the interpret node was dropped because 3D interactions are explicit. No other orchestration approach is recorded in the project documents; any reason beyond reusing HW7's workflow: **[Author to confirm]**. | ARCHITECTURE.md §2; SPEC.md §1.1, §3 (A2); COURSE_ALIGNMENT.md W6 LangGraph row, "From homework to final project" |
| Intent decision | A router tries rules, then the SemIf decision model, then keywords. SemIf scores the current phase's options in one forward pass, and its probabilities allow risk-aware routing: a consequential intent needs p ≥ 0.5 and a yes/no confirmation. In E3 (v2), the router tied direct LLM labels and was the only method with no consequential misfire. | Direct, grammar-constrained LLM labels: **Tested** in E3, and in E13, where they reached 210/240 but with 13 false consequential intents against the router's 2. Rules and keywords alone: **Tested** in E3; kept as the fallback while the model loads. A fine-tuned classifier: **Tested** in E14 (below). | EVALUATION.md §4, §6.14 |
| Retrieval | Knowledge is filtered by character and progress before ranking. Dialogue ranks the visible chunks with bge-small-en-v1.5 embeddings in an exact FAISS index (cosine ≥ 0.55); BM25 ranks for the narrator and is the fallback. RAG made the v2 characters knowledgeable (E2). In E12 (v4), semantic ranking beat BM25 on Hit@3 (p = 0.0026), most of all on low-overlap questions (12/29 against 3/29). | BM25 only: **Earlier version** (v2 and v3), then **Tested** in E12. Embeddings had been rejected in v2 because BM25 met E2's need without a second model. Hybrid rank fusion: **Tested** in E12, below semantic (p = 0.0225); still selectable. Graph RAG, an approximate index, and a vector-database server: **Considered, not built**, given the small corpus. | EVALUATION.md §5, §6.13, §6.16; COURSE_ALIGNMENT.md W5 GraphRAG row; DEVELOPMENT_LOG.md Phase 3–5 |
| Few-shot prompting | Examples, chosen by fixed rules and the same gates as the knowledge base, are used for the intent decision only. In E13 (v4) they raised the router's accuracy (p = 0.0167), at a latency cost. | Zero-shot intent prompts: **Earlier version** (v2 and v3). Few-shot NPC replies: **Tested** in E13, with no measured gain (the same first-attempt pass rate, state contradictions 3/69 zero-shot vs. 6/70 few-shot, longer prompts). Few-shot action proposer: **Tested**, kept as an evaluation baseline only. | EVALUATION.md §6.14, §6.16 |
| Checked generation | NPC lines, area intros, and epilogue framing are grammar-constrained JSON. Validators check schema, speaker, entities, secrets, and false state claims, retry once with feedback, then fall back to a scripted line. Facts the model got wrong were moved into fixed text: an outcome sentence on action turns (E4d, v2) and a recap of the game record in the epilogue (E6, E6b). | A SemIf check that the line agrees with the applied action: **Tested** in E4c, caught 1 of 5 contradictions; kept, and reported as weak. Free-form epilogue: **Tested** in E6. Decoding without the grammar: **Tested**, identical labels in E3 and 69/70 and 68/70 schema-valid replies in E13; the grammar is kept as a structural guarantee. | EVALUATION.md §4, §6.3–§6.7, §6.14; COURSE_ALIGNMENT.md W8 rows |
| Player confirmations | A verdict on Sir Aldric (v3) and, since v4, an apology that would restore his trust after the theft wait for the player's choice; the engine re-checks preconditions before applying. A SemIf yes/no confirmation was added after an E4 misfire ended a game (held-out near-misses 1/11 → 0/11). The v4 regression check then read a neutral line as an apology (E8 item per067, 1/119), and the project owner chose to add the trust confirmation; on the same items it was offered instead of applied (0/119 applied in the turn). | The routed intent decides alone: **Tested** in E8, 37/119 unauthorized outcomes. Apology applied in the turn: **Earlier version** (v3), measured in the regression check. Fixing per067 with a new example: **Considered, not built**, because E8 is evaluation data. | EVALUATION.md §6.2, §6.9, §6.16.1, §6.16.3; COURSE_ALIGNMENT.md "Beyond the slides" |
| Fine-tuning | No model is trained; both models are used as published. In E14 (v4), a probe on the frozen encoder, LoRA, and full fine-tuning of bge-small reached 91.4–92.7% on validation but stayed below the few-shot router on held-out data, with 9–26 false consequential predictions per seed against 2. | Probe, LoRA, and full fine-tuning: **Tested**, not adopted. Fine-tuning the dialogue model, or RLHF: **Considered, not built**; prompts, RAG, and constrained decoding met the need, and training would make behaviour harder to audit than prompts plus rules. | EVALUATION.md §6.15; [tools/finetune/README.md](tools/finetune/README.md); COURSE_ALIGNMENT.md W5 fine-tuning row |
| 3D client | A Godot 4.7.2 client renders the state the backend returns and never changes gameplay facts itself. The final-project brief requires a 3D game; Godot was kept because the starter existed, it has a good macOS export, and GDScript is enough. Streamlit returned in v4 only as an optional inspector that the game never imports. | Streamlit game interface: **Earlier version** (HW6 and HW7). | SPEC.md §1.1; ARCHITECTURE.md §2, §6; COURSE_ALIGNMENT.md W6 Streamlit row; [tools/dashboard/README.md](tools/dashboard/README.md) |
| Formal verification | Dafny proves invariant preservation, transition safety, NPC authority, ending conditions, and three winning routes for a model of the rules (198 verified, 0 errors). The game runs the Python engine; differential tests compare it with the compiled model step by step, so that link is tested, not proved. | No alternative is recorded in the project documents. Why a separate Dafny model is verified rather than the Python engine itself: **[Author to confirm]**. | ARCHITECTURE.md §8, §14; RESPONSIBLE_AI.md §3 |

## Responsible AI, Verification, and Testing

Gameplay uses local models and has no telemetry or API-key requirement. Reply labels identify local AI, scripted text, or a combination.

The F3 overlay exposes scores, retrieval, prompt and validation diagnostics. The retriever filters hidden knowledge and the output checker looks for leakage, invented entities, and unsupported state claims. Player menus confirm selected lasting choices.

Fairness was not evaluated: the game collects no demographic data, and no bias metric was computed. There is no toxicity classifier; character tone is controlled only by persona and prompt rules.

[Threat model and residual risks](RESPONSIBLE_AI.md)

Dafny proves invariant preservation, NPC authority, and specific winning routes in the rule model. Differential tests compare the compiled model and the Python engine.

Generated dialogue, the Godot client, and the end-to-end application are covered by tests and evaluation within their respective scopes.

[Dafny rule model](verification/GameRules.dfy) · [Verification scope](ARCHITECTURE.md#14-dafny-model-v3)

| Recorded Final v4 Run, 2026-12-09 | Result |
|---|---|
| Python tests | 1,689 passed |
| Dafny 4.11.0 | 198 verified, 0 errors |
| Godot script, client, interaction, and level checks | 37 scripts loaded, 329 client, 241 interaction, and 139 level checks passed |
| Windowed input with real backend and model | 65 passed |
| Exported app with outbound network denied | Peaceful, combat, and vigil routes reached their endings. Zero non-loopback endpoints were observed. |
| Frozen backend smoke checks | Bundled semantic retrieval and the post-theft trust confirmation passed. |

[Final run logs](docs/runs/v4_final_run4/README.md) · [Test report and earlier runs](TEST_REPORT.md)

### Known Limitations

- Dialogue can invent details, repeat hints, contradict state, or leak paraphrased clues. E10's reviewed sample identified two leak cases in 90 lines, one borderline. The journal and engine messages are authoritative.
- The intent router can misread indirect requests or apologies. Confirmation intercepts some lasting outcomes. The v4 trust check still found the original apology misclassification.
- Full offline routes and windowed input were automated. Human playtesting, broader hardware compatibility, and generalization beyond the project's English evaluation inputs remain unverified.
- In the exported game, a full v4 dialogue turn took about 8 seconds at the median (8.08 s in final run 4).
- The evaluation datasets were written by the AI assistant, and the blind labels came from three AI-agent annotators, not people. The v4 defaults were chosen after reading the test results, so their margins are not independent estimates.
- The shipped build targets Apple Silicon macOS and has no sound.
- The standalone application is not Apple-notarized and may require first-launch approval.
- Compatibility with other Apple Silicon hardware configurations has not been independently verified.

## Credits and Submission Files

The 3D art and animations are from Kay Lousberg's KayKit packs (CC0). Six 2D icons and portraits are inherited from OpenAI Images API generation in HW6/HW7. Three evidence icons were drawn in code.

The local models are Qwen3.5-4B Q4_K_M (Apache-2.0, GGUF by bartowski) and BAAI bge-small-en-v1.5 Q8_0 (MIT, GGUF by CompendiumLabs). The SemIf direct-scoring protocol is re-implemented from SemIf-OpenJev (MIT); no SemIf code is bundled.

[Asset and software credits](ASSET_CREDITS.md) · [Model sources, licences, and hashes](models/README.md)

### Submission Resources

| Resource | Location |
|---|---|
| Complete source code and development history | [GitHub repository](https://github.com/ylwhale/GenAI_FinalProject_MysteriousCastle) |
| Standalone playable application | [Download macOS DMG](https://drive.google.com/file/d/1ioMvTLguO_T6NbuL0AvJkzGo1VeKPVjG/view?usp=sharing) |
| Gameplay screenshots | [Screenshot directory](docs/screenshots/) |
| Demonstration video | Pending (**Action required:** add the link or location) |
| Experimental results summary | [EVALUATION_SUMMARY.md](EVALUATION_SUMMARY.md) |
| Detailed evaluation methods and evidence | [EVALUATION.md](EVALUATION.md) |
| Course technique alignment | [COURSE_ALIGNMENT.md](COURSE_ALIGNMENT.md) |
| Design reasoning and development history | [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md) |
| Prompts and AI assistance disclosure | [PROMPT_LOG.md](PROMPT_LOG.md) |
| Testing and verification results | [TEST_REPORT.md](TEST_REPORT.md) |

### Large Files and External Downloads

To keep the submission and GitHub repository manageable, large application binaries, AI model weights, checkpoints, virtual environments, and other local build artifacts are excluded from the source repository.

The complete standalone macOS application, including both gameplay AI models, is hosted externally on Google Drive. The download is accessible to anyone with the link.

| Large File | Availability |
|---|---|
| Standalone macOS DMG, approximately 3.21 GB | [Google Drive download](https://drive.google.com/file/d/1ioMvTLguO_T6NbuL0AvJkzGo1VeKPVjG/view?usp=sharing) |
| Dialogue GGUF, about 3.01 GB | Bundled in the standalone application; also available through the model download instructions above. |
| Embedding GGUF, about 36.8 MB | Bundled in the standalone application; also available through the model download instructions above. |
| Exported macOS app, about 3.2 GB | Included in the downloadable DMG; local build output is `build/MysteriousCastle.app`. |
| Optional E14 base weights and checkpoints | Download and reproduction instructions are documented in the [fine-tuning guide](tools/finetune/README.md). |

**Action required:** University cluster locations for these large files have not been established in this README. The instructor asks to be told where large items can be found on the course cluster: add those locations, or state that the links above replace them. The standalone application is currently distributed through Google Drive, and the original model downloads are documented in [models/README.md](models/README.md).

### Gradescope Submission

The project source code, screenshots, documentation, development history, prompts, and recorded evaluation evidence are available in the GitHub repository.

The standalone application is provided separately through the Google Drive download link to avoid including multi-gigabyte binary files in the Gradescope submission.

Repository URL:

https://github.com/ylwhale/GenAI_FinalProject_MysteriousCastle

## Additional Documentation

[Project specification](SPEC.md) · [Story and endings (spoilers)](STORY.md) · [Level design](LEVEL_DESIGN.md) · [AI inspector instructions](tools/dashboard/README.md)
