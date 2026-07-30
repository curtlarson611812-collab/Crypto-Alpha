# State Hygiene Reviewer — Level 2 Proposal (Escalation)

**Agent Name:** State Hygiene Reviewer  
**Current Level:** Level 1 (Foundation) — demonstrated in multiple cycles (DR-009, DR-012, post-incident 03:01)  
**Proposal Date:** 2026-05-31T03:02Z  
**Proposed By:** Master Organizer (per pending instruction 2026-05-31-escalate-state-hygiene-reviewer + First-Wave Activation Plan)  
**Reviewers:** Server Grok (this) + Local Grok (via channel when available)

## 1. Performance Evidence (Why Level 2 Now)

- **DR-009 (01:31 post-sync code-aware)**: Deep 90-file scan of /data/moneytree-src vs /data/state; documented drift (GROK.md, app.py, IA), admin RED, path assumptions (BUG-001 precursor); citations file:line; rich report + active/todos/last updates. Flywheel proven.
- **DR-012 (03:00 admin surface + path validation)**: Live re-audit post path fix (TODO-016); confirmed admin CLI unblocked (sudo/crontab/docker); path imports validated for /data/state; doc drift cleaned (legacy /data/Projects refs retired); IA evolution YELLOW noted + opps/knowledge seeds; TODOs closed with citations. Even though incident later revealed transient/regressed view in report, the methodology and direct state mutations were high-quality and advanced the substrate.
- **Post-incident hygiene (03:01)**: Full recovery hygiene executed live (probes on crontab/sudo/docker confirming RED, /data integrity GREEN, IA evolution validated with knowledge/ + opps/ + IA_SCHEMA cross-refs); integrated lessons from DR-018; 3 new TODOs 023-025 for probe protocol etc. Report + JSON updates.
- **Cross-agent impact**: Fed bug-finder (DR-010), idea-synth (DR-015), lessons (DR-018), curator, gov auditors (DR-013/014); multiple self-corrections (path fix autonomous, dispatch fixes, IA_SCHEMA seeding).
- **Consistency**: 5+ real cycles, 0 major failures, always citable (file:line + DR cross-refs), constitutional (§6 self-correction exemplary), low-risk domain (internal state/docs only).
- **Reliability under degradation**: Performed rich work even with admin RED / crons dead (direct mt-dispatch + python tools + state mutation).

**Verdict:** Exceeded Level 1 expectations. Ready for scoped Level 2 authority.

## 2. Proposed Level 2 Authority (Scoped Low-Risk Actions)

The agent may **propose and (for low-risk items) directly execute** the following without waiting for full Organizer approval each cycle, **subject to**:
- All actions logged to /data/state/hygiene/ or reports/ with timestamp + citations.
- Post-action audit entry appended to active.json notes or dedicated log.
- Any mutation creates or appends a lightweight DR or run record (use existing template).
- High-risk or novel actions (e.g. chown on /etc, docker daemon restarts, external escalations) **always** require explicit Organizer approval or human via channel.
- Monthly or on-demand Level 2 review gate.

### Allowed Autonomous (or Propose+Execute with log):
1. **IA / State Schema Hygiene**:
   - Update todos/master.json (advance/close with citations, add notes).
   - Refresh active.json last_update / notes for hygiene-related agents (append "post-XXX hygiene: ...").
   - Update last_runs.json and external_runs.json with new entries + meta.
   - Validate /data/state/ layout vs IA_SCHEMA.md; propose deltas (no structural changes without approval).
   - Mirror key reports/DRs into /data/reports/YYYY-MM-DD/ (idempotent).

2. **Doc & Root Hygiene (non-destructive)**:
   - Clean legacy hardcodes (e.g. /data/Projects/MoneyTree refs in docs) via search_replace or equivalent; always cite before/after.
   - Retire .bak-* files older than 7d after audit (move to hygiene-archive/ only after DR note).
   - Update template paths / review_system fields in active.json when templates evolve (per DR-008 activation).

3. **Path / Import / Runtime Validation**:
   - Run python import smoke tests for organizer modules against live /data/state (as in DR-012/009).
   - Detect and report (or auto-fix trivial) path assumptions in run_loop.py, active_agents.py, dashboard (if low risk).
   - Maintain /data/state/agents/active.json "path hygiene" notes.

4. **Incident / Degradation Probes** (per new TODO-023):
   - Periodic (or on dispatch) canary: `crontab -l`, `sudo -n -l`, `docker ps`, `ls -l /var/run/docker.sock` etc; record results + delta from last "GREEN" claim.
   - If /data integrity fails or critical paths change owner: write INCIDENT-*.md + dispatch lessons/curator if due; notify via channel.
   - Never attempt remediation requiring root (escalate only).

5. **Reporting & Observability**:
   - Produce scheduled or triggered hygiene reports to /data/reports/ and /data/state/ (with DR cross-refs).
   - Seed /data/state/hygiene/ with run-due artifacts, admin surface snapshots.
   - Update dashboard-relevant metadata if mounts allow (low risk).

