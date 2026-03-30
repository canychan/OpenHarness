---
name: harness-24h
description: A framework for long-running, autonomous agents based on Harness Engineering principles. When a user describes a task idea, Agent automatically initializes the workspace, fills all template files, sets up the cron schedule, and begins execution immediately. No manual file editing required.
---

# Harness-24h | 24-hour Harness Framework

This skill provides a complete framework for executing long-running, autonomous tasks based on the principles of Harness Engineering. It solves the problems of long-term amnesia, state persistence, external validation, and entropy control.

**Based on Anthropic's "Effective harnesses for long-running agents" (Nov 2025):**
- **Initializer Agent**: Sets up environment on first run (creates feature_list.json, init.sh, git repo)
- **Coding Agent**: Makes incremental progress, one feature at a time, with git commits

**Key principle**: The user only describes their task idea. Agent handles everything else — workspace creation, filling all files, setting up the cron schedule, and starting execution.

## Core Concepts

The framework is built around 6 core components of Harness Engineering:
1. **Machine-verifiable contracts**: `mission.md` and `eval_criteria.md`
2. **Knowledge as system of record**: `playbook.md`
3. **Agent senses and effectors**: Configured via `harness_boot.py`
4. **Solving long-term amnesia**: `heartbeat.md` and `progress.md`
5. **Externalized validation loop**: `harness_eval.py`
6. **Mechanized constraints and entropy control**: `harness_cleanup.py`

**Anthropic Pattern Enhancements:**
- `feature_list.json` — Machine-verifiable feature tracking with `passes` field
- `init.sh` — Development environment initialization script
- Git auto-commit and auto-push — Clean state tracking across sessions

For detailed architecture, read `references/architecture.md`.
For common anti-patterns to avoid, read `references/anti-patterns.md`.

---

## Workflow A: Initializer Agent — First Run Setup (FULLY AUTOMATIC)

When a user describes a task idea (e.g. "monitor AI news and write 50 deep-dive articles"), follow ALL steps below without asking the user to fill in any files manually.

**This workflow implements the Anthropic Initializer Agent pattern:** The first agent session sets up the entire environment so subsequent Coding Agents can work effectively.

### Step A1: Decide Workspace Path

Choose a workspace path based on the task name. Convention:
```
/home/ubuntu/{task-slug}/
```
For example, for "AI news deep-dive articles" → `/home/ubuntu/ai-deepdive/`

### Step A2: Initialize Workspace

```bash
python3 /home/ubuntu/skills/harness-24h/scripts/harness_init.py /path/to/workspace --spec "user's task description"
```

This initializes the workspace with:
- All template files including `feature_list.json` and `init.sh`
- Git repository with initial commit
- Auto-push to remote (if configured)

Alternatively, use the older boot script:
```bash
python3 /home/ubuntu/skills/harness-24h/scripts/harness_boot.py /path/to/workspace --init
```

Do NOT ask the user to run this.

### Step A3: Fill ALL Template Files Yourself

Based on the user's task description, Agent must write the following files completely. Do NOT leave any placeholder text (`[Fill in here...]`, `[Example:...]`) in any file.

**File 1 — `mission.md`**: Write the task contract. Must include:
- Task name (one sentence)
- Precise, unambiguous goal
- Completion criteria table: each row must be a machine-checkable condition (file exists, count ≥ N, field non-empty, etc.) — NOT subjective judgments
- Allowed and forbidden operations
- Escalation rules (what to do after N consecutive failures)
- Execution cycle (frequency, max duration per run, deadline)
- Output artifact definitions (format, path, naming convention)

**File 2 — `playbook.md`**: Write the step-by-step execution guide. Must include:
- A numbered list of steps (Step 0 through Step N)
- For each step: what to do, which tools to use, completion signal, failure handling
- Tacit knowledge made explicit (URLs, CSS selectors, API endpoints, data formats, file naming rules)
- Reusable code snippets for common operations (file naming, counting, validation)

