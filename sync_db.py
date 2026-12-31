import contextlib
import datetime
import hashlib
import json
import os
import time
from pathlib import Path

import dj_database_url
import django
import pytz
from django.apps import apps
from django.conf import settings
from django.db import InterfaceError, OperationalError, connections, models, transaction
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Least
from django.utils.timezone import is_naive, make_aware
from dotenv import load_dotenv

try:
    import msvcrt
except ImportError:  # not Windows: the online program, which never starts a sync
    msvcrt = None

# === Setup Django ===
load_dotenv()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "BusinessApp.settings")
# The server starts this program and hands on RUN_MAIN, which means "I am the server". With it, django.setup() would start
# a second scheduler in here: that one starts the next sync after 20 seconds, and so on, and sends the SMS once more
os.environ.pop('RUN_MAIN', None)
django.setup()

from sync.status import enabled, mark_running, write_status

# === Constants ===
IST = pytz.timezone("Asia/Kolkata")
WAIT_MS = 10_000
DAY_MS = 24 * 60 * 60 * 1000
CHUNK = 500
OVERLAP_MS = 10 * 60 * 1000
LINK_LOST = (InterfaceError, OperationalError)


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


# === How it works ===
# Every shop computer has its own database, and all of them meet in the online database.
#   sync_offline = when the record was last changed in a shop. Empty: it was last changed in the online program.
#   sync_online  = when this version reached the online database, by the clock of the online database.
# A record still has to be sent when it never got a sync_online, or was changed after it.
# To know what to fetch, a shop compares the number and the sum of sync_online on both sides: first of the whole table,
# then of each month and each day that differs, and only then the records of that day. It does not trust "newer than the
# newest one I have": a shop that was offline for hours would miss what the others have sent in that time.
#
# With millions of bills that takes long, so the whole tables are compared only once a day. The other syncs are quick:
# they look at what got its sync_online since the last complete sync (and some minutes before it), and leave out the
# tables where nothing happened. One question to each database tells that for all tables, see look_around(). The
# indexes for it are made in sync/migrations/0002_sync_indexes.py.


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


# === What the last complete sync saw, so that the next one can be quick ===
def seen_file():
    return Path(settings.BASE_DIR) / 'sync_seen.json'


def these_databases():
    """With another database on either side, everything has to be compared."""
    parts = [str(connections[using].settings_dict.get(key)) for using in ('default', 'online') for key in ('HOST', 'PORT', 'NAME')]
    return hashlib.sha256('|'.join(parts).encode()).hexdigest()[:16]


def load_seen():
    try:
        seen = json.loads(seen_file().read_text(encoding='utf-8'))
        return seen if seen['databases'] == these_databases() else {}
    except (OSError, ValueError, TypeError, KeyError):
        return {}


def look_around(using, model_classes, since):
    """What happened in each table, all tables in one question: {label: (newest, count, sum, no_time, waiting)}.
    count and sum: of the records with a sync_online from `since` on.
    ORDER BY: without it PostgreSQL expects to find a waiting record soon, and reads the whole table instead of the index."""
    name = connections[using].ops.quote_name
    parts = []
    for model_class in model_classes:
        table = name(model_class._meta.db_table)
        recent = f'FROM {table} WHERE sync_online >= {int(since)}'
        parts.append(
            f"SELECT '{path_of(model_class)}', (SELECT MAX(sync_online) FROM {table}), "
            f'(SELECT COUNT(*) {recent}), (SELECT SUM(sync_online) {recent}), '
            f'(SELECT COUNT(*) FROM (SELECT 1 FROM {table} WHERE sync_online IS NULL LIMIT 1) a), '
            f'(SELECT COUNT(*) FROM (SELECT 1 FROM {table} WHERE sync_online IS NULL OR sync_offline > sync_online '
            f'ORDER BY sync_offline LIMIT 1) b)'
        )
    with connections[using].cursor() as cursor:
        cursor.execute(' UNION ALL '.join(parts))
        return {row[0]: (row[1] or 0, row[2], int(row[3] or 0), bool(row[4]), bool(row[5])) for row in cursor.fetchall()}


