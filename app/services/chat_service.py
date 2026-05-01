from __future__ import annotations

from typing import Any, Dict, Optional

from app.models.response_schema import ChatResponse
from app.pipeline.orchestrator import PipelineOrchestrator


class ChatService:
    """
    Public entry point for the backend chat pipeline.

    Responsibilities:
    - receive user query
    - accept optional metadata
    - call the orchestrator
    - return final structured result
    - manage lifecycle of reusable pipeline components

    Must NOT:
    - do retrieval logic
    - do routing logic
    - build prompts
    - fuse evidence
    - contain business rules
    """

    def __init__(self, orchestrator: Optional[PipelineOrchestrator] = None) -> None:
        self.orchestrator = orchestrator or PipelineOrchestrator()

    # ============================================================
    # Public API
    # ============================================================

    def handle_query(
        self,
        user_query: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Main backend entry point used by terminal tests, frontend, or API layer.

        Returns a normalized dict so older testing/debug flows still work easily,
        while the internal system stays schema-driven.
        """
        response_obj: ChatResponse = self.orchestrator.run(
            user_query=user_query,
            metadata=metadata,
        )
        return self._response_to_dict(response_obj)

    def handle_query_object(
        self,
        user_query: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ChatResponse:
        """
        Variant that returns the full ChatResponse object directly.
        Useful for internal pipeline testing or future API use.
        """
        return self.orchestrator.run(
            user_query=user_query,
            metadata=metadata,
        )

    def close(self) -> None:
        """
        Close reusable resources managed by the orchestrator.
        """
        if self.orchestrator:
            self.orchestrator.close()

    # ============================================================
    # Internal helpers
    # ============================================================

    def _response_to_dict(self, response_obj: ChatResponse) -> Dict[str, Any]:
        """
        Convert ChatResponse to a plain dict for compatibility with
        earlier terminal-style testing and simple integrations.
        """
        return {
            "response": response_obj.response,
            "intent": response_obj.intent,
            "route": response_obj.route,
            "is_in_domain": response_obj.is_in_domain,
            "success": response_obj.success,
            "kg_context": response_obj.kg_context,
            "rag_context": response_obj.rag_context,
            "warnings": response_obj.warnings,
            "errors": response_obj.errors,
            "metadata": response_obj.metadata,
        }