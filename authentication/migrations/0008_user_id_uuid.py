import hashlib
import logging
import uuid

from django.db import migrations, models

SALT = 'ledgerpro:user:'


def new_id(number):
    """Made from the old number, so that the same user gets the same id in the shop and in its online copy."""
    return uuid.UUID(hashlib.md5(f'{SALT}{number}'.encode()).hexdigest())


def columns_with_a_user(apps):
    """(table, column) of everything that points to a user, also tables where the database itself has no such rule."""
    found = set()
    for model in apps.get_models(include_auto_created=True):
        for field in model._meta.local_concrete_fields:
            if field.is_relation and field.remote_field.model._meta.label_lower == 'authentication.user':
                found.add((model._meta.db_table, field.column))
    return sorted(found)


class UserIdToUUID(migrations.AlterField):
    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        columns = columns_with_a_user(from_state.apps)
        if schema_editor.connection.vendor == 'postgresql':
            self.change_in_postgresql(schema_editor, columns)
        else:
            super().database_forwards(app_label, schema_editor, from_state, to_state)
            self.fill_in(schema_editor, columns)

    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        raise migrations.exceptions.IrreversibleError('The old user numbers are gone. Restore the backup instead.')

    @staticmethod
    def change_in_postgresql(schema_editor, columns):
        name = schema_editor.quote_name
        users = name('authentication_user')
        with schema_editor.connection.cursor() as cursor:
            # The program runs all migrations as one. Checks that an earlier one left for the end would stop ALTER TABLE
            cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
            cursor.execute(
                'SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) FROM pg_constraint '
                "WHERE contype = 'f' AND confrelid = 'authentication_user'::regclass ORDER BY 1, 2"
            )
            rules = cursor.fetchall()
            for table, rule, _ in rules:
                cursor.execute(f'ALTER TABLE {table} DROP CONSTRAINT {name(rule)}')

            cursor.execute("SELECT pg_get_serial_sequence('authentication_user', 'id')")
            sequence = cursor.fetchone()[0]
            cursor.execute(f'ALTER TABLE {users} ALTER COLUMN id DROP IDENTITY IF EXISTS')
            cursor.execute(f'ALTER TABLE {users} ALTER COLUMN id DROP DEFAULT')
            if sequence:
                cursor.execute(f'DROP SEQUENCE IF EXISTS {sequence}')

            for table, column in [('authentication_user', 'id'), *columns]:
                column = name(column)
                cursor.execute(
                    f'ALTER TABLE {name(table)} ALTER COLUMN {column} TYPE uuid '
                    f"USING md5('{SALT}' || {column}::text)::uuid"
                )
            for table, rule, definition in rules:
                cursor.execute(f'ALTER TABLE {table} ADD CONSTRAINT {name(rule)} {definition}')
            cursor.execute('SET CONSTRAINTS ALL DEFERRED')

    @staticmethod
    def fill_in(schema_editor, columns):
        """SQLite: the columns are text now, with the old numbers in them."""
        name = schema_editor.quote_name
        with schema_editor.connection.cursor() as cursor:
            for table, column in [('authentication_user', 'id'), *columns]:
                table, column = name(table), name(column)
                cursor.execute(f'SELECT DISTINCT {column} FROM {table} WHERE {column} IS NOT NULL')
                for (number,) in cursor.fetchall():
                    cursor.execute(
                        f'UPDATE {table} SET {column} = %s WHERE {column} = %s', [new_id(number).hex, str(number)]
                    )


def names_with_the_number(apps, schema_editor):
    """The bill design of a user, and the list of deleted users, have the number in a text."""
    alias = schema_editor.connection.alias
    Setting = apps.get_model('setting', 'Setting')
    for saved in Setting.objects.using(alias).filter(setting__regex=r'^bill_design_[0-9]+$'):
        number = saved.setting.removeprefix('bill_design_')
        Setting.objects.using(alias).filter(pk=saved.pk).update(setting=f'bill_design_{new_id(number)}')

    Deleted_Record = apps.get_model('sync', 'Deleted_Record')
    gone = Deleted_Record.objects.using(alias).filter(model_name='User', model_id__regex=r'^[0-9]+$')
    for record in gone:
        Deleted_Record.objects.using(alias).filter(pk=record.pk).update(model_id=str(new_id(record.model_id)))


def log_everybody_out(apps, schema_editor):
    """A login remembers the old number, and with it every page would fail. Sessions of the customer website stay."""
    from django.contrib.sessions.backends.db import SessionStore

    Session = apps.get_model('sessions', 'Session')
    sessions = Session.objects.using(schema_editor.connection.alias)
    store = SessionStore()
    logging.getLogger('django.security.SuspiciousSession').disabled = True  # one warning for each of the website
    old = [key for key, data in sessions.values_list('session_key', 'session_data') if '_auth_user_id' in store.decode(data)]
    sessions.filter(session_key__in=old).delete()


class Migration(migrations.Migration):
    """Users get ids like all other tables. With running numbers, two people could get the same number when a user was
    made in the shop and another one online, and then one of them was never synced."""

    # Every table with a user in it must be there already, in its newest form
    dependencies = [
        ('authentication', '0007_user_browser_access'),
        ('admin', '0003_logentry_add_action_flag_choices'),
        ('auth', '0012_alter_user_first_name_max_length'),
        ('sessions', '0001_initial'),
        ('dashboard', '0001_initial'),
        ('expenses', '0002_delete_cash_flow_expenses'),
        ('invoice', '0003_sale_staff'),
        ('pos', '0002_remove_unprintedsalelog_inventory_and_more'),
        ('purchase', '0003_purchase_stock_maintenance'),
        ('setting', '0003_image_deleted'),
        ('staff', '0009_holiday_id_and_sync'),
        ('supplier', '0001_initial'),
        ('sync', '0002_sync_indexes'),
        ('todo', '0001_initial'),
    ]

    operations = [
        UserIdToUUID(
            model_name='user',
            name='id',
            field=models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, primary_key=True, serialize=False),
        ),
        migrations.RunPython(names_with_the_number, migrations.RunPython.noop),
        migrations.RunPython(log_everybody_out, migrations.RunPython.noop),
    ]
