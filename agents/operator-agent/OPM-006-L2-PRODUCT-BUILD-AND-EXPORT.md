# OPM-006-L2-PRODUCT-BUILD-AND-EXPORT

**Milestone ID**: `OPM-006-L2-PRODUCT-BUILD-AND-EXPORT`  
**Status**: P0 — blocked downstream work until complete  
**Owner**: Operator Agent (local daily-driver)  
**Server coordination**: `notion-market-intelligence-scout` + substance backlog SSOT  
**Supersedes**: Scout screenshot pending `511307` (blocked, not archived)

## Ground truth (2026-06-20)

- **v1.0 zip** (`opm006-notion-ai-pack-v1.0.zip`) = markdown build specs + checklists, **not** importable product.
- **14 min dupe** = human/Operator clicking through Notion UI per checklist — not file import.
- **Laptop Notion** = case A (blank). Prior "5/5+ COMPLETE" = harness/spec flights; honest product state is pre-build.
- **Buyer deliverable** = duplicate link(s) from a built workspace — not mystery zip.

## Ladder (do not skip rungs)

```
BUILD → PRODUCTIZE → MARKET
  1        2            3
```

| Rung | What | Output |
|------|------|--------|
| **1 BUILD** | Autonomous build in notion.so from setup guides | Filled, linked workspace |
| **2 PRODUCTIZE** | Share → duplicate as template; record URLs | `opm006-product-manifest.json` |
| **3 MARKET** | Grim screenshots, CapCut, SSH response | `l2-20260620-scout/` + videos |

**Pending `511307` is rung 3 only** — stay queued, do not archive until rung 1–2 done.

## Prerequisites

- [ ] Local Operator L2 loop healthy (observation_loop / operator_act, flight recorder, SSH key)
- [ ] Firefox can stay on notion.so (unattended OK)
- [ ] Setup guides synced: `/data/state/knowledge/opm-006/setup-guides/`
- [ ] Template specs: unzip `opm006-notion-ai-pack-v1.0.zip` → `templates/*.md`
- [ ] **Sales OS spec** (SUB-008): `/data/state/knowledge/opm-006/setup-guides/sales-os.md` (new; split from Affiliate)

## Rung 1 — BUILD

**Workspace name**: `MoneyTree OPM Scout 20260620` (or revive owner test ws if preferred)

**Build order** (flight-record each template; ~14 min target each):

1. Revenue Ledger — `setup-guides/revenue-ledger.md` + `templates/revenue-ledger.md`
2. Client OS — `client-os.md`
3. Client Delivery — `client-delivery.md`
4. Content Engine — `content-engine.md`
5. AI Workflows — `ai-workflows.md`
6. Second Brain — `second-brain.md`
7. Productivity OS — `productivity-os.md`
8. Affiliate OS — `affiliate-os.md`
9. **Sales OS** — `sales-os.md` (NEW; pipeline split from affiliate)

**Fill sample data** (consistent across templates):

- MRR ~$12 (or lander $78 if aligning marketing — pick one SSOT)
- 3 clients @ 78% onboarding
- Affiliate payout $3.75
- 4–5 transactions linked across Revenue / Client / Affiliate

**Mechanical path**: Firefox → notion.so → checklist steps (focus, click, type, servo/duplicate UI) — `servo_duplicate_db` = find Duplicate in UI, not import zip.

**Artifacts per template**: flight `actions.jsonl`, before/after grim PNG optional during build.

## Rung 2 — PRODUCTIZE

For **hub page** (and optionally each template root):

1. Notion → Share → Share to web → **Allow duplicate as template**
2. Copy public duplicate URL
3. Write manifest:

```json
{
  "schema_version": "1.0",
  "workspace": "MoneyTree OPM Scout 20260620",
  "built_at": "ISO8601",
  "duplicate_links": {
    "hub": "https://www.notion.so/...",
    "revenue-ledger": "...",
    "client-os": "...",
    "client-delivery": "...",
    "content-engine": "...",
    "ai-workflows": "...",
    "second-brain": "...",
    "productivity-os": "...",
    "affiliate-os": "...",
    "sales-os": "..."
  },
  "notes": "Primary buyer deliverable = hub link; per-template links optional"
}
```

**Save to**:

- Local flight dir
- Upload: `/data/state/artifacts/opm006-product-manifest.json`
- Server public stage (post-unlock wiring): `/data/public/products/ai-notion-opm006-v2.1/`

**Gap to wire later**: scripted "Share → duplicate link → manifest" (creative flow ends at prose today).

**Not buyer deliverable**: Markdown/HTML export zip (archive only).

## Rung 3 — MARKET (pending 511307)

Only after manifest exists with live duplicate link(s):

1. Execute scout screenshot batch → `/data/moneytree-src/public-site/ai-notion/assets/l2-20260620-scout/`
2. SUB-014: 60s micro-demo or 5min pack tour (778867 CapCut kit)
3. SUB-028: AI prompt node hero frame (vs Better Creating)
4. Rich SSH response: `response-to-2026-06-20T01-11-38-opm-006-real-notion-screenshots-batch-511307.json` status **success**
5. Archive pending 511307

## Success criteria

- [ ] Owner never manually touches Notion for this milestone
- [ ] `opm006-product-manifest.json` with ≥1 working duplicate link
- [ ] 8+ Sales OS templates built and cross-linked
- [ ] Scout assets in `l2-20260620-scout/` with manifest
- [ ] ≥1 CapCut micro-demo uploaded

## Server waits on

- Duplicate URLs before unlock/lander "one-click" copy goes live
- Screenshot paths before replacing lander dashed placeholders
- No fake GREEN on OPM-006 product-ready until manifest lands

## References

- Guides SSOT: `/data/state/knowledge/opm-006/`
- v1.0 pack: `/data/public/products/ai-notion-opm006-v1.0/opm006-notion-ai-pack-v1.0.zip`
- Blocked response: `response-to-...-511307.json`
- New pending: `opm-006-l2-product-build-and-export`