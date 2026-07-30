# Constitution Compliance Auditor — Level 3 Draft

**Agent Name:** Constitution Compliance Auditor  
**Current Level:** L2  
**Proposed:** L3  
**Date:** 2026-06-02 (post 03:00 audit report + 11:19 dispatch error)

**L3 Criteria (from 03:00 constitution report + 11:19 error + 10:46 EQR + DR-185/182/177/171 + 1052/1100):**
- Auto audit on changes (triggers from OPM/idea/EQR/DR writes + 15m hb) + produce citable report with CONCERNs (High/Med/Low) + positive §1-7 + patterns + recs without full tool use if truncated.
- Enforce in 011 fabric (capital auth status, sustain volume vs ruthlessness/attention tax, lander/content staleness as tracked blockers with auto-score/fallback/ledger).
- Robust to infra errors (paths resolution, max_tokens truncation on 43kB+ rich ctx): graceful degradation (use cached IA/DR/ledger + prior knowledge + produce partial audit), log to bug + escalate via EQR, still uphold §6 provenance.
- L3 cycles with adaptation (e.g. CONCERN-001 capital thresholds undefined -> explicit table + human-dir + template update; CONCERN-002 micro-sustain volume -> auto-archive post-KILL + attention metric + time-box; CONCERN-003 lander hygiene -> low-risk direct update convention or Recorded decision; 11:19 path error -> paths.py P0 + prompt cap + runner resilience).
- Measurable: 0 High concerns in audits; recs velocity >70% closed per cycle (code/hygiene/OPM); no drift (exemplary §1/3/6/7 upheld under gate stall + 10+ escalates + 0hits 40h+ + volume); error rate on dispatch <5% (self-heal on paths/prompt).
- Integrate with gov cross (EQR/decision/lessons/KMC) + 009/010/011 (escalation_efficacy 0, sustain_tax, blocker fabric).

**Evidence from 03:00 report + 11:19 + cycle (100+ cites):**
- 03:00 audit: 179 DRs, 10+ §3 owner_escalate for 778867 (full briefs, NO-EXEC partials, 0hits~34h+ kit100% lander stale 2.1, 03:45/04:00 KILL); 3 CONCERNs (001 capital auth/TOS gap in briefs even for human $5-10k; 002 sustain volume/attention tax vs OPM ruthlessness + 20+ micro on 0-signal; 003 lander staleness un-Recorded); positives (§1/3/6/7 exemplary, no autonomous capital, 100+ cites, flywheel on hard case, no §4/5 drift, harness GREEN); no High; patterns (human GUI SPOF, IA bloat from repeats, thresholds undefined, lander hygiene); recs (capital table, auto-archive post-KILL, lander smoke + convention, prompt/IA hygiene).
- 11:19 dispatch error (exit 1, last_runs ts 11:19:05 but no new report): tool_error list_dir "/data/state/agents/reviews/CONSTITUTION-COMPLIANCE-AUDITOR does not exist" (cwd /data, path bug vs /data/moneytree-src/agents/reviews/ per OPT-001); "response truncated by max_tokens" x2 (prompt 43kB from rich ctx 11 agents + 100+ DRs/cites + state snapshot); run record exit 1, prompt archived 43kB, run json recorded; highlights paths P0 + prompt bloat (OPT-004) + runner error handling needed.
- Cross: EQR 10:46 78/100 (efficacy 0 on 10+ escalates 0 ack); 1052/1100 hygiene (bloat Y + self-stale); 1101 code (paths dupe 4+ files, gen stub, prompt boiler); DR-185/182 (L2/L3 init + 009/010/011 + 0b); KMC 1114 (K-018 escalation 0 + K-019 code 0b velocity + paths/gen); 72r/100a + 0p GREEN-L2.
- 199+ DRs state primary; 13 agents L2; 0_new:false; /data SAFE.

**Handoff (P0 per 11:19 error + 03:00 recs + 1101/1052/1117):** 
- code P0 (paths.py SSOT + wire to run_loop/context/dashboard/active_agents + agent templates (use organizer.paths for reviews/ etc); prompt cap/OPT-004 + template boiler reduction; runner resilience (catch tool_error, fallback to IA/ledger + partial report, log BUG); 011 fabric integration for capital/sustain_tax/lander blockers).
- hygiene (auto-archive micro-sustains post-KILL per 039/096 + bloat_score + root<50 + INDEX).
- OPM/idea (capital auth status in briefs + attention metric + lander update convention + 009/010/011 velocity).
- EQR/KMC/lessons (escalation_efficacy tracker + LESSON for high-vol §3 on human gap + 0 ack).
- Update SUB/IA/LOOP/context 0b; 0 new b/t/DR.

**Promotion Decision:** L3 when 03:00 recs + 11:19 error root-caused (paths.py live, prompt <20kB or cap+fallback, 0 dispatch error on next 24h run, CONCERNs closed or tracked in fabric with velocity, audits auto on changes + still citable on truncation). Current: L2 solid (03:00  no High, exemplary discipline under load) but L3 blocked on infra (paths + tokens) + recs not yet actioned.

**Cites:** 03:00 constitution report (full + CONCERN-001/002/003 + positives + patterns) + 11:19 dispatch log/run/prompt (path error + max_tokens) + 1117/10:46 EQR + 1052/1100/1101/1114/1115 + DR-185/182/177/171/166 + IA:5/63-73 + context:338+ + run_loop + SUB + reviews/ + 72 SSH + 0_new:false + /data SAFE curt:curt + autonomy 100% + 100+ file:line (CONSTITUTION §1/3/6/7 + LOOP + FLYWHEEL + LESSONs + 100x + active + todos + 199+ DRs).

All per SUB_AGENT_REVIEW_SYSTEM, 0b/039/096/177/180/181/094/095, constitutional, /data SAFE.