from __future__ import annotations

from app.models.response_schema import QueryAnalysis, RoutingDecision
from app.rules.routing_rules import (
    INTENT_ROUTE_PREFERENCE,
    MIN_DOMAIN_SIGNAL_CONFIDENCE,
    RETRIEVAL_TRIGGER_RULES,
)


class RuleEngine:
    """
    Lightweight routing decision layer.

    Design goals:
    - keep unsafe queries on safe fallback
    - reject only clearly out-of-domain queries
    - do NOT reject only because the query is short
    - do NOT reject only because intent is unknown
    - prefer helpful routing for likely in-domain student questions
    """

    def decide(self, analysis: QueryAnalysis) -> RoutingDecision:
        domain_signals = analysis.domain_signals
        confidence = (
            float(domain_signals.confidence)
            if domain_signals is not None and domain_signals.confidence is not None
            else 0.0
        )

        # 1. Safety handling comes first
        if not analysis.is_safe:
            return RoutingDecision(
                is_in_domain=True,
                route="llm_fallback",
                use_kg=False,
                use_rag=False,
                use_llm=True,
                use_fallback=True,
                reason="Unsafe or sensitive query detected; routed to safe LLM fallback.",
                warnings=[analysis.safety_reason] if analysis.safety_reason else [],
            )

        # 2. Reject only clearly out-of-domain queries
        if self._is_clearly_out_of_domain(analysis):
            return RoutingDecision(
                is_in_domain=False,
                route="controlled_reject",
                use_kg=False,
                use_rag=False,
                use_llm=False,
                use_fallback=False,
                reason="Query is clearly outside the supported career and education domain.",
            )

        # 3. Handle emotional-support style queries safely and simply
        if analysis.intent == "emotional_support":
            return RoutingDecision(
                is_in_domain=True,
                route="llm_fallback",
                use_kg=False,
                use_rag=False,
                use_llm=True,
                use_fallback=True,
                reason="Emotional-support query detected; routed to safe supportive LLM response.",
            )

        # 4. If the query has clear or probable education/career signals,
        # keep it in-domain even if intent is unknown or confidence is modest.
        if self._is_likely_in_domain(analysis):
            return self._build_helpful_in_domain_decision(analysis, confidence)

        # 5. If still unclear but not explicitly out-of-domain, prefer soft fallback
        # instead of hard rejection.
        return RoutingDecision(
            is_in_domain=True,
            route="llm_fallback",
            use_kg=False,
            use_rag=False,
            use_llm=True,
            use_fallback=True,
            reason="Query is unclear but not clearly out-of-domain; routed to soft LLM fallback.",
            warnings=["Low-confidence routing decision; answer may need clarification from the user."],
        )

    # ============================================================
    # Domain judgment helpers
    # ============================================================

    def _is_clearly_out_of_domain(self, analysis: QueryAnalysis) -> bool:
        """
        Reject only when the query is strongly marked as out-of-domain
        and there are no meaningful education/career anchors.
        """
        signals = analysis.domain_signals

        if signals is None:
            return False

        if not signals.out_of_domain:
            return False

        if self._has_strong_domain_anchor(analysis):
            return False

        return True

    def _is_likely_in_domain(self, analysis: QueryAnalysis) -> bool:
        """
        A query is likely in-domain if:
        - it has strong domain anchors, or
        - it has moderate domain confidence, or
        - the intent is already one of the supported domain intents
        """
        if self._has_strong_domain_anchor(analysis):
            return True

        signals = analysis.domain_signals
        confidence = (
            float(signals.confidence)
            if signals is not None and signals.confidence is not None
            else 0.0
        )

        if analysis.intent in {
            "career_guidance",
            "career_recommendation",
            "exam_guidance",
            "eligibility_check",
            "learning_path",
            "skills_guidance",
        }:
            return True

        # Slightly softer than the old logic:
        # if there is at least some reasonable domain confidence,
        # do not block the query.
        if confidence >= max(0.20, MIN_DOMAIN_SIGNAL_CONFIDENCE - 0.15):
            return True

        return False

    def _has_strong_domain_anchor(self, analysis: QueryAnalysis) -> bool:
        entities = analysis.entities
        signals = analysis.domain_signals

        return bool(
            entities.career
            or entities.careers
            or entities.exam
            or entities.exams
            or entities.degree
            or entities.stream
            or entities.stage
            or entities.interests
            or entities.skills
            or entities.job_type
            or (
                signals is not None
                and (
                    signals.career_related
                    or signals.exam_related
                    or signals.education_related
                    or signals.skills_related
                    or signals.eligibility_related
                )
            )
        )

    # ============================================================
    # Routing helpers
    # ============================================================

    def _build_helpful_in_domain_decision(
        self,
        analysis: QueryAnalysis,
        confidence: float,
    ) -> RoutingDecision:
        """
        Route probable in-domain queries in a helpful way.

        Principles:
        - known intent -> use configured retrieval policy
        - unknown but anchored query -> prefer kg_rag
        - weak confidence but still likely in-domain -> llm_fallback
        """
        intent = analysis.intent

        # Known supported intent
        if intent in RETRIEVAL_TRIGGER_RULES:
            retrieval_policy = RETRIEVAL_TRIGGER_RULES.get(
                intent,
                {"use_kg": False, "use_rag": False},
            )
            preferred_route = INTENT_ROUTE_PREFERENCE.get(intent, "kg_rag")

            use_kg = bool(retrieval_policy.get("use_kg", False))
            use_rag = bool(retrieval_policy.get("use_rag", False))
            route = self._resolve_route(
                use_kg=use_kg,
                use_rag=use_rag,
                preferred_route=preferred_route,
            )

            return RoutingDecision(
                is_in_domain=True,
                route=route,
                use_kg=use_kg,
                use_rag=use_rag,
                use_llm=True,
                use_fallback=(route == "llm_fallback"),
                reason=(
                    f"In-domain query detected with intent='{intent}'. "
                    f"Routed using configured policy: KG={use_kg}, RAG={use_rag}, confidence={confidence:.2f}."
                ),
            )

        # Unknown intent but strong anchors -> use helpful hybrid retrieval
        if self._has_strong_domain_anchor(analysis):
            return RoutingDecision(
                is_in_domain=True,
                route="kg_rag",
                use_kg=True,
                use_rag=True,
                use_llm=True,
                use_fallback=False,
                reason=(
                    "Intent is unclear, but the query has strong education/career anchors. "
                    "Routed to hybrid KG+RAG for broader support."
                ),
                warnings=["Intent was unclear; used helpful hybrid routing instead of rejecting the query."],
            )

        # Likely in-domain but still weak -> soft fallback
        return RoutingDecision(
            is_in_domain=True,
            route="llm_fallback",
            use_kg=False,
            use_rag=False,
            use_llm=True,
            use_fallback=True,
            reason=(
                "Query appears related to career or education, but intent confidence is weak. "
                "Routed to soft fallback instead of rejecting."
            ),
            warnings=["Low-confidence in-domain routing; clarification may improve the answer."],
        )

    def _resolve_route(
        self,
        use_kg: bool,
        use_rag: bool,
        preferred_route: str,
    ) -> str:
        if use_kg and use_rag:
            return "kg_rag"
        if use_kg and not use_rag:
            return "kg_only"
        if use_rag and not use_kg:
            return "rag_only"

        if preferred_route in {"kg_only", "rag_only", "kg_rag", "llm_fallback", "controlled_reject"}:
            return preferred_route

        return "llm_fallback"


def decide_route(analysis: QueryAnalysis) -> RoutingDecision:
    engine = RuleEngine()
    return engine.decide(analysis)