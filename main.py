#!/usr/bin/env python3
"""
Video File Organizer - AI-powered video file organization system
"""

import click
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from config import load_config, Config
from database import Database
from scanner import FileScanner
from metadata import MetadataExtractor
from duplicates import DuplicateDetector
from classifier import VideoClassifier
from enricher import MetadataEnricher
from organizer import FileOrganizer

console = Console()


def display_banner():
    """Display application banner."""
    banner = """
[bold cyan]╔══════════════════════════════════════════════╗
║    Video File Organizer with AI              ║
║    Intelligent video organization system     ║
╚══════════════════════════════════════════════╝[/bold cyan]
"""
    console.print(banner)


def display_statistics(db: Database):
    """Display database statistics."""
    stats = db.get_statistics()
    
    table = Table(title="[bold]Processing Statistics[/bold]")
    table.add_column("Metric", style="cyan")
    table.add_column("Count", justify="right", style="green")
    
    # File status counts
    for status, count in stats.get('by_status', {}).items():
        table.add_row(f"Files ({status})", str(count))
    
    # Total size
    from utils import format_size
    total_size = stats.get('total_size', 0)
    table.add_row("Total Size", format_size(total_size))
    
    # Duplicates
    dup_groups = stats.get('duplicate_groups', 0)
    if dup_groups > 0:
        table.add_row("Duplicate Groups", str(dup_groups))
    
    # Categories
    for category, count in stats.get('by_category', {}).items():
        if category:
            table.add_row(f"Category: {category}", str(count))
    
    console.print(table)


@click.group()
@click.option('--config', default='config.yaml', help='Path to configuration file')
@click.pass_context
def cli(ctx, config):
    """Video File Organizer - AI-powered video organization system."""
    ctx.ensure_object(dict)
    ctx.obj['config'] = load_config(config)
    ctx.obj['db'] = Database(ctx.obj['config'].database_path)


@cli.command()
@click.pass_context
def scan(ctx):
    """Scan directories and index video files."""
    display_banner()
    config = ctx.obj['config']
    db = ctx.obj['db']
    
    scanner = FileScanner(config, db)
    stats = scanner.scan_and_index()
    
    console.print(f"\n[bold green]✓ Scan complete![/bold green]")
    console.print(f"  Discovered: {stats['discovered']}")
    console.print(f"  Indexed: {stats['indexed']}")
    console.print(f"  Hashed: {stats['hashed']}")


@cli.command()
@click.pass_context
def extract(ctx):
    """Extract metadata from video files."""
    display_banner()
    config = ctx.obj['config']
    db = ctx.obj['db']
    
    extractor = MetadataExtractor(config, db)
    count = extractor.process_files()
    
    console.print(f"\n[bold green]✓ Metadata extraction complete![/bold green]")
    console.print(f"  Processed: {count} files")


@cli.command()
@click.pass_context
def duplicates(ctx):
    """Detect duplicate and similar files."""
    display_banner()
    config = ctx.obj['config']
    db = ctx.obj['db']
    
    detector = DuplicateDetector(config, db)
    stats = detector.detect_all_duplicates()
    
    console.print(f"\n[bold green]✓ Duplicate detection complete![/bold green]")


@cli.command()
@click.pass_context
def classify(ctx):
    """Classify videos using AI."""
    display_banner()
    config = ctx.obj['config']
    db = ctx.obj['db']
    
    classifier = VideoClassifier(config, db)
    count = classifier.classify_files()
    
    console.print(f"\n[bold green]✓ Classification complete![/bold green]")
    console.print(f"  Classified: {count} files")


@cli.command()
@click.pass_context
def enrich(ctx):
    """Enrich metadata using web APIs (TMDB, OMDB)."""
    display_banner()
    config = ctx.obj['config']
    db = ctx.obj['db']
    
    enricher = MetadataEnricher(config, db)
    count = enricher.enrich_files()
    
    console.print(f"\n[bold green]✓ Enrichment complete![/bold green]")
    console.print(f"  Enriched: {count} files")


@cli.command()
@click.option('--execute', is_flag=True, help='Execute the plan (default is dry-run)')
@click.pass_context
def organize(ctx, execute):
    """Organize files based on classification."""
    display_banner()
    config = ctx.obj['config']
    db = ctx.obj['db']
    
    organizer = FileOrganizer(config, db)
    stats = organizer.organize(dry_run=not execute)
    
    console.print(f"\n[bold green]✓ Organization complete![/bold green]")


@cli.command()
@click.option('--execute', is_flag=True, help='Execute removal (default is dry-run)')
@click.pass_context
def remove_duplicates(ctx, execute):
    """Remove duplicate files (keeping the best quality version)."""
    display_banner()
    config = ctx.obj['config']
    db = ctx.obj['db']
    
    organizer = FileOrganizer(config, db)
    stats = organizer.remove_duplicates(dry_run=not execute)
    
    console.print(f"\n[bold green]✓ Duplicate removal complete![/bold green]")


