# How to Push to GitHub

This guide will help you push the pyAI-Organize project to your GitHub repository.

## Prerequisites

1. GitHub account: https://github.com/itsmaxyd
2. Git installed on your system
3. GitHub Personal Access Token (for authentication)

## Step 1: Initialize Git Repository

```bash
cd /home/max/scripts/Tdarr/json-files/pyAI-Organize

# Initialize git repository
git init

# Add all files
git add .

# Create initial commit
git commit -m "Initial commit: AI-powered video file organizer with Docker support"
```

## Step 2: Connect to GitHub Repository

The repository already exists at: https://github.com/itsmaxyd/pyAI-organize

```bash
# Add remote repository
git remote add origin https://github.com/itsmaxyd/pyAI-organize.git

# Verify remote
git remote -v
```

## Step 3: Push to GitHub

### Option A: Using HTTPS with Personal Access Token

```bash
# Push to main branch
git branch -M main
git push -u origin main
```

When prompted for credentials:
- Username: `itsmaxyd`
- Password: Your Personal Access Token (not your GitHub password)

**Create a Personal Access Token:**
1. Go to https://github.com/settings/tokens
2. Click "Generate new token" → "Generate new token (classic)"
3. Name: "pyAI-Organize"
4. Select scopes:
   - ✅ `repo` (Full control of private repositories)
   - ✅ `write:packages` (Upload packages to GitHub Package Registry)
   - ✅ `read:packages` (Download packages from GitHub Package Registry)
