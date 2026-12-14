### Activate the virtual environment ###
# [IMPORTANT]: Run this FIRST every time before coding
cd src/backend
.venv\Scripts\Activate.ps1
.venv\Scripts\activate.bat

### Install dependencies ###
python -m pip install --upgrade pip
pip install django djangorestframework django-cors-headers python-dotenv

# OR

pip install -r requirements.txt

# Commands
## Run tests
- python manage.py test apps.reports apps.workorders apps.notifications
    + Expected output:
        "Found 104 test(s).
        Creating test database for alias 'default'...
        System check identified no issues (0 silenced).
        D:\InfraLine\src\.venv\Lib\site-packages\django\core\handlers\base.py:63: UserWarning: No directory at: D:\InfraLine\src\backend\staticfiles\
        mw_instance = middleware(adapted_handler)
        .................Could not sign reports/2026/12/lost.png
        Traceback (most recent call last):
        File "D:\InfraLine\src\backend\apps\files\services.py", line 135, in sign
            return signed_download_url(key)
                ^^^^^^^^^^^^^^^^^^^^^^^^
        File "D:\InfraLine\src\backend\apps\files\services.py", line 105, in signed_download_url
            return get_storage().signed_url(key, settings.SIGNED_URL_TTL_SECONDS)
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
        File "D:\InfraLine\src\backend\apps\files\storage.py", line 94, in signed_url
            raise StorageUnavailable()
        apps.files.exceptions.StorageUnavailable: File storage is not available right now. Please try again.
        .......................................................................................
        ----------------------------------------------------------------------
        Ran 104 tests in 247.102s

        OK
        Destroying test database for alias 'default'..."
- python manage.py test apps.notifications apps.workorders
- python manage.py test apps.reports
- python manage.py test apps.reports.test_admin
- python manage.py test apps.reports.test_detail_tags
- python manage.py test apps.reports.test_create apps.reports.test_models apps.files
- python manage.py test apps.reports.test_models apps.files apps.catalog apps.accounts
- python manage.py test apps

- python manage.py test apps.common
- python manage.py test apps.common.test_archiving
- python manage.py test apps.common.test_security
- python manage.py test apps.common.test_hardening
- python manage.py test apps.common.test_performance
- python manage.py test apps.common.test_lock_supabase
- python manage.py test apps.common.test_api_docs

- python manage.py check --deploy
- python manage.py lock_supabase_tables --check
- python scripts/attack_suite.py --base-url https://YOUR-APP.onrender.com --password "<secret>" --runs 10
- locust -f loadtest/locustfile.py --headless -u 10 -r 10 -t 2m --reset-stats --host https://YOUR-APP.onrender.com --csv loadtest/result

### Run every single test
- python manage.py test