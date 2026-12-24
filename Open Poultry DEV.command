#!/bin/sh
# Restart the project-local database if necessary, then show the read-only walkthrough.
set -eu
cd "$(dirname "$0")"
./run db start
exec /Applications/DBeaver.app/Contents/MacOS/dbeaver \
    -con 'name=Poultry Farm DEV|create=false|connect=true' \
    -f "$PWD/sql/01_follow_an_egg_sale.sql" -bringToFront