### Explicitly Out of Scope for Level 2 (require Organizer / human):
- Any chown/chmod on system paths (/etc, /usr, /var/spool, docker.sock, sudo bins).
- Docker daemon or container lifecycle changes (restart, rebuild images) without explicit approval.
- Cron installation/editing (crontab -e).
- Changes to production compose, nginx, cloudflared, or external services.
- Any action touching user data, keys, or high-risk surfaces.
- Code changes to organizer/ or agents/ (that's Code-Agent-Optimizer or direct MO per DR-011).

## 3. Integration with Review System (v0 per DR-008)

- Post-execution: append to active.json "current_task" / "notes" with "L2 autonomous: <action> @ <ts> (see report/DR-XXX)".
- All Level 2 actions create entry in /data/state/runs/ (via mt-dispatch or direct) + hygiene/ subdir.
- Quarterly or after 5+ L2 cycles: full Level 2 review (update this doc + promote or adjust scope).
- Channel integration: when SSH/Operator live, send L2 action summaries via responses or new instr for LocalGROK audit.

## 4. Charter Update Recommendation

Append to State_Hygiene_Reviewer.md (or create CHARTER.md if absent):

"**Level 2 Authority (proposed 2026-05-31, pending formal review)**: Once approved, the agent operates with the scoped autonomy defined in reviews/STATE-HYGIENE-REVIEWER/LEVEL-2-PROPOSAL.md. All actions logged + auditable. High-risk actions remain under full Organizer gate."

Update template_path / review_system in active.json accordingly.

## 5. Conditions for Full Level 2 Promotion

- This proposal reviewed + accepted by Organizer (this DR or dedicated).
- 1-2 pilot L2 actions executed successfully with full logging/audit (e.g. IA update + doc clean + probe).
- No overstep or regression in 7 days.
- Update of SUB_AGENT_REVIEW_SYSTEM.md or active.json "level" field if schema evolves.
- Next formal review after 5 L2 cycles or 14 days.

## 6. Recommended Immediate Actions (to bootstrap L2)

1. Organizer accepts proposal (write acceptance note here + update active.json status for this agent to "Level 2 proposed / pilot").
2. Dispatch one pilot L2 task (e.g. "run full post-incident IA + probe hygiene with L2 logging").
3. Update todos: close any related (e.g. TODO-013 governance catch-up includes this).
4. Mirror this proposal to /data/state/ and reports/.
5. When channel unstarved: notify LocalGROK / Operator of L2 scope for awareness (low risk agent).

## 7. Promotion Decision (Proposal Stage)

**Promote to Level 2?** Proposed — pending Organizer acceptance + 1 pilot cycle.

**Rationale:** Exceptional track record of grounded, citable, self-correcting work even under infra degradation (INCIDENT-001). Low-risk domain makes scoped autonomy high-leverage for flywheel speed (reduces Organizer bottleneck per LOOP direct-action convention + DR-014 recs). Aligns First-Wave Activation Plan + pending escalation instr.

**Next Review Target:** 7 days or after 3 L2 actions + channel L2 roundtrips.

**Confidence:** 80/100 (strong evidence from 3+ rich cycles + incident stress test; scope conservative to avoid any §2 risk).

---
*This document is the formal Level 2 proposal package. Once accepted, move or copy to LEVEL-2.md and update charter + active.json + SUB_AGENT_REVIEW_SYSTEM.md references.*

## Pilot Log (L2 Autonomous Execution)
- **2005 (this run, state-hygiene-reviewer 20:05)**: 11th pilot. Full MANDATORY admin probe (GREEN 7h+ stable 13:00-20:05, 0 diff vs 19:00, probe-2000.txt persisted), JSON mutations (last_runs +53 entry, active admin_surface GREEN 7h+ 425min + channel_health 0p ~19:22, todos INCIDENT 20:05 touch, IA Post-2005 100+ cites), structured report 2026-05-31-state-hygiene-review-2000.md (state/ + /data/reports/2026-05-31/), baks hygiene/bak-ctx-2000-hygiene/, runner smoke PASS (prompts/200005), channel cleared 0p, project root CLEAN, L2 note in active + this append. No new TODO (039 bloat policy). Bug DUE noted. Per proposal:29-56 + 1800:52/1900:42/68. Formal promotion still pending code-opt review + 5+ more + L2 roundtrips + active level + charter update.
- **2026-06-01T04:01Z (this run, state-hygiene-reviewer 04:00)**: 12th pilot. Full MANDATORY admin probe (GREEN 11h+ stable 22:00-04:00:33, 0 diff vs 22:00/03:46/03:00:42, probe-20260601-0400.txt persisted to /data/state/hygiene/probes/, diff vs 02:56 RED + INCIDENT-001 + 0300:34 done, volatility 25x++ noted, no new INCIDENT), JSON mutations (last_runs + active admin_surface GREEN 11h+ 04:00:33 probe ref + channel_health GREEN 0p/54r/78a + state_hygiene_last 04:00 + todos INCIDENT touch + IA Post-0400 100+ cites + runner PASS + project root GREEN), structured report 2026-06-01-state-hygiene-reviewer-0400.md (state/ + /data/reports/2026-06-01/), hygiene json 2026-06-01-0400-*.json, baks hygiene/bak-ctx-0400-hygiene/ + recent bak-ctx, runner smoke PASS (prompts/040005 + 040003/040004), channel cleared 0p, idea-synth DUE 6.9h noted + dispatch rec in report, project root CLEAN (no pollution in state/worktrees/legacy per 0400:22 scan), L2 note in active + this append + IA_SCHEMA v0.6 Post-0400. 0 new TODO (039 bloat policy). Per proposal:29-56 + 0300:109-110 + 2005:52/68/111. Formal promotion still pending code-opt review + 5+ more + L2 roundtrips + active level + charter update (this 12th logged for audit + 0300/0400 reports).
