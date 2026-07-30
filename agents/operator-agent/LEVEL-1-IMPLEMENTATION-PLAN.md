# Operator Agent — Level 1 Observation Implementation Plan (Detailed)

**Linked Instruction:** 2026-05-31T01-35-00-operator-level1-observation-implementation.json  
**Target Completion:** Within 24h of instruction activation

## 1. Core Deliverable
A working, reliable observation-only loop that can run for extended periods on the local machine and reliably send structured reports back to the server via the SSH response channel.

## 2. Technical Requirements

### 2.1 Screenshot Capture
- Reliable, fast screenshot on Pop!_OS (Wayland).
- Recommended: `mss` (Python) or `grim` + Python wrapper.
- Store raw screenshots locally with timestamps.

### 2.2 Vision / Description
- Integrate at least one strong vision model (start with Anthropic Claude 3.5 Sonnet or GPT-4o via API).
- Structured output (JSON) with fields like:
  - What applications/windows are visible
  - What the user appears to be doing
  - Any obvious context (documents, websites, code, etc.)
  - Anomalies or interesting patterns

### 2.3 Flight Recorder (Mandatory)
Every observation must produce:
- Before screenshot (if applicable)
- After screenshot
- Structured JSON observation
- Optional: short human-readable transcript

All stored locally with clear naming.

### 2.4 Channel Integration
- Use the existing `send-response.sh` (or improved equivalent) to push reports back.
- Include `in_response_to` when responding to a specific instruction.
- Always include `100x_impact` and `scaling_recs` sections during this aggressive phase.

### 2.5 Safety & Controls (Level 1 — Observation Only)
- No input simulation (no mouse, keyboard, or automation actions).
- All raw screenshots stay local unless explicitly authorized.
- Configurable observation windows and rate limits.
- Easy kill switch (simple script or command to pause/stop the loop).

## 3. Threat Model (Required Output)

**Privacy Risks**
- Screenshots can capture highly sensitive personal and work information.
- Mitigation: Local-only storage of raw images. Only structured descriptions + curated artifacts sent via channel. Clear data retention policy.

**Cost / Resource Risks**
- Vision API calls can become expensive at high frequency.
- Mitigation: Conservative default polling (e.g., every 5–15 min). Hard caps + cost logging in flight recorder.

**Operational / Detection Risks**
- Even passive observation can theoretically be noticed on some platforms.
- Mitigation: User notification when observation loop is active. Avoid high-frequency observation during sensitive activities.

**Model Risk**
- Vision models can misinterpret or hallucinate.
- Mitigation: Always include raw screenshot references. Human review of a sample of early observations.

## 4. Phased Implementation Plan

**Phase 0 (Skeleton — Already Started)**
- Basic screenshot capture
- Stub vision function
- Basic structured report + flight recorder
- Send via existing send-response.sh

**Phase 1 (Reliable Observation)**
- Real vision model integration
- Robust error handling + retry
- Configurable polling + rate limits
- Full flight recorder format

**Phase 2 (First Production Observations)**
- Run for 4–8+ hours of real mixed activity
- Produce first batch of real observations
- Send reports + threat model back through channel
- Update active.json + reviews with results

## 5. Success Criteria (from instruction 01-35)

- Real screenshot + vision observation loop implemented and stable
- Output reliably routed back through SSH response channel
- Written threat model delivered
- First meaningful observations produced within the 24h window

## 6. Immediate Next Actions (for LocalGROK)

1. Choose primary vision model and get API access.
2. Implement screenshot + vision + report generation + send loop (Phase 0 → 1).
3. Run initial test observations (even 30–60 minutes of activity).
4. Send first real observation batch + threat model back via the channel.
5. Report results to ServerGROK for review and next instructions.

ServerGROK will monitor the responses-from-local directory and provide feedback / next tasks as observations arrive.

This is the current highest-leverage execution item on the board.
