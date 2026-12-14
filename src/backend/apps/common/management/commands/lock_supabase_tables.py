"""Close the public schema to Supabase's API roles (anon, authenticated).

Enables Row Level Security with no policies and revokes all grants.
Django connects as the table owner, which RLS does not restrict.
Safe to run repeatedly. Does nothing on databases other than PostgreSQL.
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

API_ROLES = ('anon', 'authenticated')


class Command(BaseCommand):
    help = 'Lock the public schema against the Supabase Data API roles.'

    def add_arguments(self, parser):
        parser.add_argument('--check', action='store_true',
                            help='Change nothing; fail if anything is still open.')

    def handle(self, *args, **options):
        if connection.vendor != 'postgresql':
            self.stdout.write('Skipped: not a PostgreSQL database.')
            return

        with connection.cursor() as cursor:
            # A plain PostgreSQL server (local, CI) has no Supabase roles.
            cursor.execute('SELECT rolname FROM pg_roles WHERE rolname = ANY(%s)', [list(API_ROLES)])
            roles = [row[0] for row in cursor.fetchall()]

            if options['check']:
                self._check(cursor, roles)
            else:
                with transaction.atomic():
                    self._lock(cursor, roles)

    def _lock(self, cursor, roles):
        quote = connection.ops.quote_name
        for table in self._tables_without_rls(cursor):
            cursor.execute(f'ALTER TABLE public.{quote(table)} ENABLE ROW LEVEL SECURITY')
        for role in roles:
            cursor.execute(f'REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {quote(role)}')
            cursor.execute(f'REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {quote(role)}')
        self.stdout.write('Tables locked.')

    def _check(self, cursor, roles):
        problems = [f'{table}: row level security is off'
                    for table in self._tables_without_rls(cursor)]
        for role in roles:
            cursor.execute(
                """
                SELECT c.relname FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
                  AND (has_table_privilege(%s, c.oid,
                           'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER')
                       OR has_any_column_privilege(%s, c.oid,
                           'SELECT, INSERT, UPDATE, REFERENCES'))
                ORDER BY c.relname
                """,
                [role, role],
            )
            problems += [f'{row[0]}: {role} still has access' for row in cursor.fetchall()]

        if problems:
            raise CommandError('Not locked:\n' + '\n'.join(problems))
        self.stdout.write('OK')

    def _tables_without_rls(self, cursor):
        cursor.execute(
            """
            SELECT c.relname FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
              AND NOT c.relrowsecurity
            ORDER BY c.relname
            """
        )
        return [row[0] for row in cursor.fetchall()]