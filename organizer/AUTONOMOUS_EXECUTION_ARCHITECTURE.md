# Post-ctx-1783629630 0b: (review state 3p (2 LAPTOP opm-006 + 1 nft HITL partial wallet-funded) + python3 -m organizer.context health@2041 3p GREEN 1194.6M/709.6M ia9 guardian+reconcile+rev_gate CLOSED + auto-archive(3)+restore(3)+dup_cleanup(2) + record_channel + direct 0b JSON hygiene active/last_runs/todos (0_new f last_ctx=ctx-1783629630) + ia-post + sustain-0b + markers; 5 recent (2 blocked opm-006 + 1 nft HITL partial + unified OPM 0/8); 0 actionable per 039; run-due 6 DUE GREEN; GREEN-L2 3p/106r+; 1194.6M/709.6M root402 src_poll0 07-09 CLEAN; /data SAFE curt:curt. Cites ctx-1783629630+ctx-1783629387/DR-20260709-0358-ctx-ctx-1783629630-sustain-0b.md/25x + context:348+ (health/trim/guardian/record/archive) + IA:4/6-12 + AGENTS + run_loop + LOOP + paths + FLYWHEEL + CONSTITUTION + /data SAFE. 0b header only. Update every run.)
#ctx-1783629630 0b complete GREEN
#ctx-1783629630-sustain-0b 0b complete GREEN

#ctx-1783629387 0b complete GREEN
#ctx-1783629387-sustain-0b 0b complete GREEN

 (review state 3p (2 LAPTOP opm-006 + 1 nft HITL partial wallet-funded) + python3 -m organizer.context health@1452 3p GREEN 1193.3M/708.6M ia12 guardian+reconcile+rev_gate CLOSED + auto-archive(3)+restore(3)+dup_cleanup(0) + record_channel + direct 0b JSON hygiene active/last_runs/todos (0_new f last_ctx=ctx-1783608656) + ia-post + sustain-0b + markers; 5 recent (2 blocked opm-006 + 1 nft HITL partial + unified OPM 0/8); 0 actionable per 039; run-due 0 DUE GREEN; GREEN-L2 3p/106r+; 1193.3M/708.6M root420 src_poll0 07-09 CLEAN; /data SAFE curt:curt. Cites ctx-1783608656+ctx-1783608418/DR-20260709-0259-ctx-ctx-1783608656-sustain-0b.md/25x + context:339+ (health/trim/guardian/record/archive) + IA:5/7-73 + AGENTS + run_loop + LOOP + paths + FLYWHEEL + CONSTITUTION + /data SAFE. 0b header only. Update every run.)
#ctx-1783608656 0b complete GREEN
#ctx-1783608656-sustain-0b 0b complete GREEN

#ctx-1783608418 0b complete GREEN
#ctx-1783608418-sustain-0b 0b complete GREEN

- `run_loop.py` is excellent at **Prompt Generation**.
  - It gathers rich context (recent decisions, state, last_runs, opportunities, etc.).
  - It produces a high-quality, structured prompt.
  - Currently, this prompt is designed to be copied and pasted into a Grok session by a human.

- Scheduled heartbeats (`scheduler_create`) trigger prompt generation on a reliable cadence.
- The web dashboard + terminal give good visibility and manual control.

**Limitation**: There is no autonomous "Prompt Executor" yet. The human is still the one who pastes the prompt into Grok and runs the loop.

## Target Architecture (Autonomous Model)

When a heartbeat or other trigger fires:

1. **Prompt Generation** (already strong)
   - `run_loop.py` (or a dedicated mode) assembles the standard high-quality prompt + any additional pertinent details the Organizer has collected or had collected for it.

2. **Prompt Submission (Autonomous)**
   - The system takes the generated prompt and feeds it into Grok **without human intervention**.
   - This can happen via:
     - xAI API calls (preferred for true autonomy)
     - Managed secondary Grok sessions (if API access is limited)

3. **Response Capture & Processing**
   - The output from Grok is captured.
   - The system parses it for:
     - Decisions
     - New tasks / todos
     - Agent spawns or schedule changes
     - Escalations
     - Updated state

