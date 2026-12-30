import hashlib, hmac, json, os
from unittest.mock import patch

from django.contrib.auth.models import User
from rest_framework.test import APITestCase

from .models import *


class FixTests(APITestCase):
    def setUp(self):
        self.a = User.objects.create_user("a", "a@x.com", "p")
        self.b = User.objects.create_user("b", "b@x.com", "p")
        self.pa = Property.objects.create(owner=self.a, name="A", address="a", monthly_rent=100000)
        self.pb = Property.objects.create(owner=self.b, name="B", address="b", monthly_rent=5)
        self.ta = Tenant.objects.create(owner=self.a, property=self.pa, full_name="TA", email="t@x.com")
        self.tb = Tenant.objects.create(owner=self.b, property=self.pb, full_name="TB")
        LandlordPaystackAccount.objects.create(owner=self.a, subaccount_code="ACCT_1", bank_code="058",
                                               account_name="A", account_number_last4="1234")
        self.client.force_authenticate(self.a)
        env = patch.dict(os.environ, {"PAYSTACK_SECRET_KEY": "sk_test_x", "PAYSTACK_WEBHOOK_SECRET": ""})
        env.start(); self.addCleanup(env.stop)

    def checkout(self):
        with patch("core.rent_payments._paystack", return_value={"authorization_url": "https://pay.test/1"}):
            return self.client.post("/api/rent-payments/checkout/",
                                    {"tenant_id": self.ta.id, "rent_period": "January 2027"}, format="json")

    def webhook(self, data, url="/api/billing/paystack/webhook/"):
        body = json.dumps({"event": "charge.success", "data": data}).encode()
        sig = hmac.new(b"sk_test_x", body, hashlib.sha512).hexdigest()
        return self.client.post(url, body, content_type="application/json", HTTP_X_PAYSTACK_SIGNATURE=sig)

    def test_cannot_link_other_landlords_records(self):
        pay = Payment.objects.create(owner=self.a, tenant=self.ta, amount=10, payment_date="2026-12-01", rent_period="x")
        exp = Expense.objects.create(owner=self.a, property=self.pa, amount=1, expense_date="2026-12-01")
        for url, body in [(f"/api/tenants/{self.ta.id}/", {"property": self.pb.id}),
                          (f"/api/payments/{pay.id}/", {"tenant": self.tb.id}),
                          (f"/api/expenses/{exp.id}/", {"property": self.pb.id})]:
            self.assertEqual(self.client.patch(url, body, format="json").status_code, 400, url)

    def test_online_payment_locked_link_reused_and_paid_period_blocked(self):
        first = self.checkout()
        self.assertEqual(first.status_code, 201)
        self.assertEqual(self.checkout().data["reference"], first.data["reference"])
        pay = Payment.objects.get()
        url = f"/api/payments/{pay.id}/"
        self.assertEqual(self.client.patch(url, {"amount": "1"}, format="json").status_code, 400)
        self.assertEqual(self.client.delete(url).status_code, 400)
        verified = {"status": "success", "currency": "NGN", "reference": pay.reference, "amount": 10000000,
                    "metadata": {"purpose": "rent_payment", "rentpilot_owner_id": self.a.id,
                                 "rentpilot_tenant_id": self.ta.id}}
        with patch("core.rent_payments._paystack", return_value=verified):
            r = self.webhook({"reference": pay.reference, "metadata": verified["metadata"]},
                             "/api/rent-payments/paystack/webhook/")
        self.assertEqual(r.status_code, 200)
        pay.refresh_from_db()
        self.assertEqual(pay.status, "success")
        self.assertEqual(self.checkout().status_code, 409)

    def test_renewal_reactivates_only_for_our_plans(self):
        sub = BillingSubscription.objects.create(owner=self.a, tier="starter", status="attention")
        data = {"metadata": 0, "customer": {"email": "a@x.com"}, "plan": {"plan_code": "OTHER", "name": "Other"}}
        self.webhook(data); sub.refresh_from_db()
        self.assertEqual(sub.status, "attention")
        BillingPlan.objects.create(tier="starter", name="RentPilot Starter", amount_ngn=5000, paystack_plan_code="PLN_1")
        data["plan"] = {"plan_code": "PLN_1"}
        self.webhook(data); sub.refresh_from_db()
        self.assertEqual(sub.status, "active")
