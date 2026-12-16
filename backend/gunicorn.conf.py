import os

bind = "0.0.0.0:" + os.environ.get("PORT", "10000")
# The local cache and provider budgets are shared by threads in one process.
workers = 1
worker_class = "gthread"
threads = 4
timeout = 180
accesslog = None
errorlog = "-"
loglevel = "warning"
# Django handles the trusted edge protocol explicitly, never X-Forwarded-Host.
forwarded_allow_ips = ""
