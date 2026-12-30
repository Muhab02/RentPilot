from django.contrib import admin
from .models import Property, Tenant, Payment, Expense
admin.site.register(Property)
admin.site.register(Tenant)
admin.site.register(Payment)
admin.site.register(Expense)
