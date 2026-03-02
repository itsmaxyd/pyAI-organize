"""File organization and moving logic with dry-run support."""

import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional, TypedDict
from rich.console import Console
from rich.table import Table
from rich.prompt import Confirm

from database import Database
from config import Config
from utils import sanitize_filename, format_size

console = Console()


class OrganizedMove(TypedDict):
    """Structured move operation."""
    file_id: int
    source: Path
    destination: Path
    size: int
    category: str
    confidence: float


class FileOrganizer:
    """Organizes files based on classification results."""
    
    def __init__(self, config: Config, db: Database):
        """Initialize organizer with config and database."""
        self.config = config
        self.db = db
    
    def _build_tv_path(self, classification: Dict[str, Any], quality: str, ext: str) -> Optional[str]:
        """Build formatted path for TV shows."""
        template = self.config.organization_template
        try:
            return template.format(
                category=sanitize_filename(classification.get('category', 'TV Shows')),
                title=sanitize_filename(classification.get('series_name') or classification.get('title', 'Unknown')),
                season=f"Season {classification.get('season', '00')}",
                year=classification.get('year') or '',
                quality=quality,
                ext=ext.lstrip('.')
            )
        except KeyError as e:
            console.print(f"[red]TV Template error: missing key {e}[/red]")
            return None

    def _build_movie_path(self, classification: Dict[str, Any], quality: str, ext: str) -> Optional[str]:
        """Build formatted path for movies."""
        template = self.config.movie_template
        try:
            return template.format(
                category=sanitize_filename(classification.get('category', 'Movies')),
                title=sanitize_filename(classification.get('title', 'Unknown')),
                year=classification.get('year') or 'Unknown',
                quality=quality,
                ext=ext.lstrip('.')
            )
        except KeyError as e:
            console.print(f"[red]Movie Template error: missing key {e}[/red]")
            return None

    def generate_destination_path(self, file_info: Dict[str, Any], 
                                   classification: Dict[str, Any]) -> Optional[Path]:
        """
        Generate destination path based on classification and templates.
        """
        # 1. Basic info
        file_path = Path(file_info['file_path'])
        ext = file_path.suffix
        quality = file_info.get('parsed_quality') or file_info.get('resolution', 'unknown')
        
        # 2. Determine type and format
        is_tv = classification.get('season') and classification.get('episode')
        
        if is_tv:
            formatted = self._build_tv_path(classification, quality, ext)
            if not formatted:
                return None
            filename = f"S{classification['season']}E{classification['episode']} - {sanitize_filename(classification['title'])}{ext}"
        else:
            formatted = self._build_movie_path(classification, quality, ext)
            if not formatted:
                return None
            filename = Path(formatted).name
        
        # 3. Build full path
        dest_dir = Path(self.config.output_directory) / Path(formatted).parent
        return dest_dir / filename
    
    def create_organization_plan(self) -> List[OrganizedMove]:
        """Create organization plan for all classified files."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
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
        
        plan: List[OrganizedMove] = []
        for file_info in files:
            classification = {
                'category': file_info['category'],
                'title': file_info['title'],
                'year': file_info['year'],
                'season': file_info['season'],
                'episode': file_info['episode'],
                'series_name': file_info['series_name'],
            }
            
            if dest_path := self.generate_destination_path(file_info, classification):
                plan.append({
                    'file_id': file_info['id'],
                    'source': Path(file_info['file_path']),
                    'destination': dest_path,
                    'size': file_info['file_size'],
                    'category': file_info['category'],
                    'confidence': file_info['confidence']
                })
        
        return plan
    
    def save_organization_plan(self, plan: List[OrganizedMove]):
        """Save organization plan to database."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            for item in plan:
                cursor.execute("""
                    INSERT OR REPLACE INTO organization_plan
                    (file_id, source_path, destination_path, action, status)
                    VALUES (?, ?, ?, ?, ?)
                """, (item['file_id'], str(item['source']), str(item['destination']), 'move', 'planned'))
            conn.commit()
    
    def display_plan(self, plan: List[OrganizedMove], limit: int = 50):
        """Display organization plan in a formatted table."""
        if not plan:
            console.print("[yellow]No files to organize[/yellow]")
            return
        
        console.print(f"\n[bold cyan]Organization Plan ({len(plan)} files)[/bold cyan]\n")
        
        # Group statistics
        by_category = {}
        for item in plan:
            cat = item['category']
            by_category.setdefault(cat, []).append(item)
        
        summary_table = Table(title="Summary by Category")
        summary_table.add_column("Category", style="cyan")
        summary_table.add_column("Files", justify="right", style="green")
        summary_table.add_column("Total Size", justify="right", style="yellow")
        
        for category, items in sorted(by_category.items()):
            total_size = sum(item['size'] for item in items)
            summary_table.add_row(category, str(len(items)), format_size(total_size))
        
        console.print(summary_table)
        
        # Sample moves
        console.print(f"\n[bold]Sample Moves (showing first {min(limit, len(plan))}):[/bold]\n")
        for item in plan[:limit]:
            color = "green" if item['confidence'] > 0.8 else "yellow"
            console.print(f"[{color}]Confidence: {item['confidence']:.2f}[/{color}] | [blue]{item['source'].name}[/blue] -> [green]{item['destination'].name}[/green]")
            console.print(f"  Target: [dim]{item['destination']}[/dim]")
        
        if len(plan) > limit:
            console.print(f"[dim]... and {len(plan) - limit} more files[/dim]\n")
    
    def check_disk_space(self, plan: List[OrganizedMove]) -> bool:
        """Verify destination has enough space."""
        if not self.config.safety.verify_space:
            return True
        
        total_required = sum(item['size'] for item in plan)
        dest_path = Path(self.config.output_directory)
        
        try:
            usage = shutil.disk_usage(dest_path)
            if total_required > usage.free:
                console.print(f"[red]Error: Not enough space! Required: {format_size(total_required)}, Available: {format_size(usage.free)}[/red]")
                return False
            return True
        except Exception as e:
            console.print(f"[yellow]Warning: Could not verify space: {e}[/yellow]")
            return True
    
    def _handle_collision(self, destination: Path) -> Path:
        """Generates a non-conflicting filename if collision exists."""
        if not destination.exists():
            return destination
            
        counter = 1
        while True:
            new_path = destination.parent / f"{destination.stem}_{counter}{destination.suffix}"
            if not new_path.exists():
                console.print(f"[yellow]Collision: Renamed to {new_path.name}[/yellow]")
                return new_path
            counter += 1

    def execute_plan(self, plan: List[OrganizedMove], dry_run: bool = None) -> Dict[str, int]:
        """Execute the movement plan."""
        dry_run = dry_run if dry_run is not None else self.config.safety.dry_run
        
        if dry_run:
            console.print("\n[bold yellow]DRY RUN MODE - Previewing moves[/bold yellow]\n")
        else:
            if not Confirm.ask("\n[bold green]Proceed with organization?[/bold green]"):
                return {'moved': 0, 'errors': 0}
            if not self.check_disk_space(plan):
                return {'moved': 0, 'errors': 0}
        
        stats = {'moved': 0, 'errors': 0}
        for item in plan:
            source, destination = item['source'], item['destination']
            try:
                if not dry_run:
                    destination = self._handle_collision(destination)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(source), str(destination))
                    
                    with self.db.get_connection() as conn:
                        conn.execute("UPDATE organization_plan SET status = 'executed', executed_at = CURRENT_TIMESTAMP WHERE file_id = ?", (item['file_id'],))
                        conn.execute("UPDATE files SET file_path = ?, directory = ?, status = 'organized' WHERE id = ?", (str(destination), str(destination.parent), item['file_id']))
                        conn.commit()
                
                stats['moved'] += 1
                msg = f"Would move: {source.name}" if dry_run else f"Moved: {source.name}"
                console.print(f"[dim if dry_run else 'green']{msg}[/dim if dry_run else 'green']")
                
            except Exception as e:
                stats['errors'] += 1
                console.print(f"[red]Failed to move {source.name}: {e}[/red]")
                if not dry_run:
                    self.db.update_file_status(item['file_id'], 'error', str(e))
        
        return stats

    def create_duplicate_removal_plan(self) -> List[Dict[str, Any]]:
        """Identify duplicate files for removal (keeping primary)."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT f.id, f.file_path, f.file_name, f.file_size, d.duplicate_type, d.group_id
                FROM files f
                JOIN duplicates d ON f.id = d.file_id
                WHERE d.is_primary = 0
            """)
            return [dict(row) for row in cursor.fetchall()]
    
    def display_duplicate_removal_plan(self, plan: List[Dict[str, Any]]):
        """Display summary of duplicates to be removed."""
        if not plan:
            console.print("[yellow]No duplicates found for removal.[/yellow]")
            return
            
        table = Table(title="Duplicate Removal Plan")
        table.add_column("Type", style="cyan")
        table.add_column("Files", justify="right")
        table.add_column("Potential Saving", justify="right", style="green")
        
        by_type = {}
        for item in plan:
            by_type.setdefault(item['duplicate_type'], []).append(item)
            
        for dtype, items in sorted(by_type.items()):
            table.add_row(dtype, str(len(items)), format_size(sum(i['file_size'] for i in items)))
            
        console.print(table)

    def execute_duplicate_removal(self, plan: List[Dict[str, Any]], dry_run: bool = True) -> Dict[str, int]:
        """Permanently delete duplicate files."""
        if not dry_run:
            console.print(f"[bold red]WARNING: About to delete {len(plan)} files![/bold red]")
            if not Confirm.ask("Are you ABSOLUTELY sure?"):
                return {'deleted': 0, 'errors': 0}
        
        stats = {'deleted': 0, 'errors': 0}
        for item in plan:
            path = Path(item['file_path'])
            try:
                if not dry_run:
                    if path.exists():
                        path.unlink()
                        self.db.update_file_status(item['id'], 'deleted')
                    else:
                        stats['errors'] += 1
                        continue
                
                stats['deleted'] += 1
                console.print(f"[dim if dry_run else 'green']{'Would delete' if dry_run else 'Deleted'}: {path.name}[/dim if dry_run else 'green']")
            except Exception as e:
                stats['errors'] += 1
                console.print(f"[red]Error deleting {path.name}: {e}[/red]")
        
        return stats

    def remove_duplicates(self, dry_run: bool = True) -> Dict[str, int]:
        """Workflow to find and remove duplicates."""
        plan = self.create_duplicate_removal_plan()
        self.display_duplicate_removal_plan(plan)
        return self.execute_duplicate_removal(plan, dry_run) if plan else {'deleted': 0, 'errors': 0}

    def organize(self, dry_run: bool = None) -> Dict[str, int]:
        """Main organization workflow."""
        plan = self.create_organization_plan()
        if not plan:
            console.print("[yellow]No files ready for organization.[/yellow]")
            return {'moved': 0, 'errors': 0}
            
        self.save_organization_plan(plan)
        self.display_plan(plan)
        return self.execute_plan(plan, dry_run)

