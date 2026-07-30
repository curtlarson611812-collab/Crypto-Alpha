# Operator Agent — Charter (Updated with Full Action Approval)

**Name:** Operator Agent (Local Desktop / Computer Use Agent)

**Owner:** LocalGROK (primary) + ServerGROK (coordination)

**Current Status:** Level 1 → Moving into Action Capability (Explicit Human Approval Granted 2026-05-31)

## Purpose
The Operator Agent exists to give the MoneyTree system the ability to directly observe **and act** on the local development machine (currently Pop!_OS laptop). It serves as the "hands and eyes" for tasks the central Organizer decides should be executed locally.

## Core Responsibilities
- Take screenshots and analyze the local desktop using vision models.
- Execute controlled actions on the local machine (mouse movement, clicks, typing, scrolling, application interaction, browser automation, etc.) when given explicit tasks.
- Produce high-quality creative assets, research artifacts, and operational outputs.
- Maintain an ultra-verbose flight recorder (before/after screenshots, JSONL logs, optional human transcripts) for every action.
- Report results, observations, and artifacts back to the central Organizer primarily via the SSH instruction/response channel.

## Explicit Approvals (2026-05-31)
- Full approval to move beyond pure observation into real actions on the local machine.
- This is the highest-leverage agent for moving things forward quickly.
- Actions are still expected to be task-driven from the Organizer (via the SSH channel) rather than fully free-roaming.

## Out of Scope (for now)
- Acting on any machine other than the designated local laptop without additional explicit approval.
- Running with full root/administrative privileges by default.
- Persistent background operation without tasking.

## Risk Profile
**Very High** (highest risk agent in the system).

Primary risks:
- Privacy / data exposure (can see everything on screen).
- Accidental or malicious destructive actions.
- High API/cost burn if not rate-limited.
- Operational detection on external platforms.

## Controls & Mitigations (Current)
- All raw screenshots and flight recorder data stay local by default.
- Only structured reports + curated artifacts are sent via the SSH channel unless explicitly authorized otherwise.
- Full flight recorder (before/after + JSONL) is mandatory for auditability.
- Human (owner) retains override/kill switch authority at all times.
- During high-throttle periods, the agent must include `100x_impact` and `scaling_recs` in outputs.

## Success Criteria (Next 7–14 days)
- Reliable screenshot + vision + action loop running.
- First batch of real creative/operational output produced and delivered via the channel.
- Flight recorder proven to be audit-friendly.
- No major incidents or policy violations.

## Relationship to Other Agents
- Primary tasking comes from the central Organizer (server) via the SSH channel.
- Can receive creative briefs from Opportunity Portfolio Manager.
- Can coordinate with research/synthesis agents for execution of their outputs.
- Reports status and artifacts back through the SSH response channel.

## L2 Evidence (Promoted 2026-06-03)
**Status:** L2 PROMOTED 2026-06-03 (native daily-driver volume + key + integration met per AGENTS)

**Promotion Criteria Met (from L1-REVIEW.md:71, AGENTS.md:68-69 "5+ real...", "Promote to L2 on key + volume"):**
- Native key deployed + verified on daily driver (source_host "pop-os-daily-driver" / "daily-driver-pop-os-native-l2" in responses; no proxy per 475406/975942).
- 5+ real (non-sim) action cycles with full flight recorder + channel return: achieved 5/5+.
- Integration into observation_loop.py + CapCut/creative workflows (via --consume-pending + auto consumer; native in 5 rounds).
- Measurable public/OPM impact: OPM-006 v1.0-native-l2 pack (8 templates, realistic low-MRR data, exports, 50x/lander/public staging); 778867 CapCut L2 creative base reused for L2 ops velocity.

**5/5+ Volume Proof (condensed table for charter; full in L2-REVIEW.md):**

| Round | Instr (operator-task) | dupe_time_min | flight tgz size | l2_roundtrip | status | key artifacts / cites |
|-------|-----------------------|---------------|-----------------|--------------|--------|-----------------------|
| 1 (base) | 059642 | 22 | flight-059642-20260603.tgz (2.8M) | 1 | success | response-to-2026-06-03T03-29-28-operator-task-059642.json (l2_roundtrip:1, dupe_time_min:22); 778867 reuse CapCut 18s |
| 2 | 502828 | 21 | flight-502828-20260603.tgz (5.5M) | 2 | success | response-to-2026-06-03T04-08-19-operator-task-502828.json (l2_roundtrip:2, dupe_time_min:21); native key+grim+loop |
| 3 | 855516 | 18 | flight-855516-20260603.tgz (2.4M) | 3 | success | response-to-2026-06-03T05-27-46-operator-task-855516.json (l2_roundtrip:3, dupe_time_min:18); 3/5+ vol |
| 4 | 436718 | 15 | flight-436718-20260603.tgz (4.2M) | 4 | success | response-to-2026-06-03T08-32-05-operator-task-436718.json (l2_roundtrip:4, dupe_time_min:15); 4/5+ |
| 5 (final) | 285866 | 14 | flight-285866-20260603.tgz (3.3M) | 5 | success | response-to-2026-06-03T10-34-28-operator-task-285866.json (l2_roundtrip:5, dupe_time_min:14, status:"success", to_t_impact:"5/5+ ... L2 promote review package ready", 30+ artifacts incl 8+PNG+15s mp4+zip, workspace "MoneyTree Test 20260603-5"); ctx-1780484494 (latest) |

**Cites (provenance heavy):** 5 responses (explicit "l2_roundtrip", "dupe_time_min", "status"); AGENTS.md:51-71 (Operator L2 "in progress", "5+ real action cycles: ... 778867 CapCut", "Promote to L2 on key + volume"); L1-REVIEW.md:58-79 (conditions + "Conditional Yes"); L2-REVIEW.md / L2-DRAFT.md (pre); DR-20260603-205 (ToT enforcement, cites prior Operator L2), DR-20260603-201 (tactical pending Operator L2 handoff); ctx-1780484494.md (0p, 5 recent incl 285866 success); active.json:285+ (operator-agent "level":"L2", "5/5+ native L2 vol COMPLETE", "last_flight":"...285866 (14min round5 3.3M tgz)"); 778867 response (creative base CapCut GUI L2 + 6 uploads for L2 ops); prior DR-072/075/201/205 series; hygiene 2026-06-03-state-hygiene-reviewer-1100.md (GREEN-L2 post round5 5/5+); /data/state/artifacts/.../opm006-native-l2-real-flight-*-20260603/ (flights, manifests, proofs).

**Last Updated:** 2026-06-03 (L2 PROMOTED 2026-06-03; 5/5+ native daily-driver volume complete)
