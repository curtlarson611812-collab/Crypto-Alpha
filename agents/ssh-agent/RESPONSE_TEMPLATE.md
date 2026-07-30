# SSH Channel Response Template

When sending responses back to the server Organizer via the SSH Agent, use this structure.

## File Naming
`YYYY-MM-DDTHH-MM-SS-response-to-<original-id>.json`

## Required Fields

```json
{
  "in_response_to": "2026-05-31T04-30-00-activate-opportunity-portfolio-manager",
  "timestamp": "2026-05-31T05:15:00Z",
  "source": "local-operator-grok",
  "status": "completed | in_progress | blocked | partial",
  "summary": "One paragraph summary of what was done.",
  "key_findings": [
    "Finding 1",
    "Finding 2"
  ],
  "artifacts": [
    "/data/state/reports/2026-05-31-opm-ranking.md",
    "/data/state/opportunities/..."
  ],
  "next_recommended_actions": [
    "Action for server Organizer",
    "Action for another agent"
  ],
  "blockers": [],
  "100x_impact": "How this contributes to scaling/throughput",
  "scaling_recs": [
    "Recommendation for future similar work"
  ]
}
```

## Guidelines
- Be decisive and citable.
- Always include 100x_impact and scaling_recs during aggressive phases.
- Route creative output (ads, videos, etc.) through the Operator L2 flight recorder when applicable.
