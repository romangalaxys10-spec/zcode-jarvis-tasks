# Jarvis Tasks

AntiGem's Jarvis task grammar for ZCode: delegate a job, track it, do not wait in-turn.

> **Attribution**: inspired by AntiGem's Jarvis task manager
> ([SantoshKurmi/antigem](https://github.com/SantoshKurmi/antigem), GPLv3).
> This plugin is an independent Python implementation of the state machine, not a copy of AntiGem's Kotlin code.

## Why

"Fix the failing tests and tell me when it's done" breaks agents that poll in a loop. AntiGem solved this on the phone: the assistant records a task, spawns it in its own chat, and reports finished / failed / stuck / needs-approval as events. This plugin ports that grammar (states, 3500-char result cap, 3-strike stop-loss, no-wait rule) to ZCode subagents.

## How it works

| Piece | What it does |
|-------|--------------|
| Ledger | `~/.zcode/jarvis-tasks/tasks.jsonl` (+ `events.jsonl`) |
| CLI | stdlib `scripts/jarvis_tasks.py`: `add`, `list`, `update`, `need`, `stall`, `finish`, `stop` |
| Skill | Classify, snapshot, add, delegate via Agent, mark running, end the turn |
| Command | `/jarvis-tasks "fix X and tell me when done"` or `list` |

night-shift is overnight batch with a policy file. jarvis-tasks is the interactive hand-off: same approval tiers, different moment.

## Install

Option A, self-installable marketplace: Plugin Marketplace, Add, Add Plugin Marketplace, paste `~/.zcode/workspace/default/plugins/jarvis-tasks`, Install.

Option B, manual: copy the folder into your ZCode `plugins/` directory.

## Try it

```
/jarvis-tasks fix the lint errors in ~/proj and tell me when done
/jarvis-tasks list
```

Expected: a task id, then the turn ends. The subagent's summary lands as a `done` or `failed` event, not as a watched loop.

## Requirements

- Python 3 (stdlib only)
- The Agent tool, for delegation

## Limits

- No voice. AntiGem Jarvis speaks; this plugin is the task manager only.
- No inbound Telegram (use phone-bridge if you want a phone ping).
- The ledger is not a process supervisor. If ZCode dies, running subagents die with the session.

---

<p align="center">
  <a href="https://z.ai/subscribe?ic=R0K78RJKNW"><img alt="z.ai coding plans - 10% OFF coupon" src="https://img.shields.io/badge/z.ai%20coding%20plans-10%25%20OFF%20coupon-blueviolet" /></a>
  <a href="https://zcode.z.ai/invite/ALWM9JUA"><img alt="Try ZCode free" src="https://img.shields.io/badge/Try%20ZCode-free%20invite-0969da" /></a>
</p>

## License

MIT. See LICENSE.
