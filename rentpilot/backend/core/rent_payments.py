"""Paystack rent collection and landlord settlement onboarding.

RentPilot's platform share is configured as 2% on each landlord subaccount.
Paystack's `percentage_charge` is the percentage retained by the main account;
therefore the landlord subaccount receives the remaining 98% before fees.
"""
import os
import re
import uuid
from decimal import Decimal, InvalidOperation

import requests
from django.db import transaction
from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Tenant, Payment, LandlordPaystackAccount

PAYSTACK_BASE = "https://api.paystack.co"
PLATFORM_COMMISSION_PERCENT = int(os.getenv("RENTPILOT_RENT_COMMISSION_PERCENT", "2"))
if not 0 <= PLATFORM_COMMISSION_PERCENT <= 100:
    raise RuntimeError("RENTPILOT_RENT_COMMISSION_PERCENT must be between 0 and 100.")


def _headers():
    key = os.getenv("PAYSTACK_SECRET_KEY", "")
    if not key:
        raise ValueError("Paystack is not configured. Add PAYSTACK_SECRET_KEY to the backend environment.")
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def _paystack(method, path, *, params=None, payload=None):
    response = requests.request(method, f"{PAYSTACK_BASE}/{path.lstrip('/')}",
                                headers=_headers(), params=params, json=payload, timeout=25)
    try:
        result = response.json()
    except ValueError:
        raise ValueError("Paystack returned an unreadable response.")
    if not response.ok or not result.get("status"):
        raise ValueError(result.get("message", "Paystack request failed."))
    return result.get("data", {})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def paystack_nigerian_banks(request):
    try:
        data = _paystack("GET", "bank", params={"country": "nigeria", "perPage": 200})
        return Response([{"name": item.get("name"), "code": str(item.get("code"))}
                         for item in data if item.get("name") and item.get("code")])
    except (ValueError, requests.RequestException) as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def connect_landlord_bank(request):
    """Verify a landlord's bank account, then create their Paystack subaccount."""
    user = request.user
    if not user.email:
        return Response({"detail": "Add a verified email address before connecting a settlement account."}, status=400)
    account_number = re.sub(r"\s+", "", str(request.data.get("account_number", "")))
    bank_code = str(request.data.get("bank_code", "")).strip()
    business_name = str(request.data.get("business_name", "")).strip() or user.get_full_name() or user.username
    if not re.fullmatch(r"\d{10}", account_number) or not bank_code:
        return Response({"detail": "Provide a valid 10-digit Nigerian account number and Paystack bank code."}, status=400)
    if LandlordPaystackAccount.objects.filter(owner=user).exists():
        return Response({"detail": "A settlement account is already connected. Contact support to change it."}, status=409)
    try:
        resolved = _paystack("GET", "bank/resolve", params={"account_number": account_number, "bank_code": bank_code})
        resolved_name = str(resolved.get("account_name", "")).strip()
        supplied_name = str(request.data.get("account_name", "")).strip()
        if not resolved_name:
            return Response({"detail": "Paystack could not verify the account name."}, status=400)
        if supplied_name and re.sub(r"\s+", " ", supplied_name).casefold() != re.sub(r"\s+", " ", resolved_name).casefold():
            return Response({"detail": "The account name does not match Paystack's verified account name.", "verified_account_name": resolved_name}, status=400)
        sub = _paystack("POST", "subaccount", payload={
            "business_name": business_name,
            "settlement_bank": bank_code,
            "account_number": account_number,
            "percentage_charge": PLATFORM_COMMISSION_PERCENT,
            "primary_contact_email": user.email,
            "currency": "NGN",
            "description": f"RentPilot landlord rent settlements; RentPilot platform share {PLATFORM_COMMISSION_PERCENT}%",
        })
        record = LandlordPaystackAccount.objects.create(
            owner=user, subaccount_code=sub["subaccount_code"], bank_code=bank_code,
            bank_name=str(request.data.get("bank_name", ""))[:100],
            account_name=resolved_name, account_number_last4=account_number[-4:],
            percentage_charge=PLATFORM_COMMISSION_PERCENT,
        )
        return Response({"connected": True, "account_name": record.account_name,
                         "account_number_last4": record.account_number_last4,
                         "commission_percent": PLATFORM_COMMISSION_PERCENT,
                         "landlord_share_percent": 100-PLATFORM_COMMISSION_PERCENT}, status=201)
    except (ValueError, requests.RequestException) as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def landlord_settlement_account(request):
    account = LandlordPaystackAccount.objects.filter(owner=request.user, is_active=True).first()
    if not account:
        return Response({"connected": False, "commission_percent": PLATFORM_COMMISSION_PERCENT})
    return Response({"connected": True, "account_name": account.account_name,
                     "account_number_last4": account.account_number_last4,
                     "bank_name": account.bank_name,
                     "commission_percent": account.percentage_charge,
                     "landlord_share_percent": 100-account.percentage_charge})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def start_rent_checkout(request):
    """Landlord creates a tenant checkout link; tenant pays on hosted Paystack checkout."""
    tenant_id = request.data.get("tenant_id")
    rent_period = str(request.data.get("rent_period", "")).strip()
    if not tenant_id or not rent_period or len(rent_period) > 40:
        return Response({"detail": "tenant_id and a rent_period (up to 40 characters) are required."}, status=400)
    tenant = Tenant.objects.filter(pk=tenant_id, owner=request.user, status="active").select_related("property").first()
    if not tenant:
        return Response({"detail": "Active tenant not found in your account."}, status=404)
    if not tenant.email:
        return Response({"detail": "Add the tenant's email address before creating a payment link."}, status=400)
    account = LandlordPaystackAccount.objects.filter(owner=request.user, is_active=True).first()
    if not account:
        return Response({"detail": "Connect and verify your landlord bank account before collecting online rent."}, status=400)
    try:
        amount = Decimal(str(request.data.get("amount", tenant.property.monthly_rent)))
        if amount <= 0 or amount.as_tuple().exponent < -2:
            raise InvalidOperation
    except (InvalidOperation, TypeError, ValueError):
        return Response({"detail": "Rent amount must be a positive NGN amount with no more than 2 decimal places."}, status=400)
    existing = Payment.objects.filter(owner=request.user, tenant=tenant, rent_period__iexact=rent_period)
    paid = existing.filter(status="success").aggregate(total=Sum("amount"))["total"] or 0
    if paid >= tenant.property.monthly_rent:
        return Response({"detail": "Rent for this period is already fully paid."}, status=409)
    split = {"commission_percent": account.percentage_charge,
             "landlord_share_percent": 100 - account.percentage_charge}
    pending = existing.filter(status="pending", amount=amount).exclude(authorization_url="").first()
    if pending:
        return Response({"authorization_url": pending.authorization_url, "reference": pending.reference,
                         "amount_ngn": str(pending.amount), **split}, status=200)
    reference = f"RP-RENT-{uuid.uuid4().hex[:24].upper()}"
    try:
        checkout = _paystack("POST", "transaction/initialize", payload={
            "email": tenant.email,
            "amount": int(amount * 100),
            "currency": "NGN",
            "reference": reference,
            "subaccount": account.subaccount_code,
            "bearer": "subaccount",
            "metadata": {
                "purpose": "rent_payment", "rentpilot_owner_id": request.user.id,
                "rentpilot_tenant_id": tenant.id, "rentpilot_rent_period": rent_period,
                "rentpilot_commission_percent": account.percentage_charge,
            },
            "callback_url": os.getenv("PAYSTACK_RENT_CALLBACK_URL", os.getenv("PAYSTACK_CALLBACK_URL", "http://localhost:5173/payments/return")),
        })
        Payment.objects.create(owner=request.user, tenant=tenant, amount=amount,
                               payment_date=timezone.localdate(), rent_period=rent_period,
                               method="card", reference=reference,
                               paystack_reference=reference, status="pending",
                               authorization_url=checkout["authorization_url"])
        return Response({"authorization_url": checkout["authorization_url"], "reference": reference,
                         "amount_ngn": str(amount), **split}, status=201)
    except (ValueError, requests.RequestException) as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


