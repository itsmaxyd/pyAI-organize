#!/bin/bash
# Setup script for Video File Organizer

echo "========================================="
echo "Video File Organizer - Setup"
echo "========================================="
echo ""

# Check Python version
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "✓ Python version: $python_version"

# Create virtual environment (optional but recommended)
read -p "Create virtual environment? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]
then
    echo "Creating virtual environment..."
    python3 -m venv venv
    source venv/bin/activate
    echo "✓ Virtual environment activated"
fi

# Install dependencies
echo ""
echo "Installing dependencies..."
pip install -r requirements.txt

# Check for pymediainfo
echo ""
echo "Checking for system dependencies..."

if command -v mediainfo &> /dev/null
then
    echo "✓ mediainfo is installed"
else
    echo "⚠ mediainfo not found"
    echo "  Install with: sudo apt-get install libmediainfo-dev (Ubuntu/Debian)"
    echo "  Or: brew install media-info (macOS)"
fi

# Check for ffprobe
if command -v ffprobe &> /dev/null
then
    echo "✓ ffprobe is installed"
else
    echo "⚠ ffprobe not found"
    echo "  Install with: sudo apt-get install ffmpeg (Ubuntu/Debian)"
    echo "  Or: brew install ffmpeg (macOS)"
fi

# Setup .env if not exists
echo ""
if [ ! -f .env ]; then
    echo "Creating .env file..."
    cp .env.example .env 2>/dev/null || cat > .env << 'EOF'
# API Keys
OPENAI_API_KEY=your_openai_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Optional Web APIs
TMDB_API_KEY=your_tmdb_api_key_here
OMDB_API_KEY=your_omdb_api_key_here

# Database
DATABASE_PATH=./video_organizer.db

# Logging
LOG_LEVEL=INFO
EOF
    echo "✓ Created .env file"
    echo "⚠ Please edit .env and add your API keys!"
else
    echo "✓ .env file already exists"
fi

# Make main.py executable
chmod +x main.py
echo "✓ Made main.py executable"

echo ""
echo "========================================="
echo "Setup complete!"
echo "========================================="
echo ""
echo "Next steps:"
echo "1. Edit .env and add your API keys"
echo "2. Edit config.yaml and set your source/output directories"
echo "3. Run: python main.py --help"
echo "4. Run: python main.py full (to start processing)"
echo ""
echo "Documentation: See README.md"
echo ""

