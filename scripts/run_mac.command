#!/bin/bash

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$DIR/.."

echo "Starting RepoWeaver..."

# Check python
if ! command -v python3 &> /dev/null; then
    echo "Python 3 is required."
    exit 1
fi

echo "Ensuring Python dependencies are installed..."
python3 -m pip install --disable-pip-version-check -r backend/requirements.txt >/dev/null

echo "Starting Backend on port 19191..."
python3 backend/main.py
