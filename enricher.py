"""Web API integration for metadata enrichment (TMDB, OMDB)."""

import asyncio
import aiohttp
from typing import Dict, Any, Optional, List
from rich.console import Console
from tqdm import tqdm

from database import Database
from config import Config

console = Console()


class MetadataEnricher:
    """Enriches video metadata using web APIs."""
    
    def __init__(self, config: Config, db: Database):
        """Initialize enricher."""
        self.config = config
        self.db = db
        self.tmdb_base_url = "https://api.themoviedb.org/3"
        self.omdb_base_url = "http://www.omdbapi.com/"
    
    async def search_tmdb(self, session: aiohttp.ClientSession, 
                          title: str, year: Optional[str] = None, 
                          media_type: str = "movie") -> Optional[Dict[str, Any]]:
        """
        Search TMDB for a title.
        
        Args:
            session: aiohttp session
            title: Title to search for
            year: Optional year
            media_type: 'movie' or 'tv'
        
        Returns:
            TMDB data or None
        """
        if not self.config.tmdb_api_key:
            return None
        
        try:
            endpoint = f"{self.tmdb_base_url}/search/{media_type}"
            params = {
                'api_key': self.config.tmdb_api_key,
                'query': title,
                'language': 'en-US'
            }
            
            if year:
                if media_type == "movie":
                    params['year'] = year
                else:
                    params['first_air_date_year'] = year
            
            async with session.get(endpoint, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    if data.get('results'):
                        # Return first result
                        result = data['results'][0]
                        
                        # Get additional details
                        detail_endpoint = f"{self.tmdb_base_url}/{media_type}/{result['id']}"
                        async with session.get(detail_endpoint, params={'api_key': self.config.tmdb_api_key}) as detail_response:
                            if detail_response.status == 200:
                                return await detail_response.json()
                        
                        return result
                    
                return None
                
        except Exception as e:
            console.print(f"[red]TMDB API error: {e}[/red]")
            return None
    
    async def search_omdb(self, session: aiohttp.ClientSession, 
                          title: str, year: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Search OMDB for a title.
        
        Args:
            session: aiohttp session
            title: Title to search for
            year: Optional year
        
        Returns:
            OMDB data or None
        """
        if not self.config.omdb_api_key:
            return None
        
        try:
            params = {
                'apikey': self.config.omdb_api_key,
                't': title,
                'plot': 'full'
            }
            
            if year:
                params['y'] = year
            
            async with session.get(self.omdb_base_url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    if data.get('Response') == 'True':
                        return data
                    
                return None
                
        except Exception as e:
            console.print(f"[red]OMDB API error: {e}[/red]")
            return None
    
    async def enrich_file(self, session: aiohttp.ClientSession, 
                          file_info: Dict[str, Any]) -> bool:
        """
        Enrich a single file with web API data.
        
        Args:
            session: aiohttp session
            file_info: File information from database
        
        Returns:
            True if successful
        """
        # Skip if already enriched
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT COUNT(*) as count FROM enrichments WHERE file_id = ?",
                (file_info['id'],)
            )
            if cursor.fetchone()['count'] > 0:
                return True
        
        # Get classification
        classification = file_info.get('classification')
        if not classification:
            return False
        
        # Check confidence threshold
        confidence = classification.get('confidence', 0)
        if confidence < self.config.web_apis.confidence_threshold:
            return False
        
        title = classification.get('title')
        year = classification.get('year')
        category = classification.get('category', '').lower()
        
        if not title:
            return False
        
        enrichment_data = {}
        
        # Try TMDB
        if self.config.web_apis.tmdb_enabled:
            media_type = 'tv' if 'tv' in category or 'show' in category else 'movie'
            tmdb_data = await self.search_tmdb(session, title, year, media_type)
            
            if tmdb_data:
                enrichment_data['tmdb'] = tmdb_data
                
                # Extract key info
                tmdb_id = tmdb_data.get('id')
                imdb_id = tmdb_data.get('imdb_id')
                overview = tmdb_data.get('overview')
                genres = [g['name'] for g in tmdb_data.get('genres', [])] if tmdb_data.get('genres') else None
                rating = tmdb_data.get('vote_average')
                
                # Save enrichment
                with self.db.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("""
                        INSERT INTO enrichments 
                        (file_id, source, tmdb_id, imdb_id, overview, genres, rating, enrichment_data)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        file_info['id'],
                        'tmdb',
                        str(tmdb_id) if tmdb_id else None,
                        imdb_id,
                        overview,
                        ','.join(genres) if genres else None,
                        rating,
                        str(enrichment_data)
                    ))
                    conn.commit()
                
                # Rate limiting
                await asyncio.sleep(self.config.web_apis.rate_limit_delay)
                return True
        
        # Try OMDB
        if self.config.web_apis.omdb_enabled:
            omdb_data = await self.search_omdb(session, title, year)
            
            if omdb_data:
                enrichment_data['omdb'] = omdb_data
                
                # Extract key info
                imdb_id = omdb_data.get('imdbID')
                overview = omdb_data.get('Plot')
                genres = omdb_data.get('Genre')
                rating = omdb_data.get('imdbRating')
                
                # Save enrichment
                with self.db.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("""
                        INSERT INTO enrichments 
                        (file_id, source, imdb_id, overview, genres, rating, enrichment_data)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        file_info['id'],
                        'omdb',
                        imdb_id,
                        overview,
                        genres,
                        float(rating) if rating and rating != 'N/A' else None,
                        str(enrichment_data)
                    ))
                    conn.commit()
                
                await asyncio.sleep(self.config.web_apis.rate_limit_delay)
                return True
        
        return False
    
    def get_files_for_enrichment(self) -> List[Dict[str, Any]]:
        """Get classified files that could benefit from enrichment."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT f.id, f.file_name, 
                       c.category, c.title, c.year, c.confidence,
                       json_object(
                           'title', c.title,
                           'year', c.year,
                           'category', c.category,
                           'confidence', c.confidence
                       ) as classification
                FROM files f
                JOIN classifications c ON f.id = c.file_id
                WHERE f.id NOT IN (SELECT file_id FROM enrichments)
                AND c.confidence >= ?
                AND f.status = 'classified'
            """, (self.config.web_apis.confidence_threshold,))
            
            files = []
            for row in cursor.fetchall():
                file_dict = dict(row)
                # Parse classification JSON
                import json
                file_dict['classification'] = json.loads(file_dict['classification'])
                files.append(file_dict)
            
            return files
    
    async def enrich_all_files(self) -> int:
        """
        Enrich all eligible files.
        
        Returns:
            Number of files enriched
        """
        if not self.config.web_apis.enabled:
            console.print("[yellow]Web API enrichment is disabled[/yellow]")
            return 0
        
        files = self.get_files_for_enrichment()
        
        if not files:
            console.print("[yellow]No files eligible for enrichment[/yellow]")
            return 0
        
        console.print(f"\n[cyan]Enriching {len(files)} files with web APIs...[/cyan]")
        enriched_count = 0
        
        async with aiohttp.ClientSession() as session:
            with tqdm(total=len(files), desc="Enriching", unit="file") as pbar:
                for file_info in files:
                    try:
                        if await self.enrich_file(session, file_info):
                            enriched_count += 1
                    except Exception as e:
                        console.print(f"[red]Enrichment error for {file_info['file_name']}: {e}[/red]")
                    
                    pbar.update(1)
        
        console.print(f"[green]Enriched {enriched_count} files[/green]")
        return enriched_count
    
    def enrich_files(self) -> int:
        """
        Synchronous wrapper for enrich_all_files.
        
        Returns:
            Number of files enriched
        """
        return asyncio.run(self.enrich_all_files())

