---
description: Delegate a job to a tracked subagent task (AntiGem Jarvis grammar)
allowed-tools: Agent, Bash, Read, Write, Edit, Glob, Grep
argument-hint: "do X and tell me when done" | list | status <id> | stop <id>
---

Invoke the `jarvis-tasks` skill with this input: **$ARGUMENTS**

Empty args: `list` the open tasks. A sentence that is a goal ("fix the
failing tests and tell me when it's done") is a new delegated task, not a
question to answer in this turn.
