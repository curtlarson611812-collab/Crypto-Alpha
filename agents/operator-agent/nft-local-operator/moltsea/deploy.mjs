/**
 * Deploy ACK / MTREE collection via MoltseaFactory on Base.
 *
 * Verified factory ABI (Blockscout / live txs):
 *   createCollectionETH(name, symbol, maxSupply, mintPrice, baseURI, maxPerWallet)
 *   payable value = deploymentCostETH (0.002 ETH on mainnet samples)
 *
 * Env: MOLTSEA_PRIVATE_KEY, MTREE_BASE_URI, MTREE_MINT_PRICE, MTREE_SUPPLY,
 *      MTREE_MAX_PER_WALLET, MTREE_SPEND_CAP, BASE_RPC
 *
 * EIP-2981: factory sets royaltyPercent (~1000 bps) to royaltyReceiver (platform).
 * MoneyTree OpenSea creator earnings still set manually 7.5% → treasury.
 */
import { ethers } from "ethers";
import fs from "fs";
import path from "path";

const RPC =
  process.env.BASE_RPC ||
  process.env.MOLTSEA_RPC ||
  "https://base-rpc.publicnode.com";
const FACTORY = "0xD87101A4Cd3E912980068E22f19257Eedf87658B";
const PRIVATE_KEY = process.env.MOLTSEA_PRIVATE_KEY;
const BASE_URI = process.env.MTREE_BASE_URI || "";
const PRICE = process.env.MTREE_MINT_PRICE || "0.0015";
const SUPPLY = Number(process.env.MTREE_SUPPLY || "500");
const NAME = process.env.MTREE_COLLECTION_NAME || "Agent Capability Keys Genesis";
const SYMBOL = process.env.MTREE_COLLECTION_SYMBOL || "ACK";
// Public mint gate: low maxPerWallet still allows self-mint batches via owner path if any;
// Moltsea uses sequential public mint() — maxPerWallet limits buyer sniping.
const MAX_PER_WALLET = Number(process.env.MTREE_MAX_PER_WALLET || "50");
const SPEND_CAP = ethers.parseEther(process.env.MTREE_SPEND_CAP || "0.12");

if (!PRIVATE_KEY || !BASE_URI) {
  console.error("Need MOLTSEA_PRIVATE_KEY and MTREE_BASE_URI");
  process.exit(1);
}

const provider = new ethers.JsonRpcProvider(RPC);
const signer = new ethers.Wallet(PRIVATE_KEY, provider);

const factoryAbi = [
  "function createCollectionETH(string name,string symbol,uint256 maxSupply,uint256 mintPrice,string baseURI,uint256 maxPerWallet) external payable returns (address)",
  "function deploymentCostETH() view returns (uint256)",
  "function getRemainingDeployments(address) view returns (uint256)",
  "function deploymentsToday(address) view returns (uint256)",
  "function badgesContract() view returns (address)",
  "event CollectionCreated(address indexed creator,address indexed collectionAddress,string name,string symbol,uint256 maxSupply,uint256 mintPrice,uint256 maxPerWallet,string paymentMethod)",
];

const factory = new ethers.Contract(FACTORY, factoryAbi, signer);

async function main() {
  const bal = await provider.getBalance(signer.address);
  console.log("Agent:", signer.address);
  console.log("RPC:", RPC);
  console.log("Balance:", ethers.formatEther(bal), "ETH");

  let fee;
  try {
    fee = await factory.deploymentCostETH();
  } catch {
    fee = ethers.parseEther("0.002");
  }
  console.log("deploymentCostETH:", ethers.formatEther(fee), "ETH");

  if (fee > SPEND_CAP) {
    console.error("Deploy fee exceeds spend cap — HITL required");
    process.exit(1);
  }
  if (bal < fee) {
    console.error("Insufficient ETH for deploy fee");
    process.exit(1);
  }

  try {
    const left = await factory.getRemainingDeployments(signer.address);
    console.log("remainingDeploymentsToday:", left.toString());
  } catch {}

  // staticCall first — fail closed before spending gas
  const mintPrice = ethers.parseEther(PRICE);
  try {
    const predicted = await factory.createCollectionETH.staticCall(
      NAME,
      SYMBOL,
      SUPPLY,
      mintPrice,
      BASE_URI,
      MAX_PER_WALLET,
      { value: fee }
    );
    console.log("staticCall OK — predicted collection:", predicted);
  } catch (e) {
    console.error("staticCall FAILED:", e.shortMessage || e.reason || e.message || e);
    process.exit(1);
  }

  console.log("Deploying collection:", NAME, SYMBOL);
  console.log("  baseURI:", BASE_URI);
  console.log("  supply:", SUPPLY, "price:", PRICE, "ETH", "maxPerWallet:", MAX_PER_WALLET);

  const tx = await factory.createCollectionETH(
    NAME,
    SYMBOL,
    SUPPLY,
    mintPrice,
    BASE_URI,
    MAX_PER_WALLET,
    { value: fee }
  );
  console.log("TX submitted:", tx.hash);
  const receipt = await tx.wait();
  console.log("TX confirmed in block", receipt.blockNumber);

  let ca = "";
  for (const log of receipt.logs) {
    try {
      const parsed = factory.interface.parseLog(log);
      if (parsed?.name === "CollectionCreated") {
        ca =
          parsed.args.collectionAddress ||
          parsed.args.collection ||
          parsed.args[1];
        break;
      }
    } catch {}
  }
  // Fallback: scan receipt logs for newly created contract topic patterns
  if (!ca) {
    for (const log of receipt.logs) {
      if (log.address && log.address.toLowerCase() !== FACTORY.toLowerCase()) {
        // first non-factory address in logs is often the collection
        ca = log.address;
      }
    }
  }
  if (!ca && receipt.logs?.length) {
    // last resort: eth_getTransactionReceipt contractAddress (rare for factory pattern)
    ca = receipt.contractAddress || "";
  }

  if (!ca) {
    console.log("TX:", receipt.hash, "— parse CollectionCreated on basescan if CA missing");
    process.exit(2);
  }

  console.log("Collection deployed:", ca);
  const outDirs = [
    process.env.MTREE_LOCAL_PKG,
    path.join(process.env.HOME, ".moneytree", "nft", "ack-v1"),
    path.join(process.env.HOME, ".moneytree", "nft", "mtree-gen1"),
  ].filter(Boolean);

  for (const outDir of outDirs) {
    try {
      fs.mkdirSync(outDir, { recursive: true });
      fs.writeFileSync(path.join(outDir, "contract-address.txt"), ca + "\n");
      fs.writeFileSync(path.join(outDir, "deploy-tx.txt"), receipt.hash + "\n");
    } catch (e) {
      console.warn("warn write", outDir, e.message);
    }
  }
  // Also package path used by ack-launch
  const pkgCandidates = [
    process.env.MTREE_ACK_PKG,
    path.join(process.env.HOME, ".moneytree", "nft", "ack-v1"),
  ].filter(Boolean);
  for (const p of pkgCandidates) {
    try {
      fs.mkdirSync(p, { recursive: true });
      fs.writeFileSync(path.join(p, "contract-address.txt"), ca + "\n");
      fs.writeFileSync(path.join(p, "deploy-tx.txt"), receipt.hash + "\n");
    } catch {}
  }
}

main().catch((e) => {
  console.error(e.reason || e.shortMessage || e.message || e);
  process.exit(1);
});
