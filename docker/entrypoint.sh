#!/bin/sh
# Soberana IA container entrypoint: uvicorn behind nginx, both in one container.
# nginx stays in the foreground as PID 1 (supervised by Docker's restart policy);
# if uvicorn dies, its /health proxy fails the container healthcheck.
set -e

uvicorn src.api.app:app --host 127.0.0.1 --port 8000 --log-level warning &

exec nginx -c /etc/nginx/nginx.conf -g 'daemon off;'
