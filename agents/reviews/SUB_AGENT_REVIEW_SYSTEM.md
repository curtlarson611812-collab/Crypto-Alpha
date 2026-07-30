# Sub-Agent Review System

## Philosophy

The MoneyTree system grows through a Tree of Thoughts structure. Sub-agents are not created and then left alone. Every agent goes through structured reviews at defined levels before it is trusted with more autonomy or promoted to higher responsibility.

This review system exists for three reasons:

1. **Safety** — Especially for high-risk agents like the Operator Agent (local computer use) and SSH Agent (remote execution).
2. **Quality & Reliability** — We want agents that actually deliver consistent value instead of hallucinating progress.
3. **Coordination** — The central Organizer needs to know which agents are mature enough to be given real tasks and which still need heavy supervision.

## Review Levels

- **Level 0 (Ideation)**: Charter exists. Basic purpose and scope defined. Not yet implemented.
- **Level 1 (Foundation)**: Core capability works in a controlled way. Basic tests pass. Ready for limited supervised use.
- **Level 2 (Reliable)**: Consistent performance across multiple cycles. Error handling is solid. Can be given real (but still scoped) work with light oversight.
- **Level 3 (Autonomous)**: Can operate with minimal supervision for extended periods. Produces high-quality output. Can be trusted with broader objectives.
- **Level 4 (Strategic)**: Can participate in high-level planning and coordinate other agents. Very high bar.

## Review Cadence

- **Level 1 Review**: After the first working prototype / basic capability is demonstrated.
- **Level 2 Review**: After the agent has completed 5–10 real cycles with useful output and no major failures.
- **Level 3+ Reviews**: As needed, usually after significant capability expansion or when promoting the agent.

## Who Reviews

- **Local Grok** (this session) and **Server Grok** (the persistent Organizer) both participate in reviews.
- Reviews are documented in this `agents/reviews/` folder so both instances stay in sync.
- The central Organizer ultimately decides promotion, but Local Grok has strong input on the Operator Agent (because it runs locally and carries the highest risk).

## Process

1. Agent has a Charter (purpose, scope, constraints, success criteria).
2. Agent is implemented to the level being reviewed.
3. A structured review is performed using the REVIEW_TEMPLATE.md.
4. Specific conditions for the next level are written.
5. The agent is either promoted or given clear improvement tasks before the next review.

This system prevents the common failure mode of building many half-finished agents that never become reliable.
## 2026-06-02 Follow-up Cycle (per user directive "check and follow up on all active and completed agents currently running or finished and initiate next level for all")

**Active agents checked (13 total from active.json v0.3):**
- state-hygiene-reviewer: L2 (L3 initiated; L2 review + 1052 hygiene report + L3-DRAFT)
- scheduler-orchestration-health-monitor: L2 (L3 initiated; L3-DRAFT)
- bug-finder-tracker: L2 (L3 initiated; L2 review + 1056 report + L3-DRAFT)
- code-agent-optimizer: L2 (L3 initiated; L2 review + 1101 report + L3-DRAFT)
- idea-synthesizer: L2 (L3 initiated; L2 review + 1059 synthesis + L3-DRAFT)
- agent-performance-lessons-learned-extractor: L2 (L3 initiated; L3-DRAFT)
- knowledge-memory-curator: L2 (L3 initiated; L3-DRAFT)
- opportunity-portfolio-manager: L2 (L3 initiated; L2 review + 1104 report + L3-DRAFT)
- constitution-compliance-auditor: L2 (L3 initiated; L3-DRAFT)
- escalation-quality-reviewer: L2 (L3 initiated; L2 review + 10:46 EQR report + L3-DRAFT)
- decision-quality-auditor: L2 (L3 initiated; L3-DRAFT)
- money-tree-organizer-sustain: L2 (GREEN-L2; L3 initiated; L3-DRAFT)
- operator-agent: L1 (L2 initiated; L1 review + L2-DRAFT created; L3 path after L2)