def process_rent_payment_event(data):
    """Process a rent charge after the caller has validated the Paystack signature."""
    reference = str(data.get("reference", ""))
    if not reference:
        return HttpResponse(status=400)
    try:
        # Never trust webhook metadata alone: independently verify the transaction with Paystack.
        verified = _paystack("GET", f"transaction/verify/{reference}")
        if verified.get("status") != "success" or verified.get("currency") != "NGN":
            return HttpResponse(status=200)
        metadata = verified.get("metadata") or {}
        if metadata.get("purpose") != "rent_payment":
            return HttpResponse(status=200)
        owner_id, tenant_id = metadata.get("rentpilot_owner_id"), metadata.get("rentpilot_tenant_id")
        if str(verified.get("reference", "")) != reference:
            return HttpResponse(status=400)
        try:
            amount = Decimal(verified.get("amount", 0)) / Decimal(100)
        except (InvalidOperation, TypeError):
            return HttpResponse(status=400)
        with transaction.atomic():
            payment = Payment.objects.select_for_update().filter(paystack_reference=reference).first()
            if not payment:
                tenant = Tenant.objects.filter(pk=tenant_id, owner_id=owner_id).first()
                if not tenant:
                    return HttpResponse(status=200)
                Payment.objects.create(owner_id=owner_id, tenant=tenant, amount=amount,
                    payment_date=timezone.localdate(), rent_period=str(metadata.get("rentpilot_rent_period", "Rent"))[:40],
                    method="card", reference=reference, paystack_reference=reference, status="success")
            else:
                if payment.amount != amount or str(payment.owner_id) != str(owner_id) or str(payment.tenant_id) != str(tenant_id):
                    return HttpResponse(status=400)
                if payment.status != "success":
                    payment.status = "success"
                    payment.payment_date = timezone.localdate()
                    payment.save(update_fields=["status", "payment_date"])
        return HttpResponse(status=200)
    except (ValueError, requests.RequestException):
        return HttpResponse(status=503)
