# Video File Organizer with AI

An intelligent, high-performance video file organization system that uses AI (LLM) to automatically classify and organize large video collections. Built for handling 50,000+ files with smart duplicate detection, metadata extraction, and web API enrichment.

## Features

- 🔍 **Smart File Discovery** - Recursively scans directories for video files
- 🎯 **AI Classification** - Uses GPT-4o-mini or Claude for intelligent categorization
- 🔄 **Duplicate Detection** - Multiple strategies:
  - Exact hash matching
  - Quick hash for large files
  - Resolution variants (same content, different quality)
  - Duration and filename similarity matching
- 📊 **Metadata Extraction** - Uses pymediainfo/ffprobe for comprehensive video data
- 🌐 **Web API Enrichment** - Optional TMDB/OMDB integration for additional metadata
- 💾 **Resume Capability** - SQLite database tracks processing state
- 🔒 **Safety First** - Dry-run mode, backup creation, collision handling
- ⚡ **High Performance** - Async I/O, parallel processing, batched API calls
- 💰 **Cost Tracking** - Monitors LLM API usage and costs

## Installation

### Option 1: Docker (Recommended)

```bash
# Pull from GitHub Container Registry
docker pull ghcr.io/itsmaxyd/pyai-organize:latest

# Or use docker-compose (see DOCKER.md for details)
docker-compose run --rm pyai-organize --help
```

See [DOCKER.md](DOCKER.md) for complete Docker documentation.

### Option 2: Local Installation

1. **Clone or download** this project

2. **Install dependencies:**

```bash
pip install -r requirements.txt
```

3. **Install system dependencies** (choose one):

**For metadata extraction with pymediainfo:**
```bash
# Ubuntu/Debian
sudo apt-get install libmediainfo-dev

# macOS
brew install media-info
```

**OR use ffmpeg/ffprobe:**
```bash
# Ubuntu/Debian
sudo apt-get install ffmpeg

# macOS
brew install ffmpeg
```

4. **Set up environment variables:**

Copy `.env.example` to `.env` and add your API keys:

```bash
cp .env.example .env
```

Edit `.env`:
```
OPENAI_API_KEY=your_openai_api_key_here
# OR
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Optional
TMDB_API_KEY=your_tmdb_api_key_here
OMDB_API_KEY=your_omdb_api_key_here
```

5. **Configure your settings:**

Edit `config.yaml`:
- Set `source_directories` to your video folders
- Set `output_directory` for organized files
- Customize categories and templates
- Adjust processing settings

## Quick Start

### Full Automated Workflow

Run the complete process:

```bash
python main.py full
```

This will:
1. Scan all source directories
2. Extract metadata
3. Detect duplicates
4. Classify with AI
5. (Optional) Enrich with web APIs

Then organize with:
```bash
# Preview (dry-run)
python main.py organize

# Execute (actually move files)
python main.py organize --execute
```

### Step-by-Step Workflow

For more control, run each step individually:

```bash
# 1. Scan directories and hash files
python main.py scan

# 2. Extract video metadata
python main.py extract

# 3. Detect duplicates
python main.py duplicates

# 4. Classify with AI
python main.py classify

# 5. Enrich metadata (optional)
python main.py enrich

# 6. View statistics
python main.py stats

# 7. Preview organization plan
python main.py organize

# 8. Execute organization
python main.py organize --execute
```

## Commands

### `scan`
Discovers and indexes video files from source directories. Calculates file hashes for duplicate detection.

### `extract`
Extracts video metadata (duration, resolution, codec, bitrate) and parses filename information.

### `duplicates`
Detects duplicate files using multiple strategies. Generates duplicate groups and marks the best file to keep.

### `classify`
Uses AI (OpenAI or Anthropic) to classify videos into categories, extract titles, identify TV shows vs movies, and parse season/episode information.

### `enrich`
(Optional) Enriches metadata by querying TMDB/OMDB APIs for additional information like ratings, genres, and descriptions.

### `organize`
Creates and executes organization plan to move/rename files based on classification. Use `--execute` flag to actually move files (default is dry-run).

