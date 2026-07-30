# Operator Agent — Threat Model (Level 1: Observation Only) v0.1

**Agent:** Operator Agent (Desktop / Computer Use)  
**Phase:** Level 1 — Observation Only (no mouse/keyboard/input simulation)  
**Date:** 2026-05-31T03:15Z (per ctx-1780197178 / pending 01-35 / L2 delivery cycle)  
**Owner/Reviewer:** Local Grok (primary, runs on daily driver) + Server Organizer (via channel)  
**Related:** OPERATOR-AGENT/CHARTER.md, skeleton/observation_only.py, pending 2026-05-31T01-35-00-..., LEVEL-1-REVIEW context in sync response 02:35, INSTRUCTION_SCHEMA.md

## 1. Executive Summary

Level 1 is deliberately minimal-risk: read-only observation via screenshots + vision/OCR description. No actuation. Primary risks are **data exfiltration / leakage** (screenshots contain everything visible on screen) and **third-party API exposure** (vision models). No direct system compromise possible in this phase. Residual risk is high enough to require strict controls, human oversight, and audited transmission before any Level 2 (action) consideration.

**Overall Risk Rating (L1):** High (data sensitivity) but **contained** (no control surface).

## 2. Threat Actors & Attack Surfaces

- **External (vision provider):** Anthropic (Claude) or OpenAI (GPT-4o) — images sent over HTTPS; potential retention, training use (check policies), subpoena, breach.
- **Local compromise:** Malware on laptop reads ~/.moneytree/operator/ screenshots/obs JSONs (high value intel).
- **Channel interception / server compromise:** If SSH agent key or server /data/state/ compromised, all obs leak (server is "trusted" but still a vector; incident HOST-FS-OWN-001 showed infra risk).
- **Insider / user error:** Accidental screenshot of 2FA, passwords, banking, private DMs; user forgets to review before send.
- **Model / prompt issues:** Vision model hallucinates sensitive data, misclassifies risk, or (future) suggests actions that leak via text.
- **Supply chain:** Compromised pip pkgs (mss, anthropic, PIL, pytesseract) or tesseract binary.
- **Metadata leakage:** Filenames, timestamps, OCR text, hostnames in responses.

## 3. Key Risks (Prioritized)

| ID | Risk | Likelihood | Impact | Mitigation (L1) | Notes |
|----|------|------------|--------|-----------------|-------|
| T-001 | Screenshot of credentials / 2FA / financials / private comms | High (daily driver) | Critical (identity theft, financial loss, doxxing) | Strict "review before transmit" policy; human-in-loop for every obs; no auto-ack; store only under user home with 0700 perms; optional redaction pass (future) | #1 risk |
| T-002 | Vision API data retention / training / breach | Med | High (long-term data exposure) | Use org API keys with zero-retention if available; prefer Claude (better computer-use privacy stance?); log exact prompts sent; minimize PII in images (close tabs) | Check Anthropic/OpenAI data policies per run |
| T-003 | Local disk exposure of raw screenshots | Med | High | ~/.moneytree/operator/ with chmod 700; short retention (auto-purge >7d?); encrypt at rest if laptop FS not; never commit to git | Skeleton already uses private path |
| T-004 | Channel leak (responses-from-local) | Low (SSH restricted) | High | Schema + size guards on publish (L2 done); provenance stamps; human review on server before ack; quarantine invalids | Server handler enforces since DR-011 |
| T-005 | OCR extracting hidden text (e.g. in images, terminals) | High | Med | OCR optional (flag in result); truncate any_text_read in summaries; human audit | pytesseract fallback |
| T-006 | Model prompt injection via screen content | Low (L1) | Med | Observation prompt hard-coded to "factual description only, no action suggestions"; enforce in code + response schema | See skeleton describe_with_vision |
| T-007 | Supply-chain / dep vulns in vision stack | Low | High | Pin versions in requirements; prefer system tesseract; run in venv; no sudo pip | ensure_deps() prints guidance |
| T-008 | Metadata / timing correlation attacks | Low | Med | Timestamp fuzz? avoid exact app names in summaries if sensitive; source_host controlled | Provenance required for audit |

## 4. Logging, Audit & Accountability Plan

- **Every run:** observation-YYYYMMDD-HHMMSS.json + screenshot-*.png saved locally with full result (incl. model output, ocr excerpt, risk_notes).
- **Transmit:** Only via hardened send-response.sh (pre-validate schema, retry, provenance). Must include:
  - in_response_to (original instr id)
  - explicit "enforce_no_actions": true
  - risk_notes (auto + human additions)
  - artifacts: local paths (screenshots stay local until explicit sync)
- **Server side:** On receive → handler stamps received_at + source_host; quarantines schema fails; human/Organizer reviews before ack (moves to archive).
- **Audit trail:** 
  - Local: ~/.moneytree/operator/ + shell history + python logs.
  - Server: /data/state/instructions/responses-from-local/ + archive/ + DRs referencing.
  - Recommended: append to local ~/.moneytree/audit/operator.log (jsonl).
- **Human review gate:** Local Grok + user must inspect every obs JSON + screenshot (use `file` + image viewer) before `send-response`. Never pipe un-reviewed.
- **Retention:** Local: 30d default (purge script TBD); server responses: permanent (governance) but strip raw images after review (reference only).

