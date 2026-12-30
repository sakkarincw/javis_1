#!/bin/bash
cd "$(dirname "$0")"
echo "⚡ Starting J.A.R.V.I.S. Personal AI System..."
(sleep 1 && open "http://127.0.0.1:8765") &
python3 server.py
