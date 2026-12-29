import datetime
import json
import os
import time
from pathlib import Path

import dj_database_url
import django
import pytz
from django.apps import apps
from django.conf import settings
from django.db import connections, transaction
from django.utils.timezone import is_naive, make_aware
from dotenv import load_dotenv

# === Setup Django ===
load_dotenv()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "BusinessApp.settings")
django.setup()

# === Constants ===
IST = pytz.timezone("Asia/Kolkata")
WAIT_MS = 10_000


def current_unix_ms():
    return int(time.time() * 1000)


# === DB Setup ===
# def get_online_db_url_from_setting():
#     Setting = apps.get_model("setting", "Setting")
#     try:
#         setting_obj = Setting.objects.using(DEFAULT_DB_ALIAS).filter(setting="online_database_url").last()
#         return setting_obj.value if setting_obj else None
#     except Exception as e:
#         print(f"❌ Failed to fetch 'online_database_url': {e}")
#         return None


def get_remote_database_url():
    config_path = os.path.join(settings.BASE_DIR, 'db_config.json')
    try:
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                config = json.load(f)
                return config.get("REMOTE_DATABASE_URL")
        else:
            print("⚠️ db_config.json not found.")
            return None
    except Exception as e:
        print(f"❌ Failed to fetch 'REMOTE_DATABASE_URL': {e}")
        return None


def configure_online_database():
    url = get_remote_database_url()
    if not url:
        print("❌ 'online_database_url' not found in Setting table.")
        return False
    try:
        db_config = dj_database_url.parse(url)
        db_config.setdefault('ATOMIC_REQUESTS', False)
        db_config.setdefault('AUTOCOMMIT', True)
        db_config.setdefault('CONN_MAX_AGE', 0)
        db_config.setdefault('OPTIONS', {})
        db_config.setdefault('TIME_ZONE', settings.TIME_ZONE)
        settings.DATABASES['online'] = db_config
        connections.databases['online'] = db_config
        return True
    except Exception as e:
        print(f"❌ Error configuring online DB: {e}")
        return False


def test_connection(alias):
    try:
        with connections[alias].cursor() as cursor:
            cursor.execute("SELECT current_database();")
            db_name = cursor.fetchone()[0]
            print(f"✅ Connected to '{alias}' DB: {db_name}")
            return True
    except Exception as e:
        print(f"❌ Connection to '{alias}' failed: {e}")
        return False


def has_sync_fields(model_class):
    field_names = [f.name for f in model_class._meta.fields]
    return 'sync_offline' in field_names and 'sync_online' in field_names


# === Records that could not be copied. They are tried again at every sync until they work ===
def failed_file():
    return Path(settings.BASE_DIR) / 'sync_failed.json'


def load_failed():
    try:
        return {tuple(item) for item in json.loads(failed_file().read_text(encoding='utf-8'))}
    except (OSError, ValueError, TypeError):
        return set()


def save_failed(failed):
    if failed != load_failed():
        failed_file().write_text(json.dumps(sorted(failed), indent=1), encoding='utf-8')


def record_values(obj):
    data = {}
    for f in obj._meta.concrete_fields:
        val = getattr(obj, f.attname)
        if isinstance(val, datetime.datetime):
            if is_naive(val):
                val = make_aware(val, IST)
            val = val.astimezone(datetime.timezone.utc)
        data[f.attname] = val
    return data


def copy_record(source, target, model_class, pk):
    """Copy one record exactly, with its own times. save() and create() would write the present sync time,
    and records saved while a sync was running were then skipped forever."""
    values = record_values(model_class.objects.using(source).get(pk=pk))
    with transaction.atomic(using=target):
        if not model_class.objects.using(target).filter(pk=pk).update(**values):
            model_class.objects.using(target).bulk_create([model_class(**values)])
            model_class.objects.using(target).filter(pk=pk).update(**values)  # for auto_now_add fields


