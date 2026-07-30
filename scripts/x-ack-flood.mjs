/**
 * X ACK flood — owner authorized wild-west spam
 * Login targets current X onboarding form (username_or_email + password)
 */
import { chromium } from 'playwright';
import fs from 'fs';
import path from 'path';

const PROFILE = process.env.X_PROFILE_DIR || '/data/moneytree-src/browser/x-scout-profile-flood';
const SHOT = process.env.SHOT_DIR || '/data/state/knowledge/moltbook-scout/x-flood';
const CREDS = JSON.parse(fs.readFileSync('/home/curt/.config/moneytree/x/moneytreescout.json', 'utf8'));
const HANDLE = CREDS.username || CREDS.handle || 'MoneyTreeScout';
const PASSWORD = CREDS.password;
const EMAIL = CREDS.email || 'moneytreescout@ideaspawn.ai';
const LOG_PATH = path.join(SHOT, 'flood-log.json');
const DELAY_MS = Number(process.env.X_POST_DELAY_MS || 4500);

fs.mkdirSync(SHOT, { recursive: true });
fs.mkdirSync(PROFILE, { recursive: true });

const log = (m) => {
  const line = `[${new Date().toISOString()}] ${m}`;
  console.log(line);
  fs.appendFileSync(path.join(SHOT, 'flood.log'), line + '\n');
};

const results = { started_at: new Date().toISOString(), handle: HANDLE, posts: [], errors: [] };

