"""Gunicorn settings for Render's free web service (shared 0.1 CPU, 512 MB RAM).

Start command:  gunicorn config.wsgi -c gunicorn.conf.py
"""
import os

bind = f"0.0.0.0:{os.getenv('PORT', '10000')}"
workers = int(os.getenv('WEB_CONCURRENCY', '2'))      # more workers would only exhaust RAM
worker_class = 'gthread'                              # requests mostly wait on Supabase/Mailjet
threads = int(os.getenv('GUNICORN_THREADS', '4'))     # 2 x 4 = 8 database connections at most
timeout = 120                                         # a 10 MB upload on a slow link
graceful_timeout = 30
keepalive = 5
max_requests = 1000                                   # recycle workers, limits memory creep
max_requests_jitter = 100
worker_tmp_dir = '/dev/shm'                           # heartbeat files in memory, not on disk
accesslog = '-'
errorlog = '-'