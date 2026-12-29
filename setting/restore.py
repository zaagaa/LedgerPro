"""Restore a PostgreSQL backup without risking the present data.

The file is loaded into a new, separate database first. Only when that worked are the two databases swapped.
"""

import os
import re
import subprocess

import psycopg2
from psycopg2 import sql

# These come up when the backup was made by another user or PostgreSQL version. The data is complete anyway
HARMLESS = re.compile(
    r'role ".*" does not exist'
    r'|must be (member of|able to SET ROLE|owner of)'
    r'|unrecognized configuration parameter'
    r'|(schema|extension) ".*" already exists'
    r'|permission denied to (create|set|change)'
)


class RestoreError(Exception):
    pass


def connection_options(db):
    return ['-U', db['USER'], '-h', db['HOST'], '-p', str(db.get('PORT') or 5432)]


def run(command, db):
    """Run a PostgreSQL program. Its error text, which never holds the password, is returned."""
    env = {**os.environ, 'PGPASSWORD': db['PASSWORD'], 'PGCLIENTENCODING': 'UTF8'}
    result = subprocess.run(command, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    return result.returncode, result.stderr


def admin_command(db, *commands):
    """Run commands that change whole databases. {} in a command is replaced by the quoted name."""
    conn = psycopg2.connect(
        dbname='postgres', user=db['USER'], password=db['PASSWORD'], host=db['HOST'], port=db.get('PORT') or 5432
    )
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            for command, *names in commands:
                cur.execute(sql.SQL(command).format(*(sql.Identifier(name) for name in names)))
    finally:
        conn.close()


def close_connections(name):
    return (
        'SELECT pg_terminate_backend(pid) FROM pg_stat_activity '
        f"WHERE datname = '{name.replace(chr(39), chr(39) * 2)}' AND pid <> pg_backend_pid()".replace('%', '%%'),
    )


def check_complete(sql_file):
    """A file that was cut off, for example by a broken download, loads without any error. Its last lines are missing."""
    with open(sql_file, 'rb') as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - 2000))
        if b'PostgreSQL database dump complete' not in f.read():
            raise RestoreError('The backup file is not complete. Nothing was changed.')


def check_loaded(db, name, errors):
    problems = [line for line in errors.splitlines() if 'ERROR:' in line and not HARMLESS.search(line)]
    if problems:
        raise RestoreError(f'The backup file has {len(problems)} errors. First one: {problems[0][-200:]}')

    conn = psycopg2.connect(
        dbname=name, user=db['USER'], password=db['PASSWORD'], host=db['HOST'], port=db.get('PORT') or 5432
    )
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('public.authentication_user'), to_regclass('public.invoice_invoice')")
            if None in cur.fetchone():
                raise RestoreError('This is not a complete LedgerPro backup.')
    finally:
        conn.close()


def restore_postgres(db, sql_file, safety_file, pg_dump, psql):
    name = db['NAME']
    new, old = f'{name}_new', f'{name}_old'
    check_complete(sql_file)

    # 1. Safety copy of what is there now
    code, errors = run([pg_dump, *connection_options(db), '-F', 'p', '-f', safety_file, name], db)
    if code:
        raise RestoreError(f'No safety backup could be made, so nothing was changed. {errors[-200:]}')

    # 2. Load the file into a new database
    try:
        admin_command(db, ('DROP DATABASE IF EXISTS {}', new), ("CREATE DATABASE {} ENCODING 'UTF8'", new))
        code, errors = run([psql, '-X', '-q', *connection_options(db), '-d', new, '-f', sql_file], db)
        if code:
            raise RestoreError(f'The backup file could not be read. {errors[-200:]}')
        check_loaded(db, new, errors)
    except Exception as e:
        admin_command(db, ('DROP DATABASE IF EXISTS {}', new))
        raise RestoreError(f'{e} Nothing was changed.') from e

    # 3. Swap
    try:
        admin_command(
            db,
            ('DROP DATABASE IF EXISTS {}', old),
            ('ALTER DATABASE {} WITH ALLOW_CONNECTIONS false', name),
            close_connections(name),
            ('ALTER DATABASE {} RENAME TO {}', name, old),
        )
        try:
            admin_command(db, close_connections(new), ('ALTER DATABASE {} RENAME TO {}', new, name))
        except Exception:
            admin_command(db, ('ALTER DATABASE {} RENAME TO {}', old, name))
            raise
    except Exception as e:
        admin_command(db, ('ALTER DATABASE {} WITH ALLOW_CONNECTIONS true', name))
        raise RestoreError(f'The databases could not be swapped, the old data is still in use. {e}') from e

    # The safety copy has the old data, so the old database is not needed any more
    try:
        admin_command(db, ('DROP DATABASE IF EXISTS {}', old))
    except psycopg2.Error as e:
        print(f'⚠️ Old database {old} could not be removed: {e}')
