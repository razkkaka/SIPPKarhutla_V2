#!/bin/zsh
set -e
cd "$(dirname "$0")"
if [ ! -d "venv" ]; then
  python3 -m venv venv
fi
source venv/bin/activate
pip install -q -r requirements.txt
python train_model.py
uvicorn app:app --reload --port 8000
