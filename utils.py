"""Utility functions for file hashing and filename parsing."""

import re
import hashlib
import xxhash
from pathlib import Path
from typing import Dict, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor


# Common video quality markers
QUALITY_PATTERNS = {
    '4320p': ['8k', '4320p'],
    '2160p': ['4k', '2160p', 'uhd'],
    '1080p': ['1080p', 'fhd', 'fullhd'],
    '720p': ['720p', 'hd'],
    '480p': ['480p', 'sd'],
    '360p': ['360p'],
}

# Release group patterns
RELEASE_GROUP_PATTERN = re.compile(r'\[([^\]]+)\]|(?:-([A-Z0-9]+))$', re.IGNORECASE)

# Year pattern
YEAR_PATTERN = re.compile(r'\b(19|20)\d{2}\b')

# Season/Episode patterns
SEASON_EPISODE_PATTERNS = [
    re.compile(r'[Ss](\d{1,2})[Ee](\d{1,2})'),  # S01E01
    re.compile(r'(\d{1,2})x(\d{1,2})'),  # 1x01
    re.compile(r'[Ss]eason\s*(\d{1,2}).*?[Ee]pisode\s*(\d{1,2})', re.IGNORECASE),  # Season 1 Episode 1
]


def calculate_file_hash(file_path: Path, algorithm: str = 'xxhash') -> str:
    """
    Calculate file hash using specified algorithm.
    
    Args:
        file_path: Path to file
        algorithm: 'xxhash' (fast) or 'sha256' (cryptographic)
    
    Returns:
        Hex string of file hash
    """
    if algorithm == 'xxhash':
        hasher = xxhash.xxh64()
    elif algorithm == 'sha256':
        hasher = hashlib.sha256()
    else:
        raise ValueError(f"Unsupported algorithm: {algorithm}")
    
    with open(file_path, 'rb') as f:
        # Read in chunks for memory efficiency
        for chunk in iter(lambda: f.read(8192), b''):
            hasher.update(chunk)
    
    if algorithm == 'xxhash':
        return hasher.hexdigest()
    else:
        return hasher.hexdigest()


def calculate_quick_hash(file_path: Path, sample_size: int = 1024 * 1024) -> str:
    """
    Calculate a quick hash based on first and last MB of file.
    Useful for quick duplicate detection of large video files.
    
    Args:
        file_path: Path to file
        sample_size: Bytes to sample from start and end
    
    Returns:
        Hex string of quick hash
    """
    hasher = xxhash.xxh64()
    file_size = file_path.stat().st_size
    
    with open(file_path, 'rb') as f:
        # Hash first MB
        hasher.update(f.read(min(sample_size, file_size)))
        
        # Hash last MB if file is large enough
        if file_size > sample_size * 2:
            f.seek(-sample_size, 2)  # Seek from end
            hasher.update(f.read(sample_size))
    
    return hasher.hexdigest()


def parse_filename(filename: str) -> Dict[str, Optional[str]]:
    """
    Parse video filename to extract metadata.
    
    Args:
        filename: Filename (without path)
    
    Returns:
        Dictionary with parsed information
    """
    # Remove extension
    name_without_ext = Path(filename).stem
    
    result = {
        'title': None,
        'year': None,
        'season': None,
        'episode': None,
        'quality': None,
        'release_group': None,
    }
    
    # Extract year
    year_match = YEAR_PATTERN.search(name_without_ext)
    if year_match:
        result['year'] = year_match.group(0)
    
    # Extract season/episode
    for pattern in SEASON_EPISODE_PATTERNS:
        match = pattern.search(name_without_ext)
        if match:
            result['season'] = match.group(1).zfill(2)
            result['episode'] = match.group(2).zfill(2)
            break
    
    # Extract quality
    filename_lower = name_without_ext.lower()
    for quality, patterns in QUALITY_PATTERNS.items():
        if any(pattern in filename_lower for pattern in patterns):
            result['quality'] = quality
            break
    
    # Extract release group
    release_match = RELEASE_GROUP_PATTERN.search(name_without_ext)
    if release_match:
        result['release_group'] = release_match.group(1) or release_match.group(2)
    
    # Extract title (remove quality, year, season/episode info)
    title = name_without_ext
    
    # Remove patterns
    for pattern in [YEAR_PATTERN] + SEASON_EPISODE_PATTERNS + [RELEASE_GROUP_PATTERN]:
        title = pattern.sub('', title)
    
    # Remove quality markers
    for patterns in QUALITY_PATTERNS.values():
        for pattern in patterns:
            title = re.sub(rf'\b{re.escape(pattern)}\b', '', title, flags=re.IGNORECASE)
    
    # Clean up: remove extra dots, dashes, underscores, brackets
    title = re.sub(r'[\._\-\[\]\(\)]', ' ', title)
    title = re.sub(r'\s+', ' ', title).strip()
    
    result['title'] = title if title else name_without_ext
    
    return result


def format_size(bytes_size: int) -> str:
    """Format byte size to human-readable string."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_size < 1024.0:
            return f"{bytes_size:.2f} {unit}"
        bytes_size /= 1024.0
    return f"{bytes_size:.2f} PB"


def format_duration(seconds: float) -> str:
    """Format duration in seconds to HH:MM:SS."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes:02d}:{secs:02d}"


def sanitize_filename(filename: str) -> str:
    """Remove invalid characters from filename."""
    # Replace invalid characters with underscore
    invalid_chars = r'[<>:"/\\|?*]'
    sanitized = re.sub(invalid_chars, '_', filename)
    
    # Remove leading/trailing spaces and dots
    sanitized = sanitized.strip('. ')
    
    # Limit length
    max_length = 255
    if len(sanitized) > max_length:
        name, ext = Path(sanitized).stem, Path(sanitized).suffix
        sanitized = name[:max_length - len(ext)] + ext
    
    return sanitized

