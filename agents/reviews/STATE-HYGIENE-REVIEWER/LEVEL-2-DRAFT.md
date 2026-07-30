# State Hygiene Reviewer — Level 2 Draft (Broad Authority)

**Agent:** state-hygiene-reviewer  
**Current Level:** Level 2 in practice  
**Proposed Level:** Level 2 (Reliable) with broad hygiene authority

## Summary
This agent has repeatedly proven extremely high value through autonomous discovery and remediation of issues (admin surface restoration, path fixes, doc drift, etc.). Given the need for speed, we are granting it wide authority to fix problems and propagate documentation.

## Proposed Level 2 Authority (Broad)

**Allowed (with mandatory documentation + upstream propagation):**
- Fix any hygiene, path, import, configuration, or documentation issues across the codebase and state directories.
- Update documentation, READMEs, templates, and guides as part of fixes.
- Propagate fixes and learnings upstream (into AGENTS.md, LOOP.md, CONSTITUTION, review templates, etc.).
- Open and track hygiene-related issues.
- Make structural improvements that prevent recurring hygiene debt.

**Still requires explicit approval:**
- Changes that affect security models, payment flows, or high-risk agent permissions (Operator, SSH).
- Any change with material legal or financial exposure.

## Success Metrics for Level 2
- Measurable reduction in recurring hygiene issues over time.
- High percentage of fixes include upstream documentation updates.
- Admin surface, path correctness, and state hygiene remain GREEN with minimal human intervention.

## Controls That Remain
- All significant actions must produce a Decision Record or equivalent artifact.
- Periodic review by the Constitution and Decision Quality Auditors.
- Human override always available.

**Recommended by:** ServerGROK (2026-05-31) — Broad authority granted per explicit user directive.
**Status:** Draft — ready for implementation