@cli.command()
@click.pass_context
def stats(ctx):
    """Display processing statistics."""
    display_banner()
    db = ctx.obj['db']
    display_statistics(db)


@cli.command()
@click.pass_context
def full(ctx):
    """Run complete workflow: scan -> extract -> classify -> organize."""
    display_banner()
    config = ctx.obj['config']
    db = ctx.obj['db']
    
    console.print("[bold cyan]Starting full workflow...[/bold cyan]\n")
    
    # Step 1: Scan
    console.print("[bold]Step 1/5: Scanning directories[/bold]")
    scanner = FileScanner(config, db)
    scan_stats = scanner.scan_and_index()
    
    if scan_stats['indexed'] == 0:
        console.print("[yellow]No new files to process[/yellow]")
        return
    
    # Step 2: Extract metadata
    console.print("\n[bold]Step 2/5: Extracting metadata[/bold]")
    extractor = MetadataExtractor(config, db)
    extractor.process_files()
    
    # Step 3: Detect duplicates
    console.print("\n[bold]Step 3/5: Detecting duplicates[/bold]")
    detector = DuplicateDetector(config, db)
    detector.detect_all_duplicates()
    
    # Step 4: Classify
    console.print("\n[bold]Step 4/5: Classifying with AI[/bold]")
    classifier = VideoClassifier(config, db)
    classifier.classify_files()
    
    # Step 5: Enrich (optional)
    if config.web_apis.enabled:
        console.print("\n[bold]Step 5/5: Enriching metadata[/bold]")
        enricher = MetadataEnricher(config, db)
        enricher.enrich_files()
    
    # Display final statistics
    console.print("\n[bold cyan]Workflow complete![/bold cyan]\n")
    display_statistics(db)
    
    # Ask about organizing
    console.print("\n[yellow]Ready to organize files. Run with --help to see organization options.[/yellow]")
    console.print("[yellow]Use: python main.py organize --execute (to actually move files)[/yellow]")
    console.print("[yellow]Use: python main.py organize (for dry-run preview)[/yellow]")


@cli.command()
@click.option('--limit', default=20, help='Number of duplicates to show')
@click.pass_context
def report_duplicates(ctx, limit):
    """Generate detailed duplicate report."""
    display_banner()
    db = ctx.obj['db']
    
    detector = DuplicateDetector(ctx.obj['config'], db)
    report = detector.get_duplicate_report()
    
    if not report:
        console.print("[yellow]No duplicates found[/yellow]")
        return
    
    console.print(f"\n[bold cyan]Duplicate Report (showing {min(limit, len(report))} groups)[/bold cyan]\n")
    
    for idx, group in enumerate(report[:limit], 1):
        console.print(f"[bold]Group {idx} ({group['type']})[/bold]")
        
        for file_info in group['files']:
            marker = "[green]★ KEEP[/green]" if file_info['is_primary'] else "[dim]  delete[/dim]"
            from utils import format_size
            console.print(f"  {marker} {file_info['path']} ({format_size(file_info['size'])})")
        
        console.print()


@cli.command()
@click.argument('directories', nargs=-1, type=click.Path(exists=True))
@click.pass_context
def add_directories(ctx, directories):
    """Add new directories to scan."""
    config = ctx.obj['config']
    
    for directory in directories:
        abs_path = str(Path(directory).resolve())
        if abs_path not in config.source_directories:
            config.source_directories.append(abs_path)
            console.print(f"[green]Added: {abs_path}[/green]")
        else:
            console.print(f"[yellow]Already exists: {abs_path}[/yellow]")
    
    # Save config
    from config import save_config
    save_config(config)
    console.print("\n[bold green]Configuration updated[/bold green]")


@cli.command()
@click.pass_context
def reset(ctx):
    """Reset database (WARNING: deletes all processing data)."""
    from rich.prompt import Confirm
    
    if Confirm.ask("[bold red]Are you sure? This will delete all processing data![/bold red]"):
        db = ctx.obj['db']
        
        # Drop all tables
        with db.get_connection() as conn:
            cursor = conn.cursor()
            
            tables = [
                'organization_plan', 'duplicates', 'duplicate_groups',
                'enrichments', 'classifications', 'parsed_info',
                'metadata', 'files', 'statistics'
            ]
            
            for table in tables:
                cursor.execute(f"DROP TABLE IF EXISTS {table}")
            
            conn.commit()
        
        # Reinitialize
        db.init_database()
        
        console.print("[bold green]Database reset complete[/bold green]")
    else:
        console.print("[yellow]Reset cancelled[/yellow]")


if __name__ == '__main__':
    cli(obj={})

