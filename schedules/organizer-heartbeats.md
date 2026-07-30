# Master Organizer Heartbeats

> **Production registrations live in** `schedules/registered-heartbeats.md` (the Tactical and Strategic entries there are the ones actually scheduled with their final prompts).

These are the two primary brain loops that should run on a recurring basis.

They use the central entrypoint: `python3 organizer/run_loop.py`

---

## Tactical Heartbeat (Recommended: Every 4–6 hours)

**Purpose**: Frequent tactical execution. Reacts to recent work, advances active opportunities, runs due internal agents, and creates short-term follow-up work.

**Command**:
```bash
python3 organizer/run_loop.py --mode tactical-heartbeat
```

**Real scheduler_create registration**:

```python
scheduler_create(
    interval="4h",
    name="organizer-tactical-heartbeat",
    prompt="""You are the Master Organizer.

Execute this command in the project root:

python3 organizer/run_loop.py --mode tactical-heartbeat

Then fully act as the Master Organizer using the generated prompt and context. Follow the LOOP.md process.
""",
    recurring=True,
    tags=["organizer", "heartbeat", "tactical", "core"]
)
```

---

## Strategic Review (Recommended: Once per day)

**Purpose**: Deeper portfolio review, long-term direction, major re-prioritization, and running heavier internal agents (Decision Quality, Constitution Compliance, etc.).

**Command**:
```bash
python3 organizer/run_loop.py --mode strategic-review
```

**Real scheduler_create registration**:

```python
scheduler_create(
    interval="1d",
    name="organizer-strategic-review",
    prompt="""You are the Master Organizer.

Execute this command in the project root:

python3 organizer/run_loop.py --mode strategic-review

Then fully act as the Master Organizer using the generated prompt and context. Perform a deep strategic review per LOOP.md.
""",
    recurring=True,
    tags=["organizer", "heartbeat", "strategic", "core"]
)
```

---

## Notes

- These two heartbeats are the "main loops" of the system.
- The Tactical one should be the most frequent autonomous trigger.
- The Strategic one is where big picture decisions and heavy internal agents should run.
- Both should eventually have logic inside the Organizer to decide which other agents are due.
