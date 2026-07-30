# MoneyTree Organizer Runner (External / Personal Account)

This directory contains the basic, practical mechanism for running the Master Organizer autonomously using your **personal SuperGrok account** (via the `grok` CLI) instead of (or in addition to) the internal `scheduler_create` heartbeats.

## Why This Exists

- The `grok -p --yolo` headless mode gives the Organizer full native tool access (`spawn_subagent`, `scheduler_create`, file tools, todo lists, etc.) while authenticating with your normal grok.com login.
- No `XAI_API_KEY` from console.x.ai is required.
- This is currently one of the most reliable ways to get real autonomous execution of the full Observe → Consult → Decide → Record → Execute loop.
- The internal improvement agents are expected to harden, monitor, and evolve this runner over time.

## Basic Usage

```bash
# Tactical heartbeat (most common)
./scripts/run_organizer.sh --mode tactical-heartbeat

# Deep strategic review
./scripts/run_organizer.sh --mode strategic-review

# Run a specific internal agent
./scripts/run_organizer.sh --mode run-agent --agent idea-synthesizer
./scripts/run_organizer.sh --mode run-agent --agent code-agent-optimizer
```

The script will:
1. Call `run_loop.py --format autonomous` inside a fresh grok session.
2. Hand the rich generated prompt + execution mandate to the Organizer/agent.
3. Let it run to completion using its tools.
4. Log everything to `logs/organizer-runs/`.

## Scheduling (External Autonomy)

Once the basics are working, you can schedule this from the outside using normal Unix tools. This gives you reliable heartbeats driven by your personal account.

### Recommended: systemd timer (Linux)

Create two files (example names):

**`/etc/systemd/system/moneytree-tactical.service`**
```ini
[Unit]
Description=MoneyTree Tactical Organizer Heartbeat
After=network-online.target

[Service]
Type=oneshot
User=curtlarson
WorkingDirectory=/data/moneytree-src
ExecStart=/home/curt/bin/mt-dispatch --mode tactical-heartbeat   # Preferred on Hetzner prod (post DR-004/008); legacy script supports MT_SRC=/data/moneytree-src MT_STATE=/data/state
StandardOutput=append:/home/curt/logs/moneytree/systemd-tactical.log
StandardError=append:/home/curt/logs/moneytree/systemd-tactical.log

# Optional: limit damage if something goes wrong
# ProtectSystem=strict
# ReadWritePaths=/data/moneytree-src:/data/state
```

**`/etc/systemd/system/moneytree-tactical.timer`**
```ini
[Unit]
Description=Run MoneyTree Tactical Heartbeat every 4 hours

[Timer]
OnBootSec=10min
OnUnitActiveSec=4h
RandomizedDelaySec=15min
Persistent=true

[Install]
WantedBy=timers.target
```

Enable it:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now moneytree-tactical.timer
sudo systemctl list-timers --all | grep moneytree
```

You can create similar units for `strategic-review` (daily) and any high-value internal agents.

### Simple cron alternative

```cron
# Tactical every 4 hours (at :05 past the hour)
# Preferred on current Hetzner (post DR-004 dispatcher fix + DR-008 source):
5 */4 * * * /home/curt/bin/mt-dispatch --mode tactical-heartbeat >> /home/curt/logs/moneytree/cron.log 2>&1
15 */4 * * * /home/curt/bin/mt-dispatch --mode run-agent --agent scheduler-orchestration-health-monitor >> /home/curt/logs/moneytree/cron.log 2>&1

# Legacy (update paths or use MT_* env if using run_organizer.sh directly):
# 5 */4 * * * /data/moneytree-src/scripts/run_organizer.sh --mode tactical-heartbeat >> /home/curt/logs/moneytree/cron.log 2>&1
```

## Safety & Guardrails

- The script runs with `--yolo` (full auto-approval of tool calls). This is necessary for unattended autonomy.
- The Master Organizer is still strictly bound by `CONSTITUTION.md`. It **must** escalate (and stop) on any trigger.
- You can add extra `--deny` rules later if you want to further restrict the runner (see `grok -p --help`).
- All runs are logged. The internal agents (especially Scheduler & Orchestration Health Monitor and Constitution Compliance Auditor) should regularly review the logs in `logs/organizer-runs/`.

## What "Basics Working" Means

Right now this script + your ability to run it on a schedule (systemd or cron) = the foundation for external autonomous execution of the Organizer using your personal account.

Everything else (better logging, result parsing, automatic re-scheduling of missed runs, health checks, self-improvement of this runner itself, dashboard integration, etc.) is explicitly handed off to the internal team.

## Handoff to Internal Agents

After you get the first few successful runs, the following agents should be tasked with making this production-grade:

- **Scheduler & Orchestration Health Monitor** — detect missed runs, stuck processes, log volume, etc.
- **Code & Agent Optimizer** — reduce noise in the wrapper, improve prompting, add useful flags.
- **State Hygiene Reviewer** — keep `logs/organizer-runs/` from growing forever.
- **Decision Quality Auditor** + **Constitution Compliance Auditor** — review decisions and escalations that came from external runs.
- **Idea Synthesizer** — look for emergent improvements across many external runs.

See `state/todos/` (or create items there) for the current work queue the internal team should be pulling from.

## Future Directions (for the agents to consider)

- Parse the JSON output from `grok -p` and write structured run records.
- Support named sessions (`-s moneytree-tactical`) for better continuity.
- Add a lightweight "did anything important happen?" summary that gets emailed or posted to the dashboard.
- Make the runner itself observable from the MoneyTree dashboard.
- Explore using `grok agent stdio` or other modes for even tighter integration.

---

This is the "get the basics working" layer. The internal team now has a real, schedulable target to improve.