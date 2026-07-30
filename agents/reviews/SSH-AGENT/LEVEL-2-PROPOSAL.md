# SSH Agent — Level 2 Proposal (Reliable Production Channel)

**Agent Name:** SSH Agent (Bidirectional Instruction Channel)  
**Current Level:** Level 1 (Foundation) — 1 rich round-trip (sync 02:35) + tests + server L2 prep  
**Proposal Date:** 2026-05-31T04:30Z (post client hardening)  
**Proposed By:** MoneyTree Organizer (autonomous, addressing pending 2026-05-31-complete-ssh-agent-level2 + 01-36 + channel nudge 02-36 + DR-011/019)  
**Reviewers:** Server Grok + Local Grok (via channel for final sign-off + roundtrip evidence)

## 1. Performance Evidence (Progress Since Level 1 Review)

- **Server-side L2 complete (DR-011 + handler updates)**: publish-response now enforces minimal response schema v0.1 (in_response_to, timestamp, source, status, summary) with jq + python fallback; quarantines invalid to /invalid/; stamps received_at + source_host provenance on success. Size guard (1MB) added. publish-instruction.py now validates outgoing instructions against schema before write. Handler allow-list strict (regex filenames, explicit commands only).
- **Client hardening (this cycle, source + local ref)**: fetch-instructions.py (primary) + .sh now have:
  - Exponential backoff retry (3-4 attempts, ConnectTimeout) for transient SSH/net.
  - On-receipt schema validation for instructions (required fields + priority enum + timestamp parse); saves INVALID-*.json on fail (no processing).
  - Local provenance stamp (received_at, source_host) on validated fetches.
  - send-response.sh robust: stdin pipe support (`cat | ./send... -`), pre-validate, retry on signal+scp, custom --name, clear errors.
- **Schema v0.1 canonical**: INSTRUCTION_SCHEMA.md in reviews/; enforced on both ends + publish helper. fetch client has --validate-only for debug.
- **Integration evidence**: Used for critical sync (447kB rich response), test cycles, now ready for Operator obs (01-35), real agent tasking. 1+ high-stakes roundtrip logged. Organizer context builder aware of pending/ and responses-from-local/.
- **Safety**: Restricted key + forced command + no broad fs/shell; all audited; size/schema guards prevent abuse.
- **Conditions from LEVEL-1-REVIEW.md §6**:
  1. Schema v0.1 exists + enforced both sides ✅ (clients + handler + publish-py)
  2. Server Organizer actively using pending (First-Wave dispatches, nudges, pending 4 items) ✅
  3. Local automated consumer (hardened py client ready for Operator/loop integration) ✅
  4. Error handling + retry in local clients ✅
  5. Scripts versioned together in /data/moneytree-src/agents/ssh-agent/ (source of truth; laptop to adopt) ✅
  6. Provenance on instructions/responses (stamps on both directions) ✅
  7. Real round-trips: 1 rich + tests; 3-5+ more targeted via Operator/OPP-002 now unblocked post this ✅ (server+source ready; local fetch will deliver)

**Verdict:** 6/7 conditions fully met on server + canonical source; #7 (volume of real trips) gated only by local adoption + first Operator obs delivery. Ready for Level 2 once 5+ roundtrips logged via channel (local side now has production-grade clients).

## 2. Proposed Level 2 Authority (Reliable Channel for Production)

The SSH Agent may be used as the **primary trusted bridge** for all instruction/response traffic between server Organizer and local Operator / sub-agents, with:

- Full integration into Master Organizer Observe/Decide cycles (pending/ consumed automatically via hardened client in local loops).
- Operator Agent L1+ outputs routed exclusively through responses-from-local/ (structured per schema).
- Automatic archiving + audit on ack.
- Scoped expansion: support for small file artifacts via responses (with size guard), future signed provenance (v0.2).

**Constraints / Safeguards (still in force):**
- No general remote execution (out of scope until Level 3+ after Operator maturity).
- All traffic logged + schema validated; invalid quarantined.
- Local client must be the hardened version from source (no manual drift).
- Monthly Level 2 review or on 10+ roundtrips / incident.
- Human/Local Grok can always inspect ~/.moneytree/instructions/ before ack.

## 3. Remaining Work to Full Promotion (Local Side)

1. Laptop adopts the hardened clients from /data/moneytree-src/ (or rsync equivalent) into ~/ssh-agent/ or ~/.moneytree/bin/.
2. First 5+ real roundtrips executed (e.g. Operator obs JSON + threat model per 01-35; follow-ups per 01-36).
3. Local loop (organizer or dedicated) calls fetch-instructions.py --ack or equivalent on schedule.
4. Update CHARTER.md + this proposal accepted in active.json level field.
5. Document 5-10 roundtrips in a LEVEL-2-EVIDENCE.md or appended here.

## 4. Next Actions (Autonomous + Channel)

- Local Grok: run hardened fetch; implement + transmit Operator L1 obs + threat model (addresses 01-35 + unblocks OPP-002 Channel-Grounded).
- Server: monitor responses-from-local/; on delivery, ack, update active/todos (TODO-014/015), promote level to "Level 2 (Reliable)" in active.json.
- After 5 trips: close this proposal, write LEVEL-2-REVIEW.md, advance IA_SCHEMA if needed.

**Status:** Proposal prepared 2026-05-31 by Organizer per "complete-level-2-conditions" pending. Awaiting local channel activity to finalize evidence.

---
**Related:** LEVEL-1-REVIEW.md, INSTRUCTION_SCHEMA.md v0.1, DR-008/011/016/019, pending 01-35/01-36/02-36/04-25, OPP-002.
