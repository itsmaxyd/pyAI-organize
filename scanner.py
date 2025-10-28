"""File scanner for recursive discovery and indexing."""

import asyncio
from pathlib import Path
from typing import List, Set, Callable, Optional
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from tqdm import tqdm
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeRemainingColumn

from database import Database
from utils import calculate_file_hash, calculate_quick_hash
from config import Config

console = Console()


class FileScanner:
    """Scans directories for video files and indexes them."""
    
    def __init__(self, config: Config, db: Database):
        """Initialize scanner."""
        self.config = config
        self.db = db
        self.video_extensions = set(ext.lower() for ext in config.video_extensions)
    
    def discover_files(self, directories: List[str]) -> List[Path]:
        """
        Recursively discover all video files in given directories.
        
        Args:
            directories: List of directory paths to scan
        
        Returns:
            List of Path objects for video files
        """
        video_files = []
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeRemainingColumn(),
            console=console
        ) as progress:
            
            for directory in directories:
                dir_path = Path(directory)
                
                if not dir_path.exists():
                    console.print(f"[yellow]Warning: Directory not found: {directory}[/yellow]")
                    continue
                
                console.print(f"[cyan]Scanning: {directory}[/cyan]")
                task = progress.add_task(f"Discovering files...", total=None)
                
                try:
                    for file_path in dir_path.rglob("*"):
                        # Skip hidden files if configured
                        if self.config.processing.skip_hidden_files and file_path.name.startswith('.'):
                            continue
                        
                        # Check if it's a video file
                        if file_path.is_file() and file_path.suffix.lower() in self.video_extensions:
                            video_files.append(file_path)
                            progress.update(task, advance=1)
                
                except PermissionError as e:
                    console.print(f"[red]Permission denied: {e}[/red]")
                
                progress.remove_task(task)
        
        console.print(f"[green]Found {len(video_files)} video files[/green]")
        return video_files
    
    def index_files(self, files: List[Path]) -> int:
        """
        Index discovered files into database.
        
        Args:
            files: List of file paths to index
        
        Returns:
            Number of files indexed
        """
        indexed_count = 0
        
        console.print("\n[cyan]Indexing files...[/cyan]")
        
        with tqdm(total=len(files), desc="Indexing", unit="file") as pbar:
            for file_path in files:
                try:
                    stat = file_path.stat()
                    modified_at = datetime.fromtimestamp(stat.st_mtime)
                    
                    file_id = self.db.add_file(
                        str(file_path),
                        stat.st_size,
                        modified_at
                    )
                    
                    if file_id:
                        indexed_count += 1
                    
                except Exception as e:
                    console.print(f"[red]Error indexing {file_path}: {e}[/red]")
                
                pbar.update(1)
        
        console.print(f"[green]Indexed {indexed_count} files[/green]")
        return indexed_count
    
    def calculate_hashes(self, max_workers: Optional[int] = None) -> int:
        """
        Calculate hashes for all pending files.
        
        Args:
            max_workers: Number of parallel workers
        
        Returns:
            Number of files hashed
        """
        if max_workers is None:
            max_workers = self.config.processing.max_concurrent_hash
        
        pending_files = self.db.get_pending_files()
        
        if not pending_files:
            console.print("[yellow]No pending files to hash[/yellow]")
            return 0
        
        console.print(f"\n[cyan]Calculating hashes for {len(pending_files)} files...[/cyan]")
        hashed_count = 0
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            with tqdm(total=len(pending_files), desc="Hashing", unit="file") as pbar:
                futures = []
                
                for file_info in pending_files:
                    future = executor.submit(
                        self._hash_file,
                        file_info['id'],
                        Path(file_info['file_path'])
                    )
                    futures.append(future)
                
                for future in futures:
                    try:
                        if future.result():
                            hashed_count += 1
                    except Exception as e:
                        console.print(f"[red]Hashing error: {e}[/red]")
                    
                    pbar.update(1)
        
        console.print(f"[green]Hashed {hashed_count} files[/green]")
        return hashed_count
    
    def _hash_file(self, file_id: int, file_path: Path) -> bool:
        """
        Calculate hash for a single file.
        
        Args:
            file_id: Database file ID
            file_path: Path to file
        
        Returns:
            True if successful
        """
        try:
            # Calculate quick hash first (fast)
            quick_hash = calculate_quick_hash(file_path)
            
            # For files under 100MB, also calculate full hash
            file_size = file_path.stat().st_size
            full_hash = None
            
            if file_size < 100 * 1024 * 1024:  # 100MB
                full_hash = calculate_file_hash(file_path, 'sha256')
            
            self.db.update_file_hash(file_id, quick_hash, full_hash)
            return True
            
        except Exception as e:
            self.db.update_file_status(file_id, 'error', str(e))
            return False
    
    def scan_and_index(self) -> dict:
        """
        Complete scan and index operation.
        
        Returns:
            Dictionary with statistics
        """
        console.print("[bold cyan]Starting file discovery and indexing...[/bold cyan]\n")
        
        # Discover files
        files = self.discover_files(self.config.source_directories)
        
        if not files:
            console.print("[yellow]No files found to process[/yellow]")
            return {'discovered': 0, 'indexed': 0, 'hashed': 0}
        
        # Index files
        indexed = self.index_files(files)
        
        # Calculate hashes
        hashed = self.calculate_hashes()
        
        return {
            'discovered': len(files),
            'indexed': indexed,
            'hashed': hashed
        }

