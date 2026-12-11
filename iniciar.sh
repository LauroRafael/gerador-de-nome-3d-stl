#!/bin/bash
cd "$(dirname "$0")"
# Recria o venv se ele foi copiado de outro caminho (activate guarda path absoluto)
if [ -d venv ] && ! grep -qF "$PWD/venv" venv/bin/activate 2>/dev/null; then
    echo "venv antigo detectado (de outro caminho). Recriando..."
    rm -rf venv
fi
if [ ! -d venv ]; then
    python3 -m venv venv || { echo "Instale: sudo apt install python3-venv python3-tk"; exit 1; }
    ./venv/bin/pip install -r requirements.txt
fi
./venv/bin/python nametag_app.py
