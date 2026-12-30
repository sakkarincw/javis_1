#!/bin/bash
cd "$(dirname "$0")"
echo "🚀 Starting A.E.G.I.S. AI Rover Bot Command Center & 3D Simulator..."
sleep 1 && open "http://localhost:8890" &
python3 server.py
