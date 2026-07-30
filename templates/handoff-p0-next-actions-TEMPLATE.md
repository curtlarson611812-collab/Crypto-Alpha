# P0 Next Actions — Handoff Bundle (IDEA-023 routing)

**Handoff ID**: {handoff_id}
**Prod reality**: {phase1_status}
**Bundle**: `{bundle_path}/`

## Immediate (post-sync)

1. Run `verification.sh` → expect PASS
2. `mt-dispatch --mode run-due` — confirm 0 DUE 11/11
3. `mt-dispatch --mode run-agent --agent state-hygiene-reviewer` — post-sync hygiene
4. `sudo chown -R curt:curt /data/moneytree-src /data/state /data/reports` if rsync from dev

## P0 SERVER_AUTONOMOUS (execute on Hetzner — do NOT pending/)

> IDEA-023: These advance server state directly via code-agent-optimizer, hygiene FREQ slots, mt-dispatch, or publish_server_resolution. Never route to Operator pending/.

{server_autonomous_items}

**Server execution paths**: `mt-dispatch --mode run-agent`, `code-agent-optimizer` @00:00, direct `organizer/context.py` edits, `publish_server_resolution` after close.

## P0 OPERATOR_REQUIRED (laptop / OperatorGrok / Computer Use)

> Only work needing eyes, ears, GUI, grim, CapCut, Notion real-dupe, human approval, or revenue gate.

{operator_required_items}

## Channel status

- Pending: {pending_count} | Responses: {responses_count}
- **0 pending + starvation is OK** when SERVER_AUTONOMOUS queue has work — advance server state first.
- Use `publish_ssh_instruction(..., force_laptop=True)` only for explicit operator override.

## Selective sync guidance

- Dev → prod: only if dev has newer post-{handoff_ts} changes
- Prod → dev: state/reports/decisions rich
- Use `{bundle_path}/` (supersedes prior bundle after review)
- Update `/data/state/sync-request-from-dev.json` from bundle snapshot after review

## References

{dr_references}