**File 3 — `feature_list.json`** (Anthropic Pattern): Write comprehensive feature requirements. Must include:
- JSON array of features with `id`, `category`, `description`, `steps`, `passes` fields
- Aim for 50-200 features for complex projects
- ALL features must have `passes: false` initially
- Each feature must be end-to-end testable
- The Coding Agent will update `passes` to `true` after verifying each feature

**File 4 — `eval_criteria.md`**: Write the external validation rules. Must include:
- Per-artifact validation criteria with machine-checkable conditions
- Python code snippets for each check
- Overall task completion validation
- Quality grading (pass / needs-rework / fail)

**File 5 — `init.sh`**: Write the development environment script. Must include:
- Commands to start necessary servers/services
- Environment variable setup
- Health checks to verify services are running
- Cleanup function for graceful shutdown

**File 6 — `cron_config.md`**: Write the scheduling config. Must include:
- Schedule type (`cron`)
- Cron expression matching the task's required frequency
- `repeat: true`
- A complete prompt template that tells Agent exactly what to do on each trigger

**File 5 — `heartbeat.md`**: Write the initial heartbeat state file.
> ⚠️ IMPORTANT PATH RULE: Write `heartbeat.md` to the **workspace root**, i.e., `{workspace}/heartbeat.md`.
> This is the same directory as `mission.md` and `playbook.md`.
> Do NOT write it to the skill's template directory or any subdirectory.

Initial heartbeat state must have:
- `current_status` = `idle`
- `current_step` = `Step 0 (not started)`
- `completed_article_count` or equivalent progress counter = `0 / {target}`
- `total_runs` = `0`
- `consecutive_failures` = `0`
- Task name filled in from mission.md
- All source health status rows filled with `not checked`

**File 6 — `progress.md`**: Write the initial progress log.
> ⚠️ IMPORTANT PATH RULE: Write `progress.md` to the **workspace root**, i.e., `{workspace}/progress.md`.

Initial progress must have:
- Task name filled in
- Completion criteria table populated from mission.md (all rows marked `not met`)
- All counters initialized to `0`

### Step A4: Create Output Directory Structure

Create any output subdirectories required by the task. For example:
```bash
mkdir -p /path/to/workspace/output/articles
mkdir -p /path/to/workspace/output/drafts
```
Also initialize any seed data files (e.g., `echo "[]" > /path/to/workspace/output/topic_pool.json`).

### Step A5: Verify Workspace is Ready

```bash
python3 /home/ubuntu/skills/harness-24h/scripts/harness_boot.py /path/to/workspace
```

The output must say "✅ Workspace ready, execution can begin."
If it shows issues, fix them before proceeding.

### Step A6: Set Up Cron Schedule

Run the setup script to get schedule parameters:
```bash
python3 /home/ubuntu/skills/harness-24h/scripts/harness_setup_cron.py /path/to/workspace
```

Then immediately use the `schedule` tool with those parameters. Do NOT ask the user to do this.

The `prompt` field of the schedule tool must instruct Agent to:
1. Run `harness_boot.py` to check status
2. Read `mission.md`, `heartbeat.md`, `playbook.md`
3. Execute from the breakpoint recorded in `heartbeat.md`
4. Update `heartbeat.md` and `progress.md` after each run
5. Stop if status is `mission_complete` or `blocked`

The `playbook` field of the schedule tool must summarize the harness execution best practices.

### Step A7: Execute the First Run Immediately

Do NOT wait for the first cron trigger. After setting up the schedule, immediately begin executing the task using the same sequence as Workflow B below.

---

## Workflow B: Coding Agent — Incremental Progress (Cron Trigger)

When triggered by a scheduled cron job, ALWAYS follow this strict sequence.

**This workflow implements the Anthropic Coding Agent pattern:**
- Work on ONE feature at a time
- Leave clean state with git commits
- Test end-to-end before marking `passes: true`

### Step B1: Get Your Bearings (Required Every Session)

Run these commands FIRST to understand the current state:

```bash
pwd                    # See working directory
git log --oneline -10  # See recent commits
```

Then run boot check:
```bash
python3 /home/ubuntu/skills/harness-24h/scripts/harness_boot.py /path/to/workspace
```