class Plan:
    """Which tables this sync has to look at, and from which time on."""

    def __init__(self):
        seen = load_seen()
        self.started = online_now()
        self.today = datetime.datetime.now(IST).date().isoformat()
        self.quick = seen.get('whole_on') == self.today and seen['started'] <= self.started
        self.since = seen['started'] - OVERLAP_MS if self.quick else 0
        self.newest_before = seen.get('newest', {})
        self.newest = {}

    def look(self, model_classes):
        """Returns {model: since} for the tables that need a sync. since=None: compare the whole table."""
        if not self.quick:
            # Only the newest times are asked, for the next sync
            here, there = (look_around(using, model_classes, self.started) for using in ('default', 'online'))
        else:
            here, there = (look_around(using, model_classes, self.since) for using in ('default', 'online'))
        failed = {key[0] for key in load_failed()}
        todo = {}
        for model_class in model_classes:
            label = path_of(model_class)
            mine, theirs = here[label], there[label]
            self.newest[label] = [mine[0], theirs[0]]
            before = self.newest_before.get(label)
            # The newest one is gone: an old backup was put back, or only that record was deleted
            went_back = before is None or mine[0] < before[0] or theirs[0] < before[1]
            if not self.quick or went_back or theirs[3]:
                todo[model_class] = None
            elif mine[4] or mine[1:3] != theirs[1:3] or label in failed:
                todo[model_class] = self.since
        return todo

    def save(self):
        """Only after a complete sync. After a broken one the next looks back to the one before."""
        seen = {'databases': these_databases(), 'started': self.started, 'whole_on': self.today, 'newest': self.newest}
        seen_file().write_text(json.dumps(seen), encoding='utf-8')


# === Reading and writing ===
_ahead_ms = 0  # how much the online clock is ahead of this computer


def read_online_clock():
    global _ahead_ms
    if connections['online'].vendor == 'postgresql':
        with connections['online'].cursor() as cursor:
            cursor.execute('SELECT (extract(epoch FROM clock_timestamp()) * 1000)::bigint')
            _ahead_ms = cursor.fetchone()[0] - current_unix_ms()


def online_now():
    return current_unix_ms() + _ahead_ms


def path_of(model_class):
    return f"{model_class._meta.app_label}.{model_class.__name__}"


def chunks(items):
    for start in range(0, len(items), CHUNK):
        yield items[start : start + CHUNK]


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


@contextlib.contextmanager
def keep_dates(model_class):
    """bulk_create() would write the present time into created_at."""
    fields = [
        (f, name)
        for f in model_class._meta.concrete_fields
        for name in ('auto_now', 'auto_now_add')
        if getattr(f, name, False)
    ]
    for f, name in fields:
        setattr(f, name, False)
    try:
        yield
    finally:
        for f, name in fields:
            setattr(f, name, True)


def insert(target, model_class, rows):
    """Write new records exactly as they are, without the save signal and its new sync time."""
    with keep_dates(model_class), transaction.atomic(using=target):
        model_class.objects.using(target).bulk_create([model_class(**row) for row in rows])


def replace(target, model_class, rows):
    """Write over records that are there already, all in one question: over the internet each question takes long."""
    pk = model_class._meta.pk
    others = [f.name for f in model_class._meta.concrete_fields if f is not pk]
    with keep_dates(model_class), transaction.atomic(using=target, savepoint=False):
        model_class.objects.using(target).bulk_create(
            [model_class(**row) for row in rows], update_conflicts=True, unique_fields=[pk.name], update_fields=others
        )


