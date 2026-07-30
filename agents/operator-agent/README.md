# Operator Agent (Draft)

**Risk Level:** Very High (runs on the user's daily driver laptop with screen + input capabilities).

**Current Status:** Skeleton L1 observation + binary upload (via upload-artifact) implemented in skeleton/. Awaiting local laptop execution + real vision wiring. (See DR-073 for upload enabler, AGENTS.md for L2 priority.)

## Phase 1 Goal (Observation Only - Recommended First Step)
- Take screenshots of the local desktop or specific windows.
- Use a strong vision model (starting with Claude 3.5 Sonnet or GPT-4o) to describe what is on screen.
- Return structured observations back to the central Organizer via the SSH instruction channel.
- **No mouse or keyboard actions in Phase 1.**

This allows us to prove the observation + reporting loop safely before adding any control capabilities.

## Proposed Tech Stack (Phase 1)
- Screenshot: `mss` (fast, cross-platform) or `grim` + `slurp` on Wayland (Pop!_OS).
- Vision: Anthropic Claude 3.5 Sonnet (best at computer use / detailed UI understanding right now) or OpenAI GPT-4o.
- Communication: Use the existing SSH Agent channel (write observations as structured responses in `/data/state/instructions/responses-from-local/`).

## Safety Rules (Non-Negotiable for Phase 1)
- No input simulation (no pyautogui, no xdotool, no ydotool, etc.).
- All screenshots are logged with timestamps.
- The agent only runs when explicitly tasked by the Organizer (never background/polling without approval).
- Human can always interrupt or review output.

## Current Implementation (Skeleton)
- `skeleton/observation_loop.py`: --test-screenshot (exact path + FlightRecorder + vision stub + upload-artifact + **auto send_response via python client** — no manual send-response.sh required for channel close).
- `skeleton/observation_only.py`: L0.
- Binary: upload-artifact (DR-073). Responses: native py client send_response (stdin publish-response) + fallback.
- SSH client import robust; publish_response_via_channel helper.

## Next Concrete Steps (see AGENTS.md + L2-REVIEW)
1. Local laptop: test --test-screenshot with real key; confirm auto channel response lands (and artifacts).
2. Wire real vision (Claude 3.5/GPT-4o) — env driven.
3. Add --fetch-instr / consume pending operator-task mode for true task-driven loop (pull from channel first).
4. Full flight rsync or multi-artifact for complete ToT traces in creative runs (CapCut etc).
5. 5+ routine cycles feeding OPM/public creative.

This agent will be developed much more slowly and carefully than the SSH Agent (risk surface).
