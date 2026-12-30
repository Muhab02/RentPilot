import hashlib
import hmac
import json
import os
import requests
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from .models import BillingPlan, BillingSubscription

PLANS = {
    "starter": {"name": "RentPilot Starter", "amount": int(os.getenv("RENTPILOT_STARTER_NGN", "5000"))},
    "professional": {"name": "RentPilot Professional", "amount": int(os.getenv("RENTPILOT_PROFESSIONAL_NGN", "10000"))},
    "business": {"name": "RentPilot Business", "amount": int(os.getenv("RENTPILOT_BUSINESS_NGN", "20000"))},
}


def paystack_request(path, payload):
    secret = os.getenv("PAYSTACK_SECRET_KEY", "")
    if not secret:
        raise ValueError("Paystack is not configured yet. Add PAYSTACK_SECRET_KEY to your .env file.")
    response = requests.post(
        f"https://api.paystack.co/{path}",
        headers={"Authorization": f"Bearer {secret}", "Content-Type": "application/json"},
        json=payload, timeout=20,
    )
    data = response.json()
    if not response.ok or not data.get("status"):
        raise ValueError(data.get("message", "Paystack request failed."))
    return data["data"]


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def billing_plans(request):
    return Response([{"tier": key, "name": val["name"], "amount_ngn": val["amount"], "interval": "monthly"} for key, val in PLANS.items()])


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def start_checkout(request):
    tier = str(request.data.get("tier", "")).lower()
    if tier not in PLANS:
        return Response({"detail": "Choose a valid subscription plan."}, status=400)
    if not request.user.email:
        return Response({"detail": "Add an email address to your account before subscribing."}, status=400)
    config = PLANS[tier]
    secret_key = os.getenv("PAYSTACK_SECRET_KEY", "")
    paystack_environment = "live" if secret_key.startswith("sk_live_") else "test"
    try:
        with transaction.atomic():
            plan, created = BillingPlan.objects.select_for_update().get_or_create(
                tier=tier,
                defaults={"name": config["name"], "amount_ngn": config["amount"]},
            )
            if created or not plan.paystack_plan_code or plan.amount_ngn != config["amount"] or plan.paystack_environment != paystack_environment:
                remote = paystack_request("plan", {
                    "name": config["name"], "interval": "monthly",
                    "amount": config["amount"] * 100, "currency": "NGN",
                    "description": "Monthly RentPilot software subscription",
                })
                plan.name = config["name"]
                plan.amount_ngn = config["amount"]
                plan.paystack_plan_code = remote["plan_code"]
                plan.paystack_environment = paystack_environment
                plan.save()
        checkout = paystack_request("transaction/initialize", {
            "email": request.user.email,
            "amount": config["amount"] * 100,
            "currency": "NGN",
            "plan": plan.paystack_plan_code,
            "callback_url": os.getenv("PAYSTACK_CALLBACK_URL", "http://localhost:5173/billing/return"),
            "metadata": {"rentpilot_user_id": request.user.id, "rentpilot_tier": tier},
        })
        BillingSubscription.objects.update_or_create(
            owner=request.user,
            defaults={"tier": tier, "status": "pending", "amount_ngn": config["amount"], "checkout_reference": checkout["reference"]},
        )
        return Response({"authorization_url": checkout["authorization_url"], "reference": checkout["reference"]})
    except (ValueError, requests.RequestException) as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_subscription(request):
    sub = BillingSubscription.objects.filter(owner=request.user).first()
    if not sub:
        return Response({"status": "free", "tier": None})
    return Response({"status": sub.status, "tier": sub.tier, "amount_ngn": sub.amount_ngn,
                     "next_payment_date": sub.next_payment_date, "subscription_code": sub.paystack_subscription_code})


def _is_rentpilot_plan(plan):
    """Renewal charges carry the plan, not our checkout metadata."""
    if not isinstance(plan, dict) or not plan.get("plan_code"):
        return False
    # Name match covers subscribers still on a plan from before a price change.
    return (BillingPlan.objects.filter(paystack_plan_code=plan["plan_code"]).exists()
            or plan.get("name") in {p["name"] for p in PLANS.values()})


@api_view(["POST"])
@permission_classes([AllowAny])
def paystack_webhook(request):
    # Support Paystack's current timestamped signing secret and legacy secret-key signature.
    signing_secret = os.getenv("PAYSTACK_WEBHOOK_SECRET", "")
    modern_header = request.headers.get("paystack-signature", "")
    valid = False
    if signing_secret and modern_header:
        try:
            parts = dict(item.split("=", 1) for item in modern_header.split(",") if "=" in item)
            timestamp = int(parts.get("t", "0"))
            if abs(int(timezone.now().timestamp()) - timestamp) <= 300:
                signed = f"{timestamp}.".encode() + request.body
                digest = hmac.new(signing_secret.encode(), signed, hashlib.sha512).hexdigest()
                valid = any(hmac.compare_digest(digest, item.split(":", 1)[-1])
                            for item in modern_header.split(",") if item.startswith("v1="))
        except (ValueError, TypeError):
            valid = False
    legacy_secret = os.getenv("PAYSTACK_SECRET_KEY", "").encode()
    legacy_signature = request.headers.get("x-paystack-signature", "")
    if not valid and legacy_secret and legacy_signature:
        digest = hmac.new(legacy_secret, request.body, hashlib.sha512).hexdigest()
        valid = hmac.compare_digest(digest, legacy_signature)
    if not valid:
        return HttpResponse(status=401)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return HttpResponse(status=400)
    event, data = payload.get("event"), payload.get("data", {})
    metadata = data.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}
    # One Paystack webhook URL can safely dispatch rent charges and SaaS subscriptions.
    if event == "charge.success" and metadata.get("purpose") == "rent_payment":
        from .rent_payments import process_rent_payment_event
        return process_rent_payment_event(data)
    # Never treat an unrelated charge as a RentPilot SaaS subscription payment.
    if event == "charge.success" and not (metadata.get("rentpilot_tier") or data.get("subscription_code")
                                          or _is_rentpilot_plan(data.get("plan"))):
        return HttpResponse(status=200)
    customer = data.get("customer") or {}
    email = customer.get("email")
    from django.contrib.auth import get_user_model
    User = get_user_model()
    user = User.objects.filter(email__iexact=email).first() if email else None
    if user:
        sub, _ = BillingSubscription.objects.get_or_create(owner=user, defaults={"tier": "starter", "amount_ngn": 0})
        if event in ("subscription.create", "charge.success"):
            sub.status = "active"
            sub.paystack_subscription_code = data.get("subscription_code") or sub.paystack_subscription_code
            sub.paystack_customer_code = customer.get("customer_code") or sub.paystack_customer_code
            sub.checkout_reference = data.get("reference") or sub.checkout_reference
            sub.last_payment_at = timezone.now()
            sub.save()
        elif event == "invoice.payment_failed":
            sub.status = "attention"
            sub.save(update_fields=["status", "updated_at"])
        elif event in ("subscription.disable", "subscription.not_renew"):
            sub.status = "cancelled" if event == "subscription.disable" else "non_renewing"
            sub.save(update_fields=["status", "updated_at"])
    return HttpResponse(status=200)
