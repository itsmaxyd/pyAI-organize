"""Duplicate detection using multiple strategies."""

from pathlib import Path
from typing import List, Dict, Any, Set, Tuple
from collections import defaultdict
from rapidfuzz import fuzz
from rich.console import Console
from rich.table import Table

from database import Database
from config import Config

console = Console()


class DuplicateDetector:
    """Detects duplicate and similar video files."""
    
    def __init__(self, config: Config, db: Database):
        """Initialize duplicate detector."""
        self.config = config
        self.db = db
    
    def find_exact_duplicates(self) -> List[List[int]]:
        """
        Find exact duplicates by full hash.
        
        Returns:
            List of duplicate groups (each group is a list of file IDs)
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Find files with same full_hash
            cursor.execute("""
                SELECT full_hash, GROUP_CONCAT(id) as file_ids, COUNT(*) as count
                FROM files
                WHERE full_hash IS NOT NULL
                GROUP BY full_hash
                HAVING count > 1
            """)
            
            duplicate_groups = []
            for row in cursor.fetchall():
                file_ids = [int(fid) for fid in row['file_ids'].split(',')]
                duplicate_groups.append(file_ids)
            
            return duplicate_groups
    
    def find_quick_hash_duplicates(self) -> List[List[int]]:
        """
        Find potential duplicates by quick hash.
        
        Returns:
            List of duplicate groups (each group is a list of file IDs)
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Find files with same quick_hash
            cursor.execute("""
                SELECT quick_hash, GROUP_CONCAT(id) as file_ids, COUNT(*) as count
                FROM files
                WHERE quick_hash IS NOT NULL
                GROUP BY quick_hash
                HAVING count > 1
            """)
            
            duplicate_groups = []
            for row in cursor.fetchall():
                file_ids = [int(fid) for fid in row['file_ids'].split(',')]
                duplicate_groups.append(file_ids)
            
            return duplicate_groups
    
    def find_resolution_variants(self) -> List[List[int]]:
        """
        Find resolution variants (same content, different quality).
        Uses duration similarity + filename similarity.
        
        Returns:
            List of variant groups (each group is a list of file IDs)
        """
        tolerance = self.config.duplicates.duration_tolerance
        similarity_threshold = self.config.duplicates.similarity_threshold
        
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Get all files with metadata
            cursor.execute("""
                SELECT f.id, f.file_name, f.file_path, m.duration, m.resolution
                FROM files f
                JOIN metadata m ON f.id = m.file_id
                WHERE m.duration IS NOT NULL
                ORDER BY m.duration
            """)
            
            files = [dict(row) for row in cursor.fetchall()]
        
        if not files:
            return []
        
        # Group by similar duration
        duration_groups = defaultdict(list)
        
        for file_info in files:
            duration_key = round(file_info['duration'] / tolerance) * tolerance
            duration_groups[duration_key].append(file_info)
        
        # Find variants within each duration group
        variant_groups = []
        
        for group in duration_groups.values():
            if len(group) < 2:
                continue
            
            # Compare filenames within group
            for i, file1 in enumerate(group):
                variants = [file1['id']]
                
                for file2 in group[i+1:]:
                    # Check duration similarity
                    duration_diff = abs(file1['duration'] - file2['duration'])
                    if duration_diff > tolerance:
                        continue
                    
                    # Check filename similarity
                    similarity = fuzz.ratio(file1['file_name'], file2['file_name']) / 100.0
                    
                    if similarity >= similarity_threshold:
                        variants.append(file2['id'])
                
                if len(variants) > 1:
                    variant_groups.append(variants)
        
        return variant_groups
    
    def determine_best_file(self, file_ids: List[int]) -> int:
        """
        Determine the best file to keep from a duplicate group.
        
        Args:
            file_ids: List of file IDs in duplicate group
        
        Returns:
            File ID of the best file
        """
        strategy = self.config.duplicates.strategy
        
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Get file details
            placeholders = ','.join('?' * len(file_ids))
            cursor.execute(f"""
                SELECT f.id, f.file_size, f.modified_at, m.width, m.height, m.bitrate
                FROM files f
                LEFT JOIN metadata m ON f.id = m.file_id
                WHERE f.id IN ({placeholders})
            """, file_ids)
            
            files = [dict(row) for row in cursor.fetchall()]
        
        if not files:
            return file_ids[0]
        
        # Apply strategy
        if strategy == 'keep_highest_quality':
            # Sort by resolution (width * height), then bitrate, then file size
            best = max(files, key=lambda f: (
                (f['width'] or 0) * (f['height'] or 0),
                f['bitrate'] or 0,
                f['file_size'] or 0
            ))
            return best['id']
        
        elif strategy == 'keep_oldest':
            best = min(files, key=lambda f: f['modified_at'] or '')
            return best['id']
        
        elif strategy == 'keep_newest':
            best = max(files, key=lambda f: f['modified_at'] or '')
            return best['id']
        
        else:  # Default to largest file
            best = max(files, key=lambda f: f['file_size'] or 0)
            return best['id']
    
    def save_duplicate_group(self, file_ids: List[int], duplicate_type: str) -> int:
        """
        Save a duplicate group to database.
        
        Args:
            file_ids: List of file IDs
            duplicate_type: Type of duplication ('exact', 'quick_hash', 'variant')
        
        Returns:
            Group ID
        """
        # Determine best file
        best_file_id = self.determine_best_file(file_ids)
        
        # Create group hash
        group_hash = '_'.join(str(fid) for fid in sorted(file_ids))
        
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Create group
            cursor.execute(
                "INSERT INTO duplicate_groups (group_hash) VALUES (?)",
                (group_hash,)
            )
            group_id = cursor.lastrowid
            
            # Add members
            for file_id in file_ids:
                is_primary = 1 if file_id == best_file_id else 0
                cursor.execute("""
                    INSERT INTO duplicates 
                    (group_id, file_id, is_primary, duplicate_type)
                    VALUES (?, ?, ?, ?)
                """, (group_id, file_id, is_primary, duplicate_type))
            
            conn.commit()
        
        return group_id
    
    def detect_all_duplicates(self) -> Dict[str, Any]:
        """
        Run all duplicate detection strategies.
        
        Returns:
            Dictionary with statistics
        """
        console.print("\n[bold cyan]Detecting duplicates...[/bold cyan]\n")
        
        stats = {
            'exact_groups': 0,
            'exact_files': 0,
            'quick_hash_groups': 0,
            'quick_hash_files': 0,
            'variant_groups': 0,
            'variant_files': 0,
        }
        
        # Find exact duplicates
        console.print("[cyan]Finding exact duplicates (by SHA256 hash)...[/cyan]")
        exact_groups = self.find_exact_duplicates()
        
        for group in exact_groups:
            self.save_duplicate_group(group, 'exact')
            stats['exact_groups'] += 1
            stats['exact_files'] += len(group)
        
        console.print(f"[green]Found {stats['exact_groups']} exact duplicate groups ({stats['exact_files']} files)[/green]")
        
        # Find quick hash duplicates (not already in exact)
        console.print("\n[cyan]Finding quick hash duplicates...[/cyan]")
        quick_groups = self.find_quick_hash_duplicates()
        
        # Filter out groups already found as exact duplicates
        exact_file_ids = set()
        for group in exact_groups:
            exact_file_ids.update(group)
        
        for group in quick_groups:
            # Skip if already in exact duplicates
            if any(fid in exact_file_ids for fid in group):
                continue
            
            self.save_duplicate_group(group, 'quick_hash')
            stats['quick_hash_groups'] += 1
            stats['quick_hash_files'] += len(group)
        
        console.print(f"[green]Found {stats['quick_hash_groups']} quick hash duplicate groups ({stats['quick_hash_files']} files)[/green]")
        
        # Find resolution variants
        console.print("\n[cyan]Finding resolution variants...[/cyan]")
        variant_groups = self.find_resolution_variants()
        
        # Filter out groups already found
        all_duplicate_ids = exact_file_ids.copy()
        for group in quick_groups:
            all_duplicate_ids.update(group)
        
        for group in variant_groups:
            # Skip if already marked as duplicate
            if any(fid in all_duplicate_ids for fid in group):
                continue
            
            self.save_duplicate_group(group, 'variant')
            stats['variant_groups'] += 1
            stats['variant_files'] += len(group)
        
        console.print(f"[green]Found {stats['variant_groups']} variant groups ({stats['variant_files']} files)[/green]")
        
        # Display summary
        self.display_duplicate_summary(stats)
        
        return stats
    
    def display_duplicate_summary(self, stats: Dict[str, Any]):
        """Display duplicate detection summary."""
        table = Table(title="\n[bold]Duplicate Detection Summary[/bold]")
        
        table.add_column("Type", style="cyan")
        table.add_column("Groups", justify="right", style="green")
        table.add_column("Total Files", justify="right", style="yellow")
        
        table.add_row("Exact Duplicates", str(stats['exact_groups']), str(stats['exact_files']))
        table.add_row("Quick Hash Duplicates", str(stats['quick_hash_groups']), str(stats['quick_hash_files']))
        table.add_row("Resolution Variants", str(stats['variant_groups']), str(stats['variant_files']))
        
        total_groups = stats['exact_groups'] + stats['quick_hash_groups'] + stats['variant_groups']
        total_files = stats['exact_files'] + stats['quick_hash_files'] + stats['variant_files']
        
        table.add_row("[bold]Total[/bold]", f"[bold]{total_groups}[/bold]", f"[bold]{total_files}[/bold]")
        
        console.print(table)
    
    def get_duplicate_report(self) -> List[Dict[str, Any]]:
        """
        Get detailed duplicate report.
        
        Returns:
            List of duplicate groups with file details
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT 
                    dg.id as group_id,
                    d.duplicate_type,
                    GROUP_CONCAT(f.file_path) as paths,
                    GROUP_CONCAT(f.file_size) as sizes,
                    GROUP_CONCAT(d.is_primary) as primaries
                FROM duplicate_groups dg
                JOIN duplicates d ON dg.id = d.group_id
                JOIN files f ON d.file_id = f.id
                GROUP BY dg.id
            """)
            
            report = []
            for row in cursor.fetchall():
                paths = row['paths'].split(',')
                sizes = [int(s) for s in row['sizes'].split(',')]
                primaries = [int(p) for p in row['primaries'].split(',')]
                
                report.append({
                    'group_id': row['group_id'],
                    'type': row['duplicate_type'],
                    'files': [
                        {
                            'path': p,
                            'size': s,
                            'is_primary': bool(pr)
                        }
                        for p, s, pr in zip(paths, sizes, primaries)
                    ]
                })
            
            return report