5. Click "Generate token"
6. Copy the token immediately (you won't see it again!)

### Option B: Using SSH (If you have SSH keys set up)

```bash
# Change remote to SSH
git remote set-url origin git@github.com:itsmaxyd/pyAI-organize.git

# Push
git branch -M main
git push -u origin main
```

## Step 4: Build and Push Docker Image

### Enable GitHub Container Registry

The Docker image will be pushed to GitHub Container Registry (GHCR).

1. **Authenticate with GHCR:**

```bash
# Set your GitHub token as environment variable
export GITHUB_TOKEN=your_personal_access_token_here

# Login to GitHub Container Registry
echo $GITHUB_TOKEN | docker login ghcr.io -u itsmaxyd --password-stdin
```

2. **Build the Docker image:**

```bash
cd /home/max/scripts/Tdarr/json-files/pyAI-Organize

# Build for your current architecture
docker build -t ghcr.io/itsmaxyd/pyai-organize:latest .

# Or build for multiple architectures (requires buildx)
docker buildx create --name multiarch --use
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t ghcr.io/itsmaxyd/pyai-organize:latest \
  --push .
```

3. **Push to GHCR:**

```bash
# Push latest tag
docker push ghcr.io/itsmaxyd/pyai-organize:latest

# Optionally tag with version
docker tag ghcr.io/itsmaxyd/pyai-organize:latest ghcr.io/itsmaxyd/pyai-organize:v1.0.0
docker push ghcr.io/itsmaxyd/pyai-organize:v1.0.0
```

## Step 5: Make Package Public (Optional)

By default, packages are private. To make it public:

1. Go to: https://github.com/users/itsmaxyd/packages/container/pyai-organize
2. Click "Package settings" (on the right side)
3. Scroll to "Danger Zone"
4. Click "Change visibility"
5. Select "Public"
6. Confirm

## Step 6: Enable GitHub Actions (Automatic Builds)

The repository includes a GitHub Actions workflow that automatically builds and pushes Docker images when you push code.

1. **Ensure Actions are enabled:**
   - Go to https://github.com/itsmaxyd/pyAI-organize/settings/actions
   - Enable "Allow all actions and reusable workflows"

2. **Verify workflow permissions:**
   - Go to https://github.com/itsmaxyd/pyAI-organize/settings/actions
   - Under "Workflow permissions", select "Read and write permissions"
   - Check "Allow GitHub Actions to create and approve pull requests"
   - Click "Save"

3. **Push code to trigger build:**

```bash
# Make a change or push
git push origin main
```

4. **Monitor the build:**
   - Go to https://github.com/itsmaxyd/pyAI-organize/actions
   - Watch the "Docker Build and Push" workflow

## Step 7: Update Repository Settings

1. **Add description:**
   - Go to https://github.com/itsmaxyd/pyAI-organize
   - Click the gear icon ⚙️ next to "About"
   - Description: "AI-powered video file organizer using LLM for intelligent classification and organization"
   - Website: (optional)
   - Topics: `ai`, `video`, `organization`, `llm`, `docker`, `python`, `openai`, `file-management`
   - Save

2. **Add README badges:**

Add to the top of README.md:

```markdown
# Video File Organizer with AI

[![Docker](https://img.shields.io/badge/docker-ghcr.io-blue)](https://github.com/itsmaxyd/pyAI-organize/pkgs/container/pyai-organize)
[![License](https://img.shields.io/github/license/itsmaxyd/pyAI-organize)](LICENSE)
[![Stars](https://img.shields.io/github/stars/itsmaxyd/pyAI-organize)](https://github.com/itsmaxyd/pyAI-organize/stargazers)
```

## Complete Workflow Script

Here's a complete script to do everything:

```bash
#!/bin/bash

# Navigate to project
cd /home/max/scripts/Tdarr/json-files/pyAI-Organize

# Initialize git
git init
git add .
git commit -m "Initial commit: AI-powered video file organizer with Docker support"

# Add remote and push
git branch -M main
git remote add origin https://github.com/itsmaxyd/pyAI-organize.git
git push -u origin main

# Build and push Docker image
export GITHUB_TOKEN="your_token_here"
echo $GITHUB_TOKEN | docker login ghcr.io -u itsmaxyd --password-stdin

docker build -t ghcr.io/itsmaxyd/pyai-organize:latest .
docker tag ghcr.io/itsmaxyd/pyai-organize:latest ghcr.io/itsmaxyd/pyai-organize:v1.0.0

docker push ghcr.io/itsmaxyd/pyai-organize:latest
docker push ghcr.io/itsmaxyd/pyai-organize:v1.0.0

echo "✅ Successfully pushed to GitHub!"
echo "Repository: https://github.com/itsmaxyd/pyAI-organize"
echo "Container: ghcr.io/itsmaxyd/pyai-organize:latest"
```

## Troubleshooting

### Authentication Failed

```bash
# Clear credential cache
git credential-cache exit

# Or use token directly in URL (temporary)
git remote set-url origin https://YOUR_TOKEN@github.com/itsmaxyd/pyAI-organize.git
git push
# Then remove token from URL:
git remote set-url origin https://github.com/itsmaxyd/pyAI-organize.git
```

### Docker Login Failed

```bash
# Verify token has correct permissions
# Logout and login again
docker logout ghcr.io
echo $GITHUB_TOKEN | docker login ghcr.io -u itsmaxyd --password-stdin
```

### Push Rejected (Non-Fast-Forward)

If the repository already has commits:

```bash
# Pull first
git pull origin main --allow-unrelated-histories

# Resolve any conflicts
git add .
git commit -m "Merge remote changes"

# Push
git push origin main
```

### Large Files Warning

If you get warnings about large files:

```bash
# Check file sizes
du -sh * | sort -h

# Remove large files from tracking
git rm --cached large_file.db

# Add to .gitignore
echo "*.db" >> .gitignore
git add .gitignore
git commit -m "Ignore database files"
```

## Next Steps

1. ✅ Code is on GitHub
2. ✅ Docker image is on GHCR
3. ✅ GitHub Actions is building automatically
4. 📝 Update README with badges
5. 🌟 Share your project!

## Resources

- [GitHub Documentation](https://docs.github.com)
- [GitHub Container Registry](https://docs.github.com/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
- [Docker Documentation](https://docs.docker.com)
- [GitHub Actions](https://docs.github.com/actions)

