from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Literal, Optional


# ============================================================
# Common type aliases
# ============================================================

IntentType = Literal[
    "career_guidance",
    "career_recommendation",
    "exam_guidance",
    "eligibility_check",
    "learning_path",
    "skills_guidance",
    "emotional_support",
    "out_of_domain",
    "unknown",
]

RouteType = Literal[
    "kg_only",
    "rag_only",
    "kg_rag",
    "llm_fallback",
    "controlled_reject",
]

EvidenceSourceType = Literal["kg", "rag"]
EvidenceKindType = Literal[
    "career",
    "exam",
    "eligibility",
    "stream",
    "degree",
    "skills",
    "learning_path",
    "general",
]


# ============================================================
# Base model helpers
# ============================================================

@dataclass
class BaseSchema:
    """
    Small shared base class for all response/data schemas.
    Gives a consistent .to_dict() method.
    """

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ============================================================
# Query analysis schemas
# ============================================================

@dataclass
class QueryEntities(BaseSchema):
    """
    Structured entities extracted from the user query.
    """
    stage: Optional[str] = None
    stream: Optional[str] = None
    degree: Optional[str] = None
    interests: List[str] = field(default_factory=list)
    career: Optional[str] = None
    careers: List[str] = field(default_factory=list)
    exam: Optional[str] = None
    exams: List[str] = field(default_factory=list)
    skills: List[str] = field(default_factory=list)
    job_type: Optional[str] = None
    domain: Optional[str] = None
    location: Optional[str] = None


@dataclass
class DomainSignals(BaseSchema):
    """
    Signals produced during preprocessing / query analysis
    to help the rule engine decide routing.
    """
    career_related: bool = False
    exam_related: bool = False
    eligibility_related: bool = False
    skills_related: bool = False
    emotional_support_related: bool = False
    education_related: bool = False
    out_of_domain: bool = False
    confidence: float = 0.0


@dataclass
class QueryAnalysis(BaseSchema):
    """
    Output of query_analyzer.py

    This is the main structured representation of the user's query
    after preprocessing, intent detection, and entity extraction.
    """
    raw_query: str
    normalized_query: str
    language: str = "en"
    is_safe: bool = True
    safety_reason: Optional[str] = None
    intent: IntentType = "unknown"
    entities: QueryEntities = field(default_factory=QueryEntities)
    domain_signals: DomainSignals = field(default_factory=DomainSignals)
    tokens: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


# ============================================================
# Routing schemas
# ============================================================

@dataclass
class RoutingDecision(BaseSchema):
    """
    Output of rule_engine.py

    Defines how the pipeline should route the query.
    """
    is_in_domain: bool
    route: RouteType
    use_kg: bool
    use_rag: bool
    use_llm: bool
    use_fallback: bool = False
    reason: str = ""
    warnings: List[str] = field(default_factory=list)


# ============================================================
# Evidence schemas
# ============================================================

@dataclass
class KGEvidenceItem(BaseSchema):
    """
    One structured fact returned from KG retrieval.
    """
    source: EvidenceSourceType = "kg"
    kind: EvidenceKindType = "general"
    title: str = ""
    content: str = ""
    confidence: float = 1.0
    career: Optional[str] = None
    exam: Optional[str] = None
    degree: Optional[str] = None
    stream: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RAGEvidenceItem(BaseSchema):
    """
    One document chunk returned from RAG retrieval.
    """
    source: EvidenceSourceType = "rag"
    kind: EvidenceKindType = "general"
    text: str = ""
    score: float = 0.0
    document: Optional[str] = None
    chunk_id: Optional[str] = None
    page: Optional[int] = None
    title: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RetrievalBundle(BaseSchema):
    """
    Optional helper schema to package retriever outputs
    before fusion happens.
    """
    kg_items: List[KGEvidenceItem] = field(default_factory=list)
    rag_items: List[RAGEvidenceItem] = field(default_factory=list)


# ============================================================
# Fusion schemas
# ============================================================

@dataclass
class FusedEvidence(BaseSchema):
    """
    Output of evidence_fuser.py

    Represents merged evidence after deduplication and ranking.
    """
    kg_items: List[KGEvidenceItem] = field(default_factory=list)
    rag_items: List[RAGEvidenceItem] = field(default_factory=list)
    merged_context: str = ""
    top_careers: List[str] = field(default_factory=list)
    top_exams: List[str] = field(default_factory=list)
    top_skills: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


# ============================================================
# LLM / response schemas
# ============================================================

@dataclass
class LLMGenerationResult(BaseSchema):
    """
    Raw result returned by the LLM layer before final formatting.
    """
    prompt_used: str = ""
    raw_text: str = ""
    model_name: Optional[str] = None
    success: bool = True
    error: Optional[str] = None


@dataclass
class ChatResponse(BaseSchema):
    """
    Final output schema returned to chat_service / frontend.

    This is the contract that the outer layers should rely on.
    """
    response: str
    intent: IntentType = "unknown"
    route: RouteType = "llm_fallback"
    is_in_domain: bool = True
    success: bool = True

    query_analysis: Optional[QueryAnalysis] = None
    routing_decision: Optional[RoutingDecision] = None
    fused_evidence: Optional[FusedEvidence] = None
    llm_result: Optional[LLMGenerationResult] = None

    kg_context: str = ""
    rag_context: str = ""

    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


# ============================================================
# Convenience factory builders
# ============================================================

def build_empty_query_analysis(query: str) -> QueryAnalysis:
    """
    Safe default object when query analysis fails or is incomplete.
    """
    return QueryAnalysis(
        raw_query=query,
        normalized_query=query.strip(),
        language="en",
        is_safe=True,
        intent="unknown",
        entities=QueryEntities(),
        domain_signals=DomainSignals(),
        tokens=[],
        metadata={},
    )


def build_controlled_reject_response(
    message: str,
    query_analysis: Optional[QueryAnalysis] = None,
    reason: str = "Query is outside supported domain.",
) -> ChatResponse:
    """
    Standard response object for out-of-domain / controlled reject cases.
    """
    routing = RoutingDecision(
        is_in_domain=False,
        route="controlled_reject",
        use_kg=False,
        use_rag=False,
        use_llm=False,
        use_fallback=False,
        reason=reason,
    )

    return ChatResponse(
        response=message,
        intent=query_analysis.intent if query_analysis else "out_of_domain",
        route="controlled_reject",
        is_in_domain=False,
        success=True,
        query_analysis=query_analysis,
        routing_decision=routing,
        warnings=[reason],
    )


def build_error_response(
    message: str,
    error: str,
    query_analysis: Optional[QueryAnalysis] = None,
) -> ChatResponse:
    """
    Standard response object for unexpected pipeline failures.
    """
    return ChatResponse(
        response=message,
        intent=query_analysis.intent if query_analysis else "unknown",
        route="llm_fallback",
        is_in_domain=True,
        success=False,
        query_analysis=query_analysis,
        warnings=["Pipeline error occurred."],
        errors=[error],
    )