# Internal Agents — Scheduled Jobs

> **Live registrations**: `registered-heartbeats.md` now contains the exact `scheduler_create` blocks for the 13 core heartbeats that are running in production.

This file defines the recurring internal improvement agents that run autonomously to keep MoneyTree healthy.

## Currently Scheduled Internal Agents

### 1. State Hygiene Reviewer — Hourly

**Schedule**: Every hour (aggressive as requested)

**Purpose**: Continuously keep the persistent state clean, consistent, and well-organized so the system does not slowly rot.

**Agent Definition**: `agents/templates/internal_improvement/State_Hygiene_Reviewer.md`

**Why hourly?**
- The user explicitly requested this frequency right at the start.
- Early in the project's life, state will change rapidly as we add schemas, agents, and decisions.
- Catching hygiene issues quickly prevents them from compounding.

**Example Scheduler Creation** using the new entrypoint:

```bash
# Recommended way (once scheduler supports calling external commands)
# python3 organizer/run_loop.py --mode run-agent --agent state-hygiene-reviewer
```

Or, if using Grok's `scheduler_create` for now (it will invoke a Grok session that then runs the script):

```python
scheduler_create(
    interval="1h",
    name="state-hygiene-hourly",
    prompt="""Run the following command in the MoneyTree project root:

python3 organizer/run_loop.py --mode run-agent --agent state-hygiene-reviewer

Then continue as the State Hygiene Reviewer using the output of that script as your starting context.
""",
    recurring=True,
    tags=["internal", "hygiene", "high-frequency"]
)
```

### 2. Bug Finder & Tracker — Recommended Frequency

**Suggested Schedule**: Every 4 hours (or every 6 hours during very early bootstrapping)

**Purpose**: Dedicated bug hunting across code, prompts, schemas, schedules, and documentation.

**Agent Definition**: `agents/templates/internal_improvement/Bug_Finder_Tracker.md`

**Why this frequency?**
- Bugs can be introduced at any time (new agent definitions, prompt changes, schema updates, etc.).
- 4–6 hours strikes a good balance between responsiveness and not wasting too many cycles on a mostly stable codebase early on.
- Can be increased to hourly later if we want extremely tight feedback.

**Example Scheduler Creation**:

```python
scheduler_create(
    interval="4h",
    name="bug-finder-tracker",
    prompt="""You are the Bug Finder & Tracker.

Read agents/templates/internal_improvement/Bug_Finder_Tracker.md and perform a full bug scan.

Your only job is to find, document, and help eliminate bugs in the MoneyTree system.

Maintain clean tracking of all discovered issues.
""",
    recurring=True,
    tags=["internal", "quality", "bugs"]
)
```

### 3. Code & Agent Optimizer

**Suggested Schedule**: Every 12–24 hours (daily during early phase)

**Purpose**: Continuously drive efficiency improvements across prompts, agent definitions, code, and system architecture. Focuses on token reduction, better structures, removal of waste, and long-term scalability.

**Agent Definition**: `agents/templates/internal_improvement/Code_Agent_Optimizer.md`

**Why this frequency?**
- Optimization work benefits from deeper, more thoughtful analysis rather than constant high-frequency runs.
- Daily or twice-daily is aggressive enough early on while the system is still small and changing quickly.
- Many wins here (especially prompt optimizations) deliver compounding returns on every future agent execution.

**Example Scheduler Creation**:

```python
scheduler_create(
    interval="12h",
    name="code-agent-optimizer",
    prompt="""You are the Code & Agent Optimizer.

Read agents/templates/internal_improvement/Code_Agent_Optimizer.md and perform a full optimization scan.

Your job is to make MoneyTree dramatically more efficient over time through better prompts, cleaner code, smarter structures, and removal of waste.

Prioritize high-leverage, compounding improvements.
""",
    recurring=True,
    tags=["internal", "optimization", "efficiency"]
)
```

### 4. Idea Synthesizer

**Suggested Schedule**: Every 12–24 hours (daily or twice daily)

**Purpose**: Act as a deliberate cross-pollination engine. It watches what multiple agents are currently working on and generates new, high-quality opportunities by intelligently connecting disparate threads ("Agent A is doing X, Agent B is doing Y — here's a powerful new idea Z that emerges from the combination").

**Agent Definition**: `agents/templates/internal_improvement/Idea_Synthesizer.md`

**Why this frequency?**
- Needs a meaningful amount of concurrent or recent agent activity to synthesize from.
- Daily or twice-daily tends to strike the right balance — enough new work to create interesting combinations without running when there's little new activity.
- This is one of the highest-leverage "emergence" mechanisms in the entire system.

**Example Scheduler Creation** (preferred method using the entrypoint):

```bash
python3 organizer/run_loop.py --mode run-agent --agent idea-synthesizer
```

Or via scheduler (transitional):

```python
scheduler_create(
    interval="12h",
    name="idea-synthesizer",
    prompt="""Run: python3 organizer/run_loop.py --mode run-agent --agent idea-synthesizer

Then act as the Idea Synthesizer using the generated context.
""",
    recurring=True,
    tags=["internal", "emergence", "idea-generation", "high-leverage"]
)
```

## Notes on Scheduling Philosophy

- These internal agents are deliberately scheduled at high frequency early on.
- The goal is to build strong "self-awareness" and self-correction muscles in the Money Tree before we start spawning external agents at scale.
- The Master Organizer is responsible for adjusting these frequencies over time based on the actual value they deliver vs. cost.

## Current Internal Agents (as of late May 2026)

**High Frequency (Operational Health)**
- State Hygiene Reviewer (hourly)
- Scheduler & Orchestration Health Monitor (every 4–6h)
- Bug Finder & Tracker (every 4–6h)

**Medium Frequency (Learning & Emergence)**
- Code & Agent Optimizer (every 12h)
- Idea Synthesizer (every 12h)
- Agent Performance & Lessons Learned Extractor (every 1–3 days)
- Knowledge & Memory Curator (every 1–2 days)
- Opportunity Portfolio Manager (daily or every 12h)

**Lower Frequency (Strategic & Alignment)**
- Constitution Compliance Auditor (weekly or bi-weekly)
- Escalation Quality Reviewer (weekly)
- Decision Quality Auditor (weekly or bi-weekly)

All agent definitions are in `agents/templates/internal_improvement/`.
