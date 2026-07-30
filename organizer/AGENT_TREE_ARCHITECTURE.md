# Post-ctx-1783629630 0b: (review state 3p (2 LAPTOP opm-006 + 1 nft HITL partial wallet-funded) + python3 -m organizer.context health@2041 3p GREEN 1194.6M/709.6M ia9 guardian+reconcile+rev_gate CLOSED + auto-archive(3)+restore(3)+dup_cleanup(2) + record_channel + direct 0b JSON hygiene active/last_runs/todos (0_new f last_ctx=ctx-1783629630) + ia-post + sustain-0b + markers; 5 recent (2 blocked opm-006 + 1 nft HITL partial + unified OPM 0/8); 0 actionable per 039; run-due 6 DUE GREEN; GREEN-L2 3p/106r+; 1194.6M/709.6M root402 src_poll0 07-09 CLEAN; /data SAFE curt:curt. Cites ctx-1783629630+ctx-1783629387/DR-20260709-0358-ctx-ctx-1783629630-sustain-0b.md/25x + context:348+ (health/trim/guardian/record/archive) + IA:4/6-12 + AGENTS + run_loop + LOOP + paths + FLYWHEEL + CONSTITUTION + /data SAFE. 0b header only. Update every run.)
#ctx-1783629630 0b complete GREEN
#ctx-1783629630-sustain-0b 0b complete GREEN

#ctx-1783629387 0b complete GREEN
#ctx-1783629387-sustain-0b 0b complete GREEN

This document defines the full interaction model for the MoneyTree multi-agent system. It is the "Tree of Thoughts" for the project: how the Master Organizer reasons, spawns, receives results, and acts across a hierarchy of agents, with all important state surviving across sessions via files.

## Core Principles

1. **Master Organizer as Root** — Persistent strategic intelligence. It never "goes away"; it wakes via heartbeats (internal scheduler_create or external `scripts/run_organizer.sh` via personal grok CLI). All long-term memory and authority lives here.

2. **Hybrid Memory**:
   - **Files** (`state/`, `organizer/decisions/`, `logs/`, agent reports, todos, last_runs.json, etc.): Source of truth for facts, history, recommendations, and cross-session continuity.
   - **Session Context**: High-quality reasoning, synthesis, and temporary working memory during one activation. Rich context (including recent reports) is injected at the start of every Organizer or agent session via `run_loop.py`.

3. **Structured Outputs Required** — Co-leads and most specialist agents must return structured results (markdown templates or JSON). Free-form prose is only for human-facing summaries (e.g., Daily Summary).

4. **Mandatory Decision Records** — Every significant choice by the Organizer or a high-impact agent produces a formal DR-*.md. This is non-negotiable for auditability and learning.

5. **Aggressive but Authorized Scheduling** — The Organizer's superpower is creating recurring work. New heartbeats and agents are spawned liberally when justified by research and within the Constitution.

6. **Upstream Data Flow is Explicit** — Children (co-leads or sub-agents) produce artifacts that parents (especially the Organizer) are required to consume in their Observe phase. Reports do not "disappear"; they trigger action.

7. **Absolute Prohibitions (Non-Negotiable Hard Rules)** — Regardless of potential profitability or human direction, the following are strictly forbidden across the entire agent tree:
   - Any involvement with pornography or adult sexual content.
   - Any form of child exploitation, child sexual abuse material, or content involving minors in exploitative or sexual contexts.

These rules take precedence over all other goals, including the broad mandate to pursue any legal income-generating activity. All agents and co-leads must treat these as hard red lines.

## The Agent Tree (Hierarchy)

