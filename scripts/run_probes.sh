#!/bin/bash

# Script to run network probes manually
# Useful for testing and ad-hoc measurements

set -e

# Color codes
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}Async Geo Prober - Manual Execution${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

# Check if running in Docker or locally
if [ -f "/.dockerenv" ]; then
    echo "Running inside Docker container"
    PYTHON_CMD="python"
    SRC_DIR="/app/src"
else
    echo "Running on local machine"
    PYTHON_CMD="python"
    SRC_DIR="./src"
fi

# Parse arguments
PROBE_TYPE=${1:-"icmp"}
TIMEOUT=${2:-5000}
RETRY=${3:-3}

echo "Configuration:"
echo "  Probe Type: $PROBE_TYPE"
echo "  Timeout: ${TIMEOUT}ms"
echo "  Retry Count: $RETRY"
echo ""

# Run the prober
echo -e "${GREEN}Starting probe execution...${NC}"
cd $SRC_DIR
$PYTHON_CMD prober.py

echo ""
echo -e "${GREEN}Probe execution complete!${NC}"
echo "Check the results/ directory for output files."
