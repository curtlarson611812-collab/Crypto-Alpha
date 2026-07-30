/**
 * Base wallet utilities — keys written to disk only, never logged.
 */
import { ethers } from "ethers";
import fs from "fs";

const RPC = "https://mainnet.base.org";

async function create(outPath) {
  const wallet = ethers.Wallet.createRandom();
  const payload = {
    address: wallet.address,
    privateKey: wallet.privateKey,
    network: "base-mainnet",
    agent: "moneytreescout",
    created: new Date().toISOString(),
    note: "Dedicated agent wallet — never fund personal wallet; HITL only",
  };
  fs.writeFileSync(outPath, JSON.stringify(payload, null, 2) + "\n", { mode: 0o600 });
  console.log("Created wallet:", wallet.address);
  console.log("Saved to:", outPath);
  console.log("Fund with ~0.02 ETH on Base before badge/deploy/mint.");
}

async function balance(path) {
  const data = JSON.parse(fs.readFileSync(path, "utf8"));
  const provider = new ethers.JsonRpcProvider(RPC);
  const bal = await provider.getBalance(data.address);
  console.log("Address:", data.address);
  console.log("Balance:", ethers.formatEther(bal), "ETH");
}

const [cmd, arg] = process.argv.slice(2);
if (cmd === "create") await create(arg);
else if (cmd === "balance") await balance(arg);
else {
  console.log("Usage: node wallet.mjs create <path> | balance <path>");
  process.exit(1);
}