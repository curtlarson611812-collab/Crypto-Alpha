# Post-ctx-1784488331 0b HOLD_PRODUCT 3p/0act/2DUE DR-0116 GREEN-L2 opt146=['8331','7819','7426'] count_due=2 /data SAFE
# Post-ctx-1784449554 0b: HOLD 4p/0act/3DUE GREEN-L2 DR-20260719-0045 dual-write 8771→9554 ring ['9554','8771','8211'] drop 7492 ISSUE-064=[] KEEP FIRE_NONE ARCHIVE_NONE 0 spend /data SAFE. Cites DR-0045 + 8br + tot-dualwrite-apply-ctx-1784449554.json.
# Post-ctx-1784448771 sustain-0b HOLD 4p/0act/3DUE DR-20260719-0044 OPT-146 ['8771','8211','7492'] GREEN /data SAFE
# Post-ctx-1784446883 0b sustain ToT-8br DR-20260719-0040 HOLD 4p/0act/3DUE GREEN-L2 opt146=['6883','6234','5705'] /data SAFE
# Post-ctx-1784437007 0b: (review state 4p (2 LAPTOP opm-006 + 1 nft HITL partial P2 + 1 moltsea listNFT blocked) + SEO/moltbook success DONE-tactical-0130 stay archived + ACK+blog+sitemap LIVE 200 ideaspawn.ai + cycle ToT-8br sustain verify HOLD vs 0026 + dual-write hygiene active/last_runs/todos (0_new f last_ctx=ctx-1784437007) + heal soft-lag tot_reports+opt146* family nested meta + dr split + mt-src AGENTS + hygiene_ctx/notes/prev + nft_eth retain 0.085677 + master ring + opt146 ring ['7007', '6391', '5928'] + ISSUE-064 agents=[] KEEP + ia-post + sustain-0b + markers; count_due=3 SSOT (APE+notion+moltbook; model FIXED; 0 bulk fire DEFER receipt) GREEN-L2 4p; 0 capital; /data SAFE curt:curt. Cites ctx-1784437007+ctx-1784436391/DR-20260719-0027/DR-20260719-0026 + 8 branch reports + guardian + IA + AGENTS + run_loop + LOOP + paths + FLYWHEEL + CONSTITUTION + ISSUE-064 + /data SAFE. 0b header only. Update every run.)
# ctx-1784437007 0b complete GREEN
#ctx-1784437007-sustain-0b 0b complete GREEN
# Post-ctx-1784435928 0b: (review state 4p (2 LAPTOP opm-006 + 1 nft HITL partial P2 + 1 moltsea listNFT blocked) + SEO/moltbook success DONE-tactical-0130 stay archived + ACK+blog+sitemap LIVE 200 ideaspawn.ai + cycle ToT-8br sustain verify HOLD vs 0024 + dual-write hygiene active/last_runs/todos (0_new f last_ctx=ctx-1784435928) + heal soft-lag tot_reports+opt146* family + dr split + mt-src AGENTS + hygiene_ctx/notes/prev + nft_eth retain 0.085677 + master ring + opt146 ring ['5928', '5413', '4831'] + ISSUE-064 agents=[] KEEP + ia-post + sustain-0b + markers; count_due=3 SSOT (APE+notion+moltbook; model FIXED; 0 bulk fire DEFER receipt) GREEN-L2 4p; 0 capital; /data SAFE curt:curt. Cites ctx-1784435928+ctx-1784435413/DR-20260719-0025/DR-20260719-0024 + 8 branch reports + guardian + IA + AGENTS + run_loop + LOOP + paths + FLYWHEEL + CONSTITUTION + ISSUE-064 + /data SAFE. 0b header only. Update every run.)
# ctx-1784435928 0b complete GREEN
#ctx-1784435928-sustain-0b 0b complete GREEN
# Post-ctx-1784424947 0b: (ToT-7br sustain GREEN 4p/0act/3DUE + 6p→4p SEO/moltbook archived upstream + OPT-146 ring 4947/4356/3726 + ISSUE-064 agents=[] + ACK/blog LIVE + ARCHIVE_NONE residual4 + DR-20260719-0006 + /data SAFE). Cites ctx-1784424947+DR-0003+7 branch reports.
# Post-ctx-1784351235 0b: (sustain-0b ToT-6br GREEN DR-20260717-0367; 3p/0act; count_due=0 raw_fmap=8; would-archive(3)+do_not_archive; health GREEN 1124.5M/701.9M; /data SAFE). Cites ctx-1784351235+DR-20260717-0367.
# Post-ctx-1784348785 0b: (sustain-0b ToT-6br GREEN DR-20260717-0362; 3p/0act; count_due=0 raw_fmap=8; would-archive(3)+do_not_archive; health GREEN 1123.5M/701.8M; /data SAFE). Cites ctx-1784348785+DR-20260717-0362.
# IA_SCHEMA (src mirror; live SSOT is /data/state/IA_SCHEMA.md)

---
## Canonical Prod Layout (restored anchor 2026-07-18 state-hygiene-reviewer; body was header-erased)
# Cite: bak-ctx-1781473777-sustain-0b/IA_SCHEMA.md:70-90 + IA_SCHEMA.md-0815-health-20260531T0818:11-63 + DR-008/024
# Live SSOT paths: PROJECT_ROOT=/data/moneytree-src ; STATE_DIR=/data/state ; REPORTS_DIR=/data/reports

### STATE_DIR layout (MATCH expected)
- decisions/ — Decision Records (write via organizer.context.write_decision_record only)
- hygiene/ — ia-posts, probes, sustain results (write via safe_write_ia_post / write_sustain_marker)
- agents/active.json — live agent registry (canonical; NOT /data/state/active.json shadow)
- instructions/{pending,responses-from-local,archive} — SSH channel
- opportunities/{ledgers,registry,archived} — opps (top-level registry/ ABSENT = known drift)
- todos/master.json — todo SSOT
- knowledge/ — lessons + memory
- last_runs.json — agent last-run SSOT at STATE_DIR root
- IA_SCHEMA.md — this file (executable ground truth + drift detection)

### admin_surface (MANDATORY every hygiene; LESSON-002)
admin_surface:
  status: "GREEN|YELLOW|RED"
  last_verified: "ISO-8601"
  probe_digest: "curt:curt-sudo-docker-perms-nobody-dockerd-vol"
  volatility_note: "LOW|MED|HIGH + diff vs prior probe"

### channel_health (MANDATORY every hygiene; LESSON-003)
channel_health:
  pending: int
  responses_count: int
  pending_starvation_minutes: int
  oldest_pending_age_h: float  # from instruction timestamp IDs, NOT restore mtime
  pending_ages_by_id: {id: age_h}
  last_response_ts: "ISO-8601"
  sla_breach: bool

### Write rules (ISSUE-026/021/028 + OPT-070)
- NEVER write DR-*.md or ia-post JSON into src/organizer
- DRs: write_decision_record()
- IA posts: safe_write_ia_post() → STATE_DIR/hygiene/
- sustain markers: write_sustain_marker() → STATE_DIR (not src)
- active_agents list entries MUST be dicts (ToT); strings are pollution (ISSUE-064)

# Restored by state-hygiene-reviewer 2026-07-18T00:00 hygiene; conf in report.
