# Organizer Heartbeat Schedules

These are the recurring schedules that wake up the Master Organizer so it can run its autonomous loop.

## Recommended Initial Pattern

### Tactical Heartbeat (every 4–6 hours)
- Purpose: React to new signals, completed work, and short-term opportunities.
- Action: Run the full 5-phase loop from `organizer/LOOP.md` with a tactical focus.

### Strategic Review (once per day)
- Purpose: Look at longer-term portfolio of opportunities, agent performance, capital allocation, and whether the tree is growing in the right directions.
- Action: Run the full loop with a more strategic / portfolio lens. More co-lead consultations expected.

## How to Create These

The Master Organizer should create these schedules itself using `scheduler_create` once the basic scaffolding for scheduled Organizer runs exists.

Until then, these are manual or documented intentions.

## Example Scheduler Payload (Conceptual)

```python
scheduler_create(
    interval="4h",
    prompt="""You are the MoneyTree Master Organizer.
    
    This is your Tactical Heartbeat.
    
    1. Read organizer/LOOP.md
    2. Run the full Observe → Consult → Decide → Record → Execute cycle with a tactical bias.
    3. Be aggressive with new schedules when justified.
    4. Only escalate when the Constitution requires it.
    """,
    recurring=True
)
```

The exact mechanism for "waking up as the Organizer" will be refined during implementation.
