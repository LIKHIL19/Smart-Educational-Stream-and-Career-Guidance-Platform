from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Sequence, Union

import chromadb
from sentence_transformers import SentenceTransformer

from app.config.settings import (
    CHROMA_COLLECTION_NAME,
    CHROMA_DB_PATH,
    MAX_RAG_CONTEXT_CHARS,
    RAG_MIN_SCORE,
    TOP_K_RAG,
)
from app.models.response_schema import (
    QueryAnalysis,
    RAGEvidenceItem,
)
from app.utils.helpers import clean_text, deduplicate_texts, normalize_text


class RAGRetriever:
    """
    RAG retriever for document-backed explanatory evidence.

    Responsibilities:
    - connect to ChromaDB
    - encode query using the same embedding model used during indexing
    - search top-k relevant chunks
    - return structured RAG evidence items

    Must NOT:
    - do route selection
    - call the LLM
    - invent final answers
    """

    def __init__(
        self,
        db_path: str = CHROMA_DB_PATH,
        collection_name: str = CHROMA_COLLECTION_NAME,
        embedding_model_name: str = "all-MiniLM-L6-v2",
    ) -> None:
        self.db_path = db_path
        self.collection_name = collection_name
        self.embedding_model_name = embedding_model_name

        self.client: Optional[chromadb.PersistentClient] = None
        self.collection = None
        self.embedder = SentenceTransformer(self.embedding_model_name)

    # ============================================================
    # Lifecycle
    # ============================================================

    def connect(self) -> None:
        if self.collection is not None:
            return

        if not os.path.exists(self.db_path):
            raise FileNotFoundError(f"Chroma DB not found at: {self.db_path}")

        self.client = chromadb.PersistentClient(path=self.db_path)
        self.collection = self.client.get_collection(name=self.collection_name)

    def close(self) -> None:
        """
        Chroma persistent client does not require explicit close in normal usage.
        Kept for interface symmetry with other retrievers.
        """
        self.client = None
        self.collection = None

    # ============================================================
    # Public API
    # ============================================================

    def retrieve(
        self,
        analysis_or_query: Union[QueryAnalysis, str],
        top_k: Optional[int] = None,
        oversample_factor: int = 3,
    ) -> List[RAGEvidenceItem]:
        """
        Main retrieval entry point.

        Supports:
        - QueryAnalysis (preferred)
        - raw query string (fallback)

        Returns structured RAG evidence items.
        """
        self.connect()

        if isinstance(analysis_or_query, QueryAnalysis):
            analysis = analysis_or_query
            raw_query = analysis.normalized_query or analysis.raw_query
            query_text = self._build_retrieval_query_from_analysis(analysis)
        else:
            analysis = None
            raw_query = clean_text(analysis_or_query)
            query_text = self._build_retrieval_query_from_text(raw_query)

        k = top_k or TOP_K_RAG
        n_results = max(k * oversample_factor, k)

        query_embedding = self.embedder.encode([query_text], show_progress_bar=False).tolist()

        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=n_results,
        )

        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]
        ids = results.get("ids", [[]])[0]

        items: List[RAGEvidenceItem] = []
        for idx in range(len(documents)):
            doc_text = clean_text(documents[idx] or "")
            metadata = metadatas[idx] or {}
            distance = self._safe_float(distances[idx], default=999.0)
            similarity_score = self._distance_to_similarity(distance)

            if not doc_text:
                continue

            item = RAGEvidenceItem(
                kind=self._infer_kind_from_metadata(metadata),
                text=doc_text,
                score=similarity_score,
                document=self._resolve_document_name(metadata),
                chunk_id=self._resolve_chunk_id(ids, idx, metadata),
                page=self._extract_primary_page(metadata.get("pages")),
                title=self._resolve_title(metadata),
                metadata={
                    "doc_id": metadata.get("doc_id"),
                    "volume": metadata.get("volume"),
                    "card_id": metadata.get("card_id"),
                    "career": metadata.get("career"),
                    "section": metadata.get("section"),
                    "pages": metadata.get("pages"),
                    "raw_distance": distance,
                },
            )
            items.append(item)

        items = self._filter_and_rank_items(
            items=items,
            analysis=analysis,
            raw_query=raw_query,
            limit=k,
        )

        return items

    def retrieve_text_context(
        self,
        analysis_or_query: Union[QueryAnalysis, str],
        top_k: Optional[int] = None,
        max_chars: int = MAX_RAG_CONTEXT_CHARS,
    ) -> str:
        """
        Convenience method for prompt building / debug display.
        Converts retrieved chunks into a compact readable block.
        """
        items = self.retrieve(analysis_or_query=analysis_or_query, top_k=top_k)
        if not items:
            return ""

        blocks: List[str] = []
        for i, item in enumerate(items, start=1):
            meta = item.metadata or {}
            block = [
                f"[Chunk {i}]",
                f"Career: {meta.get('career') or 'N/A'}",
                f"Section: {meta.get('section') or 'N/A'}",
                f"Pages: {meta.get('pages') or 'N/A'}",
                f"Score: {item.score:.4f}",
                f"Content: {item.text}",
            ]
            blocks.append("\n".join(block))

        final_text = "\n\n".join(blocks)
        return final_text[:max_chars].strip()

    # ============================================================
    # Retrieval query building
    # ============================================================

    def _build_retrieval_query_from_analysis(self, analysis: QueryAnalysis) -> str:
        """
        Build a retrieval query that stays neutral and evidence-seeking.
        No hard pushing of careers. No biased boosting.
        """
        parts: List[str] = []

        if analysis.normalized_query:
            parts.append(analysis.normalized_query)

        entities = analysis.entities
        if entities.career:
            parts.append(entities.career)
        if entities.exam:
            parts.append(entities.exam)
        if entities.stream:
            parts.append(entities.stream)
        if entities.degree:
            parts.append(entities.degree)
        if entities.stage:
            parts.append(entities.stage)

        if entities.interests:
            parts.extend(entities.interests[:3])

        # Intent-aware neutral expansion
        intent = analysis.intent
        if intent == "exam_guidance":
            parts.extend(["exam guidance", "eligibility", "preparation path"])
        elif intent == "eligibility_check":
            parts.extend(["eligibility", "requirements", "qualification"])
        elif intent == "learning_path":
            parts.extend(["step by step", "roadmap", "learning path"])
        elif intent == "skills_guidance":
            parts.extend(["skills required", "skills", "career preparation"])
        elif intent in {"career_guidance", "career_recommendation"}:
            parts.extend(["career options", "career guidance", "opportunities"])

        return self._merge_query_parts(parts)

    def _build_retrieval_query_from_text(self, query: str) -> str:
        """
        Fallback query building for direct string usage.
        Keeps the user's wording first and only adds neutral support terms.
        """
        lowered = normalize_text(query)
        parts = [query]

        if "how to become" in lowered or "roadmap" in lowered:
            parts.extend(["learning path", "step by step", "preparation"])
        elif any(term in lowered for term in ["eligibility", "eligible", "requirements", "criteria"]):
            parts.extend(["eligibility", "requirements", "qualification"])
        elif "skills" in lowered or "skill" in lowered:
            parts.extend(["skills required", "career preparation"])
        else:
            parts.extend(["career guidance", "opportunities"])

        return self._merge_query_parts(parts)

    def _merge_query_parts(self, parts: Sequence[str]) -> str:
        seen = set()
        merged: List[str] = []

        for part in parts:
            cleaned = clean_text(part)
            norm = normalize_text(cleaned)
            if cleaned and norm not in seen:
                seen.add(norm)
                merged.append(cleaned)

        return " ".join(merged).strip()

    # ============================================================
    # Post-retrieval filtering / ranking
    # ============================================================

    def _filter_and_rank_items(
        self,
        items,
        analysis,
        raw_query,
        limit,
    ):
        """
        STRICT filtering to reduce noise.
        """ 

        filtered = []

        query_norm = normalize_text(raw_query)

        for item in items:
        # Strong filtering
            if item.score < RAG_MIN_SCORE:
                continue

            text_norm = normalize_text(item.text)
            meta = item.metadata or {}

            career_meta = normalize_text(str(meta.get("career") or ""))

            relevance = 0.0

        # Strong signal: direct query overlap
            if query_norm and query_norm in text_norm:
                relevance += 0.4

        # Entity match boost
            if analysis:
                entities = analysis.entities

                for field in [entities.career, entities.exam]:
                    if field:
                        val = normalize_text(field)
                        if val and (val in text_norm or val in career_meta):
                            relevance += 0.3

        # Weak content → discard
            if relevance < 0.15:
                continue

            item.score += relevance
            filtered.append(item)

    # fallback if too strict
        if not filtered:
            filtered = items[:limit]

        filtered.sort(key=lambda x: x.score, reverse=True)

        return filtered[:limit]

    def _compute_relevance_bonus(
        self,
        item: RAGEvidenceItem,
        analysis: Optional[QueryAnalysis],
        raw_query: str,
    ) -> float:
        """
        Small, neutral reranking bonus.
        This is NOT career boosting.
        It only rewards overlap with the actual user query/entities.
        """
        bonus = 0.0
        text_norm = normalize_text(item.text)
        meta = item.metadata or {}

        query_norm = normalize_text(raw_query)
        if query_norm and len(query_norm) > 3 and query_norm in text_norm:
            bonus += 0.10

        career_meta = normalize_text(str(meta.get("career") or ""))
        section_meta = normalize_text(str(meta.get("section") or ""))

        if analysis:
            entities = analysis.entities

            for candidate in [entities.career, entities.exam, entities.stream, entities.degree]:
                if candidate:
                    c_norm = normalize_text(candidate)
                    if c_norm and (c_norm in text_norm or c_norm in career_meta):
                        bonus += 0.08

            for interest in entities.interests[:3]:
                i_norm = normalize_text(interest)
                if i_norm and i_norm in text_norm:
                    bonus += 0.05

            # light section preference by intent, not hard filtering
            if analysis.intent == "skills_guidance" and "personality traits" in section_meta:
                bonus += 0.05
            if analysis.intent == "learning_path" and "pathway" in section_meta:
                bonus += 0.07
            if analysis.intent == "exam_guidance" and any(s in section_meta for s in ["description", "where will you study"]):
                bonus += 0.03

        return bonus

    # ============================================================
    # Metadata parsing helpers
    # ============================================================

    def _resolve_document_name(self, metadata: Dict[str, Any]) -> Optional[str]:
        doc_id = metadata.get("doc_id")
        volume = metadata.get("volume")
        if doc_id and volume:
            return f"{doc_id} (volume {volume})"
        if doc_id:
            return str(doc_id)
        return None

    def _resolve_chunk_id(
        self,
        ids: Sequence[str],
        idx: int,
        metadata: Dict[str, Any],
    ) -> Optional[str]:
        if idx < len(ids):
            return ids[idx]
        if metadata.get("card_id") and metadata.get("section"):
            return f"{metadata.get('card_id')}_{metadata.get('section')}"
        return None

    def _resolve_title(self, metadata: Dict[str, Any]) -> Optional[str]:
        career = metadata.get("career")
        section = metadata.get("section")
        if career and section:
            return f"{career} - {section}"
        if career:
            return str(career)
        if section:
            return str(section)
        return None

    def _extract_primary_page(self, pages_value: Any) -> Optional[int]:
        """
        Indexed metadata stores pages as str(...) in Chroma indexing.
        This method extracts the first page if possible.
        """
        if pages_value is None:
            return None

        if isinstance(pages_value, list) and pages_value:
            try:
                return int(pages_value[0])
            except (TypeError, ValueError):
                return None

        pages_text = str(pages_value).strip()
        if not pages_text:
            return None

        # handle strings like "[12, 13]" or "12"
        digits = []
        current = ""
        for ch in pages_text:
            if ch.isdigit():
                current += ch
            else:
                if current:
                    digits.append(current)
                    current = ""
        if current:
            digits.append(current)

        if digits:
            try:
                return int(digits[0])
            except ValueError:
                return None

        return None

    def _infer_kind_from_metadata(self, metadata: Dict[str, Any]) -> str:
        section = normalize_text(str(metadata.get("section") or ""))

        if "pathway" in section or "growth path" in section:
            return "learning_path"
        if "skills" in section or "personality traits" in section:
            return "skills"
        if "course fee" in section or "loans" in section or "scholarships" in section:
            return "general"
        if "where will you work" in section or "where will you study" in section:
            return "general"

        return "general"

    def _distance_to_similarity(self, distance: float) -> float:
        """
        Convert Chroma distance into a bounded similarity-style score.
        Lower distance is better.
        """
        if distance < 0:
            return 0.0

        score = 1.0 / (1.0 + distance)
        return round(score, 6)

    def _safe_float(self, value: Any, default: float = 0.0) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default


def retrieve_rag_evidence(
    analysis_or_query: Union[QueryAnalysis, str],
    top_k: Optional[int] = None,
) -> List[RAGEvidenceItem]:
    retriever = RAGRetriever()
    try:
        return retriever.retrieve(analysis_or_query=analysis_or_query, top_k=top_k)
    finally:
        retriever.close()