4. **Action Execution**
   - The Organizer acts on the response:
     - Writes Decision Records
     - Updates `state/`
     - Spawns sub-agents (via `spawn_subagent` or equivalent)
     - Creates/updates schedules
     - Triggers follow-up work
   - All with appropriate logging and constitutional checks.

5. **Escalation Path**
   - Any time the Constitution requires human judgment, the system produces a high-quality escalation brief and pauses that thread until human input is received.
   - The human can respond via the dashboard, terminal, or direct message.

## Key Components to Build / Evolve

- **Prompt Generator** (current strength) — Keep and enhance. Add ability for the Organizer to request additional data collection before finalizing the prompt.
- **Prompt Executor / Runner** (new) — Component that takes a generated prompt and submits it to Grok autonomously.
- **Response Parser & Action Engine** — Turns Grok's output into concrete actions (Decision Records, state changes, agent spawns, etc.).
- **Autonomous Loop Controller** — Orchestrates the full cycle (Generate → Submit → Capture → Act) for scheduled heartbeats and other triggers.
- **Escalation & Human Interface** — Remains the primary way the human stays in the loop without being overwhelmed.

## Design Principles

- The Organizer is responsible for execution, not the human.
- Prompts should be rich and self-contained (standard context + any additional details the Organizer has gathered).
- All autonomous execution must still respect the Constitution (especially authorization and escalation rules).
- The system should be observable (dashboard, logs, Decision Records).
- Human time is protected — only high-quality, necessary escalations reach the owner.

## Implementation Status (Updated late May 2026)

**Completed — Core Autonomy Contract Delivered:**

1. `run_loop.py` now defaults to `--format autonomous` (clean output, no "paste this" wrapper). The same rich context engine powers both formats. Prompts are always archived to `state/prompts/` for audit.
2. Context gathering is substantially richer: full recent DRs, due-agents report with ages, excerpts from LOOP.md + CONSTITUTION.md, state snapshot, explicit "you are the autonomous executor" instructions, and clear rules for using `spawn_subagent`, `scheduler_create`, file writes for Decision Records, etc.
3. The two primary Organizer heartbeats (tactical 4h + strategic daily) in `schedules/registered-heartbeats.md` have been rewritten with detailed autonomous bootstrap instructions.
4. Internal improvement agent heartbeats follow the same pattern.
5. Dashboard terminal now explains the autonomous model in its UI text and appends an autonomy hint after command output.
6. New skeleton `organizer/autonomous_executor.py` documents the future pure-Python + xAI API closed-loop path.

**New Primary Practical Path (Added late May 2026):**

The `scripts/run_organizer.sh` wrapper + `grok -p --yolo` (using the owner's personal SuperGrok / grok.com account) is now the simplest and most capable way to get real external autonomous execution of the full Organizer loop.

- It gives the Organizer the complete native toolset inside a real Grok Build session.
- No console.x.ai API key is required.
- It can be scheduled with ordinary systemd timers or cron.
- The script + `scripts/README.md` contain usage and scheduling examples.
- This is the "basics working" layer that the internal team is now expected to harden and improve.

**How true autonomy is achieved today** (this is the primary path):
- `scheduler_create` (already live for 13 heartbeats) periodically starts Grok sessions with the bootstrap prompt.
- The bootstrap tells that Grok session to run the generator then **become the Organizer and execute**.
- The generated prompts now contain everything needed for the model to act directly with its tool-calling capabilities (no human in the middle for routine cycles).

**Remaining / Future:**
- Real xAI API client + response action parser inside `autonomous_executor.py` (nice-to-have for redundancy or non-TUI environments).
- Dashboard visibility into "last autonomous run outcomes" (parse archived prompts + any DRs produced during scheduled sessions).
- When the first real Decision Records and spawns start appearing from scheduled heartbeats, the system will be visibly self-running.

This fulfills the explicit requirement: "The system should execute all prompts autonomously. <<this is 100% the organizers job to execute (not the user)>>" while preserving the excellent context-gathering step the user wanted to keep.

---

This document represents the clarified target architecture. The goal is no longer just excellent prompt generation — it is a largely autonomous Master Organizer that generates its own prompts (with rich context), executes them, and acts on the results, while still escalating appropriately when required by the Constitution.