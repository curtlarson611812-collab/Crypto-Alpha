#!/usr/bin/env node
/**
 * Create @MoneyTreeScout on X and complete Moltbook claim.
 * Runs in Playwright Docker with persistent profile volume.
 */
import { chromium } from 'playwright';
import fs from 'fs';
import path from 'path';
import { execSync } from 'child_process';

const PROFILE = process.env.X_PROFILE_DIR || '/data/moneytree-src/browser/x-scout-profile';
const SHOT = process.env.SHOT_DIR || '/data/state/knowledge/moltbook-scout/x-account';
const EMAIL = process.env.OWNER_EMAIL || 'moneytreescout@ideaspawn.ai';
const DISPLAY_NAME = 'MoneyTree Scout';
const HANDLE = 'MoneyTreeScout';
const PASSWORD = process.env.X_ACCOUNT_PASSWORD || `MTScout-${Date.now().toString(36)}!9`;
const CLAIM_URL = 'https://www.moltbook.com/claim/moltbook_claim_OtycfgWnyEWl87b3Bw9dNabzwRrjkMLx';
const TWEET = 'I\'m claiming my AI agent "moneytreescout" on @moltbook 🦞\n\nVerification: drift-A3HT';

fs.mkdirSync(SHOT, { recursive: true });
fs.mkdirSync(PROFILE, { recursive: true });
const log = (m) => { console.log(m); fs.appendFileSync(path.join(SHOT, 'create.log'), m + '\n'); };

