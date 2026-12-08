"""Mysterious Castle local backend (HTTP/JSON on 127.0.0.1 only).

Usage (dev):  .venv/bin/python backend/server.py --port 8770 --token devtoken
The Godot client launches this automatically (see godot/scripts/autoload/backend.gd).
"""
from __future__ import annotations

import argparse
import contextlib
import contextvars
import hmac
import json
import logging
import math
import os
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.ai import narrator  # noqa: E402
from backend.ai.llm import LocalLLM  # noqa: E402
from backend.ai.policy import phase_of  # noqa: E402
from backend.ai.retrieval import RETRIEVAL_MODES, get_retriever  # noqa: E402
from backend.ai.validation import guard_input  # noqa: E402
from backend.ai.workflow import (DEFAULT_CONFIG, Services, build_dialogue_graph, build_turn_graph,  # noqa: E402
                                 greeting_line, load_fallback_lines, player_name_of, resolve_confirmation, run_dialogue)
from backend.engine import Engine, load_world  # noqa: E402
from backend.engine.names import DEFAULT_PLAYER_NAME, MAX_NAME_CHARS, is_custom_name, sanitize_player_name  # noqa: E402
from backend.engine.rules import COMBAT_ACTIONS, WORLD_ACTIONS, Outcome  # noqa: E402
from backend.engine.saves import SaveError, list_saves, load_game, save_game  # noqa: E402
from backend.paths import default_data_dir, find_model  # noqa: E402

VERSION = "1.0.0"
MAX_BODY = 16 * 1024
MAX_SWING = 1_000_000  # swing numbers count up from 1 per game; a larger one cannot come from the client
log = logging.getLogger("castle.server")

NAME_MESSAGES = {
    "not_text": "Please type a name.",
    "too_long": f"Please use at most {MAX_NAME_CHARS} characters.",
    "invalid_characters": "Please use letters, numbers, spaces, apostrophes, hyphens or full stops.",
    "no_letters": "A name needs at least one letter.",
    "reserved": "That name belongs to someone else in this tale. Please choose another.",
    "looks_like_instructions": "That reads like an instruction rather than a name. Please choose another.",
}


def check_player_name(raw) -> tuple[str, str]:
    """(name, problem): the engine's character rules, then the injection guard (names are untrusted text)."""
    name, problem = sanitize_player_name(raw)
    if not problem and is_custom_name(name) and guard_input(name).flags:
        return DEFAULT_PLAYER_NAME, "looks_like_instructions"
    return name, problem


class GameEngine(Engine):
    """The backend's engine: a request is bound to the game it started in (found in review).

    A dialogue turn runs for seconds with the model, and the player may start a new game or load a save meanwhile
    (the client lets the chat close while a reply is on its way). Inside `this_game()` the request's actions and
    conversation memory are refused, under the engine lock, once the game was replaced, so a turn started in one
    game can never change another. Requests that are not bound are not affected."""

    _bound: contextvars.ContextVar = contextvars.ContextVar("castle_bound_game", default=None)

    def __init__(self, world=None, state=None):
        super().__init__(world, state)
        self.game = 0   # counts the games: each new game and each load is a new one

    def new_game(self, player_name: str | None = None):
        with self.lock:
            self.game += 1
            return super().new_game(player_name)

    def replace_state(self, new_state) -> None:
        with self.lock:
            super().replace_state(new_state)   # raises (and nothing changes) on an invalid state
            self.game += 1

    @contextlib.contextmanager
    def this_game(self):
        with self.lock:
            game = self.game
        token = self._bound.set((self, game))
        try:
            yield
        finally:
            self._bound.reset(token)

    def same_game(self) -> bool:
        """False once the game this request is bound to was replaced (always True outside `this_game`)."""
        bound = self._bound.get()
        return bound is None or bound[0] is not self or bound[1] == self.game

    def apply(self, action, args=None, *, actor="player"):
        with self.lock:
            if not self.same_game():
                return Outcome(False, action, dict(args or {}), "game_changed", "")
            return super().apply(action, args, actor=actor)

    def remember(self, npc: str, role: str, text: str) -> None:
        with self.lock:
            if self.same_game():
                super().remember(npc, role, text)


