from __future__ import annotations

from collections import Counter
from typing import List, Optional, Sequence

from app.config.settings import (
    DEDUP_SIMILARITY_THRESHOLD,
    KG_WEIGHT,
    MAX_CONTEXT_LENGTH,
    RAG_WEIGHT,
)
from app.models.response_schema import (
    FusedEvidence,
    KGEvidenceItem,
    QueryAnalysis,
    RAGEvidenceItem,
)
from app.utils.helpers import clean_text, text_similarity, trim_text


class EvidenceFuser:
    """
    Merge KG and RAG evidence into one compact, ranked evidence package.

    Responsibilities:
    - combine KG and RAG evidence
    - remove repeated / near-duplicate evidence
    - prioritize KG as structured truth
    - keep RAG as supporting explanation
    - build compact merged context for LLM prompting

    Must NOT:
    - call retrievers
    - decide routing
    - call the LLM
    """

    def __init__(
        self,
        kg_weight: float = KG_WEIGHT,
        rag_weight: float = RAG_WEIGHT,
        dedup_similarity_threshold: float = DEDUP_SIMILARITY_THRESHOLD,
        max_context_length: int = MAX_CONTEXT_LENGTH,
    ) -> None:
        self.kg_weight = kg_weight
        self.rag_weight = rag_weight
        self.dedup_similarity_threshold = dedup_similarity_threshold
        self.max_context_length = max_context_length

    # ============================================================
    # Public API
    # ============================================================

    def fuse(
        self,
        kg_items: Optional[Sequence[KGEvidenceItem]] = None,
        rag_items: Optional[Sequence[RAGEvidenceItem]] = None,
        analysis: Optional[QueryAnalysis] = None,
    ) -> FusedEvidence:
        kg_items = list(kg_items or [])
        rag_items = list(rag_items or [])

        ranked_kg = self._rank_kg_items(kg_items, analysis=analysis)
        ranked_rag = self._rank_rag_items(rag_items, analysis=analysis)

        deduped_kg, deduped_rag = self._cross_deduplicate(ranked_kg, ranked_rag, analysis=analysis)

        top_careers = self._extract_top_careers(deduped_kg, deduped_rag)
        top_exams = self._extract_top_exams(deduped_kg, deduped_rag)
        top_skills = self._extract_top_skills(deduped_rag)

        merged_context = self._build_merged_context(
            kg_items=deduped_kg,
            rag_items=deduped_rag,
        )

        warnings: List[str] = []
        if not deduped_kg and not deduped_rag:
            warnings.append("No supporting evidence retrieved.")
        elif not deduped_kg:
            warnings.append("KG evidence unavailable; response relies on document evidence.")
        elif not deduped_rag:
            warnings.append("RAG evidence unavailable; response relies on structured KG facts.")

        return FusedEvidence(
            kg_items=deduped_kg,
            rag_items=deduped_rag,
            merged_context=merged_context,
            top_careers=top_careers,
            top_exams=top_exams,
            top_skills=top_skills,
            warnings=warnings,
            metadata={
                "kg_count": len(deduped_kg),
                "rag_count": len(deduped_rag),
                "kg_weight": self.kg_weight,
                "rag_weight": self.rag_weight,
                "dedup_similarity_threshold": self.dedup_similarity_threshold,
            },
        )

    # ============================================================
    # Ranking
    # ============================================================

    def _rank_kg_items(
        self,
        items: Sequence[KGEvidenceItem],
        analysis: Optional[QueryAnalysis] = None,
    ) -> List[KGEvidenceItem]:
        scored: List[tuple[KGEvidenceItem, float]] = []

        for item in items:
            score = float(item.confidence or 0.0) * self.kg_weight
            score += self._analysis_alignment_bonus_for_kg(item, analysis)
            scored.append((item, score))

        scored.sort(key=lambda pair: pair[1], reverse=True)
        return [item for item, _ in scored]

    def _rank_rag_items(
        self,
        items: Sequence[RAGEvidenceItem],
        analysis: Optional[QueryAnalysis] = None,
    ) -> List[RAGEvidenceItem]:
        scored: List[tuple[RAGEvidenceItem, float]] = []

        for item in items:
            score = float(item.score or 0.0) * self.rag_weight
            score += self._analysis_alignment_bonus_for_rag(item, analysis)
            scored.append((item, score))

        scored.sort(key=lambda pair: pair[1], reverse=True)
        return [item for item, _ in scored]

    def _analysis_alignment_bonus_for_kg(
        self,
        item: KGEvidenceItem,
        analysis: Optional[QueryAnalysis],
    ) -> float:
        if not analysis:
            return 0.0

        bonus = 0.0
        entities = analysis.entities

        if entities.stream and item.stream and entities.stream.lower() in item.stream.lower():
            bonus += 0.08
        if entities.career and item.career and entities.career.lower() in item.career.lower():
            bonus += 0.08
        if entities.exam and item.exam and entities.exam.lower() in item.exam.lower():
            bonus += 0.08
        if entities.degree and item.degree and entities.degree.lower() in item.degree.lower():
            bonus += 0.05

        return bonus

    def _analysis_alignment_bonus_for_rag(
        self,
        item: RAGEvidenceItem,
        analysis: Optional[QueryAnalysis],
    ) -> float:
        if not analysis:
            return 0.0

        bonus = 0.0
        entities = analysis.entities
        text_lower = item.text.lower()
        meta = item.metadata or {}

        for candidate in [
            entities.career,
            entities.exam,
            entities.stream,
            entities.degree,
        ]:
            if candidate and candidate.lower() in text_lower:
                bonus += 0.05

        career_meta = str(meta.get("career") or "").lower()
        if entities.career and entities.career.lower() in career_meta:
            bonus += 0.06

        section_meta = str(meta.get("section") or "").lower()
        if analysis.intent == "learning_path" and "path" in section_meta:
            bonus += 0.04
        if analysis.intent == "skills_guidance" and (
            "skills" in section_meta or "personality" in section_meta
        ):
            bonus += 0.04

        return bonus

    # ============================================================
    # Deduplication
    # ============================================================

    def _cross_deduplicate(
        self,
        kg_items: Sequence[KGEvidenceItem],
        rag_items: Sequence[RAGEvidenceItem],
        analysis: Optional[QueryAnalysis] = None,
    ) -> tuple[List[KGEvidenceItem], List[RAGEvidenceItem]]:
        """
        Keep all useful KG facts.
        Drop RAG chunks that are irrelevant to the current query focus
        or near-duplicates of KG facts.
        Then deduplicate inside each list.
        """
        deduped_kg = self._deduplicate_kg_items(kg_items)

        kg_reference_texts = [
            self._kg_item_to_text(item)
            for item in deduped_kg
            if self._kg_item_to_text(item)
        ]

        query_terms: List[str] = []
        if analysis:
            for term in [
                analysis.entities.career,
                analysis.entities.exam,
                analysis.entities.stream,
                analysis.entities.degree,
            ]:
                if term:
                    query_terms.append(term.lower().strip())

        filtered_rag: List[RAGEvidenceItem] = []

        for rag_item in rag_items:
            rag_text = self._rag_item_to_text(rag_item)
            if not rag_text:
                continue

            rag_lower = rag_text.lower()
            rag_meta = rag_item.metadata or {}
            rag_career = str(rag_meta.get("career") or "").lower()
            rag_section = str(rag_meta.get("section") or "").lower()

        # Relevance filter: only apply when we actually have meaningful query terms
            if query_terms:
                matches_query = any(
                    term and (term in rag_lower or term in rag_career or term in rag_section)
                    for term in query_terms
                )
                if not matches_query:
                    continue

            duplicate_of_kg = any(
                text_similarity(rag_text, kg_text) >= self.dedup_similarity_threshold
                for kg_text in kg_reference_texts
            )

            if not duplicate_of_kg:
                filtered_rag.append(rag_item)

        deduped_rag = self._deduplicate_rag_items(filtered_rag)
        return deduped_kg, deduped_rag

    def _deduplicate_kg_items(
        self,
        items: Sequence[KGEvidenceItem],
    ) -> List[KGEvidenceItem]:
        unique: List[KGEvidenceItem] = []

        for item in items:
            current_text = self._kg_item_to_text(item)
            if not current_text:
                continue

            is_duplicate = False
            for existing in unique:
                existing_text = self._kg_item_to_text(existing)
                if (
                    text_similarity(current_text, existing_text)
                    >= self.dedup_similarity_threshold
                ):
                    is_duplicate = True
                    break

            if not is_duplicate:
                unique.append(item)

        return unique

    def _deduplicate_rag_items(
        self,
        items: Sequence[RAGEvidenceItem],
    ) -> List[RAGEvidenceItem]:
        unique: List[RAGEvidenceItem] = []

        for item in items:
            current_text = self._rag_item_to_text(item)
            if not current_text:
                continue

            is_duplicate = False
            for existing in unique:
                existing_text = self._rag_item_to_text(existing)
                if (
                    text_similarity(current_text, existing_text)
                    >= self.dedup_similarity_threshold
                ):
                    is_duplicate = True
                    break

            if not is_duplicate:
                unique.append(item)

        return unique

    # ============================================================
    # Summary extraction
    # ============================================================

    def _extract_top_careers(
        self,
        kg_items: Sequence[KGEvidenceItem],
        rag_items: Sequence[RAGEvidenceItem],
        top_n: int = 6,
    ) -> List[str]:
        counter: Counter[str] = Counter()

        for item in kg_items:
            if item.career:
                counter[clean_text(item.career)] += 3

        for item in rag_items:
            career = clean_text(str((item.metadata or {}).get("career") or ""))
            if career:
                counter[career] += 1

        return [name for name, _ in counter.most_common(top_n)]

    def _extract_top_exams(
        self,
        kg_items: Sequence[KGEvidenceItem],
        rag_items: Sequence[RAGEvidenceItem],
        top_n: int = 5,
    ) -> List[str]:
        counter: Counter[str] = Counter()

        for item in kg_items:
            if item.exam:
                counter[clean_text(item.exam)] += 3

        for item in rag_items:
            text = item.text.lower()
            for exam_name in ["upsc", "ias", "ips", "neet", "jee", "gate", "cat", "clat", "ssc", "rrb", "tnpsc"]:
                if exam_name in text:
                    counter[exam_name.upper() if len(exam_name) <= 4 else exam_name.title()] += 1

        return [name for name, _ in counter.most_common(top_n)]

    def _extract_top_skills(
        self,
        rag_items: Sequence[RAGEvidenceItem],
        top_n: int = 8,
    ) -> List[str]:
        """
        Lightweight extraction from RAG text/section names.
        No fake NLP. Just useful summary hints.
        """
        counter: Counter[str] = Counter()
        skill_terms = [
            "communication",
            "problem solving",
            "leadership",
            "analytical thinking",
            "creativity",
            "teamwork",
            "technical skills",
            "coding",
            "mathematics",
            "biology",
            "research",
            "decision making",
            "time management",
            "critical thinking",
        ]

        for item in rag_items:
            text_lower = item.text.lower()
            for term in skill_terms:
                if term in text_lower:
                    counter[term] += 1

        return [name for name, _ in counter.most_common(top_n)]

    # ============================================================
    # Context building
    # ============================================================

    def _build_merged_context(
        self,
        kg_items: Sequence[KGEvidenceItem],
        rag_items: Sequence[RAGEvidenceItem],
    ) -> str:
        blocks: List[str] = []

        if kg_items:
            blocks.append("[KNOWLEDGE GRAPH FACTS]")
            for idx, item in enumerate(kg_items, start=1):
                blocks.append(f"{idx}. {self._kg_item_to_text(item)}")

        if rag_items:
            if blocks:
                blocks.append("")
            blocks.append("[DOCUMENT EVIDENCE]")
            for idx, item in enumerate(rag_items, start=1):
                title = item.title or f"Chunk {idx}"
                content = self._rag_item_to_text(item)
                blocks.append(f"{idx}. {title}: {content}")

        merged = "\n".join(blocks).strip()
        return trim_text(merged, max_chars=self.max_context_length)

    # ============================================================
    # Text serialization helpers
    # ============================================================

    def _kg_item_to_text(self, item: KGEvidenceItem) -> str:
        title = clean_text(item.title or "")
        content = clean_text(item.content or "")

        if title and content:
            return f"{title}: {content}"
        return title or content

    def _rag_item_to_text(self, item: RAGEvidenceItem) -> str:
        return clean_text(item.text or "")


def fuse_evidence(
    kg_items: Optional[Sequence[KGEvidenceItem]] = None,
    rag_items: Optional[Sequence[RAGEvidenceItem]] = None,
    analysis: Optional[QueryAnalysis] = None,
) -> FusedEvidence:
    fuser = EvidenceFuser()
    return fuser.fuse(
        kg_items=kg_items,
        rag_items=rag_items,
        analysis=analysis,
    )