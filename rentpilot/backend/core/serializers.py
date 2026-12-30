from rest_framework import serializers
from .models import Property, Tenant, Payment, Expense


def _require_owned(serializer, obj):
    """Reject related records that belong to another landlord (create and update)."""
    if obj.owner_id != serializer.context["request"].user.id:
        raise serializers.ValidationError("Record not found in your account.")
    return obj

class PropertySerializer(serializers.ModelSerializer):
    class Meta:
        model = Property
        fields = ["id", "name", "address", "property_type", "monthly_rent", "status", "created_at"]
        read_only_fields = ["id", "created_at"]

class TenantSerializer(serializers.ModelSerializer):
    def validate_property(self, value):
        return _require_owned(self, value)

    property_name = serializers.CharField(source="property.name", read_only=True)
    class Meta:
        model = Tenant
        fields = ["id", "property", "property_name", "full_name", "email", "phone",
                  "lease_start", "lease_end", "status", "created_at"]
        read_only_fields = ["id", "created_at", "property_name"]

class PaymentSerializer(serializers.ModelSerializer):
    def validate_tenant(self, value):
        return _require_owned(self, value)

    tenant_name = serializers.CharField(source="tenant.full_name", read_only=True)
    class Meta:
        model = Payment
        fields = ["id", "tenant", "tenant_name", "amount", "payment_date", "rent_period",
                  "method", "reference", "status", "notes", "created_at"]
        read_only_fields = ["id", "created_at", "tenant_name", "status"]

class ExpenseSerializer(serializers.ModelSerializer):
    def validate_property(self, value):
        return _require_owned(self, value)

    property_name = serializers.CharField(source="property.name", read_only=True)
    class Meta:
        model = Expense
        fields = ["id", "property", "property_name", "category", "amount", "expense_date", "notes", "created_at"]
        read_only_fields = ["id", "created_at", "property_name"]
