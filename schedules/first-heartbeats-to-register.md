# First Heartbeats to Register (Copy-Paste Ready) — Historical

> **All of the initial 13 are now registered.** The authoritative list with the exact prompts that were used is in `schedules/registered-heartbeats.md`.

This file preserves the early planning copy-paste versions.

These are the highest-priority recurring schedules to get the Money Tree running autonomously.

Run these `scheduler_create` calls in a Grok session while the workspace is set to the canonical code root (`/data/moneytree-src` on Hetzner prod post-DR-008; legacy `/data/Projects/MoneyTree` in dev).

---

## 1. State Hygiene Reviewer (Hourly) — Critical

```python
scheduler_create(
    interval="1h",
    name="state-hygiene-hourly",
    prompt="""You are the State Hygiene Reviewer.

Execute this command from the MoneyTree project root:

python3 organizer/run_loop.py --mode run-agent --agent state-hygiene-reviewer

Then fully perform your role as the State Hygiene Reviewer using the output.
""",
    recurring=True,
    tags=["internal", "hygiene", "critical", "high-frequency"]
)
```

---

## 2. Tactical Heartbeat (Every 4 hours) — The Main Brain Loop

```python
scheduler_create(
    interval="4h",
    name="organizer-tactical-heartbeat",
    prompt="""You are the Master Organizer of MoneyTree.

Execute this command from the project root:

python3 organizer/run_loop.py --mode tactical-heartbeat

Then fully run the Master Organizer loop (see `organizer/LOOP.md`) using the generated prompt and context.
""",
    recurring=True,
    tags=["organizer", "heartbeat", "tactical", "core"]
)
```

---

## 3. (Optional but recommended) Strategic Review (Daily)

```python
scheduler_create(
    interval="1d",
    name="organizer-strategic-review",
    prompt="""You are the Master Organizer of MoneyTree.

Execute this command from the project root:

python3 organizer/run_loop.py --mode strategic-review

Then perform a deep strategic review per `organizer/LOOP.md`.
""",
    recurring=True,
    tags=["organizer", "heartbeat", "strategic", "core"]
)
```

---

After registering these, the system will start becoming autonomous. You can monitor progress via the web dashboard at `http://127.0.0.1:8765` (accessed via Tailscale/SSH tunnel).