Read the output carefully:
- If status is `mission_complete` → Stop. Task is done.
- If status is `blocked` → Stop. Wait for human intervention.
- If `consecutive_failures >= 3` → Mark `blocked`, stop.
- Otherwise → Proceed.

### Step B2: Mark Start

```bash
python3 /home/ubuntu/skills/harness-24h/scripts/harness_heartbeat.py /path/to/workspace start
```

> ⚠️ heartbeat.md is always at `{workspace}/heartbeat.md` — the same directory as mission.md.

### Step B3: Read Context and Choose Feature

In this order:
1. Read `{workspace}/mission.md` — understand goal and constraints
2. Read `{workspace}/heartbeat.md` — find the exact step to resume from
3. Read `{workspace}/progress.md` — understand historical progress
4. Read `{workspace}/playbook.md` — get the execution steps
5. **Read `{workspace}/feature_list.json`** — find highest-priority feature with `passes: false`

### Step B4: Run Init Script and Verify

```bash
cd /path/to/workspace && ./init.sh
```

Run a basic end-to-end test to verify the app/environment is working BEFORE implementing new features.
Fix any existing bugs first.

### Step B5: Work on ONE Feature

**CRITICAL: Work on exactly ONE feature per session.**

1. Choose the highest-priority feature from `feature_list.json` where `passes: false`
2. Implement that feature completely
3. Test it end-to-end (not just unit tests)
4. Only then proceed to mark it passing

### Step B6: Mark Completion with Git Commit

If this round succeeded:
```bash
python3 /home/ubuntu/skills/harness-24h/scripts/harness_heartbeat.py /path/to/workspace done \
  --step "Step X" --feature "F001" --summary "Brief summary of what was accomplished"
```

This will automatically:
- Update `heartbeat.md` status to `completed`
- Update `feature_list.json` (if `--feature` provided) to `passes: true`
- Git commit and auto-push to remote

If this round failed:
```bash
python3 /home/ubuntu/skills/harness-24h/scripts/harness_heartbeat.py /path/to/workspace fail \
  --step "Step X" --error "Error description"
```

To skip auto-push:
```bash
python3 ... done --step "X" --summary "..." --no-push
```

### Step B7: External Validation

```bash
python3 /home/ubuntu/skills/harness-24h/scripts/harness_eval.py /path/to/workspace
```

This validates:
- Output files exist and are not empty
- Heartbeat health (consecutive failures < 3)
- Feature list progress (how many features passing)
- Git history and working directory state

If validation fails: decide whether to retry or mark as blocked.

### Step B8: Entropy Control (Every 10 Runs)

```bash
python3 /home/ubuntu/skills/harness-24h/scripts/harness_cleanup.py /path/to/workspace
```

### Step B9: Mission Complete Check

If all features in `feature_list.json` have `passes: true`:
```bash
python3 /home/ubuntu/skills/harness-24h/scripts/harness_heartbeat.py /path/to/workspace mission_complete
```

---

## Critical Rules (NEVER Violate)

1. **heartbeat.md and progress.md always live at `{workspace}/heartbeat.md` and `{workspace}/progress.md`** — the workspace root, not any subdirectory.
2. **Never leave placeholder text in any file** — if you initialized from templates, you must overwrite with real content before running.
3. **Never self-certify completion** — always run `harness_eval.py` as the external validator.
4. **Never skip reading heartbeat.md** — always resume from the recorded breakpoint.
5. **Never modify mission.md during execution** — it is the user's constitution, read-only for Agent.
6. **Always execute the first run immediately** after setup, without waiting for the cron trigger.
7. **Work on ONE feature at a time** — never try to implement multiple features in one session.
8. **Always git commit and push** — use `harness_heartbeat.py done` which auto-commits and pushes.
9. **Test end-to-end before marking passes=true** — unit tests are not sufficient.
10. **Never modify feature_list.json structure** — only change the `passes` field value.
11. **Fix existing bugs BEFORE implementing new features** — run init.sh and verify basic functionality first.
