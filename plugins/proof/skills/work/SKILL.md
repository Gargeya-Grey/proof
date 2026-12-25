---
name: work
description: Verification-first routine for engineering work beyond a trivial edit - build a feature, fix a bug, refactor, investigate how code works, tune performance, review, or ship. Load it before you plan or edit. It routes directly to proof's high-leverage leaf skills and pstack playbooks. Load it again after a context summary, and on every escape, a defect found in work you called done.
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
- Anything larger: read `references/pstack/skills/poteto-mode/SKILL.md` in full and follow it, with the Routes, Verification, Economy, Path rule, and `skills/work/PSTACK-OVERRIDES.md`. If `../../references/pstack/skills/poteto-mode/SKILL.md`, counted from this file, does not exist, this skill was installed without the rest of its plugin. Tell the user to install `proof` with the host's plugin command, or on other hosts by cloning its repository (README at https://github.com/Gargeya-Grey/proof). Then continue with Verification steps 1 and 2 and the routes to the installed skills (`tdd`, `grilling`, `codebase-design`, `writing-for-agents`), and skip every file under `references/`.

## Routes

Start here for every matching trigger, including mid-task while a playbook is already running.

| Task / Trigger | First stop |
|---|---|
| Edit a shared/core file or assess what a change could break | Read `references/pstack/skills/blast-radius/SKILL.md` and prove the one safety fact by running real code before editing. |
| Fix an escape: a defect in work you called done, found by a reviewer, a test, CI or the user | Read `references/pstack/skills/correct/SKILL.md` and apply it to that class now, from its first report. Find every instance of the class before you fix one, and add the check of your own that should have found it. When the same class comes back after your class fix, read `references/pstack/skills/principle-attack-the-premise/SKILL.md` before the next fix. A stop rule in your instruction files comes first (Authority). |
| Debug a defect | pstack's Bug fix playbook (`playbooks/bug-fix.md`). Prove the fix with the `tdd` skill. |
| Prove an invariant, a race, a retry, a state machine or a parser where tests reach too little | Look in the folders of Verification step 1 for a project skill that runs a model checker, a prover or another formal verifier against named code. None: `references/pstack/skills/create-formal-verification-skill/SKILL.md`. One, and the code it checks has changed: `references/pstack/skills/maintain-formal-verification-skill/SKILL.md`. |
| Measure or claim a speedup, latency, throughput, or CI win | Read `references/pstack/skills/benchmark-checklist/SKILL.md` and `references/pstack/skills/principle-explain-the-number/SKILL.md` before reporting the number. |
| Continue after a context summary (compaction) | Before the next step, read `references/pstack/skills/poteto-mode/SKILL.md` again, and every playbook, principle and skill file that the summary or your task list names. The host may bring this file back after a summary; the files it sent you to come back only when you read them again. Where this plugin's hooks run, a notice that starts with `proof:` follows the summary, and the host refuses file edits and shell commands until you read the hub again in full. When the summary has no `proof:` notice beside it, the hooks are not active on this host: tell the user once per session, then do this row yourself. |
| Split work into units for parallel subagents | The user's own orchestration skill when one exists (for example `task-graph`). When that skill or the user's rules reserve its start for the user, ask the user to start it. When no such skill exists, or a reserved one has no user to start it (a headless run), write a task file before any worker starts: the goal in one line, each unit with its own files and its acceptance check, the contracts between units, and the commands that prove the whole change. Workers follow the Economy worker contract. You collect: check each unit against its acceptance check and the contracts, then run the full proof. Then one review of the combined diff against the task file, by the reviewer the user's rules name, else as the Review route says. |
| Research how code works or why it is built that way | pstack's Investigation playbook (`playbooks/investigation.md`), with pstack's how and why skills. |
| Review a diff, branch or PR | The host's own review skill when the host lists one that reports findings without editing (for example Claude Code `code-review` without `--fix`, Codex `review-agent`, Grok `review`). Otherwise review it yourself, or with one fresh reviewer subagent. Report findings. Edit files, post comments or open a draft review on the PR only when the user asks. |
| Create, repair or audit the project's verification skill | Find it with Verification step 1. None: `references/pstack/skills/create-verification-skill/SKILL.md`. One: `references/pstack/skills/maintain-verification-skill/SKILL.md`. |
| Start new work where a wrong guess wastes hours (a new product, a redesign, a wide study, a feature of several screens) and the request leaves open what the user wants | The intent rule in the user's instruction files, when they have one. Otherwise, in the session that talks to the user: look up what you can, then write a brief of at most six lines (the goal in the user's own words, in, out, what must stay as it is, how the user will see it is done). With it, ask one round of 1 to 3 questions that only the user can settle, each with your recommended answer; the question about a verification skill, when it is due, goes in the same round. A bug, a named issue or a clear order skips this row. With no user to answer (a subagent, a headless run), state your assumptions in the report. |
| The user asks to be grilled or interviewed, or to stress-test a plan or decision | The `grilling` skill, in the session that talks to the user. |
| Design a module, interface or seam | The `codebase-design` skill. |
| Write a skill, prompt, AGENTS.md or CLAUDE.md | The `writing-for-agents` skill. |
| Resume earlier work, or take over another agent's work | pstack's Session pickup playbook (`playbooks/session-pickup.md`). |
| This session's context was summarized for the second time, or more | The session is too long: it forgets, and every turn costs more. Finish the unit in progress and start no new one. No work left: report as usual. Work left: write the note that `skills/handoff/SKILL.md` describes, at the place the user's rules name when they name one. Then continue in a fresh session: start it yourself when the user's rules allow that, else give the user the note's path and the first message to paste. A subagent hands its unit back to its parent instead. |
| Pause work, or hand it to another session | pstack's Pause safely playbook (`playbooks/pause-safely.md`). Write the note that `skills/handoff/SKILL.md` describes. |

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
- **Review convergence.** An outside reviewer is a review bot or a person on the pull request, not a subagent you start. A round is one review of one pushed head. A defect in work you called done is an escape: it takes the escape route in Routes. All outside reviewers together get at most 2 rounds, and each round gets at most one push. Every round: fix defects (wrong behaviour, a crash, a broken build or test, data loss, security, privacy, a doc the code contradicts), and the same fault in every other place in the change. Answer the rest with a reason or an issue link. After round 2, deliver those fixes in one push, request no further review, and finish.
- **Worker contract.** A subagent does one unit with its own files, proves it with the checks for those files, and hands back once, with evidence. The main session runs the full suite, waits on CI and answers pull-request reviews. Follow-up work goes to the main session, or to a fresh subagent whose brief holds the original brief, every later directive and the prior report.
- **Model tier by work.** When the user has no model policy and the host offers tiers, build at the middle tier, and use the strongest tier for review or after a failed attempt. Otherwise use the host's default.
- **Batched turns and cache-hot bursts.** Each turn reads the whole context again. An idle gap longer than the host's prompt-cache window turns the cache cold, and the next turn pays about ten times as much for its input. Send independent reads and checks together in one turn, finish cohesive units in one hot burst, never poll, wake only on an event that needs action, and hand a wait that will outlast the window to a fresh small session.
- **Strategic seam check.** Before editing a multi-unit or high-risk change, check module seams (`codebase-design`), swappable vendor adapters, backward compatibility, and complexity budget so the codebase compounds cleanly over 1–5 years.
- **User calls.** Decide all engineering, architecture, security, privacy, CI, testing, and routine wording calls yourself; record each non-trivial decision with its rationale, alternatives rejected, and proof in your final report or the project's decision log. Ask the user only about product taste (visual/UX forks), money, truly irreversible production-data deletion/overwrite, legal or external brand commitments, their own accounts, or a question that this file or a routed skill (`grilling`) tells you to ask. Commits, pushes, merges and posts still follow the Overrides.
- **Refused merge.** When a merge is refused and the refusal names no specific check, review thread or approval, read the pull request's unresolved review threads, required checks and required approvals before you suspect a branch rule or ask the user.
- **Approvals.** Point the user at an approval prompt only when a tool result shows one waiting.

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

When opening any file under `references/pstack/`, also read `skills/work/PSTACK-OVERRIDES.md` for Cursor-to-host overrides and the Host map. These two rules always apply:

| pstack text | Do this instead |
|---|---|
| swarm, Autopilot-full, Autopilot-stack | The parallel-units route above. |
| Any commit, "commit liberally", rebase, push, PR or merge step | Do it only when the user asked for it or the user's own instructions (instruction files, a skill the user runs) say to. Otherwise leave the change uncommitted and say so. |
