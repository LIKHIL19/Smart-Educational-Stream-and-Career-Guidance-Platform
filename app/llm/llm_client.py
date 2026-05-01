from __future__ import annotations

from typing import Any, Dict, Optional

from ollama import chat

from app.config.settings import (
    LLM_REQUEST_TIMEOUT,
    MAX_GENERATION_TOKENS,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    TEMPERATURE,
)
from app.models.response_schema import LLMGenerationResult
from app.utils.helpers import clean_text


class LLMClient:
    """
    Thin transport layer for the LLM backend.

    Responsibilities:
    - send prompt package to Ollama
    - receive generated text
    - handle timeout / runtime errors
    - return structured generation result

    Must NOT:
    - decide route
    - retrieve evidence
    - parse entities
    - format final UI response
    """

    def __init__(
        self,
        model_name: str = OLLAMA_MODEL,
        base_url: str = OLLAMA_BASE_URL,
        temperature: float = TEMPERATURE,
        timeout: int = LLM_REQUEST_TIMEOUT,
        max_tokens: int = MAX_GENERATION_TOKENS,
    ) -> None:
        self.model_name = model_name
        self.base_url = base_url
        self.temperature = temperature
        self.timeout = timeout
        self.max_tokens = max_tokens

    # ============================================================
    # Public API
    # ============================================================

    def generate(
        self,
        prompt_package: Dict[str, Any],
        model_name: Optional[str] = None,
    ) -> LLMGenerationResult:
        """
        Generate a response from a prompt package.

        Expected prompt_package keys:
        - system_prompt
        - user_prompt
        - evidence_block (optional)
        - metadata (optional)
        """
        model = model_name or self.model_name

        system_prompt = clean_text(str(prompt_package.get("system_prompt", "")))
        user_prompt = clean_text(str(prompt_package.get("user_prompt", "")))
        evidence_block = str(prompt_package.get("evidence_block", "") or "")
        metadata = prompt_package.get("metadata", {}) or {}

        if not user_prompt:
            return LLMGenerationResult(
                prompt_used="",
                raw_text="Unable to generate response because the user prompt was empty.",
                model_name=model,
                success=False,
                error="Empty user prompt",
            )

        messages = self._build_messages(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            evidence_block=evidence_block,
        )

        full_prompt_trace = self._build_prompt_trace(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            evidence_block=evidence_block,
        )

        try:
            response = chat(
                model=model,
                messages=messages,
                options={
                    "temperature": self.temperature,
                    "num_predict": self.max_tokens,
                },
            )

            raw_text = self._extract_text_from_response(response)

            if not raw_text or len(raw_text) < 10:
                raw_text = self._fallback_message_from_metadata(metadata)

            return LLMGenerationResult(
                prompt_used=full_prompt_trace,
                raw_text=raw_text,
                model_name=model,
                success=True,
                error=None,
            )

        except Exception as exc:
            fallback_text = self._fallback_message_from_metadata(metadata)

            return LLMGenerationResult(
                prompt_used=full_prompt_trace,
                raw_text=fallback_text,
                model_name=model,
                success=False,
                error=str(exc),
            )

    def generate_from_parts(
        self,
        system_prompt: str,
        user_prompt: str,
        evidence_block: str = "",
        metadata: Optional[Dict[str, Any]] = None,
        model_name: Optional[str] = None,
    ) -> LLMGenerationResult:
        """
        Convenience wrapper if caller wants to pass prompt parts directly.
        """
        prompt_package = {
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "evidence_block": evidence_block,
            "metadata": metadata or {},
        }
        return self.generate(prompt_package=prompt_package, model_name=model_name)

    # ============================================================
    # Internal helpers
    # ============================================================

    def _build_messages(
        self,
        system_prompt: str,
        user_prompt: str,
        evidence_block: str = "",
    ) -> list[dict]:
        messages: list[dict] = []

        if system_prompt:
            messages.append(
                {
                    "role": "system",
                    "content": system_prompt,
                }
            )

        if evidence_block and evidence_block.strip():
            messages.append(
                {
                    "role": "system",
                    "content": f"Evidence Context:\n{evidence_block.strip()}",
                }
            )

        messages.append(
            {
                "role": "user",
                "content": user_prompt,
            }
        )

        return messages

    def _build_prompt_trace(
        self,
        system_prompt: str,
        user_prompt: str,
        evidence_block: str = "",
    ) -> str:
        parts = []

        if system_prompt:
            parts.append(f"[SYSTEM]\n{system_prompt}")

        if evidence_block and evidence_block.strip():
            parts.append(f"[EVIDENCE]\n{evidence_block.strip()}")

        parts.append(f"[USER]\n{user_prompt}")

        return "\n\n".join(parts).strip()

    def _extract_text_from_response(self, response: Any) -> str:
        """
        FIXED: Correctly extract only assistant text from Ollama response.
        Prevents dumping full object like model=..., created_at=..., etc.
        """

        if response is None:
            return ""

    # Case 1: New Ollama object (Message class)
        if hasattr(response, "message"):
            msg = getattr(response, "message", None)
            if msg and hasattr(msg, "content"):
                return clean_text(msg.content)

    # Case 2: Dict format
        if isinstance(response, dict):
            message = response.get("message", {})
            if isinstance(message, dict):
                return clean_text(message.get("content", ""))

    # Case 3: DO NOT fallback to str(response)
        return ""

    def _fallback_message_from_metadata(self, metadata: Dict[str, Any]) -> str:
        """
        Controlled fallback text when generation fails or returns empty output.

        This does not decide the route.
        It only gives a safe backup based on metadata already determined upstream.
        """
        route = str(metadata.get("route") or "").strip().lower()
        is_in_domain = bool(metadata.get("is_in_domain", True))
        intent = str(metadata.get("intent") or "").strip().lower()

        if not is_in_domain or route == "controlled_reject":
            return (
                "This query is outside the supported career-guidance domain. "
                "Please ask about careers, exams, streams, skills, or study paths."
            )

        if intent == "emotional_support":
            return (
                "I may not have enough context to answer fully, but you do not have to handle this alone. "
                "Try to take one small next step, talk to someone you trust, and focus on one immediate action you can control."
            )

        if route == "llm_fallback":
            return (
                "I do not have enough reliable supporting evidence to answer fully. "
                "Based on the available information, please provide a bit more detail about your stage, stream, degree, interests, or target career/exam."
            )

        return (
            "I could not generate a complete answer right now. "
            "Please try again with a more specific career, exam, stream, or study-path question."
        )


# ============================================================
# Convenience functions
# ============================================================

def generate_llm_response(
    prompt_package: Dict[str, Any],
    model_name: Optional[str] = None,
) -> LLMGenerationResult:
    client = LLMClient()
    return client.generate(prompt_package=prompt_package, model_name=model_name)


def generate_llm_response_from_parts(
    system_prompt: str,
    user_prompt: str,
    evidence_block: str = "",
    metadata: Optional[Dict[str, Any]] = None,
    model_name: Optional[str] = None,
) -> LLMGenerationResult:
    client = LLMClient()
    return client.generate_from_parts(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        evidence_block=evidence_block,
        metadata=metadata,
        model_name=model_name,
    )