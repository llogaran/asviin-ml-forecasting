#!/bin/sh
# Soberana IA container entrypoint: uvicorn behind nginx, both in one container.
# nginx stays in the foreground as PID 1 (supervised by Docker's restart policy);
# if uvicorn dies, its /health proxy fails the container healthcheck.
#
# Render/Railway/Cloud Run inject PORT; locally it defaults to 8080. The nginx
# template is materialized in /tmp because the runtime user cannot write /etc.
set -e

PORT="${PORT:-8080}"
case "$PORT" in
    ''|*[!0-9]*)
        echo "PORT must be a numeric value, got: $PORT" >&2
        exit 1
        ;;
esac

sed "s/__PORT__/${PORT}/g" /etc/nginx/nginx.conf.template > /tmp/nginx.conf

uvicorn src.api.app:app --host 127.0.0.1 --port 8000 --log-level warning &

exec nginx -c /tmp/nginx.conf -g 'daemon off;'
