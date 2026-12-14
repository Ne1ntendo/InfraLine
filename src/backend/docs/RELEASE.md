# Release checklist

## 1. Render environment variables

| Variable | Value |
|---|---|
| `DEBUG` | `False` |
| `SECRET_KEY` | a random 50+ character string (`python -c "import secrets; print(secrets.token_urlsafe(64))"`) |
| `DATABASE_URL` | Supabase PostgreSQL connection string |
| `ALLOWED_HOSTS` | the Render host (also read from `RENDER_EXTERNAL_HOSTNAME`) |
| `CORS_ALLOWED_ORIGINS` | the Vercel URL, `https://...` with no trailing slash |
| `ADMIN_URL` | a non-default path, e.g. `ops-7f3k2` |
| `NUM_PROXIES` | `1` (verify: see 6) |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_BUCKET` | Storage. The service-role key stays on the server only. |
| `MAILJET_API_KEY`, `MAILJET_SECRET_KEY`, `MAILJET_SENDER_EMAIL`, `MAILJET_SENDER_NAME` | closure email |
| `LOGIN_RATE_PER_IP`, `LOGIN_RATE_PER_IDENTIFIER` | optional, defaults `30/min` and `10/min` |

## 2. Render commands

- Build: `pip install -r requirements.txt && python manage.py collectstatic --noinput`
- Start (the free tier has no pre-deploy hook, so everything runs here):
  `python manage.py migrate && python manage.py createcachetable && python manage.py lock_supabase_tables && gunicorn config.wsgi -c gunicorn.conf.py`
- Health check path: `/api/health`

## 3. Once, after the first deploy (Render shell)

1. `python manage.py seed_catalog` (tags and locations; the IT department edits locations in the admin afterwards)
2. `python manage.py createsuperuser` (an ADMINISTRATOR account, via `/<ADMIN_URL>/`)
3. `python manage.py storage_smoke_test`

## 4. Supabase dashboard (manual)

1. **Turn off the Data API** for the project (look for "Data API" under the project's API/Integrations settings; menu names change). Django talks to PostgreSQL directly, so nothing needs it.
2. Check the Storage bucket is **private**.
3. Verify from your laptop: `curl -i "https://<project>.supabase.co/rest/v1/accounts_user?select=*" -H "apikey: <anon key>"` must NOT return rows.

## 5. Every deploy

1. `python manage.py migrate` (already in the start command)
2. `python manage.py lock_supabase_tables --check` must print `OK`. New tables get Supabase's default grants, which is why the start command re-runs the lock.
3. `DEBUG=False SECRET_KEY=<real key> DATABASE_URL=<url> python manage.py check --deploy` must report no issues.
4. `curl -i https://<app>.onrender.com/api/health` → 200, no redirect.
5. `curl -i http://<app>.onrender.com/api/auth/me` → 301 to https; with https → 401 JSON.

## 6. After the first deploy: confirm the proxy count

Log in wrongly 31 times from two different networks. Only the network that made the attempts should get 429. If both are blocked, every user looks like one IP: adjust `NUM_PROXIES`.

## 7. Evidence for the report

- NFR-03: `python scripts/attack_suite.py --base-url https://<app>.onrender.com --password "<secret>" --runs 10 | tee attack_results.txt`
- NFR-01 / NFR-05: see the header of `loadtest/locustfile.py`; keep `loadtest/result_stats.csv`.
- NFR-06: `python manage.py test apps.common.test_archiving`
- When finished: `python manage.py seed_loadtest --deactivate`, then reject the `[attack-suite]` reports.