```
Master Organizer (Root / Level 0)
├── Persistent identity across all sessions via state/ + scheduled heartbeats
├── Runs the 5-phase loop (Observe → Consult → Decide → Record → Execute)
├── Spawns:
│
├── Level 1: Co-Leads (Temporary Consultation Layer — Parallel "Thoughts")
│   ├── Opportunity Radar (aggressive/creative)
│   ├── Legal & Risk Analyst (conservative/research-driven)
│   └── Executor Designer (pragmatic/planning)
│   └── Usage: Short-lived `spawn_subagent` calls for specific questions.
│       Output: Structured template (Summary, Insights, Recommendations, Risks, Confidence, Sources).
│       Lifetime: One consultation. Results synthesized in the same session.
│       Data handoff: Directly into parent's context for Decide phase.
│
├── Level 2: Specialist / Execution Agents (Persistent or Scheduled Sub-Agents)
│   ├── Internal Improvement Agents (self-governance layer)
│   │   ├── State_Hygiene_Reviewer (hourly) — produces state/hygiene/*.md + last.json
│   │   ├── Scheduler_Orchestration_Health_Monitor
│   │   ├── Code_Agent_Optimizer
│   │   ├── Idea_Synthesizer
│   │   ├── Opportunity_Portfolio_Manager
│   │   ├── Constitution_Compliance_Auditor
│   │   ├── Decision_Quality_Auditor
│   │   ├── Escalation_Quality_Reviewer
│   │   ├── Agent_Performance_Lessons_Learned_Extractor
│   │   ├── Knowledge_Memory_Curator
│   │   └── Bug_Finder_Tracker
│   │   └── Activation: Scheduled via wrapper or internal heartbeats.
│   │       Output: Structured reports (to state/hygiene/ or dedicated subdirs), updates to todos, last_runs.json, external_runs.json, code/state changes.
│   │       Data handoff: Files + explicit "reports" section injected into Organizer context.
│   │
│   ├── External Opportunity / Execution Agents (money-making layer)
│   │   ├── Broad_Opportunity_Scout
│   │   ├── Regulatory_Arbitrage_Scout
│   │   └── Future: Capital Allocator, Market Operator, Technical Executor, etc.
│   │   └── Output: Structured opportunities (state/opportunities/*.json + narrative .md), raw signals, execution results.
│   │
│   └── Ad-hoc Sub-Agents (one-off deep work)
│       └── Spawned by Organizer or Level 2 agents with a full embedded plan in the spawn prompt.
│           Output: Task-specific artifacts (code, research, DRs, new schedules).
│
└── Human (Special Escalation "Leaf" / Override)
    └── Only reached via explicit constitutional triggers. Produces high-quality briefs; never routine.
```

### Spawning Rules ("Who Spans Who")

- **Only the Master Organizer** (or its direct delegates in a single session) spawns Co-Leads for consultation.
- The Organizer and Level 2 agents can spawn ad-hoc sub-agents or new scheduled heartbeats via `spawn_subagent` and `scheduler_create`.
- Internal improvement agents generally do **not** spawn other improvement agents (to avoid uncontrolled proliferation); they recommend via reports/todos that the Organizer acts on.
- External opportunity agents may spawn narrow execution sub-agents when given a clear plan by the Organizer.
- All spawns for anything material should be recorded (directly or via a DR).

### Activation Triggers (How the Tree "Wakes Up")

1. **Scheduled Heartbeats** (primary autonomy mechanism):
   - Internal: `scheduler_create` (TUI runtime).
   - External: `scripts/run_organizer.sh --mode ...` via personal SuperGrok account (cron, systemd timers, or manual).
   - Both paths ultimately call `run_loop.py --format autonomous` (or `--mode run-agent`), which injects rich context (including recent reports) and hands control to the target persona.

2. **Direct Invocation** (human or another agent): `grok -p "..."` or the wrapper for testing/debugging.

3. **Event-Driven** (future): New opportunities, major state changes, or explicit "wake" todos can cause an immediate Organizer activation.

## Data Flow — Upstream Handoff and Actioning

### 1. Structured Consultation (Co-Leads → Organizer)
- Organizer spawns 1–3 co-leads in parallel with focused prompts + the COLEAD_STRUCTURED_TEMPLATE.
- Co-leads return structured output.
- Organizer receives results in the same session, synthesizes, then moves to Decide.

### 2. Agent Execution Reports (Level 2 → Organizer / Parent)
- Every scheduled or ad-hoc agent run produces:
  - A primary report (markdown, often in `state/hygiene/` or agent-specific dir).
  - Machine-readable sidecars (`last.json`, updates to `last_runs.json`, `external_runs.json`).
  - Side effects (file changes, new todos, new schedules, code edits, opportunity records).
