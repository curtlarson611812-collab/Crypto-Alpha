/**
 * Moltsea collection secondary listNFT batch.
 * Env:
 *   MOLTSEA_PRIVATE_KEY (or ~/.config/moneytree/base/moneytreescout.json)
 *   MOLTSEA_COLLECTION_CA (default ACK Genesis)
 *   BASE_RPC
 * Args:
 *   plan                 — held inventory × OpenSea prices (no txs)
 *   dry-run              — staticCall listNFT for each held token
 *   execute [--limit N]  — unpause → list held → re-pause (HITL authorized)
 *   status               — getListing snapshot
 *
 * Prices: opensea-listings-live.json list_price_eth (seller-pays book).
 * Never undercut OS book. Never log private keys.
 */
import { ethers } from "ethers";
import fs from "fs";
import path from "path";

const RPC = process.env.BASE_RPC || process.env.BASE_RPC_URL || "https://mainnet.base.org";
const CA = process.env.MOLTSEA_COLLECTION_CA || "0x85dF45D9052aB94e3318BEB98ec5eec0D1a059f2";
const MULTICALL3 = "0xcA11bde05977b3631167028862bE2a173976CA11";
const OS_LIVE =
  process.env.OPENSEA_LIVE_JSON ||
  "/data/state/knowledge/moltbook-scout/nft-package-ack-v1/opensea-listings-live.json";
const OUT_JSON =
  process.env.MOLTSEA_LISTINGS_OUT ||
  "/data/state/knowledge/moltbook-scout/nft-package-ack-v1/moltsea-listings-live.json";

const ABI = [
  "function listNFT(uint256 tokenId, uint256 price) external",
  "function buyNFT(uint256 tokenId) payable",
  "function cancelListing(uint256 tokenId) external",
  "function getListing(uint256 tokenId) view returns (uint256 price, address seller, bool active)",
  "function ownerOf(uint256 tokenId) view returns (address)",
  "function balanceOf(address) view returns (uint256)",
  "function paused() view returns (bool)",
  "function pause() external",
  "function unpause() external",
  "function name() view returns (string)",
  "function symbol() view returns (string)",
];

const MC_ABI = [
  "function aggregate3(tuple(address target, bool allowFailure, bytes callData)[] calls) payable returns (tuple(bool success, bytes returnData)[] returnData)",
];

function loadKey() {
  if (process.env.MOLTSEA_PRIVATE_KEY) return process.env.MOLTSEA_PRIVATE_KEY;
  const p = path.join(process.env.HOME, ".config/moneytree/base/moneytreescout.json");
  if (fs.existsSync(p)) {
    const j = JSON.parse(fs.readFileSync(p, "utf8"));
    if (j.privateKey) return j.privateKey;
  }
  return null;
}

function loadOsPrices() {
  const j = JSON.parse(fs.readFileSync(OS_LIVE, "utf8"));
  const map = new Map();
  for (const row of j.listings || []) {
    map.set(Number(row.token_id), {
      list_eth: Number(row.list_price_eth),
      name: row.name,
      tier: row.tier,
      family: row.family,
    });
  }
  return { scraped_at: j.scraped_at, hist: j.price_histogram_eth, map };
}

async function multicallOwnerOf(provider, ids) {
  const iface = new ethers.Interface(ABI);
  const mc = new ethers.Contract(MULTICALL3, MC_ABI, provider);
  const out = new Map();
  const CHUNK = 100;
  for (let i = 0; i < ids.length; i += CHUNK) {
    const chunk = ids.slice(i, i + CHUNK);
    const calls = chunk.map((id) => ({
      target: CA,
      allowFailure: true,
      callData: iface.encodeFunctionData("ownerOf", [id]),
    }));
    const res = await mc.aggregate3.staticCall(calls);
    for (let k = 0; k < chunk.length; k++) {
      if (res[k].success) {
        try {
          const [owner] = iface.decodeFunctionResult("ownerOf", res[k].returnData);
          out.set(chunk[k], owner);
        } catch {
          /* skip */
        }
      }
    }
  }
  return out;
}

