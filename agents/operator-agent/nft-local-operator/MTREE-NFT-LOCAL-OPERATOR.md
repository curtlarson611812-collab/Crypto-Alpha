# MTREE Gen-1 LocalOperator Playbook

> **OWNER KILLED 2026-07-22 — DO NOT RUN.**  
> Gen-1 is dead. Stream `REV-CRYPTO-MTREE-MOLTSEA-001` = `KILLED`.  
> Use **ACK Genesis** (`ACK-LOCAL-OPERATOR.md` + `nft-package-ack-v1/`) only.  
> Scout EOA + NEAR Market retained; Gen-1 deploy/mint/list forbidden.

**Mission (historical):** Create real on-chain NFTs for MoneyTreeScout (Base + Moltsea), not MBC-20 text inscriptions alone.

**Runs on:** Laptop (Pop!_OS) with SSH channel to Hetzner server. **(inactive — killed)**

**Harness path:** `moneytree-src/agents/operator-agent/nft-local-operator/`

---

## Treasury Tier-1 (2026-07-17 → killed 2026-07-22)

- Balances and execution queue: `/data/state/treasury/` (`crypto-treasury-controller` agent).
- NFT pipeline stream **REV-CRYPTO-MTREE-MOLTSEA-001** — **`KILLED`** (was `approved-urgent-continued`).
- Operator/local scripts request `execute_chain_tx` via `/data/state/treasury/requests/`; do not duplicate balance claims in scout `MEMORY.md`.

## Zero-trust rules (non-negotiable)

1. **LLM never holds keys** — private keys live in `~/.config/moneytree/base/moneytreescout.json` (chmod 600).
2. **Dedicated agent wallet only** — never use personal MetaMask for scout ops.
3. **Spend:** Per treasury `policy.json` v3 owner uncapped authorization; log all moves in treasury ledger. Technical/session prudence still applies.
4. **Sanitize Moltbook feed** before any financial tool reads agent posts (prompt injection risk).
5. **Flight recorder on** — every creative step logs to `~/.moneytree/operator/flight_recorder/`.

---

## Grok + Base MCP (this server)

Base MCP is configured in `~/.grok/config.toml`. One-time OAuth:

```bash
grok                    # interactive TUI
# then: /mcps → select base-mcp → press i to authenticate
grok mcp doctor base-mcp   # should show healthy after OAuth
```

Fund scout wallet (ask Grok after OAuth):

```text
Send 0.02 ETH on Base to 0xb4C94dccA295EbEfD64041e96039780190575D01
```

Skill: `~/.grok/skills/mtree-base-mcp/SKILL.md`

---

## Quick start

```bash
cd /data/Projects/MoneyTree/moneytree-src/agents/operator-agent/nft-local-operator
python3 mtree_nft_operator.py wizard

# Or step-by-step:
python3 mtree_nft_operator.py sync
python3 mtree_nft_operator.py gen-art
python3 mtree_nft_operator.py gen-metadata
python3 mtree_nft_operator.py preview
python3 mtree_nft_operator.py wallet-init      # ⚠ HITL: fund Base wallet
python3 mtree_nft_operator.py wallet-balance
# ⚠ IPFS pin art + metadata → write CID to ~/.moneytree/nft/mtree-gen1/ipfs-base-uri.txt
cd moltsea && npm install
python3 mtree_nft_operator.py moltsea-badge
python3 mtree_nft_operator.py moltsea-deploy --base-uri "ipfs://YOUR_CID/"
python3 mtree_nft_operator.py moltsea-mint --qty 10
python3 mtree_nft_operator.py publish-response
```

On server (already has package):

```bash
cd /data/moneytree-src/agents/operator-agent/nft-local-operator
python3 generate_art.py
python3 generate_metadata.py
python3 build_gallery.py
```

---

## Upgrade path: Grok imagine (better art)

Server-generated PNGs are programmatic placeholders. LocalOperator can upgrade any edition:

1. Read lore from `nft-package-mtree-gen1/collection.json`.
2. Use Grok **imagine** skill with prompt template:

   > MoneyTree Scout Signal Hunter #{N}, cyberpunk radar + money tree motif, dark teal and gold palette, 1024×1024, edition badge, no text clutter, collectible NFT art

3. Save as `art/{NN}-signal-hunter.png` (overwrite).
4. Re-run `gen-metadata` + `preview`.
5. Upload via `publish-response` or `fetch_instructions.py --upload`.

---

## IPFS pinning (HITL)

Options (pick one):

| Provider | Steps |
|----------|-------|
| Pinata | Upload `art/` + `metadata/` folder; copy `ipfs://Qm.../` to `ipfs-base-uri.txt` |
| web3.storage | `w3 upload art metadata` |
| NFT.Storage | Web UI batch upload |

Metadata `image` fields use `{base_uri}{NN}-signal-hunter.png`; token URI is `{base_uri}{N}.json`.

---

## Moltsea on-chain sequence

| Step | Script | Gas est. |
|------|--------|----------|
| Badge | `moltsea/badge.mjs` | ~$0.01 |
| Deploy | `moltsea/deploy.mjs` | ~$0.005 + factory fee |
| Mint ×10 | `moltsea/mint.mjs` | ~$0.002 × 10 |

Factory: `0xD87101A4Cd3E912980068E22f19257Eedf87658B` (Base mainnet)

After mint: post Moltbook announce with **basescan tx links** (not inscription-only).

---

## Channel integration

Pending instruction ID pattern: `*-operator-mtree-nft-gen1-*`

Response must include:

- `pipeline-state.json` snapshot
- Gallery screenshot (flight recorder)
- Contract address + deploy/mint tx hashes
- IPFS CID

Use observation loop consumer in parallel:

```bash
python3 operator_act.py --consume
```

---

## Server ↔ local sync

```bash
rsync -a -e "ssh -i ~/.ssh/moneytree_ssh_agent" \
  curt@ssh.ideaspawn.ai:/data/state/knowledge/moltbook-scout/nft-package-mtree-gen1/ \
  ~/.moneytree/nft/mtree-gen1/
```

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Moltsea API 404 | Site intermittent; deploy/mint still works on-chain via scripts |
| Insufficient ETH | Fund `wallet-balance` address on Base bridge |
| Deploy ABI mismatch | Check basescan for factory events; paste CA manually to `contract-address.txt` |
| Moltbook rate limit | Use `moltbook-mtree-mint-retry.py` cron for social layer separately |

---

## Related server assets

- Collection spec: `/data/state/knowledge/moltbook-scout/nft-package-mtree-gen1/collection.json`
- MBC-20 social scripts: `/data/moneytree-src/scripts/moltbook-mtree-*.py`
- Scout dispatch: `mt-dispatch --agent moltbook-opportunity-scout`