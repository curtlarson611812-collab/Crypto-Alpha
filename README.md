# MoneyTree

**The AI Agent Money Tree**

An autonomous, opportunistic, massively parallel AI agent orchestration system designed to generate wealth through any lawful means that arise.

## Core Philosophy

- **Authorization First**: "Very little that is not authorized."
- **Escalate on Risk**: Any legal, regulatory, high-risk, or ambiguous activity must be referred to the human owner before action.
- **Master Organizer + Full Agent Tree**: The system is a hierarchical "Tree of Thoughts." The Master Organizer (root) consults co-leads in parallel, spawns and schedules Level 2 specialist agents (internal improvement + external opportunity), and is required to consume their structured reports and act on them (including resubmission decisions for errors). Full hierarchy, spawning rules, and upstream data flow are defined in `organizer/AGENT_TREE_ARCHITECTURE.md`.
- **Extreme Parallelism**: Use todo lists, persistent state, and scheduled + on-demand sub-agents to run many lines of effort concurrently.
- **Opportunistic Breadth**: No fixed domain. Crypto, trading, services, arbitrage, content, businesses, information, whatever legitimately appears.

## Project Principles (from Constitution)

1. Default to inaction on anything not clearly authorized.
2. Mandatory escalation for legality, high risk, or novelty.
3. Full auditability of decisions, spawns, and schedules.
4. SpeedBitCrackV3 and all prior unrelated projects are strictly off-limits.
5. Long-term compounding and discipline over short-term excitement.

## Architecture Overview

```
Human Owner
     │
     ▼
Master Organizer  (this system / persistent identity)
     │
     ├── Consults Co-Lead Grok(s) for planning, research, risk analysis, creativity
     │
     ├── Decision:
     │     ├── Spawn sub-agent(s) now (via spawn_subagent)
     │     ├── Schedule recurring/future work (via scheduler_create + cron)
     │     ├── Deepen research
     │     ├── Escalate to human (with clear brief + recommendation)
     │     └── Or do nothing
     │
     └── Maintains:
           • Global todo lists & opportunity queue
           • Agent registry & lineage tracking
           • Opportunity database
           • Financial ledgers
           • Schedules
           • Full decision logs
```

## Current State

Freshly initialized (May 2026). Clean slate after separation from all previous projects.

**Activation**: The Master Organizer / Orchestrator can be activated at any time. See `organizer/ACTIVATE_MASTER_ORGANIZER.md` for the canonical GO prompt (works in a fresh Grok session or here). The system is explicitly designed to ingest ongoing human conversation about markets, opportunities, insights, and authorizations as primary fuel for the tree — see `organizer/HUMAN_INPUT_FEED.md`.

## Directory Structure (Target)

```
/data/moneytree-src/ (code; see /data/state/ for persistent) 
├── README.md
├── CONSTITUTION.md
├── GROK.md                  # Guidance for Grok sessions working in this workspace
├── organizer/
│   ├── MASTER_ORGANIZER.md  # Core prompt + decision loop for the Organizer
│   └── decisions/           # Logged major decisions
├── agents/
│   ├── personas/            # Co-lead and specialist agent definitions
│   └── templates/           # Reusable prompt scaffolds
├── schedules/               # Definitions and history of scheduled tasks
├── state/
│   ├── todos/               # Persistent todo lists (machine + human readable)
│   ├── opportunities/       # Evaluated and pending opportunities
│   ├── ledgers/             # Money, capital, P&L tracking
│   └── registry/            # Active & historical agents
├── tools/                   # Custom extensions, MCP configs, helper scripts
├── logs/                    # Structured execution logs
└── opportunities/           # Raw intake / discovered ideas
```

## How to Operate

1. Start Grok sessions with workspace pointing at code `/data/moneytree-src` + state `/data/state` (Hetzner prod post DR-008); legacy dev: `/data/Projects/MoneyTree` (canonical /data/moneytree-src/ + /data/state/ per DR-008/024 + 2026-06-01 state-hygiene-reviewer-0100.md; State Hygiene Reviewer detects strays)
2. First action in a new session: Read `README.md`, `CONSTITUTION.md`, `organizer/MASTER_ORGANIZER.md`, and `organizer/LOOP.md`
3. The Master Organizer (you, when in this workspace) is responsible for constitutional enforcement.

