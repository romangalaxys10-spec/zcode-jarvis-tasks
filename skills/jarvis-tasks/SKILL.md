---
name: jarvis-tasks
description: Hand a big job to a subagent and track it (starting / running / needs-approval / stalled / done) without waiting inside the current turn. Use when the user says "fix X and tell me when done", "run this in the background", or hands over a multi-step job they will check later.
---

# Jarvis Tasks

Port of AntiGem's Jarvis task manager (`JarvisTasks.kt` + the no-wait rule in `JarvisSkill.guide()`).

## The one rule models forget

**Never wait for delegated work inside a turn.** No sleep, no timeout loop, no repeated `jarvis_tasks.py list` to "watch" a task. Delegate, record the task, then END YOUR TURN. The result comes back when the subagent finishes, or the user asks.

## Script

`scripts/jarvis_tasks.py` (stdlib only). Ledger: `~/.zcode/jarvis-tasks/tasks.jsonl`.

```bash
python3 scripts/jarvis_tasks.py add --goal "fix failing tests in ~/proj and report" --title "fix tests"
python3 scripts/jarvis_tasks.py list
python3 scripts/jarvis_tasks.py update --id <id> --state running
python3 scripts/jarvis_tasks.py need --id <id> --kind approval --question "may I force-push?"
python3 scripts/jarvis_tasks.py stall --id <id> --reason "no new output in 10 min"
python3 scripts/jarvis_tasks.py finish --id <id> --ok --summary "3 tests green"
python3 scripts/jarvis_tasks.py stop --id <id>
```

## Procedure

1. **CLASSIFY.** Is this a job the user wants done later (task), or a question to answer now? A task has a goal and a done-condition. "What's the status of the build?" is not a task.
2. **SNAPSHOT.** If the job edits files, take a `checkpoints` snapshot first (see [[checkpoints]]).
3. **ADD** the task to the ledger. State starts at `starting`.
4. **DELEGATE** with the Agent tool, one fresh subagent, self-contained brief:
   - the goal, the cwd, the done-condition
   - "if you need an approval-tier action (force-push, publish, spend, delete beyond the task), output `NEEDS_APPROVAL: <what>` and stop"
   - "if you cannot proceed, output `STALLED: <why>` and stop"
   - "output a two-line summary when done"
   - stop-loss: 3 fix attempts, then failed
5. **MARK** `running` after the Agent call is launched.
6. **END THE TURN.** Tell the user the task id and that you will report when it lands. Do not poll.
7. **WHEN THE SUBAGENT RETURNS**, `finish --ok` or `finish` (failed) with the summary, and tell the user in one short paragraph. If it printed `NEEDS_APPROVAL`, `need --kind approval` and ask the user. If `STALLED`, `stall`.

## States (do not invent others)

| State | Meaning |
|---|---|
| `starting` | recorded, subagent not yet moving |
| `running` | subagent launched |
| `needs_approval` | stopped for a human yes/no |
| `needs_answer` | stopped for a missing fact |
| `stalled` | no progress; human decides next |
| `done` | finished ok |
| `failed` | finished not ok |
| `stopped` | user cancelled |

## Needs-you chain (wired)

`need` now fans out, unless `--no-fanout`:

1. Mirror to [[attention-inbox]] (`--source jarvis-tasks --ref <task-id>`).
2. [[jarvis-voice]] speaks "Needs you. <question>".
3. [[phone-bridge]] Telegram ping, only if `~/.config/zcode-phone-bridge/config.json` exists.

Resolve in the inbox, or `finish`/`stop` the task. `--no-fanout` is for tests.

## Hard rules

1. Max 3 fix attempts on the same cause, then `failed`.
2. Approval-tier operations are never executed unattended (same tiers as night-shift: payment, send-message, publish, purchase, force-push).
3. Do not put file paths or code in a "tell me when done" reply. One to three short sentences.
4. Several independent jobs may be delegated in one turn (parallel Agent calls, isolated files). Dependent jobs serialize.
5. Empty goal: ask what the job is. Do not invent work.

## Output

Every mutation prints one JSON line with the full task. Read `result` (capped at 3500 chars, AntiGem `RESULT_MAX`) as the subagent's summary.
