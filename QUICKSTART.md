# Quick Start Guide

## 🚀 Get Started in 5 Minutes

### 1. Install Dependencies

```bash
# Run the setup script
./setup.sh

# Or manually:
pip install -r requirements.txt
```

### 2. Configure API Keys

Edit `.env` file:
```bash
OPENAI_API_KEY=sk-your-key-here
```

Get your API key from:
- OpenAI: https://platform.openai.com/api-keys
- Anthropic: https://console.anthropic.com/

### 3. Configure Directories

Edit `config.yaml`:
```yaml
source_directories:
  - /path/to/your/videos
  
output_directory: /path/to/organized/videos
```

### 4. Run!

**Option A: Full Automated Workflow**
```bash
python main.py full
```

**Option B: Preview Organization (Dry Run)**
```bash
python main.py organize
```

**Option C: Execute Organization**
```bash
python main.py organize --execute
```

## 📊 Common Commands

```bash
# View help
python main.py --help

# View statistics
python main.py stats

# View duplicate report
python main.py report-duplicates

# Add new directories
python main.py add-directories /new/video/path

# Reset database (start over)
python main.py reset
```

## 🎯 Step-by-Step Workflow

For more control:

```bash
# 1. Scan and hash files
python main.py scan

# 2. Extract metadata
python main.py extract

# 3. Find duplicates
python main.py duplicates

# 4. Classify with AI
python main.py classify

# 5. Enrich (optional)
python main.py enrich

# 6. Organize files
python main.py organize --execute
```

## 💡 Tips

**Cost Savings:**
- Start with a small test directory first
- Use `dry_run: true` in config.yaml (default)
- Batch size of 15 is optimal for cost/speed

**Performance:**
- Increase `max_concurrent_metadata` for faster processing
- Process in chunks if you have 100k+ files
- Use quick hash for large files (automatic)

**Safety:**
- Always run `organize` without `--execute` first (dry-run)
- Keep backups of important files
- The system tracks everything in SQLite database

## 🔧 Troubleshooting

**"No module named 'pymediainfo'"**
```bash
pip install pymediainfo
sudo apt-get install libmediainfo-dev  # Linux
brew install media-info  # macOS
```

**"ffprobe not found"**
```bash
sudo apt-get install ffmpeg  # Linux
brew install ffmpeg  # macOS
```

**"API key not set"**
- Make sure `.env` file exists
- Check that API key starts with `sk-` (OpenAI)
- Verify key is active on the platform

**Files not being organized**
- Check file status: `python main.py stats`
- Verify files are supported formats (mp4, mkv, avi, etc.)
- Check logs in `organizer.log`

## 📁 Example Directory Structure

**Before:**
```
/videos/
  ├── random_movie_2023_1080p.mkv
  ├── Show.S01E01.720p.x264.mp4
  ├── another-video.avi
  └── ...
```

**After:**
```
/organized/
  ├── Movies/
  │   └── Random Movie (2023)/
  │       └── Random Movie (2023) - 1080p.mkv
  ├── TV Shows/
  │   └── Show/
  │       └── Season 01/
  │           └── S01E01 - Show.mp4
  └── ...
```

## 🎓 Advanced Usage

**Custom Templates:**

Edit `config.yaml`:
```yaml
# For TV Shows
organization_template: "{category}/{title}/{season}/S{season:02d}E{episode:02d} - {title}.{ext}"

# For Movies
movie_template: "{category}/{title} ({year})/{title} ({year}) - {quality}.{ext}"
```

**Available Variables:**
- `{category}` - Movies, TV Shows, etc.
- `{title}` - Extracted title
- `{year}` - Release year
- `{season}` - Season number
- `{episode}` - Episode number
- `{quality}` - Resolution (1080p, 720p, etc.)
- `{ext}` - File extension

**Processing Large Collections:**

For 50k+ files, process in batches:
```bash
# Set chunk_size in config.yaml
processing:
  chunk_size: 1000
```

## 💰 Cost Estimation

**GPT-4o-mini pricing (as of 2024):**
- Input: $0.15 per 1M tokens
- Output: $0.60 per 1M tokens

**Example for 50,000 files:**
- ~3,333 API calls (batch size 15)
- ~10M input tokens + 2M output tokens
- **Total: $5-15**

**To minimize costs:**
- Increase batch size to 20-25
- Skip enrichment for low-confidence files
- Process similar content together

## 🆘 Need Help?

1. Check `README.md` for detailed documentation
2. View command help: `python main.py COMMAND --help`
3. Check logs: `organizer.log`
4. Review database: Use SQLite browser on `video_organizer.db`

## 📝 Sample Workflow Output

```
╔══════════════════════════════════════════════╗
║    Video File Organizer with AI              ║
║    Intelligent video organization system     ║
╚══════════════════════════════════════════════╝

Scanning: /home/user/videos
Found 1,234 video files
Indexed 1,234 files
Hashed 1,234 files

Extracting metadata from 1,234 files...
Processed 1,234 files

Detecting duplicates...
Found 15 exact duplicate groups (30 files)
Found 8 variant groups (24 files)

Classifying 1,234 files...
Using openai with model gpt-4o-mini
Batch size: 15

Classified 1,234 files
Total tokens used: 856,342
Estimated cost: $0.64

Organization Plan (1,204 files)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Category          Files    Total Size
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Movies              456      2.3 TB
TV Shows            678      1.8 TB
Documentaries        45      256 GB
YouTube Videos       25       12 GB
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

✓ Organization complete!
```

Enjoy organizing your video collection! 🎬