class Backend:
    def __init__(self, data_dir: Path, model_path: Path | None, use_model: bool = True, config: dict | None = None):
        self.data_dir = Path(data_dir)
        (self.data_dir / "logs").mkdir(parents=True, exist_ok=True)
        self.world = load_world()
        self.engine = GameEngine(self.world)
        self.llm = LocalLLM(model_path, enabled=use_model) if use_model else LocalLLM(None, enabled=False)
        self.svc = Services(self.engine, self.llm, get_retriever(), load_fallback_lines(), {**DEFAULT_CONFIG, **(config or {})})
        self.dialogue_graph = build_dialogue_graph(self.svc)
        self.turn_graph = build_turn_graph(self.svc)
        self.traces: list[dict] = []
        self.dialogue_lock = threading.Lock()
        self.started = time.time()
        # Highest swing number applied this game. The client numbers each attack swing (args["swing"] of
        # fight_shadow, fight_hollow_knight and fight_guardians, one shared counter); a number at or below this
        # one is a repeat of a blow already applied and is refused, so one swing can never deal damage twice.
        # Reset by a new game and by loading a save.
        self.last_swing = 0
        self.swing_lock = threading.Lock()
        # The verdict on Sir Aldric waiting for the player's confirmation (SPEC U2), at most one per game: set by the
        # /dialogue turn that proposed it (only if its game is still the current one), applied or dropped by
        # POST /confirm, cleared by any other action, talk, dialogue turn, new game or load.
        self.pending_confirm: dict | None = None

    def start(self) -> None:
        self.llm.start_loading()
        if self.svc.cfg("retrieval", "bm25") != "bm25":
            # Load the embedding model and the FAISS index before the first question (about 0.2 s); a failure only
            # makes retrieval fall back to BM25 (Retriever.ensure_semantic).
            threading.Thread(target=self.svc.retriever.ensure_semantic, name="semantic-index", daemon=True).start()

    # ------------------------------------------------------------- handlers
    def health(self, _body) -> dict:
        return {"ok": True, "version": VERSION, "model": self.llm.info(), "use_llm": self.svc.cfg("use_llm"),
                "uptime_s": round(time.time() - self.started, 1)}

    def new_game(self, body) -> dict:
        name, problem = check_player_name((body or {}).get("player_name"))
        with self.engine.lock:   # one step for a request that checks its game (GameEngine.same_game)
            self.engine.new_game(name)
            self.last_swing = 0
            self.pending_confirm = None
        return {"ok": True, "player_name": name, "name_problem": problem, "name_message": NAME_MESSAGES.get(problem, ""),
                "state": self.engine.view()}

    def check_name(self, body) -> dict:
        name, problem = check_player_name((body or {}).get("player_name"))
        return {"ok": not problem, "player_name": name, "problem": problem, "message": NAME_MESSAGES.get(problem, "")}

    def state(self, _body) -> dict:
        return {"ok": True, "state": self.engine.view()}

    def action(self, body) -> dict:
        with self.engine.this_game():   # a blow sent just before a load is not applied to the loaded game
            return self._action(body)

    def _action(self, body) -> dict:
        self.pending_confirm = None
        action, args = body.get("action"), body.get("args") or {}
        if not isinstance(action, str) or action not in WORLD_ACTIONS or not isinstance(args, dict):
            return {"ok": False, "reason": "unknown_action", "message": "That is not something you can do.", "state": self.engine.view()}
        args = {str(k)[:32]: (str(v)[:64] if isinstance(v, str) else v) for k, v in list(args.items())[:4]}
        if action in COMBAT_ACTIONS and "swing" in args:
            swing = args.pop("swing")
            if (not isinstance(swing, (int, float)) or isinstance(swing, bool) or not math.isfinite(swing)
                    or swing != int(swing) or not 1 <= swing <= MAX_SWING):
                return {"ok": False, "reason": "bad_swing", "message": "That is not something you can do.", "state": self.engine.view()}
            # Under the engine lock: a blow of a game that a load replaced must not count against the loaded game's
            # swings, which start from 1 again (found in review).
            with self.engine.lock, self.swing_lock:
                if not self.engine.same_game():
                    return self._game_changed()
                if int(swing) <= self.last_swing:
                    return {"ok": False, "reason": "duplicate_swing", "message": "", "state": self.engine.view()}
                self.last_swing = int(swing)
        result = self.turn_graph.invoke({"action": action, "args": args})
        outcome = result.get("outcome") or {}
        return {"ok": bool(outcome.get("ok")), "reason": outcome.get("reason", ""), "message": result.get("story") or outcome.get("message", ""),
                "effects": outcome.get("effects", {}), "state": self.engine.view()}

    def talk(self, body) -> dict:
        self.pending_confirm = None
        npc = body.get("npc")
        out = self.engine.apply("talk_to", {"npc": npc})
        if not out.ok:
            return {"ok": False, "reason": out.reason, "message": out.message, "state": self.engine.view()}
        lines = self.svc.fallback_lines.get(npc) or {}
        if "greeting_first" in lines and "greeting_again" in lines:
            greeting = greeting_line(lines, bool(out.effects.get("first_meeting", False)), player_name_of(self.engine.state),
                                     phase_of(npc, self.engine.state))   # the greeting of the phase (review AI-6)
        else:  # a character without scripted lines yet must not turn a talk into an HTTP 500
            greeting = f"{self.world.npc_name(npc)} watches you in silence."
        return {"ok": True, "npc": npc, "npc_name": self.world.npc_name(npc), "npc_title": self.world.npcs[npc].get("title", ""),
                "line": greeting,
                "history": self.engine.state.memory.get(npc, []), "state": self.engine.view()}

    def dialogue(self, body) -> dict:
        npc, text = body.get("npc"), body.get("text", "")
        if not isinstance(npc, str) or npc not in self.world.npcs or not isinstance(text, str):
            return {"ok": False, "reason": "invalid_request"}
        with self.engine.this_game():   # the turn changes only the game it was sent in (found in review)
            if self.world.npcs[npc]["location"] != self.engine.state.location:
                return {"ok": False, "reason": "npc_not_present", "message": "They are not here."}
            if self.engine.state.ending:
                return {"ok": False, "reason": "game_over", "message": "The tale has ended."}
            with self.dialogue_lock:
                with self.engine.lock:   # a turn that waited for another one may find its game already replaced
                    if not self.engine.same_game():
                        return self._game_changed()
                    self.pending_confirm = None
                result = run_dialogue(self.dialogue_graph, self.svc, npc, text)
                with self.engine.lock:
                    same_game = self.engine.same_game()
                    if same_game:
                        self.pending_confirm = result.get("confirm")
        return self._dialogue_reply(result) if same_game else self._game_changed()

    def confirm(self, body) -> dict:
        """POST /confirm {"id", "accept"}: the player's answer to a pending verdict (SPEC U2)."""
        cid, accept = body.get("id"), body.get("accept")
        if not isinstance(accept, bool):
            return {"ok": False, "reason": "invalid_request"}
        with self.engine.this_game(), self.dialogue_lock:
            pending = self.pending_confirm
            if (pending is None or not isinstance(cid, str)
                    or not hmac.compare_digest(cid.encode("utf-8"), str(pending["id"]).encode("utf-8"))):
                return {"ok": False, "reason": "no_pending", "message": "", "state": self.engine.view()}
            self.pending_confirm = None
            result = resolve_confirmation(self.svc, pending, accept)
            same_game = self.engine.same_game()
        return self._dialogue_reply(result) if same_game else self._game_changed()

    def _game_changed(self) -> dict:
        """The reply to a request (a dialogue turn, a confirmation or a blow) whose game was replaced by a new game or
        a load while it ran: nothing of it was kept."""
        log.info("a request outlived its game (new game or load); its action, memory and verdict were dropped")
        return {"ok": False, "reason": "game_changed", "message": "", "state": self.engine.view()}

    def _dialogue_reply(self, result: dict) -> dict:
        self._record(result)
        diag = result["diagnostics"]
        return {"ok": True, **{k: v for k, v in result.items() if k != "diagnostics"},
                "diagnostics": {k: diag[k] for k in ("intent_route", "intent_scores", "retrieved", "proposal", "action_valid",
                                                    "action_reject", "gen_route", "prompt", "attempts", "output_problems",
                                                    "gen_seconds", "total_seconds", "guard_flags", "intent_downgraded")},
                "state": self.engine.view()}

    def narrate(self, body) -> dict:
        kind = body.get("kind")
        if kind == "area":
            loc = body.get("location")
            if not isinstance(loc, str) or loc not in self.world.locations:
                return {"ok": False, "reason": "invalid_location"}
            return {"ok": True, **narrator.area_intro(self.svc, loc)}
        if kind == "epilogue":
            if not self.engine.state.ending:
                return {"ok": False, "reason": "not_ended"}
            return {"ok": True, **narrator.epilogue(self.svc)}
        return {"ok": False, "reason": "invalid_kind"}

    def save(self, body) -> dict:
        try:
            info = save_game(self.data_dir, body.get("slot"), self.engine.state, body.get("player") or {}, self.world)
            return {"ok": True, **info}
        except SaveError as exc:
            return {"ok": False, "reason": "save_failed", "message": str(exc)}

    def load(self, body) -> dict:
        try:
            state, player = load_game(self.data_dir, body.get("slot"), self.world)
        except SaveError as exc:
            return {"ok": False, "reason": "load_failed", "message": str(exc)}
        # A save edited by hand can carry a name the naming screen would refuse (found in review): check it again.
        name, problem = check_player_name(state.player_name)
        if problem:
            log.info("loaded save had an unacceptable player name (%s); using the default", problem)
            state.player_name = DEFAULT_PLAYER_NAME
        with self.engine.lock:   # one step for a request that checks its game (GameEngine.same_game)
            self.engine.replace_state(state)
            self.last_swing = 0  # the client numbers its swings from 1 again after loading
            self.pending_confirm = None
        return {"ok": True, "player": player, "state": self.engine.view()}

    def saves(self, _body) -> dict:
        saves = list_saves(self.data_dir, self.world)
        for entry in saves:
            if "player_name" in entry and check_player_name(entry["player_name"])[1]:
                entry["player_name"] = DEFAULT_PLAYER_NAME
        return {"ok": True, "saves": saves}

    def settings(self, body) -> dict:
        if "use_llm" in body:
            self.svc.config["use_llm"] = bool(body["use_llm"])
        return {"ok": True, "use_llm": self.svc.cfg("use_llm")}

    def diagnostics(self, _body) -> dict:
        return {"ok": True, "model": self.llm.info(), "config": self.svc.config, "recent": self.traces[-10:],
                "retrieval": {"mode": self.svc.cfg("retrieval", "bm25"), **self.svc.retriever.semantic_status()}}

    def _record(self, result: dict) -> None:
        entry = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "npc": result["npc"], "line": result["line"],
                 "intent": result["intent"], "applied_action": result["applied_action"], "used_model": result["used_model"],
                 **{k: v for k, v in result["diagnostics"].items() if k != "trace"}, "trace": result["diagnostics"]["trace"]}
        self.traces.append(entry)
        del self.traces[:-50]
        try:
            with open(self.data_dir / "logs" / "dialogue.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError:
            pass


ROUTES = {
    ("GET", "/health"): ("health", False),
    ("POST", "/new_game"): ("new_game", True),
    ("POST", "/check_name"): ("check_name", True),
    ("GET", "/state"): ("state", True),
    ("POST", "/action"): ("action", True),
    ("POST", "/talk"): ("talk", True),
    ("POST", "/dialogue"): ("dialogue", True),
    ("POST", "/confirm"): ("confirm", True),
    ("POST", "/narrate"): ("narrate", True),
    ("POST", "/save"): ("save", True),
    ("POST", "/load"): ("load", True),
    ("GET", "/saves"): ("saves", True),
    ("POST", "/settings"): ("settings", True),
    ("GET", "/diagnostics"): ("diagnostics", True),
}


def make_handler(backend: Backend, token: str, server_ref: dict):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "CastleBackend"

        def log_message(self, fmt, *args):  # route to logging, not stderr
            log.debug("%s %s", self.address_string(), fmt % args)

        def _send(self, code: int, payload: dict) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _handle(self, method: str) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/shutdown" and method == "POST":
                if not self._authorized():
                    return self._send(401, {"ok": False, "reason": "unauthorized"})
                self._send(200, {"ok": True})
                threading.Thread(target=server_ref["server"].shutdown, daemon=True).start()
                return
            route = ROUTES.get((method, path))
            if route is None:
                return self._send(404, {"ok": False, "reason": "not_found"})
            name, needs_auth = route
            if needs_auth and not self._authorized():
                return self._send(401, {"ok": False, "reason": "unauthorized"})
            body: dict = {}
            if method == "POST":
                length = int(self.headers.get("Content-Length") or 0)
                if length > MAX_BODY:
                    return self._send(413, {"ok": False, "reason": "body_too_large"})
                raw = self.rfile.read(length) if length else b"{}"
                try:
                    body = json.loads(raw.decode("utf-8") or "{}")
                    if not isinstance(body, dict):
                        raise ValueError
                except (ValueError, UnicodeDecodeError):
                    return self._send(400, {"ok": False, "reason": "invalid_json"})
            try:
                self._send(200, getattr(backend, name)(body))
            except Exception as exc:  # never crash the server on one bad request
                log.exception("handler %s failed", name)
                self._send(500, {"ok": False, "reason": "internal_error", "message": type(exc).__name__})

        def _authorized(self) -> bool:
            supplied = self.headers.get("X-Session-Token", "")
            return hmac.compare_digest(supplied.encode(), token.encode())

        def do_GET(self):
            self._handle("GET")

        def do_POST(self):
            self._handle("POST")

    return Handler


def _watch_parent(pid: int, server) -> None:
    while True:
        time.sleep(2.0)
        try:
            os.kill(pid, 0)
        except OSError:
            log.warning("parent process %s is gone; shutting down", pid)
            server.shutdown()
            return


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mysterious Castle local AI backend")
    parser.add_argument("--port", type=int, default=8770)
    parser.add_argument("--token", default=os.environ.get("MC_TOKEN"))
    parser.add_argument("--data-dir", default=None)
    parser.add_argument("--model", default=None, help="path to a .gguf file or directory")
    parser.add_argument("--no-model", action="store_true", help="run with deterministic fallback dialogue only")
    parser.add_argument("--parent-pid", type=int, default=0)
    parser.add_argument("--log-level", default="INFO")
    parser.add_argument("--retrieval", choices=RETRIEVAL_MODES, default=None,
                        help=f"knowledge retrieval: bm25, semantic or hybrid (default {DEFAULT_CONFIG['retrieval']})")
    args = parser.parse_args(argv)

    data_dir = Path(args.data_dir).expanduser() if args.data_dir else default_data_dir()
    (data_dir / "logs").mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=args.log_level.upper(), format="%(asctime)s %(name)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(data_dir / "logs" / "backend.log"), logging.StreamHandler(sys.stderr)])
    os.environ.setdefault("HF_HUB_OFFLINE", "1")  # nothing in the runtime may reach the network

    token = args.token or secrets.token_hex(16)
    model_path = None if args.no_model else find_model(args.model, preferred_name="Qwen_Qwen3.5-4B-Q4_K_M.gguf")
    backend = Backend(data_dir, model_path, use_model=not args.no_model and model_path is not None,
                      config={"retrieval": args.retrieval} if args.retrieval else None)
    if not args.no_model and model_path is None:
        backend.llm.status = "missing"
        log.warning("no GGUF model found; dialogue will use deterministic fallback")
    server_ref: dict = {}
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(backend, token, server_ref))
    server.daemon_threads = True
    server_ref["server"] = server
    if args.parent_pid:
        threading.Thread(target=_watch_parent, args=(args.parent_pid, server), daemon=True).start()
    backend.start()
    log.info("model: %s (%s)", model_path, backend.llm.status)
    print(f"CASTLE_BACKEND_READY port={server.server_address[1]} model={backend.llm.status}", flush=True)
    if not args.token:
        print(f"CASTLE_BACKEND_TOKEN {token}", flush=True)
    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        server.server_close()
        backend.llm.close()
        log.info("backend stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
