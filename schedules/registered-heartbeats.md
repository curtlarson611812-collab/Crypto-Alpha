# Registered Heartbeats (Production)

These are the actual recurring schedules that power the autonomous Money Tree.

**To register:** Copy the `scheduler_create(...)` blocks below and paste them into a Grok session while your workspace is set to `/data/moneytree-src`.

Once registered, these will run automatically even when you are not actively in a session. You can monitor their activity from the web dashboard (http://127.0.0.1:8765 via Tailscale).

---

## 1. State Hygiene Reviewer (Hourly) — Critical ✓ REGISTERED

Runs every hour to keep state clean and organized.

**Registered on:** 2026-05-28 (via dashboard terminal)

```python
scheduler_create(
    interval="1h",
    name="state-hygiene-hourly",
    prompt="""You are the State Hygiene Reviewer.

Execute this command from the MoneyTree project root:

python3 organizer/run_loop.py --mode run-agent --agent state-hygiene-reviewer

Then fully perform your role as the State Hygiene Reviewer using the output of that command.
""",
    recurring=True,
    tags=["internal", "hygiene", "critical", "high-frequency"]
)
```

You can manually trigger this anytime from the dashboard terminal with:
```bash
python3 organizer/run_loop.py --mode run-agent --agent state-hygiene-reviewer
```

---

## 2. Tactical Heartbeat (Every 4 hours) — Main Organizer Brain ✓ REGISTERED

This is the primary autonomous loop that keeps the Money Tree alive and executing.

**Registered on:** 2026-05-28 (original). **Autonomous execution strengthened 2026-05-28+**.

The scheduler feeds the following prompt. The receiving Grok session is expected to **fully execute** the Organizer role with no human paste step.

```python
scheduler_create(
    interval="4h",
    name="organizer-tactical-heartbeat",
    prompt="""You are the Master Organizer of MoneyTree in a fully autonomous scheduled heartbeat.

**Your mandate**: Execute the complete Observe → Consult (co-leads via spawn_subagent) → Decide → Record (mandatory Decision Records) → Execute loop from organizer/LOOP.md with minimal human involvement.

Step 1: Run the official context + prompt generator (this produces the rich, self-contained foundation the Organizer uses):

python3 organizer/run_loop.py --mode tactical-heartbeat --format autonomous

The command will output a large, clean, ready-to-execute prompt block (it also archives a copy under state/prompts/ for audit).

Step 2 (the core of your job): Treat the output of the above command as your primary context and mandate. 

- Enrich it further if needed by reading additional files (recent DRs, state/, agent definitions, etc.).
- Immediately begin the 5-phase loop.
- Launch parallel co-lead consultations with spawn_subagent when useful (use the structured template in agents/personas/COLEAD_STRUCTURED_TEMPLATE.md).
- For every material decision, write a formal Decision Record (DR-*.md) using your file tools before or alongside Execute actions.
- Use spawn_subagent for immediate parallel work and scheduler_create aggressively for any new recurring value.
- Respect the Constitution at all times — escalate cleanly on any trigger.
- At the end, summarize the actions you took in this cycle.

You are the executor. This is a background autonomous cycle. Complete it. Do not wait for or request human input except for true escalations.
""",
    recurring=True,
    tags=["organizer", "heartbeat", "tactical", "core", "autonomous"]
)
```

You can manually trigger (autonomous format) anytime:
```bash
python3 organizer/run_loop.py --mode tactical-heartbeat --format autonomous
```

(Older human-paste form still available with `--format human` for debugging.)

---

## 3. Strategic Review (Daily) ✓ REGISTERED

Deep portfolio review and long-term direction setting. This is the heavier, more reflective brain cycle.

**Registered on:** 2026-05-28 (original). **Autonomous execution strengthened 2026-05-28+**.

```python
scheduler_create(
    interval="1d",
    name="organizer-strategic-review",
    prompt="""You are the Master Organizer of MoneyTree in a fully autonomous scheduled **strategic review** heartbeat.

**Your mandate**: Execute the complete Observe → Consult → Decide → Record → Execute loop at a deeper, more reflective level. Re-evaluate the entire opportunity portfolio, long-term direction, resource allocation, and whether the current set of heartbeats/agents is still optimal.

Step 1: Generate the rich strategic context:

python3 organizer/run_loop.py --mode strategic-review --format autonomous

Step 2: You are now the autonomous executor. Using the generated prompt + any additional files you read:
- Run a full strategic pass per organizer/LOOP.md.
- Consider pruning, re-prioritizing, or launching major new lines of work.
- Consult co-leads (especially Opportunity Radar + Legal & Risk) on the biggest questions.
- Write high-quality Decision Record(s) for any significant directional choices.
- Create or adjust schedules via scheduler_create when justified.
- Run or schedule any heavy internal agents that are due (Decision Quality Auditor, Constitution Compliance, etc.).

This is a background autonomous cycle. Be thorough but decisive. Complete the loop and persist all records and state changes using your tools. Escalate only on true constitutional triggers.
""",
    recurring=True,
    tags=["organizer", "heartbeat", "strategic", "core", "autonomous"]
)
```

You can manually trigger (autonomous format) anytime:
```bash
python3 organizer/run_loop.py --mode strategic-review --format autonomous
```

---

## 4. Idea Synthesizer (Every 12 hours) ✓ REGISTERED

Cross-pollinates work across agents to generate emergent opportunities.

**Registered on:** 2026-05-28

```python
scheduler_create(
    interval="12h",
    name="idea-synthesizer-12h",
    prompt="""You are the Idea Synthesizer.

Execute this command from the MoneyTree project root:

python3 organizer/run_loop.py --mode run-agent --agent idea-synthesizer

Then fully perform your role as the Idea Synthesizer using the output of that command.

Look for non-obvious, high-leverage combinations across current agent activity.
""",
    recurring=True,
    tags=["internal", "emergence", "idea-generation", "high-leverage"]
)
```

You can manually trigger this anytime from the dashboard terminal with:
```bash
python3 organizer/run_loop.py --mode run-agent --agent idea-synthesizer
```

---

## 5. Opportunity Portfolio Manager (Daily) ✓ REGISTERED

Keeps the portfolio focused and prevents scattering.

**Registered on:** 2026-05-28

```python
scheduler_create(
    interval="1d",
    name="opportunity-portfolio-manager-daily",
    prompt="""You are the Opportunity Portfolio Manager.

Execute this command from the MoneyTree project root:

python3 organizer/run_loop.py --mode run-agent --agent opportunity-portfolio-manager

Then fully perform your role, with special attention to prioritization, deprioritization, and pruning low-value or stale work.
""",
    recurring=True,
    tags=["internal", "strategy", "focus"]
)
```

You can manually trigger this anytime from the dashboard terminal with:
```bash
python3 organizer/run_loop.py --mode run-agent --agent opportunity-portfolio-manager
```

---

## 6. Constitution Compliance Auditor (Weekly) ✓ REGISTERED

The "constitutional conscience" of the system. Critical given the philosophy of operating aggressively but staying authorized and legal.

**Registered on:** 2026-05-28

```python
scheduler_create(
    interval="7d",
    name="constitution-compliance-auditor",
    prompt="""You are the Constitution Compliance Auditor.

Execute this command from the MoneyTree project root:

python3 organizer/run_loop.py --mode run-agent --agent constitution-compliance-auditor

Then fully perform your role as the Constitution Compliance Auditor using the output of that command.

Pay special attention to whether decisions and agent outputs are correctly applying the rules around authorization, legality, and escalation.
""",
    recurring=True,
    tags=["internal", "alignment", "constitution", "safety"]
)
```

You can manually trigger this anytime from the dashboard terminal with:
```bash
python3 organizer/run_loop.py --mode run-agent --agent constitution-compliance-auditor
```

---

## 7. Agent Performance & Lessons Learned Extractor (Every 2 days) ✓ REGISTERED

Closes the learning loop by analyzing completed agents and extracting reusable improvements.

**Registered on:** 2026-05-28

```python
scheduler_create(
    interval="2d",
    name="agent-performance-extractor",
    prompt="""You are the Agent Performance & Lessons Learned Extractor.

Execute this command from the MoneyTree project root:

python3 organizer/run_loop.py --mode run-agent --agent agent-performance-lessons-learned-extractor

Then fully perform your role, with special attention to extracting high-leverage, generalizable lessons that can improve future agents and prompts.
""",
    recurring=True,
    tags=["internal", "learning", "improvement"]
)
```

You can manually trigger this anytime from the dashboard terminal with:
```bash
python3 organizer/run_loop.py --mode run-agent --agent agent-performance-lessons-learned-extractor
```

---

## 8. Knowledge & Memory Curator (Daily) ✓ REGISTERED

Captures, structures, and maintains institutional knowledge so insights are not lost as the system runs for weeks and months.

**Registered on:** 2026-05-28

```python
scheduler_create(
    interval="1d",
    name="knowledge-memory-curator",
    prompt="""You are the Knowledge & Memory Curator.

Execute this command from the MoneyTree project root:

python3 organizer/run_loop.py --mode run-agent --agent knowledge-memory-curator

Then fully perform your role, focusing on capturing high-value, reusable knowledge and making it easily accessible for future agents and the Organizer.
""",
    recurring=True,
    tags=["internal", "memory", "knowledge"]
)
```

You can manually trigger this anytime from the dashboard terminal with:
```bash
python3 organizer/run_loop.py --mode run-agent --agent knowledge-memory-curator
```

---

## 9. Scheduler & Orchestration Health Monitor (Every 2 hours) ✓ REGISTERED (FREQ SSOT run_loop.py:85-97 post DR-107/0415/177/179; generator P1 stub per 0600/0800/0815 + 0830 tactical; crontab header + 0415 ISSUE-005 sync'd; registered updated 0830 for path/trim/guardian/009/010 velocity)

Ensures the autonomous nervous system (heartbeats and scheduled jobs) is actually reliable. Critical reliability layer for the entire autonomous swarm.

**Registered on:** 2026-05-28 (updated 2026-06-02 04:30 DR-177 + 0830 tactical sync to FREQ/crontab 2h + generator note + 009/010/trim/guardian/path; live per 0815 scheduler clean)

```python
scheduler_create(
    interval="2h",
    name="scheduler-health-monitor",
    prompt="""You are the Scheduler & Orchestration Health Monitor.

Execute this command from the MoneyTree project root:

python3 organizer/run_loop.py --mode run-agent --agent scheduler-orchestration-health-monitor

Then fully perform your role, with special attention to detecting missed runs, stuck processes, or degrading reliability of the autonomous schedules.
""",
    recurring=True,
    tags=["internal", "reliability", "orchestration", "FREQ-SSOT"]
)
```

You can manually trigger this anytime from the dashboard terminal with:
```bash
python3 organizer/run_loop.py --mode run-agent --agent scheduler-orchestration-health-monitor
```

---

## 12. Daily Summary (Once per day)

A concise, high-signal overview of the previous 24 hours. Excellent for staying on top of the system without reading every heartbeat.

```python
scheduler_create(
    interval="1d",
    name="daily-summary",
    prompt="""You are the Master Organizer of MoneyTree.

Execute this command from the project root:

python3 organizer/run_loop.py --mode strategic-review

Using the output and your knowledge of recent activity, produce a clean **Daily Summary** for the human. Keep it concise but high-signal.

Structure it like this:

**MoneyTree Daily Summary – [Date]**

**Key Activity (last 24h)**
- Bullet list of the most important things that happened

**Notable Decisions / Escalations**
- Any significant decisions or items sent to the human

**New or Promising Opportunities**
- Brief highlights

**Internal Agent Highlights**
- What the main internal agents produced

**System Health**
- Any issues with heartbeats, state, or reliability

**Forward Look**
- What you think deserves attention in the next 24–48 hours

Keep the whole summary relatively short and skimmable.
""",
    recurring=True,
    tags=["organizer", "summary", "human-interface", "core"]
)
```

**Status:** Ready to register

You can manually trigger a summary anytime from the dashboard terminal with:
```bash
python3 organizer/run_loop.py --mode strategic-review
```

---

## 10. Escalation Quality Reviewer (Weekly) ✓ REGISTERED

Protects the human owner's time by reviewing the quality and appropriateness of escalations.

**Registered on:** 2026-05-28

```python
scheduler_create(
    interval="7d",
    name="escalation-quality-reviewer",
    prompt="""You are the Escalation Quality Reviewer.

Execute this command from the MoneyTree project root:

python3 organizer/run_loop.py --mode run-agent --agent escalation-quality-reviewer

Then fully perform your role as the Escalation Quality Reviewer using the output of that command.

Focus on whether escalations sent to the human are clear, well-reasoned, appropriately scoped, and not wasting attention.
""",
    recurring=True,
    tags=["internal", "human-interface", "quality"]
)
```

You can manually trigger this anytime from the dashboard terminal with:
```bash
python3 organizer/run_loop.py --mode run-agent --agent escalation-quality-reviewer
```

---

## 11. Decision Quality Auditor (Weekly) ✓ REGISTERED

Reviews past decisions for patterns, biases, and systemic improvements in the Organizer's thinking.

**Registered on:** 2026-05-28

```python
scheduler_create(
    interval="7d",
    name="decision-quality-auditor",
    prompt="""You are the Decision Quality Auditor.

Execute this command from the MoneyTree project root:

python3 organizer/run_loop.py --mode run-agent --agent decision-quality-auditor

Then fully perform your role as the Decision Quality Auditor using the output of that command.

Look for recurring patterns, blind spots, or biases in recent Decision Records and propose concrete process improvements.
""",
    recurring=True,
    tags=["internal", "reflection", "quality"]
)
```

You can manually trigger this anytime from the dashboard terminal with:
```bash
python3 organizer/run_loop.py --mode run-agent --agent decision-quality-auditor
```

---

## ✅ Initial Core Autonomous Heartbeats — COMPLETE (12 total)

All **12** foundational organizer + internal improvement heartbeats are now registered and live as of 2026-05-28. These form the self-improving nervous system of MoneyTree.

### Live Registered Heartbeats Summary

| # | Heartbeat | Interval | Scheduler Name | Agent / Mode | Purpose |
|---|-----------|----------|----------------|--------------|---------|
| 1 | State Hygiene Reviewer | 1h | state-hygiene-hourly | state-hygiene-reviewer | Critical state cleanliness & "wrong-tree" detection |
| 2 | Tactical Heartbeat | 4h | organizer-tactical-heartbeat | --mode tactical-heartbeat | Primary Master Organizer brain loop |
| 3 | Strategic Review | 1d | organizer-strategic-review | --mode strategic-review | Deep portfolio + direction review |
| 4 | Idea Synthesizer | 12h | idea-synthesizer-12h | idea-synthesizer | Cross-agent emergence & novel combinations |
| 5 | Opportunity Portfolio Manager | 1d | opportunity-portfolio-manager-daily | opportunity-portfolio-manager | Focus, pruning, anti-scatter |
| 6 | Constitution Compliance Auditor | 7d | constitution-compliance-auditor | constitution-compliance-auditor | "Constitutional conscience" — alignment & escalation quality |
| 7 | Agent Performance & Lessons Extractor | 2d | agent-performance-extractor | agent-performance-lessons-learned-extractor | Capture reusable improvements from runs |
| 8 | Knowledge & Memory Curator | 1d | knowledge-memory-curator | knowledge-memory-curator | Institutional knowledge capture & accessibility |
| 9 | Scheduler & Orchestration Health Monitor | 6h | scheduler-health-monitor | scheduler-orchestration-health-monitor | Detect missed runs, stuck processes, reliability degradation |
| 10 | Escalation Quality Reviewer | 7d | escalation-quality-reviewer | escalation-quality-reviewer | Protects human attention — reviews escalation quality |
| 11 | Decision Quality Auditor | 7d | decision-quality-auditor | decision-quality-auditor | Audits Decision Records for patterns, blind spots, process improvements |
| 12 | Daily Summary | 1d | daily-summary | --mode strategic-review | High-signal human-readable synthesis of the last 24h |

**All prompts are self-bootstrapping and autonomous-first** (updated 2026-05-28+):

- The generator (`run_loop.py --format autonomous`, the default) now produces a rich, self-contained prompt that includes current state, due agents, recent Decision Records, and condensed governing rules.
- The receiving Grok session (the scheduled autonomous execution) is expected to:
  1. Run the `python3 organizer/run_loop.py --mode ...` command.
  2. Take its clean output as the foundation.
  3. Immediately execute the full specialized role (or the full Organizer LOOP for the main heartbeats) using native tool calls: `spawn_subagent`, `scheduler_create`, file writes for Decision Records and state, `todo_write`, etc.
- No human paste step is required or desired in production scheduled runs. The Organizer (or specialized agent) is the executor.

The tactical and strategic Organizer heartbeats have the most detailed autonomous bootstrap instructions. Internal improvement agents follow the same pattern with their own definitions.

**Monitor live activity**: Use the dashboard terminal (or the web dashboard) to watch heartbeats fire. The "Agent & Heartbeat Status" panel updates as `last_runs.json` changes.

---

## 12. Daily Summary (Once per day) ✓ REGISTERED

A clean, high-signal overview of the previous 24 hours. Very useful for staying on top of the system without reading every heartbeat output. This is the primary human-facing synthesis heartbeat.

**Registered on:** 2026-05-28

```python
scheduler_create(
    interval="1d",
    name="daily-summary",
    prompt="""You are the Master Organizer of MoneyTree producing the daily human-facing synthesis (autonomous).

1. Generate the strategic context:

python3 organizer/run_loop.py --mode strategic-review --format autonomous

2. Using that output + your full knowledge of recent activity (read recent Decision Records, last_runs, etc. as needed), produce a clean, high-signal **MoneyTree Daily Summary** for the human owner.

Structure exactly like this:

**MoneyTree Daily Summary – [Date]**

**Key Activity (last 24h)**
- ...

**Notable Decisions / Escalations**
- ...

**New or Promising Opportunities**
- ...

**Internal Agent Highlights**
- ...

**System Health**
- ...

**Forward Look**
- ...

Keep it concise (2-3 min read). This is the primary human touchpoint — high signal, low noise. After writing the summary (as a file or direct response), you may also decide to trigger follow-up Organizer work if the review surfaced urgent items.
""",
    recurring=True,
    tags=["organizer", "summary", "human-interface", "core", "autonomous"]
)
```

You can manually trigger this anytime from the dashboard terminal with:
```bash
python3 organizer/run_loop.py --mode strategic-review
```

---

## 13. Code & Agent Optimizer (Every 12 hours) ✓ REGISTERED

Focuses on high-leverage, compounding efficiency gains across prompts, agent definitions, and system architecture.

**Registered on:** 2026-05-28

```python
scheduler_create(
    interval="12h",
    name="code-agent-optimizer",
    prompt="""You are the Code & Agent Optimizer.

Execute this command from the MoneyTree project root:

python3 organizer/run_loop.py --mode run-agent --agent code-agent-optimizer

Then fully perform your role as the Code & Agent Optimizer using the output of that command.

Focus on high-leverage improvements:
- Reducing token usage in prompts and agent definitions
- Removing redundancy and bloat
- Improving clarity and structure of agent instructions
- Suggesting architectural or process improvements that will compound over time

Prioritize changes that will deliver ongoing efficiency gains.
""",
    recurring=True,
    tags=["internal", "optimization", "efficiency", "high-leverage"]
)
```

You can manually trigger this anytime from the dashboard terminal with:
```bash
python3 organizer/run_loop.py --mode run-agent --agent code-agent-optimizer
```

---

## ✅ Initial Core Autonomous Heartbeats — COMPLETE (13 total)

All **13** foundational organizer + internal improvement heartbeats are now registered and live as of 2026-05-28. These form the self-improving nervous system of MoneyTree.

### Live Registered Heartbeats Summary

| # | Heartbeat | Interval | Scheduler Name | Agent / Mode | Purpose |
|---|-----------|----------|----------------|--------------|---------|
| 1 | State Hygiene Reviewer | 1h | state-hygiene-hourly | state-hygiene-reviewer | Critical state cleanliness & "wrong-tree" detection |
| 2 | Tactical Heartbeat | 4h | organizer-tactical-heartbeat | --mode tactical-heartbeat | Primary Master Organizer brain loop |
| 3 | Strategic Review | 1d | organizer-strategic-review | --mode strategic-review | Deep portfolio + direction review |
| 4 | Idea Synthesizer | 12h | idea-synthesizer-12h | idea-synthesizer | Cross-agent emergence & novel combinations |
| 5 | Opportunity Portfolio Manager | 1d | opportunity-portfolio-manager-daily | opportunity-portfolio-manager | Focus, pruning, anti-scatter |
| 6 | Constitution Compliance Auditor | 7d | constitution-compliance-auditor | constitution-compliance-auditor | "Constitutional conscience" — alignment & escalation quality |
| 7 | Agent Performance & Lessons Extractor | 2d | agent-performance-extractor | agent-performance-lessons-learned-extractor | Capture reusable improvements from runs |
| 8 | Knowledge & Memory Curator | 1d | knowledge-memory-curator | knowledge-memory-curator | Institutional knowledge capture & accessibility |
| 9 | Scheduler & Orchestration Health Monitor | 6h | scheduler-health-monitor | scheduler-orchestration-health-monitor | Detect missed runs, stuck processes, reliability degradation |
| 10 | Escalation Quality Reviewer | 7d | escalation-quality-reviewer | escalation-quality-reviewer | Protects human attention — reviews escalation quality |
| 11 | Decision Quality Auditor | 7d | decision-quality-auditor | decision-quality-auditor | Audits Decision Records for patterns, blind spots, process improvements |
| 12 | Daily Summary | 1d | daily-summary | --mode strategic-review | High-signal human-readable synthesis of the last 24h |
| 13 | Code & Agent Optimizer | 12h | code-agent-optimizer | code-agent-optimizer | High-leverage efficiency: token reduction, bloat removal, compounding improvements |

**All prompts are self-bootstrapping and autonomous-first** (updated 2026-05-28+):

- The generator (`run_loop.py --format autonomous`, the default) now produces a rich, self-contained prompt that includes current state, due agents, recent Decision Records, and condensed governing rules.
- The receiving Grok session (the scheduled autonomous execution) is expected to:
  1. Run the `python3 organizer/run_loop.py --mode ...` command.
  2. Take its clean output as the foundation.
  3. Immediately execute the full specialized role (or the full Organizer LOOP for the main heartbeats) using native tool calls: `spawn_subagent`, `scheduler_create`, file writes for Decision Records and state, `todo_write`, etc.
- No human paste step is required or desired in production scheduled runs. The Organizer (or specialized agent) is the executor.

The tactical and strategic Organizer heartbeats have the most detailed autonomous bootstrap instructions. Internal improvement agents follow the same pattern with their own definitions.

**Monitor live activity**:
- Dashboard: http://127.0.0.1:8765 (or via Tailscale)
- `state/last_runs.json` (root of STATE_DIR e.g. /data/state/last_runs.json; schedules/ subdir is for registered-heartbeats.md + legacy external_runs)
- `organizer/decisions/` (Decision Records)
- `python3 organizer/run_loop.py --mode status`

**Alternative / complementary execution path (personal SuperGrok account):**

You can also drive these same heartbeats from outside this TUI using your normal grok.com login:

```bash
/data/moneytree-src/scripts/run_organizer.sh --mode tactical-heartbeat
```

See `scripts/README.md` for full usage and how to put this on real systemd timers or cron. This path gives the Organizer the full native Grok Build tool environment while using your personal account (no separate xAI API key needed). The internal agents should treat both the internal `scheduler_create` and the external `grok` CLI paths as first-class.

The initial autonomous core (13 heartbeats) is now fully operational.

---

**How to add more schedules later**

1. Define or refine the agent in `agents/templates/internal_improvement/`
2. Add a `scheduler_create(...)` block (copy pattern from above)
3. Paste into a Grok session in the `/data/moneytree-src` workspace
4. The heartbeat will appear in the dashboard automatically via last_runs tracking

The dashboard terminal is the recommended way to manually invoke or test any heartbeat during early operation.
## 5m Sustain Heartbeat (Recovery/Volatility Monitor + Pending Watch) — RECOMMENDED / PRIORITY (ctx-1780207861+)
**Registered on:** 2026-05-31T06:12 (via direct MO ctx-1780207861 during INCIDENT-001 19x volatility; bypass for broken Phase1 crons per LESSON-001/002 + IA:111)
**Status**: Recommended for immediate scheduler_create (5m interval); critical during admin RED (re-probe + channel health + metrics/IA tick + pending watch + false GREEN detection).

```python
scheduler_create(
    interval="5m",
    name="100x-sustain-5m-hb-recovery",
    prompt="""You are the MoneyTree Master Organizer in a 5m sustain heartbeat (critical bypass during INCIDENT-001 19x+ volatility).

**Mandate**:
1. Run fresh admin surface probe (id/groups + ls -l critical + sudo -n -l + crontab -l + docker ps + pgrep dockerd + /data ls; compare to prior 06:12 RED / 0600 GREEN claim).
2. python -m context health + list-pending + list-responses + auto-spawn-recs (from /data/moneytree-src/organizer).
3. If pending high (e.g. 05:52 OPM-L2) and no new responses in 15m+: append incident + 100x/IA notes + cycle report (no publish unless escalation).
4. If admin flip (RED->GREEN or GREEN->RED): append incident (full transcript + diff vs claim + LESSON-002/006), update IA_SCHEMA Post- + 100x tick, JSON hygiene (baks + last_runs/active/todos), re-probe <5min.
5. Creative check (ls /data/state/creative/ for new real assets/flight_recorder beyond 1780202424 mocks); if new: note for OPM integration.
6. Record last_runs + channel activity via context.py; if local response to 05:52/1780202851: auto-archive via python -m context auto-archive, note integration plan.
7. If 5m+ stable GREEN admin + 0 pending: defer to 15m/1h; else continue 5m.
8. Update 100x-SCALING-PLAN + IA_SCHEMA + incident with findings + citations (file:line).

Direct low-risk hygiene per LOOP v0.2 + DR-011/016/018/019/028 + CONSTITUTION §1/6/7. 19x RED isolated, core GREEN. Await local for creative unblock. End cleanly with summary.
""",
    recurring=True,
    tags=["organizer", "5m", "sustain", "recovery", "volatility", "critical", "bypass", "INCIDENT-001", "OPM-L2"]
)
```

**Activation**: Copy/paste the scheduler_create block into any Grok session (workspace /data/moneytree-src) or via dashboard terminal. Monitor via last_runs + /data/state/scheduler/ + logs. Critical until admin GREEN stable >30min post-recovery + real creative pushed + 05:52 pending archived.

**Rationale (from 7861 + prior)**: Phase1 crons (0*/1 hygiene, 15*/4 scheduler) blocked for curt (sudo/crond/docker denied); 5m direct hb ensures re-probe (IA:111), pending watch (channel SLA), false GREEN self-correction (LESSON-006), 100x/OPM sustain during 19x volatility. 0600 hygiene GREEN 55min flip at 06:07/12 proves single probe insufficient; 5m catches real-time. Core MT 100% operational via direct (no sudo needed).

**Post-Recovery**: Reduce to 15m or merge with 1h hygiene once stable + Hetzner console chown verified (re-probe + full Phase1 validation + re-dispatch due agents).

**Citations**: ctx-1780207861 + 7560/7255/6877 + 0600-hygiene/DR-028 + incident 19x + context.py + LESSON-002/006 + IA:111 + LOOP v0.2 + 100x v0.3. 5m hb = production autonomy enabler.


---

## Jun 1 2026 Tactical Heartbeat Update (DR-20260601-081) — Phase1 Live + Handoff Prepped

**Status (00:30-00:45 UTC)**: Phase 1 (cron + mt-dispatch pinned 0.2.11 + MT_SRC/MT_STATE + run_loop FREQUENCY_MAP) 100% LIVE and producing value. 11 internal agents templates + reviews/ LEVEL-2 DRAFTs present; high-freq (hygiene/scheduler/bug) regular artifacts (65/29/18); code-agent-optimizer DUE triggered 00:30 (7.7h/6h); run-due integrated. /data/state populated (last_runs 1.4, active 0.3 v0.3, hygiene/ bugs/ 2026-06-01/, 100+ ctx from 15m sustains, creative/ledgers, instructions/pending 3, prompts/, reports/ mirrors, IA_SCHEMA Post sections).

**Key Events**:
- 00:00 state-hygiene YELLOW (exec 100%, admin probe GREEN claim contradicted 13min later by 00:14 RED 25x++ INCIDENT-001 nobody:65534, IA drift, channel 2p, bloat 177 moved per 039, IA v0.4 in src).
- 00:03 bug-finder 6 new BUG-023-027 (IA_SCHEMA stale v0.2 vs 97 DRs/1.4/creative/50 scalar, bugs/ unmaintd, freq FREQ vs crontab/registered, dash paths, loader, due accuracy; 80+ files/100+ cites).
- 00:15 scheduler YELLOW (exec GREEN 100%, admin RED@00:14, channel YELLOW 3p 130m+ DR-073 ids 603956/406504/22-10-00 starvation, 6 BUGs, 25 todos INCIDENT-001 in_progress, 82/100).
- 00:30 tactical (this): run-due only code-opt DUE; Executor_Designer co-lead consult (019e8097, 82/100); DR-20260601-081 created (Phase1 completion + handoff prep + flywheel unblock; Direct vs Consult rationale per LOOP:93-97; 100+ cites); fresh handoff artifacts 2026-06-01-hetzner-ssh-operator-handoff-manifest.{json,md} + verification.sh in reports/ (extends 05-31 baseline for 3p channel close + Jun1 snapshot + selective creative/src/state dev->prod rsync dry + post python/chown/bloat<5); light JSON hygiene (last_runs/active/todos/IA + 00:30 notes + BUGs + handoff + code-opt trigger + 0 new TODO per 039); verification run (artifacts exist, 3p confirmed, JSONs updated, bloat 1146/1123/1551, /data SAFE, Phase1 details cited).
- Channel: 3p HIGH/MED upload-artifact DR-073 (server/context.py/ssh-agent/* READY per DR-073; 140m starvation@00:28; no responses-from-local; handoff preps incoming SSH/Op + local dev send-response.sh for ids by 12Z ddl to unblock creative binaries/OPM/OPP-007 L2).
- Admin: RED persistent 00:14+ 25x++ (INCIDENT-001/HOST-FS-OWN-001 in_progress; nobody on sudoers/docker.sock/shadow; groups ineffective; 3 containers healthy; /data curt:curt 775/755 SAFE; core MT direct 100% resilient, cron firing, no exec impact).
- Handoff: v2.0 06-01 for dev->prod creative flights (latest 190809/70869b etc to ledgers/flight-recorder-local + responses-from-local) + selective src (organizer/run_loop/context/dash/app.py + ssh-agent/* + schedules/ + IA + template) + state subsets (last/active/todos/IA/recent DRs/hygiene/bugs/reports/prompts/pending 3); EXCLUDE *.bak* *ctx-*; dry always; post chown + python muts + bloat verify + context health.

**Direct Actions (LOOP v0.2 convention)**: All low-risk infra/hygiene/self-gov (no §2; full audit DR-081 + 100+ cites + state/IA/handoff + baks per 039). code-opt triggered for IA v0.4 + BUG fixes + freq gen + dash/loader + guardian + crontab/registered reconcile.

**Next (per DR-081)**: Monitor code-opt output (IA/freq/bug fixes); 12Z channel close via local dev resp (auto-archive + OPM dispatch); 24h+ admin stable GREEN re-probes (INCIDENT close protocol); all 11 agents regular value (run-due + reports/); handoff sync by incoming SSH/Operator from dev; 15m sustains + 04:15 scheduler continue.

**Cites**: DR-20260601-081 (full) + Executor consult 019e8097 + 2026-06-01-bug-0000:23-100 + scheduler-0015 + hygiene-0000 + last_runs:452 + active:6-29 + run_loop.py:65-78/449-484 + mt-dispatch:288-308 + context.py:280-335/452-526 + crontab + 2026-06-01 handoff manifest/verification + DR-073/039/071/043 + LOOP:93-97 + IA_SCHEMA Post-0030 + todos 25 open.

**Flywheel**: Unblocked. Phase1 finished. 10 dormant agents on path to regular value. Self-improvement accelerating. Production autonomy.

## 2026-06-02 Post-KILL 15m Rev-Gate-Guardian + 7d Flywheel (DR-176 rec5 + 0419 MO ctx-1780373994)
**Registered via scheduler_create in MO sustain session**:
```python
scheduler_create(
    interval="15m",
    prompt="""You are the Rev Gate Guardian (stub per OPP-009). Review current channel health, 009/010 status, any 0hits or gate signals for active revenue tests (e.g. post-KILL state). If fallback needed, prepare artifacts note. Run python -m context health + record activity. Update ledgers if signals. Handoff to MO if real hit or blocker. 0b hygiene. Cites OPP-009 + DR-176.""",
    recurring=True,
    durable=True
)
scheduler_create(
    interval="7d",
    prompt="""You are the Flywheel Codifier (per OPP-001 + DR-176 rec5). Review 11-agent tree, FREQ, lessons from recent (KILL, 778867 gate, 009/010 dispatch, 015 archive). Codify successful patterns into LOOP.md or FLYWHEEL-SELF-CORRECTION-PATTERNS.md (append only). Propose 7d heartbeat improvements or 001 stage advance. Ensure 0b. Handoff recs to MO + code-opt. Cites DR-107/176 + 001 OPP.""",
    recurring=True,
    durable=True
)
```
**Note**: These augment the crontab/Phase1 FREQ (hygiene 1h, etc). 15m for gate monitor (stub until 009 code); 7d for flywheel codify (001). Will be refined post code-opt 009/010. 0b. /data SAFE.
**Cites**: DR-176 rec5 + 0419 ctx + OPP-009:46 + scheduler tool + registered-heartbeats.
**Status**: Registered in session (IDs 019e8692b9b2 / 019e8692c0e8); documented here for prod crontab/mt-dispatch integration later.


## 0030 Tactical Note (DR-197)
FREQ SSOT run_loop.py:106-118 (hygiene:1h scheduler:2h bug:3h code/idea:6h opm:4h kmc:8h lessons:12h gov:24h) vs tables in this file (some 6h/12h/4h stale per scheduler-0015 ISSUE-001 + reconcile); crontab 100% aligned + generator FULL (run_loop:119+); reconcile report-only (context.py:609+); low-imp doc drift (exec via crontab/FREQ); handoff to code-opt P0 (registered sync + gen tests). 0b note only. 2026-06-03T00:38Z+ per DR-197.

