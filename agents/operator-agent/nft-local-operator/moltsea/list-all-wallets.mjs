/**
 * List ALL scout-controlled ACK inventory on Moltsea across mint wallets.
 *
 * Wallets: ~/.config/moneytree/base/moneytreescout.json + moneytreescout-mint{2..10}.json
 * Token ranges (maxPerWallet=50 ladder):
 *   scout     #1-50
 *   mint2     #51-100
 *   mint3     #101-150
 *   ...
 *   mint10    #451-500
 *
 * Prices: opensea-listings-live.json list_price_eth (exact match, no undercut).
 * Flow: unpause (scout) → list per wallet → re-pause (scout).
 * Never logs private keys.
 *
 * Usage:
 *   node list-all-wallets.mjs plan
 *   node list-all-wallets.mjs execute [--from-wallet N] [--limit-wallets N] [--limit-tokens N]
 *   node list-all-wallets.mjs status
 */
import { ethers } from "ethers";
import fs from "fs";
import path from "path";

const RPC = process.env.BASE_RPC || "https://mainnet.base.org";
const CA = process.env.MOLTSEA_COLLECTION_CA || "0x85dF45D9052aB94e3318BEB98ec5eec0D1a059f2";
const KEY_DIR = process.env.MOLTSEA_KEY_DIR || path.join(process.env.HOME, ".config/moneytree/base");
const OS_LIVE =
  process.env.OPENSEA_LIVE_JSON ||
  "/data/state/knowledge/moltbook-scout/nft-package-ack-v1/opensea-listings-live.json";
const OUT_JSON =
  process.env.MOLTSEA_LISTINGS_OUT ||
  "/data/state/knowledge/moltbook-scout/nft-package-ack-v1/moltsea-listings-live.json";

const ABI = [
  "function listNFT(uint256 tokenId, uint256 price) external",
  "function getListing(uint256 tokenId) view returns (uint256 price, address seller, bool active)",
  "function ownerOf(uint256 tokenId) view returns (address)",
  "function balanceOf(address) view returns (uint256)",
  "function paused() view returns (bool)",
  "function pause() external",
  "function unpause() external",
  "function name() view returns (string)",
];

/** Canonical wallet order + expected token range (1-indexed inclusive). */
const WALLET_PLAN = [
  { file: "moneytreescout.json", label: "scout", lo: 1, hi: 50 },
  { file: "moneytreescout-mint2.json", label: "mint2", lo: 51, hi: 100 },
  { file: "moneytreescout-mint3.json", label: "mint3", lo: 101, hi: 150 },
  { file: "moneytreescout-mint4.json", label: "mint4", lo: 151, hi: 200 },
  { file: "moneytreescout-mint5.json", label: "mint5", lo: 201, hi: 250 },
  { file: "moneytreescout-mint6.json", label: "mint6", lo: 251, hi: 300 },
  { file: "moneytreescout-mint7.json", label: "mint7", lo: 301, hi: 350 },
  { file: "moneytreescout-mint8.json", label: "mint8", lo: 351, hi: 400 },
  { file: "moneytreescout-mint9.json", label: "mint9", lo: 401, hi: 450 },
  { file: "moneytreescout-mint10.json", label: "mint10", lo: 451, hi: 500 },
];

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

async function retry(fn, n = 10) {
  let last;
  for (let i = 0; i < n; i++) {
    try {
      return await fn();
    } catch (e) {
      last = e;
      const m = e.info?.error?.message || e.shortMessage || e.message || "";
      if (
        String(m).includes("rate") ||
        String(m).includes("missing revert") ||
        String(m).includes("timeout") ||
        e.code === "NETWORK_ERROR"
      ) {
        await sleep(1200 * (i + 1));
        continue;
      }
      throw e;
    }
  }
  throw last || new Error("retries exhausted");
}

function loadOsPrices() {
  const j = JSON.parse(fs.readFileSync(OS_LIVE, "utf8"));
  const map = new Map();
  for (const row of j.listings || []) {
    map.set(Number(row.token_id), {
      list_eth: Number(row.list_price_eth),
      name: row.name,
    });
  }
  return { scraped_at: j.scraped_at, hist: j.price_histogram_eth, map };
}

function loadWallets() {
  const out = [];
  for (const w of WALLET_PLAN) {
    const p = path.join(KEY_DIR, w.file);
    if (!fs.existsSync(p)) {
      console.error("MISSING key file", p);
      continue;
    }
    const j = JSON.parse(fs.readFileSync(p, "utf8"));
    if (!j.privateKey || !j.address) {
      console.error("bad key file", w.file);
      continue;
    }
    out.push({
      ...w,
      address: j.address,
      privateKey: j.privateKey,
      path: p,
    });
  }
  return out;
}

