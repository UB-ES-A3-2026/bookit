#!/bin/sh
# Arrencada del backend desplegat amb Docker (servei de Render de develop).
# Aplica les migracions pendents i aixeca gunicorn al port que indica Render.
# Si migrate falla, el servidor no arrenca i el desplegament queda en error.
set -e

python manage.py migrate --noinput
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}"
