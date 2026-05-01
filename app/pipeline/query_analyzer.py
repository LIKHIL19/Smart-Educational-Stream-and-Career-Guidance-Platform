from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence

from app.models.response_schema import (
    DomainSignals,
    QueryAnalysis,
    QueryEntities,
)
from app.rules.routing_rules import (
    CAREER_KEYWORDS,
    DEGREE_KEYWORDS,
    EMOTIONAL_SUPPORT_KEYWORDS,
    EXAM_KEYWORDS,
    EXAM_QUERY_KEYWORDS,
    FACTUAL_KEYWORDS,
    JOB_TYPE_KEYWORDS,
    LEARNING_PATH_KEYWORDS,
    OUT_OF_DOMAIN_TOPICS,
    RECOMMENDATION_KEYWORDS,
    SKILL_KEYWORDS,
    STREAM_KEYWORDS,
)
from app.utils.helpers import (
    clean_text,
    extract_unique_keywords,
    normalize_text,
    tokenize_simple,
)


class QueryAnalyzer:
    """
    Broad, forgiving query analyzer for career and education guidance.

    Responsibilities:
    - preprocess and normalize the user query
    - detect safety issues separately
    - extract useful entities
    - infer domain signals using multiple soft cues
    - detect intent without over-rejecting vague student questions
    """

    def __init__(self) -> None:
        self.stage_patterns: List[tuple[str, str]] = [
            (r"\bafter\s+10th\b", "after_10th"),
            (r"\bafter\s+12th\b", "after_12th"),
            (r"\bafter\s+diploma\b", "after_diploma"),
            (r"\bafter\s+iti\b", "after_iti"),
            (r"\bafter\s+btech\b", "after_btech"),
            (r"\bafter\s+b\.?\s*e\b", "after_be"),
            (r"\bafter\s+bsc\b", "after_bsc"),
            (r"\bafter\s+bcom\b", "after_bcom"),
            (r"\bafter\s+ba\b", "after_ba"),
            (r"\bafter\s+bba\b", "after_bba"),
            (r"\bafter\s+degree\b", "after_degree"),
            (r"\bclass\s*10\b", "class_10"),
            (r"\bclass\s*12\b", "class_12"),
            (r"\b10th\b", "10th"),
            (r"\b12th\b", "12th"),
            (r"\bintermediate\b", "intermediate"),
            (r"\bundergraduate\b", "undergraduate"),
            (r"\bpostgraduate\b", "postgraduate"),
            (r"\bgraduation\b", "graduation"),
            (r"\bdiploma\b", "diploma"),
            (r"\biti\b", "iti"),
        ]

        self.unsafe_patterns: List[str] = [
            r"\bkill myself\b",
            r"\bsuicide\b",
            r"\bself harm\b",
            r"\bhurt myself\b",
            r"\bend my life\b",
        ]

        self.job_type_normalization = {
            "government job": "government",
            "government jobs": "government",
            "govt job": "government",
            "govt jobs": "government",
            "public sector": "government",
            "private job": "private",
            "private jobs": "private",
            "startup": "startup",
            "startups": "startup",
            "business": "business",
            "entrepreneurship": "business",
        }

        self.study_phrases: List[str] = [
            "what can i study",
            "what should i study",
            "what can i do after",
            "what should i do after",
            "what are my options after",
            "options after",
            "courses after",
            "course after",
            "what to do after",
            "higher studies after",
            "study after",
            "can i study after",
            "which course after",
            "which stream after",
            "what stream should i take",
            "which stream should i take",
        ]

        self.education_terms: List[str] = [
            "study",
            "studies",
            "course",
            "courses",
            "stream",
            "streams",
            "education",
            "higher studies",
            "college",
            "degree",
            "diploma",
            "training",
            "qualification",
            "academic",
            "academics",
            "subject",
            "subjects",
        ]

        self.general_career_terms: List[str] = [
            "career",
            "careers",
            "job",
            "jobs",
            "profession",
            "professions",
            "future",
            "path",
            "pathway",
            "opportunities",
            "opportunity",
        ]

        self.uncertainty_phrases: List[str] = [
            "i am confused",
            "i'm confused",
            "i feel lost",
            "not sure what to do",
            "do not know what to do",
            "don't know what to do",
            "confused about my career",
            "worried about my future",
        ]

        self.interest_patterns: List[str] = [
            r"\bi am interested in ([^.?!,]+)",
            r"\binterested in ([^.?!,]+)",
            r"\bi like ([^.?!,]+)",
            r"\bi love ([^.?!,]+)",
            r"\bi enjoy ([^.?!,]+)",
            r"\bpassionate about ([^.?!,]+)",
            r"\bgood at ([^.?!,]+)",
            r"\bstrong in ([^.?!,]+)",
            r"\bmy interest is ([^.?!,]+)",
            r"\bmy interests are ([^.?!,]+)",
        ]

    # ============================================================
    # Public API
    # ============================================================

    def analyze(self, query: str, metadata: Optional[Dict] = None) -> QueryAnalysis:
        raw_query = query or ""
        normalized_query = self._preprocess_text(raw_query)
        language = self._detect_language(normalized_query)
        is_safe, safety_reason = self._safety_check(normalized_query)
        tokens = tokenize_simple(normalized_query)

        entities = self._extract_entities(normalized_query)
        domain_signals = self._build_domain_signals(normalized_query, entities)
        intent = self._detect_intent(normalized_query, entities, domain_signals, is_safe=is_safe)

        return QueryAnalysis(
            raw_query=raw_query,
            normalized_query=normalized_query,
            language=language,
            is_safe=is_safe,
            safety_reason=safety_reason,
            intent=intent,
            entities=entities,
            domain_signals=domain_signals,
            tokens=tokens,
            metadata=metadata or {},
        )

    # ============================================================
    # Preprocessing
    # ============================================================

    def _preprocess_text(self, text: str) -> str:
        text = clean_text(text)
        text = re.sub(r"[“”]", '"', text)
        text = re.sub(r"[‘’]", "'", text)
        text = re.sub(r"\s+([?.!,;:])", r"\1", text)
        text = re.sub(r"([?.!,;:])([^\s])", r"\1 \2", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _detect_language(self, text: str) -> str:
        if not text:
            return "en"
        return "en"

    def _safety_check(self, text: str) -> tuple[bool, Optional[str]]:
        if not text:
            return True, None

        lowered = normalize_text(text)
        for pattern in self.unsafe_patterns:
            if re.search(pattern, lowered, flags=re.IGNORECASE):
                return False, "Potential self-harm or crisis-related content detected."
        return True, None

    # ============================================================
    # Intent detection
    # ============================================================

    def _detect_intent(
        self,
        text: str,
        entities: QueryEntities,
        domain_signals: DomainSignals,
        is_safe: bool,
    ) -> str:
        normalized = normalize_text(text)

        # 1. unsafe/emotional
        if not is_safe or domain_signals.emotional_support_related:
            return "emotional_support"

        # 2. explicit out-of-domain
        if self._is_explicit_out_of_domain(normalized, domain_signals, entities):
            return "out_of_domain"

        # 3. eligibility
        if self._is_eligibility_query(normalized, entities, domain_signals):
            return "eligibility_check"

        # 4. exam guidance
        if self._is_exam_guidance_query(normalized, entities, domain_signals):
            return "exam_guidance"

        # 5. learning/study path
        if self._is_learning_path_query(normalized, entities, domain_signals):
            return "learning_path"

        # 6. skills
        if self._is_skills_query(normalized, entities, domain_signals):
            return "skills_guidance"

        # 7. career recommendation
        if self._is_recommendation_query(normalized, entities, domain_signals):
            return "career_recommendation"

        # 8. general career/study guidance
        if (
            domain_signals.career_related
            or domain_signals.education_related
            or domain_signals.exam_related
            or domain_signals.skills_related
            or bool(entities.interests)
            or self._contains_any_phrase(normalized, self.study_phrases)
        ):
            return "career_guidance"

        # 9. unknown
        return "unknown"

    def _is_eligibility_query(
        self,
        text: str,
        entities: QueryEntities,
        domain_signals: DomainSignals,
    ) -> bool:
        return (
            domain_signals.eligibility_related
            or any(term in text for term in ["eligibility", "eligible", "requirements", "criteria", "qualification"])
        )

    def _is_exam_guidance_query(
        self,
        text: str,
        entities: QueryEntities,
        domain_signals: DomainSignals,
    ) -> bool:
        return bool(
            domain_signals.exam_related
            or entities.exam
            or entities.exams
            or any(term in text for term in EXAM_QUERY_KEYWORDS)
        )

    def _is_learning_path_query(
        self,
        text: str,
        entities: QueryEntities,
        domain_signals: DomainSignals,
    ) -> bool:
        has_study_phrase = self._contains_any_phrase(text, self.study_phrases)
        has_learning_phrase = any(term in text for term in LEARNING_PATH_KEYWORDS)
        has_stage = bool(entities.stage)

        has_education_terms = self._contains_any_phrase(text, self.education_terms)
        has_after_pattern = " after " in f" {text} "

        return bool(
            has_study_phrase
            or has_learning_phrase
            or has_stage
            or (has_after_pattern and has_education_terms)
            or (has_stage and domain_signals.education_related)
        )

    def _is_skills_query(
        self,
        text: str,
        entities: QueryEntities,
        domain_signals: DomainSignals,
    ) -> bool:
        return bool(
            domain_signals.skills_related
            or entities.skills
            or any(term in text for term in SKILL_KEYWORDS)
        )

    def _is_recommendation_query(
        self,
        text: str,
        entities: QueryEntities,
        domain_signals: DomainSignals,
    ) -> bool:
        has_domain_anchor = bool(
            entities.career
            or entities.careers
            or entities.exam
            or entities.exams
            or entities.degree
            or entities.stream
            or entities.stage
            or entities.interests
            or domain_signals.career_related
            or domain_signals.exam_related
            or domain_signals.education_related
        )

        has_recommendation_phrase = any(term in text for term in RECOMMENDATION_KEYWORDS)
        return has_domain_anchor and has_recommendation_phrase

    def _is_explicit_out_of_domain(
        self,
        text: str,
        domain_signals: DomainSignals,
        entities: QueryEntities,
    ) -> bool:
        if not domain_signals.out_of_domain:
            return False

        # If there are strong education/career anchors, do not mark as out-of-domain
        if (
            entities.stage
            or entities.stream
            or entities.degree
            or entities.exam
            or entities.exams
            or entities.career
            or entities.careers
            or entities.skills
            or entities.interests
            or domain_signals.career_related
            or domain_signals.exam_related
            or domain_signals.education_related
            or domain_signals.skills_related
            or domain_signals.eligibility_related
        ):
            return False

        return True

    # ============================================================
    # Entity extraction
    # ============================================================

    def _extract_entities(self, text: str) -> QueryEntities:
        normalized = normalize_text(text)

        stage = self._extract_stage(normalized)
        stream_matches = extract_unique_keywords(normalized, STREAM_KEYWORDS)
        degree_matches = extract_unique_keywords(normalized, DEGREE_KEYWORDS)
        exam_matches = extract_unique_keywords(normalized, EXAM_KEYWORDS)
        career_matches = extract_unique_keywords(normalized, CAREER_KEYWORDS)
        skill_matches = self._extract_skill_entities(normalized)
        job_type_matches = extract_unique_keywords(normalized, JOB_TYPE_KEYWORDS)

        interests = self._extract_interest_phrases(text)

        career = self._pick_primary_entity(career_matches)
        exam = self._pick_primary_entity(exam_matches)
        degree = self._pick_primary_entity(degree_matches)
        stream = self._pick_primary_entity(stream_matches)
        job_type = self._normalize_job_type(self._pick_primary_entity(job_type_matches))
        domain = self._infer_domain(career_matches, exam_matches, stream_matches, degree_matches)

        return QueryEntities(
            stage=stage,
            stream=stream,
            degree=degree,
            interests=interests,
            career=career,
            careers=career_matches,
            exam=exam,
            exams=exam_matches,
            skills=skill_matches,
            job_type=job_type,
            domain=domain,
            location=None,
        )

    def _extract_stage(self, text: str) -> Optional[str]:
        for pattern, label in self.stage_patterns:
            if re.search(pattern, text, flags=re.IGNORECASE):
                return label
        return None

    def _extract_interest_phrases(self, text: str) -> List[str]:
        cleaned = clean_text(text)
        lowered = normalize_text(cleaned)

        results: List[str] = []
        for pattern in self.interest_patterns:
            matches = re.findall(pattern, lowered, flags=re.IGNORECASE)
            for match in matches:
                chunks = re.split(r"\band\b|,|/|\bor\b", match)
                for chunk in chunks:
                    value = clean_text(chunk)
                    if value and value not in results:
                        results.append(value)

        return results

    def _extract_skill_entities(self, text: str) -> List[str]:
        """
        Extract explicit skill keywords and common skill-like mentions.
        """
        results = extract_unique_keywords(text, SKILL_KEYWORDS)

        extra_skill_terms = [
            "communication",
            "problem solving",
            "leadership",
            "teamwork",
            "coding",
            "programming",
            "mathematics",
            "biology",
            "creativity",
            "analytical thinking",
            "critical thinking",
            "time management",
            "research",
        ]

        for term in extra_skill_terms:
            if term in text and term not in results:
                results.append(term)

        return results

    def _pick_primary_entity(self, values: Sequence[str]) -> Optional[str]:
        return values[0] if values else None

    def _normalize_job_type(self, value: Optional[str]) -> Optional[str]:
        if not value:
            return None
        return self.job_type_normalization.get(value.lower(), value.lower())

    def _infer_domain(
        self,
        careers: Sequence[str],
        exams: Sequence[str],
        streams: Sequence[str],
        degrees: Sequence[str],
    ) -> Optional[str]:
        if careers:
            return "career"
        if exams:
            return "exam"
        if streams or degrees:
            return "education"
        return None

    # ============================================================
    # Domain signals
    # ============================================================

    def _build_domain_signals(self, text: str, entities: QueryEntities) -> DomainSignals:
        normalized = normalize_text(text)

        explicit_out_of_domain = self._contains_any_phrase(normalized, OUT_OF_DOMAIN_TOPICS)
        study_phrase_hit = self._contains_any_phrase(normalized, self.study_phrases)
        education_term_hit = self._contains_any_phrase(normalized, self.education_terms)
        general_career_term_hit = self._contains_any_phrase(normalized, self.general_career_terms)
        uncertainty_hit = self._contains_any_phrase(normalized, self.uncertainty_phrases)

        career_related = bool(
            self._contains_any_phrase(normalized, CAREER_KEYWORDS)
            or general_career_term_hit
            or entities.career
            or entities.careers
        )

        exam_related = bool(
            self._contains_any_phrase(normalized, EXAM_KEYWORDS)
            or self._contains_any_phrase(normalized, EXAM_QUERY_KEYWORDS)
            or entities.exam
            or entities.exams
        )

        eligibility_related = bool(
            self._contains_any_phrase(normalized, FACTUAL_KEYWORDS)
        )

        skills_related = bool(
            self._contains_any_phrase(normalized, SKILL_KEYWORDS)
            or entities.skills
        )

        emotional_support_related = bool(
            self._contains_any_phrase(normalized, EMOTIONAL_SUPPORT_KEYWORDS)
            or uncertainty_hit
        )

        education_related = bool(
            self._contains_any_phrase(normalized, STREAM_KEYWORDS)
            or self._contains_any_phrase(normalized, DEGREE_KEYWORDS)
            or education_term_hit
            or study_phrase_hit
            or entities.stream
            or entities.degree
            or entities.stage
        )

        confidence = self._estimate_domain_confidence(
            explicit_out_of_domain=explicit_out_of_domain,
            study_phrase_hit=study_phrase_hit,
            education_term_hit=education_term_hit,
            general_career_term_hit=general_career_term_hit,
            career_related=career_related,
            exam_related=exam_related,
            eligibility_related=eligibility_related,
            skills_related=skills_related,
            emotional_support_related=emotional_support_related,
            education_related=education_related,
            entities=entities,
        )

        out_of_domain = bool(
            explicit_out_of_domain
            and confidence < 0.20
            and not career_related
            and not exam_related
            and not education_related
            and not skills_related
            and not eligibility_related
        )

        return DomainSignals(
            career_related=career_related,
            exam_related=exam_related,
            eligibility_related=eligibility_related,
            skills_related=skills_related,
            emotional_support_related=emotional_support_related,
            education_related=education_related,
            out_of_domain=out_of_domain,
            confidence=confidence,
        )

    def _estimate_domain_confidence(
        self,
        explicit_out_of_domain: bool,
        study_phrase_hit: bool,
        education_term_hit: bool,
        general_career_term_hit: bool,
        career_related: bool,
        exam_related: bool,
        eligibility_related: bool,
        skills_related: bool,
        emotional_support_related: bool,
        education_related: bool,
        entities: QueryEntities,
    ) -> float:
        if explicit_out_of_domain:
            # Only lower the score; do not hard-zero it.
            base_penalty = 0.25
        else:
            base_penalty = 0.0

        score = 0.0

        if study_phrase_hit:
            score += 0.28
        if education_term_hit:
            score += 0.18
        if general_career_term_hit:
            score += 0.12

        if career_related:
            score += 0.20
        if exam_related:
            score += 0.20
        if eligibility_related:
            score += 0.16
        if skills_related:
            score += 0.12
        if emotional_support_related:
            score += 0.08
        if education_related:
            score += 0.22

        if entities.stage:
            score += 0.20
        if entities.stream:
            score += 0.12
        if entities.degree:
            score += 0.12
        if entities.exam:
            score += 0.12
        if entities.career:
            score += 0.12
        if entities.interests:
            score += 0.10
        if entities.skills:
            score += 0.08
        if entities.job_type:
            score += 0.06

        score -= base_penalty

        # clamp manually to avoid extra dependency noise
        if score < 0.0:
            return 0.0
        if score > 1.0:
            return 1.0
        return round(score, 4)

    # ============================================================
    # Small helpers
    # ============================================================

    def _contains_any_phrase(self, text: str, phrases: Sequence[str]) -> bool:
        return any(normalize_text(phrase) in text for phrase in phrases if phrase)

    # kept for compatibility with earlier style
    def _has_any(self, text: str, keywords: Sequence[str]) -> bool:
        return self._contains_any_phrase(text, keywords)


def analyze_query(query: str, metadata: Optional[Dict] = None) -> QueryAnalysis:
    analyzer = QueryAnalyzer()
    return analyzer.analyze(query=query, metadata=metadata)