# Development roadmap (scope-controlled)

## Gate 1 - Playable 3D foundation (starter)

- [x] Godot source project layout
- [x] Third-person controller and camera implemented in source
- [x] Courtyard, crypt, and scripted quest events implemented in source
- [ ] Run and verify all mechanics in Godot 4.7.2 on macOS
- [ ] Commit a verified baseline

## Gate 2 - True local inference (development mode)

- [ ] Check Mac RAM and model load performance
- [ ] Run local GGUF through llama-server with Wi-Fi disabled
- [ ] Verify NPC dialogue from Godot and benchmark latency
- [ ] Capture 10 successful and 10 adversarial conversations

## Gate 3 - Real RPG mechanics

- [ ] Add enemy and deterministic attack/damage system
- [ ] Add quest journal, inventory screen, usable potion, and checkpoint
- [ ] Add an actual shadow battle and two branching endings
- [ ] Add 3D models/animations/assets with documented licenses

## Gate 4 - Reliable Generative AI

- [ ] Add locally retrieved lore to the dialogue context
- [ ] Require schema-constrained JSON responses
- [ ] Add state contradiction checking and bounded repair
- [ ] Compare prompts, generation errors, and failure recovery in experiments

## Gate 5 - One-click offline desktop distribution

- [ ] Build/download a license-compliant, distributable Metal-enabled runtime
- [ ] Vendor all required helper libraries and one GGUF file into `.app`
- [ ] Add subprocess lifecycle, health checks, timeouts, cleanup, port ownership
- [ ] Run `.app` with no Homebrew, Python, network, or editor dependency
- [ ] Verify code signing, Gatekeeper behavior, and offline distribution

## Gate 6 - Final report

- [ ] Architecture, constraints, and exact reproducibility steps
- [ ] Course techniques: prompting, RAG or retrieval, structured generation,
      responsible AI, evaluation, verifiable narrative state
- [ ] Experiments, failure analysis, rejected approaches, model license
- [ ] At least one complete, recorded playthrough