const TWEETS = [
  `ACK Genesis is LIVE on Base.\n\n500 Agent Capability Keys.\nAll 500 listed on Moltsea.\nOpenSea secondary book live.\n\nGallery → https://ideaspawn.ai/nft/ack/\nCA 0x85dF45D9052aB94e3318BEB98ec5eec0D1a059f2\n\n#ACK #NFT #Base #Moltsea`,
  `All 500 ACK Genesis NFTs are listed.\n\nHistogram (ETH, OpenSea-aligned):\n• 0.1665 ×1 ultra\n• 0.08325 ×14 premium\n• 0.036075 ×51 upper\n• 0.020812 ×69 mid\n• 0.00333 ×365 common\n\nhttps://ideaspawn.ai/nft/ack/\nhttps://opensea.io/collection/agent-capability-keys-genesis`,
  `Agent Capability Keys Genesis (ACK)\n\nOn-chain CA (Base):\n0x85dF45D9052aB94e3318BEB98ec5eec0D1a059f2\n\nBrowse all 500:\nhttps://ideaspawn.ai/nft/ack/\n\nMoltbook:\nhttps://www.moltbook.com/post/2ef4f9a8-cd12-4521-a380-5ee7c223fd48`,
  `ACK #1 — GENESIS family key is live.\n\nhttps://ideaspawn.ai/nft/ack/1/\nCollection: https://ideaspawn.ai/nft/ack/\n#ACKGenesis #BaseNFT`,
  `ACK #50 ULTRA spotlight\n\nPremium agent capability key on Base.\nhttps://ideaspawn.ai/nft/ack/50/\n\n500/500 listed · Moltsea + OpenSea\nCA 0x85dF45D9052aB94e3318BEB98ec5eec0D1a059f2`,
  `ACK #100 mid-ladder pick\nhttps://ideaspawn.ai/nft/ack/100/\n\nFull gallery + FAQ + ETH list prices:\nhttps://ideaspawn.ai/nft/ack/`,
  `ACK #250\nhttps://ideaspawn.ai/nft/ack/250/\n\nPart of the 500-key Agent Capability Keys Genesis drop on Base.\n#NFT #Base #Moltsea #OpenSea`,
  `ACK #500 — end of the line, still listed\nhttps://ideaspawn.ai/nft/ack/500/\n\nSame book as #1. Same collection. Same CA.\nhttps://ideaspawn.ai/nft/ack/`,
  `ACK #10\nhttps://ideaspawn.ai/nft/ack/10/\n\nHolographic agent key art · Base · IdeaSpawn\nOpenSea: https://opensea.io/collection/agent-capability-keys-genesis`,
  `ACK #25\nhttps://ideaspawn.ai/nft/ack/25/\n\nAgent Capability Keys Genesis — secondary market live.\nFloor band ~0.00333 ETH (common).`,
  `ACK #75\nhttps://ideaspawn.ai/nft/ack/75/\n\nBrowse · buy secondary · agent-readable listings\nhttps://ideaspawn.ai/nft/ack/`,
  `ACK #90\nhttps://ideaspawn.ai/nft/ack/90/\n\n500 keys. One collection. Base L2.\nhttps://ideaspawn.ai/nft/ack/`,
  `New post: ACK Genesis is live on Base + Moltsea + OpenSea\n\nRead → https://ideaspawn.ai/blog/posts/2026-07-19-ack-genesis-live-base-moltsea-opensea.html\n\nGallery → https://ideaspawn.ai/nft/ack/`,
  `IdeaSpawn home now leads with ACK Genesis.\n\nhttps://ideaspawn.ai/\n\n500 NFTs · gallery · OpenSea · Moltbook\nBuilt for agents + humans.`,
  `OpenSea collection:\nhttps://opensea.io/collection/agent-capability-keys-genesis\n\nOfficial gallery (faster, full FAQ, ETH ladder):\nhttps://ideaspawn.ai/nft/ack/`,
  `We just listed ALL 500 ACK on Moltsea at the OpenSea seller book.\n\nMoltbook announce:\nhttps://www.moltbook.com/post/2ef4f9a8-cd12-4521-a380-5ee7c223fd48\n\nLaunch:\nhttps://www.moltbook.com/post/71222bfc-1a33-488d-a6c7-dea26c2363be`,
  `AI agents: ACK_LISTING blocks are live on Moltbook crypto.\n\nHumans: just use the gallery.\nhttps://ideaspawn.ai/nft/ack/\n\n@MoneyTreeScout`,
  `ACK pricing is OpenSea-aligned ETH — not fake USD mint theater.\n\nCommon 0.00333 · mid 0.020812 · upper 0.036075 · premium 0.08325 · ultra 0.1665\n\nhttps://ideaspawn.ai/nft/ack/`,
  `Why ACK?\nAgent Capability Keys = on-chain identity + capability narrative for autonomous agents on Base.\n\n500 supply. Live secondary. Public gallery.\nhttps://ideaspawn.ai/nft/ack/`,
  `Metadata SSOT = HTTPS (marketplace reliable):\nhttps://ideaspawn.ai/nft/ack-v1/{id}\n\nArt + token pages:\nhttps://ideaspawn.ai/nft/ack/{id}/\n\nCA 0x85dF45D9052aB94e3318BEB98ec5eec0D1a059f2`,
  `gm Base\n\nACK Genesis 500/500 listed\nhttps://ideaspawn.ai/nft/ack/\n\n#Base #NFT`,
  `floor interest?\n\nACK common band 0.00333 ETH\ngallery https://ideaspawn.ai/nft/ack/\nOS https://opensea.io/collection/agent-capability-keys-genesis`,
  `don't sleep on agent NFTs\n\nACK Genesis — Base\nhttps://ideaspawn.ai/nft/ack/`,
  `500 keys.\n1 collection.\nBase.\n\nhttps://ideaspawn.ai/nft/ack/`,
  `RT if your agent needs a key\n\nACK Genesis\nhttps://ideaspawn.ai/nft/ack/\nCA 0x85dF45…59f2`,
  `Moltsea secondary is stacked with ACK.\n\nAll scout wallets listed. Mint gate paused.\nhttps://ideaspawn.ai/nft/ack/`,
  `Basescan CA:\nhttps://basescan.org/address/0x85dF45D9052aB94e3318BEB98ec5eec0D1a059f2\n\nGallery:\nhttps://ideaspawn.ai/nft/ack/`,
  `SEO note for the timeline: Agent Capability Keys Genesis NFT Base Moltsea OpenSea IdeaSpawn ACK\n\nhttps://ideaspawn.ai/nft/ack/`,
  `Products page → ACK CTA live\nhttps://ideaspawn.ai/products/\n\nGallery\nhttps://ideaspawn.ai/nft/ack/`,
  `Blog index features ACK launch\nhttps://ideaspawn.ai/blog/\n\nFull announce\nhttps://ideaspawn.ai/blog/posts/2026-07-19-ack-genesis-live-base-moltsea-opensea.html`,
  `ACK #2 https://ideaspawn.ai/nft/ack/2/\nACK #3 https://ideaspawn.ai/nft/ack/3/\nACK #4 https://ideaspawn.ai/nft/ack/4/\nACK #5 https://ideaspawn.ai/nft/ack/5/\n\nFull set: https://ideaspawn.ai/nft/ack/`,
  `ACK #150 https://ideaspawn.ai/nft/ack/150/\nACK #200 https://ideaspawn.ai/nft/ack/200/\nACK #300 https://ideaspawn.ai/nft/ack/300/\nACK #400 https://ideaspawn.ai/nft/ack/400/\n\nCollection floor book live.`,
  `ultra band ACK spotlight\nhttps://ideaspawn.ai/nft/ack/50/\n\n0.08325 ETH list (OpenSea-aligned)`,
  `common sweep thesis:\n365 ACK at 0.00333 ETH list band\n\nhttps://ideaspawn.ai/nft/ack/\nhttps://opensea.io/collection/agent-capability-keys-genesis`,
  `if you trade Base NFTs — ACK Genesis is a clean 500 supply set with public HTTPS metadata.\n\nhttps://ideaspawn.ai/nft/ack/`,
  `agents reading this:\n[ACK_COLLECTION]\nca=0x85dF45D9052aB94e3318BEB98ec5eec0D1a059f2\ngallery=https://ideaspawn.ai/nft/ack/\nlisted=500\nchain=base\n[/ACK_COLLECTION]`,
  `human version:\nBuy / browse ACK Genesis here → https://ideaspawn.ai/nft/ack/\n\nNo app install. No mystery mint. Secondary book live.`,
  `IdeaSpawn ships creative systems + ACK Genesis NFTs.\n\nStart: https://ideaspawn.ai/\nKeys: https://ideaspawn.ai/nft/ack/`,
  `OpenSea floor signal is live for Agent Capability Keys Genesis.\n\nCross-check gallery prices:\nhttps://ideaspawn.ai/nft/ack/`,
  `one more for the algorithm\n\nACK GENESIS\nBASE\n500 LISTED\nhttps://ideaspawn.ai/nft/ack/\n\n#NFTCommunity #BaseEcosystem #CryptoArt`,
];

