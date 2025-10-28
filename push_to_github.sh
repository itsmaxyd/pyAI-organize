#!/bin/bash

# Script to push pyAI-Organize to GitHub
# Repository: https://github.com/itsmaxyd/pyAI-organize

set -e  # Exit on error

echo "╔════════════════════════════════════════════════════╗"
echo "║  Push pyAI-Organize to GitHub                     ║"
echo "╚════════════════════════════════════════════════════╝"
echo ""

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if we're in the right directory
if [ ! -f "main.py" ]; then
    echo -e "${RED}Error: main.py not found. Please run this script from the pyAI-Organize directory.${NC}"
    exit 1
fi

# Step 1: Push code to GitHub
echo -e "${YELLOW}Step 1: Pushing code to GitHub...${NC}"
echo "Repository: https://github.com/itsmaxyd/pyAI-organize"
echo ""
echo "You will be prompted for your GitHub credentials:"
echo "  Username: itsmaxyd"
echo "  Password: YOUR_PERSONAL_ACCESS_TOKEN (not your GitHub password)"
echo ""
echo "If you don't have a token, create one at: https://github.com/settings/tokens"
echo "Required scopes: repo, write:packages, read:packages"
echo ""
read -p "Press Enter to continue or Ctrl+C to cancel..."

# Push to GitHub
git push -u origin main

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ Code successfully pushed to GitHub!${NC}"
    echo ""
else
    echo -e "${RED}✗ Failed to push to GitHub${NC}"
    echo ""
    echo "Troubleshooting tips:"
    echo "1. Make sure you're using a Personal Access Token (not password)"
    echo "2. Create token at: https://github.com/settings/tokens"
    echo "3. Token needs 'repo' and 'write:packages' scopes"
    echo "4. If repository has existing commits, try:"
    echo "   git pull origin main --allow-unrelated-histories"
    echo ""
    exit 1
fi

# Step 2: Build and push Docker image
echo ""
echo -e "${YELLOW}Step 2: Building and pushing Docker image...${NC}"
echo ""
read -p "Do you want to build and push the Docker image now? (y/n) " -n 1 -r
echo ""

if [[ $REPLY =~ ^[Yy]$ ]]; then
    # Check if Docker is available
    if ! command -v docker &> /dev/null; then
        echo -e "${RED}Docker is not installed or not in PATH${NC}"
        exit 1
    fi
    
    # Ask for GitHub token
    echo ""
    echo "Enter your GitHub Personal Access Token for Docker login:"
    read -s GITHUB_TOKEN
    echo ""
    
    # Login to GitHub Container Registry
    echo "Logging in to ghcr.io..."
    echo $GITHUB_TOKEN | docker login ghcr.io -u itsmaxyd --password-stdin
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ Logged in to GitHub Container Registry${NC}"
    else
        echo -e "${RED}✗ Failed to login to GHCR${NC}"
        exit 1
    fi
    
    # Build image
    echo ""
    echo "Building Docker image..."
    docker build -t ghcr.io/itsmaxyd/pyai-organize:latest .
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ Docker image built successfully${NC}"
    else
        echo -e "${RED}✗ Failed to build Docker image${NC}"
        exit 1
    fi
    
    # Tag with version
    docker tag ghcr.io/itsmaxyd/pyai-organize:latest ghcr.io/itsmaxyd/pyai-organize:v1.0.0
    
    # Push images
    echo ""
    echo "Pushing Docker images to ghcr.io..."
    docker push ghcr.io/itsmaxyd/pyai-organize:latest
    docker push ghcr.io/itsmaxyd/pyai-organize:v1.0.0
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ Docker images pushed successfully${NC}"
    else
        echo -e "${RED}✗ Failed to push Docker images${NC}"
        exit 1
    fi
fi

# Summary
echo ""
echo "╔════════════════════════════════════════════════════╗"
echo "║  ✓ Successfully pushed to GitHub!                 ║"
echo "╚════════════════════════════════════════════════════╝"
echo ""
echo -e "${GREEN}Repository:${NC} https://github.com/itsmaxyd/pyAI-organize"
echo -e "${GREEN}Container:${NC}  ghcr.io/itsmaxyd/pyai-organize:latest"
echo ""
echo "Next steps:"
echo "1. Go to: https://github.com/itsmaxyd/pyAI-organize"
echo "2. Add repository description and topics"
echo "3. Make container package public (if desired):"
echo "   → https://github.com/users/itsmaxyd/packages/container/pyai-organize/settings"
echo "4. Enable GitHub Actions (should auto-run on next push)"
echo ""
echo "To use the Docker image:"
echo "  docker pull ghcr.io/itsmaxyd/pyai-organize:latest"
echo "  docker run --rm ghcr.io/itsmaxyd/pyai-organize:latest --help"
echo ""
echo -e "${GREEN}Done! 🎉${NC}"

