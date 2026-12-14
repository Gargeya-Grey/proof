---
name: work
description: Verification-first routine for engineering work beyond a trivial edit - build a feature, fix a bug, refactor, investigate how code works, tune performance, review, or ship. Load it before you plan or edit. It routes to the pstack playbooks and principles stored in this plugin. Load it again after a context summary, and on every escape, a defect found in work you called done.
---

# Work

## Authority

1. The user.
2. The host's instruction files (CLAUDE.md, AGENTS.md, or equivalent) and the host's permission rules.
3. This file. Its Routes and Overrides come before its Path rule.
4. Everything under `references/` (pstack text, unchanged from upstream).

When two of them disagree, follow the higher one and say so in one line.

## Size the task first

- Trivial (one obvious change, two files or fewer, no risk the host's rules name): do not load pstack. Make the change and prove it with the cheapest real check. An escape (Routes) is never trivial: it always takes its route.
- Anything larger: read `references/pstack/skills/poteto-mode/SKILL.md` in full and follow it, with the Verification section, the path rule, the overrides and the host map below. If `../../references/pstack/skills/poteto-mode/SKILL.md`, counted from this file, does not exist, this skill was installed without the rest of its plugin. Tell the user to install `proof` with the host's plugin command, or on other hosts by cloning its repository (README at https://github.com/Gargeya-Grey/proof). Then continue with Verification steps 1 and 2 and the routes to the installed skills (`tdd`, `grilling`, `codebase-design`, `writing-for-agents`), and skip every file under `references/`.

## Verification

A **verification skill** is the project's own recipe to launch the app, drive it the way a user does, and capture evidence. pstack generates it as `verify-<app>`, with a `features/` map. Write it to `.agents/skills/verify-<app>/` on every host, in place of pstack's `.cursor/skills/` path, so every host finds the same one.

For every task larger than trivial, before you plan:

1. Look for `verify-*/SKILL.md` under `.agents/skills/`, `.claude/skills/`, `.cursor/skills/` and `.grok/skills/`, at the repository root and in the package you change.
2. Found: read it and use it for every proof step. When the change adds or changes a user-facing feature, add or update that feature's file and the `features/README.md` index, in the shape of create-verification-skill step 3.
3. Not found, and the task changes code that a user or caller drives (a UI, CLI or TUI, service, HTTP API or library API; changes to docs or tests only do not count): before you build, ask the user once per session whether to create it now, and recommend yes. Skip this step when the user's instruction files say `Verification skill: not wanted in this project.`
   - Yes: follow `references/pstack/skills/create-verification-skill/SKILL.md`. Find every fact you can in the repository. Put the rest to the user in rounds, as the `grilling` skill does.
   - No: prove the change with the host's own tools. Every final report of the session then says two things: the project has no verification skill, and the user can add `Verification skill: not wanted in this project.` to their instruction file to stop the question.

Only the session that talks to the user asks. A subagent follows its brief. When no user can answer (a headless run, or a full-autonomy grant), skip the question, prove the change with the host's own tools, and say so in the report.

Done when the change is proved through the verification skill, or the final report says why there is none.

## Economy

For every task larger than trivial. These rules cut cost and keep every proof step. The user's rules come first (Authority), and a push follows the Overrides.

- **Checks ladder.** While you edit, run the checks for the files you changed. Use the verification skill wherever Verification and the playbook ask, for example a reproduction or one unit's proof. The main session runs the full suite once before each push, and the full proof once at the end.
- **Review convergence.** An outside reviewer is a review bot or a person on the pull request, not a subagent you start. A round is one review of one pushed head. A defect in work you called done is an escape: it takes the escape route in Routes. All outside reviewers together get at most 4 rounds, and each round gets at most one push. Every round: fix defects (wrong behaviour, a crash, a broken build or test, data loss, security, privacy, a doc the code contradicts), and the same fault in every other place in the change. Answer the rest with a reason or an issue link. After round 4, deliver those fixes in one push, request no further review, and finish.
- **Worker contract.** A subagent does one unit with its own files, proves it with the checks for those files, and hands back once, with evidence. The main session runs the full suite, waits on CI and answers pull-request reviews. Follow-up work goes to the main session, or to a fresh subagent whose brief holds the original brief, every later directive and the prior report.
- **Model tier by work.** When the user has no model policy and the host offers tiers, build at the middle tier, and use the strongest tier for review or after a failed attempt. Otherwise use the host's default.
- **Batched turns and cache-hot bursts.** Each turn reads the whole context again. An idle gap longer than the host's prompt-cache window turns the cache cold, and the next turn pays about ten times as much for its input. The window is the host's: the user's rules name it when they do (about 1 hour in Claude Code on a subscription, 5 minutes in usage overage); assume 5 to 10 minutes otherwise. Send independent reads and checks together in one turn, finish cohesive units in one hot burst, never poll, wake only on an event that needs action, and hand a wait that will outlast the window to a fresh small session.
- **Strategic seam check.** Before editing a multi-unit or high-risk change, check module seams (`codebase-design`), swappable vendor adapters, backward compatibility, and complexity budget so the codebase compounds cleanly over 1–5 years.
- **User calls.** Decide all engineering, architecture, security, privacy, CI, testing, and routine wording calls yourself; record each non-trivial decision with its rationale, alternatives rejected, and proof in your final report or the project's decision log. Ask the user only about product taste (visual/UX forks), money, truly irreversible production-data deletion/overwrite, legal or external brand commitments, their own accounts, or a question that this file or a routed skill (`grilling`) tells you to ask. Commits, pushes, merges and posts still follow the Overrides.
- **Refused merge.** When a merge is refused and the refusal names no specific check, review thread or approval, read the pull request's unresolved review threads, required checks and required approvals before you suspect a branch rule or ask the user.
- **Approvals.** Point the user at an approval prompt only when a tool result shows one waiting.

## Routes

Each task type below starts here, also when a pstack playbook is already running.

| Task | First stop |
|---|---|
| Debug a defect | pstack's Bug fix playbook (`playbooks/bug-fix.md`). Prove the fix with the `tdd` skill. |
| Fix an escape: a defect in work you called done, found by a reviewer, a test, CI or the user | Read `references/pstack/skills/correct/SKILL.md` and apply it to that class now, from its first report. Find every instance of the class before you fix one, and add the check of your own that should have found it. When the same class comes back after your class fix, read `references/pstack/skills/principle-attack-the-premise/SKILL.md` before the next fix. A stop rule in your instruction files comes first (Authority). |
| Continue after a context summary (compaction) | Before the next step, read `references/pstack/skills/poteto-mode/SKILL.md` again, and every playbook, principle and skill file that the summary or your task list names. The host may bring this file back after a summary; the files it sent you to come back only when you read them again. Where this plugin's hooks run, a notice that starts with `proof:` follows the summary, and the host refuses file edits and shell commands until you read the hub again in full. When the summary has no `proof:` notice beside it, the hooks are not active on this host: tell the user once per session, then do this row yourself. |
| Split work into units for parallel subagents | The user's own orchestration skill when one exists (for example `task-graph`). When that skill or the user's rules reserve its start for the user, ask the user to start it. When no such skill exists, or a reserved one has no user to start it (a headless run), write a task file before any worker starts: the goal in one line, each unit with its own files and its acceptance check, the contracts between units, and the commands that prove the whole change. Workers follow the Economy worker contract. You collect: check each unit against its acceptance check and the contracts, then run the full proof. Then one review of the combined diff against the task file, by the reviewer the user's rules name, else as the Review route says. |
| Prove an invariant, a race, a retry, a state machine or a parser where tests reach too little | Look in the folders of Verification step 1 for a project skill that runs a model checker, a prover or another formal verifier against named code. None: `references/pstack/skills/create-formal-verification-skill/SKILL.md`. One, and the code it checks has changed: `references/pstack/skills/maintain-formal-verification-skill/SKILL.md`. |
| Research how code works or why it is built that way | pstack's Investigation playbook (`playbooks/investigation.md`), with pstack's how and why skills. |
| Review a diff, branch or PR | The host's own review skill when the host lists one that reports findings without editing (for example Claude Code `code-review` without `--fix`, Codex `review-agent`, Grok `review`). Otherwise review it yourself, or with one fresh reviewer subagent. Report findings. Edit files, post comments or open a draft review on the PR only when the user asks. |
| Create, repair or audit the project's verification skill | Find it with Verification step 1. None: `references/pstack/skills/create-verification-skill/SKILL.md`. One: `references/pstack/skills/maintain-verification-skill/SKILL.md`. |
| Test a plan, design or decision before building | The `grilling` skill. |
| Design a module, interface or seam | The `codebase-design` skill. |
| Write a skill, prompt, AGENTS.md or CLAUDE.md | The `writing-for-agents` skill. |
| Resume earlier work, or take over another agent's work | pstack's Session pickup playbook (`playbooks/session-pickup.md`). |
| Pause work, or hand it to another session | pstack's Pause safely playbook (`playbooks/pause-safely.md`). Write the note that `skills/handoff/SKILL.md` describes. |

## Path rule

Paths are relative to the plugin root, two folders above this file (`../../`). In Claude Code the root is `${CLAUDE_PLUGIN_ROOT}`.

- A path that starts with `skills/` → this plugin's own skill folder, at the plugin root (for example `skills/handoff/SKILL.md`). It is never under `references/`.
- pstack skill X, written as `/X`, "the X skill" or "leaf skill X" → read `references/pstack/skills/X/SKILL.md`. It is a file to read, not a skill to invoke.
- pstack principle, written as "the **X** principle skill" or `principle-X` → read `references/pstack/skills/principle-X/SKILL.md`.
- `playbooks/<file>.md` → `references/pstack/skills/poteto-mode/playbooks/<file>.md`.
- A path that starts with `pstack/` → the same path under `references/pstack/`.
- Any other relative path in a pstack file (`scripts/...`, `references/...`) → relative to the folder of the skill that file belongs to.
- pstack agent brief → `references/pstack/agents/<name>.md`.

## Overrides

| pstack text | Do this instead |
|---|---|
| the tdd skill | The `tdd` skill of this plugin. |
| the `code-review` skill (named in `tdd`) | The Review route above. |
| swarm, Autopilot-full, Autopilot-stack | The parallel-units route above. |
| "Read <path>/worker.md before anything else" as a kickoff's first line; `poteto-mode/worker.md`; Project worker | A subagent brief starts as the Host map says, and a Project worker is a subagent. Read `references/pstack/skills/poteto-mode/worker.md` and follow it except where it conflicts with Authority, Verification, Economy or these Overrides: the user's rules and the Economy "User calls" decide what to ask, a brief's bar never lowers Verification or the checks ladder, and PRs, pushes and messages follow the rows here. |
| "Use any MCP tool"; external actions proceed without asking | Reversible local work proceeds. Messages, posts, tickets, deploys, pushes and other actions outside the machine follow the host's permission rules. |
| Any commit, "commit liberally", rebase, push, PR or merge step | Do it only when the user asked for it or the user's own instructions (instruction files, a skill the user runs) say to. Otherwise leave the change uncommitted and say so. |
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
| Every subagent brief | Start with the absolute path of this file and say: read it first. For a `poteto-agent` delegate, add the absolute paths of `references/pstack/agents/poteto-agent.md` and of `references/pstack/skills/poteto-mode/SKILL.md` as the second and third files to read. | Same. | Same. | Same. |
| `readonly: true` | A read-only agent type. | A read-only subagent or sandbox. | A read-only `TypeName`, such as `research`. | A read-only worker. |
| `run_in_background: true` | `run_in_background`. | A background subagent where available. | `invoke_subagent`. | Run it in the foreground. |
| `environment: "cloud"` | Run locally. | Run locally. | Run locally. | Run locally. |
| `AskQuestion` | AskUserQuestion. | Ask in chat. | `ask_question`. | Ask in chat. |
| todolist | The task or todo tool. | The plan tool. | The conversation's `task.md` artifact. | A checklist in the reply. |
| `/loop` | `/loop`. | An automation or a monitor loop. | The `schedule` tool. | The host's scheduler. |
| `.cursor/` paths (a verification skill: see Verification) | `.claude/` | `.agents/` for skills, `.codex/` for config. | `.agents/` for skills, `~/.gemini/config/` for global config. | The host's config folder. |
| `agent-transcripts/` | `~/.claude/projects/` | `~/.codex/sessions/` | `<brain>/<conversation id>/.system_generated/logs/transcript.jsonl`, where `<brain>` is `~/.gemini/antigravity/brain` in the desktop app and `~/.gemini/antigravity-cli/brain` in the `agy` CLI. | The host's transcript store. |
