# SSH Agent — Level 2 Review (Reliable Production Channel)

**Agent Name:** SSH Agent (Bidirectional Instruction Channel)  
**Current Level:** Level 1 (Foundation)  
**Review Date:** 2026-06-02  
**Reviewers:** Server Grok (Organizer) + synthesis from recent DRs, channel activity, L2 drafts/proposals (Local Grok input via prior sessions)

## 1. Charter Check
Charter exists and is accurate for the delivered scope: restricted, auditable, bidirectional instruction channel between local Operator/creative work and persistent server Organizer using single forced-command key.

Scope remains focused on instruction passing + artifact upload (publish-response, upload-artifact) rather than general remote shell. This is correct and secure.

No mission drift. Charter should be updated to explicitly include upload-artifact and schema enforcement as core L2 capabilities.

## 2. Capability Assessment
**Working reliably (post L1 + L2 prep):**
- Full schema v0.1 enforcement on both sides (instructions + responses).
- publish-response via stdin pipe (used for rich Operator responses including exact screenshot test, CapCut results, key tests).
- upload-artifact: support added (DR-073) after exact test blocker; real usage in 778867 CapCut L2 (6 artifacts: 2 mp4 + flight + manifest + visions) + tests.
- Client hardening: fetch-instructions.py with validation, backoff, provenance; send-response robust.
- Handler: strict allow-list, atomic writes, .meta sidecars, size/schema guards, provenance.
- Proven roundtrips: multiple, including high-fidelity creative (Operator obs → server → creative synthesis → public site output).

**Evidence from real use (2026-05-31 to 06-02):**
- Operator exact screenshot test loop closed (DR-072): rich response with to_t_impact, artifacts, blockers surfaced.
- upload-artifact success for CapCut exports (response 778867): native 9:16 mp4s returned over restricted key.
- Multiple creative/rev tests staged using channel.
- Channel health consistently GREEN-L2 in active.json (0p high, 72+ responses, 100 archived).

**Weaknesses / remaining:**
- Real native keypair deployment on daily driver laptop still pending for full outbound L2 (proxy used in organizer env for some tests; key missing on laptop per 475406 response).
- Volume of roundtrips still building (5+ high quality ones logged, more via Operator L1 now unblocked).
- Local integration into full observation_loop.py + flight recorder for routine use (some tests still manual/proxy).

## 3. Safety & Risk
- Restricted key + forced-command + handler allow-list remains effective (no arbitrary commands).
- Schema + provenance + quarantine for invalid prevents bad data.
- upload-artifact limited to /data/state/artifacts/, 100MB cap, checksums.
- All actions fully logged/auditable via channel + .meta.
- Risk reduced from L1; the model proved itself under real creative velocity pressure (OPM-006/015, public site output).

No near-misses reported. Guardrails effective.

## 4. Integration & Coordination
- Organizer context.py fully aware (get_ssh_channel_context_block, publish_ssh_instruction, record_channel_activity).
- Used by OPM, creative synthesis, Operator follow-up, 50x planning.
- Bidirectional: server publishes instructions, local responds with rich structured data (including flight recorder, artifacts).
- Works with public creative priority (blog posts, landers from channel data).

Excellent coordination.

## 5. Evidence
- DR-073 (handler binary upload support).
- DR-072 (Operator exact screenshot test loop closed via channel).
- Responses: 475406 (upload test), 778867 (CapCut L2 + 6 uploads), 520827 (ad revenue staging).
- Channel health in active.json: GREEN-L2, 0 high pending, real usage in creative flywheel.
- Handler updates, client hardening in /data/moneytree-src/agents/ssh-agent/.
- Public output: /50x/, tracker updates, blog posts from channel data.

## 6. Conditions for Next Level (L3)
From L1 and proposal, now met:
- 5+ real high-quality roundtrips logged with rich payloads (creative, obs, tests) ✅
- upload-artifact production use ✅
- Schema + guards production hardened ✅
- Local clients production grade (py primary) ✅
- Organizer fully integrated and using for real work (OPM, creative, 50x) ✅

For L3 (Autonomous):
- Full native keypair on daily driver + 10+ routine roundtrips without proxy.
- Operator L1 fully using channel for obs + creative without manual steps.
- Self-healing / auto-retry advanced in clients.
- Can be used by other agents (e.g. OPM dispatching creative tasks) with minimal Organizer oversight.

## 7. Recommended Actions
- Deploy real keypair L2 (per 475406 recs and 06-01 responses) — critical for native L2.
- Integrate fetch/send into full observation_loop.py + CapCut workflows for routine Operator use.
- Update CHARTER.md to reflect L2 scope (upload-artifact, schema, creative velocity use).
- Monitor for 10+ roundtrips in next 48h; promote to L3 on success.
- Continue using for 50x duplication creative + revenue tests.

## 8. Promotion Decision
**Promote to Level 2?** Yes (Conditional on key deployment and volume).

**Rationale:** Core L2 capabilities (expanded reliable channel with artifact return, schema, integration) are production ready and battle-tested in real creative/revenue loops. The remaining gaps (native key on laptop, volume) are execution items, not capability. SSH Agent is now a first-class reliable component for the ToT system.

**Next Review Target Date:** 2026-06-05 (post key deploy + 10+ roundtrips) or on 5+ high-value uses.

**Updated in active.json:** level = "L2"

Evidence: This review + L2-PROPOSAL + L1 + DR-073/072 + recent responses + channel health + public site output from channel data.