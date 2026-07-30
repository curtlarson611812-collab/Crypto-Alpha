# ACK Premium Imagine Batch

Each of **500** NFTs gets a **unique** `image_gen` prompt (20 AI motifs × styles × materials × family scenes).

## Setup

```bash
cd agents/operator-agent/nft-local-operator
python3 ack_imagine_prompts.py --print 42    # preview one prompt
python3 batch_imagine_ack.py init-queue
```

Queue: `state/knowledge/moltbook-scout/nft-package-ack-v1/imagine-queue.jsonl`

## Generate — **preferred: grok-4.5 yolo headless**

One `grok -p` job per token with `image_gen` (unique prompt from queue):

```bash
cd agents/operator-agent/nft-local-operator
./run-ack-imagine-yolo.sh 1 100 3    # Genesis, concurrency 3
./run-ack-imagine-yolo.sh 101 500 4   # Standard batch
# or:
ACK_IMAGINE_MODEL=grok-4.5 python3 run_ack_imagine_yolo.py --from-id 1 --to-id 30 --concurrency 2
python3 run_ack_imagine_yolo.py --dry-run   # inspect prompt shape
```

Logs: `/tmp/ack-imagine-yolo-*/ack-yolo-NNNN.log`  
Progress: `imagine-yolo-progress.jsonl`

**Alt:** Grok Build TUI subs / manual `image_gen` per `imagine-queue.jsonl` (same composite step).

**Order:** Genesis **1–100** first, then **101–500**.

## Composite only (after raw drops)

```bash
python3 batch_imagine_ack.py composite
python3 batch_imagine_ack.py status
```

## Re-pin IPFS

After all finals exist, re-pin entire `nft-package-ack-v1/` (art grew ~300KB–1MB per unique piece).

## Prompt uniqueness

Driven by `ack_imagine_prompts.py` pools — not copies of showcase-0042. Procedural `generate_art_ack.py` is **fallback** only when imagine raw missing.