# GSC verification drop convention (ideaspawn.ai)

**Status:** READY — waiting on owner token from Google Search Console.  
**Do not invent** a `google-site-verification` code.

## Preferred method: HTML file (root)

1. In GSC → Add property → URL-prefix `https://ideaspawn.ai/` → **HTML file** method.
2. Google shows a filename like `googleXXXXXXXX.html` and file contents.
3. On this host, from `public-site/`:

```bash
./apply-gsc-html-verify.sh googleXXXXXXXX.html --content 'google-site-verification: XXXXXXXX'
# or simply:
./apply-gsc-html-verify.sh XXXXXXXX
```

4. Deploy/sync `public-site` the usual way so the file is live at:

`https://ideaspawn.ai/googleXXXXXXXX.html`

5. Click **Verify** in GSC. Keep the file permanently.

## Alternate: HTML meta tag

Edit `index.html` `<head>` and uncomment/replace:

```html
<meta name="google-site-verification" content="PASTE_TOKEN_FROM_GSC_HERE" />
```

(A commented placeholder already exists in `index.html`.)

## Alternate: DNS TXT (Cloudflare)

NS is Cloudflare (`zahir`/`magdalena`). In Cloudflare DNS for `ideaspawn.ai`:

- Type: `TXT`
- Name: `@` (or host Google specifies)
- Content: `google-site-verification=TOKEN_FROM_GSC`

No deploy needed; wait for DNS TTL then Verify.

## After verify

Submit sitemap: `https://ideaspawn.ai/sitemap.xml`  
URL Inspection samples: `/`, `/nft/ack/`, `/blog/`, latest ACK post, sample tokens `/nft/ack/1/` … `/nft/ack/50/`.

Full owner runbook: `/data/state/knowledge/moltbook-scout/nft-package-ack-v1/GSC-OWNER-HITL-100.md`
