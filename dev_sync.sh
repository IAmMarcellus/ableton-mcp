#!/bin/bash

# dev_sync.sh - Automates AbletonMCP Remote Script installation and testing

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}🚀 Starting AbletonMCP Dev Sync...${NC}"

# Ensure we're in the project root
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Check if uv is installed
if command -v uv >/dev/null 2>&1; then
    PYTHON_CMD="uv run python"
    echo -e "${GREEN}✅ Using 'uv' for python execution${NC}"
else
    # Fallback to standard python if uv is not present
    PYTHON_CMD="python3"
    echo -e "${YELLOW}⚠️  'uv' not found, using 'python3'${NC}"
fi

echo -e "${BLUE}📦 Reinstalling Remote Script and restarting Ableton Live...${NC}"
$PYTHON_CMD -m MCP_Server.cli install --force

if [ $? -ne 0 ]; then
    echo -e "${RED}❌ Failed to install Remote Script.${NC}"
    exit 1
fi

# Send 'y' keypress immediately to handle recovery dialog
echo -e "${BLUE}🎹 Sending 'y' to Ableton to handle recovery dialog...${NC}"
(
    echo -e "${BLUE}🎹 Attempting 'y' keypress...${NC}"
    # Try multiple methods: keystroke and key code
    osascript -e 'tell application "Ableton Live 12 Suite" to activate' \
              -e 'tell application "System Events" to keystroke "y"' 2>&1 | sed 's/^/  [osascript-1] /'
    osascript -e 'tell application "System Events" to key code 16' 2>&1 | sed 's/^/  [osascript-2] /'
) &

echo -e "${BLUE}⏳ Waiting for Ableton Live to initialize...${NC}"
# We'll use a loop to check if the port becomes available, but with a timeout
MAX_WAIT=30
WAIT_COUNT=0
PORT=9877

while ! nc -z localhost $PORT 2>/dev/null; do
    if [ $WAIT_COUNT -ge $MAX_WAIT ]; then
        echo -e "${YELLOW}⚠️  Timeout waiting for port $PORT to become available. Remote script might not be loaded.${NC}"
        break
    fi
    echo -ne "${YELLOW}⏳ Waiting for Remote Script to start on port $PORT... ($WAIT_COUNT/$MAX_WAIT)\r${NC}"
    sleep 1
    WAIT_COUNT=$((WAIT_COUNT + 1))
done
echo -e "\n${GREEN}✅ Remote Script is responding on port $PORT!${NC}"

# If an argument is provided, run that test, otherwise run diagnostics
if [ $# -gt 0 ]; then
    TEST_FILE=$1
    if [[ ! "$TEST_FILE" =~ ^tests/ ]]; then
        TEST_FILE="tests/$TEST_FILE"
    fi
    if [[ ! "$TEST_FILE" =~ \.py$ ]]; then
        TEST_FILE="${TEST_FILE}.py"
    fi
    
    if [ -f "$TEST_FILE" ]; then
        echo -e "${BLUE}🧪 Running test: $TEST_FILE${NC}"
        $PYTHON_CMD "$TEST_FILE"
    else
        echo -e "${RED}❌ Test file not found: $TEST_FILE${NC}"
        exit 1
    fi
else
    echo -e "${BLUE}🔍 Running default diagnostics...${NC}"
    $PYTHON_CMD tests/test_remote_script.py
fi

echo -e "${GREEN}✅ Dev sync complete!${NC}"
