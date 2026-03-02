"""Utility functions for file hashing and filename parsing."""

import re
import hashlib
from pathlib import Path
from typing import Dict, Optional, List, Final

import xxhash

# --- Constants & Patterns ---

# Common video quality markers
QUALITY_PATTERNS: Final[Dict[str, List[str]]] = {
    '4320p': ['8k', '4320p'],
    '2160p': ['4k', '2160p', 'uhd'],
    '1080p': ['1080p', 'fhd', 'fullhd'],
    '720p': ['720p', 'hd'],
    '480p': ['480p', 'sd'],
    '360p': ['360p'],
}

# Regex Patterns
RELEASE_GROUP_PATTERN: Final[re.Pattern] = re.compile(r'\[([^\]]+)\]|(?:-([A-Z0-9]+))$', re.IGNORECASE)
YEAR_PATTERN: Final[re.Pattern] = re.compile(r'\b(19|20)\d{2}\b')
SEASON_EPISODE_PATTERNS: Final[List[re.Pattern]] = [
    re.compile(r'[Ss](\d{1,2})[Ee](\d{1,2})'),  # S01E01
    re.compile(r'(\d{1,2})x(\d{1,2})'),  # 1x01
    re.compile(r'[Ss]eason\s*(\d{1,2}).*?[Ee]pisode\s*(\d{1,2})', re.IGNORECASE),  # Season 1 Episode 1
]
CLEANUP_PATTERN: Final[re.Pattern] = re.compile(r'[\._\-\[\]\(\)]')
WHITESPACE_PATTERN: Final[re.Pattern] = re.compile(r'\s+')
INVALID_FILENAME_CHARS: Final[str] = r'[<>:"/\\|?*]'


def calculate_file_hash(file_path: Path, algorithm: str = 'xxhash') -> str:
    """
    Calculate file hash using specified algorithm.
    
    Args:
        file_path: Path to file
        algorithm: 'xxhash' (fast) or 'sha256' (cryptographic)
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
    
    return hasher.hexdigest()


def calculate_quick_hash(file_path: Path, sample_size: int = 1024 * 1024) -> str:
    """
    Calculate a quick hash based on first and last MB of file.
    Useful for quick duplicate detection of large video files.
    """
    hasher = xxhash.xxh64()
    file_size = file_path.stat().st_size
    
    with open(file_path, 'rb') as f:
        # Hash first chunk
        hasher.update(f.read(min(sample_size, file_size)))
        
        # Hash last chunk if file is large enough
        if file_size > sample_size * 2:
            f.seek(-sample_size, 2)
            hasher.update(f.read(sample_size))
    
    return hasher.hexdigest()


def parse_filename(filename: str) -> Dict[str, Optional[str]]:
    """
    Parse video filename to extract metadata.
    
    Args:
        filename: Filename (without path)
    
    Returns:
        Dictionary with keys: title, year, season, episode, quality, release_group
    """
    # Remove extension
    name_stem = Path(filename).stem
    
    result: Dict[str, Optional[str]] = {
        'title': None,
        'year': None,
        'season': None,
        'episode': None,
        'quality': None,
        'release_group': None,
    }
    
    # Extract year
    if year_match := YEAR_PATTERN.search(name_stem):
        result['year'] = year_match.group(0)
    
    # Extract season/episode
    for pattern in SEASON_EPISODE_PATTERNS:
        if match := pattern.search(name_stem):
            result['season'] = match.group(1).zfill(2)
            result['episode'] = match.group(2).zfill(2)
            break
    
    # Extract quality
    name_lower = name_stem.lower()
    for quality, patterns in QUALITY_PATTERNS.items():
        if any(p in name_lower for p in patterns):
            result['quality'] = quality
            break
    
    # Extract release group
    if release_match := RELEASE_GROUP_PATTERN.search(name_stem):
        result['release_group'] = release_match.group(1) or release_match.group(2)
    
    # Extract and clean title
    title = name_stem
    
    # Remove metadata patterns
    all_metadata_patterns = [YEAR_PATTERN, RELEASE_GROUP_PATTERN] + SEASON_EPISODE_PATTERNS
    for pattern in all_metadata_patterns:
        title = pattern.sub('', title)
    
    # Remove quality markers
    for quality_list in QUALITY_PATTERNS.values():
        for q_marker in quality_list:
            title = re.sub(rf'\b{re.escape(q_marker)}\b', '', title, flags=re.IGNORECASE)
    
    # Clean up formatting characters
    title = CLEANUP_PATTERN.sub(' ', title)
    title = WHITESPACE_PATTERN.sub(' ', title).strip()
    
    result['title'] = title if title else name_stem
    
    return result


def format_size(bytes_size: int) -> str:
    """Format byte size to human-readable string (B, KB, MB, GB, TB)."""
    # Using float for calculations
    size = float(bytes_size)
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} PB"


def format_duration(seconds: float) -> str:
    """Format duration in seconds to HH:MM:SS or MM:SS."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def sanitize_filename(filename: str) -> str:
    """Replace invalid file system characters and enforce length limits."""
    # Replace invalid chars with underscore
    sanitized = re.sub(INVALID_FILENAME_CHARS, '_', filename)
    
    # Trim leading/trailing whitespace and dots
    sanitized = sanitized.strip('. ')
    
    # Limit length (standard 255 chars)
    if len(sanitized) > 255:
        p = Path(sanitized)
        stem, ext = p.stem, p.suffix
        sanitized = stem[:255 - len(ext)] + ext
    
    return sanitized