## 5. Sandboxing & Containment Ideas (for L1+)

- **Python venv isolation:** `python -m venv ~/.moneytree/venvs/operator-l1; source ...; pip install -r reqs.txt` (mss, anthropic/openai, pillow, pytesseract if needed).
- **No-net for non-vision parts:** Run screenshot/OCR/save in netns or with iptables drop (except for the vision call).
- **Firejail / bubblewrap (Linux):** `firejail --net=none --read-only=~ --whitelist=~/.moneytree/operator python observation_only.py` (vision call would need exception or proxy).
- **Wayland/X11 specific:** On Pop!_OS (Wayland), prefer grim+slurp for window selection (less than full desktop); mss works via XWayland?
- **Dedicated low-priv user?** Overkill for L1 (single user laptop); future L3.
- **Image redaction pre-vision:** Simple PIL filter to blur detected password fields / QR codes (future enhancement, high value).
- **Env var hygiene:** Never log ANTHROPIC_API_KEY; load via dotenv or keyring; rotate frequently.

Current skeleton: graceful degrade if no mss/vision; no input libs imported at all (good).

## 6. Escalation Path to Level 2 (Controlled Actions)

L1 must demonstrate **zero incidents** over 5–10+ audited real observations (including at least 2 with sensitive content visible, correctly flagged in risk_notes) before any L2 discussion.

**Gate criteria (draft, to be in future LEVEL-1-REVIEW for Operator):**
- 5+ roundtrips via SSH channel, all human-reviewed locally + acked on server.
- Threat model iterated (this doc + v0.2 post first runs).
- Redaction / PII detection prototype (even simple keyword scan on OCR).
- Signed/attested responses (v0.2 schema?).
- Explicit human + Organizer sign-off on "safe for limited action trials" (e.g. browser-only, no terminal, no password managers).
- Separate "action allow-list" charter for L2 (e.g. "only click links in research tabs; never type passwords").

**Immediate next (pre-L2):** Add to skeleton: `risk_notes` auto-scan for patterns (passw, token, "2FA", banking domains, private keys); warn loudly; default to "DO NOT TRANSMIT" flag.

## 7. Recommendations (This Cycle)

1. **Local laptop (primary):** Install deps in venv, set one vision key (start with Claude for UI strength), run `observation_only.py` manually first (not via channel). Inspect screenshot + JSON. Create first real obs + threat model (this doc) as response to 01-35.
2. **Transmit only after review:** Use `cat obs.json | /path/to/send-response.sh - --name 2026-05-31Txx-operator-obs-001.json`
3. **Server Organizer:** On receipt of first obs, ack the 01-35 instr, update active.json operator progress to 0.8 "L1 first obs received + audited", advance TODO-015, unblock OPP-002.
4. **Iterate this model:** After 3 real obs, append "Incidents Observed" section + mitigations proven.
5. **Constitution §6 alignment:** All direct actions (even obs) logged; no overclaim of safety.

## 8. Open Questions / Future Work

- Can we get zero-retention guarantees from Anthropic/OpenAI for this use?
- Desktop notification on every screenshot (user awareness)?
- Integration with local password manager / 1Password CLI to auto-redact?
- For L2: capability tokens / per-task sandbox (e.g. only allowed to control Firefox research profile).

**Status:** v0.1 created autonomously by MoneyTree Organizer (server) per pending 01-35 requirement. Awaiting local execution + first real obs to validate + iterate.

---
**L2 Cross-Ref Update (2026-06-03, minimal per ToT-010):** L2 changes surface (CHARTER.md now L2 PROMOTED 2026-06-03 with action scope; 5/5+ native daily-driver volume locked in L2-REVIEW.md incl 285866 14min final + 778867 CapCut base; active.json level=L2). Threat model (high-risk data exfil + actions) remains valid + proven effective (no incidents over 5+ real grim+key+flight+channel rounds scoped to OPM-006 creative; controls: mandatory recorder, human/organizer review, schema, quarantine). Title/phase still refs L1-obs foundation (evolved per L1 charter 05-31 to include actions); L2 is volume/routine maturity (not new surface expansion yet). Iterate v0.2 post L2 for safe browser-first per next_recs in 285866 (expand surface after promote). Cross-refs updated: see CHARTER L2 Evidence, L2-REVIEW "Checklist Met", DR-205/201.

**Citations (addl for L2):** CHARTER.md:7+ (L2 PROMOTED), L2-REVIEW.md:## L2 PROMOTION..., response-to-2026-06-03T10-34-28-operator-task-285866.json (l2_roundtrip:5 etc), AGENTS.md:52 (L1 complete 778867, L2 cond), DR-20260603-205 + DR-20260603-201 (ToT + Op L2), ctx-1780484494.md, active.json:285 (L2 entry).

**Citations (orig):** pending 01-35:12 (threat model req), sync-response 02:35 (next_recommended), CHARTER §Risk Profile, skeleton:123-172 (vision path), INSTRUCTION_SCHEMA response format, DR-008/011/015/019, HOST-FS-OWN-001 incident (infra risk context).
