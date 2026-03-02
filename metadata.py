"""Video metadata extraction using pymediainfo and ffprobe."""

import asyncio
import json
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional, List, TypedDict
from concurrent.futures import ThreadPoolExecutor
from tqdm import tqdm
from rich.console import Console

from database import Database
from utils import parse_filename
from config import Config

console = Console()


class VideoMetadata(TypedDict, total=False):
    """Structured video metadata fields."""
    width: Optional[int]
    height: Optional[int]
    resolution: Optional[str]
    codec_video: Optional[str]
    bitrate: Optional[int]
    framerate: Optional[float]
    duration: Optional[float]
    codec_audio: Optional[str]
    audio_channels: Optional[int]
    file_creation_date: Optional[str]


class MetadataExtractor:
    """Extracts metadata from video files."""
    
    def __init__(self, config: Config, db: Database):
        """Initialize metadata extractor."""
        self.config = config
        self.db = db
        self.use_pymediainfo = self._check_pymediainfo()
        self.use_ffprobe = self._check_ffprobe()
        
        if not self.use_pymediainfo and not self.use_ffprobe:
            console.print("[red]Warning: Neither pymediainfo nor ffprobe available![/red]")
    
    def _check_pymediainfo(self) -> bool:
        """Check if pymediainfo is available."""
        try:
            from pymediainfo import MediaInfo
            return True
        except ImportError:
            return False
    
    def _check_ffprobe(self) -> bool:
        """Check if ffprobe is available."""
        try:
            result = subprocess.run(
                ['ffprobe', '-version'],
                capture_output=True,
                timeout=5
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False
    
    def extract_with_pymediainfo(self, file_path: Path) -> VideoMetadata:
        """Extract metadata using pymediainfo."""
        try:
            from pymediainfo import MediaInfo
            
            media_info = MediaInfo.parse(str(file_path))
            metadata: VideoMetadata = {}
            
            # Video track
            for track in media_info.tracks:
                if track.track_type == "Video":
                    metadata['width'] = track.width
                    metadata['height'] = track.height
                    metadata['resolution'] = f"{track.width}x{track.height}" if track.width and track.height else None
                    metadata['codec_video'] = track.codec_id or track.format
                    metadata['bitrate'] = int(track.bit_rate) if track.bit_rate else None
                    metadata['framerate'] = float(track.frame_rate) if track.frame_rate else None
                    metadata['duration'] = track.duration / 1000.0 if track.duration else None  # Convert to seconds
                    
                elif track.track_type == "Audio":
                    if 'codec_audio' not in metadata:  # Use first audio track
                        metadata['codec_audio'] = track.codec_id or track.format
                        metadata['audio_channels'] = track.channel_s
                
                elif track.track_type == "General":
                    if track.file_creation_date:
                        metadata['file_creation_date'] = track.file_creation_date
            
            return metadata
            
        except Exception as e:
            console.print(f"[red]pymediainfo error for {file_path.name}: {e}[/red]")
            return {}
    
    def extract_with_ffprobe(self, file_path: Path) -> VideoMetadata:
        """Extract metadata using ffprobe."""
        try:
            cmd = [
                'ffprobe', '-v', 'quiet', '-print_format', 'json',
                '-show_format', '-show_streams', str(file_path)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if result.returncode != 0:
                return {}
            
            data = json.loads(result.stdout)
            metadata: VideoMetadata = {}
            
            # Extract from format
            if 'format' in data:
                fmt = data['format']
                metadata['duration'] = float(fmt.get('duration', 0))
                metadata['bitrate'] = int(fmt.get('bit_rate', 0))
                
                if 'tags' in fmt:
                    if creation_time := fmt['tags'].get('creation_time'):
                        metadata['file_creation_date'] = creation_time
            
            # Extract from streams
            if 'streams' in data:
                for stream in data['streams']:
                    if stream['codec_type'] == 'video':
                        w, h = stream.get('width'), stream.get('height')
                        metadata['width'] = w
                        metadata['height'] = h
                        metadata['resolution'] = f"{w}x{h}" if w and h else None
                        metadata['codec_video'] = stream.get('codec_name')
                        
                        # Frame rate
                        if 'r_frame_rate' in stream:
                            try:
                                num, den = stream['r_frame_rate'].split('/')
                                if float(den) != 0:
                                    metadata['framerate'] = float(num) / float(den)
                            except (ValueError, ZeroDivisionError):
                                pass
                    
                    elif stream['codec_type'] == 'audio':
                        if 'codec_audio' not in metadata:  # Use first audio track
                            metadata['codec_audio'] = stream.get('codec_name')
                            metadata['audio_channels'] = stream.get('channels')
            
            return metadata
            
        except subprocess.TimeoutExpired:
            console.print(f"[red]ffprobe timeout for {file_path.name}[/red]")
            return {}
        except Exception as e:
            console.print(f"[red]ffprobe error for {file_path.name}: {e}[/red]")
            return {}
    
    def extract_metadata(self, file_path: Path) -> VideoMetadata:
        """Extract metadata using available tool with priority for pymediainfo."""
        if self.use_pymediainfo:
            if metadata := self.extract_with_pymediainfo(file_path):
                return metadata
        
        if self.use_ffprobe:
            return self.extract_with_ffprobe(file_path)
        
        return {}
    
    def process_file(self, file_info: Dict[str, Any]) -> bool:
        """Process a single file: extract metadata and parse filename."""
        file_path = Path(file_info['file_path'])
        file_id = file_info['id']
        
        try:
            # 1. Extract Metadata
            metadata = self.extract_metadata(file_path)
            if metadata:
                self.db.add_metadata(file_id, metadata)
            
            # 2. Parse Filename
            parsed = parse_filename(file_path.name)
            self.db.add_parsed_info(file_id, parsed)
            
            # 3. Update Status
            self.db.update_file_status(file_id, 'metadata_extracted')
            return True
            
        except Exception as e:
            self.db.update_file_status(file_id, 'error', f"Metadata extraction failed: {e}")
            return False
    
    async def process_files_async(self, max_workers: Optional[int] = None) -> int:
        """Process all pending files asynchronously."""
        if max_workers is None:
            max_workers = self.config.processing.max_concurrent_metadata
        
        # Get files that need metadata extraction (status 'pending' or 'hashed', but no metadata record)
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM files 
                WHERE status IN ('pending', 'hashed') 
                AND id NOT IN (SELECT file_id FROM metadata)
            """)
            pending_files = [dict(row) for row in cursor.fetchall()]
        
        if not pending_files:
            console.print("[yellow]No files pending metadata extraction[/yellow]")
            return 0
        
        console.print(f"\n[cyan]Extracting metadata from {len(pending_files)} files...[/cyan]")
        processed_count = 0
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            with tqdm(total=len(pending_files), desc="Extracting metadata", unit="file") as pbar:
                futures = [executor.submit(self.process_file, file_info) for file_info in pending_files]
                
                for future in futures:
                    try:
                        if future.result():
                            processed_count += 1
                    except Exception as e:
                        console.print(f"[red]Processing error: {e}[/red]")
                    pbar.update(1)
        
        console.print(f"[green]Processed {processed_count} files[/green]")
        return processed_count
    
    def process_files(self, max_workers: Optional[int] = None) -> int:
        """Synchronous wrapper for process_files_async."""
        return asyncio.run(self.process_files_async(max_workers))

