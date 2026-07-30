#!/usr/bin/env node
/**
 * Headless Moltbook claim flow — email step + inbox poll.
 * X OAuth/tweet step requires human or separate X automation.
 */
import { chromium } from 'playwright';
import fs from 'fs';
import path from 'path';

const CLAIM_URL = process.env.CLAIM_URL ||
  'https://www.moltbook.com/claim/moltbook_claim_OtycfgWnyEWl87b3Bw9dNabzwRrjkMLx';
const EMAIL = process.env.OWNER_EMAIL || 'moneytreescout@ideaspawn.ai';
const INBOX_DIR = process.env.INBOX_DIR || '/data/state/inbox/moneytreescout';
const SCREENSHOT_DIR = process.env.SCREENSHOT_DIR || '/data/state/knowledge/moltbook-scout/claim-screenshots';

fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

async function latestInboxLink() {
  if (!fs.existsSync(INBOX_DIR)) return null;
  const files = fs.readdirSync(INBOX_DIR).filter((f) => f.endsWith('.json')).sort().reverse();
  for (const f of files) {
    const data = JSON.parse(fs.readFileSync(path.join(INBOX_DIR, f), 'utf8'));
    const blob = JSON.stringify(data);
    const m = blob.match(/https?:\/\/[^\s"']*moltbook[^\s"']*/i);
    if (m && !m[0].includes('/claim/moltbook_claim_')) return m[0];
    const m2 = blob.match(/https?:\/\/[^\s"']+/g);
    if (m2) {
      for (const u of m2) {
        if (/verify|confirm|token|setup|login/i.test(u)) return u;
      }
    }
  }
  return null;
}

async function pollInbox(maxSec = 120) {
  const start = Date.now();
  while (Date.now() - start < maxSec * 1000) {
    const link = await latestInboxLink();
    if (link) return link;
    await new Promise((r) => setTimeout(r, 5000));
  }
  return null;
}

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage();
const log = [];

try {
  log.push(`open ${CLAIM_URL}`);
  await page.goto(CLAIM_URL, { waitUntil: 'networkidle', timeout: 60000 });
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '01-claim-loaded.png'), fullPage: true });

  const emailInput = page.locator('input[type="email"], input[name*="email" i], input[placeholder*="email" i]').first();
  if (await emailInput.count()) {
    await emailInput.fill(EMAIL);
    log.push(`filled email ${EMAIL}`);
  } else {
    log.push('no email input found — dumping visible buttons/inputs');
    const inputs = await page.locator('input').evaluateAll((els) =>
      els.map((e) => ({ type: e.type, name: e.name, placeholder: e.placeholder, id: e.id }))
    );
    log.push(JSON.stringify(inputs));
  }

  const continueBtn = page.getByRole('button', { name: /continue|verify|send|next|claim|submit/i }).first();
  if (await continueBtn.count()) {
    await continueBtn.click();
    log.push('clicked continue');
    await page.waitForTimeout(3000);
  }

  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '02-after-email.png'), fullPage: true });
  const bodyText = await page.locator('body').innerText();
  log.push('page_text_snip: ' + bodyText.slice(0, 500).replace(/\s+/g, ' '));

  log.push('polling inbox for verification link...');
  const verifyLink = await pollInbox(90);
  if (verifyLink) {
    log.push(`inbox link: ${verifyLink}`);
    await page.goto(verifyLink, { waitUntil: 'networkidle', timeout: 60000 });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '03-after-email-link.png'), fullPage: true });
    log.push('after verify link: ' + (await page.locator('body').innerText()).slice(0, 400).replace(/\s+/g, ' '));
  } else {
    log.push('no verification link in inbox within 90s');
  }

  await page.screenshot({ path: path.join(SCREENSHOT_DIR, '04-final.png'), fullPage: true });
} catch (err) {
  log.push(`ERROR: ${err.message}`);
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'error.png'), fullPage: true }).catch(() => {});
} finally {
  fs.writeFileSync(path.join(SCREENSHOT_DIR, 'claim-browser.log'), log.join('\n') + '\n');
  console.log(log.join('\n'));
  await browser.close();
}