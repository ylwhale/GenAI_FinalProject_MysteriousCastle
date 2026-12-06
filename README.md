# Mysterious Castle - Offline 3D RPG (v0.1 Source Starter)

This is a small, graybox Godot source project for the proposed Generative AI final project.
It is **not yet** a finished RPG or self-contained macOS `.app` distribution.

## Current functionality

- Third-person movement, mouse-look, and jumping in an actual 3D courtyard
- A knight, crypt door, and magical rune in a connected second area
- Deterministic quest state: knight gives key, key unlocks crypt, rune collectible
- Inventory, simple quest status, and save/load in `user://`
- A natural-language dialogue input with a local-only llama.cpp HTTP client
- Scripted fallback when `llama-server` is not running
- No internet requests; the AI endpoint is bound to `127.0.0.1`
- A basic state logic test

## First run (no AI installation required)

1. Download and install Godot **4.7.2 stable** from https://godotengine.org/download/archive/4.7.2-stable/
2. Extract the starter ZIP and keep the folder structure intact.
3. In Godot, click **Import**, select `project.godot`, and open the project.
4. Press **F5** (Run Project) or click the Run button.
5. Move forward with W, look with the mouse, and approach Sir Aldric.
6. Press E to talk to the knight. The key is granted by game logic, not by AI.
7. Close the dialogue, walk to the crypt door at the back of the courtyard, and press E.
8. Enter the crypt, approach the glowing rune, and press E to collect it.
9. Use F5 to save and F9 to load while the game window is focused.

Controls: WASD movement; mouse look; Space jump; E interact;
F5 save; F9 load; Esc release/recapture pointer.
On some Mac keyboards, hold Fn when using function keys.

## Local LLM proof of concept (still works without network AFTER downloading)

The repository intentionally does not include a 3 GB model or a platform-specific
llama.cpp binary. Those are integrated into the final standalone build later.

1. With internet available for the one-time setup, install llama.cpp:

   ```sh
   brew install llama.cpp
   ```

2. Download an appropriate GGUF model to your Mac. The current candidate is
   `ggml-org/Qwen3.5-4B-GGUF`, file `Qwen3.5-4B-Q4_K_M.gguf` (Apache-2.0).
   Place it in `models/` or point `MODEL_PATH` to an existing local copy.

3. Start the local inference server in a separate Terminal. The starter disables
   reasoning mode to keep dialogue latency and JSON output manageable:

   ```sh
   ./dev/run_llm.sh
   ```

   Or, if the model is elsewhere:

   ```sh
   MODEL_PATH=/absolute/path/model.gguf ./dev/run_llm.sh
   ```

4. Check the server from another Terminal:

   ```sh
   curl http://127.0.0.1:8765/health
   ```

5. Run the Godot game, talk to Sir Aldric, type a question, and press Speak.
   The dialogue client sends a JSON request **only to localhost**.
   If the server is absent, times out, or returns invalid JSON, scripted dialogue is displayed.

   The model never controls inventory or quest flags; those are in `game_state.gd`.

## Inspecting your Mac

```sh
./dev/check_mac.sh
```

This displays the architecture, hardware memory, and disk space, useful for
choosing an appropriately sized local GGUF model.

## Logic test

With `godot` (or your installed Godot executable) on PATH, run:

```sh
godot --headless --path . --script res://tests/test_state.gd
```

Expected output includes `PASS: knight encounter, item idempotence, and quest transition`.

## Important current limitations

- Godot editor and a model (for AI dialogue) are external *development tools*.
- The starter ZIP is source code, not a double-clickable macOS `.app`.
- The final distribution must package a self-contained llama.cpp binary, any
  runtime libraries it depends on, the model file, and the launcher, then sign
  the whole `.app` correctly.
- The game currently has placeholder 3D geometry, no combat or enemy AI,
  no animated character, no voice, and only one small quest chain.
- The AI reply parser verifies JSON structure and speaker identity. Full
  semantic lore and state consistency checks are future work.
- Automated Godot runtime verification must be performed on a machine with
  Godot 4.7.2 installed. This starter has not been executed in this environment.

See `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and `docs/TEST_PLAN.md`.
