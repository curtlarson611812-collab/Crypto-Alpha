# Bug Finder & Tracker — Level 2 Draft

**Agent:** bug-finder-tracker  
**Current Level:** Effectively Level 2 in practice (high-quality, grounded output)  
**Proposed Level:** Level 2 (Reliable) with expanded tracking authority

## Performance Summary
- Delivered first real code-aware deep scan post source sync.
- Identified multiple high-impact, systemic issues (path assumptions, IA drift, SSH handler gaps, etc.).
- Produced structured reports with citations and proposed fixes.
- Strong alignment with Constitution §6 (self-correction).

## Proposed Level 2 Authority

**Allowed (with mandatory logging + later review):**
- Open and track BUGs in a formal system.
- Propose specific code or process fixes for hygiene-related issues.
- Auto-notify relevant agents (Hygiene Reviewer, Code Optimizer, etc.) when patterns emerge.
- Maintain and update the central bug registry.

**Still requires explicit approval:**
- Any changes that touch core Organizer loop, high-risk agents (Operator, SSH), or production data.
- Anything with material blast radius.

## Success Metrics for Level 2

- Average time from bug discovery to proposed fix < 48h for in-scope items.
- >85% of reported bugs are accepted and actioned within one Organizer cycle.
- Maintains high citation quality and low false-positive rate.

## Conditions Before Full Promotion

- Formal bug schema + registry in state/ (or /data/state/bugs/).
- Integration with the new review system (bugs can trigger agent reviews).
- Clear handoff process to Code Agent Optimizer and State Hygiene Reviewer.

**Recommended by:** ServerGROK (2026-05-31)  
**Status:** Draft — ready for Organizer review
