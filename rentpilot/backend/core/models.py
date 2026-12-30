from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator

class Property(models.Model):
    TYPES = [(x, x.replace("_", " ").title()) for x in
             ["apartment", "house", "duplex", "commercial", "office"]]
    STATUSES = [("occupied", "Occupied"), ("vacant", "Vacant")]
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="properties")
    name = models.CharField(max_length=120)
    address = models.TextField()
    property_type = models.CharField(max_length=20, choices=TYPES, default="apartment")
    monthly_rent = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    status = models.CharField(max_length=12, choices=STATUSES, default="vacant")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Tenant(models.Model):
    STATUSES = [("active", "Active"), ("inactive", "Inactive")]
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tenants")
    property = models.ForeignKey(Property, on_delete=models.PROTECT, related_name="tenants")
    full_name = models.CharField(max_length=140)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    lease_start = models.DateField(null=True, blank=True)
    lease_end = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=STATUSES, default="active")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.full_name

class Payment(models.Model):
    METHODS = [("cash", "Cash"), ("bank_transfer", "Bank transfer"), ("card", "Card"), ("other", "Other")]
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="payments")
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)])
    payment_date = models.DateField()
    rent_period = models.CharField(max_length=40, help_text="Example: January 2027")
    method = models.CharField(max_length=20, choices=METHODS, default="bank_transfer")
    reference = models.CharField(max_length=100, blank=True)
    paystack_reference = models.CharField(max_length=100, unique=True, null=True, blank=True)
    authorization_url = models.URLField(max_length=500, blank=True)
    status = models.CharField(max_length=12, choices=[("pending", "Pending"), ("success", "Successful"), ("failed", "Failed")], default="success")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class Expense(models.Model):
    CATEGORIES = [(x, x.title()) for x in ["repairs", "maintenance", "cleaning", "utilities", "taxes", "other"]]
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="expenses")
    property = models.ForeignKey(Property, on_delete=models.PROTECT, related_name="expenses")
    category = models.CharField(max_length=20, choices=CATEGORIES, default="other")
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)])
    expense_date = models.DateField()
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class BillingPlan(models.Model):
    tier = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=100)
    amount_ngn = models.PositiveIntegerField()
    paystack_plan_code = models.CharField(max_length=80, blank=True)
    paystack_environment = models.CharField(max_length=10, default="test")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

class BillingSubscription(models.Model):
    STATUSES = [(x, x.replace("_", " ").title()) for x in ["pending", "active", "attention", "non_renewing", "cancelled"]]
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="billing_subscription")
    tier = models.CharField(max_length=30)
    status = models.CharField(max_length=20, choices=STATUSES, default="pending")
    amount_ngn = models.PositiveIntegerField(default=0)
    checkout_reference = models.CharField(max_length=100, blank=True)
    paystack_subscription_code = models.CharField(max_length=100, blank=True)
    paystack_customer_code = models.CharField(max_length=100, blank=True)
    last_payment_at = models.DateTimeField(null=True, blank=True)
    next_payment_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class LandlordPaystackAccount(models.Model):
    """Verified Paystack subaccount for a landlord; raw account number is never stored."""
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="paystack_settlement_account")
    subaccount_code = models.CharField(max_length=100, unique=True)
    bank_code = models.CharField(max_length=20)
    bank_name = models.CharField(max_length=100, blank=True)
    account_name = models.CharField(max_length=160)
    account_number_last4 = models.CharField(max_length=4)
    percentage_charge = models.PositiveSmallIntegerField(default=2)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.owner} settlement account"
