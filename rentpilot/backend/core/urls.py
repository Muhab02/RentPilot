from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import PropertyViewSet, TenantViewSet, PaymentViewSet, ExpenseViewSet, dashboard
from .billing import billing_plans, start_checkout, my_subscription, paystack_webhook
from .rent_payments import paystack_nigerian_banks, connect_landlord_bank, landlord_settlement_account, start_rent_checkout

router = DefaultRouter()
router.register("properties", PropertyViewSet, basename="property")
router.register("tenants", TenantViewSet, basename="tenant")
router.register("payments", PaymentViewSet, basename="payment")
router.register("expenses", ExpenseViewSet, basename="expense")

urlpatterns = [
    path("dashboard/", dashboard),
    path("billing/plans/", billing_plans),
    path("billing/checkout/", start_checkout),
    path("billing/subscription/", my_subscription),
    path("billing/paystack/webhook/", paystack_webhook),
    path("rent-payments/banks/", paystack_nigerian_banks),
    path("rent-payments/settlement-account/", landlord_settlement_account),
    path("rent-payments/connect-bank/", connect_landlord_bank),
    path("rent-payments/checkout/", start_rent_checkout),
    path("rent-payments/paystack/webhook/", paystack_webhook),
    path("", include(router.urls)),
]
