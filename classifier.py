"""LLM-based video classification with batching and cost tracking."""

import json
import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime
from rich.console import Console
from tqdm import tqdm

from database import Database
from config import Config

console = Console()


class VideoClassifier:
    """Classifies videos using LLM APIs."""
    
    def __init__(self, config: Config, db: Database):
        """Initialize classifier."""
        self.config = config
        self.db = db
        self.total_tokens = 0
        self.total_cost = 0.0
        
        # Initialize LLM client
        if config.llm.provider == 'openai':
            self._init_openai()
        elif config.llm.provider == 'anthropic':
            self._init_anthropic()
        else:
            raise ValueError(f"Unsupported LLM provider: {config.llm.provider}")
    
    def _init_openai(self):
        """Initialize OpenAI client."""
        try:
            from openai import OpenAI
            
            if not self.config.openai_api_key:
                raise ValueError("OPENAI_API_KEY not set in environment")
            
            self.client = OpenAI(api_key=self.config.openai_api_key)
            self.provider = 'openai'
            console.print("[green]OpenAI client initialized[/green]")
            
        except ImportError:
            raise ImportError("openai package not installed. Run: pip install openai")
    
    def _init_anthropic(self):
        """Initialize Anthropic client."""
        try:
            from anthropic import Anthropic
            
            if not self.config.anthropic_api_key:
                raise ValueError("ANTHROPIC_API_KEY not set in environment")
            
            self.client = Anthropic(api_key=self.config.anthropic_api_key)
            self.provider = 'anthropic'
            console.print("[green]Anthropic client initialized[/green]")
            
        except ImportError:
            raise ImportError("anthropic package not installed. Run: pip install anthropic")
    
    def build_classification_prompt(self, files: List[Dict[str, Any]]) -> str:
        """
        Build prompt for batch classification.
        
        Args:
            files: List of file information dictionaries
        
        Returns:
            Prompt string
        """
        categories_str = ', '.join(self.config.categories)
        
        prompt = f"""You are a video file organization assistant. Analyze the following video files and classify them into categories.

Available categories: {categories_str}

For each file, provide:
1. category: One of the available categories
2. title: Clean title of the content
3. year: Release year (if identifiable)
4. season: Season number (for TV shows, null otherwise)
5. episode: Episode number (for TV shows, null otherwise)
6. series_name: Series/show name (for episodic content, null otherwise)
7. confidence: Your confidence level (0.0 to 1.0)

Files to analyze:

"""
        
        for idx, file_info in enumerate(files, 1):
            prompt += f"\n{idx}. File: {file_info['file_name']}\n"
            
            if file_info.get('parsed_title'):
                prompt += f"   Parsed title: {file_info['parsed_title']}\n"
            if file_info.get('parsed_year'):
                prompt += f"   Parsed year: {file_info['parsed_year']}\n"
            if file_info.get('parsed_season') and file_info.get('parsed_episode'):
                prompt += f"   Parsed S/E: S{file_info['parsed_season']}E{file_info['parsed_episode']}\n"
            if file_info.get('duration'):
                minutes = int(file_info['duration'] / 60)
                prompt += f"   Duration: {minutes} minutes\n"
            if file_info.get('resolution'):
                prompt += f"   Resolution: {file_info['resolution']}\n"
        
        prompt += """
Respond with a JSON array containing classification for each file in order. Use this exact structure:

[
  {
    "file_index": 1,
    "category": "TV Shows",
    "title": "Show Name",
    "year": "2023",
    "season": "01",
    "episode": "05",
    "series_name": "Show Name",
    "confidence": 0.95
  },
  ...
]

Important:
- Use null for fields that don't apply (e.g., season/episode for movies)
- Be consistent with category names
- Confidence should reflect how certain you are based on available information
- Return ONLY the JSON array, no other text
"""
        
        return prompt
    
    async def classify_batch_openai(self, files: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Classify a batch of files using OpenAI API.
        
        Args:
            files: List of file information
        
        Returns:
            List of classifications
        """
        prompt = self.build_classification_prompt(files)
        
        try:
            response = self.client.chat.completions.create(
                model=self.config.llm.model,
                messages=[
                    {"role": "system", "content": "You are a video file classification expert. Always respond with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=self.config.llm.temperature,
                max_tokens=self.config.llm.max_tokens,
                response_format={"type": "json_object"} if "gpt-4" in self.config.llm.model else None
            )
            
            # Track usage
            if hasattr(response, 'usage'):
                self.total_tokens += response.usage.total_tokens
                
                # Estimate cost (GPT-4o-mini pricing)
                input_cost = response.usage.prompt_tokens * 0.15 / 1_000_000
                output_cost = response.usage.completion_tokens * 0.60 / 1_000_000
                self.total_cost += input_cost + output_cost
            
            # Parse response
            content = response.choices[0].message.content
            
            # Handle both wrapped and unwrapped JSON
            try:
                result = json.loads(content)
                if isinstance(result, dict) and 'classifications' in result:
                    return result['classifications']
                elif isinstance(result, list):
                    return result
                else:
                    console.print(f"[yellow]Unexpected response format: {content[:100]}...[/yellow]")
                    return []
            except json.JSONDecodeError:
                # Try to extract JSON array from response
                import re
                json_match = re.search(r'\[.*\]', content, re.DOTALL)
                if json_match:
                    return json.loads(json_match.group())
                console.print(f"[red]Failed to parse JSON: {content[:100]}...[/red]")
                return []
                
        except Exception as e:
            console.print(f"[red]OpenAI API error: {e}[/red]")
            return []
    
    async def classify_batch_anthropic(self, files: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Classify a batch of files using Anthropic API.
        
        Args:
            files: List of file information
        
        Returns:
            List of classifications
        """
        prompt = self.build_classification_prompt(files)
        
        try:
            response = self.client.messages.create(
                model=self.config.llm.model,
                max_tokens=self.config.llm.max_tokens,
                temperature=self.config.llm.temperature,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            # Track usage
            if hasattr(response, 'usage'):
                self.total_tokens += response.usage.input_tokens + response.usage.output_tokens
                
                # Estimate cost (Claude pricing)
                input_cost = response.usage.input_tokens * 3.0 / 1_000_000
                output_cost = response.usage.output_tokens * 15.0 / 1_000_000
                self.total_cost += input_cost + output_cost
            
            # Parse response
            content = response.content[0].text
            
            try:
                result = json.loads(content)
                if isinstance(result, dict) and 'classifications' in result:
                    return result['classifications']
                elif isinstance(result, list):
                    return result
                else:
                    return []
            except json.JSONDecodeError:
                import re
                json_match = re.search(r'\[.*\]', content, re.DOTALL)
                if json_match:
                    return json.loads(json_match.group())
                console.print(f"[red]Failed to parse JSON from Anthropic[/red]")
                return []
                
        except Exception as e:
            console.print(f"[red]Anthropic API error: {e}[/red]")
            return []
    
    async def classify_batch(self, files: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Classify a batch of files using configured provider.
        
        Args:
            files: List of file information
        
        Returns:
            List of classifications
        """
        if self.provider == 'openai':
            return await self.classify_batch_openai(files)
        elif self.provider == 'anthropic':
            return await self.classify_batch_anthropic(files)
        else:
            return []
    
    def get_files_for_classification(self) -> List[Dict[str, Any]]:
        """Get files that need classification."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Get files with metadata but no classification
            cursor.execute("""
                SELECT f.id, f.file_name, f.file_path,
                       m.duration, m.resolution,
                       p.parsed_title, p.parsed_year, p.parsed_season, 
                       p.parsed_episode, p.parsed_quality
                FROM files f
                JOIN metadata m ON f.id = m.file_id
                LEFT JOIN parsed_info p ON f.id = p.file_id
                WHERE f.id NOT IN (SELECT file_id FROM classifications)
                AND f.status = 'metadata_extracted'
            """)
            
            return [dict(row) for row in cursor.fetchall()]
    
    async def classify_all_files(self) -> int:
        """
        Classify all pending files.
        
        Returns:
            Number of files classified
        """
        files = self.get_files_for_classification()
        
        if not files:
            console.print("[yellow]No files pending classification[/yellow]")
            return 0
        
        console.print(f"\n[cyan]Classifying {len(files)} files...[/cyan]")
        console.print(f"[cyan]Using {self.provider} with model {self.config.llm.model}[/cyan]")
        console.print(f"[cyan]Batch size: {self.config.llm.batch_size}[/cyan]\n")
        
        batch_size = self.config.llm.batch_size
        classified_count = 0
        
        # Process in batches
        with tqdm(total=len(files), desc="Classifying", unit="file") as pbar:
            for i in range(0, len(files), batch_size):
                batch = files[i:i + batch_size]
                
                # Classify batch
                classifications = await self.classify_batch(batch)
                
                # Save classifications
                for idx, classification in enumerate(classifications):
                    if idx >= len(batch):
                        break
                    
                    file_info = batch[idx]
                    
                    # Verify file_index matches (if present)
                    if 'file_index' in classification:
                        expected_idx = classification['file_index'] - 1
                        if expected_idx != idx:
                            console.print(f"[yellow]Warning: file_index mismatch for {file_info['file_name']}[/yellow]")
                    
                    # Save to database
                    try:
                        self.db.add_classification(
                            file_info['id'],
                            classification,
                            self.provider,
                            self.config.llm.model,
                            json.dumps(classification)
                        )
                        
                        # Update file status
                        self.db.update_file_status(file_info['id'], 'classified')
                        classified_count += 1
                        
                    except Exception as e:
                        console.print(f"[red]Error saving classification for {file_info['file_name']}: {e}[/red]")
                
                pbar.update(len(batch))
                
                # Small delay to avoid rate limits
                await asyncio.sleep(0.5)
        
        console.print(f"\n[green]Classified {classified_count} files[/green]")
        console.print(f"[cyan]Total tokens used: {self.total_tokens:,}[/cyan]")
        console.print(f"[cyan]Estimated cost: ${self.total_cost:.4f}[/cyan]")
        
        return classified_count
    
    def classify_files(self) -> int:
        """
        Synchronous wrapper for classify_all_files.
        
        Returns:
            Number of files classified
        """
        return asyncio.run(self.classify_all_files())

