#!/bin/bash
# Setup script for trading app on Linux
set -e

# Backend setup
cd "$(dirname "$0")/backend"
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install fastapi uvicorn
python db.py  # Initialize DB

# Frontend setup
cd ../frontend
if [ ! -d "node_modules" ]; then
  npx create-react-app .
fi
npm install

echo "Setup complete. To run backend:"
echo "  cd backend && source venv/bin/activate && uvicorn main:app --reload"
echo "To run frontend:"
echo "  cd frontend && npm start"
