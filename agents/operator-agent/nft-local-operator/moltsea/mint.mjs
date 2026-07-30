/**
 * Mint MTREE/ACK editions from deployed Moltsea collection.
 * Prefers mintBatch(qty) when available; falls back to sequential mint().
 *
 * Env: MOLTSEA_PRIVATE_KEY, MOLTSEA_COLLECTION_CA, MOLTSEA_MINT_PRICE,
 *      MOLTSEA_MINT_QTY, MTREE_SPEND_CAP, BASE_RPC
 */
import { ethers } from "ethers";

const RPC =
  process.env.BASE_RPC ||
  process.env.MOLTSEA_RPC ||
  "https://base-rpc.publicnode.com";
const PRIVATE_KEY = process.env.MOLTSEA_PRIVATE_KEY;
const CA = process.env.MOLTSEA_COLLECTION_CA;
const PRICE = process.env.MOLTSEA_MINT_PRICE || "0.0015";
const QTY = Number(process.env.MOLTSEA_MINT_QTY || "1");
// ACK batch-50 @ 0.0015 = 0.075 ETH — default cap 0.12 allows batch + gas headroom
const SPEND_CAP = ethers.parseEther(process.env.MTREE_SPEND_CAP || "0.12");

if (!PRIVATE_KEY || !CA) {
  console.error("Need MOLTSEA_PRIVATE_KEY and MOLTSEA_COLLECTION_CA");
  process.exit(1);
}

const unit = ethers.parseEther(PRICE);
const total = unit * BigInt(QTY);
if (total > SPEND_CAP) {
  console.error(
    `Mint total ${ethers.formatEther(total)} ETH exceeds spend cap ${ethers.formatEther(SPEND_CAP)} — set MTREE_SPEND_CAP`
  );
  process.exit(1);
}

const provider = new ethers.JsonRpcProvider(RPC);
const signer = new ethers.Wallet(PRIVATE_KEY, provider);
const contract = new ethers.Contract(
  CA,
  [
    "function mint() external payable",
    "function mintBatch(uint256 qty) external payable",
    "function mintPrice() view returns (uint256)",
    "function maxSupply() view returns (uint256)",
    "function totalMinted() view returns (uint256)",
    "function paused() view returns (bool)",
  ],
  signer
);

async function main() {
  console.log("Agent:", signer.address);
  console.log("Collection:", CA);
  console.log("RPC:", RPC);
  console.log("Qty:", QTY, "unit:", PRICE, "total:", ethers.formatEther(total), "ETH");

  try {
    const onChain = await contract.mintPrice();
    console.log("on-chain mintPrice:", ethers.formatEther(onChain), "ETH");
    if (onChain !== unit) {
      console.warn(
        "WARN: MOLTSEA_MINT_PRICE differs from on-chain mintPrice — using on-chain for value"
      );
    }
  } catch {}

  try {
    if (await contract.paused()) {
      console.error("Collection is paused — unpause before mint");
      process.exit(1);
    }
  } catch {}

  // Prefer single mintBatch if present
  let useBatch = false;
  try {
    await contract.mintBatch.staticCall(QTY, { value: total });
    useBatch = true;
  } catch (e) {
    console.log("mintBatch staticCall not OK, will sequential mint():", (e.shortMessage || e.message || "").slice(0, 120));
  }

  if (useBatch) {
    const tx = await contract.mintBatch(QTY, { value: total });
    console.log("mintBatch TX:", tx.hash);
    const receipt = await tx.wait();
    console.log(`Minted batch x${QTY} in`, receipt.hash);
    return;
  }

  // Sequential mint()
  for (let i = 0; i < QTY; i++) {
    const tx = await contract.mint({ value: unit });
    const receipt = await tx.wait();
    console.log(`Minted #${i + 1}/${QTY} TX:`, receipt.hash);
    if (i < QTY - 1) await new Promise((r) => setTimeout(r, 1500));
  }
}

main().catch((e) => {
  console.error(e.reason || e.shortMessage || e.message || e);
  process.exit(1);
});
