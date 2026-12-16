#!/bin/bash
cd "$(dirname "$0")"
[ -d venv ] || python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python manage.py makemigrations wardrobe
python manage.py migrate
python manage.py seed
echo "Open http://127.0.0.1:8000 (Ctrl+C to stop)"
python manage.py runserver 0.0.0.0:8000
