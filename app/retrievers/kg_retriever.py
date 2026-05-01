from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Union

from neo4j import GraphDatabase
from neo4j.exceptions import Neo4jError

from app.config.settings import (
    KG_MAX_RESULTS,
    NEO4J_DATABASE,
    NEO4J_PASSWORD,
    NEO4J_URI,
    NEO4J_USER,
)
from app.models.response_schema import (
    KGEvidenceItem,
    QueryAnalysis,
    QueryEntities,
)
from app.utils.helpers import clean_text, deduplicate_texts, normalize_text


class KGRetriever:
    """
    Knowledge Graph retriever for structured factual evidence.

    Responsibilities:
    - connect to Neo4j
    - accept structured query information
    - retrieve symbolic facts supported by the graph
    - return structured KG evidence items

    Must NOT:
    - rank careers using hand-written boosting
    - generate long final answers
    - decide whether KG should be used
    """

    def __init__(self) -> None:
        self.driver = GraphDatabase.driver(
            NEO4J_URI,
            auth=(NEO4J_USER, NEO4J_PASSWORD),
        )
        self.database = NEO4J_DATABASE

    # ============================================================
    # Lifecycle
    # ============================================================

    def close(self) -> None:
        if self.driver:
            self.driver.close()

    # ============================================================
    # Public API
    # ============================================================

    def retrieve(
        self,
        analysis_or_query: Union[QueryAnalysis, str],
        max_results: Optional[int] = None,
    ) -> List[KGEvidenceItem]:
        """
        Main retrieval entry point.

        Supports either:
        - QueryAnalysis (preferred)
        - raw query string (fallback mode)
        """
        if isinstance(analysis_or_query, QueryAnalysis):
            analysis = analysis_or_query
        else:
            analysis = self._build_minimal_analysis_from_text(analysis_or_query)

        limit = max_results or KG_MAX_RESULTS
        entities = analysis.entities

        evidence: List[KGEvidenceItem] = []

        has_specific_exam = bool(entities.exam or entities.exams)
        has_specific_career = bool(entities.career or entities.careers)
        has_specific_focus = has_specific_exam or has_specific_career

    # 1. Stream evidence
        if entities.stream:
            evidence.extend(self.get_careers_by_stream(entities.stream, limit=limit))
            evidence.extend(self.get_subjects_by_stream(entities.stream, limit=limit))

    # 2. Stage evidence only when there is NO specific exam/career target
        stage_value = self._resolve_stage_value(entities)
        if stage_value and not has_specific_focus:
            evidence.extend(self.get_streams_by_stage(stage_value, limit=min(limit, 5)))

    # 3. Exam-focused evidence
        if entities.exam:
            evidence.extend(self.get_exam_by_name(entities.exam, limit=limit))

        for exam_name in entities.exams:
            if entities.exam and normalize_text(exam_name) == normalize_text(entities.exam):
                continue
            evidence.extend(self.get_exam_by_name(exam_name, limit=limit))

    # 4. Career-focused evidence
        if entities.career:
            evidence.extend(self.get_career_groups(entities.career, limit=limit))
            evidence.extend(self.get_related_careers(entities.career, limit=limit))

        for career_name in entities.careers:
            if entities.career and normalize_text(career_name) == normalize_text(entities.career):
                continue
            evidence.extend(self.get_career_groups(career_name, limit=limit))
            evidence.extend(self.get_related_careers(career_name, limit=limit))

    # 5. Degree fallback only when there is no specific exam/career and no explicit stage
    # Keep this narrow to avoid reintroducing generic stage spam.
        if entities.degree and not stage_value and not has_specific_focus:
            inferred_stage = self._map_degree_to_stage(entities.degree)
            if inferred_stage:
                evidence.extend(self.get_streams_by_stage(inferred_stage, limit=min(limit, 5)))

        return self._deduplicate_evidence(evidence)

    def retrieve_text_context(
        self,
        analysis_or_query: Union[QueryAnalysis, str],
        max_chars: int = 1800,
    ) -> str:
        """
        Convenience method for legacy/debug usage.
        Converts KG evidence into a compact text block.
        """
        items = self.retrieve(analysis_or_query=analysis_or_query)
        if not items:
            return ""

        lines: List[str] = []
        for item in items:
            parts = [item.title.strip()] if item.title else []
            if item.content:
                parts.append(item.content.strip())
            line = ": ".join([p for p in parts if p])
            if line:
                lines.append(line)

        compact = "\n".join(deduplicate_texts(lines, similarity_threshold=0.92))
        return clean_text(compact)[:max_chars]

    # ============================================================
    # Query handlers
    # ============================================================

    def get_streams_by_stage(self, stage: str, limit: int = 10) -> List[KGEvidenceItem]:
        query = """
        MATCH (s:Stage)-[:HAS_STREAM]->(st:Stream)
        WHERE toLower(s.stage_id) = toLower($stage)
           OR toLower(coalesce(s.stage_name, '')) CONTAINS toLower($stage)
        RETURN s.stage_id AS stage_id,
               coalesce(s.stage_name, s.stage_id) AS stage_name,
               st.stream_id AS stream_id,
               coalesce(st.stream_name, st.stream_id) AS stream_name
        ORDER BY stream_name
        LIMIT $limit
        """
        records = self._run_query(query, {"stage": stage, "limit": limit})
        items: List[KGEvidenceItem] = []

        for r in records:
            items.append(
                KGEvidenceItem(
                    kind="stream",
                    title=f"Stage {r['stage_name']} has stream",
                    content=f"{r['stream_name']}",
                    confidence=1.0,
                    stream=r["stream_name"],
                    metadata={
                        "stage_id": r["stage_id"],
                        "stream_id": r["stream_id"],
                        "relation": "HAS_STREAM",
                    },
                )
            )
        return items

    def get_careers_by_stream(self, stream_name: str, limit: int = 10) -> List[KGEvidenceItem]:
        query = """
        MATCH (st:Stream)-[:IN_GROUP]->(g:StreamGroup)
        MATCH (c:Career)-[:RELATED_TO_GROUP]->(g)
        WHERE toLower(coalesce(st.stream_name, '')) CONTAINS toLower($stream_name)
           OR toLower(st.stream_id) = toLower($stream_name)
        RETURN st.stream_id AS stream_id,
               coalesce(st.stream_name, st.stream_id) AS stream_name,
               g.group_id AS group_id,
               g.group_name AS group_name,
               c.career_id AS career_id,
               coalesce(c.career_name, c.career_id) AS career_name
        ORDER BY career_name
        LIMIT $limit
        """
        records = self._run_query(query, {"stream_name": stream_name, "limit": limit})
        items: List[KGEvidenceItem] = []

        for r in records:
            items.append(
                KGEvidenceItem(
                    kind="career",
                    title=f"Stream {r['stream_name']} connects to career group {r['group_name']}",
                    content=f"{r['career_name']}",
                    confidence=1.0,
                    career=r["career_name"],
                    stream=r["stream_name"],
                    metadata={
                        "career_id": r["career_id"],
                        "stream_id": r["stream_id"],
                        "group_id": r["group_id"],
                        "group_name": r["group_name"],
                        "relation_path": ["IN_GROUP", "RELATED_TO_GROUP"],
                    },
                )
            )
        return items

    def get_subjects_by_stream(self, stream_name: str, limit: int = 10) -> List[KGEvidenceItem]:
        query = """
        MATCH (st:Stream)-[r:REQUIRES_SUBJECT]->(sub:Subject)
        WHERE toLower(coalesce(st.stream_name, '')) CONTAINS toLower($stream_name)
           OR toLower(st.stream_id) = toLower($stream_name)
        RETURN st.stream_id AS stream_id,
               coalesce(st.stream_name, st.stream_id) AS stream_name,
               sub.subject_name AS subject_name,
               r.requirement_level AS requirement_level,
               r.min_level AS min_level,
               r.notes AS notes
        ORDER BY subject_name
        LIMIT $limit
        """
        records = self._run_query(query, {"stream_name": stream_name, "limit": limit})
        items: List[KGEvidenceItem] = []

        for r in records:
            details = [r["subject_name"]]
            if r.get("requirement_level"):
                details.append(f"requirement level: {r['requirement_level']}")
            if r.get("min_level"):
                details.append(f"minimum level: {r['min_level']}")
            if r.get("notes"):
                details.append(f"notes: {r['notes']}")

            items.append(
                KGEvidenceItem(
                    kind="stream",
                    title=f"Stream {r['stream_name']} requires subject",
                    content=" | ".join(details),
                    confidence=1.0,
                    stream=r["stream_name"],
                    metadata={
                        "stream_id": r["stream_id"],
                        "subject_name": r["subject_name"],
                        "relation": "REQUIRES_SUBJECT",
                    },
                )
            )
        return items

    def get_exams_by_stage(self, stage: str, limit: int = 10) -> List[KGEvidenceItem]:
        query = """
        MATCH (s:Stage)-[:HAS_EXAM]->(e:Exam)
        WHERE toLower(s.stage_id) = toLower($stage)
           OR toLower(coalesce(s.stage_name, '')) CONTAINS toLower($stage)
        RETURN s.stage_id AS stage_id,
               coalesce(s.stage_name, s.stage_id) AS stage_name,
               e.exam_id AS exam_id,
               coalesce(e.exam_name, e.exam_id) AS exam_name
        ORDER BY exam_name
        LIMIT $limit
        """
        records = self._run_query(query, {"stage": stage, "limit": limit})
        items: List[KGEvidenceItem] = []

        for r in records:
            items.append(
                KGEvidenceItem(
                    kind="exam",
                    title=f"Stage {r['stage_name']} has exam",
                    content=f"{r['exam_name']}",
                    confidence=1.0,
                    exam=r["exam_name"],
                    metadata={
                        "stage_id": r["stage_id"],
                        "exam_id": r["exam_id"],
                        "relation": "HAS_EXAM",
                    },
                )
            )
        return items

    def get_exam_by_name(self, exam_name: str, limit: int = 10) -> List[KGEvidenceItem]:
        query = """
        MATCH (s:Stage)-[:HAS_EXAM]->(e:Exam)
        WHERE toLower(coalesce(e.exam_name, '')) CONTAINS toLower($exam_name)
           OR toLower(e.exam_id) CONTAINS toLower($exam_name)
        RETURN e.exam_id AS exam_id,
               coalesce(e.exam_name, e.exam_id) AS exam_name,
               s.stage_id AS stage_id,
               coalesce(s.stage_name, s.stage_id) AS stage_name
        ORDER BY exam_name
        LIMIT $limit
        """
        records = self._run_query(query, {"exam_name": exam_name, "limit": limit})
        items: List[KGEvidenceItem] = []

        for r in records:
            items.append(
                KGEvidenceItem(
                    kind="exam",
                    title=f"Exam {r['exam_name']} is linked to stage",
                    content=f"{r['stage_name']}",
                    confidence=1.0,
                    exam=r["exam_name"],
                    metadata={
                        "exam_id": r["exam_id"],
                        "stage_id": r["stage_id"],
                        "relation": "HAS_EXAM",
                    },
                )
            )
        return items

    def get_gov_jobs_by_stage(self, stage: str, limit: int = 10) -> List[KGEvidenceItem]:
        query = """
        MATCH (s:Stage)-[:HAS_GOV_JOB]->(j:GovJob)
        WHERE toLower(s.stage_id) = toLower($stage)
           OR toLower(coalesce(s.stage_name, '')) CONTAINS toLower($stage)
        RETURN s.stage_id AS stage_id,
               coalesce(s.stage_name, s.stage_id) AS stage_name,
               j.job_id AS job_id,
               coalesce(j.job_name, j.job_id) AS job_name
        ORDER BY job_name
        LIMIT $limit
        """
        records = self._run_query(query, {"stage": stage, "limit": limit})
        items: List[KGEvidenceItem] = []

        for r in records:
            items.append(
                KGEvidenceItem(
                    kind="career",
                    title=f"Stage {r['stage_name']} has government job path",
                    content=f"{r['job_name']}",
                    confidence=1.0,
                    metadata={
                        "stage_id": r["stage_id"],
                        "job_id": r["job_id"],
                        "relation": "HAS_GOV_JOB",
                    },
                )
            )
        return items

    def get_career_groups(self, career_name: str, limit: int = 10) -> List[KGEvidenceItem]:
        query = """
        MATCH (c:Career)-[:RELATED_TO_GROUP]->(g:StreamGroup)
        WHERE toLower(coalesce(c.career_name, '')) CONTAINS toLower($career_name)
           OR toLower(c.career_id) CONTAINS toLower($career_name)
        RETURN c.career_id AS career_id,
               coalesce(c.career_name, c.career_id) AS career_name,
               g.group_id AS group_id,
               g.group_name AS group_name
        ORDER BY group_name
        LIMIT $limit
        """
        records = self._run_query(query, {"career_name": career_name, "limit": limit})
        items: List[KGEvidenceItem] = []

        for r in records:
            items.append(
                KGEvidenceItem(
                    kind="career",
                    title=f"Career {r['career_name']} belongs to group",
                    content=f"{r['group_name']}",
                    confidence=1.0,
                    career=r["career_name"],
                    metadata={
                        "career_id": r["career_id"],
                        "group_id": r["group_id"],
                        "relation": "RELATED_TO_GROUP",
                    },
                )
            )
        return items

    def get_related_careers(self, career_name: str, limit: int = 10) -> List[KGEvidenceItem]:
        query = """
        MATCH (c1:Career)-[:RELATED_TO_GROUP]->(g:StreamGroup)<-[:RELATED_TO_GROUP]-(c2:Career)
        WHERE (toLower(coalesce(c1.career_name, '')) CONTAINS toLower($career_name)
            OR toLower(c1.career_id) CONTAINS toLower($career_name))
          AND c1 <> c2
        RETURN c1.career_id AS source_career_id,
               coalesce(c1.career_name, c1.career_id) AS source_career_name,
               g.group_id AS group_id,
               g.group_name AS group_name,
               c2.career_id AS related_career_id,
               coalesce(c2.career_name, c2.career_id) AS related_career_name
        ORDER BY related_career_name
        LIMIT $limit
        """
        records = self._run_query(query, {"career_name": career_name, "limit": limit})
        items: List[KGEvidenceItem] = []

        for r in records:
            items.append(
                KGEvidenceItem(
                    kind="career",
                    title=f"Career related to {r['source_career_name']}",
                    content=f"{r['related_career_name']} (same group: {r['group_name']})",
                    confidence=1.0,
                    career=r["related_career_name"],
                    metadata={
                        "source_career_id": r["source_career_id"],
                        "related_career_id": r["related_career_id"],
                        "group_id": r["group_id"],
                        "group_name": r["group_name"],
                        "relation_path": ["RELATED_TO_GROUP", "RELATED_TO_GROUP"],
                    },
                )
            )
        return items

    # ============================================================
    # Internal helpers
    # ============================================================

    def _run_query(self, query: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        try:
            with self.driver.session(database=self.database) as session:
                result = session.run(query, params or {})
                return [record.data() for record in result]
        except Neo4jError:
            return []
        except Exception:
            return []

    def _deduplicate_evidence(self, items: Sequence[KGEvidenceItem]) -> List[KGEvidenceItem]:
        seen = set()
        unique: List[KGEvidenceItem] = []

        for item in items:
            key = (
                normalize_text(item.title),
                normalize_text(item.content),
                normalize_text(item.career or ""),
                normalize_text(item.exam or ""),
                normalize_text(item.stream or ""),
                item.kind,
            )
            if key not in seen:
                seen.add(key)
                unique.append(item)

        return unique

    def _resolve_stage_value(self, entities: QueryEntities) -> Optional[str]:
        if entities.stage:
            return self._map_stage_alias(entities.stage)
        if entities.degree:
            return self._map_degree_to_stage(entities.degree)
        return None

    def _map_stage_alias(self, value: str) -> str:
        normalized = normalize_text(value)

        stage_map = {
            "10th": "S10",
            "class_10": "S10",
            "after_10th": "S10",
            "12th": "S12",
            "class_12": "S12",
            "intermediate": "S12",
            "after_12th": "S12",
            "diploma": "DIP",
            "after_diploma": "DIP",
            "iti": "ITI",
            "after_iti": "ITI",
            "undergraduate": "UG",
            "graduation": "UG",
            "after_degree": "UG",
            "after_btech": "UG",
            "after_be": "UG",
            "after_bsc": "UG",
            "after_bcom": "UG",
            "postgraduate": "PG",
            "pg": "PG",
            "phd": "PHD",
        }

        return stage_map.get(normalized, value)

    def _map_degree_to_stage(self, degree: str) -> Optional[str]:
        normalized = normalize_text(degree)

        if normalized in {"btech", "b.e", "be", "bsc", "b.sc", "bcom", "b.com", "ba", "bba", "degree"}:
            return "UG"
        if normalized in {"mba", "mca", "mtech", "msc", "m.sc", "ma"}:
            return "PG"
        if normalized in {"diploma"}:
            return "DIP"
        if normalized in {"iti"}:
            return "ITI"
        if normalized in {"mbbs"}:
            return "UG"

        return None

    def _build_minimal_analysis_from_text(self, query: str) -> QueryAnalysis:
        """
        Fallback support for direct string usage.
        This is intentionally lightweight and not a replacement
        for QueryAnalyzer.
        """
        text = clean_text(query)
        normalized = normalize_text(text)

        entities = QueryEntities()

        # very light keyword extraction for fallback compatibility
        for stream in ["mpc", "bipc", "cec", "mec", "commerce", "science", "arts"]:
            if stream in normalized:
                entities.stream = stream.upper() if len(stream) <= 4 else stream.title()
                break

        degree_map = ["btech", "b.e", "be", "bsc", "bcom", "ba", "bba", "mbbs", "mba", "mca", "mtech", "diploma"]
        for degree in degree_map:
            if degree in normalized:
                entities.degree = degree
                break

        exam_map = ["upsc", "ias", "ips", "neet", "jee", "gate", "cat", "clat", "ssc", "rrb", "tnpsc"]
        found_exams = [exam for exam in exam_map if exam in normalized]
        if found_exams:
            entities.exam = found_exams[0]
            entities.exams = found_exams

        stage_hints = {
            "after 10th": "after_10th",
            "after 12th": "after_12th",
            "after btech": "after_btech",
            "after degree": "after_degree",
            "10th": "10th",
            "12th": "12th",
        }
        for phrase, label in stage_hints.items():
            if phrase in normalized:
                entities.stage = label
                break

        return QueryAnalysis(
            raw_query=query,
            normalized_query=text,
            language="en",
            is_safe=True,
            safety_reason=None,
            intent="unknown",
            entities=entities,
            domain_signals=None,  # not used by this retriever
            tokens=normalized.split(),
            metadata={},
        )


def retrieve_kg_evidence(
    analysis_or_query: Union[QueryAnalysis, str],
    max_results: Optional[int] = None,
) -> List[KGEvidenceItem]:
    retriever = KGRetriever()
    try:
        return retriever.retrieve(analysis_or_query=analysis_or_query, max_results=max_results)
    finally:
        retriever.close()