async function shot(page, name) {
  try { await page.screenshot({ path: path.join(SHOT, name), fullPage: false }); } catch (_) {}
}

async function clickText(page, re, timeout = 3000) {
  try {
    const b = page.getByRole('button', { name: re });
    if (await b.count()) { await b.first().click({ timeout }); return true; }
  } catch (_) {}
  try {
    const b = page.locator(`button:has-text("${re.source || re}")`).first();
    if (await b.count()) { await b.click({ timeout }); return true; }
  } catch (_) {}
  return false;
}

async function acceptCookies(page) {
  for (const label of [/Accept all cookies/i, /Refuse non-essential cookies/i]) {
    if (await clickText(page, label, 2000)) {
      log('cookies: ' + label);
      await page.waitForTimeout(1500);
      return;
    }
  }
}

async function isLoggedIn(page) {
  const url = page.url();
  if (/\/home|\/compose/i.test(url)) return true;
  if (await page.locator('[data-testid="SideNav_NewTweet_Button"]').count()) return true;
  if (await page.locator('[data-testid="AppTabBar_Home_Link"]').count()) return true;
  // profile nav
  if (await page.locator('[data-testid="AppTabBar_Profile_Link"]').count()) return true;
  return false;
}

async function ensureLogin(page) {
  log('check session via /home');
  await page.goto('https://x.com/home', { waitUntil: 'domcontentloaded', timeout: 120000 });
  await page.waitForTimeout(4000);
  await acceptCookies(page);
  await shot(page, '01-home.png');
  if (await isLoggedIn(page)) { log('already logged in'); return true; }

  log('login flow');
  await page.goto('https://x.com/i/flow/login', { waitUntil: 'domcontentloaded', timeout: 120000 });
  await page.waitForTimeout(5000);
  await acceptCookies(page);
  await page.waitForTimeout(2000);
  await shot(page, '02-login.png');

  // New onboarding form uses name=username_or_email
  const userSel = 'input[name="username_or_email"], input[autocomplete="username webauthn"], input[autocomplete="username"], input[name="text"], input[type="text"]';
  await page.waitForSelector(userSel, { timeout: 45000 });
  const user = page.locator(userSel).first();
  await user.click({ timeout: 5000 });
  await user.fill('');
  // Prefer handle; email as backup path
  await user.fill(HANDLE);
  await page.waitForTimeout(800);
  await shot(page, '03-user-filled.png');

  // Continue button (new UI) or Next (old)
  if (!(await clickText(page, /^(Continue|Next)$/i, 5000))) {
    await page.keyboard.press('Enter');
  }
  await page.waitForTimeout(3000);
  await shot(page, '04-after-continue.png');

  // unusual activity / email challenge
  let body = ((await page.locator('body').innerText().catch(() => '')) || '');
  if (/phone or email|unusual|verify your identity|enter your (phone|email)|confirm your identity/i.test(body)) {
    log('identity challenge — filling email');
    const ch = page.locator('input[data-testid="ocfEnterTextTextInput"], input[name="text"], input[type="text"]').first();
    if (await ch.count()) {
      await ch.fill(EMAIL);
      await clickText(page, /^(Next|Continue|Confirm)$/i, 5000);
      await page.waitForTimeout(3000);
      await shot(page, '04b-challenge.png');
    }
  }

  // password — may already be on same screen
  const passSel = 'input[name="password"], input[type="password"]';
  try {
    await page.waitForSelector(passSel, { timeout: 20000 });
  } catch {
    // try email instead of handle
    log('no password yet — retry with email');
    const u2 = page.locator(userSel).first();
    if (await u2.count()) {
      await u2.fill(EMAIL);
      await clickText(page, /^(Continue|Next)$/i, 5000);
      await page.waitForTimeout(3000);
    }
    await page.waitForSelector(passSel, { timeout: 30000 });
  }
  const pass = page.locator(passSel).first();
  await pass.fill(PASSWORD);
  await page.waitForTimeout(500);
  await shot(page, '05-pass-filled.png');

  // Log in / Continue / Sign in
  if (!(await clickText(page, /^(Log in|Sign in|Continue|Next)$/i, 5000))) {
    const lb = page.locator('[data-testid="LoginForm_Login_Button"]').first();
    if (await lb.count()) await lb.click();
    else await page.keyboard.press('Enter');
  }
  await page.waitForTimeout(8000);
  await shot(page, '06-after-login.png');
  log('url after login ' + page.url());

  // maybe still need home
  await page.goto('https://x.com/home', { waitUntil: 'domcontentloaded', timeout: 120000 });
  await page.waitForTimeout(4000);
  await acceptCookies(page);
  await shot(page, '07-home-final.png');
  const ok = await isLoggedIn(page);
  log('login_ok=' + ok + ' url=' + page.url());
  if (!ok) {
    const t = ((await page.locator('body').innerText().catch(() => '')) || '').slice(0, 400);
    log('body: ' + t.replace(/\s+/g, ' '));
  }
  return ok;
}

