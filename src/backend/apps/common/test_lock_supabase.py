from io import StringIO
from unittest import skipUnless

from django.core.management import CommandError, call_command
from django.db import connection
from django.test import TestCase


@skipUnless(connection.vendor != 'postgresql', 'SQLite-only check')
class LockSupabaseNoOpTests(TestCase):
    def test_does_nothing_on_sqlite(self):
        out = StringIO()
        call_command('lock_supabase_tables', stdout=out)
        call_command('lock_supabase_tables', '--check', stdout=out)
        self.assertIn('Skipped', out.getvalue())


@skipUnless(connection.vendor == 'postgresql', 'needs PostgreSQL (TEST_DATABASE_URL)')
class LockSupabasePostgresTests(TestCase):
    def test_check_fails_until_tables_are_locked(self):
        with self.assertRaises(CommandError):
            call_command('lock_supabase_tables', '--check', stdout=StringIO())
        call_command('lock_supabase_tables', stdout=StringIO())
        out = StringIO()
        call_command('lock_supabase_tables', '--check', stdout=out)
        self.assertIn('OK', out.getvalue())

    def test_locking_twice_is_harmless(self):
        call_command('lock_supabase_tables', stdout=StringIO())
        call_command('lock_supabase_tables', stdout=StringIO())
        call_command('lock_supabase_tables', '--check', stdout=StringIO())