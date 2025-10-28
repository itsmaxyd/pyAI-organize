"""File organization and moving logic with dry-run support."""

import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional
from rich.console import Console
from rich.table import Table
from rich.prompt import Confirm

from database import Database
from config import Config
from utils import sanitize_filename, format_size

console = Console()


class FileOrganizer:
    """Organizes files based on classification."""
    
    def __init__(self, config: Config, db: Database):
        """Initialize organizer."""
        self.config = config
        self.db = db
    
    def generate_destination_path(self, file_info: Dict[str, Any], 
                                   classification: Dict[str, Any]) -> Optional[Path]:
        """
        Generate destination path based on classification and template.
        
        Args:
            file_info: File information
            classification: Classification data
        
        Returns:
            Destination Path or None
        """
        category = classification.get('category', 'Other')
        title = classification.get('title', 'Unknown')
        year = classification.get('year')
        season = classification.get('season')
        episode = classification.get('episode')
        series_name = classification.get('series_name')
        
        # Get file extension
        file_path = Path(file_info['file_path'])
        ext = file_path.suffix
        
        # Determine quality from metadata or parsed info
        quality = file_info.get('parsed_quality') or file_info.get('resolution', 'unknown')
        
        # Choose template
        if season and episode:
            # TV Show
            template = self.config.organization_template
            
            try:
                # Format path
                formatted = template.format(
                    category=sanitize_filename(category),
                    title=sanitize_filename(series_name or title),
                    season=f"Season {season}",
                    year=year or '',
                    quality=quality,
                    ext=ext.lstrip('.')
                )
                
                # Also format filename
                filename = f"S{season}E{episode} - {sanitize_filename(title)}{ext}"
                
            except KeyError as e:
                console.print(f"[red]Template error: missing key {e}[/red]")
                return None
        else:
            # Movie or other
            template = self.config.movie_template
            
            try:
                formatted = template.format(
                    category=sanitize_filename(category),
                    title=sanitize_filename(title),
                    year=year or 'Unknown',
                    quality=quality,
                    ext=ext.lstrip('.')
                )
                filename = Path(formatted).name
                
            except KeyError as e:
                console.print(f"[red]Template error: missing key {e}[/red]")
                return None
        
        # Build full destination path
        dest_dir = Path(self.config.output_directory) / Path(formatted).parent
        dest_path = dest_dir / filename
        
        return dest_path
    
    def create_organization_plan(self) -> List[Dict[str, Any]]:
        """
        Create organization plan for all classified files.
        
        Returns:
            List of planned moves
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Get classified files with classification data
            cursor.execute("""
                SELECT f.id, f.file_path, f.file_name, f.file_size,
                       c.category, c.title, c.year, c.season, c.episode, 
                       c.series_name, c.confidence,
                       p.parsed_quality,
                       m.resolution
                FROM files f
                JOIN classifications c ON f.id = c.file_id
                LEFT JOIN parsed_info p ON f.id = p.file_id
                LEFT JOIN metadata m ON f.id = m.file_id
                WHERE f.status = 'classified'
                AND f.id NOT IN (SELECT file_id FROM organization_plan WHERE status = 'executed')
            """)
            
            files = [dict(row) for row in cursor.fetchall()]
        
        plan = []
        
        for file_info in files:
            classification = {
                'category': file_info['category'],
                'title': file_info['title'],
                'year': file_info['year'],
                'season': file_info['season'],
                'episode': file_info['episode'],
                'series_name': file_info['series_name'],
            }
            
            dest_path = self.generate_destination_path(file_info, classification)
            
            if dest_path:
                plan.append({
                    'file_id': file_info['id'],
                    'source': Path(file_info['file_path']),
                    'destination': dest_path,
                    'size': file_info['file_size'],
                    'category': file_info['category'],
                    'confidence': file_info['confidence']
                })
        
        return plan
    
    def save_organization_plan(self, plan: List[Dict[str, Any]]):
        """Save organization plan to database."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            for item in plan:
                cursor.execute("""
                    INSERT OR REPLACE INTO organization_plan
                    (file_id, source_path, destination_path, action, status)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    item['file_id'],
                    str(item['source']),
                    str(item['destination']),
                    'move',
                    'planned'
                ))
            
            conn.commit()
    
    def display_plan(self, plan: List[Dict[str, Any]], limit: int = 50):
        """Display organization plan."""
        if not plan:
            console.print("[yellow]No files to organize[/yellow]")
            return
        
        console.print(f"\n[bold cyan]Organization Plan ({len(plan)} files)[/bold cyan]\n")
        
        # Group by category
        by_category = {}
        for item in plan:
            cat = item['category']
            if cat not in by_category:
                by_category[cat] = []
            by_category[cat].append(item)
        
        # Display summary table
        summary_table = Table(title="Summary by Category")
        summary_table.add_column("Category", style="cyan")
        summary_table.add_column("Files", justify="right", style="green")
        summary_table.add_column("Total Size", justify="right", style="yellow")
        
        for category, items in sorted(by_category.items()):
            total_size = sum(item['size'] for item in items)
            summary_table.add_row(
                category,
                str(len(items)),
                format_size(total_size)
            )
        
        console.print(summary_table)
        
        # Display sample moves
        console.print(f"\n[bold]Sample Moves (showing first {min(limit, len(plan))}):[/bold]\n")
        
        for item in plan[:limit]:
            confidence_color = "green" if item['confidence'] > 0.8 else "yellow"
            console.print(f"[{confidence_color}]Confidence: {item['confidence']:.2f}[/{confidence_color}]")
            console.print(f"  From: [blue]{item['source']}[/blue]")
            console.print(f"  To:   [green]{item['destination']}[/green]")
            console.print()
        
        if len(plan) > limit:
            console.print(f"[dim]... and {len(plan) - limit} more files[/dim]\n")
    
    def check_disk_space(self, plan: List[Dict[str, Any]]) -> bool:
        """
        Check if destination has enough disk space.
        
        Args:
            plan: Organization plan
        
        Returns:
            True if enough space
        """
        if not self.config.safety.verify_space:
            return True
        
        total_size = sum(item['size'] for item in plan)
        dest_path = Path(self.config.output_directory)
        
        try:
            stat = shutil.disk_usage(dest_path)
            available = stat.free
            
            console.print(f"[cyan]Required space: {format_size(total_size)}[/cyan]")
            console.print(f"[cyan]Available space: {format_size(available)}[/cyan]")
            
            if total_size > available:
                console.print("[red]Not enough disk space![/red]")
                return False
            
            return True
            
        except Exception as e:
            console.print(f"[yellow]Could not verify disk space: {e}[/yellow]")
            return True
    
    def execute_plan(self, plan: List[Dict[str, Any]], dry_run: bool = None) -> Dict[str, int]:
        """
        Execute organization plan.
        
        Args:
            plan: Organization plan
            dry_run: Override config dry_run setting
        
        Returns:
            Statistics dictionary
        """
        if dry_run is None:
            dry_run = self.config.safety.dry_run
        
        if dry_run:
            console.print("\n[bold yellow]DRY RUN MODE - No files will be moved[/bold yellow]\n")
        else:
            console.print("\n[bold green]EXECUTING ORGANIZATION PLAN[/bold green]\n")
            
            if not Confirm.ask("Are you sure you want to proceed?"):
                console.print("[yellow]Operation cancelled[/yellow]")
                return {'moved': 0, 'errors': 0}
        
        # Check disk space
        if not dry_run and not self.check_disk_space(plan):
            return {'moved': 0, 'errors': 0}
        
        stats = {'moved': 0, 'errors': 0, 'skipped': 0}
        
        for item in plan:
            source = item['source']
            destination = item['destination']
            
            try:
                if not dry_run:
                    # Create destination directory
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    
                    # Handle name collisions
                    if destination.exists():
                        # Add counter suffix
                        counter = 1
                        while destination.exists():
                            stem = destination.stem
                            suffix = destination.suffix
                            new_name = f"{stem}_{counter}{suffix}"
                            destination = destination.parent / new_name
                            counter += 1
                        
                        console.print(f"[yellow]Collision detected, renamed to: {destination.name}[/yellow]")
                    
                    # Move file
                    shutil.move(str(source), str(destination))
                    
                    # Update database
                    with self.db.get_connection() as conn:
                        cursor = conn.cursor()
                        cursor.execute("""
                            UPDATE organization_plan
                            SET status = 'executed', executed_at = CURRENT_TIMESTAMP
                            WHERE file_id = ?
                        """, (item['file_id'],))
                        
                        cursor.execute("""
                            UPDATE files
                            SET file_path = ?, directory = ?, status = 'organized'
                            WHERE id = ?
                        """, (str(destination), str(destination.parent), item['file_id']))
                        
                        conn.commit()
                
                stats['moved'] += 1
                
                if dry_run:
                    console.print(f"[dim]Would move: {source.name} -> {destination}[/dim]")
                else:
                    console.print(f"[green]Moved: {source.name}[/green]")
                
            except Exception as e:
                stats['errors'] += 1
                console.print(f"[red]Error moving {source}: {e}[/red]")
                
                if not dry_run:
                    self.db.update_file_status(item['file_id'], 'error', str(e))
        
        # Display results
        console.print(f"\n[bold]Results:[/bold]")
        console.print(f"  Moved: [green]{stats['moved']}[/green]")
        console.print(f"  Errors: [red]{stats['errors']}[/red]")
        
        return stats
    
    def organize(self, dry_run: bool = None) -> Dict[str, int]:
        """
        Main organization workflow.
        
        Args:
            dry_run: Override config dry_run setting
        
        Returns:
            Statistics dictionary
        """
        console.print("\n[bold cyan]Creating organization plan...[/bold cyan]")
        
        plan = self.create_organization_plan()
        self.save_organization_plan(plan)
        
        self.display_plan(plan)
        
        if not plan:
            return {'moved': 0, 'errors': 0}
        
        return self.execute_plan(plan, dry_run)