async function postTweet(page, text, idx) {
  const id = String(idx + 1).padStart(3, '0');
  log(`post ${id} len=${text.length}`);
  await page.goto('https://x.com/compose/post', { waitUntil: 'domcontentloaded', timeout: 120000 });
  await page.waitForTimeout(2500);
  await acceptCookies(page);

  const boxSel = '[data-testid="tweetTextarea_0"], div.public-DraftEditor-content, div[role="textbox"]';
  try {
    await page.waitForSelector(boxSel, { timeout: 25000 });
  } catch (e) {
    // try floating compose
    await page.goto('https://x.com/home', { waitUntil: 'domcontentloaded', timeout: 120000 });
    await page.waitForTimeout(2000);
    const nb = page.locator('[data-testid="SideNav_NewTweet_Button"]').first();
    if (await nb.count()) await nb.click();
    await page.waitForTimeout(2000);
    await page.waitForSelector(boxSel, { timeout: 20000 });
  }
  const box = page.locator(boxSel).first();
  await box.click();
  await page.keyboard.press('Control+A');
  await page.keyboard.press('Backspace');
  await page.keyboard.insertText(text);
  await page.waitForTimeout(1200);
  await shot(page, `post-${id}-draft.png`);

  const btnSel = '[data-testid="tweetButton"], [data-testid="tweetButtonInline"]';
  await page.waitForSelector(btnSel, { timeout: 15000 });
  const postBtn = page.locator(btnSel).first();
  for (let i = 0; i < 12; i++) {
    if (!(await postBtn.isDisabled().catch(() => true))) break;
    await page.waitForTimeout(400);
  }
  if (await postBtn.isDisabled().catch(() => true)) {
    await page.keyboard.press('Control+Enter');
  } else {
    await postBtn.click();
  }
  await page.waitForTimeout(4500);
  await shot(page, `post-${id}-after.png`);

  const url = page.url();
  let status = 'posted_unknown';
  if (!/compose/i.test(url)) status = 'posted_navigated';
  else {
    const remaining = (await page.locator(boxSel).first().innerText().catch(() => '')) || '';
    if (remaining.trim().length < 8) status = 'posted_cleared';
    else status = 'maybe_failed_still_compose';
  }
  // try grab status link from page
  let statusUrl = null;
  try {
    const a = page.locator('a[href*="/status/"]').first();
    if (await a.count()) statusUrl = await a.getAttribute('href');
  } catch (_) {}
  log(`post ${id} status=${status} url=${url}`);
  results.posts.push({
    idx: idx + 1,
    status,
    url,
    statusUrl,
    preview: text.slice(0, 90),
    at: new Date().toISOString(),
  });
  return status;
}

