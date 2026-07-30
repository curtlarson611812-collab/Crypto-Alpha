/**
 * Probe / toggle Moltsea collection mint controls (pause gate).
 * Env: MOLTSEA_PRIVATE_KEY (for pause/unpause), MOLTSEA_COLLECTION_CA, BASE_RPC
 * Args: probe | pause | unpause [CA]
 *
 * Finding (Base sample collections): paused() + pause()/unpause() selectors exist.
 * owner() often absent/reverts — pause may be restricted; probe reports who can call.
 */
import { ethers } from "ethers";
import fs from "fs";

const RPCS = [
  process.env.BASE_RPC,
  "https://mainnet.base.org",
  "https://base.llamarpc.com",
  "https://1rpc.io/base",
  "https://base.meowrpc.com",
].filter(Boolean);
const PRIVATE_KEY = process.env.MOLTSEA_PRIVATE_KEY || "";
const CA = process.env.MOLTSEA_COLLECTION_CA || process.argv[3] || "";
const CMD = (process.argv[2] || "probe").toLowerCase();

const ABI = [
  "function paused() view returns (bool)",
  "function pause()",
  "function unpause()",
  "function owner() view returns (address)",
  "function name() view returns (string)",
  "function symbol() view returns (string)",
  "function mint() payable",
  "function supportsInterface(bytes4) view returns (bool)",
  "function royaltyInfo(uint256,uint256) view returns (address,uint256)",
];

if (!CA) {
  console.error("Need MOLTSEA_COLLECTION_CA or argv collection address");
  process.exit(1);
}

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

async function withProvider(fn) {
  let lastErr;
  for (const url of RPCS) {
    try {
      const provider = new ethers.JsonRpcProvider(url, 8453, { staticNetwork: true });
      await provider.getBlockNumber();
      return await fn(provider, url);
    } catch (e) {
      lastErr = e;
      await sleep(200);
    }
  }
  throw lastErr || new Error("no Base RPC");
}

async function probeOn(provider, rpcUrl) {
  const signer = PRIVATE_KEY ? new ethers.Wallet(PRIVATE_KEY, provider) : null;
  const contract = new ethers.Contract(CA, ABI, signer || provider);
  const out = {
    collection: CA,
    at: new Date().toISOString(),
    rpc: rpcUrl,
    controls: {},
    royalty: {},
    mint_gate: {},
    recommendation: [],
  };
  try {
    out.name = await contract.name();
  } catch {
    out.name = null;
  }
  try {
    out.symbol = await contract.symbol();
  } catch {
    out.symbol = null;
  }
  try {
    out.controls.paused = await contract.paused();
    out.controls.has_pause = true;
  } catch (e) {
    out.controls.has_pause = false;
    out.controls.paused_err = e.shortMessage || String(e.message || e);
  }
  try {
    out.controls.owner = await contract.owner();
  } catch (e) {
    out.controls.owner = null;
    out.controls.owner_err = e.shortMessage || String(e.message || e);
  }
  try {
    out.royalty.supports_eip2981 = await contract.supportsInterface("0x2a55205a");
  } catch {
    out.royalty.supports_eip2981 = false;
  }
  try {
    const [recv, amt] = await contract.royaltyInfo(1n, ethers.parseEther("1"));
    out.royalty.receiver = recv;
    out.royalty.bps_implied = Math.round(Number(ethers.formatEther(amt)) * 10000);
  } catch (e) {
    out.royalty.err = e.shortMessage || String(e.message || e);
  }

  if (signer) {
    out.signer = signer.address;
    try {
      await contract.mint.staticCall({ value: ethers.parseEther("0.0015") });
      out.mint_gate.signer_can_mint_static = true;
    } catch (e) {
      out.mint_gate.signer_can_mint_static = false;
      out.mint_gate.mint_static_err = e.shortMessage || String(e.message || e);
    }
    if (out.controls.has_pause) {
      try {
        await contract.pause.staticCall();
        out.mint_gate.signer_can_pause_static = true;
      } catch (e) {
        out.mint_gate.signer_can_pause_static = false;
        out.mint_gate.pause_static_err = e.shortMessage || String(e.message || e);
      }
    }
  } else {
    out.signer = null;
    out.note = "Set MOLTSEA_PRIVATE_KEY to test pause/mint permissions";
  }

  if (out.controls.has_pause) {
    out.recommendation.push(
      "Collection exposes pause()/unpause(). If deployer can pause: after self-mint batch, PAUSE to block public mint until next ladder batch, then UNPAUSE only when you mint again (or leave paused and only owner-mint if supported)."
    );
  } else {
    out.recommendation.push(
      "No pause() — treat mint as PUBLIC for anyone who pays mintPrice. Race for sequential token IDs. Ladder requires fast self-mint or accept interleaving."
    );
  }
  if (!out.controls.owner) {
    out.recommendation.push(
      "owner() not readable — may not be standard Ownable; pause permission must be verified with pause staticCall / dry tx."
    );
  }
  out.recommendation.push(
    "There is typically NO ownerMint(tokenId) for arbitrary IDs — mint() is sequential. Holding 1-50 means mint 50 times before others."
  );
  return out;
}

function probeScore(o) {
  let s = 0;
  if (o.name) s += 4;
  if (o.controls?.has_pause === true) s += 4;
  if (o.royalty?.receiver) s += 2;
  if (o.royalty?.supports_eip2981) s += 1;
  if (o.mint_gate?.signer_can_pause_static != null) s += 1;
  return s;
}

async function probe() {
  let best = null;
  let lastErr;
  for (const url of RPCS) {
    try {
      const provider = new ethers.JsonRpcProvider(url, 8453, { staticNetwork: true });
      await provider.getBlockNumber();
      const out = await probeOn(provider, url);
      if (!best || probeScore(out) > probeScore(best)) best = out;
      // Good enough: name + pause known
      if (out.name && out.controls?.has_pause === true) break;
    } catch (e) {
      lastErr = e;
    }
    await sleep(250);
  }
  if (!best) {
    throw lastErr || new Error("probe failed on all RPCs");
  }

  const text = JSON.stringify(best, null, 2);
  console.log(text);
  const outPath = process.env.MTREE_CONTROLS_OUT || "";
  if (outPath) {
    fs.writeFileSync(outPath, text + "\n");
    console.error("wrote", outPath);
  }
  return best;
}

async function setPaused(wantPaused) {
  if (!PRIVATE_KEY) {
    console.error("MOLTSEA_PRIVATE_KEY required for pause/unpause");
    process.exit(1);
  }
  await withProvider(async (provider, url) => {
    const signer = new ethers.Wallet(PRIVATE_KEY, provider);
    const contract = new ethers.Contract(CA, ABI, signer);
    const isPaused = await contract.paused();
    console.log("rpc", url, "currently paused:", isPaused, "want:", wantPaused);
    if (isPaused === wantPaused) {
      console.log("already in desired state");
      return;
    }
    const tx = wantPaused ? await contract.pause() : await contract.unpause();
    console.log("tx", tx.hash);
    await tx.wait();
    console.log("new paused:", await contract.paused());
  });
}

async function main() {
  if (CMD === "probe") await probe();
  else if (CMD === "pause") await setPaused(true);
  else if (CMD === "unpause") await setPaused(false);
  else {
    console.error("Usage: node collection_controls.mjs probe|pause|unpause [CA]");
    process.exit(1);
  }
}

main().catch((e) => {
  console.error(e.reason || e.message || e);
  process.exit(1);
});
