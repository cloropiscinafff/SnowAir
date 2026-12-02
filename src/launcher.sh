#!/bin/sh
# SnowAir launcher. Starts Snow Leopard's own Python through a link inside
# this app, so the menu bar and Dock show "SnowAir" rather than "Python".
DIR="$(cd "$(dirname "$0")" && pwd)"
PY="$DIR/python"
if [ ! -x "$PY" ] || ! "$PY" -c 'import objc' >/dev/null 2>&1; then
    PY=/usr/bin/python
fi
exec "$PY" "$DIR/../Resources/app.py" "$@"