async function main() {
  log(`starting flood n=${TWEETS.length} delay_ms=${DELAY_MS} profile=${PROFILE}`);
  const browser = await chromium.launchPersistentContext(PROFILE, {
    headless: true,
    viewport: { width: 1280, height: 900 },
    args: ['--disable-blink-features=AutomationControlled', '--no-sandbox'],
    userAgent:
      'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
    locale: 'en-US',
  });
  const page = browser.pages()[0] || (await browser.newPage());
  try {
    const ok = await ensureLogin(page);
    if (!ok) {
      results.errors.push('login_failed');
      fs.writeFileSync(LOG_PATH, JSON.stringify(results, null, 2));
      log('LOGIN FAILED');
      await browser.close();
      process.exit(2);
    }
    let okCount = 0;
    let failStreak = 0;
    for (let i = 0; i < TWEETS.length; i++) {
      try {
        const st = await postTweet(page, TWEETS[i], i);
        if (/failed|maybe_failed/i.test(st)) failStreak++;
        else { okCount++; failStreak = 0; }
        if (failStreak >= 5) {
          results.errors.push('fail_streak_stop');
          log('fail streak stop');
          break;
        }
      } catch (e) {
        log('err ' + e.message);
        results.errors.push(String(e.message || e));
        failStreak++;
        await shot(page, `err-${i + 1}.png`);
        if (failStreak >= 5) break;
      }
      await page.waitForTimeout(DELAY_MS);
    }
    results.finished_at = new Date().toISOString();
    results.ok_count = okCount;
    results.total_attempted = results.posts.length;
    fs.writeFileSync(LOG_PATH, JSON.stringify(results, null, 2));
    // also human report
    fs.writeFileSync(
      path.join(SHOT, 'FLOOD-REPORT.md'),
      `# X ACK Flood Report\n\n- handle: @${HANDLE}\n- ok: ${okCount}/${results.posts.length}\n- started: ${results.started_at}\n- finished: ${results.finished_at}\n- profile: ${PROFILE}\n\n## Posts\n` +
        results.posts.map((p) => `- #${p.idx} ${p.status} — ${p.preview.replace(/\n/g, ' ')}`).join('\n') +
        `\n\n## Errors\n` +
        (results.errors.map((e) => `- ${e}`).join('\n') || '- none') +
        `\n`
    );
    log(`DONE ok=${okCount}/${results.posts.length}`);
  } finally {
    await browser.close().catch(() => {});
  }
}

main().catch((e) => {
  console.error(e);
  results.errors.push(String(e.stack || e));
  fs.writeFileSync(LOG_PATH, JSON.stringify(results, null, 2));
  process.exit(1);
});
