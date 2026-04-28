#!/bin/bash
echo "Installing Poolfolio Python dependencies..."
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
echo "Installation complete."