def move_running_number(using, model_class):
    """Records that are copied bring their own number, and PostgreSQL does not count them. Without this the next user
    made on this side would get a number that is taken. Never back: numbers of deleted users are not used again."""
    pk = model_class._meta.pk
    if not isinstance(pk, models.AutoField) or connections[using].vendor != 'postgresql':
        return
    name = connections[using].ops.quote_name
    table = name(model_class._meta.db_table)
    with connections[using].cursor() as cursor:
        cursor.execute('SELECT pg_get_serial_sequence(%s, %s)', [table, pk.column])
        sequence = cursor.fetchone()[0]
        cursor.execute(
            f'SELECT setval(%s, GREATEST((SELECT COALESCE(MAX({name(pk.column)}), 1) FROM {table}), '
            f'(SELECT last_value FROM {sequence})))',
            [sequence],
        )


def versions(using, model_class, pks):
    rows = model_class.objects.using(using).filter(pk__in=pks).values_list('pk', 'sync_offline', 'sync_online')
    return {pk: (offline, online) for pk, offline, online in rows}


def changed_at(offline, online):
    return offline if offline is not None else online or 0


def waiting(model_class):
    """The records of this shop that the online database does not have yet."""
    return model_class.objects.using('default').filter(
        Q(sync_online=None) | Q(sync_offline__gt=F('sync_online'))
    )


def write_rows(target, model_class, rows, write):
    """Try all together, which is fast. If that fails, one by one, so that a bad record does not stop the others."""
    if not rows:
        return [], []
    try:
        write(rows)
        return rows, []
    except LINK_LOST:
        raise
    except Exception:
        done, bad = [], []
        for row in rows:
            try:
                write([row])
                done.append(row)
            except LINK_LOST:
                raise
            except Exception as e:
                bad.append(row)
                pk = row[model_class._meta.pk.attname]
                print(f"❌ to {target} [{path_of(model_class)} ID={pk}] failed, will be tried again: {e}")
        return done, bad


def check_same_person(model_class, mine, theirs):
    """Users have running numbers. Two shops can give the same number to two people while they are offline."""
    if isinstance(model_class._meta.pk, models.AutoField) and hasattr(model_class, 'USERNAME_FIELD'):
        name = model_class.USERNAME_FIELD
        if mine['sync_online'] is None and mine[name] != theirs[name]:
            raise ValueError(f'number {mine["id"]} is "{mine[name]}" here and "{theirs[name]}" online')


# === Links, like the items of a tax slab ===
# Their table has only the two ids, no sync times. They travel with their owner: whenever a slab is copied, its links
# are made the same. The slab is saved whenever its links change, see BusinessApp/signals/sync_unix_signal.py.
def link_tables(model_class):
    found = []
    for field in model_class._meta.many_to_many:
        through = field.remote_field.through
        # Not Django's own groups and permissions: LedgerPro does not use them, and they are not synced
        if through._meta.auto_created and has_sync_fields(field.remote_field.model):
            found.append((through, field.m2m_column_name(), field.m2m_reverse_name()))
    return found


def links(using, through, owner, other, pks):
    rows = through.objects.using(using).filter(**{f'{owner}__in': pks})
    return set(rows.values_list(owner, other))


def copy_links(model_class, source, target, pks):
    """Returns the owners whose links could not be copied."""
    failed = set()
    for through, owner, other in link_tables(model_class):
        for part in chunks(list(pks)):
            wanted, have = links(source, through, owner, other, part), links(target, through, owner, other, part)
            try:
                with transaction.atomic(using=target):
                    for owner_id, other_id in have - wanted:
                        through.objects.using(target).filter(**{owner: owner_id, other: other_id})._raw_delete(target)
                    new = sorted(wanted - have, key=str)
                    through.objects.using(target).bulk_create(through(**{owner: a, other: b}) for a, b in new)
            except LINK_LOST:
                raise
            except Exception as e:
                failed |= {str(pk) for pk in part}
                print(f"❌ links of {path_of(model_class)} to {target} failed, will be tried again: {e}")
    return failed


def fill_missing_links(model_class):
    """Owners that are the same on both sides, but only one side has their links: as a sync before this one left it."""
    for through, owner, other in link_tables(model_class):
        with_links = {u: set(through.objects.using(u).values_list(owner, flat=True)) for u in ('default', 'online')}
        for source, target in (('default', 'online'), ('online', 'default')):
            only = with_links[source] - with_links[target]
            there = set(model_class.objects.using(target).filter(pk__in=only).values_list('pk', flat=True))
            if there:
                copy_links(model_class, source, target, there)


