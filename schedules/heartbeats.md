# MoneyTree Heartbeats & Core Recurring Agents

> **Live source of truth**: See `schedules/registered-heartbeats.md` for the exact `scheduler_create(...)` blocks of all currently registered production heartbeats (currently the full initial set of 13).

This file is historical / design reference. The concrete registered prompts and scheduler names live in `registered-heartbeats.md`.

All scheduled work should ultimately call the central entrypoint:

```bash
python3 organizer/run_loop.py --mode <something>
```

**Tip**: On Hetzner prod (post DR-008): run `scheduler_create` in sessions with workspace at `/data/moneytree-src` (code) + state at `/data/state`. Legacy dev worktrees may still use `/data/Projects/MoneyTree`.

## Tier 1 — High Frequency (Operational Health)

### State Hygiene Reviewer (Hourly)

**Command**:
```bash
python3 organizer/run_loop.py --mode run-agent --agent state-hygiene-reviewer
```

**Ready-to-paste registration** (run this in a Grok session in the MoneyTree workspace):
```python
scheduler_create(
    interval="1h",
    name="state-hygiene-hourly",
    prompt="""Execute the following command from the MoneyTree project root:

python3 organizer/run_loop.py --mode run-agent --agent state-hygiene-reviewer

Then fully perform your role as the State Hygiene Reviewer using the output of that command.
""",
    recurring=True,
    tags=["internal", "hygiene", "critical", "high-frequency"]
)
```

### Scheduler & Orchestration Health Monitor (Every 4–6 hours)

**Command**:
```bash
python3 organizer/run_loop.py --mode run-agent --agent scheduler-orchestration-health-monitor
```

**Real scheduler_create registration**:
```python
scheduler_create(
    interval="4h",
    name="scheduler-health-4h",
    prompt="""Run:
python3 organizer/run_loop.py --mode run-agent --agent scheduler-orchestration-health-monitor

Then act as the Scheduler & Orchestration Health Monitor.
""",
    recurring=True,
    tags=["internal", "reliability", "orchestration"]
)
```

### Bug Finder & Tracker (Every 4–6 hours)

**Command**:
```bash
python3 organizer/run_loop.py --mode run-agent --agent bug-finder-tracker
```

**Real scheduler_create registration**:
```python
scheduler_create(
    interval="4h",
    name="bug-finder-4h",
    prompt="""Run:
python3 organizer/run_loop.py --mode run-agent --agent bug-finder-tracker

Then fully execute as the Bug Finder & Tracker.
""",
    recurring=True,
    tags=["internal", "quality", "bugs"]
)
```

### Idea Synthesizer (Every 12 hours) — Recommended early addition

**Command**:
```bash
python3 organizer/run_loop.py --mode run-agent --agent idea-synthesizer
```

**Real scheduler_create registration**:
```python
scheduler_create(
    interval="12h",
    name="idea-synthesizer-12h",
    prompt="""Run this command:
python3 organizer/run_loop.py --mode run-agent --agent idea-synthesizer

Then act as the Idea Synthesizer and generate high-quality cross-pollinated opportunities.
""",
    recurring=True,
    tags=["internal", "emergence", "idea-generation", "high-leverage"]
)
```

## Tier 2 — Medium Frequency (Intelligence & Emergence)

### Code & Agent Optimizer (Every 12 hours)

**Command**:
```bash
python3 organizer/run_loop.py --mode run-agent --agent code-agent-optimizer
```

### Idea Synthesizer (Every 12 hours)

**Command**:
```bash
python3 organizer/run_loop.py --mode run-agent --agent idea-synthesizer
```

### Agent Performance & Lessons Learned Extractor (Daily)

**Command**:
```bash
python3 organizer/run_loop.py --mode run-agent --agent agent-performance-lessons-learned-extractor
```

### Knowledge & Memory Curator (Daily)

**Command**:
```bash
python3 organizer/run_loop.py --mode run-agent --agent knowledge-memory-curator
```

### Opportunity Portfolio Manager (Daily)

**Command**:
```bash
python3 organizer/run_loop.py --mode run-agent --agent opportunity-portfolio-manager
```

## Tier 3 — Strategic / Alignment (Weekly)

- Constitution Compliance Auditor
- Escalation Quality Reviewer
- Decision Quality Auditor

These are lower frequency but extremely high value.

## Master Organizer Heartbeats

We should also have two master-level heartbeats that run the full LOOP:

- **Tactical Heartbeat** — every 4–6 hours (`--mode tactical-heartbeat`)
- **Strategic Review** — once per day (`--mode strategic-review`)

These are the "brain" heartbeats that can decide to run other agents or create new work.

## Next Steps

1. Register the highest priority ones first (State Hygiene + Idea Synthesizer + Tactical Heartbeat).
2. Once the `run_loop.py` is stable, begin migrating all internal agents to be invoked through it.
3. Add last-run tracking + due logic inside `run_loop.py` so we can eventually have a single `--mode run-due` that intelligently decides what should fire.
