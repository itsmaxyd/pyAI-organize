"""SQLite database operations for video organizer."""

import sqlite3
import json
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
from contextlib import contextmanager


class Database:
    """Manages SQLite database operations."""
    
    def __init__(self, db_path: str = "video_organizer.db"):
        """Initialize database connection."""
        self.db_path = db_path
        self.init_database()
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except sqlite3.Error as e:
            conn.rollback()
            raise e
        finally:
            conn.close()
    
    def init_database(self):
        """Initialize database schema."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Files table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_path TEXT UNIQUE NOT NULL,
                    file_name TEXT NOT NULL,
                    file_size INTEGER NOT NULL,
                    file_extension TEXT NOT NULL,
                    directory TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    modified_at TIMESTAMP,
                    quick_hash TEXT,
                    full_hash TEXT,
                    status TEXT DEFAULT 'pending',
                    error_message TEXT
                )
            """)
            
            # Metadata table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS metadata (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_id INTEGER NOT NULL,
                    duration REAL,
                    width INTEGER,
                    height INTEGER,
                    resolution TEXT,
                    codec_video TEXT,
                    codec_audio TEXT,
                    bitrate INTEGER,
                    framerate REAL,
                    audio_channels INTEGER,
                    file_creation_date TIMESTAMP,
                    extracted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE
                )
            """)
            
            # Parsed filename info
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS parsed_info (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_id INTEGER NOT NULL,
                    parsed_title TEXT,
                    parsed_year TEXT,
                    parsed_season TEXT,
                    parsed_episode TEXT,
                    parsed_quality TEXT,
                    release_group TEXT,
                    parsed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE
                )
            """)
            
            # AI Classification results
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS classifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_id INTEGER NOT NULL,
                    category TEXT,
                    title TEXT,
                    year TEXT,
                    season TEXT,
                    episode TEXT,
                    series_name TEXT,
                    confidence REAL,
                    llm_provider TEXT,
                    llm_model TEXT,
                    raw_response TEXT,
                    classified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE
                )
            """)
            
            # Web API enrichment
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS enrichments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_id INTEGER NOT NULL,
                    source TEXT,
                    tmdb_id TEXT,
                    imdb_id TEXT,
                    overview TEXT,
                    genres TEXT,
                    rating REAL,
                    enrichment_data TEXT,
                    enriched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE
                )
            """)
            
            # Duplicate groups
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS duplicate_groups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    group_hash TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Duplicate members
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS duplicates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    group_id INTEGER NOT NULL,
                    file_id INTEGER NOT NULL,
                    is_primary BOOLEAN DEFAULT 0,
                    similarity_score REAL,
                    duplicate_type TEXT,
                    FOREIGN KEY (group_id) REFERENCES duplicate_groups(id) ON DELETE CASCADE,
                    FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE
                )
            """)
            
            # Organization plan
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS organization_plan (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_id INTEGER NOT NULL,
                    source_path TEXT NOT NULL,
                    destination_path TEXT NOT NULL,
                    action TEXT DEFAULT 'move',
                    planned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    executed_at TIMESTAMP,
                    status TEXT DEFAULT 'planned',
                    FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE
                )
            """)
            
            # Processing statistics
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS statistics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT UNIQUE NOT NULL,
                    value TEXT,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_files_status ON files(status)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_files_hash ON files(quick_hash, full_hash)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_duplicates_group ON duplicates(group_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_duplicates_file ON duplicates(file_id)")
            
            conn.commit()
    
    def add_file(self, file_path: str, file_size: int, modified_at: datetime) -> int:
        """Add a file to the database."""
        path = Path(file_path)
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR IGNORE INTO files 
                (file_path, file_name, file_size, file_extension, directory, modified_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                str(path),
                path.name,
                file_size,
                path.suffix.lower(),
                str(path.parent),
                modified_at
            ))
            
            # Get the file_id
            cursor.execute("SELECT id FROM files WHERE file_path = ?", (str(path),))
            result = cursor.fetchone()
            if not result:
                raise sqlite3.Error(f"Failed to retrieve ID for file: {file_path}")
            return result[0]
    
    def update_file_hash(self, file_id: int, quick_hash: str, full_hash: Optional[str] = None):
        """Update file hashes."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if full_hash:
                cursor.execute(
                    "UPDATE files SET quick_hash = ?, full_hash = ? WHERE id = ?",
                    (quick_hash, full_hash, file_id)
                )
            else:
                cursor.execute(
                    "UPDATE files SET quick_hash = ? WHERE id = ?",
                    (quick_hash, file_id)
                )
    
    def update_file_status(self, file_id: int, status: str, error_message: Optional[str] = None):
        """Update file processing status."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE files SET status = ?, error_message = ? WHERE id = ?",
                (status, error_message, file_id)
            )
    
    def add_metadata(self, file_id: int, metadata: Dict[str, Any]):
        """Add metadata for a file."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO metadata 
                (file_id, duration, width, height, resolution, codec_video, codec_audio, 
                 bitrate, framerate, audio_channels, file_creation_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                file_id,
                metadata.get('duration'),
                metadata.get('width'),
                metadata.get('height'),
                metadata.get('resolution'),
                metadata.get('codec_video'),
                metadata.get('codec_audio'),
                metadata.get('bitrate'),
                metadata.get('framerate'),
                metadata.get('audio_channels'),
                metadata.get('file_creation_date')
            ))
    
    def add_parsed_info(self, file_id: int, parsed: Dict[str, Any]):
        """Add parsed filename information."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO parsed_info 
                (file_id, parsed_title, parsed_year, parsed_season, parsed_episode, 
                 parsed_quality, release_group)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                file_id,
                parsed.get('title'),
                parsed.get('year'),
                parsed.get('season'),
                parsed.get('episode'),
                parsed.get('quality'),
                parsed.get('release_group')
            ))
    
    def add_classification(self, file_id: int, classification: Dict[str, Any], 
                          provider: str, model: str, raw_response: str):
        """Add AI classification results."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO classifications 
                (file_id, category, title, year, season, episode, series_name, 
                 confidence, llm_provider, llm_model, raw_response)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                file_id,
                classification.get('category'),
                classification.get('title'),
                classification.get('year'),
                classification.get('season'),
                classification.get('episode'),
                classification.get('series_name'),
                classification.get('confidence'),
                provider,
                model,
                raw_response
            ))
    
    def get_pending_files(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get files with pending status."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            query = "SELECT * FROM files WHERE status = 'pending'"
            if limit:
                query += f" LIMIT {limit}"
            
            cursor.execute(query)
            return [dict(row) for row in cursor.fetchall()]
    
    def get_file_with_metadata(self, file_id: int) -> Optional[Dict[str, Any]]:
        """Get file with all associated metadata."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT f.*, m.*, p.*, c.*
                FROM files f
                LEFT JOIN metadata m ON f.id = m.file_id
                LEFT JOIN parsed_info p ON f.id = p.file_id
                LEFT JOIN classifications c ON f.id = c.file_id
                WHERE f.id = ?
            """, (file_id,))
            
            result = cursor.fetchone()
            return dict(result) if result else None
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get processing statistics."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            stats = {}
            
            # File counts by status
            cursor.execute("SELECT status, COUNT(*) as count FROM files GROUP BY status")
            stats['by_status'] = {row['status']: row['count'] for row in cursor.fetchall()}
            
            # Total size
            cursor.execute("SELECT SUM(file_size) as total_size FROM files")
            stats['total_size'] = cursor.fetchone()['total_size'] or 0
            
            # Duplicate groups
            cursor.execute("SELECT COUNT(*) as count FROM duplicate_groups")
            stats['duplicate_groups'] = cursor.fetchone()['count']
            
            # Categories
            cursor.execute("SELECT category, COUNT(*) as count FROM classifications GROUP BY category")
            stats['by_category'] = {row['category']: row['count'] for row in cursor.fetchall()}
            
            return stats