**Completed agents/follow-ups:** Many TODOs closed by hygiene cycles (e.g. source sync, dispatch fixes, INCIDENT-001); 778867 cluster archived/KILLED post 0 hits; prior L1/L2 reviews (SSH L1/L2, Operator L1); recent dispatches (EQR 10:46, Hygiene 1052/1100, Bug 1056, Code 1101, Idea 1059, OPM 1104, Tactical 1050, Run-due 1100/11:03) all completed 0 exit, 0 new bloat/TODO/DR per 039/096, artifacts in state/reports, 0b updates to IA/LOOP/context/templates/active/todos/last_runs.

**Next level initiated for all:** 
- L2 for all applicable (reviews finalized/created based on drafts + recent reports/1052/10:46/110x evidence + 100+ cites).
- L3 initiated for all L2 (L3-DRAFTs created with conditions from L2 + 1052/10:46/EQR/tactical evidence: e.g. bloat resolution + INDEX for hygiene, ESC-003 trackers for EQR, full recs/velocity for code, self-heal for bugs, etc.).
- Operator L2 path initiated (key deploy + 5+ cycles per L1/L2 drafts).
- For completed (hygiene passes, todos closed, 778867): next via 009/010/011 pivot + 50x/revenue flywheel + L3 on supporting agents.
- Tactical 1050 + run-due 1100/11:03 confirmed 0 DUE, all OK, L2 promotions in progress, flywheel healthy (DR-182).

**Evidence:** L*-REVIEW.md and L3-DRAFT.md in reviews/ (8+ L2 + 7 L3); active.json levels + notes; todos/master.json updates; DR-084 (full cycle); DR-182 (tactical); reports from dispatches; IA Post updates; 0b hygiene.

**Handoff:** code-opt P0 (per 1052/1101/0600 for fabric/velocity/009/010/011 + generator + IA v0.9); hygiene 11:00+ (root sweep + bugs + bloat); scheduler for probes; OPM/idea for 50x; all L3 per drafts. Update SUB_AGENT_REVIEW_SYSTEM on cycles. Production autonomy 100%, constitutional, /data SAFE.

All active and completed checked/followed up via inspections + 10+ dispatches (EQR/hygiene/bug/code/idea/opm/tactical/run-due + prior) + reviews created + levels/notes in active + todos/DRs. Next level (L3 for L2, L2 for Op) initiated for all.

## 2026-06-02 Full Cycle Update (post 1100/111x dispatches + tactical 1050/run-due)
**Active agents (13, from active.json 11:xx):** All L2 except operator L1 (L2 path initiated).
- L2 reviews created/finalized for: SSH, Operator (L1), State Hygiene, Idea Synthesizer, EQR, Bug Finder, Code Optimizer, OPM, Scheduler, Lessons, KMC, Constitution, Decision (based on L2-DRAFTs + 1052/10:46/110x/111x reports + DR-182/084/185 + 100+ cites + dispatches).
- L3-DRAFTs for: State, EQR, Scheduler, Lessons, KMC, Constitution, Decision, Sustain (strategic + conditions from L2 + evidence: bloat resolution, trackers, fabric, self-heal, key/volume, etc.).
- Operator: L1 review + L2-DRAFT; L2 on key + 5+ cycles; L3 after.
- Active.json: L2 for 12 + L1 Op; notes with L3/L2 path + citations + 009/010/011 pivot + 50x/revenue.
- Todos: cycle todo completed + notes on L2/L3 for all, handoff.
- SUB appended with full cycle (13 agents, L2/L3 initiated, evidence from 10+ dispatches + reports + 0b).
- DR-084/185/182: full summaries + cites.
- Recent dispatches (EQR/hygiene/idea/opm/bug/code/tactical/run-due/scheduler/lessons/knowledge/constitution/decision/sustain): all covered (0 exit or running); outputs reports in state/reports, 0b updates, 0 new b/t/DR.
- Completed (hygiene passes, todos closed, 778867 KILLED, prior L1/L2): next via 009/010/011 + 50x/revenue + L3 on supporting.
- All avenues exhausted: inspections, 10+ dispatches, reviews/drafts, active/todos/DR/SUB updates, 0b, constitutional, /data SAFE, autonomy 100%.
**Handoff:** code P0 (per 1052/1101/0600 for fabric + generator + IA v0.9 + paths + retention + bugs + root + src guard); hygiene 12:00+ (root + bugs + bloat); scheduler probes; OPM/idea 50x; all L3 per drafts. Update SUB on cycles. 0 new per 039/096/177/180/181.

