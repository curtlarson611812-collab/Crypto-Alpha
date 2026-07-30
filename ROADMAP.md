# MoneyTree Roadmap & Sync Document (2026-05-30)

**Current Phase**: Hybrid Distributed System — Server Organizer + Local Operator, coordinated via SSH Agent.

**Primary Goal Right Now**: Get all sub-agents past "defined" and into actually executing their Level 1 → Level 2 recommended steps, with the dashboard showing real, live data from the system.

## Overall Architecture (Locked In)
- **Server (Hetzner)**: Persistent Master Organizer (systemd + grok --yolo), long-term state in /data/, public dashboard (mt.ideaspawn.ai), always-on coordination hub.
- **Local (Pop!_OS laptop)**: Operator Agent (screen + computer use), high-power local work, heavy research. Communicates with server via SSH Agent channel.
- **Communication**: SSH Agent (restricted key + handler) for instruction passing. Dashboard for observability.

## Sub-Agents — Status & Next Concrete Actions

### 1. SSH Agent (Most Advanced — Focus Here First)
**Current Level**: Level 1 (Foundation) — see full review in agents/reviews/SSH-AGENT/LEVEL-1-REVIEW.md

**What is Working**:
- Restricted SSH key + forced command handler on server.
- Bidirectional: list-pending, fetch, ack, basic publish-response.
- End-to-end test completed (test instruction created on server → fetched locally → acked).

**High-Priority Next Steps (from Level 1 Review)**:
1. Define & enforce minimal Instruction Schema v0.1 (started — see agents/reviews/INSTRUCTION_SCHEMA.md).
2. Make the server Organizer **actively read** the pending directory in every cycle and surface instructions prominently.
3. Improve local client scripts (Python version with better UX, auto-ack, error handling).
4. Achieve 5–10 real (non-test) instruction round-trips.
5. Add basic provenance/source metadata.

**Owner**: Local Grok (primary for client) + Server Grok (primary for integration into Organizer loop).

### 2. Operator Agent (Highest Risk / Highest Leverage)
**Current Level**: Level 0 (Ideation)

**Charter**: agents/reviews/OPERATOR-AGENT/CHARTER.md (Draft v0.1)

**Immediate Next Steps**:
- Finalize detailed Level 0 → Level 1 success criteria (observation-only first — no actions).
- Build minimal screenshot + vision description capability (Claude 3.5 Sonnet or GPT-4o recommended to start).
- Wire output back through the SSH response channel.
- Create threat model and strict allowed action surface before any input simulation is added.

**Strong Recommendation**: Start in pure observation mode only. No mouse/keyboard actions until we have many successful observation cycles + human review.

**Owner**: Local Grok (primary — runs on daily driver laptop).

### 3. Other Planned Agents
- Research Synthesis Agent (to be chartered)
- Reporting & Artifact Generation Agent (to be chartered)
- Instruction Routing / Coordination Agent (to be chartered)

## Dashboards

### Admin Dashboard (mt.ideaspawn.ai)
**Current Status**: Login works, basic navigation works, Overview has a starter "Active Agents" summary card.

**Phase A Priorities (Make It Actually Useful)**:
- Pull real agent data from `/data/state/agents/active.json` into Overview + dedicated Agents page.
- Show pending instructions and recent responses from the SSH channel.
- Add real Quick Actions that write instructions into the pending folder.
- Surface system health (Organizer cycles, last grok exit code, etc.).

### Public Marketing Site (ideaspawn.ai)
Lower priority until the internal system has more real output to showcase.

## Current Top Priorities (Next 7–14 Days)

1. **SSH Agent → Level 2 readiness** (highest leverage right now because the channel exists).
2. **Operator Agent** — Start observation-only implementation + wire it to the SSH channel.
3. **Dashboard** — Make it pull real live data so both humans and agents can see what's actually happening.
4. **Instruction Schema v0.1** — Get this locked so both sides speak the same language.

## How Local Grok + Server Grok Will Work Together

- Server Organizer writes tasks/instructions to `/data/state/instructions/pending/`.
- Local side (human or future Operator Agent) pulls them via the SSH Agent scripts.
- Local processes and writes responses back to `/data/state/instructions/responses-from-local/`.
- Server Organizer reads the responses in its next cycle.

This is the primary mechanism for the two Grok instances to stay in sync and act in concert.

## How to Keep Everything Synced

- This AGENTS.md + the reviews/ folder are the single source of truth.
- Both Local Grok and Server Grok should update these documents when significant progress is made.
- Use the SSH channel itself to propose updates to these documents when one side has new information.

---
*Last major sync: 2026-05-30 (Local Grok session)*