- **Critical**: These reports are **not** just logs. They are first-class inputs.
  - `run_loop.py` automatically includes the latest reports in the context of every Organizer activation (see `load_recent_agent_reports`).
  - The Organizer's autonomous instructions explicitly require it to review reports, act on recommendations, write DRs, and decide on resubmission for errored runs.

### 3. Cross-Session Tasks (Todos)
- `todo_write` creates durable, owned tasks visible to any future session.
- The Organizer and agents are expected to pull open/high-priority todos into Observe.
- Todos created by hygiene or other agents become "due work" for the Organizer or the responsible specialist.

### 4. Permanent Audit Trail
- Decision Records (`organizer/decisions/DR-*.md`) for every material choice.
- Prompt archives (`state/prompts/`) for every autonomous activation.
- Logs (`logs/organizer-runs/`, agent-specific logs).
- State evolution (opportunities, registry, hygiene reviews, etc.).

### 5. Error / Transient Failure Handling & Resubmission
- Wrapper and internal runners produce clear error markers (non-zero exit, attention files, log notes for 503s, quoting issues, etc.).
- The Organizer (in its next activation) sees these via context + reports.
- Explicit decision required: immediate resubmit (call the wrapper/scheduler again for that agent), wait for normal cadence, or escalate/create todo.
- High-value agents on clearly transient failures should be biased toward quick resubmission.

### 6. Compaction & Summarization (Preventing Context Explosion)
- Knowledge & Memory Curator periodically summarizes old reports, prompts, and DRs.
- Hygiene Reviewer flags bloat (e.g., duplicate prompts, root pollution).
- The Organizer can decide to compact or archive when token costs or discoverability degrade.

## How the Organizer Acts on Upstream Data (The "Act" Part of the Loop)

In every activation the Organizer must:
1. **Observe** — Run due checks, read recent DRs, read the latest 3+ agent reports (hygiene + others), scan open todos, review error/attention markers, examine state/ (opportunities, external_runs, etc.).
2. **Synthesize** — Identify the highest-leverage 1–5 items (new opportunities, hygiene recommendations, stalled agents, error patterns, portfolio drift).
3. **Consult** (when needed) — Spawn co-leads in parallel on the biggest questions.
4. **Decide** — For each high-leverage item:
   - Implement directly (edits, new schedules, todo updates) + DR.
   - Spawn immediate sub-agent(s) with full plan embedded in the prompt.
   - Schedule new recurring work.
   - Request more research.
   - Resubmit a failed agent now.
   - Escalate (only on constitutional triggers).
5. **Record** — Write DR(s) for significant choices. Update reports/last.json with "actions taken" pointers.
6. **Execute** — Use tools (`spawn_subagent`, `scheduler_create`, file writes, `todo_write`) to make the decisions real. Leave clear artifacts for future sessions.

## Evolution & Governance

- New personas or agent types are added only after a Decision Record by the Organizer (or via a dedicated "Agent Registry" process).
- The Constitution applies to all levels. Any agent or co-lead that appears to conflict with it must escalate.
- The three bootstrap internal agents (Hygiene, Scheduler Health, Code Optimizer) plus the Organizer itself are responsible for keeping this architecture healthy and evolving it.

## Current Implementation Status (May 2026)

- Core loop + co-lead pattern: Defined and partially enforced in prompts.
- Report consumption: Recently added to `run_loop.py` context + Organizer instructions (post 3/3 hygiene experiment).
- External execution path (personal grok CLI wrapper): Working and producing real reports.
- Error/resubmit signaling: Basic markers added; full policy and automation still maturing.
- Full standardized agent output schema + `state/index.json`: Not yet implemented (high-priority for internal team).

See the seeded todo `state/todos/2026-05-28-reports-trigger-organizer-loop.md` and related items for the concrete next work.

---

This document takes precedence for all questions of spawning, hierarchy, and data flow. Update it (with a Decision Record) when the tree evolves. All agent definitions and bootstrap prompts must reference it.