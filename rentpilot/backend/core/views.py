from django.db.models import Sum
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import Property, Tenant, Payment, Expense
from .serializers import PropertySerializer, TenantSerializer, PaymentSerializer, ExpenseSerializer

class OwnedQuerysetMixin:
    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

class PropertyViewSet(OwnedQuerysetMixin, viewsets.ModelViewSet):
    serializer_class = PropertySerializer
    def get_queryset(self):
        return Property.objects.filter(owner=self.request.user).order_by("-created_at")

class TenantViewSet(OwnedQuerysetMixin, viewsets.ModelViewSet):
    serializer_class = TenantSerializer
    def get_queryset(self):
        return Tenant.objects.filter(owner=self.request.user, property__owner=self.request.user).order_by("-created_at")
    def perform_create(self, serializer):
        prop = serializer.validated_data["property"]
        if prop.owner_id != self.request.user.id:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You cannot assign a tenant to another user's property.")
        serializer.save(owner=self.request.user)

class PaymentViewSet(OwnedQuerysetMixin, viewsets.ModelViewSet):
    serializer_class = PaymentSerializer
    def get_queryset(self):
        return Payment.objects.filter(owner=self.request.user, tenant__owner=self.request.user).order_by("-payment_date")
    def perform_create(self, serializer):
        tenant = serializer.validated_data["tenant"]
        if tenant.owner_id != self.request.user.id:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You cannot record a payment for another user's tenant.")
        serializer.save(owner=self.request.user)

    def perform_update(self, serializer):
        self._block_online(serializer.instance)
        serializer.save()
    def perform_destroy(self, instance):
        self._block_online(instance)
        instance.delete()
    def _block_online(self, payment):
        if payment.paystack_reference:
            raise ValidationError({"detail": "Paystack payments cannot be edited or deleted."})

class ExpenseViewSet(OwnedQuerysetMixin, viewsets.ModelViewSet):
    serializer_class = ExpenseSerializer
    def get_queryset(self):
        return Expense.objects.filter(owner=self.request.user, property__owner=self.request.user).order_by("-expense_date")
    def perform_create(self, serializer):
        prop = serializer.validated_data["property"]
        if prop.owner_id != self.request.user.id:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You cannot add an expense to another user's property.")
        serializer.save(owner=self.request.user)

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard(request):
    user = request.user
    properties = Property.objects.filter(owner=user)
    tenants = Tenant.objects.filter(owner=user)
    payments = Payment.objects.filter(owner=user, status="success")
    expenses = Expense.objects.filter(owner=user)
    return Response({
        "total_properties": properties.count(),
        "occupied_properties": properties.filter(status="occupied").count(),
        "vacant_properties": properties.filter(status="vacant").count(),
        "total_tenants": tenants.filter(status="active").count(),
        "rent_collected": payments.aggregate(total=Sum("amount"))["total"] or 0,
        "total_expenses": expenses.aggregate(total=Sum("amount"))["total"] or 0,
        "recent_payments": PaymentSerializer(payments.order_by("-payment_date")[:5], many=True).data,
    })
