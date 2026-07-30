# SSH Agent — Level 2 Draft (Reduced Restrictions)

**Agent:** ssh-agent  
**Current Level:** Level 1 (Foundation)  
**Proposed Level:** Level 2 (Reliable) with significantly expanded command surface

## Summary
The SSH Agent has proven the restricted command model works reliably. Given explicit trust in the system and the need for speed, we are moving to a model with broader capabilities while maintaining auditability.

## Proposed Level 2 Scope (Expanded)

**Allowed (with mandatory logging + provenance):**
- Execute a wide range of commands on the Hetzner server (including package installs, service management, git operations, file operations, etc.).
- Rsync / scp files between authorized machines (local ↔ server).
- Publish and retrieve instructions/responses through the dedicated channel directories.
- Run diagnostic and maintenance commands.
- Limited ability to act on the local machine from the server side when explicitly tasked (via reverse tunnel or similar, with human notification).

**Still gated / requiring extra approval:**
- Destructive operations on production data or services (e.g., mass deletes, database drops, production credential changes).
- Any action that would affect billing, external accounts, or legal exposure without explicit sign-off.
- Broad outbound network actions from the server.

## Rationale for Reduced Restrictions
- The dedicated key + handler model already provides strong auditability.
- The user has explicitly stated high trust in the system ("trusting yourself").
- Throughput is currently a priority ("full throttle", "move things along more quickly").
- The channel has been battle-tested with real instruction passing.

## Success Metrics for Level 2
- Can reliably execute the majority of common Organizer tasks (file ops, service management, git, diagnostics) with <5% failure rate over 50+ attempts.
- Round-trip time for instruction → execution → response is fast enough to support high-velocity work.
- All actions remain fully logged and attributable.

## Controls That Remain
- All actions still go through the (now more capable) handler for logging.
- High-risk commands can still be individually gated or require confirmation via the channel.
- Human override always available.

**Recommended by:** ServerGROK (2026-05-31) — Reduced restriction approved per explicit user directive.
**Status:** Draft — ready for implementation