async function main() {
  const [cmd, ...rest] = process.argv.slice(2);
  const limitIdx = rest.indexOf("--limit");
  const limit = limitIdx >= 0 ? parseInt(rest[limitIdx + 1], 10) : Infinity;
  const provider = new ethers.JsonRpcProvider(RPC);
  const key = loadKey();
  const signer = key ? new ethers.Wallet(key, provider) : null;
  const c = new ethers.Contract(CA, ABI, signer || provider);

  const name = await c.name().catch(() => "?");
  const symbol = await c.symbol().catch(() => "?");
  const paused = await c.paused();
  const balWei = signer ? await provider.getBalance(signer.address) : 0n;
  const os = loadOsPrices();

  console.log(
    JSON.stringify({
      cmd,
      ca: CA,
      name,
      symbol,
      paused,
      signer: signer?.address || null,
      bal_eth: signer ? ethers.formatEther(balWei) : null,
      os_scraped_at: os.scraped_at,
    })
  );

  const holder = (signer?.address || "0xb4C94dccA295EbEfD64041e96039780190575D01").toLowerCase();
  const bal = Number(await c.balanceOf(holder));
  console.log("balanceOf_holder", bal, holder);

  // Prefer compact inventory: ACK self-mint is contiguous #1..balanceOf (verified launch).
  // Fall back to multicall scan only if env MOLTSEA_SCAN_ALL=1.
  let held = [];
  if (process.env.MOLTSEA_SCAN_ALL === "1") {
    const owners = await multicallOwnerOf(
      provider,
      Array.from({ length: 500 }, (_, i) => i + 1)
    );
    for (const [id, owner] of owners) {
      if (owner.toLowerCase() === holder) held.push(id);
    }
  } else if (process.env.MOLTSEA_HELD_IDS) {
    held = process.env.MOLTSEA_HELD_IDS.split(",").map((s) => parseInt(s.trim(), 10)).filter(Boolean);
  } else if (bal > 0) {
    // ACK launch self-mint: contiguous tokenIds 1..balanceOf(deployer). Prior probes + OS book.
    held = Array.from({ length: bal }, (_, i) => i + 1);
    console.log("inventory_mode contiguous_1_to_balanceOf", bal);
  } else {
    console.log("balanceOf=0 — nothing to list");
    process.exit(0);
  }
  held.sort((a, b) => a - b);
  console.log("held_count", held.length, "held_ids", JSON.stringify(held));

  const plan = held
    .map((id) => {
      const p = os.map.get(id);
      const list_eth = p ? p.list_eth : null;
      return {
        token_id: id,
        list_eth,
        list_wei: list_eth != null ? ethers.parseEther(String(list_eth)).toString() : null,
        name: p?.name,
        tier: p?.tier,
        opensea: `https://opensea.io/assets/base/${CA}/${id}`,
      };
    })
    .filter((x) => x.list_eth != null && x.list_eth > 0);

  if (cmd === "plan" || !cmd) {
    console.log(JSON.stringify({ plan_count: plan.length, plan }, null, 2));
    return;
  }

  if (cmd === "status") {
    const rows = [];
    for (const row of plan) {
      try {
        const [price, seller, active] = await c.getListing(row.token_id);
        rows.push({
          token_id: row.token_id,
          active,
          price_eth: active ? ethers.formatEther(price) : null,
          seller,
          target_eth: row.list_eth,
        });
      } catch (e) {
        rows.push({ token_id: row.token_id, err: e.shortMessage || String(e.message || e) });
      }
    }
    console.log(JSON.stringify({ listings: rows }, null, 2));
    return;
  }

  if (!signer) {
    console.error("No signer — set MOLTSEA_PRIVATE_KEY or scout key file");
    process.exit(2);
  }

  const targets = plan.slice(0, Number.isFinite(limit) ? limit : plan.length);

  if (cmd === "dry-run") {
    let ok = 0;
    let fail = 0;
    for (const row of targets) {
      try {
        await c.listNFT.staticCall(row.token_id, ethers.parseEther(String(row.list_eth)));
        ok++;
        console.log("OK static", row.token_id, row.list_eth);
      } catch (e) {
        fail++;
        console.log("FAIL static", row.token_id, e.shortMessage || e.message);
      }
    }
    try {
      await c.unpause.staticCall();
      console.log("unpause.staticCall OK");
    } catch (e) {
      console.log("unpause.staticCall FAIL", e.shortMessage || e.message);
    }
    console.log(JSON.stringify({ dry_run: true, ok, fail, targets: targets.length, paused }));
    return;
  }

  if (cmd !== "execute") {
    console.error("Usage: node list.mjs plan|status|dry-run|execute [--limit N]");
    process.exit(1);
  }

  const started = new Date().toISOString();
  const results = [];
  let unpauseTx = null;
  let pauseTx = null;

  const wasPaused = await c.paused();
  if (wasPaused) {
    console.log("unpause...");
    const tx = await c.unpause();
    unpauseTx = tx.hash;
    console.log("unpause_tx", unpauseTx);
    await tx.wait();
  }

  try {
    for (const row of targets) {
      try {
        const [price, seller, active] = await c.getListing(row.token_id);
        if (active && seller.toLowerCase() === holder) {
          const cur = Number(ethers.formatEther(price));
          if (cur >= row.list_eth * 0.999) {
            console.log("skip already listed", row.token_id, cur);
            results.push({
              token_id: row.token_id,
              status: "already_listed",
              price_eth: cur,
              tx: null,
            });
            continue;
          }
        }
      } catch {
        /* continue */
      }

      const priceWei = ethers.parseEther(String(row.list_eth));
      console.log("listNFT", row.token_id, row.list_eth);
      try {
        const tx = await c.listNFT(row.token_id, priceWei);
        const rc = await tx.wait();
        console.log("listed", row.token_id, tx.hash, "status", rc.status);
        results.push({
          token_id: row.token_id,
          status: rc.status === 1 ? "listed" : "tx_failed",
          list_eth: row.list_eth,
          tx: tx.hash,
          name: row.name,
        });
      } catch (e) {
        console.log("list FAIL", row.token_id, e.shortMessage || e.message);
        results.push({
          token_id: row.token_id,
          status: "error",
          list_eth: row.list_eth,
          error: e.shortMessage || String(e.message || e),
        });
      }
    }
  } finally {
    const nowPaused = await c.paused();
    if (!nowPaused && wasPaused) {
      console.log("re-pause...");
      try {
        const tx = await c.pause();
        pauseTx = tx.hash;
        console.log("pause_tx", pauseTx);
        await tx.wait();
      } catch (e) {
        console.log("re-pause FAIL", e.shortMessage || e.message);
      }
    }
  }

  const listed = results.filter((r) => r.status === "listed" || r.status === "already_listed");
  const newly = results.filter((r) => r.status === "listed");
  const payload = {
    updated_at: new Date().toISOString(),
    started_at: started,
    ca: CA,
    metadata_ssot: "https://ideaspawn.ai/nft/ack-v1/{id}",
    opensea_scrape_at: os.scraped_at,
    opensea_histogram: os.hist,
    listNFT_tooling: true,
    signer: signer.address,
    unpause_tx: unpauseTx,
    pause_tx: pauseTx,
    paused_after: await c.paused(),
    listings_on_moltsea: newly.map((r) => ({
      token_id: r.token_id,
      list_eth: r.list_eth,
      tx: r.tx,
      name: r.name,
    })),
    listings_count: newly.length,
    results,
    market_ui: "https://moltsea.io",
    api_listings: "https://moltseabot-production.up.railway.app/api/listings",
    agent: "moltsea-list-execute",
    note: "Prices matched OpenSea seller-pays list_eth exactly; mint gate re-paused after list batch",
  };
  fs.writeFileSync(OUT_JSON, JSON.stringify(payload, null, 2) + "\n");
  console.log("wrote", OUT_JSON);
  console.log(
    JSON.stringify(
      {
        listed: newly.length,
        already: results.filter((r) => r.status === "already_listed").length,
        errors: results.filter((r) => r.status === "error").length,
        unpauseTx,
        pauseTx,
      },
      null,
      2
    )
  );
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
