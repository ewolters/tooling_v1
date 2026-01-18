#!/bin/bash
# Juniperware Development Setup Script (Bash)
# Run: ./scripts/setup.sh

set -e

echo -e "\033[36mSetting up Juniperware development environment...\033[0m"

# Check if venv exists
if [ ! -d ".venv" ]; then
    echo -e "\033[33mCreating virtual environment...\033[0m"
    python3 -m venv .venv
fi

# Activate venv
echo -e "\033[33mActivating virtual environment...\033[0m"
source .venv/bin/activate

# Upgrade pip
echo -e "\033[33mUpgrading pip...\033[0m"
python -m pip install --upgrade pip

# Install package in editable mode with all dependencies
echo -e "\033[33mInstalling juniperware with all dependencies...\033[0m"
pip install -e ".[all]"

# Install tools in editable mode
echo -e "\033[33mInstalling tools...\033[0m"
pip install -e "./tools/juniper_hello"

echo -e "\n\033[32mSetup complete!\033[0m"
echo -e "\033[36mActivate the environment with: source .venv/bin/activate\033[0m"
echo -e "\033[36mTry: juniper-hello --help\033[0m"
