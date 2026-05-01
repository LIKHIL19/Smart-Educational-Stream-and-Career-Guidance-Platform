import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv


# --------------------------------------------------
# Base paths and environment loading
# --------------------------------------------------
CURRENT_FILE = Path(__file__).resolve()
APP_DIR = CURRENT_FILE.parent.parent
PROJECT_ROOT = APP_DIR.parent
ENV_PATH = PROJECT_ROOT / ".env"

load_dotenv(ENV_PATH)


def _get_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int) -> int:
    value = os.getenv(name)
    try:
        return int(value) if value is not None else default
    except ValueError:
        return default


def _get_float(name: str, default: float) -> float:
    value = os.getenv(name)
    try:
        return float(value) if value is not None else default
    except ValueError:
        return default


# --------------------------------------------------
# Core path config
# --------------------------------------------------
BASE_DIR = str(PROJECT_ROOT)
APP_PATH = str(APP_DIR)
DATA_DIR = str(PROJECT_ROOT / "data")
OUTPUT_DIR = str(PROJECT_ROOT / "outputs")

# --------------------------------------------------
# LLM config
# --------------------------------------------------
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
LLM_REQUEST_TIMEOUT = _get_int("LLM_REQUEST_TIMEOUT", 120)
TEMPERATURE = _get_float("TEMPERATURE", 0.3)
MAX_GENERATION_TOKENS = _get_int("MAX_GENERATION_TOKENS", 700)

# --------------------------------------------------
# RAG config
# --------------------------------------------------
CHROMA_DB_PATH = str(PROJECT_ROOT / "career-rag" / "data" / "chroma" / "books")
CHROMA_COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "books_rag")
TOP_K_RAG = _get_int("TOP_K_RAG", 5)
RAG_MIN_SCORE = _get_float("RAG_MIN_SCORE", 0.20)
MAX_RAG_CONTEXT_CHARS = _get_int("MAX_RAG_CONTEXT_CHARS", 2500)

# --------------------------------------------------
# Knowledge graph config
# --------------------------------------------------
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "12345678")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")
KG_MAX_RESULTS = _get_int("KG_MAX_RESULTS", 10)

# --------------------------------------------------
# Pipeline feature flags
# --------------------------------------------------
USE_RAG = _get_bool("USE_RAG", True)
USE_KG = _get_bool("USE_KG", True)
USE_RULE_ENGINE = _get_bool("USE_RULE_ENGINE", True)
USE_RESPONSE_FORMATTING = _get_bool("USE_RESPONSE_FORMATTING", True)

# --------------------------------------------------
# Query analysis and routing config
# --------------------------------------------------
ENABLE_LANGUAGE_DETECTION = _get_bool("ENABLE_LANGUAGE_DETECTION", True)
ENABLE_SAFETY_CHECK = _get_bool("ENABLE_SAFETY_CHECK", True)
STRICT_DOMAIN_VALIDATION = _get_bool("STRICT_DOMAIN_VALIDATION", True)

DEFAULT_ROUTE = os.getenv("DEFAULT_ROUTE", "kg_rag")
ALLOW_LLM_FALLBACK = _get_bool("ALLOW_LLM_FALLBACK", True)
ALLOW_GENERAL_KNOWLEDGE_FALLBACK = _get_bool("ALLOW_GENERAL_KNOWLEDGE_FALLBACK", False)

# --------------------------------------------------
# Fusion / response control
# --------------------------------------------------
MAX_CONTEXT_LENGTH = _get_int("MAX_CONTEXT_LENGTH", 3000)
KG_WEIGHT = _get_float("KG_WEIGHT", 1.0)
RAG_WEIGHT = _get_float("RAG_WEIGHT", 0.8)
DEDUP_SIMILARITY_THRESHOLD = _get_float("DEDUP_SIMILARITY_THRESHOLD", 0.85)

# --------------------------------------------------
# Debug / logging config
# --------------------------------------------------
DEBUG = _get_bool("DEBUG", True)
RETURN_DEBUG_FIELDS = _get_bool("RETURN_DEBUG_FIELDS", True)
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")


# --------------------------------------------------
# Optional grouped config objects
# --------------------------------------------------
@dataclass(frozen=True)
class LLMConfig:
    model: str = OLLAMA_MODEL
    base_url: str = OLLAMA_BASE_URL
    timeout: int = LLM_REQUEST_TIMEOUT
    temperature: float = TEMPERATURE
    max_tokens: int = MAX_GENERATION_TOKENS


@dataclass(frozen=True)
class RAGConfig:
    db_path: str = CHROMA_DB_PATH
    collection_name: str = CHROMA_COLLECTION_NAME
    top_k: int = TOP_K_RAG
    min_score: float = RAG_MIN_SCORE
    max_context_chars: int = MAX_RAG_CONTEXT_CHARS


@dataclass(frozen=True)
class KGConfig:
    uri: str = NEO4J_URI
    user: str = NEO4J_USER
    password: str = NEO4J_PASSWORD
    database: str = NEO4J_DATABASE
    max_results: int = KG_MAX_RESULTS


@dataclass(frozen=True)
class PipelineConfig:
    use_rag: bool = USE_RAG
    use_kg: bool = USE_KG
    use_rule_engine: bool = USE_RULE_ENGINE
    use_response_formatting: bool = USE_RESPONSE_FORMATTING
    strict_domain_validation: bool = STRICT_DOMAIN_VALIDATION
    allow_llm_fallback: bool = ALLOW_LLM_FALLBACK
    allow_general_knowledge_fallback: bool = ALLOW_GENERAL_KNOWLEDGE_FALLBACK
    default_route: str = DEFAULT_ROUTE
    max_context_length: int = MAX_CONTEXT_LENGTH
    kg_weight: float = KG_WEIGHT
    rag_weight: float = RAG_WEIGHT
    dedup_similarity_threshold: float = DEDUP_SIMILARITY_THRESHOLD
    debug: bool = DEBUG
    return_debug_fields: bool = RETURN_DEBUG_FIELDS
    log_level: str = LOG_LEVEL