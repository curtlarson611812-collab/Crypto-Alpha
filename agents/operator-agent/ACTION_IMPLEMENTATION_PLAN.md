# Operator Agent — Action Implementation Plan (Post-Observation Approval)

**Date:** 2026-05-31  
**Linked Charter:** Updated 2026-05-31 with full action approval  
**Linked Instruction:** 2026-05-31T01-35-00-operator-level1-observation-implementation.json (now expanded to include actions)

## Scope
Now that explicit approval has been granted to move beyond pure observation, this plan covers the implementation of **safe, controlled, task-driven actions** on the local machine, with mandatory flight recording and channel reporting.

## Phased Rollout (Start Conservative)

### Phase 1: Observation + Safe Browser Actions (First 48–72 hours)
- Continue and harden the observation loop (screenshots + vision).
- Add **browser-only actions** as the first action domain:
  - Open specific URLs
  - Fill forms (with explicit field mapping)
  - Click buttons/links (with safety checks)
  - Scroll and extract content
  - Take screenshots before/after every action
- No actions on local desktop apps, file system, or terminal yet.
- All actions must come from an explicit task/instruction via the SSH channel.

### Phase 2: Expand Action Surface (After Phase 1 Proven)
- Add controlled local application automation (Notion, browsers, design tools, etc.).
- Add file system operations (read/write in approved directories only).
- Add terminal command execution (whitelisted safe commands only).
- Add multi-step workflow execution.

### Phase 3: Full Desktop Orchestration
- General computer use with the full flight recorder.
- Coordination with other agents for complex projects.

## Mandatory Systems (Build These First)

1. **Flight Recorder (Non-Negotiable)**
   - Before screenshot + After screenshot for every action.
   - Structured JSONL log entry (timestamp, action type, parameters, result, screenshot paths, vision description).
   - Optional: short text transcript of what the agent "intended".
   - All data stored locally in a dedicated, organized directory.

2. **Safety & Confirmation Layer**
   - Start in "ask-before-action" mode (even though full approval is granted, default to conservative).
   - Configurable "auto-execute" list of low-risk actions after initial testing.
   - Hard kill switch (simple command or file flag).
   - Rate limiting and daily action caps during early phases.

3. **Channel Integration**
   - Receive tasks via the SSH instruction channel (using the existing fetch mechanism).
   - Report every observation and action result back using the response channel (`send-response.sh` or improved equivalent).
   - Include `in_response_to`, `100x_impact`, and `scaling_recs` on all outputs during aggressive phases.

4. **Vision + Action Loop**
   - Screenshot → Vision description → Plan next action (or multiple) → Execute with recording → Report back.
   - Support for both single actions and short multi-step plans.

## Recommended Tech Stack (Local)

- **Screenshot**: `mss` (Python) or `grim` + Python wrapper (good Wayland support).
- **Vision**: Start with Anthropic Claude 3.5 Sonnet (currently strongest at computer use) or GPT-4o. Have fallback.
- **Actions**:
  - Browser: Playwright (best cross-browser control + screenshot integration).
  - General desktop: `pyautogui` (with Wayland caveats) or `ydotool` + custom wrappers for Wayland.
- **Flight Recorder**: Custom Python module writing JSONL + organized screenshot folders.
- **Channel**: Reuse/improve the existing `send-response.sh` + Python wrapper for structured responses.

## Immediate Next Actions (for LocalGROK)

1. Choose primary vision model and get API keys.
2. Implement hardened screenshot + vision + basic structured report loop (build on existing skeleton).
3. Implement Playwright-based browser action primitives with before/after recording.
4. Wire the loop to receive tasks from the SSH channel and send results back.
5. Add basic safety layer (confirmation for first actions, rate limits, kill switch).
6. Run first real mixed observation + safe action sessions and send results back via the channel.

## Deliverables for This Phase

- Working observation + safe browser action system with full flight recorder.
- First batch of real creative/operational output sent back through the channel with artifacts.
- Updated threat model reflecting the move into actions.
- Clear documentation on how the central Organizer can task this agent.

ServerGROK will monitor the `responses-from-local` directory and provide feedback, new tasks, and adjustments as real output starts flowing.

This is now the highest-priority execution track for moving things along quickly.
