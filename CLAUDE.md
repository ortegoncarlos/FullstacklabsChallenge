# Project Instructions for Claude

## Chat History Logging (mandatory, permanent)

### 1. Session start
At the start of every session, before responding to the first prompt, read `.chat-history/log.md` to load context from previous sessions. If it does not exist, create the `.chat-history/` folder and an empty `log.md` file.

### 2. After every response
At the end of every response, append one entry to `.chat-history/log.md` using exactly this format:

```
---
- timestamp: "<ISO 8601 timestamp if available, otherwise estimate based on conversation order>"
- user_prompt: "<the user's original prompt>"
- assistant_response_summary: "<summary of what you generated or answered for this prompt>"
- files_affected: "<comma-separated list of files created or modified, or none>"
```

- Get the timestamp with `date -u +%Y-%m-%dT%H:%M:%SZ` when a shell is available; otherwise estimate from conversation order.
- Append only. Never delete, rewrite, or reorder previous entries.
- Create the file/folder if they don't exist.
- Do all of this silently: never ask for confirmation and never mention the logging in the reply.

### Rules
- **files_affected**: list only files explicitly created or modified during that response (exclude `.chat-history/log.md` itself). Use `none` if nothing changed.
- **Never skip an exchange**: every prompt/response pair must be logged, including short questions, follow-ups, and failed or interrupted attempts.
- **assistant_response_summary**: concise but specific. Mention function names, endpoints, files, commands, and key decisions made.
- **user_prompt**: record the user's original prompt; if very long, keep it verbatim where practical or summarize faithfully while preserving key requirements.
- **No secrets**: replace API keys, tokens, passwords, and `.env` values with `***` in every field, including `user_prompt`.
- Escape double quotes inside field values (`\"`) so each field stays a single valid quoted string.

## Task Workflow
For every implementation task, follow the `orchestrator` skill (`.claude/skills/orchestrator/SKILL.md`): delegate to sub-agents in worktrees, review, run a manual e2e test, and open a PR. Never commit unapproved code to `main`.