# === Shop to online ===
def send(model_class):
    """Returns (number sent, keys that failed)."""
    label = path_of(model_class)
    pk_name = model_class._meta.pk.attname
    # A bill that is being saved right now is not visible yet. Its items would come without the bill
    # (times in the future come from a wrong clock and do not wait)
    now = current_unix_ms()
    ready = Q(sync_offline=None) | Q(sync_offline__lte=now - WAIT_MS) | Q(sync_offline__gt=now)
    todo = list(waiting(model_class).filter(ready).order_by('sync_offline').values_list('pk', 'sync_offline'))
    sent, failed = 0, set()

    for part in chunks(todo):
        there = versions('online', model_class, [pk for pk, _ in part])
        new, changed, same, fetch_these = [], [], [], []
        for pk, mine in part:
            if pk not in there:
                new.append(pk)
                continue
            offline, online = there[pk]
            if mine is not None and mine == offline:
                # The online database has this version already
                if online == mine:
                    same.append(pk)  # see give_missing_times()
                elif online is not None and online > mine:
                    fetch_these.append(pk)  # it arrived, but the link broke before this shop could note it
                else:
                    changed.append(pk)  # as the old sync left it: send once more, then both sides agree
            elif changed_at(offline, online) > (mine or 0):
                print(f"↔️ [{label} ID={pk}] was changed in two places, the later change (not from this shop) stays")
                fetch_these.append(pk)
            else:
                changed.append(pk)

        stamp = online_now()
        rows, read = {}, dict(part)
        for obj in model_class.objects.using('default').filter(pk__in=new + changed):
            row = record_values(obj)
            read[obj.pk] = row['sync_offline']
            row['sync_online'] = stamp
            if row['sync_offline'] is not None:
                row['sync_offline'] = min(row['sync_offline'], stamp)  # the clock of this computer may be wrong
            rows[obj.pk] = row

        def write_changed(some):
            pks = [row[pk_name] for row in some]
            with transaction.atomic(using='online'):
                # Locked until all are written, so nobody can change one in between
                place = model_class.objects.using('online').select_for_update().filter(pk__in=pks).order_by('pk')
                if hasattr(model_class, 'USERNAME_FIELD'):
                    mine = {row[pk_name]: row for row in model_class.objects.using('default').filter(pk__in=pks).values()}
                    for theirs in place.values():
                        check_same_person(model_class, mine[theirs[pk_name]], theirs)
                now = {pk: (a, b) for pk, a, b in place.values_list('pk', 'sync_offline', 'sync_online')}
                if any(now.get(pk) != there[pk] for pk in pks):
                    raise ValueError('it was changed online at this very moment')
                replace('online', model_class, some)

        def write_new(some):
            insert('online', model_class, some)

        done, bad = write_rows('online', model_class, [rows[pk] for pk in new if pk in rows], write_new)
        done2, bad2 = write_rows('online', model_class, [rows[pk] for pk in changed if pk in rows], write_changed)
        failed |= {(label, 'default', str(row[pk_name])) for row in bad + bad2}
        sent += len(done) + len(done2)

        def mark(pks, when):
            """Not the ones that were changed here again in the meantime: they are sent the next time."""
            mine = model_class.objects.using('default')
            with transaction.atomic(using='default'):
                now = dict(mine.select_for_update().filter(pk__in=pks).values_list('pk', 'sync_offline'))
                unchanged = [pk for pk in pks if pk in now and now[pk] == read[pk]]
                mine.filter(pk__in=unchanged).update(sync_online=when, sync_offline=Least(F('sync_offline'), when))

        sent_ids = [row[pk_name] for row in done + done2]
        no_links = copy_links(model_class, 'default', 'online', sent_ids)
        failed |= {(label, 'default', pk) for pk in no_links}
        mark([pk for pk in sent_ids if str(pk) not in no_links], stamp)  # the others are sent again, with their links
        if same:
            mark(same, F('sync_offline'))
        if fetch_these:
            failed |= fetch(model_class, fetch_these)[1]
    return sent, failed


