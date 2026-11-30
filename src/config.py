"""Configuration loader and path management for ProcureAtlas."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional
import yaml
from dotenv import load_dotenv

from src.models import CompanyContext, ProcurementRequest

# Project directory paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"
TEMPLATES_DIR = PROJECT_ROOT / "templates"
REPORTS_DIR = PROJECT_ROOT / "reports"
MEDIA_DIR = PROJECT_ROOT / "media"


def load_env() -> None:
    """Load environment variables from .env file in project root."""
    env_file = PROJECT_ROOT / ".env"
    if env_file.exists():
        load_dotenv(dotenv_path=env_file)
    else:
        # Also check parent directory if needed
        load_dotenv()


def get_company_context(config_path: Optional[Path | str] = None) -> CompanyContext:
    """Load and validate company context YAML."""
    path = Path(config_path) if config_path else CONFIG_DIR / "company.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Company config not found at: {path}")

    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return CompanyContext(**data)


def get_procurement_request(request_path: Optional[Path | str] = None) -> ProcurementRequest:
    """Load and validate procurement request from JSON or YAML file."""
    path = Path(request_path) if request_path else CONFIG_DIR / "example_request.json"
    if not path.exists():
        raise FileNotFoundError(f"Procurement request file not found at: {path}")

    with open(path, "r", encoding="utf-8") as f:
        if path.suffix.lower() == ".json":
            data = json.load(f)
        else:
            data = yaml.safe_load(f)
    return ProcurementRequest(**data)


def get_app_config() -> dict[str, str]:
    """Retrieve runtime settings for Tavily and Ollama LLM."""
    load_env()
    return {
        "tavily_api_key": os.getenv("TAVILY_API_KEY", ""),
        "ollama_base_url": os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        "llm_model": os.getenv("LLM_MODEL", "ollama/llama3.2:3b"),
    }
