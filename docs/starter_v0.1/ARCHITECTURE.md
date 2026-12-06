# Offline RPG architecture

## Hard constraints

1. Normal play and all AI inference work with Wi-Fi disabled.
2. The final macOS release is a single `.app` users can launch without
   separately installing Python, Homebrew, or model software.
3. LLMs may propose **dialogue only**. All state transitions happen in Godot.
4. The model's prompts, evaluation scenarios, and model license are documented.
5. If the local model is starting or fails, the core game remains playable.

## Target runtime

```text
Mysterious Castle.app
  Contents/MacOS/       <-- Godot game executable
  Contents/Resources/   <-- game assets, GGUF model, data, prompts
  Contents/Helpers/     <-- bundled/linked/appropriately signed llama-server

Godot RPG
  | authorized action requests
  v
Game state manager (authoritative inventory, quest flags, health)
  | display-only NPC dialogue request
  v
Local dialogue client -- HTTP loopback 127.0.0.1 only --> llama-server + GGUF
  | JSON reply
  v
Output shape check -> lore/state guard -> show text or scripted fallback
```

The precise macOS helper location and code-signing process must be validated
against the Godot 4.7 export template on a real Mac before final packaging.
Homebrew binaries may depend on external Homebrew libraries. Do NOT copy a
Homebrew `llama-server` binary into the app and assume it is portable; build
and audit dependencies, bundle required libraries, and sign code correctly.

## Design decisions

- Godot 4.7.2 stable and GDScript are the runtime foundation.
- GGUF via llama.cpp is supported on Apple Silicon with Metal acceleration.
- Python and LangGraph are optional *development/evaluation* tooling, not
  necessary runtime dependencies of the release build.
- RAG can start as deterministic local document retrieval (e.g. BM25) before
  embedding models are introduced. Keep it optional until measured valuable.
- Never let the model call tools that alter authoritative state directly.
- Keep the model on localhost; no telemetry or cloud fallbacks.

## How local dialogue is handled in v0.1

- `game_state.gd` owns key, crypt, and rune events.
- `local_ai.gd` uses `HTTPRequest` with a bounded non-streaming reply.
- JSON parser requires the expected speaker and a short `line` field.
- On failure the game displays a scripted line.
- Full semantic verification, model startup lifecycle, and process cleanup
  are not implemented yet.

## Target evaluation metrics

- Quest-rule violation rate: 0 (must remain impossible via text generation)
- Invalid structured-output rate (attempts / total attempts)
- NPC lore contradictions (manually reviewed on a fixed scenario set)
- Dialogue response latency on representative hardware
- Game playthrough completion and offline clean-install verification