# === Online to shop ===
def fetch(model_class, pks):
    """Returns (number fetched, keys that failed)."""
    label = path_of(model_class)
    pk_name = model_class._meta.pk.attname
    fetched, failed = 0, set()
    for part in chunks(pks):
        here = versions('default', model_class, part)
        new, changed, same = [], [], []
        for obj in model_class.objects.using('online').filter(pk__in=part):
            row = record_values(obj)
            if obj.pk not in here:
                new.append(row)
                continue
            offline, online = here[obj.pk]
            unsent = online is None or (offline or 0) > online
            if (offline, online) == (row['sync_offline'], row['sync_online']):
                same.append(row)
                continue
            theirs = changed_at(row['sync_offline'], row['sync_online'])
            if unsent and (offline or 0) > theirs:
                continue  # changed here later: send() takes care of it
            changed.append(row)

        def write_changed(some):
            for row in some:
                before = here[row[pk_name]][0]
                place = model_class.objects.using('default').filter(pk=row[pk_name], sync_offline=before)
                if hasattr(model_class, 'USERNAME_FIELD') and (mine := place.values().first()):
                    check_same_person(model_class, mine, row)
                with transaction.atomic(using='default'):
                    place.update(**row)  # nothing happens when it was changed here a moment ago

        for rows, write in ((new, lambda some: insert('default', model_class, some)), (changed, write_changed)):
            done, bad = write_rows('default', model_class, rows, write)
            fetched += len(done)
            failed |= {(label, 'online', str(row[pk_name])) for row in bad}
            if write is not write_changed:
                done = done + same  # asked for again because their links could not be copied
            no_links = copy_links(model_class, 'online', 'default', [row[pk_name] for row in done])
            failed |= {(label, 'online', pk) for pk in no_links}
    return fetched, failed


def compare(model_class, since=None):
    """Returns (records to fetch, records that this shop had sent but the online database does not have).
    since: only the records that got their sync_online from this time on. None: the whole table."""
    here, there = (model_class.objects.using(using).exclude(sync_online=None) for using in ('default', 'online'))

    def differences(inside):
        mine, theirs = (dict(rows.filter(inside).values_list('pk', 'sync_online')) for rows in (here, there))
        fetch_these = sorted((pk for pk, when in theirs.items() if mine.get(pk) != when), key=theirs.get)
        return fetch_these, [pk for pk in mine if pk not in theirs]

    if since is not None:
        return differences(Q(sync_online__gte=since))

    totals = {'count': Count('pk'), 'sum': Sum('sync_online')}
    if here.aggregate(**totals) == there.aggregate(**totals):
        return [], []

    def differing(size, inside=None):
        """The numbers of the months or days that are not the same on both sides."""
        sides = []
        for rows in (here, there):
            if inside is not None:
                rows = rows.filter(inside)
            grouped = rows.annotate(part=F('sync_online') / size).order_by().values('part').annotate(**totals)
            sides.append({row['part']: (row['count'], row['sum']) for row in grouped})
        return sorted(part for part in sides[0].keys() | sides[1].keys() if sides[0].get(part) != sides[1].get(part))

    def between(part, size):
        return Q(sync_online__gte=part * size, sync_online__lt=(part + 1) * size)

    to_fetch, only_here = [], []
    for month in differing(30 * DAY_MS):
        for day in differing(DAY_MS, between(month, 30 * DAY_MS)):
            fetch_these, not_there = differences(between(day, DAY_MS))
            to_fetch += fetch_these
            only_here += not_there
    return to_fetch, only_here


