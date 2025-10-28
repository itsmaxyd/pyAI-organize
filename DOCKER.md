# Docker Usage Guide

## Quick Start with Docker

### 1. Using Docker Compose (Recommended)

**Setup:**

```bash
# Clone the repository
git clone https://github.com/itsmaxyd/pyAI-organize.git
cd pyAI-organize

# Create .env file with your API keys
cat > .env << EOF
OPENAI_API_KEY=sk-your-key-here
TMDB_API_KEY=your-tmdb-key-here
EOF

# Edit docker-compose.yml to set your video paths
nano docker-compose.yml

# Edit config.yaml for your preferences
cp config.yaml.example config.yaml
nano config.yaml
```

**Run commands:**

```bash
# Scan files
docker-compose run --rm pyai-organize scan

# Extract metadata
docker-compose run --rm pyai-organize extract

# Detect duplicates
docker-compose run --rm pyai-organize duplicates

# Classify with AI
docker-compose run --rm pyai-organize classify

# Organize files (dry-run)
docker-compose run --rm pyai-organize organize

# Organize files (execute)
docker-compose run --rm pyai-organize organize --execute

# Full workflow
docker-compose run --rm pyai-organize full

# View statistics
docker-compose run --rm pyai-organize stats
```

### 2. Using Docker Directly

**Pull from GitHub Container Registry:**

```bash
docker pull ghcr.io/itsmaxyd/pyai-organize:latest
```

**Run with docker run:**

```bash
docker run --rm \
  -v $(pwd)/config.yaml:/app/config.yaml:ro \
  -v $(pwd)/data:/data \
  -v /path/to/videos:/videos:ro \
  -v /path/to/organized:/organized \
  -e OPENAI_API_KEY=sk-your-key-here \
  ghcr.io/itsmaxyd/pyai-organize:latest scan
```

## Building the Image

### Build locally:

```bash
# Build the image
docker build -t pyai-organize .

# Run it
docker run --rm pyai-organize --help
```

### Build for multiple architectures:

```bash
# Setup buildx (one-time)
docker buildx create --name multiarch --use

# Build for multiple platforms
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t ghcr.io/itsmaxyd/pyai-organize:latest \
  --push .
```

## Pushing to GitHub Container Registry

### 1. Authenticate with GitHub:

```bash
# Create a Personal Access Token (PAT) at:
# https://github.com/settings/tokens
# Required scopes: write:packages, read:packages

# Login to GHCR
echo $GITHUB_TOKEN | docker login ghcr.io -u itsmaxyd --password-stdin
```

### 2. Build and push:

```bash
# Tag the image
docker tag pyai-organize ghcr.io/itsmaxyd/pyai-organize:latest
docker tag pyai-organize ghcr.io/itsmaxyd/pyai-organize:v1.0.0

# Push to registry
docker push ghcr.io/itsmaxyd/pyai-organize:latest
docker push ghcr.io/itsmaxyd/pyai-organize:v1.0.0
```

### 3. Make package public (optional):

1. Go to https://github.com/users/itsmaxyd/packages/container/pyai-organize
2. Click "Package settings"
3. Scroll to "Danger Zone"
4. Click "Change visibility" → "Public"

## Volume Mapping

The container uses 4 main volumes:

| Container Path | Purpose                  | Recommended Host Mount          |
| -------------- | ------------------------ | ------------------------------- |
| `/app`         | Application code         | (Built into image)              |
| `/data`        | Database & logs          | `./data`                        |
| `/config`      | Alternative config path  | (Optional)                      |
| `/videos`      | Source videos            | `/path/to/your/videos` (ro)     |
| `/organized`   | Organized output         | `/path/to/organized`            |

**Important:** Mount source videos as read-only (`:ro`) for safety during testing.

## Environment Variables

| Variable            | Required | Description                    |
| ------------------- | -------- | ------------------------------ |
| `OPENAI_API_KEY`    | Yes*     | OpenAI API key                 |
| `ANTHROPIC_API_KEY` | Yes*     | Anthropic API key              |
| `TMDB_API_KEY`      | No       | TMDB API key (for enrichment)  |
| `OMDB_API_KEY`      | No       | OMDB API key (for enrichment)  |
| `DATABASE_PATH`     | No       | Database location (default: `/data/video_organizer.db`) |
| `LOG_LEVEL`         | No       | Logging level (default: INFO)  |

*Either OPENAI_API_KEY or ANTHROPIC_API_KEY is required

## Docker Compose Examples

### Full workflow with custom paths:

```yaml
version: '3.8'

services:
  pyai-organize:
    image: ghcr.io/itsmaxyd/pyai-organize:latest
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY}
    volumes:
      - ./config.yaml:/app/config.yaml:ro
      - ./data:/data
      - /media/videos:/videos:ro
      - /media/organized:/organized
    command: full
```

Run with: `docker-compose up`

### Interactive mode:

