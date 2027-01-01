import django.db.models.deletion
import invoice.models
import uuid
from django.conf import settings
from django.db import migrations, models


def add_sync_indexes(apps, schema_editor):
    """The same two as every other synced table, see sync/migrations/0002_sync_indexes.py"""
    name = schema_editor.quote_name
    for table in ('invoice_estimate', 'invoice_estimate_item', 'invoice_paper_picture'):
        schema_editor.execute(f'CREATE INDEX IF NOT EXISTS {name(f"sync_on_{table}")} ON {name(table)} (sync_online)')
        schema_editor.execute(
            f'CREATE INDEX IF NOT EXISTS {name(f"sync_wait_{table}")} ON {name(table)} (sync_offline) '
            'WHERE sync_online IS NULL OR sync_offline > sync_online'
        )


class Migration(migrations.Migration):
    """Three new tables for invoices, estimates and quotations. Nothing that is there changes."""

    dependencies = [
        ('company', '0001_initial'),
        ('customer', '0007_alter_customer_sms_notification'),
        ('inventory', '0003_alter_inventory_default_price'),
        ('invoice', '0003_sale_staff'),
        ('purchase', '0003_purchase_stock_maintenance'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Estimate',
            fields=[
                ('id', models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True, null=True)),
                ('title', models.CharField(max_length=40)),
                ('number', models.IntegerField()),
                ('made_online', models.BooleanField(default=False)),
                ('date', models.DateField()),
                ('valid_until', models.DateField(blank=True, null=True)),
                ('buyer_name', models.CharField(max_length=150)),
                ('buyer_mobile', models.CharField(blank=True, default='', max_length=15)),
                ('buyer_tax_number', models.CharField(blank=True, default='', max_length=50)),
                ('buyer_address', models.CharField(blank=True, default='', max_length=250)),
                ('buyer_city', models.CharField(blank=True, default='', max_length=50)),
                ('buyer_state', models.CharField(blank=True, default='', max_length=50)),
                ('buyer_pincode', models.CharField(blank=True, default='', max_length=10)),
                ('price_with_tax', models.BooleanField(default=False)),
                ('discount', models.CharField(blank=True, default='', max_length=12)),
                ('discount_name', models.CharField(blank=True, default='', max_length=40)),
                ('charge', models.FloatField(default=0)),
                ('charge_name', models.CharField(blank=True, default='', max_length=40)),
                ('round_off', models.FloatField(blank=True, null=True)),
                ('total_amount', models.FloatField(default=0)),
                ('note', models.CharField(blank=True, default='', max_length=500)),
                ('terms', models.CharField(blank=True, default='', max_length=1000)),
                ('is_invoice', models.BooleanField(default=False)),
                ('from_estimate', models.UUIDField(blank=True, null=True)),
                ('moves_stock', models.BooleanField(default=False)),
                ('sync_offline', models.BigIntegerField(blank=True, default=invoice.models.initial_sync_offline, null=True)),
                ('sync_online', models.BigIntegerField(blank=True, default=invoice.models.initial_sync_online, null=True)),
                ('company', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='company.company')),
                ('customer', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='customer.customer')),
                ('invoice', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='papers', to='invoice.invoice')),
                ('user', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name='Estimate_Item',
            fields=[
                ('id', models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True, null=True)),
                ('place', models.IntegerField(default=0)),
                ('description', models.CharField(max_length=200)),
                ('tax_code', models.CharField(blank=True, default='', max_length=20)),
                ('tax_rate', models.FloatField(default=0)),
                ('unit', models.FloatField(default=1)),
                ('qty', models.FloatField(default=1)),
                ('price', models.FloatField(default=0)),
                ('discount', models.CharField(blank=True, default='', max_length=12)),
                ('sync_offline', models.BigIntegerField(blank=True, default=invoice.models.initial_sync_offline, null=True)),
                ('sync_online', models.BigIntegerField(blank=True, default=invoice.models.initial_sync_online, null=True)),
                ('estimate', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='items', to='invoice.estimate')),
                ('inventory', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='inventory.inventory')),
                ('stock', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='purchase.stock')),
            ],
        ),
        migrations.CreateModel(
            name='Paper_Picture',
            fields=[
                ('id', models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True, null=True)),
                ('kind', models.CharField(max_length=20)),
                ('data', models.TextField()),
                ('sync_offline', models.BigIntegerField(blank=True, default=invoice.models.initial_sync_offline, null=True)),
                ('sync_online', models.BigIntegerField(blank=True, default=invoice.models.initial_sync_online, null=True)),
                ('company', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='company.company')),
            ],
        ),
        migrations.AddIndex(
            model_name='estimate',
            index=models.Index(fields=['company', 'date'], name='invoice_est_company_f2455a_idx'),
        ),
        migrations.RunPython(add_sync_indexes, migrations.RunPython.noop),
    ]
