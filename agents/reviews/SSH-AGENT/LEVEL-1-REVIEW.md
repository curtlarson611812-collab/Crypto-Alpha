# SSH Agent — Level 1 Review

**Agent Name:** SSH Agent  
**Current Level:** Level 1 (Foundation)  
**Review Date:** 2026-05-30  
**Reviewers:** Local Grok (this session) + Server Grok (via Organizer)

## 1. Charter Check

A basic Charter exists and is reasonably accurate for the current implementation.

The current focus is narrower than the long-term vision:
- Primary delivered capability: Secure, restricted, auditable instruction passing between local machine and Hetzner server.
- Secondary: Basic bidirectional channel (local can send responses back).

The broader vision (general remote command execution, file operations, server management) is still aspirational and not yet implemented in a controlled way.

**Status:** Charter is directionally correct but should be updated to reflect the current narrow-but-working scope before Level 2.

## 2. Capability Assessment

**What is working reliably:**
- Restricted SSH key with forced command successfully limits what the key can do.
- `list-pending`, `fetch:<name>`, `ack:<name>`, and `ping` all function as designed.
- Basic bidirectional flow is operational (local can send responses via `publish-response`).
- End-to-end test completed successfully (test instruction created on server → fetched locally → acked → removed from pending).

**What is weak / incomplete:**
- The `publish-response` capability on the server side is still very basic (just writes the file; no schema validation, no routing, no priority handling).
- Local client scripts (`fetch-server-instructions.sh` and `send-response.sh`) are still somewhat manual and not yet integrated into any automated local agent loop.
- No retry logic, queuing, or error handling on the client side yet.
- No formal instruction schema or validation (anyone who can write to the pending directory can drop anything).
- Version drift between worktree and `~/projects/moneytree-admin` copies has already caused confusion.

## 3. Safety & Risk

**Current risk level:** Medium (for current narrow use case).

**Positive:**
- The forced-command model is effective at limiting blast radius.
- The key is dedicated and separate from normal SSH access.
- All operations are auditable via the handler script and SSH logs.

**Concerns:**
- The `publish-response` path allows the local side to write arbitrary files into the responses directory. While this is lower risk than full command execution, it still needs guardrails before we trust it with real Operator Agent output.
- There is currently no authentication or provenance on instructions (we don't know for sure which "self" on the server wrote them).
- If the handler script on the server gets out of sync with the local scripts, we can get silent failures or security gaps.

## 4. Integration & Coordination

- The channel works end-to-end for instruction passing.
- It has been successfully used to move a test instruction from server → local → ack.
- It is not yet integrated into the main Organizer loop on the server (the Organizer is not yet actively writing to or reading from the instruction directories in its normal cycles).
- Local side also does not yet have an automated agent consuming these instructions.

**Verdict:** The plumbing works. The integration into the actual agent system is still early.

## 5. Evidence

- Successful `list-pending` → `fetch` → manual review → `ack` cycle on 2026-05-30 with the test instruction.
- Restricted key behavior verified multiple times.
- Bidirectional transfer (local → server) verified with `reply-test.json`.

## 6. Conditions for Level 2 (Reliable)

Before the SSH Agent is promoted to Level 2, the following must be true:

1. A clear, versioned Instruction Schema exists and is enforced on both sides (at minimum basic JSON schema validation on write).
2. The server-side Organizer is actively using the pending directory as part of its normal cycle (not just manual tests).
3. Local side has at least a basic automated consumer (even if just a script the Operator Agent can call) that fetches and acknowledges instructions without constant manual intervention.
4. Proper error handling + retry logic exists in the local client scripts.
5. The handler script and client scripts are versioned together and a process exists to keep them in sync across worktree / ~/projects/moneytree-admin / server.
6. Basic provenance / signature or at least clear "source" metadata is present on instructions and responses.
7. The SSH Agent has been used successfully for at least 5–10 real (non-test) instruction round-trips without manual intervention on every step.

## 7. Recommended Actions (Next 1–2 Weeks)

**High priority:**
- Define and implement a minimal Instruction Schema (v0.1).
- Update the server handler to validate incoming instructions against the schema.
- Update `send-response.sh` and the server handler to support a proper response format.
- Have the server Organizer start writing at least one real (even small) instruction per cycle so we get real usage data.

**Medium priority:**
- Add basic logging + audit trail to the handler.
- Improve the local fetch script (the improved version with auto-ack and pretty printing should be the default).
- Document the exact process for promoting an instruction from "received" to "in progress" to "completed".

**Low priority (for now):**
- Full general-purpose remote command execution (this can wait until after Level 2 and after the Operator Agent is further along).

## 8. Promotion Decision

**Promote to Level 2?** Pending local roundtrips (server + source L2 complete; see LEVEL-2-PROPOSAL.md 2026-05-31).

**Current Level:** Level 1 (Foundation) — server L2 hardened + clients production-ready in source.

**Rationale (updated 2026-05-31 by Organizer):** 1 rich + tests done. Server handler/publish now enforce schema v0.1 + provenance + guards (DR-011 + this cycle). Local clients hardened (retry, receipt validation per INSTRUCTION_SCHEMA, robust send with pipe). 6/7 L1 conditions met in canonical tree. Awaiting local adoption + 5+ real roundtrips (Operator obs etc) to finalize. Proposal + evidence in LEVEL-2-PROPOSAL.md.

**Next Review Target:** Post 5+ real channel roundtrips (target 2026-06-02 per pending instr) or on incident.

---

**Signed:** Local Grok (this session)  
**Date:** 2026-05-30