#!/usr/bin/env python3
"""
MoneyTree Payments Tool (MCP-style wrapper)

Initial scaffold for handling real capital allocation and payments.

Recommended stack (as of 2026):
- Primary: Stripe (best API, webhooks, products, checkout, billing)
- Secondary: PayPal (good for certain markets and one-off payments)
- Backup: Wise (excellent for international transfers with low fees)

This file is a starting point. It currently contains:
- Placeholder functions for creating products, checkout sessions, invoices, etc.
- Basic safety (dry-run mode, logging, human confirmation hooks)

In production this should be connected to real API keys via environment variables and should include proper audit logging + approval gates for anything over small test amounts.
"""

import os
from datetime import datetime, timezone
from pathlib import Path

# === Configuration ===
STRIPE_API_KEY = os.getenv("STRIPE_API_KEY", "sk_test_...")  # Set real key in env
PAYPAL_CLIENT_ID = os.getenv("PAYPAL_CLIENT_ID")
PAYPAL_SECRET = os.getenv("PAYPAL_SECRET")

DRY_RUN = os.getenv("PAYMENTS_DRY_RUN", "true").lower() == "true"

try:
    from organizer.paths import STATE_DIR
    LOG_FILE = STATE_DIR / "logs" / "payments.log"
except ImportError:
    LOG_FILE = Path("/data/state/logs/payments.log")
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

def log_payment(action: str, details: dict):
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action,
        "dry_run": DRY_RUN,
        **details
    }
    with open(LOG_FILE, "a") as f:
        f.write(str(entry) + "\n")
    print(f"[PAYMENTS] {action}: {details}")

# === Stripe Helpers (recommended primary) ===

def create_product(name: str, description: str = "") -> dict:
    """Create a Stripe product."""
    if DRY_RUN:
        log_payment("create_product (dry run)", {"name": name, "description": description})
        return {"id": "prod_dry_" + name.lower().replace(" ", "_"), "name": name}

    import stripe
    stripe.api_key = STRIPE_API_KEY
    product = stripe.Product.create(name=name, description=description)
    log_payment("create_product", {"id": product.id, "name": name})
    return product

def create_checkout_session(price_id: str, success_url: str, cancel_url: str, quantity: int = 1) -> dict:
    """Create a Stripe Checkout session."""
    if DRY_RUN:
        log_payment("create_checkout_session (dry run)", {"price_id": price_id, "quantity": quantity})
        return {"url": "https://checkout.stripe.com/dry-run-session"}

    import stripe
    stripe.api_key = STRIPE_API_KEY
    session = stripe.checkout.Session.create(
        success_url=success_url,
        cancel_url=cancel_url,
        line_items=[{"price": price_id, "quantity": quantity}],
        mode="payment",
    )
    log_payment("create_checkout_session", {"session_id": session.id, "url": session.url})
    return session

# === PayPal Helpers (secondary) ===

def create_paypal_invoice(amount: float, currency: str = "USD", description: str = "") -> dict:
    if DRY_RUN:
        log_payment("create_paypal_invoice (dry run)", {"amount": amount, "currency": currency})
        return {"id": "INV-DRY-" + str(int(amount)), "status": "draft"}

    # Real PayPal API integration would go here (using paypalrestsdk or direct HTTP)
    log_payment("create_paypal_invoice (not implemented)", {"amount": amount})
    return {"error": "PayPal integration not yet implemented"}

# === Safety / Approval Hooks ===

def request_human_approval(action: str, details: dict) -> bool:
    """Placeholder for human approval gate. In real use this should integrate with the dashboard or notification channel."""
    print(f"\n[APPROVAL REQUIRED] {action}")
    print(f"Details: {details}")
    response = input("Approve? (yes/no): ").strip().lower()
    approved = response in ("yes", "y")
    log_payment("human_approval", {"action": action, "approved": approved, "details": details})
    return approved

# === Example Usage ===

if __name__ == "__main__":
    print("MoneyTree Payments Tool - Dry Run Mode" if DRY_RUN else "MoneyTree Payments Tool - LIVE MODE")

    # Example: Create a product for one of the OPM opportunities
    product = create_product("AI-Notion Templates Pack", "Premium Notion templates + AI automation pack")
    print("Product:", product)