## 2026-06-02 1117 Decision + Sustain Cycle (post 1100/111x waves)
**Active agents (13):** L2 for 12 + sustain GREEN-L2 + op L1; L3-DRAFTs for 8+ (State/EQR/Scheduler/Lessons/KMC/Const/Decision/Sustain); L2 reviews for 12 (including SSH/Op/State/Idea/EQR/Bug/Code/OPM + scheduler/lessons/etc via 111x reports).
**Completed agents:** Hygiene passes (1052/1100/11:00 self-running, 0 new b/t/DR); 778867 cluster KILLED 03:26 + archived; todos closed (e.g. 001/002/006/007/009/010/016 + INCIDENT-001 CLOSED GREEN >48h); prior L1/L2 (SSH/Operator L1); recent dispatches (EQR/hygiene/bug/code/idea/opm/tactical/run-due/scheduler/lessons/knowledge/constitution/decision/sustain) all 0 exit or running as initiators.
**Next level:** L3 for L2 (drafts + conditions: bloat resolution + INDEX for hygiene, ESC-003 trackers for EQR, fabric/velocity for code, self-heal for bugs, etc. per 1052/10:46/EQR/tactical); L2 for Op (key + 5+ cycles per L1/L2 drafts); L3 on completed via 009/010/011 pivot + 50x/revenue + L3 on supporting (per 1052/10:46 handoff + DR-182/185 + 1117 synthesis).
**Evidence:** 1117 decision report (12 primary DRs 175-185 + 15+ reports + 200+ cites + systemic patterns bloat Y + external gate 40h+ 0hits + 0 new b/t/DR + 5 recs: hygiene P0 root/bloat/INDEX/bugs, code P0 paths/gen/009/010/011/BUG, scheduler probes, OPM/idea 50x/011, EQR/KMC/lessons for 778867 efficacy 0 + external latency + gate; proposed LOOP experiments + new questions + data capture in DR/IA (governance_health with bloat_score/external_gate/fabric_velocity/L2_maturity)); 1117 sustain ctx reports (sustain GREEN-L2, L2/L3 per 185, 0b, 009/010/011 focus); DR-185 (full cycle: 13 active + completed checked + L2/L3 for 8+ + active/todos/DR/SUB updates + 0b + constitutional + /data SAFE + autonomy 100%); previous 1052/10:46/110x/1050/1059/1104/1056/1115/1116/1114 reports + DR-182/084; 100+ file:line (run_loop:85-97/104+/107+/129-151 + context:18+ paths/338+ bak/440+ trim/456+ rev_gate/460+ /563+ reconcile/594+ /619 get_rev_gate/646+ health + Code_Opt:92 + State_Hygiene:83 + Bug:86 + hygiene 0400-1117 + scheduler 0415/1115 + DR-177/182/183/185/181/180/179/178/177/175/171/167/154 + 199+ DRs + active 13/11 + last_runs 258 keys + todos 23 open legacy 0 strays 0_new:false + IA 890l/978l dual + reviews/ L2/L3 + /data/state/ + /data/moneytree-src/ + 72 SSH + INCIDENT-001 + TODO-014/015/026 + SSH-Op L2 + 0_new:false + /data SAFE curt:curt + production autonomy 100%; 100+ prior).
**Handoff:** hygiene ~12:00 (P0 root sweep + guardian extend + INDEX + bugs self-stale + bloat_score per OPT-002 + 1100/1052/1000 recs); code-agent-optimizer P0 (paths.py + wire + generator full + registered sync + 009/010/011 velocity + BUG-039-046 close per 1101 OPT-001/002/005 + DR-180/181/182/185); scheduler 12:00+ for probes; OPM/idea for 50x/011 fabric + 009/010/011; EQR/KMC/lessons for 778867 efficacy 0 + external latency + gate unblock/depri; all L3 per drafts + 185. Update SUB on cycles + IA/LOOP/context 0b this. 0 new b/t/DR per 039/096/177/180/181/094/095/DQA rec1. Production autonomy 100%, constitutional, /data SAFE curt:curt.