def deleted_ids(using, model_class, pks):
    Deleted_Record = apps.get_model('sync', 'Deleted_Record')
    found = set()
    for part in chunks([str(pk) for pk in pks]):
        rows = Deleted_Record.objects.using(using).filter(model_name=model_class.__name__, model_id__in=part)
        found.update(rows.values_list('model_id', flat=True))
    return found


def send_again(model_class, pks):
    """Sent before, but the online database lost them: it is a new one, or an old backup was put back."""
    missing = []
    for part in chunks(pks):
        there = versions('online', model_class, part)
        missing += [pk for pk in part if pk not in there]
    if not missing:
        return 0, set()
    gone = deleted_ids('online', model_class, missing) | deleted_ids('default', model_class, missing)
    for part in chunks([pk for pk in missing if str(pk) not in gone]):
        model_class.objects.using('default').filter(pk__in=part).update(sync_online=None)
    return send(model_class)


# === The same thing, made in two places ===
# Every installation creates its own settings, each with an id of its own. By their ids they would all stay, twice.
# So a setting is known by its name (and its shop). Online keeps one id per name, and every shop takes over that id.
SAME_BY_NAME = {
    'setting.Setting': ('company_id', 'setting'),
    'setting.Master_Setting': ('setting',),
    'staff.Holiday': ('date',),
    'automation.Stock_Order_WhatsApp_Log': ('supplier_id', 'whatsapp_mobile'),
}
NOT_COPIED = ('sync_offline', 'sync_online', 'created_at')


def join_same_names(model_class):
    names = SAME_BY_NAME.get(path_of(model_class))
    if not names:
        return
    pk_name = model_class._meta.pk.attname

    def load(using):
        found = {}
        for obj in model_class.objects.using(using).all():
            row = record_values(obj)
            found.setdefault(tuple(row[name] for name in names), []).append(row)
        return found

    here, there = load('default'), load('online')
    if all(len(rows) == 1 for rows in (*here.values(), *there.values())) and all(
        here[key][0][pk_name] == there[key][0][pk_name] for key in here.keys() & there.keys()
    ):
        return  # the usual case: nothing is there twice

    defaults = {}

    def untouched(row):
        """Still what a new installation writes: such a value never replaces one that somebody has chosen."""
        if 'value' not in row or 'setting' not in row:
            return False
        company_id = row.get('company_id')
        if company_id not in defaults:
            from setting.utils import default_values

            defaults[company_id] = default_values(company_id)
        return defaults[company_id].get(row['setting']) == row['value']

    def better(row):
        return (not untouched(row), changed_at(row['sync_offline'], row['sync_online']), str(row[pk_name]))

    def remove(using, row):
        # With delete(), so that it gets into the list of deleted records and leaves the other shops too
        obj = model_class.objects.using(using).filter(pk=row[pk_name]).first()
        if obj:
            obj.delete()

    for key in sorted(here.keys() | there.keys(), key=str):
        mine, theirs = here.get(key, []), there.get(key, [])
        try:
            if not theirs:
                for row in sorted(mine, key=better)[:-1]:
                    remove('default', row)
                continue
            kept = max(theirs, key=better)
            for row in theirs:
                if row is not kept:
                    remove('online', row)
            best = max([kept, *mine], key=better)
            for row in mine:
                if row[pk_name] != kept[pk_name]:
                    remove('default', row)
            row = dict(kept)
            if best[pk_name] != kept[pk_name]:
                # What this shop made is the better one: it goes online under the id that online keeps
                row.update({name: value for name, value in best.items() if name != pk_name and name not in NOT_COPIED})
                online_time = changed_at(kept['sync_offline'], kept['sync_online'])
                row['sync_offline'] = max(best['sync_offline'] or current_unix_ms(), online_time + 1)
            elif any(m[pk_name] == kept[pk_name] for m in mine):
                continue  # this shop has the online one already, send() and fetch() do the rest
            if not model_class.objects.using('default').filter(pk=kept[pk_name]).update(**row):
                insert('default', model_class, [row])
            print(f"🔗 {path_of(model_class)} {key[-1]}: made in two places, now one")
        except LINK_LOST:
            raise
        except Exception as e:
            print(f"❌ {path_of(model_class)} {key[-1]} is there twice and could not be joined: {e}")


