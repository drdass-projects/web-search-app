"""
Configuration management for the web search application.
Centralizes all environment variables and application settings.
"""
import os
from dataclasses import dataclass
from typing import Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

@dataclass
class AppConfig:
    """Application configuration class"""
    # MongoDB Configuration
    MONGO_URI: str = os.getenv("MONGO_URI", "")
    MONGO_USERS_DATABASE: str = os.getenv("MONGO_USERS_DATABASE", "")
    MONGO_USERS_COLLECTION: str = os.getenv("MONGO_USERS_COLLECTION", "")
    MONGO_TASKS_DATABASE: str = os.getenv("MONGO_TASKS_DATABASE", "web_search_tasks")
    MONGO_TASKS_COLLECTION: str = os.getenv("MONGO_TASKS_COLLECTION", "background_tasks")
    
    # OpenAI Configuration
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    
    # Application Settings
    MAX_LOGIN_ATTEMPTS: int = int(os.getenv("MAX_LOGIN_ATTEMPTS", "5"))
    SESSION_TIMEOUT_MINUTES: int = int(os.getenv("SESSION_TIMEOUT_MINUTES", "60"))
    
    # Task Management Settings
    MAX_CONCURRENT_TASKS: int = int(os.getenv("MAX_CONCURRENT_TASKS", "3"))
    TASK_CLEANUP_HOURS: int = int(os.getenv("TASK_CLEANUP_HOURS", "24"))
    
    def validate(self) -> bool:
        """Validate that required configuration is present"""
        required_fields = [
            "MONGO_URI", "MONGO_USERS_DATABASE", "MONGO_USERS_COLLECTION", "OPENAI_API_KEY"
        ]
        missing_fields = [field for field in required_fields if not getattr(self, field)]
        
        if missing_fields:
            raise ValueError(f"Missing required configuration: {', '.join(missing_fields)}")
        return True

# Global configuration instance
config = AppConfig()