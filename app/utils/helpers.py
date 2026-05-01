from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from typing import Any, Dict, Iterable, List, Optional, Sequence


# ============================================================
# Text cleanup helpers
# ============================================================

def clean_text(text: str) -> str:
    """
    Normalize whitespace and strip leading/trailing junk.
    Keeps original casing.
    """
    if not text:
        return ""
    text = text.replace("\r", " ").replace("\n", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_text(text: str) -> str:
    """
    Lowercase + basic cleanup for matching/searching.
    Useful for keyword checks and lightweight normalization.
    """
    text = clean_text(text)
    return text.lower()


def trim_text(text: str, max_chars: int = 3000) -> str:
    """
    Trim text safely to a maximum character length.
    """
    if not text:
        return ""
    return text[:max_chars].strip()


def tokenize_simple(text: str) -> List[str]:
    """
    Lightweight tokenizer for rule-based analysis.
    Splits into alphanumeric tokens only.
    """
    if not text:
        return []
    return re.findall(r"[a-zA-Z0-9_+.#-]+", text.lower())


def split_sentences(text: str) -> List[str]:
    """
    Lightweight sentence splitter.
    Not perfect, but good enough for formatting and dedup support.
    """
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+", clean_text(text))
    return [p.strip() for p in parts if p.strip()]


# ============================================================
# Safe parsing helpers
# ============================================================

def safe_json_loads(value: str, default: Optional[Any] = None) -> Any:
    """
    Safely parse a JSON string.
    Returns default on failure instead of throwing.
    """
    if default is None:
        default = {}

    if not value or not isinstance(value, str):
        return default

    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError, ValueError):
        return default


def ensure_list(value: Any) -> List[Any]:
    """
    Convert a value into a list safely.
    """
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple) or isinstance(value, set):
        return list(value)
    return [value]


# ============================================================
# Score / numeric helpers
# ============================================================

def clamp_score(value: float, min_value: float = 0.0, max_value: float = 1.0) -> float:
    """
    Clamp a numeric score between min_value and max_value.
    """
    try:
        return max(min_value, min(float(value), max_value))
    except (TypeError, ValueError):
        return min_value


def min_max_normalize(scores: Sequence[float]) -> List[float]:
    """
    Normalize a sequence of scores to [0, 1].
    Returns zeros if all values are equal or invalid.
    """
    if not scores:
        return []

    cleaned_scores = []
    for score in scores:
        try:
            cleaned_scores.append(float(score))
        except (TypeError, ValueError):
            cleaned_scores.append(0.0)

    min_score = min(cleaned_scores)
    max_score = max(cleaned_scores)

    if min_score == max_score:
        return [0.0 for _ in cleaned_scores]

    return [(s - min_score) / (max_score - min_score) for s in cleaned_scores]


# ============================================================
# Matching / keyword helpers
# ============================================================

def contains_any_keyword(text: str, keywords: Iterable[str]) -> bool:
    """
    Check whether normalized text contains any keyword.
    """
    normalized = normalize_text(text)
    for keyword in keywords:
        if normalize_text(keyword) in normalized:
            return True
    return False


def matched_keywords(text: str, keywords: Iterable[str]) -> List[str]:
    """
    Return the keywords found inside the text.
    """
    normalized = normalize_text(text)
    found = []
    for keyword in keywords:
        k = normalize_text(keyword)
        if k and k in normalized:
            found.append(keyword)
    return found


def extract_unique_keywords(text: str, keywords: Iterable[str]) -> List[str]:
    """
    Return unique matched keywords in stable order.
    """
    seen = set()
    results = []
    for keyword in matched_keywords(text, keywords):
        key = normalize_text(keyword)
        if key not in seen:
            seen.add(key)
            results.append(keyword)
    return results


# ============================================================
# Dedup / similarity helpers
# ============================================================

def text_similarity(a: str, b: str) -> float:
    """
    Lightweight string similarity score in [0, 1].
    Good enough for simple dedup checks.
    """
    a_norm = normalize_text(a)
    b_norm = normalize_text(b)

    if not a_norm and not b_norm:
        return 1.0
    if not a_norm or not b_norm:
        return 0.0

    return SequenceMatcher(None, a_norm, b_norm).ratio()


def deduplicate_texts(
    texts: Sequence[str],
    similarity_threshold: float = 0.9,
) -> List[str]:
    """
    Remove near-duplicate texts while preserving order.
    """
    unique_items: List[str] = []

    for text in texts:
        cleaned = clean_text(text)
        if not cleaned:
            continue

        is_duplicate = any(
            text_similarity(cleaned, existing) >= similarity_threshold
            for existing in unique_items
        )

        if not is_duplicate:
            unique_items.append(cleaned)

    return unique_items


def deduplicate_dicts_by_key(
    items: Sequence[Dict[str, Any]],
    key: str,
    similarity_threshold: float = 0.9,
) -> List[Dict[str, Any]]:
    """
    Deduplicate a list of dicts using a text field as the comparison key.
    Preserves order.
    """
    unique_items: List[Dict[str, Any]] = []

    for item in items:
        value = clean_text(str(item.get(key, "")))
        if not value:
            continue

        is_duplicate = any(
            text_similarity(value, str(existing.get(key, ""))) >= similarity_threshold
            for existing in unique_items
        )

        if not is_duplicate:
            unique_items.append(item)

    return unique_items


# ============================================================
# Formatting helpers
# ============================================================

def join_non_empty(parts: Sequence[str], sep: str = "\n") -> str:
    """
    Join only non-empty string parts.
    """
    cleaned_parts = [clean_text(part) for part in parts if clean_text(part)]
    return sep.join(cleaned_parts)


def format_bullet_list(items: Sequence[str], bullet: str = "-") -> str:
    """
    Convert a list of strings into a bullet list.
    """
    cleaned_items = [clean_text(item) for item in items if clean_text(item)]
    if not cleaned_items:
        return ""
    return "\n".join(f"{bullet} {item}" for item in cleaned_items)


def format_section(title: str, body: str) -> str:
    """
    Build a simple titled section for response formatting.
    """
    title = clean_text(title)
    body = clean_text(body)

    if not title and not body:
        return ""
    if title and not body:
        return title
    if not title:
        return body

    return f"{title}\n{body}"


# ============================================================
# Evidence helpers
# ============================================================

def stringify_kg_items(items: Sequence[Dict[str, Any]], max_chars: int = 1500) -> str:
    """
    Convert KG evidence dicts into a compact readable text block.
    """
    lines: List[str] = []

    for item in items:
        title = clean_text(str(item.get("title", "")))
        content = clean_text(str(item.get("content", "")))

        if title and content:
            lines.append(f"{title}: {content}")
        elif content:
            lines.append(content)
        elif title:
            lines.append(title)

    return trim_text("\n".join(lines), max_chars=max_chars)


def stringify_rag_items(items: Sequence[Dict[str, Any]], max_chars: int = 1500) -> str:
    """
    Convert RAG evidence dicts into a compact readable text block.
    """
    lines: List[str] = []

    for item in items:
        text = clean_text(str(item.get("text", "")))
        if text:
            lines.append(text)

    deduped = deduplicate_texts(lines, similarity_threshold=0.92)
    return trim_text("\n".join(deduped), max_chars=max_chars)