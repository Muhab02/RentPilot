from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="payment",
            name="paystack_reference",
            field=models.CharField(blank=True, max_length=100, null=True, unique=True),
        ),
        migrations.AddField(
            model_name="payment",
            name="status",
            field=models.CharField(choices=[("pending", "Pending"), ("success", "Successful"), ("failed", "Failed")], default="success", max_length=12),
        ),
        migrations.CreateModel(
            name="LandlordPaystackAccount",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("subaccount_code", models.CharField(max_length=100, unique=True)),
                ("bank_code", models.CharField(max_length=20)),
                ("bank_name", models.CharField(blank=True, max_length=100)),
                ("account_name", models.CharField(max_length=160)),
                ("account_number_last4", models.CharField(max_length=4)),
                ("percentage_charge", models.PositiveSmallIntegerField(default=2)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="paystack_settlement_account", to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]
