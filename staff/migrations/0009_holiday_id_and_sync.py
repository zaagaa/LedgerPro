import uuid

from django.db import migrations, models

import staff.models
from sync.rebuild import rebuild, remember


class Migration(migrations.Migration):
    """Holidays go into the online sync: ids like all other tables, and the two sync times. See sync/rebuild.py"""

    dependencies = [('staff', '0001_initial')]

    operations = [
        migrations.RunPython(remember('staff', 'Holiday'), migrations.RunPython.noop),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name='holiday',
                    name='id',
                    field=models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, primary_key=True, serialize=False),
                ),
                migrations.AddField(
                    model_name='holiday',
                    name='sync_offline',
                    field=models.BigIntegerField(blank=True, default=staff.models.initial_sync_offline, null=True),
                ),
                migrations.AddField(
                    model_name='holiday',
                    name='sync_online',
                    field=models.BigIntegerField(blank=True, default=staff.models.initial_sync_online, null=True),
                ),
            ]
        ),
        migrations.RunPython(rebuild('staff', 'Holiday', ('date',)), migrations.RunPython.noop),
    ]
