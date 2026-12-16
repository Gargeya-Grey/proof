# Pstack Overrides & Host Map

Read this file whenever you open any playbook, principle, or skill under `references/pstack/`. These mappings translate Cursor-specific upstream pstack wording to this host without modifying vendored files.

## Overrides

| pstack text | Do this instead |
|---|---|
| the tdd skill | The `tdd` skill of this plugin. |
| the `code-review` skill (named in `tdd`) | The Review route in `skills/work/SKILL.md`. |
| "Read `<path>/worker.md` before anything else" as a kickoff's first line; `poteto-mode/worker.md`; Project worker | A subagent brief starts as the Host map says, and a Project worker is a subagent. Read `references/pstack/skills/poteto-mode/worker.md` and follow it except where it conflicts with Authority, Verification, Economy or these Overrides: the user's rules and the Economy "User calls" decide what to ask, a brief's bar never lowers Verification or the checks ladder, and PRs, pushes and messages follow `skills/work/SKILL.md`. |
| "Use any MCP tool"; external actions proceed without asking | Reversible local work proceeds. Messages, posts, tickets, deploys, pushes and other actions outside the machine follow the host's permission rules. |
| Pause safely: the WIP commit | No commit. Write the resume note that `skills/handoff/SKILL.md` describes. |
| Session pickup: trust the trail | Re-verify the current state before you build on it. |
| setup-pstack, `pstack-models.mdc` and its role lines (`swarm workers`, `arena runners`, `arena cross-judge pool`), model names and slugs (`claude-*`, `gemini-*`, `-fast`), the Fable exception, the `model:` line in `poteto-agent.md`, "explicit model per role", "Match the model to the job", a reasoning level "per the Subagents section", "Fresh subagents by default", a subagent "on another vendor's model" (show-me-your-work) | The user's model and subagent policy (for example a routing file their instructions name) for the model, the effort and the speed, else the Economy model tier at the host's default effort and speed. Never pass a model name taken from pstack text, and never tell the user to run `/setup-pstack`. When the policy offers no model from another vendor, run a panel on the models it allows, skip a cross-vendor judge, give a cross-vendor review (the show-me-your-work trail review) to a fresh subagent on an allowed model, and say so in the report (arena reports "that Phase C skipped the judge"). |
| The goal restatement that opens a first message, a PR's `## Why` or a final report | Keep it, after any line the user's rules put first (for example a tier line). |
| "Copy its steps into the todolist tool first" (Playbooks); "name each principle that shaped a decision" (Non-negotiables) | Use the playbook's steps as the default order. Skip a step only when it does not fit the task, with a one-line reason; a step the playbook marks mandatory stays (Authority still applies). Do not cite principles in the reply. |
| create-skill (Cursor built-in), the Authoring a skill playbook | The `writing-for-agents` skill. |
| deslop (cursor-team-kit) | The unslop reference and a self-review of the diff. In Claude Code, also the `simplify` skill when it is listed. |
| control-ui, control-cli (cursor-team-kit) | The project's verification skill (Verification section). Without one, drive the real surface with the host's own tools: a browser tool for web UIs, the shell for CLIs and TUIs. |
| Bugbot, Origin, `gt` (Graphite) | Use them only when the repository already uses them. Default to `gh`. |
| "Address broken skills ... Put out-of-band fixes in their own PR" (Autonomous run, step 4) | Report the broken pstack line in one line and use the closest mapping here. Never edit files of this plugin. |
| Point the user at `/create-verification-skill` or `/maintain-verification-skill` | Those commands do not exist. Tell the user to ask in words: "create the verification skill" or "audit the verification skill". |
| teach, bro, reflect, automate-me, poteto-help, make-bot-ui, sharpen | Not installed. Skip them. |
| Catch the user up per the ketchup or ketchup-video skill | Not installed. Write the reply as poteto-mode's Writing the reply says, with the content the playbook names. |
| Read model-checker results with the statechart skill | Not installed. Give each violation the checker reports as its shortest trace, step by step in plain words. |

## Host map

| pstack name | Claude Code | Codex | Antigravity | Other hosts |
|---|---|---|---|---|
| `Task`, any `subagent_type` | Agent tool with an agent type from the host's own list, chosen by the user's routing rules. Never pass a pstack `subagent_type` value such as `poteto-agent`. | A subagent. Ignore `subagent_type`. | `invoke_subagent` with a `TypeName` from the host's own list. Never pass a pstack `subagent_type` value. | The host's subagent tool, or do the step inline. |
| Every subagent brief | Start with the absolute path of `skills/work/SKILL.md` and say: read it first. For a `poteto-agent` delegate, add the absolute paths of `references/pstack/agents/poteto-agent.md` and of `references/pstack/skills/poteto-mode/SKILL.md` as the second and third files to read. | Same. | Same. | Same. |
| `readonly: true` | A read-only agent type. | A read-only subagent or sandbox. | A read-only `TypeName`, such as `research`. | A read-only worker. |
| `run_in_background: true` | `run_in_background`. | A background subagent where available. | `invoke_subagent`. | Run it in the foreground. |
| `environment: "cloud"` | Run locally. | Run locally. | Run locally. | Run locally. |
| `AskQuestion` | AskUserQuestion. | Ask in chat. | `ask_question`. | Ask in chat. |
| todolist | The task or todo tool. | The plan tool. | The conversation's `task.md` artifact. | A checklist in the reply. |
| `/loop` | `/loop`. | An automation or a monitor loop. | The `schedule` tool. | The host's scheduler. |
| `.cursor/` paths (a verification skill: see Verification) | `.claude/` | `.agents/` for skills, `.codex/` for config. | `.agents/` for skills, `~/.gemini/config/` for global config. | The host's config folder. |
| `agent-transcripts/` | `~/.claude/projects/` | `~/.codex/sessions/` | `<brain>/<conversation id>/.system_generated/logs/transcript.jsonl`, where `<brain>` is `~/.gemini/antigravity/brain` in the desktop app and `~/.gemini/antigravity-cli/brain` in the `agy` CLI. | The host's transcript store. |
