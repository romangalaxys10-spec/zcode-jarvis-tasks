#!/usr/bin/env python3
"""AntiGem Jarvis task ledger.

One JSONL file, one task per line, plus an events log. States match
JarvisTasks.kt: starting, running, needs_approval, needs_answer, stalled,
done, failed, stopped.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

STATES = [
    "starting",
    "running",
    "needs_approval",
    "needs_answer",
    "stalled",
    "done",
    "failed",
    "stopped",
]
ACTIVE = {"starting", "running", "needs_approval", "needs_answer", "stalled"}
NEEDS_USER = {"needs_approval", "needs_answer"}
KEEP = 30


def die(msg: str, code: int = 2) -> None:
    print(f"jarvis-tasks: {msg}", file=sys.stderr)
    sys.exit(code)


def root() -> Path:
    return Path.home() / ".zcode" / "jarvis-tasks"


def tasks_file() -> Path:
    return root() / "tasks.jsonl"


def events_file() -> Path:
    return root() / "events.jsonl"


def load() -> list[dict]:
    p = tasks_file()
    if not p.exists():
        return []
    out = []
    for i, line in enumerate(p.read_text().splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            # Skip a torn line; do not crash the whole ledger.
            continue
    return out


def save(items: list[dict]) -> None:
    root().mkdir(parents=True, exist_ok=True)
    tmp = tasks_file().with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(t, separators=(",", ":")) + "\n" for t in items))
    os.replace(tmp, tasks_file())


def log_event(kind: str, task_id: str, **extra) -> None:
    root().mkdir(parents=True, exist_ok=True)
    rec = {"at": int(time.time()), "kind": kind, "id": task_id}
    rec.update(extra)
    with events_file().open("a") as f:
        f.write(json.dumps(rec, separators=(",", ":")) + "\n")


def new_id() -> str:
    return os.urandom(6).hex()


def find(items: list[dict], tid: str) -> dict:
    for t in items:
        if t.get("id") == tid:
            return t
    die(f"unknown task id: {tid}")


def cmd_add(args) -> None:
    title = args.title or (args.goal[:48] + ("…" if len(args.goal) > 48 else ""))
    now = int(time.time())
    task = {
        "id": new_id(),
        "title": title,
        "goal": args.goal,
        "cwd": args.cwd or os.getcwd(),
        "state": "starting",
        "created_at": now,
        "updated_at": now,
        "result": None,
        "note": args.note or "",
    }
    items = load()
    items.append(task)
    # Keep the newest KEEP finished tasks; always keep active ones.
    active = [t for t in items if t.get("state") in ACTIVE]
    finished = [t for t in items if t.get("state") not in ACTIVE]
    if len(finished) > KEEP:
        finished = finished[-KEEP:]
    save(active + finished)
    log_event("add", task["id"], title=task["title"])
    print(json.dumps({"ok": True, "task": task}))


def cmd_list(args) -> None:
    items = load()
    if args.all:
        shown = items
    else:
        shown = [t for t in items if t.get("state") in ACTIVE] or items[-10:]
    print(json.dumps({"ok": True, "tasks": shown, "active": sum(1 for t in items if t.get("state") in ACTIVE)}))


def cmd_update(args) -> None:
    items = load()
    t = find(items, args.id)
    if args.state and args.state not in STATES:
        die(f"state must be one of {STATES}")
    if args.state:
        t["state"] = args.state
    if args.note is not None:
        t["note"] = args.note
    t["updated_at"] = int(time.time())
    save(items)
    log_event("update", t["id"], state=t["state"])
    print(json.dumps({"ok": True, "task": t}))


def cmd_finish(args) -> None:
    items = load()
    t = find(items, args.id)
    t["state"] = "done" if args.ok else "failed"
    t["result"] = (args.summary or "")[:3500]
    t["updated_at"] = int(time.time())
    save(items)
    log_event("finish", t["id"], ok=args.ok, summary=t["result"][:200])
    print(json.dumps({"ok": True, "task": t}))


def cmd_stop(args) -> None:
    items = load()
    t = find(items, args.id)
    t["state"] = "stopped"
    t["updated_at"] = int(time.time())
    save(items)
    log_event("stop", t["id"])
    print(json.dumps({"ok": True, "task": t}))


def cmd_stall(args) -> None:
    items = load()
    t = find(items, args.id)
    t["state"] = "stalled"
    t["note"] = args.reason or t.get("note", "")
    t["updated_at"] = int(time.time())
    save(items)
    log_event("stall", t["id"], reason=args.reason)
    print(json.dumps({"ok": True, "task": t}))


def fanout_need(task_id: str, kind: str, title: str, question: str) -> None:
    """Best-effort: mirror to attention-inbox, speak, Telegram. Never raise."""
    import subprocess
    here = Path(__file__).resolve()
    # scripts -> skill -> skills -> plugin -> plugins
    plugins = here.parents[4]
    attn = plugins / "attention-inbox" / "skills" / "attention-inbox" / "scripts" / "attention.py"
    voice = plugins / "jarvis-voice" / "skills" / "jarvis-voice" / "scripts" / "jarvis_voice.py"
    tg = plugins / "phone-bridge" / "skills" / "phone-bridge" / "scripts" / "tg_notify.py"
    kind_inbox = "approval" if kind == "approval" else "question"
    line = question or title
    try:
        if attn.exists():
            subprocess.run(
                ["python3", str(attn), "add", "--kind", kind_inbox,
                 "--title", (title or task_id)[:80],
                 "--detail", line[:400],
                 "--source", "jarvis-tasks", "--ref", task_id],
                capture_output=True, timeout=5,
            )
    except Exception:
        pass
    try:
        if voice.exists():
            subprocess.Popen(
                ["python3", str(voice), "speak", f"Needs you. {line[:120]}"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
    except Exception:
        pass
    try:
        if tg.exists():
            subprocess.Popen(
                ["python3", str(tg), "--status", "info",
                 "--text", f"Needs you ({kind}): {line[:180]}"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
    except Exception:
        pass


def cmd_need(args) -> None:
    items = load()
    t = find(items, args.id)
    t["state"] = "needs_approval" if args.kind == "approval" else "needs_answer"
    t["note"] = args.question or ""
    t["updated_at"] = int(time.time())
    save(items)
    log_event("need", t["id"], need_kind=args.kind, question=t["note"][:200])
    if not getattr(args, "no_fanout", False):
        fanout_need(t["id"], args.kind, t.get("title", ""), t.get("note", ""))
    print(json.dumps({"ok": True, "task": t}))


def main() -> None:
    p = argparse.ArgumentParser(prog="jarvis-tasks", description="AntiGem Jarvis task ledger")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add", help="record a new delegated task")
    a.add_argument("--goal", required=True)
    a.add_argument("--title", default="")
    a.add_argument("--cwd", default="")
    a.add_argument("--note", default="")

    l = sub.add_parser("list", help="active tasks (or --all)")
    l.add_argument("--all", action="store_true")

    u = sub.add_parser("update", help="set state or note")
    u.add_argument("--id", required=True)
    u.add_argument("--state", default=None)
    u.add_argument("--note", default=None)

    f = sub.add_parser("finish", help="mark done or failed")
    f.add_argument("--id", required=True)
    f.add_argument("--ok", action="store_true")
    f.add_argument("--summary", default="")

    s = sub.add_parser("stop", help="mark stopped")
    s.add_argument("--id", required=True)

    st = sub.add_parser("stall", help="mark no-progress")
    st.add_argument("--id", required=True)
    st.add_argument("--reason", default="")

    n = sub.add_parser("need", help="needs approval or answer")
    n.add_argument("--id", required=True)
    n.add_argument("--kind", choices=["approval", "answer"], required=True)
    n.add_argument("--question", default="")
    n.add_argument("--no-fanout", action="store_true", help="do not mirror to inbox/voice/telegram")

    args = p.parse_args()
    {
        "add": cmd_add,
        "list": cmd_list,
        "update": cmd_update,
        "finish": cmd_finish,
        "stop": cmd_stop,
        "stall": cmd_stall,
        "need": cmd_need,
    }[args.cmd](args)


if __name__ == "__main__":
    main()
