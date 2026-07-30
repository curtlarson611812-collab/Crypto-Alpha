# publish_instruction.py — Usage Guide

This tool lets the Organizer (or you manually via the grok CLI) quickly publish well-formed instructions into the SSH channel pending queue.

## Location
`/data/moneytree-src/organizer/tools/publish_instruction.py`

## Basic Usage

```bash
python3 /data/moneytree-src/organizer/tools/publish_instruction.py \
    --id "2026-05-31T05-00-00-task-name" \
    --priority high \
    --action research \
    --target "specific-topic-or-system" \
    --details "Detailed description of what needs to be done..." \
    --deadline "2026-06-02T12:00:00Z" \
    --context "Any extra context or references"
```

## Recommended Fields for High-Throughput Phases

- `id`: Always use timestamp + short descriptive slug (e.g., 2026-05-31T05-00-00-operator-creative-brief-006)
- `priority`: low | medium | high | critical
- `action`: research | synthesize | execute | escalate | audit | create | etc.
- `target`: Clear, specific target (e.g., "AI-Notion templates", "TikTok kitchen gadgets vertical", "100x-scaling-architecture")
- `details`: As rich as possible — include references to existing DRs, reports, or briefs.
- `deadline`: Always include when possible.
- `context`: Link to relevant 100x_impact, scaling_recs, or previous work.

## Examples

### High-Priority Creative Brief (Operator L2)
```bash
python3 .../publish_instruction.py \
    --id "2026-05-31T05-10-00-operator-creative-brief-006" \
    --priority high \
    --action "creative-execution" \
    --target "AI-Notion templates pack" \
    --details "Produce full creative assets (ads, videos, landing page spiffs) for the AI-Notion opportunity per OPM brief 006. Use Operator L2 flight recorder for all actions. Route final assets and flight recorder back via SSH response channel." \
    --deadline "2026-06-01T18:00:00Z" \
    --context "See OPM full-throttle report + DR-20260531-XXX. Part of 100x near-term revenue push."
```

### Internal Agent Activation / Escalation
```bash
python3 .../publish_instruction.py \
    --id "2026-05-31T05-15-00-escalate-bug-finder" \
    --priority high \
    --action "escalation-to-level-2" \
    --target "bug-finder-tracker" \
    --details "Prepare Level 2 proposal for Bug Finder. Define formal bug schema + registry. Enable it to open/track issues and auto-notify relevant agents with logging." \
    --deadline "2026-06-02" \
    --context "Strong performance in post-sync wave (DR-010). Ready for expanded authority per First-Wave plan."
```

## Best Practices During High-Throughput Periods

- Use very specific, actionable `target` and `details`.
- Always include `100x_impact` and `scaling_recs` in the details or context when relevant.
- After publishing, the Organizer should surface the new instruction in the next context build (via the SSH channel block).
- Prefer many smaller, well-scoped instructions over a few giant ones during aggressive phases.

## Integration with Organizer

The Organizer should, at the start of every cycle:
1. Call `channel_health_summary.py` (or equivalent) to get a compact view of pending + recent responses.
2. Explicitly consider any new high-priority instructions from the channel in its Observe/Decide phase.
3. After acting, publish responses back using the same tooling (or direct file writes + the local send-response flow).

This turns the SSH channel into a true first-class coordination mechanism between ServerGROK and LocalGROK / Operator.
