#!/bin/bash
cd "$(dirname "$0")"
if [ ! -d venv ]; then
    python3 -m venv venv || { echo "Instale: sudo apt install python3-venv python3-tk"; exit 1; }
    source venv/bin/activate
    pip install -r requirements.txt
else
    source venv/bin/activate
fi
python nametag_app.py
