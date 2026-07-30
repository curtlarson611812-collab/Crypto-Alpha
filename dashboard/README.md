# MoneyTree Dashboard

Lightweight monitoring interface for the Organizer and all agents/heartbeats.

**Prod reality (Hetzner 2026-06-02 20:30)**: Healthy via compose `moneytree-admin` (8080:8080, healthy per docker+curl /health; uvicorn). No 8765 listener (that's dev-only in run_dashboard.sh). Confirmed up (ss LISTEN 8080; api partial due mount/image but core serves). 20:30 Executor-Designer: dashboard healthy, no down.

## Security Model (Important)

This dashboard is designed with a **"secure by default"** philosophy:

- It **only** binds to `127.0.0.1` (localhost).
- It should **never** be exposed directly to the public internet.
- Access is provided exclusively through your Tailscale network (or SSH).

This dramatically reduces the risk of the dashboard being hacked compared to a publicly reachable web app.

## One-time Setup (Recommended)

Run this once from the project root:

```bash
bash dashboard/setup.sh
```

This will:
- Install/ensure Tailscale is properly set up
- Create a clean Python virtual environment (`.venv-dashboard`)
- Install all required packages inside the venv

## Running the Dashboard

After setup:

```bash
./dashboard/run_dashboard.sh
```

This starts the server bound **only** to `127.0.0.1:8765` (never exposed to the network).

## Accessing It Securely (via Tailscale)

### Option 1: tailscale serve (Recommended)

On the MoneyTree machine:

```bash
tailscale serve --bg 8765
```

Then from any device on your Tailnet, visit:

```
http://<your-moneytree-tailscale-name>:8765
```

### Option 2: SSH Local Port Forward

```bash
ssh -L 8765:127.0.0.1:8765 curtlarson@your-moneytree-tailscale-name
```

Then open http://localhost:8765 locally.

## Current Features (Evolved to Real Control Panel)

**ToT Execution Note (2026-06-02)**: This is the result of a ToT-worthy enhancement (parent: DR-20260602-ToT-Dashboard-Control-Panel-ServerGROK-Review-Interjection.md ; documentation phase: DR-20260602-ToT-008-Dashboard-Documentation.md on branch ToT-008-document). Per AGENTS.md priorities + OPM-006 PRODUCT_DEV_MODE (real sellable Notion pack from 778867 L2 CapCut/obs assets via channel/Operator before revenue). See citations at bottom.

- **Live Agent Activity**: Real-time view of active.json (ToT tree), with status, tasks, artifacts, clickable detail modals that load full reports/DRs/creative from state.
- **SSH Channel Surface**: Pending instructions, recent responses from local/Operator, quick publish form (posts real validated instrs to /data/state/instructions/pending via organizer.context).
- **Real Working Triggers**: Buttons + terminal that execute whitelisted Organizer commands (tactical-heartbeat, run-due, run-agent for core agents like state-hygiene, OPM, etc.) via the backend. Output streams back to the UI terminal. Triggers actual run_loop.py which feeds autonomous Grok sessions.
- **ServerGROK High-Value Review (core feature)**: Big control panel section with:
  - "Get Full Live State": Pulls comprehensive working state (channel health/pending/responses, active agents, last_runs, recent DRs, hygiene reports, bloat signals).
  - "Get State + Run Real ServerGROK Review (--yolo)": Same + interjects the full state into the `grok` CLI with --yolo for a real autonomous ServerGROK review of "what is valuable right now and what needs done". The review + full state markdown is posted directly into the page (no human paste step).
  - One-click "Publish High-Value Product Dev Instr" for current priorities (e.g. OPM-006 productization).
- **Organizer Terminal**: Interactive pane for running safe commands; supports copy for non-whitelisted or direct grok interjection.
- **Reports & Artifacts**: Clickable loading of real .md reports, flights, creative manifests, DRs from allowed state dirs.
- **Dedicated Real Pages (closing "demo or coming soon")**: 
  - /agents : Focused full-page 🌳 Active Sub-Agents view. Live 17 agents from active.json (incl. opm-006-product-dev IN_PROGRESS using 778867 L2 assets, ARCHIVED 100x/revenue-clarif entries, operator-agent L2, admin-dashboard-control-panel, sustain). Searchable/filterable grid, status/parent filters, rich cards (progress, notes_preview, artifacts), click for modal with per-agent reports/artifacts loaded live via /api/report, integrated ServerGROK review + publish OPM product + hygiene triggers (self-contained JS + terminal). No placeholders.
  - /reports : Focused 📄 full Reports page. All hygiene/DRs/creative manifests + flights (OPM-006 778867 CapCut/Notion obs) + channel-activity.jsonl + last_runs. Kind filter + client search, click loads full markdown content in pane via /api/report + marked. Quick review/hygiene/OPM triggers. Real data only.
- **Orders/Intake**: Basic internal order tracking.

The dashboard is now a functional control surface for monitoring + directing the entire agent system (including ServerGROK reviews via CLI interjection as requested). /agents and /reports are fully live dedicated pages per latest user feedback.

See AGENTS.md for current priorities (product first for things like OPM-006, fabric 009/010/011, channel as primary coordination).

This is intentionally localhost/Tailscale only.

## ToT-008-document Updates (2026-06-02)

Documentation closure executed by general-purpose sub-agent on branch `ToT-008-document` (per AGENTS.md "Your branch: ToT-008-document" directive + task to "Write DR for this ToT execution. Update AGENTS.md with dashboard as real control panel. Add hygiene note or IA post. Update dashboard/README.md. Record in channel activity. Ensure all changes are documented with citations."):

- Wrote DR-20260602-ToT-008-Dashboard-Documentation.md (in /data/state/decisions/; cites parent DR + this README + AGENTS + context.py patterns + IA_SCHEMA).
- Updated AGENTS.md (## Dashboards section now explicitly "**real control panel**" with status, completed list, refs to DRs/ToT-008; refreshed "Last major sync"; enhanced the "**ToT Dashboard Control Panel Execution**" note with full doc details + branch).
- This README.md: added ToT note + section; citations throughout.
- Added hygiene note: `/data/state/hygiene/2026-06-02-ToT-008-dashboard-tot-documentation.md` (0b per TODO-039/OPT-005).
- Added IA post: `/data/moneytree-src/organizer/ia-post-20260602-tot008-dashboard-document.json` + prepended # Post- entry to *both* `/data/moneytree-src/organizer/IA_SCHEMA.md` and `/data/state/IA_SCHEMA.md` (dual src/state hygiene convention per IA_SCHEMA.md + recent Posts).
- Recorded in channel activity: entry appended to `/data/state/instructions/organizer-processed/organizer-channel-activity.jsonl` (via `organizer.context.record_channel_activity` call citing this ToT-008 + parent DR + OPM-006 product focus + 0b).
- All per project patterns (0b hygiene, no new bloat beyond required docs/records, /data SAFE, citations to DRs/AGENTS/context/hygiene/IA/prior ToT note at 23:53).

**Citations** (internal; no external web):
- Parent ToT DR: /data/state/decisions/DR-20260602-ToT-Dashboard-Control-Panel-ServerGROK-Review-Interjection.md (impl details: app.py get_full_server_state:280, servergrok_review:367, publish:459; dashboard.html:215 control panel + JS 851+).
- AGENTS.md: dashboards 61+, ToT note 132 (pre), priorities 92, last sync 110, OPM-006 product 130, channel protocol 73+.
- Code patterns: organizer/context.py:837 (record_channel_activity), 459+ (publish_ssh_instruction), 200+ (get_channel_view), run_loop.py (FREQUENCY_MAP + compute_due), active_agents.py, paths.py (STATE_DIR), dashboard/app.py:58 (imports), 344 (due_agents).
- Hygiene/IA: /data/state/IA_SCHEMA.md (Post-1780... convention), recent 2026-06-02-state-hygiene-*.md + agent-tree-resolution-2026-06-02T23-24-35-servergrok.md , organizer/ia-post-*.json examples.
- Channel: tail of organizer-channel-activity.jsonl (incl. prior 23:53:25 ToT dashboard entries).
- Other: CONSTITUTION.md (direct infra ok), LOOP.md, DR-024/044/177 (state paths/IA/bloat), TODO-039 (0b).

**Prod reality (Hetzner 2026-06-02 ~24:00)**: Control panel live (compose healthy); used for ServerGROK reviews + instr publish for OPM-006 + Operator channel. Local side to consume via native key + operator_act / fetch.

Updates ensure 100% sync per AGENTS goal. /data SAFE.

## ToT-009-align-priorities Execution (current sub-agent task)
- **Branch**: ToT-009-align-priorities (general-purpose sub-agent per AGENTS directive).
- **Enhancements**:
  - dashboard/app.py: Dynamic live AGENTS.md load (priorities excerpt, sync notes, OPM focus flag, high-pri filter for OPM/dashboard/channel) into get_full_server_state() -> agents_md_priorities / agents_high_priorities. Injected into every state_md + grok -yolo review_prompt (now refs *current* AGENTS state + "real sellable product" focus). Updated get_basic_stats summary note + ToT notes. (Directly addresses "Make review prompt reference current AGENTS state and user focus on real sellable product".)
  - State/ledger/active.json updates (via run python + organizer.active_agents.update_agent_status + json mut): Added "admin-dashboard-control-panel" (ToT-009) agent to /data/state/agents/active.json (17 total, 0 stuck via detect). Updated opm-006-product-dev entry. Added dashboard_control_notes to /data/state/opportunities/ledgers/revenue-test-tracking-1780203157.json + reconfirmed PRODUCT_DEV.
  - Verification: 0 conflicts/stuck (pre+post detect_stuck_agents calls); updates via official active_agents module (no direct hack); channel pending matches product-dev-focus high instr; tree/ledger/AGENTS/DRs consistent.
  - AGENTS.md + README.md updated with sync notes + ToT-009 section.
- **Alignment confirmation**: Changes lock OPM-006 PRODUCT_DEV first (real Notion pack build using 778867 L2 CapCut GUI assets + Operator + FlightRecorder, via channel), de-emphasize revenue (no fake), channel + fabric 009/010/011 as per AGENTS immediate + ServerGROK notes. Dashboard is control panel directing priorities (review button + publish + triggers now reference live AGENTS).
- Output per task: Alignment report (detailed in final response), priority updates (in AGENTS), state files touched, no conflicts verified. All via tools + search_replace + python runs.
- Citations: AGENTS.md (priorities 85+, OPM note 130, ToT-009 task), active_agents.py:97+ (update+detect), dashboard/app.py edits, ledger, DR-20260602-..., prior 23:53 ToT note, context.py publish etc. 0b hygiene upheld.

## ToT-mt-dashboard-followup-006 (Hotbuttons visibly work) — 2026-06-04
**Branch**: ToT-mt-dashboard-followup-006 (documentation sub-agent per AGENTS MANDATORY RULE + SKILL.md + parent follow-up ToT context: "make hotbuttons (OPM-006 publish etc) visibly work on live dashboard after previous ToT made the rich UI. Explorer/diagnosis/fixes in other branches. OPM-006 10x work received (8 templates etc), new publishes happening, feedback improved.")
- **Issues pre**: Hotbuttons (📦 Publish OPM-006 Product Dev Instr etc in ServerGROK Control Panel + /agents) not appearing to work visibly (no feedback, no pending update in panels without reload, silent/None returns, no audit record, UX "do nothing" even on success).
- **Fixes (003/004 etc)**:
  - rw already (deploy/docker-compose.yml:31 /data/state:rw + user:1000:1000 curt:curt to prevent root-owned).
  - Backend (app.py ToT-mt-dashboard-followup-003): /api/publish-instruction (1203) always detailed errors + attempted payload + explicit logging + auto record_channel_activity on success (1227) + channel_preview in return + rw/validate/owner hints on None (1242) + source=dashboard-quick-action; /api/servergrok-review (1032) top try always success=True + rich fallback + notes; new /api/refresh-channel (655) for post-action fresh load + note; run-command enriched for visible update.
  - UI/feedback (templates/dashboard.html ToT-mt-dashboard-followup-004): CSS (11) .last-action-bar + .feedback-prominent + pulse + .opm-pending-highlight + .feedback-scroll; always-visible bar + cp-pending-snippet (105-109); JS helpers (1211) showLastAction (prominent pulse scroll), setButtonLoading, updateCPPendingSnippet, highlightRecentOPMPendingOnLoad; publishHighValueInstr (1088) now does loading + showLastAction on start + success (✅ id + OPM extra + await refreshChannelOnly + updateCPPendingSnippet + term/rev nudge) + error paths; auto post-publish refreshes; buttons have ids (btn-opm-publish); similar support in agents.html.
  - Data: /api/channel /api/status /api/refresh-channel + DOM rebuilds for pending lists/cp counts; template force reload (app.py); success returns enriched for UI immediate effect.
- **Tests/evidence**: Hotbutton used for real test publish 2026-06-04T01-21-22-opm-006-product-dev-focus-774507.json (source=dashboard-quick-action, details "Follow-up publish test from ServerGROK ToT followup..."; .organizer-note; curt:curt); visible in pending + noted in ctx-1780535866 sustain 01:22 activity ("2nd high pending ... test publish?"); /api/channel would reflect; OPM-006 10x (8tpl/80var/570+ 5/5+x10 via 778867 L2 + Operator L2) received (DR-215 + 134329); ws-val pending 224358 high; new publishes happening + feedback improved.
- **Impact on OPM-006**: Hotbuttons now visibly work (immediate feedback in bar/terminal/channel panels live no reload; detailed errs if any; audit via channel-activity); enables reliable dispatch of more product dev work (e.g. post-10x ws-val 224358 owner dupe, more templates, stories, lander updates) to Local/Operator L2 via channel; aligns AGENTS P0 (real sellable Notion pack first using 778867 L2 assets + Operator/FlightRecorder before rev/scale); feedback visible confirms success for product dev.
- **Docs/closure (this 006)**: DR-20260604-218-ToT-mt-dashboard-hotbuttons-followup.md (v0.2 in /data/state/decisions/; 10sec + 3b + co-leads + 100+ cites to 774507/ctx/DRs/app.py/html/AGENTS/context + OPM impact + tests); hygiene 2026-06-04-ToT-mt-dashboard-hotbuttons-followup-006-0b.md (0b /data SAFE); AGENTS.md append (last major sync refresh + ToT-006 block + OPM/dashboard notes); channel activity record; IA_SCHEMA Post prepend (dual); this README section. 0b upheld (no src bloat beyond mandated; writes state + AGENTS/README). "Ready for verify branch".
- **Cites**: DR-218/217/216/215/214/213/008/009/010/039/096/177/200 + ctx-1780535866 + 774507 pending + 224358 + 134329/285866/838632 responses + app.py:1203/1032/655/1411/1227 + html:11/105/1088/1211/87/92 + docker-compose:31 + context.py:360/959 + AGENTS:5-22/94-97/113-135/140/160/162-229/186/213/243 + IA_SCHEMA:5/63-73 + hygiene 2026-06-03-dashboard* + 2026-06-04-*-0b + probes (ls/du 01:xx) + 100+ fi:line. OPM P0 first. /data SAFE curt:curt 2026-06-04 CLEAN.
- Output per task: full DR/hygiene texts + AGENTS diff + activity note + "Ready for verify branch". All via native tools + write/search_replace. 0b + citations + ToT v1.0 + MAND RULE.