def give_missing_times(model_class):
    """Records sent by an older version have no sync_online, so the other shops never got them.
    They get the time of the change, so that they spread over the months, see compare()."""
    rows = model_class.objects.using('online').filter(sync_online=None)
    rows.exclude(sync_offline=None).update(sync_online=F('sync_offline'))
    rows.filter(sync_offline=None).update(sync_online=online_now())


def sync_model(model_class, since=None):
    """Returns (sent, fetched). since: see compare()."""
    label = path_of(model_class)
    before = load_failed()
    again = [key[2] for key in before if key[:2] == (label, 'online')]

    join_same_names(model_class)
    if since is None:
        give_missing_times(model_class)
    sent, failed = send(model_class)

    todo, only_here = compare(model_class, since)
    if only_here:
        sent_again, failed_again = send_again(model_class, only_here)
        sent += sent_again
        failed |= failed_again
    known = {str(pk) for pk in todo}
    todo += [pk for pk in again if pk not in known]
    if todo:
        gone = deleted_ids('default', model_class, todo)
        todo = [pk for pk in todo if str(pk) not in gone]
    fetched, not_fetched = fetch(model_class, todo)
    if since is None:
        fill_missing_links(model_class)
    for using in ('online', 'default'):
        move_running_number(using, model_class)

    save_failed({key for key in before if key[0] != label} | failed | not_fetched)
    if sent or fetched or failed or not_fetched:
        print(f"🔄 {label}: {sent} sent, {fetched} fetched, {len(failed | not_fetched)} failed")
    return sent, fetched


# === Deleted records ===
def copy_deletions(since=None):
    """The list of deleted records goes to everybody. In each database the field `deleted` says if it is done THERE."""
    Deleted_Record = apps.get_model("sync", "Deleted_Record")
    if since is None:
        give_missing_times(Deleted_Record)

    def key(row):
        return row['model_name'], row['model_id']

    def missing(target, rows):
        names = Deleted_Record.objects.using(target).filter(model_id__in=[row['model_id'] for row in rows])
        found = {(name, model_id) for name, model_id in names.values_list('model_name', 'model_id')}
        return [row for row in rows if key(row) not in found]

    def copy(target, rows):
        """A line that cannot be written is left out and told, it must not stop the bills."""
        write_rows(target, Deleted_Record, rows, lambda some: insert(target, Deleted_Record, some))

    unsent = [record_values(obj) for obj in waiting(Deleted_Record)]
    for part in chunks(unsent):
        stamp = online_now()
        rows = missing('online', part)
        for row in rows:
            row.update(deleted=0, sync_online=stamp)
            if row['sync_offline'] is not None:
                row['sync_offline'] = min(row['sync_offline'], stamp)
        copy('online', rows)
        Deleted_Record.objects.using('default').filter(pk__in=[row['id'] for row in part]).update(
            sync_online=stamp, sync_offline=Least(F('sync_offline'), stamp)
        )

    for part in chunks(compare(Deleted_Record, since)[0]):
        rows = [record_values(obj) for obj in Deleted_Record.objects.using('online').filter(pk__in=part)]
        copy('default', [{**row, 'deleted': 0} for row in missing('default', rows)])


