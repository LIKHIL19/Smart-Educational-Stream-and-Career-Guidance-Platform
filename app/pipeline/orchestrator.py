from __future__ import annotations

from typing import Optional

from app.llm.llm_client import LLMClient
from app.llm.prompt_builder import PromptBuilder
from app.models.response_schema import (
    ChatResponse,
    FusedEvidence,
    LLMGenerationResult,
    QueryAnalysis,
    RoutingDecision,
    build_controlled_reject_response,
    build_empty_query_analysis,
    build_error_response,
)
from app.pipeline.evidence_fuser import EvidenceFuser
from app.pipeline.query_analyzer import QueryAnalyzer
from app.pipeline.response_builder import ResponseBuilder
from app.retrievers.kg_retriever import KGRetriever
from app.retrievers.rag_retriever import RAGRetriever
from app.rules.rule_engine import RuleEngine


class PipelineOrchestrator:
    """
    Main execution controller for the career guidance pipeline.

    Flow:
    1. analyze query
    2. decide route
    3. retrieve KG and/or RAG evidence as required
    4. fuse evidence
    5. build prompt package
    6. call LLM
    7. build final ChatResponse

    Must NOT:
    - embed hardcoded routing rules
    - implement KG/RAG query logic
    - contain prompt templates
    - do detailed response formatting itself
    """

    def __init__(
        self,
        query_analyzer: Optional[QueryAnalyzer] = None,
        rule_engine: Optional[RuleEngine] = None,
        kg_retriever: Optional[KGRetriever] = None,
        rag_retriever: Optional[RAGRetriever] = None,
        evidence_fuser: Optional[EvidenceFuser] = None,
        prompt_builder: Optional[PromptBuilder] = None,
        llm_client: Optional[LLMClient] = None,
        response_builder: Optional[ResponseBuilder] = None,
    ) -> None:
        self.query_analyzer = query_analyzer or QueryAnalyzer()
        self.rule_engine = rule_engine or RuleEngine()
        self.kg_retriever = kg_retriever or KGRetriever()
        self.rag_retriever = rag_retriever or RAGRetriever()
        self.evidence_fuser = evidence_fuser or EvidenceFuser()
        self.prompt_builder = prompt_builder or PromptBuilder()
        self.llm_client = llm_client or LLMClient()
        self.response_builder = response_builder or ResponseBuilder()

    # ============================================================
    # Public API
    # ============================================================

    def run(self, user_query: str, metadata: Optional[dict] = None) -> ChatResponse:
        """
        Main pipeline entry point.
        """
        try:
            query_analysis = self._analyze_query(user_query=user_query, metadata=metadata)
            routing_decision = self._decide_route(query_analysis)

            # Controlled reject for out-of-domain
            if not routing_decision.is_in_domain or routing_decision.route == "controlled_reject":
                return build_controlled_reject_response(
                    message=(
                        "This query is outside the supported career-guidance domain. "
                        "Please ask about careers, exams, streams, skills, or study paths."
                    ),
                    query_analysis=query_analysis,
                    reason=routing_decision.reason or "Out-of-domain query.",
                )

            kg_items = []
            rag_items = []

            if routing_decision.use_kg:
                kg_items = self._retrieve_kg(query_analysis)

            if routing_decision.use_rag:
                rag_items = self._retrieve_rag(query_analysis)

            fused_evidence = self._fuse_evidence(
                kg_items=kg_items,
                rag_items=rag_items,
                query_analysis=query_analysis,
            )

            prompt_package = self._build_prompt_package(
                user_query=user_query,
                query_analysis=query_analysis,
                routing_decision=routing_decision,
                fused_evidence=fused_evidence,
            )

            llm_result = self._generate_llm_output(prompt_package)

            return self._build_final_response(
                user_query=user_query,
                query_analysis=query_analysis,
                routing_decision=routing_decision,
                fused_evidence=fused_evidence,
                llm_result=llm_result,
            )

        except Exception as exc:
            safe_analysis = build_empty_query_analysis(user_query)
            return build_error_response(
                message=(
                    "Something went wrong while processing your query. "
                    "Please try again with a clearer career, exam, stream, or study-path question."
                ),
                error=str(exc),
                query_analysis=safe_analysis,
            )

    def close(self) -> None:
        """
        Close underlying resources if needed.
        """
        try:
            self.kg_retriever.close()
        except Exception:
            pass

        try:
            self.rag_retriever.close()
        except Exception:
            pass

    # ============================================================
    # Step 1: Query analysis
    # ============================================================

    def _analyze_query(self, user_query: str, metadata: Optional[dict] = None) -> QueryAnalysis:
        return self.query_analyzer.analyze(query=user_query, metadata=metadata)

    # ============================================================
    # Step 2: Routing
    # ============================================================

    def _decide_route(self, query_analysis: QueryAnalysis) -> RoutingDecision:
        return self.rule_engine.decide(query_analysis)

    # ============================================================
    # Step 3: Retrieval
    # ============================================================

    def _retrieve_kg(self, query_analysis: QueryAnalysis):
        return self.kg_retriever.retrieve(query_analysis)

    def _retrieve_rag(self, query_analysis: QueryAnalysis):
        return self.rag_retriever.retrieve(query_analysis)

    # ============================================================
    # Step 4: Evidence fusion
    # ============================================================

    def _fuse_evidence(
        self,
        kg_items,
        rag_items,
        query_analysis: QueryAnalysis,
    ) -> FusedEvidence:
        return self.evidence_fuser.fuse(
            kg_items=kg_items,
            rag_items=rag_items,
            analysis=query_analysis,
        )

    # ============================================================
    # Step 5: Prompt building
    # ============================================================

    def _build_prompt_package(
        self,
        user_query: str,
        query_analysis: QueryAnalysis,
        routing_decision: RoutingDecision,
        fused_evidence: FusedEvidence,
    ) -> dict:
        return self.prompt_builder.build(
            user_query=user_query,
            analysis=query_analysis,
            fused_evidence=fused_evidence,
            routing_decision=routing_decision,
        )

    # ============================================================
    # Step 6: LLM generation
    # ============================================================

    def _generate_llm_output(self, prompt_package: dict) -> LLMGenerationResult:
        return self.llm_client.generate(prompt_package=prompt_package)

    # ============================================================
    # Step 7: Final response building
    # ============================================================

    def _build_final_response(
        self,
        user_query: str,
        query_analysis: QueryAnalysis,
        routing_decision: RoutingDecision,
        fused_evidence: FusedEvidence,
        llm_result: LLMGenerationResult,
    ) -> ChatResponse:
        return self.response_builder.build(
            user_query=user_query,
            query_analysis=query_analysis,
            routing_decision=routing_decision,
            fused_evidence=fused_evidence,
            llm_result=llm_result,
        )


# ============================================================
# Convenience function
# ============================================================

def run_pipeline(user_query: str, metadata: Optional[dict] = None) -> ChatResponse:
    orchestrator = PipelineOrchestrator()
    try:
        return orchestrator.run(user_query=user_query, metadata=metadata)
    finally:
        orchestrator.close()