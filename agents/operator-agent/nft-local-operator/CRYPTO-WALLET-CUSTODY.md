# ACK mint wallet — server top-tier crypto security custody

**Policy:** The Base wallet that deploys/mints ACK is **not** a TUI/LLM-held key.  
It is created, stored, and used only by the **server crypto security agent** under spend caps and audit logs.

## Roles

| Role | Who | Notes |
|------|-----|-------|
| Key custody | Server crypto security agent | `~/.config/moneytree/base/ack-deployer.json` chmod 600 |
| Deploy / mint | `mtree_nft_operator.py` run **on server** with key loaded into process env for that call only | Crypto security agent |
| Fund | Owner | Top up **published address only** (never paste key) |
| Royalty recipient | Treasury `0xb4C94dccA295EbEfD64041e96039780190575D01` | Separate from deployer |

## Do not

- Create a second “throwaway” wallet for mainnet mint and treat it as production.
- Put private keys in channel JSON, chat, or flight-recorder transcripts.
- Run production `ack-launch` from laptop TUI with a chat-visible key.

## Funding (ladder batch-50)

1. Agent publishes **Base deposit address** only (channel / `ack-deployer-address.txt`).
2. Owner funds **≥ 0.10 ETH** on Base (badge + factory + **50 × 0.0015 = 0.075** mint + gas). Comfortable: **0.12 ETH** (= default `MTREE_SPEND_CAP`).
3. Agent confirms balance, then runs deploy/mint under spend cap.

Legacy mint×10 needed ~0.03 ETH; **do not underfund** for the new default batch of 50.

## Commands (server)

```bash
cd /data/moneytree-src/agents/operator-agent/nft-local-operator
# Key already in ack-deployer.json or MOLTSEA_PRIVATE_KEY for this process only
python3 mtree_nft_operator.py moltsea-badge
python3 mtree_nft_operator.py ack-launch --pause-after-mint \
  --base-uri "$(cat ~/.moneytree/nft/ack-v1/ipfs-base-uri.txt)"
# Manual:
# python3 mtree_nft_operator.py moltsea-deploy --ack --supply 500 --price 0.0015
# python3 mtree_nft_operator.py moltsea-mint --ack --qty 50 --price 0.0015
# python3 mtree_nft_operator.py post-deploy-ack
# python3 mtree_nft_operator.py ack-pause
```

## Royalty note

- Deployer wallet ≠ royalty recipient. Listing prices on OpenSea/Moltbook can be **higher than mint**.
- On-chain EIP-2981 may still pay **platform** (factory); OpenSea creator earnings → treasury is **owner** post-deploy step.

## Stream

`REV-CRYPTO-ACK-MOLTSEA-001` — primary mint revenue + secondary royalty tracking.
