"""Mysterious Castle: AI inspector, an OPTIONAL Streamlit developer tool next to the Godot game (Lecture 6).

    uv pip install --python .venv/bin/python -r requirements-dashboard.txt     # once
    .venv/bin/streamlit run tools/dashboard/app.py --server.address 127.0.0.1 --browser.gatherUsageStats false

The game never imports this file and launches without Streamlit. All logic lives in inspector.py (plain functions,
tested without Streamlit); this file is only the UI. Isolation: every turn runs on a fresh in-memory engine replayed from
a named evaluation state; the dashboard never saves, loads or lists saved games, writes no files (only Streamlit's
in-memory cache and session state) and never calls the game server.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import streamlit as st  # noqa: E402

import inspector as ins  # noqa: E402  (puts the repository root on sys.path)
from backend.ai.llm import LLMUnavailable  # noqa: E402

PREVIEW_BANNER = ("PROMPT PREVIEW: no model is loaded. The prompts below are exactly what the dialogue graph would send, "
                  "but each model call was recorded and refused (LLMUnavailable), so the intent comes from the keyword "
                  "fallback and the reply is the game's fixed fallback line, not the model's answer. With the model the "
                  "intent (and so the knowledge, the action and the reply prompt) may differ. Load the local model in the "
                  "sidebar for real results.")
ISOLATION_NOTE = ("Isolation: every turn runs on a fresh in-memory engine replayed from the chosen named state. The "
                  "dashboard never saves, loads or lists saved games, writes no files and never calls the game server.")

st.set_page_config(page_title="Mysterious Castle - AI inspector", layout="wide")


# =============================================================== caches (Streamlit's own, in memory)
@st.cache_resource(show_spinner=False)
def retriever():
    return ins.shared_retriever()


@st.cache_resource(show_spinner=False)
def local_model(path: str):
    return ins.load_local_model(path)


@st.cache_data(show_spinner=False)
def states_of(npc: str) -> list[str]:
    return ins.states(npc)


@st.cache_data(show_spinner=False)
def overview_of(npc: str, state: str) -> dict:
    return ins.state_overview(npc, state)


@st.cache_data(show_spinner=False, ttl=30)   # a summary written by a new run shows within 30 s
def summary_docs() -> list[dict]:
    return ins.summary_documents()


# =============================================================== helpers
def cells(rows: list[dict]) -> list[dict]:
    """Every cell as text, so mixed columns never trip the Arrow conversion."""
    return [{k: "" if v is None else (v if isinstance(v, str) else json.dumps(v) if isinstance(v, (dict, list)) else str(v))
             for k, v in row.items()} for row in rows]


def stale_note(stored: dict | None, inputs: dict) -> None:
    """Say which sidebar settings changed since the shown result was computed (it is not recomputed by itself)."""
    if not stored or stored["inputs"] == inputs:
        return
    changed = [k for k in inputs if stored["inputs"].get(k) != inputs[k]]
    st.warning("Shown for an earlier setup: " + "; ".join(f"{k} was {stored['inputs'].get(k)!r}" for k in changed)
               + ". Press the button again for the current setup.")


def fmt(v, digits: int = 3) -> str:
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:.{digits}f}"
    return str(v)


# =============================================================== sidebar
with st.sidebar:
    st.header("Turn setup")
    npc = st.selectbox("Character (NPC)", ins.npcs(), format_func=ins.npc_label, key="npc")
    state = st.selectbox("Game state", states_of(npc), key=f"state_{npc}",
                         help="Only the named states (eval/data/v3_states.json) in which the player can talk to this "
                              "character (eval/v4_common.states_for).")
    st.caption(ins.state_description(state))
    question = st.text_area("Player question", value=ins.DEFAULT_QUESTION, key="question", height=90)
    mode = st.radio("Retrieval mode", ins.RETRIEVAL_MODES, horizontal=True, key="mode",
                    index=ins.RETRIEVAL_MODES.index(ins.DEFAULT_CONFIG["retrieval"]),
                    help="The game's default is the one selected at start (workflow.DEFAULT_CONFIG).")
    top_k = st.slider("Top-k chunks", 1, 8, 3, key="top_k",
                      help="Config top_k for the Retrieval tab and for the turns (the game uses 3).")
    with_objective = st.checkbox("Retrieval tab: append the quest objective to the query",
                                 help="The graph does this for ask_hint, request_item and offer_help.", key="with_objective")
    fewshot = st.selectbox("Few-shot prompts (config fewshot)", ins.FEWSHOT_CHOICES, key="fewshot",
                           index=ins.FEWSHOT_CHOICES.index(ins.DEFAULT_CONFIG["fewshot"]),
                           format_func={False: "off (zero-shot)", "intent": "intent decision only (the game's default)",
                                        True: "intent and dialogue"}.get,
                           help="intent: intent_criterion.v2 instead of v1. intent and dialogue: also npc_dialogue.v5 "
                                "instead of v4.")
    seed_in = st.number_input("Sampling seed (-1 = random, as in the game)", min_value=-1, value=1, step=1, key="seed")
    seed = None if seed_in < 0 else int(seed_in)

    st.divider()
    st.header("Local model")
    model = None
    model_path = ins.dialogue_model_path()
    if model_path is None:
        st.warning("No dialogue model found (models/*.gguf or MC_MODEL_PATH). Turns run as prompt previews.")
    else:
        size_gb = model_path.stat().st_size / 1e9
        st.caption(f"{model_path.name} ({size_gb:.1f} GB)")
        loaded = st.session_state.get("model_path") == str(model_path)
        if st.button("Load local model", key="load_model", disabled=loaded):
            with st.spinner("Loading the model (a few seconds)..."):
                try:
                    local_model(str(model_path))
                    st.session_state["model_path"] = str(model_path)
                except LLMUnavailable as exc:
                    st.error(f"The model could not be loaded: {exc}")
        if st.session_state.get("model_path"):
            model = local_model(st.session_state["model_path"])
            st.success(f"Loaded {model.name} ({model.load_seconds} s). Turns use the real model.")
        else:
            st.info("Not loaded: turns run as a prompt preview.")
    st.divider()
    st.caption(ISOLATION_NOTE)

st.title("Mysterious Castle: AI inspector")
st.caption("An optional developer tool for the game's AI components: retrieval, intent routing, prompts and the dialogue "
           "graph, run with the backend's own code. The game does not need it.")
setup = {"character": npc, "state": state, "question": question, "retrieval mode": mode, "top-k": top_k,
         "few-shot": fewshot, "seed": seed, "model loaded": bool(model)}
tab_state, tab_retrieval, tab_turn, tab_fewshot, tab_results = st.tabs(
    ["Game state", "Retrieval", "Turn inspector", "Zero-shot vs few-shot", "Saved results"])

# =============================================================== game state
with tab_state:
    ov = overview_of(npc, state)
    st.subheader(f"{ov['npc_name']} in {state}")
    st.write(ov["description"])
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Location", ov["location"])
    c2.metric("Health", ov["health"])
    c3.metric("Visible chunks", f"{ov['visible_chunks']} / {ov['total_chunks']}")
    c4.metric("Phase", ov["phase"] or "-")
    st.markdown(f"**Objective:** {ov['objective']}")
    st.markdown(f"**Inventory:** {', '.join(ov['inventory']) or 'nothing'}")
    st.markdown(f"**Intent options of this phase ({len(ov['intent_options'])}):** "
                + ", ".join(f"`{i}`" for i in ov["intent_options"]))
    st.markdown("**Consequential options:** " + (", ".join(f"`{i}`" for i in ov["consequential_options"]) or "none"))
    st.markdown(f"**Few-shot examples for this phase:** {ov['fewshot_intent_examples']} intent, "
                f"{ov['fewshot_dialogue_examples']} dialogue")
    with st.expander(f"Flags set ({len(ov['flags'])})"):
        st.write(", ".join(ov["flags"]) or "none")

# =============================================================== retrieval
with tab_retrieval:
    st.subheader("Retrieval over the gated knowledge base")
    st.caption("The game's Retriever (backend/ai/retrieval.py): only the chunks this character may see in this state are "
               "ranked. The first semantic or hybrid request loads the embedding model (models/embeddings/, about 0.2 s), "
               "which shows in that request's latency.")
    r_inputs = {"character": npc, "state": state, "question": question, "top-k": top_k, "objective appended": with_objective}
    if st.button("Retrieve (all three modes)", key="run_retrieval", type="primary"):
        try:
            st.session_state["retrieval"] = {"inputs": r_inputs, "data": ins.compare_retrieval(
                npc, state, question, top_k, retriever=retriever(), with_objective=with_objective)}
        except ValueError as exc:
            st.error(str(exc))
    stored = st.session_state.get("retrieval")
    if stored:
        stale_note(stored, r_inputs)
        comparison = stored["data"]
        res = comparison[mode]
        st.markdown(f"**Mode `{mode}`** - query: `{res['query']}`")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Ranked by", res["mode_used"])
        c2.metric("Candidates (visible chunks)", res["candidates"])
        c3.metric("Latency", f"{res['ms']} ms")
        c4.metric("Fallback", "none" if not res["fallback"] else "to BM25")
        if res["fallback"]:
            st.warning(f"Fell back to BM25: {res['fallback']}")
        if res["hits"]:
            st.dataframe(res["hits"], hide_index=True, width="stretch")
        else:
            st.info("No chunk retrieved (nothing visible matches).")
        st.markdown("**All three modes side by side**")
        cols = st.columns(len(comparison))
        for col, (m, r) in zip(cols, comparison.items()):
            with col:
                st.markdown(f"**{m}**" + (f" (fell back to {r['mode_used']})" if r["fallback"] else ""))
                st.caption(f"{r['candidates']} candidates, {r['ms']} ms")
                keep = ["rank", "chunk", "score"] + (["rank_bm25", "rank_semantic", "cosine"] if m == "hybrid" else [])
                st.dataframe([{k: h.get(k) for k in keep} for h in r["hits"]], hide_index=True, width="stretch")
        st.markdown("**Where each chunk ranks** (empty = not in that mode's top k)")
        st.dataframe(cells(ins.retrieval_overlap(comparison)), hide_index=True, width="stretch")
        with st.expander("Semantic backend status"):
            st.json(res["semantic"])


# =============================================================== turn inspector
def render_calls(calls) -> None:
    for i, call in enumerate(calls, 1):
        title = f"{i}. {call.label} - {call.tag or 'untagged'} - {call.method}"
        if call.error:
            title += f" ({call.error})"
        with st.expander(title):
            if call.method == "option_logits":
                st.dataframe(cells(ins.option_table(call)), hide_index=True, width="stretch")
            elif call.output is not None:
                st.markdown("**Model output**")
                st.code(call.output, language="json", wrap_lines=True)
            if call.seconds is not None:
                st.caption(f"{call.seconds} s" + (f", {call.tokens} tokens" if call.tokens else ""))
            st.code(ins.readable_prompt(call.prompt), language=None, wrap_lines=True)


def render_turn(rep: dict) -> None:
    if rep["preview"]:
        st.warning(PREVIEW_BANNER)
    else:
        st.success(f"Real model: {rep['model']}")
    with st.chat_message("user"):
        st.write(rep["question"])
    with st.chat_message("assistant"):
        st.markdown(f"**{rep['npc_name']}** *({rep['emotion']})*: {rep['reply']}")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Intent", rep["intent"])
    c2.metric("Intent route", rep["intent_route"])
    c3.metric("Generation route", rep["gen_route"])
    c4.metric("Line from", rep["answered_by"], help="model: the model's line passed validation; fallback: the game's "
              "fixed line after the model could not answer or its attempts were rejected; template: a fixed line chosen "
              "before any generation (refusal, pending verdict).")
    c5.metric("Prompt", rep["prompt_tag"] or "-")

    left, right = st.columns(2)
    with left:
        st.markdown("**Intent decision: SemIf option scores** (sorted)")
        if rep["intent_scores"]:
            st.dataframe(rep["intent_scores"], hide_index=True, width="stretch")
        else:
            st.caption("No option scores: " + (ins.no_intent_prompt_reason(rep) or
                                               "the model did not answer (keyword fallback)."))
        th = rep["thresholds"]
        st.markdown(
            f"- top option: `{rep['decision_choice'] or '-'}`; consequential: **{rep['consequential']}**\n"
            f"- downgraded: **{rep['downgraded']}**" + (f" (to `{rep['intent']}`)" if rep["downgraded"] else "") + "\n"
            f"- confirmation p(yes): **{fmt(rep['confirmation_p_yes'])}**"
            + ("" if rep["confirmation_asked"] else " (not asked)") + "\n"
            f"- thresholds: p(option) >= {th['MIN_CONSEQUENTIAL_PROB']}, p(yes) >= {th['MIN_CONFIRM_PROB']}")
    with right:
        st.markdown("**Proposal and validation**")
        st.json({"proposal": rep["proposal"], "action_valid": rep["action_valid"], "action_reject": rep["action_reject"],
                 "applied_action": rep["applied_action"], "event": rep["event"], "outcome_key": rep["outcome_key"]})
        st.markdown(f"- output_problems (last attempt): `{rep['output_problems']}`  \n- attempts: {rep['attempts']}, "
                    f"used model: {rep['used_model']}, consistency p(yes): {fmt(rep['consistency'])}")
        if rep["validation_attempts"]:
            st.markdown("**Output validation, attempt by attempt** (validate_output)")
            st.dataframe(cells(rep["validation_attempts"]), hide_index=True, width="stretch")
        if rep["guard_flags"]:
            st.markdown(f"- guard flags: `{rep['guard_flags']}`")

    if rep.get("pending_confirm"):
        pc = rep["pending_confirm"]
        st.info(f"Pending verdict (the client would ask the player): {pc['question']}")
        a, b = st.columns(2)
        choice = None
        if a.button(pc["accept"], key="confirm_accept"):
            choice = True
        if b.button(pc["decline"], key="confirm_decline"):
            choice = False
        if choice is not None:
            st.session_state["confirmation"] = ins.resolve_pending(rep, choice)
            st.rerun()   # the question is answered: redraw without its buttons
    if st.session_state.get("confirmation"):
        st.markdown("**The player's answer** (workflow.resolve_confirmation on this turn's in-memory engine)")
        st.json(st.session_state["confirmation"])

    st.markdown("**Latency**")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total", f"{fmt(rep['total_seconds'])} s", help="run_dialogue's total_seconds: the whole graph.")
    c2.metric("Model time", f"{fmt(rep['model_seconds'])} s", help="Every recorded model call of the turn, summed.")
    c3.metric("Generation (all attempts)", f"{fmt(rep['generation_seconds_all'])} s")
    c4.metric("Generation (last attempt)", f"{fmt(rep['gen_seconds'])} s", help="run_dialogue's gen_seconds.")
    c5.metric("Model calls", len(rep["calls"]))
    st.dataframe(cells([{"node": t["node"], "ms": t["ms"],
                         "details": {k: v for k, v in t.items() if k not in ("node", "ms")}} for t in rep["trace"]]),
                 hide_index=True, width="stretch")
    st.markdown(f"**Retrieved:** {', '.join(f'`{c}`' for c in rep['retrieved'] or []) or 'nothing'}")
    st.markdown("**What the turn changed on its own in-memory engine** (discarded afterwards)")
    if rep["state_changes"]:
        st.dataframe(cells(rep["state_changes"]), hide_index=True, width="stretch")
    else:
        st.caption("Nothing.")
    st.markdown(f"**Prompts sent to the model ({len(rep['calls'])})**")
    if not rep["reply_prompts"]:
        st.caption(ins.no_reply_prompt_reason(rep))
    render_calls(rep["calls"])
    with st.expander("Raw diagnostics (run_dialogue)"):
        st.json(rep["diagnostics"])


with tab_turn:
    st.subheader("One dialogue turn through the game's graph")
    st.caption("guard -> classify -> retrieve -> propose -> validate_action -> apply -> select_model -> generate -> "
               "validate_output -> finalize, with the retrieval mode and few-shot setting of the sidebar.")
    if model is None:
        st.warning("No model loaded: this runs as a PROMPT PREVIEW.")
    if st.button("Run turn", key="run_turn", type="primary"):
        try:
            st.session_state["turn"] = {"inputs": setup, "data": ins.inspect_turn(
                npc, state, question, llm=model, retrieval=mode, fewshot=fewshot, seed=seed, config={"top_k": top_k},
                retriever=retriever())}
            st.session_state.pop("confirmation", None)
        except ValueError as exc:
            st.error(str(exc))
    stored = st.session_state.get("turn")
    if stored:
        stale_note(stored, setup)
        render_turn(stored["data"])

# =============================================================== zero-shot vs few-shot
with tab_fewshot:
    st.subheader("Zero-shot vs few-shot prompts (config fewshot False / True)")
    st.caption("The same turn twice, each on its own fresh engine: intent_criterion.v1 + npc_dialogue.v4 against "
               "intent_criterion.v2 + npc_dialogue.v5 (examples from content/fewshot/, chosen by backend/ai/fewshot.py).")
    f_inputs = {k: v for k, v in setup.items() if k != "few-shot"}   # the comparison sets few-shot itself
    if st.button("Compare zero-shot and few-shot", key="run_fewshot", type="primary"):
        try:
            st.session_state["fewshot_cmp"] = {"inputs": f_inputs, "data": ins.compare_fewshot(
                npc, state, question, llm=model, retrieval=mode, seed=seed, config={"top_k": top_k},
                retriever=retriever())}
        except ValueError as exc:
            st.error(str(exc))
    stored = st.session_state.get("fewshot_cmp")
    if stored:
        stale_note(stored, f_inputs)
        cmp = stored["data"]
        ex = cmp["examples"]
        st.markdown(f"Few-shot examples for this character and phase: **{ex['intent']} intent**, "
                    f"**{ex['dialogue']} dialogue**.")
        if ex["intent"] == 0:
            st.warning("No intent example applies here (or content/fewshot/ is still empty), so the few-shot intent "
                       "prompt is the zero-shot one.")
        if cmp["zero_shot"]["preview"]:
            st.warning(PREVIEW_BANNER)
        tags = {cmp["zero_shot"]["prompt_tag"], cmp["few_shot"]["prompt_tag"]}
        if len(tags) == 1:
            st.info(f"Both arms answered with the same reply prompt ({tags.pop() or 'none: a fixed line'}). The few-shot "
                    "setting changes npc_dialogue only (v4 -> v5); an action turn's follow-up prompt "
                    "(npc_action_followup.v3) and the fixed lines are the same in both.")
        cols = st.columns(2)
        for col, (name, rep) in zip(cols, (("Zero-shot", cmp["zero_shot"]), ("Few-shot", cmp["few_shot"]))):
            with col:
                st.markdown(f"### {name}")
                st.markdown(f"- intent prompt: `{rep['intent_prompt_tag'] or '-'}`\n- reply prompt: `{rep['prompt_tag'] or '-'}`")
                if not rep["preview"]:
                    st.markdown(f"- intent: `{rep['intent']}` ({rep['intent_route']})" + (" downgraded" if rep["downgraded"] else ""))
                    st.dataframe(rep["intent_scores"][:5], hide_index=True, width="stretch")
                    st.markdown(f"> **{rep['npc_name']}** *({rep['emotion']})*: {rep['reply']}")
                    st.caption(f"line from {rep['answered_by']}, problems {rep['output_problems']}, "
                               f"{fmt(rep['total_seconds'])} s")
                with st.expander("Intent decision prompt"):
                    if rep["intent_prompt"]:
                        st.code(ins.readable_prompt(rep["intent_prompt"]), language=None, wrap_lines=True)
                    else:
                        st.caption(ins.no_intent_prompt_reason(rep))
                with st.expander("NPC reply prompt"):
                    prompt = ins.reply_prompt(rep)
                    if prompt:
                        st.code(ins.readable_prompt(prompt), language=None, wrap_lines=True)
                    else:
                        st.caption(ins.no_reply_prompt_reason(rep))
        st.markdown("**What few-shot changes in the prompts**")
        with st.expander("Intent decision prompt diff", expanded=True):
            st.code(cmp["intent_prompt_diff"] or "(identical)", language="diff", wrap_lines=True)
        with st.expander("NPC reply prompt diff", expanded=True):
            st.code(cmp["reply_prompt_diff"] or "(identical)", language="diff", wrap_lines=True)


# =============================================================== saved results
def render_table(table: dict, depth: int = 0) -> None:
    """One summary table (inspector.summary_table) and its titled sub-tables (no nested expanders: Streamlit forbids
    them, and this is drawn inside one)."""
    if table["meta"]:
        st.dataframe(cells(table["meta"]), hide_index=True, width="stretch")
    if table["rows"]:
        st.dataframe(cells(table["rows"]), hide_index=True, width="stretch", column_order=table["columns"])
    for sub in table.get("extra", []):
        st.markdown(f"{'&nbsp;' * 4 * depth}**{sub['title']}**")
        render_table(sub["table"], depth + 1)


def render_summary(summary) -> None:
    if summary is None:
        st.caption("This file has no summary section.")
        return
    render_table(ins.summary_table(summary))


with tab_results:
    st.subheader("Saved experimental results (eval/results/)")
    st.markdown("**v4 experiments (E12-E14)**")
    v4 = ins.v4_results()
    st.dataframe(cells([{"experiment": e["id"], "title": e["title"], "status": e["status"],
                         "files": ", ".join(r["file"] for r in e["results"]) or ", ".join(e["expected"])} for e in v4]),
                 hide_index=True, width="stretch")
    for exp in v4:
        for res in exp["results"]:
            with st.expander(f"{exp['id']}: {res['file']}"):
                if res.get("error"):
                    st.error(res["error"])
                    continue
                st.caption(f"items: {res.get('items')}, wall time: {res.get('wall_seconds')} s")
                if res["summary"] is not None:
                    render_summary(res["summary"])
                if res.get("provenance"):
                    st.json(res["provenance"], expanded=False)

    st.markdown("**Summary reports**")
    docs = summary_docs()
    if docs:
        names = [d["file"] for d in docs]
        chosen = st.selectbox("Report", names, key="summary_file",
                              format_func=lambda n: f"{n}: {next(d['title'] for d in docs if d['file'] == n)}")
        doc = next(d for d in docs if d["file"] == chosen)
        for sec in doc["sections"]:
            with st.expander(sec["title"]):
                for block in sec["blocks"]:
                    if block["type"] == "table":
                        st.dataframe(block["rows"], hide_index=True, width="stretch", column_order=block["columns"])
                    else:
                        st.markdown(block["text"])
    else:
        st.info("No summary*.md in eval/results/.")

    st.markdown("**Any result file (summary section)**")
    files = ins.result_files()
    if files:
        chosen_file = st.selectbox("Result file", files, key="result_file")
        res = ins.load_result(ins.RESULTS_DIR / chosen_file)
        st.caption(f"items: {res.get('items')}, wall time: {res.get('wall_seconds')} s")
        render_summary(res["summary"])
