/**
 * Cloudflare Email Worker — routes *@ideaspawn.ai mail to MoneyTree inbox webhook.
 * Deploy: setup-ideaspawn-email.sh (requires CF_API_TOKEN)
 */
export default {
  async email(message, env) {
    const raw = await new Response(message.raw).text();
    const payload = {
      id: crypto.randomUUID(),
      received_at: new Date().toISOString(),
      from: message.from,
      to: message.to,
      subject: message.headers.get("subject") || "",
      text: raw.slice(0, 200000),
      headers: Object.fromEntries(message.headers),
    };

    const hook = env.INBOX_WEBHOOK_URL;
    const secret = env.INBOX_WEBHOOK_SECRET;
    if (!hook || !secret) {
      console.error("INBOX_WEBHOOK_URL or INBOX_WEBHOOK_SECRET missing");
      return;
    }

    const res = await fetch(hook, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${secret}`,
      },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      console.error("Webhook failed", res.status, await res.text());
    }
  },
};