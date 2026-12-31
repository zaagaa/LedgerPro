from django.db import migrations


def tables(apps):
    """Every table that is synced: it has the two sync times."""
    for model in apps.get_models():
        names = {field.name for field in model._meta.concrete_fields}
        if {'sync_offline', 'sync_online'} <= names:
            yield model._meta.db_table


def add(apps, schema_editor):
    name = schema_editor.quote_name
    for table in tables(apps):
        # What came in since the last sync, and the newest one
        schema_editor.execute(f'CREATE INDEX IF NOT EXISTS {name(f"sync_on_{table}")} ON {name(table)} (sync_online)')
        # What a shop still has to send. The condition is the same as in waiting() of sync_db.py, word for word,
        # otherwise PostgreSQL does not use it
        schema_editor.execute(
            f'CREATE INDEX IF NOT EXISTS {name(f"sync_wait_{table}")} ON {name(table)} (sync_offline) '
            'WHERE sync_online IS NULL OR sync_offline > sync_online'
        )


def remove(apps, schema_editor):
    name = schema_editor.quote_name
    for table in tables(apps):
        for kind in ('sync_on', 'sync_wait'):
            schema_editor.execute(f'DROP INDEX IF EXISTS {name(f"{kind}_{table}")}')


class Migration(migrations.Migration):
    """Indexes only, no data and no columns change. With them a sync finds what changed without reading whole tables."""

    dependencies = [
        ('sync', '0001_initial'),
        ('attribute', '0001_initial'),
        ('authentication', '0007_user_browser_access'),
        ('automation', '0010_whatsapp_log_id_and_sync'),
        ('bank', '0002_alter_bank_statement_cheque_no_and_more'),
        ('company', '0001_initial'),
        ('customer', '0007_alter_customer_sms_notification'),
        ('dashboard', '0001_initial'),
        ('expenses', '0002_delete_cash_flow_expenses'),
        ('inventory', '0003_alter_inventory_default_price'),
        ('invoice', '0003_sale_staff'),
        ('pos', '0002_remove_unprintedsalelog_inventory_and_more'),
        ('purchase', '0003_purchase_stock_maintenance'),
        ('setting', '0003_image_deleted'),
        ('staff', '0009_holiday_id_and_sync'),
        ('supplier', '0001_initial'),
        ('tax_code', '0001_initial'),
        ('todo', '0001_initial'),
    ]

    operations = [migrations.RunPython(add, remove)]
