# Operator Agent — Level 1 Observation Implementation Plan

**Agent:** operator-agent  
**Target Level:** Level 1 (Foundation — Observation Only)  
**Linked Instruction:** 2026-05-31T01-35-00-operator-level1-observation-implementation.json  
**Deadline:** 2026-06-01 (24h from instruction creation)

## Scope (Strict — No Actions Yet)

- Take screenshots of the local desktop environment.
- Use a vision model (Claude 3.5 Sonnet / GPT-4o / Gemini 2.0 recommended) to generate rich, structured descriptions.
- Produce timestamped observation reports in a consistent schema.
- Send reports back to the server via the SSH response channel (`send-response.sh` or equivalent).
- Maintain a full flight recorder (before/after screenshots + JSONL + optional human transcript) for every observation.

**Explicitly Out of Scope for Level 1:**
- Any mouse movement, clicking, typing, or other input actions.
- Any interaction with applications or websites.
- Any execution of local commands or scripts.

## Implementation Phases

### Phase 1: Core Observation Loop (Skeleton → Working)
- Screenshot capture (cross-platform, reliable on Pop!_OS Wayland).
- Basic vision call wrapper (start with one strong model).
- Structured report generation (JSON + markdown summary).
- Automatic sending via SSH response channel.
- Local flight recorder (screenshots + JSONL log).

### Phase 2: Reliability & Observability
- Retry logic + error handling for vision calls and SSH sends.
- Rate limiting / polite polling interval.
- Health/metrics reporting back through the channel.
- Basic threat model (see below).

### Phase 3: First Real Observations + Handoff
- Run for a meaningful period (e.g., 4–8 hours of mixed activity).
- Produce first batch of real observations.
- Send structured report + threat model back to server via channel.
- Update active.json and reviews with results.

## Threat Model (Required Deliverable)

**High-level risks for Level 1 (observation only):**

1. **Privacy / Data Exfiltration**
   - Screenshots may capture sensitive information (emails, passwords, personal data, work documents).
   - Mitigation: Local processing only for vision (no cloud storage of raw images unless explicitly authorized). All raw screenshots stay on the local machine in a controlled directory. Only structured descriptions + selected artifacts are sent.

2. **Resource / Cost Abuse**
   - Frequent screenshots + vision calls can burn API credits and local CPU/GPU.
   - Mitigation: Configurable polling interval (start conservative, e.g., every 5–15 minutes during Level 1). Hard rate limits and cost tracking.

3. **Operational Detection / Account Risk**
   - Even observation-only runs could theoretically be noticed by websites or services if the user is actively using the machine.
   - Mitigation: Clear "observation windows" and user notification when the agent is active.

4. **Model Misalignment / Hallucination**
   - Vision models can misdescribe what they see.
   - Mitigation: Always include raw screenshot references in reports. Human review of a sample of observations during Level 1.

**Recommended Controls for Level 1:**
- All raw screenshots stored locally only.
- Structured reports only are sent via the SSH channel.
- Full flight recorder (screenshots + JSONL) kept locally for audit.
- Human (you) reviews the first 10–20 observations before increasing frequency.
- Clear "kill switch" (easy way to pause or kill the observation loop).

## Deliverables for Level 1 Completion

1. Working `observation_loop.py` (or equivalent) that can run for hours without crashing.
2. Vision integration (at least one strong model working end-to-end).
3. Flight recorder that produces usable artifacts (before/after PNGs + structured JSONL).
4. Reliable sending of reports via the SSH response channel.
5. Written threat model (this document + any additions from LocalGROK).
6. First batch of real observations sent back to the server with analysis.

## Success Criteria (from instruction 01-35)

- Real screenshot + vision observation loop implemented.
- Output routed back through the SSH response channel.
- Threat model produced.
- First observations delivered within the 24h window.

---

**Owner:** LocalGROK (primary) + ServerGROK (review + integration)

**Next Action:** LocalGROK begins implementation of the skeleton. ServerGROK monitors via the channel and provides feedback / next instructions as observations come in.
