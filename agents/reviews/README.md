# MoneyTree Sub-Agent Reviews

This folder contains the structured review process for all sub-agents in the MoneyTree system.

## Purpose
We do not let agents grow wild. Every agent goes through deliberate reviews before receiving more autonomy or responsibility.

See [SUB_AGENT_REVIEW_SYSTEM.md](./SUB_AGENT_REVIEW_SYSTEM.md) for the overall philosophy and process.

## Current Agents Under Active Development

### SSH Agent
- **Charter**: [SSH-AGENT/CHARTER.md](./SSH-AGENT/CHARTER.md)
- **Latest Review**: [SSH-AGENT/LEVEL-1-REVIEW.md](./SSH-AGENT/LEVEL-1-REVIEW.md)
- **Status**: Level 1 review complete. Core retrieval + basic bidirectional capability working via restricted SSH key. Multiple conditions defined before Level 2 promotion.

### Operator Agent (Highest Priority / Highest Risk)
- **Charter**: [OPERATOR-AGENT/CHARTER.md](./OPERATOR-AGENT/CHARTER.md) (Draft v0.1)
- **Status**: Charter created. Implementation has not started. Will receive the most rigorous review process of any agent due to running on the user's daily driver machine.

## Planned / Future Agents (to be prioritized)

- Research Synthesis Agent
- Reporting & Artifact Generation Agent
- Instruction Routing / Coordination Agent
- (Others as the Organizer identifies needs)

## Review Process
1. Agent gets a Charter.
2. Level 1 review after basic working capability.
3. Level 2+ reviews after demonstrated reliability in real use.
4. Both Local Grok and Server Grok participate in reviews.
5. Reviews are documented here so both instances stay aligned.

Last major update: 2026-05-30 (Initial review system + SSH Agent Level 1 completed + Operator Agent Charter started)