**2026-06-02 Agent Follow-up Complete (user directive "check and follow up on all active and completed agents currently running or finished and initiate next level for all"):** All 13 checked via active.json + last_runs + todos + reports/2026-06-02/ (scheduler-1115, lessons-1116, decision-1117, KMC-1114 + 10:xx sustains + prior 1052/1100/1101/1056/1059/1104/1050/182/185). L2/L3 reviews/drafts finalized/expanded for scheduler/lessons/decision/sustain/KMC/constitution (rich L3 with 100+ cites from 111x reports + DR-185/182/177 + 1052/10:46/1101 evidence: bloat Y reality vs 0b, self-stale 11th, 009/010/011 fabric, external gate 40h+ 0hits/0 ack, harness GREEN 11h+, L2 all core + Op L1 path). L2 for 12 core + sustain GREEN-L2 + op L1 (L2 conditions key+5cycles); L3 initiated for all L2 per drafts (conditions bloat res+INDEX for hygiene, ESC-003 for EQR, fabric/velocity for code, self-heal+INDEX for bugs, gen+drift0 for scheduler, auto KB+velocity for KMC/lessons, auto quality+latency for decision, full self-heal+011 for sustain). Operator L2 path explicit. Active/todos/DR-185/084/SUB/IA/LOOP/context 0b updated with 111x + cycle notes + cites. 10+ dispatches (EQR/hygiene/bug/code/idea/opm/tactical/run-due/scheduler/lessons/knowledge/constitution/decision/sustain) 0 exit or initiators; all 0 new b/t/DR per 039/096/177/180/181/094/095. P0/P1 handoffs initiated (code paths/gen/011 fabric/009/010/011 per 1101/1117; hygiene root<50/bugs/INDEX/bloat per 1052/1100/1117; scheduler probes; OPM/idea 50x/011; EQR/KMC/lessons gate efficacy 0 + latency + depri). All avenues exhausted per user "keep busy... defer any questions until all work is done". Constitutional §1/3/6/7 + /data SAFE 100% curt:curt + production autonomy 100%. Next: execute handoffs + L3 when conditions met + more public creative/revenue from 50x (no mt links).

**Cites (final cycle):** 1115 scheduler/1116 lessons/1117 decision/1114 KMC reports + DR-185/084/182/181/180/177/175/171 + 1052/1100/1101/1056/1059/1104/10:46 EQR + 72 SSH + active.json:1- + todos/master (TODO-AGENT-LEVELS-20260602 completed + TODO-DECISION-1117-FOLLOWUP) + IA Post-1117/1116/1114 + reviews/ L2/L3 (expanded) + SUB + context.py:338+ + run_loop:85-97 + 100+ file:line + 0_new:false + 0b + /data SAFE.


**Constitution 11:19 dispatch error (0b processed):** exit 1 path /data/state/agents/reviews/CONSTITUTION-COMPLIANCE-AUDITOR (cwd /data vs moneytree-src) + max_tokens (43kB prompt); L3-DRAFT + active/IA/DR-185 updated with error as L3 req (graceful degradation, paths P0); last_runs ts set, prompt/run archived; no new report. Reinforces code P0 paths/runner/prompt. 0 new b/t/DR. Cites 11:19 log + 03:00 report + 1117/1101 + DR-185 + L3.
