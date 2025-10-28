# Multi-stage Dockerfile for pyAI-Organize
FROM python:3.11-slim as builder

# Install system dependencies
RUN apt-get update && apt-get install -y \
    libmediainfo-dev \
    ffmpeg \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir --user -r requirements.txt

# Final stage
FROM python:3.11-slim

# Install runtime dependencies only
RUN apt-get update && apt-get install -y \
    libmediainfo0v5 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -u 1000 organizer && \
    mkdir -p /app /data /config && \
    chown -R organizer:organizer /app /data /config

WORKDIR /app

# Copy Python dependencies from builder
COPY --from=builder /root/.local /home/organizer/.local

# Copy application files
COPY --chown=organizer:organizer *.py ./
COPY --chown=organizer:organizer config.yaml.example ./config.yaml

# Switch to non-root user
USER organizer

# Add local pip to PATH
ENV PATH=/home/organizer/.local/bin:$PATH

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV DATABASE_PATH=/data/video_organizer.db
ENV LOG_LEVEL=INFO

# Volumes for data persistence
VOLUME ["/data", "/config", "/videos", "/organized"]

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import sys; sys.exit(0)"

# Entry point
ENTRYPOINT ["python", "main.py"]
CMD ["--help"]