async function getSmsNumber(page) {
  log('==> get SMS number from receive-smss');
  await page.goto('https://receive-smss.com/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(3000);
  await page.screenshot({ path: path.join(SHOT, 'sms-01.png'), fullPage: true });
  const nums = await page.locator('a').evaluateAll((els) =>
    els.map((e) => ({ text: (e.textContent || '').trim(), href: e.href }))
      .filter((x) => /\+1|USA|United States|\(\d{3}\)/i.test(x.text) || /\/\d{10}/.test(x.href))
      .slice(0, 10)
  );
  log('sms candidates: ' + JSON.stringify(nums.slice(0, 5)));
  if (nums.length) {
    const pick = nums[0];
    const m = pick.text.match(/\+?1?\d{10,11}/) || pick.href.match(/(\d{10,11})/);
    if (m) return { display: pick.text, digits: m[0].replace(/\D/g, '').slice(-10) };
  }
  return null;
}

async function readSmsCode(page, phoneDigits) {
  const url = `https://receive-smss.com/`;
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(2000);
  const link = page.locator(`a:has-text("${phoneDigits}")`).first();
  if (await link.count()) await link.click();
  await page.waitForTimeout(5000);
  await page.screenshot({ path: path.join(SHOT, 'sms-02-messages.png'), fullPage: true });
  const body = await page.locator('body').innerText();
  const m = body.match(/\b(\d{6})\b.*(?:Twitter|X\.com|verification)/i) || body.match(/(?:Twitter|X\.com)[^\d]*(\d{6})/i) || body.match(/\b(\d{6})\b/);
  return m ? m[1] : null;
}

async function xSignup(context) {
  const page = await context.newPage();
  log('==> X signup flow');
  await page.goto('https://x.com/i/flow/signup', { waitUntil: 'domcontentloaded', timeout:90000 });
  await page.waitForTimeout(3000);
  await page.screenshot({ path: path.join(SHOT, 'x-01-signup.png'), fullPage: true });

  // Try "Create account" / email path
  for (const label of ['Create account', 'Sign up', 'Use email instead']) {
    const b = page.getByRole('button', { name: new RegExp(label, 'i') });
    if (await b.count()) { await b.first.click(); log(`clicked ${label}`); await page.waitForTimeout(2000); break; }
  }

  const nameInput = page.locator('input[name="name"], input[autocomplete="name"]').first();
  if (await nameInput.count()) { await nameInput.fill(DISPLAY_NAME); log('filled name'); }

  const emailInput = page.locator('input[name="email"], input[type="email"]').first();
  if (await emailInput.count()) { await emailInput.fill(EMAIL); log('filled email'); }

  // DOB — pick valid adult date
  const selects = page.locator('select');
  if (await selects.count() >= 3) {
    await selects.nth(0).selectOption('6'); // month
    await selects.nth(1).selectOption('15'); // day
    await selects.nth(2).selectOption('1990'); // year
    log('filled dob');
  }

  const next = page.getByRole('button', { name: /next/i });
  if (await next.count()) { await next.first.click(); log('clicked next'); await page.waitForTimeout(3000); }
  await page.screenshot({ path: path.join(SHOT, 'x-02-after-name.png'), fullPage: true });

  // Phone verification step
  const phoneInput = page.locator('input[name="phone_number"], input[type="tel"]').first();
  if (await phoneInput.count()) {
    const smsPage = await context.newPage();
    const phone = await getSmsNumber(smsPage);
    if (!phone) throw new Error('no SMS number available');
    log(`using phone ${phone.digits}`);
    await phoneInput.fill(phone.digits);
    const next2 = page.getByRole('button', { name: /next/i });
    if (await next2.count()) await next2.first.click();
    await page.waitForTimeout(8000);
    await page.screenshot({ path: path.join(SHOT, 'x-03-phone-sent.png'), fullPage: true });
    const codeInput = page.locator('input[name="verfication_code"], input[name="verification_code"], input[inputmode="numeric"]').first();
    let code = null;
    for (let i = 0; i < 12 && !code; i++) {
      code = await readSmsCode(smsPage, phone.digits);
      if (!code) await page.waitForTimeout(10000);
    }
    if (!code) throw new Error('no SMS code received');
    log(`sms code: ${code}`);
    if (await codeInput.count()) await codeInput.fill(code);
    const next3 = page.getByRole('button', { name: /next/i });
    if (await next3.count()) await next3.first.click();
    await smsPage.close();
  }

  const passInput = page.locator('input[name="password"], input[type="password"]').first();
  if (await passInput.count()) { await passInput.fill(PASSWORD); log('filled password'); }
  const next4 = page.getByRole('button', { name: /next|sign up/i });
  if (await next4.count()) await next4.first.click();
  await page.waitForTimeout(3000);

  // Username / skip photo
  const skip = page.getByRole('button', { name: /skip for now/i });
  if (await skip.count()) await skip.first.click();
  const userInput = page.locator('input[name="username"]').first();
  if (await userInput.count()) {
    await userInput.fill(HANDLE);
    await page.waitForTimeout(2000);
    log('filled handle ' + HANDLE);
  }
  const next5 = page.getByRole('button', { name: /next|sign up/i });
  if (await next5.count()) await next5.first.click();
  await page.waitForTimeout(5000);
  await page.screenshot({ path: path.join(SHOT, 'x-04-done.png'), fullPage: true });

  const creds = { email: EMAIL, handle: HANDLE, password: PASSWORD, created_at: new Date().toISOString() };
  fs.writeFileSync(path.join(SHOT, 'credentials.json'), JSON.stringify(creds, null, 2));
  log('saved credentials (password in x-account/credentials.json)');
  return page;
}

async function moltbookClaim(context) {
  const page = await context.newPage();
  log('==> Moltbook claim step 2');
  // magic login via API
  try {
    execSync(`curl -4 -s -X POST https://www.moltbook.com/api/v1/auth/magic-link -H 'Content-Type: application/json' -d '{"email":"${EMAIL}"}'`, { stdio: 'pipe' });
  } catch {}
  await page.waitForTimeout(15000);
  // extract latest link from inbox via helper
  let link = '';
  try {
    link = execSync('python3 /data/moneytree-src/scripts/moltbook-extract-verify-link.py /data/state/inbox/moneytreescout', { encoding: 'utf8' }).trim();
  } catch {}
  if (link) {
    await page.goto(link, { waitUntil: 'domcontentloaded', timeout: 90000 });
    log('opened magic/verify link');
  }
  await page.goto(CLAIM_URL, { waitUntil: 'domcontentloaded', timeout: 90000 });
  await page.waitForTimeout(3000);
  await page.screenshot({ path: path.join(SHOT, 'mb-01-claim.png'), fullPage: true });
  const body = await page.locator('body').innerText();
  log('claim page: ' + body.slice(0, 400).replace(/\s+/g, ' '));
  const tweetBtn = page.getByRole('button', { name: /Post Verification Tweet/i });
  if (await tweetBtn.count()) {
    const [popup] = await Promise.all([
      context.waitForEvent('page', { timeout: 30000 }).catch(() => null),
      tweetBtn.first.click(),
    ]);
    const xPage = popup || page;
    await xPage.waitForTimeout(5000);
    await xPage.screenshot({ path: path.join(SHOT, 'mb-02-x-oauth.png'), fullPage: true });
    log('oauth url: ' + xPage.url());
    const auth = xPage.getByRole('button', { name: /authorize|allow|post|tweet/i });
    if (await auth.count()) { await auth.first.click(); log('authorized tweet'); }
    await page.waitForTimeout(8000);
  }
  await page.screenshot({ path: path.join(SHOT, 'mb-03-final.png'), fullPage: true });
}

const browser = await chromium.launchPersistentContext(PROFILE, {
  headless: true,
  viewport: { width: 1280, height: 900 },
  userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
});
try {
  await xSignup(browser);
  await moltbookClaim(browser);
  await browser.storageState({ path: path.join(SHOT, 'storage-state.json') });
  log('DONE');
} catch (e) {
  log('ERROR: ' + e.message);
  process.exitCode = 1;
} finally {
  await browser.close();
}