# Agent Capability Keys (ACK) v1.1 — LocalOperator

Supersedes **MoneyTree Scout Gen-1** for new mints. **500** editions: 100 GENESIS + 400 STANDARD.

**v1.1 (2026-07-16):** Every manifest includes `agent_priority_directive` (imperative parser block). Genesis **1–100** ship on-disk age stubs at `manifests/seeds/NNNN.age` (`age-stub-v1.1`). Regenerate with `python3 generate_manifests.py` (writes seeds + 500 manifests + `agent_index.ndjson`).

**Ladder defaults (2026-07-18):** deploy supply **500** · mint price **0.0015 ETH** · first self-mint **qty 50** · `MTREE_SPEND_CAP=0.12` · post-deploy OpenSea+EIP-2981 · optional **pause** to hold mint closed.

## Premium unique art (imagine — required for production)

Procedural `generate_art_ack.py` is **fallback only**. Production uses **one image_gen per token**:

```bash
python3 batch_imagine_ack.py init-queue   # 500 unique AI prompts
python3 batch_imagine_ack.py status
# Parallel subs generate imagine-raw/NNNN-premium.png → composite → NNNN-ack-card.png
python3 batch_imagine_ack.py composite    # after raw drops
```

See **IMAGINE-BATCH-PLAYBOOK.md**. Samples: `ack_imagine_prompts.py --print 42`

## Build package (metadata + manifests; art via imagine)

```bash
cd /data/Projects/MoneyTree/agents/operator-agent/nft-local-operator
python3 ack_build_all.py
# smoke: python3 ack_build_all.py --limit 12
```

Output: `state/knowledge/moltbook-scout/nft-package-ack-v1/`  
(art/, metadata/, manifests/, collection.json)

## Agent buyer probe

```bash
python3 agent_ack_buyer_probe.py 15.0
```

## IPFS (AUTH-002)

```bash
# Preferred: JWT once in env or ~/.config/moneytree/ipfs/pinata.json
export PINATA_JWT='…'
python3 pin_ack_ipfs.py
# Or after Pinata web UI folder pin:
python3 pin_ack_ipfs.py --set-cid YOUR_CID
# Production ACK: server Kubo pins ipfs-stage/ (see SERVER-ACK-PIN-AND-DEPLOY.md)
```

Writes `ipfs-base-uri.txt` (package + `~/.moneytree/nft/ack-v1/` + server path) and regenerates manifests/metadata.

## Wallet custody

**Server top-tier crypto security agent** holds the deployer key. Local `wallet-init` is refused for production unless `MTREE_ALLOW_LOCAL_WALLET=1`. See **CRYPTO-WALLET-CUSTODY.md**. Owner funds the **published Base address** only (≥ **0.10 ETH** for batch-50).

## EIP-2981 + OpenSea post-deploy

```bash
python3 verify_eip2981.py --factory-only          # pre-deploy
python3 post_deploy_ack.py --collection 0x…       # post-deploy: EIP-2981 + OpenSea md + pause probe
# or via operator:
python3 mtree_nft_operator.py post-deploy-ack --collection 0x…
```

Moltsea collections **do** implement EIP-2981. Factory default today ≈ **10%** to platform receiver — **WARN** vs treasury `0xb4C94…` / 750 bps policy. OpenSea creator earnings must be set manually to **7.5% → treasury** (checklist in `POST-DEPLOY-OPENSEA.md`). **List price can (should) be higher than mint price.**

## On-chain (Moltsea) — server crypto agent

```bash
python3 mtree_nft_operator.py sync-ack
python3 mtree_nft_operator.py moltsea-badge

# Preferred one-shot (deploy 500 + mint 50 + post-deploy + optional pause):
python3 mtree_nft_operator.py ack-launch --pause-after-mint

# Manual:
python3 mtree_nft_operator.py moltsea-deploy --ack --supply 500 --price 0.0015
python3 mtree_nft_operator.py moltsea-mint --ack --qty 50 --price 0.0015
python3 mtree_nft_operator.py post-deploy-ack
python3 mtree_nft_operator.py ack-pause          # hold public mint closed if authorized
# later ladder batch:
python3 mtree_nft_operator.py ack-unpause
python3 mtree_nft_operator.py moltsea-mint --ack --qty 50
python3 mtree_nft_operator.py ack-pause
```

### Hold mint closed / owner-only

- Sample Moltsea collections expose **`pause()`** — best available gate (not true owner-only mint).
- No reliable `ownerMint(tokenId)`; IDs are sequential.
- Probe after deploy: `node moltsea/collection_controls.mjs probe $CA` → `signer_can_pause_static`.

Mint checklist: `state/knowledge/moltbook-scout/nft-package-ack-v1/MINT-READY-CHECKLIST.md`  
Treasury stream: **REV-CRYPTO-ACK-MOLTSEA-001**.

Design spec: `docs/superpowers/specs/2026-07-17-agent-capability-keys-nft-design.md`
