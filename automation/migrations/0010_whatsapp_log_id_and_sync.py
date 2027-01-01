import uuid

from django.db import migrations, models

import automation.models
from sync.rebuild import rebuild, remember


class Migration(migrations.Migration):
    """The WhatsApp order log goes into the online sync. See sync/rebuild.py"""

    dependencies = [('automation', '0009_rename_stock_order_whatsapp_log_list_stock_order_whatsapp_log')]

    operations = [
        migrations.RunPython(remember('automation', 'Stock_Order_WhatsApp_Log'), migrations.RunPython.noop),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name='stock_order_whatsapp_log',
                    name='id',
                    field=models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, primary_key=True, serialize=False),
                ),
                migrations.AddField(
                    model_name='stock_order_whatsapp_log',
                    name='sync_offline',
                    field=models.BigIntegerField(blank=True, default=automation.models.initial_sync_offline, null=True),
                ),
                migrations.AddField(
                    model_name='stock_order_whatsapp_log',
                    name='sync_online',
                    field=models.BigIntegerField(blank=True, default=automation.models.initial_sync_online, null=True),
                ),
            ]
        ),
        migrations.RunPython(rebuild('automation', 'Stock_Order_WhatsApp_Log', ('supplier_id', 'whatsapp_mobile')), migrations.RunPython.noop),
    ]
