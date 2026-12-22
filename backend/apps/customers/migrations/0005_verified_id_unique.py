from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("customers", "0004_verification")]
    operations = [
        migrations.AlterField(
            "customer",
            "national_id_index",
            models.CharField(max_length=64, editable=False, db_index=True),
        ),
        migrations.AddConstraint(
            "customer",
            models.UniqueConstraint(
                fields=["national_id_index"],
                condition=models.Q(verified_at__isnull=False),
                name="customer_verified_id_unique",
            ),
        ),
    ]