def apply_deletions():
    Deleted_Record = apps.get_model("sync", "Deleted_Record")
    print("\n🗑️ Applying Deletions...")

    for source, target in [('default', 'online'), ('online', 'default')]:
        print(f"\n🔁 Deletion Pass: {source} ➝ {target}")
        # Deleted_Record.objects.using(source).all().delete()
        records = Deleted_Record.objects.using(source).filter(deleted=0)
        for record in records:
            try:
                model = apps.get_model(record.app_name, record.model_name)
                obj = model.objects.using(target).filter(id=record.model_id).first()
                if obj:
                    obj.delete()
                    print(f"✅ Deleted {record.model_name} ({record.model_id}) in {target}")
                else:
                    print(f"⚠️ {record.model_name} ({record.model_id}) not found in {target}")

                # Only now is it done. A failed one stays pending and is tried again next time
                Deleted_Record.objects.using(source).filter(pk=record.pk).update(deleted=1)
            except Exception as e:
                print(f"❌ Error deleting {record.model_name} ({record.model_id}) in {target}: {e}")


def records_to_copy(source, target, model_class, sync_field):
    """Everything in source that is newer than the newest record target already has."""
    times = model_class.objects.using(target).exclude(**{sync_field: None}).order_by(f'-{sync_field}')
    newest = times.values_list(sync_field, flat=True).first() or 0
    print(f"🕒 {target}.{sync_field} = {newest}")

    # Several records can have the same time, so look at that moment again
    done = set(model_class.objects.using(target).filter(**{sync_field: newest}).values_list('pk', flat=True))
    records = model_class.objects.using(source).filter(**{f'{sync_field}__gte': newest})
    if sync_field == 'sync_offline':
        # A bill that is being saved right now is not visible yet. Wait, or newer ones would overtake it
        records = records.filter(sync_offline__lte=current_unix_ms() - WAIT_MS)
    rows = records.order_by(sync_field).values_list('pk', sync_field)
    return [pk for pk, time_of_change in rows if time_of_change > newest or pk not in done]


def sync_model(model_class):
    model_path = f"{model_class._meta.app_label}.{model_class.__name__}"
    print(f"\n🔄 Syncing: {model_path}")
    failed = load_failed()

    for source, target, sync_field in (
        ('default', 'online', 'sync_offline'),
        ('online', 'default', 'sync_online'),
    ):
        try:
            to_copy = records_to_copy(source, target, model_class, sync_field)
        except Exception as e:
            print(f"❌ {source} ➝ {target}: could not read the records: {e}")
            return

        again = [item[2] for item in failed if item[:2] == (model_path, source)]
        to_copy = again + [pk for pk in to_copy if str(pk) not in again]
        for pk in to_copy:
            key = (model_path, source, str(pk))
            try:
                copy_record(source, target, model_class, pk)
                failed.discard(key)
            except model_class.DoesNotExist:
                failed.discard(key)  # deleted in the meantime
            except Exception as e:
                failed.add(key)
                print(f"❌ {source} ➝ {target} [{model_path} ID={pk}] failed, will be tried again: {e}")
        print(f"✅ {source} ➝ {target}: {len(to_copy)} record(s)")

    save_failed(failed)


def main():
    print("📡 Starting TWO-WAY SYNC (offline ➝ online ➝ offline)...\n")

    if not test_connection('default'):
        print("⛔ Local DB connection failed.")
        return

    if not configure_online_database() or not test_connection('online'):
        print("⛔ Online DB setup or connection failed.")
        return

    # Step 1: Apply Deletions Both Ways
    apply_deletions()

    # Step 2: Sync All Models
    eligible_models = [m for m in apps.get_models() if has_sync_fields(m)]

    print(f"\n📋 {len(eligible_models)} models eligible for sync\n")

    for model_class in eligible_models:
        sync_model(model_class)

    failed = load_failed()
    if failed:
        print(f"\n⚠️ {len(failed)} record(s) could not be copied and will be tried again. See {failed_file()}")

    print("\n✅ Full TWO-WAY Sync Complete.")


if __name__ == "__main__":
    main()
