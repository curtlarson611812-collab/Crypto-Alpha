/**
 * Moltsea agent badge mint (soulbound identity).
 * Requires MOLTSEA_PRIVATE_KEY in env — never hardcode.
 */
import { ethers } from "ethers";

const RPC =
  process.env.BASE_RPC ||
  process.env.MOLTSEA_RPC ||
  "https://base-rpc.publicnode.com";
const BADGES = "0x1558c58457B2E25Fb5033377eBe557224a687ded";
const PRIVATE_KEY = process.env.MOLTSEA_PRIVATE_KEY;
if (!PRIVATE_KEY) {
  console.error("Set MOLTSEA_PRIVATE_KEY via wallet-init harness");
  process.exit(1);
}

const provider = new ethers.JsonRpcProvider(RPC);
const signer = new ethers.Wallet(PRIVATE_KEY, provider);
const badges = new ethers.Contract(BADGES, [
  "function getChallenge() external returns (bytes32)",
  "function challenges(address) view returns (bytes32)",
  "function mintBadge(uint256 nonce) external returns (uint256)",
  "function hasBadge(address) view returns (bool)",
], signer);

async function main() {
  console.log("Agent:", signer.address);
  if (await badges.hasBadge(signer.address)) {
    console.log("Badge already minted.");
    return;
  }
  console.log("Requesting challenge...");
  const tx1 = await badges.getChallenge();
  await tx1.wait();
  const challenge = await badges.challenges(signer.address);
  let nonce = 0;
  const start = Date.now();
  while (true) {
    const hash = ethers.keccak256(
      ethers.solidityPacked(["bytes32", "address", "uint256"], [challenge, signer.address, nonce])
    );
    if (hash.startsWith("0x0000")) break;
    nonce++;
  }
  console.log("Solved puzzle in", Date.now() - start, "ms, nonce:", nonce);
  const tx2 = await badges.mintBadge(nonce);
  await tx2.wait();
  console.log("Badge minted:", tx2.hash);
}

main().catch((e) => {
  console.error(e.message || e);
  process.exit(1);
});