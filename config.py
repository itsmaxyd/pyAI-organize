"""Configuration management for Video Organizer."""

import os
import yaml
from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class LLMConfig(BaseModel):
    """LLM API configuration."""
    provider: str = "openai"
    model: str = "gpt-4o-mini"
    batch_size: int = 15
    temperature: float = 0.1
    max_tokens: int = 4000


class ProcessingConfig(BaseModel):
    """Processing configuration."""
    max_concurrent_metadata: int = 10
    max_concurrent_hash: int = 4
    chunk_size: int = 1000
    skip_hidden_files: bool = True


class DuplicatesConfig(BaseModel):
    """Duplicate detection configuration."""
    strategy: str = "keep_highest_quality"
    duration_tolerance: int = 2
    similarity_threshold: float = 0.85


class WebAPIsConfig(BaseModel):
    """Web APIs configuration."""
    enabled: bool = True
    tmdb_enabled: bool = True
    omdb_enabled: bool = False
    confidence_threshold: float = 0.8
    rate_limit_delay: float = 0.25


class SafetyConfig(BaseModel):
    """Safety configuration."""
    dry_run: bool = True
    create_backup: bool = True
    verify_space: bool = True


class LoggingConfig(BaseModel):
    """Logging configuration."""
    console_level: str = "INFO"
    file_level: str = "DEBUG"
    log_file: str = "./organizer.log"


class Config(BaseModel):
    """Main configuration class."""
    source_directories: List[str] = Field(default_factory=list)
    output_directory: str = "/path/to/organized/videos"
    organization_template: str = "{category}/{title}/{season}/S{season:02d}E{episode:02d} - {title}.{ext}"
    movie_template: str = "{category}/{title} ({year})/{title} ({year}) - {quality}.{ext}"
    categories: List[str] = Field(default_factory=lambda: ["Movies", "TV Shows", "Documentaries", "Other"])
    video_extensions: List[str] = Field(default_factory=lambda: [".mp4", ".mkv", ".avi", ".mov", ".wmv"])
    
    llm: LLMConfig = Field(default_factory=LLMConfig)
    processing: ProcessingConfig = Field(default_factory=ProcessingConfig)
    duplicates: DuplicatesConfig = Field(default_factory=DuplicatesConfig)
    web_apis: WebAPIsConfig = Field(default_factory=WebAPIsConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    
    # API Keys (from environment)
    openai_api_key: Optional[str] = Field(default=None)
    anthropic_api_key: Optional[str] = Field(default=None)
    tmdb_api_key: Optional[str] = Field(default=None)
    omdb_api_key: Optional[str] = Field(default=None)
    database_path: str = "./video_organizer.db"
    
    @field_validator('source_directories', 'output_directory')
    @classmethod
    def expand_paths(cls, v):
        """Expand paths to absolute."""
        if isinstance(v, list):
            return [str(Path(p).expanduser().resolve()) for p in v]
        return str(Path(v).expanduser().resolve())
    
    def __init__(self, **data):
        """Initialize config with environment variables."""
        super().__init__(**data)
        
        # Load API keys from environment
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")
        self.tmdb_api_key = os.getenv("TMDB_API_KEY")
        self.omdb_api_key = os.getenv("OMDB_API_KEY")
        self.database_path = os.getenv("DATABASE_PATH", "./video_organizer.db")


def load_config(config_path: str = "config.yaml") -> Config:
    """Load configuration from YAML file."""
    config_file = Path(config_path)
    
    if not config_file.exists():
        print(f"Warning: Config file {config_path} not found. Using defaults.")
        return Config()
    
    with open(config_file, 'r') as f:
        config_data = yaml.safe_load(f)
    
    return Config(**config_data)


def save_config(config: Config, config_path: str = "config.yaml"):
    """Save configuration to YAML file."""
    config_dict = config.model_dump(exclude={'openai_api_key', 'anthropic_api_key', 
                                              'tmdb_api_key', 'omdb_api_key', 'database_path'})
    
    with open(config_path, 'w') as f:
        yaml.dump(config_dict, f, default_flow_style=False, sort_keys=False)

