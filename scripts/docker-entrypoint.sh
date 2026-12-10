#!/bin/sh
# Prepare the database, then start the server. Safe to run on every start.
set -e
python manage.py migrate --noinput
# Reference data goes in only when the database has none (it also builds the search index, so the first start takes a moment).
python manage.py load_seed_data --if-empty
exec "$@"