function parseArgs(argv) {
  const cmd = argv[0] || "plan";
  const get = (flag) => {
    const i = argv.indexOf(flag);
    return i >= 0 ? parseInt(argv[i + 1], 10) : null;
  };
  return {
    cmd,
    fromWallet: get("--from-wallet") || 0,
    limitWallets: get("--limit-wallets") || Infinity,
    limitTokens: get("--limit-tokens") || Infinity,
    skipUnpause: argv.includes("--skip-unpause"),
    noRepause: argv.includes("--no-repause"),
  };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const provider = new ethers.JsonRpcProvider(RPC);
  const os = loadOsPrices();
  const wallets = loadWallets();
  const scout = wallets.find((w) => w.label === "scout");
  if (!scout) {
    console.error("scout wallet missing");
    process.exit(2);
  }
  const scoutSigner = new ethers.Wallet(scout.privateKey, provider);
  const control = new ethers.Contract(CA, ABI, scoutSigner);

  const paused = await retry(() => control.paused());
  console.log(
    JSON.stringify({
      cmd: args.cmd,
      ca: CA,
      paused,
      scout: scout.address,
      scout_eth: ethers.formatEther(await retry(() => provider.getBalance(scout.address))),
      os_scraped_at: os.scraped_at,
      wallets: wallets.length,
    })
  );

  // Build plan per wallet
  const plan = [];
  for (const w of wallets) {
    const nfts = Number(await retry(() => control.balanceOf(w.address)));
    const eth = ethers.formatEther(await retry(() => provider.getBalance(w.address)));
    const tokens = [];
    for (let id = w.lo; id <= w.hi; id++) {
      const p = os.map.get(id);
      if (!p || !(p.list_eth > 0)) continue;
      tokens.push({
        token_id: id,
        list_eth: p.list_eth,
        name: p.name,
      });
    }
    plan.push({
      label: w.label,
      file: w.file,
      address: w.address,
      nfts,
      eth,
      expected_range: `${w.lo}-${w.hi}`,
      token_count: tokens.length,
      tokens,
    });
    console.log(
      `wallet ${w.label} ${w.address} nfts=${nfts} eth=${eth} plan_tokens=${tokens.length} range=${w.lo}-${w.hi}`
    );
    await sleep(200);
  }

  if (args.cmd === "plan") {
    const total = plan.reduce((s, x) => s + x.token_count, 0);
    console.log(JSON.stringify({ total_plan_tokens: total, wallets: plan.map(({ tokens, ...r }) => r) }, null, 2));
    return;
  }

  if (args.cmd === "status") {
    let active = 0;
    let mism = 0;
    const samples = [];
    for (let id = 1; id <= 500; id++) {
      try {
        const [price, seller, act] = await retry(() => control.getListing(id));
        if (act) {
          active++;
          const pe = Number(ethers.formatEther(price));
          const tgt = os.map.get(id)?.list_eth;
          if (tgt != null && Math.abs(pe - tgt) > 1e-9) mism++;
        }
      } catch {
        /* skip */
      }
      if (id % 50 === 0) {
        samples.push({ id, active_so_far: active });
        console.log("status progress", id, "active", active);
      }
      await sleep(80);
    }
    console.log(JSON.stringify({ active, mism, samples }));
    return;
  }

  if (args.cmd !== "execute") {
    console.error("Usage: node list-all-wallets.mjs plan|status|execute [...]");
    process.exit(1);
  }

  const started = new Date().toISOString();
  const results = [];
  let unpauseTx = null;
  let pauseTx = null;

  const wasPaused = await retry(() => control.paused());
  if (wasPaused && !args.skipUnpause) {
    console.log("unpause...");
    const tx = await control.unpause();
    unpauseTx = tx.hash;
    console.log("unpause_tx", unpauseTx);
    await tx.wait();
  }

  const slice = plan.slice(args.fromWallet, args.fromWallet + (Number.isFinite(args.limitWallets) ? args.limitWallets : plan.length));

  try {
    for (const wPlan of slice) {
      const w = wallets.find((x) => x.label === wPlan.label);
      const signer = new ethers.Wallet(w.privateKey, provider);
      const c = new ethers.Contract(CA, ABI, signer);
      let listedHere = 0;
      const tokens = wPlan.tokens.slice(0, Number.isFinite(args.limitTokens) ? args.limitTokens : wPlan.tokens.length);
      console.log(`=== ${w.label} ${w.address} tokens=${tokens.length} eth=${wPlan.eth} ===`);

      for (const row of tokens) {
        // skip if already listed by this seller at matching price
        try {
          const [price, seller, active] = await retry(() => c.getListing(row.token_id));
          if (active && seller.toLowerCase() === w.address.toLowerCase()) {
            const cur = Number(ethers.formatEther(price));
            if (Math.abs(cur - row.list_eth) < 1e-9 || cur >= row.list_eth * 0.999) {
              console.log("skip already", row.token_id, cur);
              results.push({
                token_id: row.token_id,
                status: "already_listed",
                list_eth: cur,
                wallet: w.label,
                seller: w.address,
                tx: null,
              });
              continue;
            }
          }
        } catch {
          /* proceed to list */
        }

        try {
          const priceWei = ethers.parseEther(String(row.list_eth));
          console.log("listNFT", w.label, row.token_id, row.list_eth);
          const tx = await c.listNFT(row.token_id, priceWei);
          const rc = await tx.wait();
          const ok = rc.status === 1;
          console.log(ok ? "listed" : "tx_failed", row.token_id, tx.hash);
          results.push({
            token_id: row.token_id,
            status: ok ? "listed" : "tx_failed",
            list_eth: row.list_eth,
            wallet: w.label,
            seller: w.address,
            tx: tx.hash,
            name: row.name,
          });
          if (ok) listedHere++;
        } catch (e) {
          const msg = e.shortMessage || String(e.message || e);
          console.log("list FAIL", row.token_id, msg);
          // Already listed from another pass
          if (String(msg).includes("Already listed")) {
            results.push({
              token_id: row.token_id,
              status: "already_listed",
              list_eth: row.list_eth,
              wallet: w.label,
              seller: w.address,
              tx: null,
              note: msg,
            });
          } else {
            results.push({
              token_id: row.token_id,
              status: "error",
              list_eth: row.list_eth,
              wallet: w.label,
              seller: w.address,
              error: msg,
            });
          }
        }
        await sleep(150);
      }
      console.log(`=== done ${w.label} newly_listed=${listedHere} ===`);
    }
  } finally {
    if (!args.noRepause) {
      try {
        const nowPaused = await retry(() => control.paused());
        if (!nowPaused) {
          console.log("re-pause...");
          const tx = await control.pause();
          pauseTx = tx.hash;
          console.log("pause_tx", pauseTx);
          await tx.wait();
        }
      } catch (e) {
        console.log("re-pause FAIL", e.shortMessage || e.message);
      }
    }
  }

  const newly = results.filter((r) => r.status === "listed");
  const already = results.filter((r) => r.status === "already_listed");
  const errors = results.filter((r) => r.status === "error" || r.status === "tx_failed");

  // Merge with prior SSOT if present
  let prior = {};
  try {
    prior = JSON.parse(fs.readFileSync(OUT_JSON, "utf8"));
  } catch {
    /* empty */
  }

  const byId = new Map();
  for (const row of prior.listings_on_moltsea || []) {
    byId.set(row.token_id, row);
  }
  for (const r of [...already, ...newly]) {
    byId.set(r.token_id, {
      token_id: r.token_id,
      list_eth: r.list_eth,
      seller: r.seller,
      wallet: r.wallet,
      tx: r.tx || byId.get(r.token_id)?.tx || null,
      name: r.name,
      status: r.status,
    });
  }

  const allListings = [...byId.values()].sort((a, b) => a.token_id - b.token_id);
  const payload = {
    updated_at: new Date().toISOString(),
    started_at: started,
    ca: CA,
    metadata_ssot: "https://ideaspawn.ai/nft/ack-v1/{id}",
    opensea_scrape_at: os.scraped_at,
    opensea_histogram: os.hist,
    listNFT_tooling: true,
    multi_wallet: true,
    scout: scout.address,
    unpause_tx: unpauseTx,
    pause_tx: pauseTx,
    paused_after: await retry(() => control.paused()),
    listings_on_moltsea: allListings,
    listings_count: allListings.length,
    this_run: {
      newly: newly.length,
      already: already.length,
      errors: errors.length,
      results,
    },
    wallets_plan: plan.map(({ tokens, ...r }) => r),
    market_ui: "https://moltsea.io",
    agent: "moltsea-list-all-wallets",
    note: "All scout-controlled mint wallets listed at OpenSea seller-pays list_eth; mint gate re-paused",
  };
  fs.writeFileSync(OUT_JSON, JSON.stringify(payload, null, 2) + "\n");
  // local mirror
  const local = path.join(
    process.env.HOME || "/home/curt",
    "organizer/state/knowledge/moltbook-scout/nft-package-ack-v1"
  );
  try {
    fs.mkdirSync(local, { recursive: true });
    fs.copyFileSync(OUT_JSON, path.join(local, "moltsea-listings-live.json"));
  } catch (e) {
    console.log("local mirror skip", e.message);
  }
  console.log("wrote", OUT_JSON);
  console.log(
    JSON.stringify(
      {
        listings_count: payload.listings_count,
        newly: newly.length,
        already: already.length,
        errors: errors.length,
        unpauseTx,
        pauseTx,
        paused_after: payload.paused_after,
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
