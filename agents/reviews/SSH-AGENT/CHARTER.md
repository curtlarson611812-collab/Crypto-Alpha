# SSH Agent — Charter

## Name
SSH Agent

## Purpose
Provide the MoneyTree system with a controlled, auditable, and restricted way to move instructions, state, and responses between the persistent Organizer running on the Hetzner server and the local development environment (and potentially other machines in the future).

## Primary Delivered Capability (as of 2026-05-30)
- Secure retrieval of pending instructions from the server to the local machine using a dedicated restricted SSH key.
- Ability for the local side to send responses or new instructions back to the server.
- All operations go through a forced-command handler on the server that severely limits what the key can do.

## Current Scope (Level 1)
- List pending instructions
- Fetch specific instruction files
- Acknowledge (archive) instructions after processing
- Basic response publishing from local → server

## Out of Scope (for Level 1 / early Level 2)
- General remote command execution on the server
- Arbitrary file transfer (rsync/scp of arbitrary paths)
- Running long-lived processes or interactive sessions
- Managing users, services, or infrastructure on the remote machine

## Risk Profile
Medium (current narrow scope) → High (if expanded to general remote execution without strong controls).

## Success Criteria for Current Phase
- The restricted key + handler model works reliably for instruction passing.
- The channel is actively used by both the server Organizer and local agents.
- Clear schema and process exist for instructions moving across this channel.

## Relationship to Other Agents
- Primary bridge between the server-side Organizer and the local Operator Agent.
- Will likely be used by the central Organizer to task the Operator Agent and receive results.

## Constraints
- Must use key-based authentication with strong restrictions (forced commands or equivalent).
- Must be auditable (all commands and file movements should be logged).
- Must not grant broad shell or file system access without additional explicit authorization layers.

---

**Status:** Initial Charter created 2026-05-30 alongside the Level 1 review.