def apply_deletions(plan):
    Deleted_Record = apps.get_model("sync", "Deleted_Record")
    for since in plan.look([Deleted_Record]).values():
        copy_deletions(since)
    for target in ('online', 'default'):
        by_model = {}
        for record in Deleted_Record.objects.using(target).filter(deleted=0):
            by_model.setdefault((record.app_name, record.model_name), []).append(record)
        for (app_name, model_name), records in by_model.items():
            for part in chunks(records):
                done = []
                try:
                    model = apps.get_model(app_name, model_name)
                    pks = [record.model_id for record in part]
                    still = {str(obj.pk): obj for obj in model.objects.using(target).filter(pk__in=pks)}
                except LINK_LOST:
                    raise
                except (LookupError, AttributeError, ValueError) as e:
                    # No such kind of record in this version: nothing to delete, and asking again will not help
                    print(f"⚠️ Deleted {model_name} records in {target} are left out: {e}")
                    ids = [record.pk for record in part]
                    Deleted_Record.objects.using(target).filter(pk__in=ids).update(deleted=1)
                    continue
                except Exception as e:
                    print(f"❌ Deleted {model_name} records in {target}: {e}")
                    continue
                for record in part:
                    try:
                        if obj := still.get(record.model_id):
                            obj.delete()
                            print(f"🗑️ Deleted {model_name} ({record.model_id}) in {target}")
                        done.append(record.pk)
                    except LINK_LOST:
                        raise
                    except Exception as e:
                        # It stays pending and is tried again next time
                        print(f"❌ Error deleting {model_name} ({record.model_id}) in {target}: {e}")
                Deleted_Record.objects.using(target).filter(pk__in=done).update(deleted=1)


def models_to_sync():
    """A record comes after the records it points to: first the shop, then its bills, then their items."""
    found, seen = [], set()

    def add(model_class):
        if model_class in seen:
            return
        seen.add(model_class)
        for f in (*model_class._meta.concrete_fields, *model_class._meta.many_to_many):
            if f.remote_field and isinstance(f.remote_field.model, type):
                add(f.remote_field.model)
        if has_sync_fields(model_class) and path_of(model_class) != 'sync.Deleted_Record':
            found.append(model_class)

    for model_class in apps.get_models():
        add(model_class)
    return found


def sync_all():
    """Returns (sent, fetched)."""
    read_online_clock()
    plan = Plan()
    apply_deletions(plan)
    totals = [0, 0]
    todo = plan.look(models_to_sync())
    for turn in range(2):
        for model_class, since in todo.items():
            if turn and not any(key[0] == path_of(model_class) for key in load_failed()):
                continue  # the second turn is for records that had to wait for another one
            for i, number in enumerate(sync_model(model_class, since)):
                totals[i] += number
    plan.save()
    return totals


@contextlib.contextmanager
def only_one():
    """False when another sync of this shop is still running, also one that a closed server has left behind.
    Windows frees the lock when the program ends, however it ends."""
    with open(Path(settings.BASE_DIR) / 'sync.lock', 'a+') as file:
        try:
            if msvcrt:
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            if msvcrt:
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)


def main():
    with only_one() as alone:
        if alone:
            run()
        else:
            print("⏭️ Another sync is still running.")


def run():
    started = time.time()
    print("📡 Starting sync (shop ↔ online)...")
    if not get_remote_database_url():
        write_status(set_up=False)
        print("⛔ No online database is set up.")
        return
    if not enabled():
        print("⛔ Online sync is switched off in General Setting.")
        return
    mark_running()
    if not test_connection('default'):
        write_status(error='The database of this shop cannot be reached.')
        print("⛔ Local DB connection failed.")
        return
    if not configure_online_database() or not test_connection('online'):
        write_status(error='The online database cannot be reached. Is there internet?')
        print("⛔ Online DB setup or connection failed.")
        return

    try:
        sent, fetched = sync_all()
    except LINK_LOST as e:
        took = time.time() - started
        write_status(error='The connection was lost. The rest is sent at the next sync.', failed=len(load_failed()), seconds=took)
        print(f"⛔ Connection lost, the rest follows at the next sync: {e}")
        return
    except Exception as e:
        write_status(error=f'{type(e).__name__}: {e}'[:200])
        raise

    failed = load_failed()
    write_status(finished=True, sent=sent, fetched=fetched, failed=len(failed), seconds=time.time() - started)
    if failed:
        print(f"\n⚠️ {len(failed)} record(s) could not be copied and will be tried again. See {failed_file()}")
    print(f"\n✅ Sync complete: {sent} sent, {fetched} fetched.")


if __name__ == "__main__":
    main()
