#!/bin/sh

# ensure we run script after db is created
echo "Waiting for PostgreSQL..."
while ! nc -z db 5432; do
  sleep 1
done

echo "PostgreSQL DB started"

python manage.py migrate
python manage.py runserver 127.0.0.1:8000