```yaml
services:
  pyai-organize:
    image: ghcr.io/itsmaxyd/pyai-organize:latest
    stdin_open: true
    tty: true
    # ... volumes and environment ...
```

Run with: `docker-compose run --rm pyai-organize /bin/bash`

## Automated Workflows

### GitHub Actions for Auto-Build:

Create `.github/workflows/docker-publish.yml`:

```yaml
name: Docker Build and Push

on:
  push:
    branches: [ main ]
    tags: [ 'v*' ]
  pull_request:
    branches: [ main ]

env:
  REGISTRY: ghcr.io
  IMAGE_NAME: ${{ github.repository }}

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v3

      - name: Log in to GitHub Container Registry
        uses: docker/login-action@v3
        with:
          registry: ${{ env.REGISTRY }}
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Extract metadata
        id: meta
        uses: docker/metadata-action@v5
        with:
          images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}

      - name: Build and push
        uses: docker/build-push-action@v5
        with:
          context: .
          platforms: linux/amd64,linux/arm64
          push: ${{ github.event_name != 'pull_request' }}
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
```

## Scheduled Processing (Cron)

### Using Docker with cron:

```bash
# Add to crontab
0 2 * * * docker run --rm -v /path/to/config:/app/config.yaml -v /path/to/data:/data -v /videos:/videos:ro -v /organized:/organized -e OPENAI_API_KEY=$OPENAI_API_KEY ghcr.io/itsmaxyd/pyai-organize:latest full >> /var/log/pyai-organize.log 2>&1
```

### Using Docker Compose with cron:

```bash
# Add to crontab
0 2 * * * cd /path/to/pyai-organize && docker-compose run --rm pyai-organize full >> /var/log/pyai-organize.log 2>&1
```

## Troubleshooting

### Permission Issues:

```bash
# Fix data directory permissions
sudo chown -R 1000:1000 ./data

# Or run with your user ID
docker run --user $(id -u):$(id -g) ...
```

### View logs:

```bash
# Docker compose
docker-compose logs -f

# Docker run (if running in background)
docker logs -f pyai-organize

# Application logs inside container
docker run --rm -v ./data:/data ghcr.io/itsmaxyd/pyai-organize:latest cat /data/organizer.log
```

### Interactive debugging:

```bash
# Enter container shell
docker run --rm -it \
  -v $(pwd)/config.yaml:/app/config.yaml \
  -v $(pwd)/data:/data \
  ghcr.io/itsmaxyd/pyai-organize:latest /bin/bash

# Or with docker-compose
docker-compose run --rm --entrypoint /bin/bash pyai-organize
```

### Update to latest version:

```bash
# Pull latest image
docker pull ghcr.io/itsmaxyd/pyai-organize:latest

# Restart with docker-compose
docker-compose down
docker-compose up -d
```

## Advanced Usage

### Custom network for multiple services:

```yaml
version: '3.8'

networks:
  media-network:
    driver: bridge

services:
  pyai-organize:
    image: ghcr.io/itsmaxyd/pyai-organize:latest
    networks:
      - media-network
    # ... rest of config ...
```

### Resource limits:

```yaml
services:
  pyai-organize:
    deploy:
      resources:
        limits:
          cpus: '4'
          memory: 8G
        reservations:
          cpus: '2'
          memory: 4G
```

## Security Best Practices

1. **Never commit API keys** - Use environment variables or .env files
2. **Use read-only mounts** for source videos during testing: `:ro`
3. **Run as non-root** - Container already configured with user `organizer`
4. **Keep images updated** - Regularly pull latest version
5. **Scan for vulnerabilities** - `docker scan ghcr.io/itsmaxyd/pyai-organize:latest`

## Performance Tips

1. **Use Docker volumes** instead of bind mounts for database:
   ```yaml
   volumes:
     - db-data:/data
   
   volumes:
     db-data:
   ```

2. **Increase concurrent workers** in config.yaml for faster processing
3. **Use local SSD** for database and temp files
4. **Allocate sufficient memory** (4GB+ recommended for large collections)

## Example Complete Setup

```bash
# 1. Clone repository
git clone https://github.com/itsmaxyd/pyAI-organize.git
cd pyAI-organize

# 2. Create environment file
cat > .env << EOF
OPENAI_API_KEY=sk-your-actual-key-here
TMDB_API_KEY=your-tmdb-key-here
EOF

# 3. Copy and edit config
cp config.yaml.example config.yaml
nano config.yaml  # Edit as needed

# 4. Create data directory
mkdir -p data

# 5. Edit docker-compose.yml with your paths
nano docker-compose.yml

# 6. Run full workflow
docker-compose run --rm pyai-organize full

# 7. Organize files (dry-run first)
docker-compose run --rm pyai-organize organize

# 8. Execute when satisfied
docker-compose run --rm pyai-organize organize --execute
```

Enjoy organizing with Docker! 🐳