### `stats`
Displays processing statistics and current database state.

### `report-duplicates`
Shows detailed duplicate report with recommendations on which files to keep/delete.

### `add-directories`
Adds new directories to the configuration:
```bash
python main.py add-directories /path/to/videos1 /path/to/videos2
```

### `reset`
Resets the database (WARNING: deletes all processing data).

## Configuration

### `config.yaml`

```yaml
# Source directories to scan
source_directories:
  - /path/to/your/videos/folder1
  - /path/to/your/videos/folder2

# Where to organize files
output_directory: /path/to/organized/videos

# Organization templates
organization_template: "{category}/{title}/{season}/S{season:02d}E{episode:02d} - {title}.{ext}"
movie_template: "{category}/{title} ({year})/{title} ({year}) - {quality}.{ext}"

# Categories
categories:
  - Movies
  - TV Shows
  - Documentaries
  - YouTube Videos
  - Tutorials
  - Music Videos
  - Anime
  - Shorts
  - Other

# LLM settings
llm:
  provider: "openai"  # or "anthropic"
  model: "gpt-4o-mini"
  batch_size: 15
  temperature: 0.1

# Processing
processing:
  max_concurrent_metadata: 10
  max_concurrent_hash: 4
  
# Duplicate detection
duplicates:
  strategy: "keep_highest_quality"
  duration_tolerance: 2
  similarity_threshold: 0.85

# Web APIs
web_apis:
  enabled: true
  tmdb_enabled: true
  confidence_threshold: 0.8

# Safety
safety:
  dry_run: true
  create_backup: true
  verify_space: true
```

## Cost Estimation

For **50,000 files** using **GPT-4o-mini**:
- Batch size: 15 files per request
- ~3,333 API calls
- Estimated tokens: ~10M input, ~2M output
- **Estimated cost: $5-15**

Tips to reduce costs:
- Increase batch size (faster, cheaper per file)
- Use larger batches for similar content
- Skip enrichment for low-confidence classifications

## Architecture

```
┌─────────────────┐
│  File Scanner   │ ← Discovers & hashes files
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Metadata Extract│ ← Extracts video info
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Duplicate Detect│ ← Finds duplicates
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  AI Classifier  │ ← LLM classification
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Web Enricher   │ ← Optional TMDB/OMDB
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  File Organizer │ ← Moves & renames
└─────────────────┘
```

## Database Schema

SQLite database stores:
- **files** - File paths, sizes, hashes, status
- **metadata** - Video duration, resolution, codecs
- **parsed_info** - Extracted title, year, season/episode
- **classifications** - AI classification results
- **enrichments** - Web API metadata
- **duplicate_groups** - Duplicate file groups
- **organization_plan** - Planned file moves

## Supported Video Formats

- MP4, MKV, AVI, MOV, WMV
- FLV, WebM, M4V, MPG, MPEG
- 3GP, TS, M2TS

## Troubleshooting

### "pymediainfo not available"
Install libmediainfo: `sudo apt-get install libmediainfo-dev` (Linux) or `brew install media-info` (macOS)

### "ffprobe not available"
Install ffmpeg: `sudo apt-get install ffmpeg` (Linux) or `brew install ffmpeg` (macOS)

### "API key not set"
Make sure you've created `.env` file with your API keys.

### Slow processing
- Increase `max_concurrent_metadata` in config
- Increase `max_concurrent_hash` for faster hashing
- Increase `batch_size` for faster classification (but watch API rate limits)

### High API costs
- Reduce `batch_size` won't help costs, just increases latency
- Skip enrichment for low-confidence files
- Use cheaper model (though gpt-4o-mini is already very cheap)

## License

MIT License - Feel free to use and modify!

## Contributing

Contributions welcome! Please feel free to submit pull requests or open issues.

## Roadmap

- [ ] GUI interface
- [ ] Support for audio files
- [ ] Automatic subtitle download
- [ ] Integration with Plex/Jellyfin
- [ ] Custom ML model training for classification
- [ ] Cloud storage support (S3, Google Drive)
- [ ] Multi-language support