### Running the Organizer (including scheduled heartbeats)

Use the entrypoint:

```bash
python3 organizer/run_loop.py --mode tactical-heartbeat
# or
python3 organizer/run_loop.py --mode strategic-review
# or run a specific internal agent
python3 organizer/run_loop.py --mode run-agent --agent state-hygiene-reviewer
# Quick terminal status
python3 organizer/run_loop.py --mode status
```

**Web Dashboard** (recommended for visibility):

The dashboard is intentionally designed to be **secure by default**.

### Secure Access with Tailscale (Recommended)

Since Tailscale is already installed on this machine:

1. Make sure Tailscale is connected on the MoneyTree machine:
   ```bash
   sudo tailscale up
   ```

2. Start the dashboard bound to localhost only (never opens to the network):
   ```bash
   ./dashboard/run_dashboard.sh
   ```

3. Access it securely from any of your other Tailscale devices using one of these methods:

   **Best option — `tailscale serve`** (clean HTTPS over Tailscale):
   ```bash
   # On the MoneyTree machine, while the dashboard is running on 127.0.0.1:8765
   tailscale serve --bg 8765
   ```
   Then visit `http://moneytree-machine:8765` (or the Tailscale IP) from any device on your Tailnet.

   **Alternative — SSH local port forward** (very secure):
   ```bash
   ssh -L 8765:127.0.0.1:8765 curtlarson@your-moneytree-tailscale-name
   ```
   Then open http://localhost:8765 in your browser.

This approach means the dashboard has **zero attack surface** from the public internet.

Full secure setup instructions (including `tailscale serve`) are in `dashboard/README.md`.

**Do not** expose the dashboard directly to the internet.

## Next Milestones

- [x] Solidify Master Organizer loop and co-lead consultation patterns (`organizer/LOOP.md`)
- [x] First 3 core Co-Lead Personas (Opportunity Radar, Legal & Risk Analyst, Executor Designer)
- [x] Full early Internal System Improvement agent suite (10 agents)
- [x] Minimal scheduling harness + first Organizer Heartbeat entrypoint (`organizer/run_loop.py`)
- [x] Initial state schemas (opportunities, schedules, registry, knowledge overview)
- [x] First real recurring schedule registrations using the entrypoint (see schedules/heartbeats.md + organizer-heartbeats.md)
- [x] "Due agents" logic added to run_loop.py + LOOP.md
- [x] First external-facing agent templates started (agents/templates/external/)
- [x] Core autonomous heartbeats registered — full initial set of **13** live (see `schedules/registered-heartbeats.md` for exact `scheduler_create` blocks and table):
  - State Hygiene Reviewer (hourly)
  - Tactical Heartbeat (4h) + Strategic Review (daily) — the two Organizer brain loops
  - Idea Synthesizer (12h), Opportunity Portfolio Manager (daily), Knowledge & Memory Curator (daily)
  - Scheduler & Orchestration Health Monitor (6h)
  - Constitution Compliance Auditor (weekly), Escalation Quality Reviewer (weekly), Decision Quality Auditor (weekly)
  - Agent Performance Lessons Extractor (2d)
  - Daily Summary (daily) — high-signal human-facing synthesis heartbeat using strategic-review
  - Code & Agent Optimizer (12h) — high-leverage efficiency & token reduction focus
- [ ] Improve dashboard visibility of scheduled heartbeats (last run times, next expected, recent outputs, reliability indicators)
- [ ] Register next wave (Code & Agent Optimizer, external opportunity scouts)
- [ ] Actively monitor + iterate on the first autonomous runs via dashboard terminal and Decision Records
- [x] Basic interaction & visualization layer (CLI `status` + FastAPI web dashboard with terminal pane for safe Organizer commands)
- [ ] Profit tracking and reporting foundation

This is a long-horizon project. Discipline and clean decision hygiene are more important than speed in the early phases.

---
**MoneyTree — Grow the tree. Follow the rules.**
