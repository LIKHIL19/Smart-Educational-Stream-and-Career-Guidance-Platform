from __future__ import annotations

import re
from typing import List, Optional, Sequence

from app.config.settings import RETURN_DEBUG_FIELDS, USE_RESPONSE_FORMATTING
from app.models.response_schema import (
    ChatResponse,
    FusedEvidence,
    LLMGenerationResult,
    QueryAnalysis,
    RoutingDecision,
)
from app.utils.helpers import clean_text, join_non_empty, trim_text


class ResponseBuilder:
    """
    Final response packaging layer.

    Responsibilities:
    - clean raw LLM output
    - apply light output formatting
    - vary structure based on query intent and routing
    - include optional debug/context fields
    - return final ChatResponse object

    Must NOT:
    - call the LLM
    - perform KG/RAG retrieval
    - decide routing
    """

    def __init__(
        self,
        use_response_formatting: bool = USE_RESPONSE_FORMATTING,
        return_debug_fields: bool = RETURN_DEBUG_FIELDS,
    ) -> None:
        self.use_response_formatting = use_response_formatting
        self.return_debug_fields = return_debug_fields

    # ============================================================
    # Public API
    # ============================================================

    def build(
        self,
        user_query: str,
        query_analysis: QueryAnalysis,
        routing_decision: RoutingDecision,
        fused_evidence: Optional[FusedEvidence] = None,
        llm_result: Optional[LLMGenerationResult] = None,
    ) -> ChatResponse:
        fused_evidence = fused_evidence or FusedEvidence()
        llm_result = llm_result or LLMGenerationResult(
            prompt_used="",
            raw_text="",
            model_name=None,
            success=False,
            error="Missing LLM result",
        )

        raw_text = clean_text(llm_result.raw_text or "")
        final_text = self._build_final_text(
            user_query=user_query,
            query_analysis=query_analysis,
            routing_decision=routing_decision,
            fused_evidence=fused_evidence,
            raw_text=raw_text,
        )

        warnings = list(fused_evidence.warnings or [])
        errors: List[str] = []

        if not llm_result.success and llm_result.error:
            errors.append(llm_result.error)
            warnings.append("LLM generation did not complete normally; fallback text may be shown.")

        kg_context = self._build_kg_debug_context(fused_evidence)
        rag_context = self._build_rag_debug_context(fused_evidence)

        response = ChatResponse(
            response=final_text,
            intent=query_analysis.intent,
            route=routing_decision.route,
            is_in_domain=routing_decision.is_in_domain,
            success=llm_result.success,
            query_analysis=query_analysis if self.return_debug_fields else None,
            routing_decision=routing_decision if self.return_debug_fields else None,
            fused_evidence=fused_evidence if self.return_debug_fields else None,
            llm_result=llm_result if self.return_debug_fields else None,
            kg_context=kg_context if self.return_debug_fields else "",
            rag_context=rag_context if self.return_debug_fields else "",
            warnings=self._deduplicate_strings(warnings),
            errors=self._deduplicate_strings(errors),
            metadata={
                "user_query": clean_text(user_query),
                "intent": query_analysis.intent,
                "route": routing_decision.route,
                "kg_count": len(fused_evidence.kg_items),
                "rag_count": len(fused_evidence.rag_items),
                "llm_success": llm_result.success,
            },
        )
        return response

    # ============================================================
    # Final text generation
    # ============================================================

    def _build_final_text(
        self,
        user_query: str,
        query_analysis: QueryAnalysis,
        routing_decision: RoutingDecision,
        fused_evidence: FusedEvidence,
        raw_text: str,
    ) -> str:
        if not self.use_response_formatting:
            return raw_text or self._fallback_display_text(query_analysis, routing_decision, fused_evidence)

        cleaned = self._clean_model_output(raw_text)
        cleaned = self._remove_unsupported_content(
            text=cleaned,
            query_analysis=query_analysis,
            fused_evidence=fused_evidence,
        )

        if not cleaned:
            cleaned = self._fallback_display_text(
                query_analysis=query_analysis,
                routing_decision=routing_decision,
                fused_evidence=fused_evidence,
            )

        if not routing_decision.is_in_domain:
            return self._format_out_of_domain(cleaned)

        if query_analysis.intent == "emotional_support":
            return self._format_emotional_support(cleaned)

        if query_analysis.intent == "eligibility_check":
            return self._format_eligibility_answer(cleaned, fused_evidence)

        if query_analysis.intent == "exam_guidance":
            return self._format_exam_guidance_answer(cleaned, fused_evidence)

        if query_analysis.intent == "learning_path":
            return self._format_learning_path_answer(cleaned, fused_evidence)

        if query_analysis.intent == "skills_guidance":
            return self._format_skills_answer(cleaned, fused_evidence)

        if query_analysis.intent in {"career_guidance", "career_recommendation"}:
            return self._format_career_answer(cleaned, fused_evidence)

        return self._format_generic_answer(cleaned, fused_evidence)

    # ============================================================
    # Output cleaning
    # ============================================================

    def _clean_model_output(self, text: str) -> str:
        if not text:
            return ""

        text = text.replace("\r", "\n").strip()

        # Convert inline numbered sections into real line breaks
        text = re.sub(r"\s+([1-9])\.\s+", r"\n\1. ", text)

        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"[ \t]+\n", "\n", text)
        text = re.sub(r"\n[ \t]+", "\n", text)
        text = re.sub(r"[ \t]{2,}", " ", text)
        text = text.strip()

        text = self._normalize_heading_style(text)
        text = self._remove_repeated_heading_noise(text)
        text = self._remove_duplicate_lines(text)

        return text.strip()

    def _normalize_heading_style(self, text: str) -> str:
        replacements = {
            "direct answer:": "Direct Answer:",
            "direct answer": "Direct Answer:",
            "suitable options / relevant pathways:": "Suitable Options / Relevant Pathways:",
            "suitable options / relevant pathways": "Suitable Options / Relevant Pathways:",
            "why these fit:": "Why These Fit:",
            "why these fit": "Why These Fit:",
            "skills required:": "Skills Required:",
            "skills required": "Skills Required:",
            "learning path or preparation path:": "Learning Path / Preparation Path:",
            "learning path or preparation path": "Learning Path / Preparation Path:",
            "career opportunities:": "Career Opportunities:",
            "career opportunities": "Career Opportunities:",
            "final advice:": "Final Advice:",
            "final advice": "Final Advice:",
            "step-by-step path:": "Step-by-Step Path:",
            "step-by-step path": "Step-by-Step Path:",
            "skills / preparation needed:": "Skills / Preparation Needed:",
            "skills / preparation needed": "Skills / Preparation Needed:",
            "important skills:": "Important Skills:",
            "important skills": "Important Skills:",
            "how to build them:": "How to Build Them:",
            "how to build them": "How to Build Them:",
            "related exam / exam path:": "Related Exam / Exam Path:",
            "related exam / exam path": "Related Exam / Exam Path:",
            "next step:": "Next Step:",
            "next step": "Next Step:",
        }

        lines = text.splitlines()
        normalized_lines: List[str] = []

        for line in lines:
            stripped = line.strip()

            # Convert numbered headings like "1. direct answer"
            stripped = re.sub(r"^\d+[\)\.\-\s]+", "", stripped).strip()
            lowered = stripped.lower()

            replaced = replacements.get(lowered, stripped)
            normalized_lines.append(replaced)

        return "\n".join(normalized_lines)

    def _remove_repeated_heading_noise(self, text: str) -> str:
        lines = text.splitlines()
        cleaned_lines: List[str] = []
        prev = ""

        for line in lines:
            current = clean_text(line)
            if current and current.lower() == prev.lower():
                continue
            cleaned_lines.append(line)
            prev = current

        return "\n".join(cleaned_lines)

    def _remove_duplicate_lines(self, text: str) -> str:
        seen = set()
        out: List[str] = []

        for line in text.splitlines():
            cleaned = clean_text(line)
            key = cleaned.lower()
            if cleaned and key in seen and len(cleaned) > 40:
                continue
            if cleaned:
                seen.add(key)
            out.append(line)

        return "\n".join(out)

    def _remove_unsupported_content(
        self,
        text: str,
        query_analysis: QueryAnalysis,
        fused_evidence: FusedEvidence,
    ) -> str:
        """
        Remove obviously unsupported model additions.
        This is a conservative cleanup layer, not a full fact-checker.
        """
        if not text:
            return ""

        supported_exams = {clean_text(x).lower() for x in fused_evidence.top_exams if clean_text(x)}
        supported_careers = {clean_text(x).lower() for x in fused_evidence.top_careers if clean_text(x)}

        lines = text.splitlines()
        kept: List[str] = []

        for line in lines:
            line_clean = clean_text(line)
            line_lower = line_clean.lower()

            # Fix obvious wrong stage rewrite (ONLY correction, no rewriting meaning)
            if query_analysis.entities.stage in {"10th", "after_10th", "class_10"}:
                line_lower = line_lower.replace("10th grade (which is equivalent to 10+2)", "10th grade")
                line_lower = line_lower.replace("10th grade (10+2)", "10th grade")
                line_lower = line_lower.replace("after 10th (10+2)", "after 10th")
                line_clean = line_lower

            # Remove unsupported exam mentions
            exam_candidates = ["upsc", "ias", "ips", "neet", "jee", "gate", "cat", "clat", "ssc", "rrb", "tnpsc", "afcat"]
            mentioned_exams = [exam for exam in exam_candidates if exam in line_lower]

            if mentioned_exams:
                unsupported = [
                    exam for exam in mentioned_exams
                    if exam not in supported_exams and exam.upper() not in supported_exams and exam.title() not in supported_exams
                ]
                if unsupported:
                    continue

            # Remove salary lines unless explicitly asked
            if "salary" in line_lower or "per month" in line_lower or "per annum" in line_lower:
                continue

            # Remove course fee lines unless explicitly asked
            if "course fee" in line_lower or "fee ranges" in line_lower or "inr" in line_lower:
                continue

            # Remove unsupported institute lists if not directly asked
            if "university" in line_lower or "institute" in line_lower:
                if "where to study" not in query_analysis.raw_query.lower():
                    continue

            # Remove unsupported career references dynamically
            if supported_careers:
                has_supported = any(career in line_lower for career in supported_careers)
                if ("career" in line_lower or "career opportunity" in line_lower) and not has_supported:
                    continue

            kept.append(line_clean if line_clean else line)

        final_text = "\n".join(kept).strip()
        final_text = re.sub(r"\n{3,}", "\n\n", final_text)
        return final_text.strip()

    # ============================================================
    # Intent-aware formatting
    # ============================================================

    def _format_out_of_domain(self, text: str) -> str:
        text = trim_text(text, max_chars=700)
        return text

    def _format_emotional_support(self, text: str) -> str:
        text = trim_text(text, max_chars=1200)
        return text

    def _format_eligibility_answer(self, text: str, fused_evidence: FusedEvidence) -> str:
        sections = self._split_into_sections(text)

        if sections:
            return self._reassemble_sections(
                ordered_titles=[
                    "Direct Answer",
                    "What the available evidence supports",
                    "Missing details or limitations",
                    "Next Step",
                ],
                parsed_sections=sections,
                extras=[],
            )

        extras: List[str] = []
        if fused_evidence.top_exams:
            extras.append(self._make_focus_section("Relevant Exams", fused_evidence.top_exams[:5]))

        return join_non_empty([text] + extras, sep="\n\n")

    def _format_exam_guidance_answer(self, text: str, fused_evidence: FusedEvidence) -> str:
        sections = self._split_into_sections(text)

        if sections:
            extras: List[str] = []
            if fused_evidence.top_exams:
                extras.append(self._make_focus_section("Evidence-Supported Exam Names", fused_evidence.top_exams[:6]))
            return self._reassemble_sections(
                ordered_titles=[
                    "Direct Answer",
                    "Related Exam / Exam Path",
                    "Eligibility or Stage-Based Relevance",
                    "Preparation / Next Steps",
                    "Final Advice",
                ],
                parsed_sections=sections,
                extras=extras,
            )

        extras = []
        if fused_evidence.top_exams:
            extras.append(self._make_focus_section("Evidence-Supported Exam Names", fused_evidence.top_exams[:6]))
        return join_non_empty([text] + extras, sep="\n\n")

    def _format_learning_path_answer(self, text: str, fused_evidence: FusedEvidence) -> str:
        sections = self._split_into_sections(text)

        if sections:
            extras: List[str] = []
            if fused_evidence.top_careers:
                extras.append(self._make_focus_section("Relevant Path Targets", fused_evidence.top_careers[:6]))
            return self._reassemble_sections(
                ordered_titles=[
                    "Direct Answer",
                    "Step-by-Step Path",
                    "Skills / Preparation Needed",
                    "Career or Exam Opportunities",
                    "Final Advice",
                ],
                parsed_sections=sections,
                extras=extras,
            )

        extras = []
        if fused_evidence.top_careers:
            extras.append(self._make_focus_section("Relevant Path Targets", fused_evidence.top_careers[:6]))
        return join_non_empty([text] + extras, sep="\n\n")

    def _format_skills_answer(self, text: str, fused_evidence: FusedEvidence) -> str:
        sections = self._split_into_sections(text)

        if sections:
            extras: List[str] = []
            if fused_evidence.top_skills:
                extras.append(self._make_focus_section("Common Skill Signals from Evidence", fused_evidence.top_skills[:8]))
            return self._reassemble_sections(
                ordered_titles=[
                    "Direct Answer",
                    "Important Skills",
                    "Why These Skills Matter",
                    "How to Build Them",
                    "Final Advice",
                ],
                parsed_sections=sections,
                extras=extras,
            )

        extras = []
        if fused_evidence.top_skills:
            extras.append(self._make_focus_section("Common Skill Signals from Evidence", fused_evidence.top_skills[:8]))
        return join_non_empty([text] + extras, sep="\n\n")

    def _format_career_answer(self, text: str, fused_evidence: FusedEvidence) -> str:
        sections = self._split_into_sections(text)

        if sections:
            extras: List[str] = []
            if fused_evidence.top_careers:
                extras.append(self._make_focus_section("Evidence-Supported Career Names", fused_evidence.top_careers[:6]))
            if fused_evidence.top_exams:
                extras.append(self._make_focus_section("Related Exams Mentioned in Evidence", fused_evidence.top_exams[:5]))
            return self._reassemble_sections(
                ordered_titles=[
                    "Direct Answer",
                    "Suitable Options / Relevant Pathways",
                    "Why These Fit",
                    "Skills Required",
                    "Learning Path / Preparation Path",
                    "Career Opportunities",
                    "Final Advice",
                ],
                parsed_sections=sections,
                extras=extras,
            )

        extras = []
        if fused_evidence.top_careers:
            extras.append(self._make_focus_section("Evidence-Supported Career Names", fused_evidence.top_careers[:6]))
        return join_non_empty([text] + extras, sep="\n\n")

    def _format_generic_answer(self, text: str, fused_evidence: FusedEvidence) -> str:
        extras: List[str] = []
        if fused_evidence.top_careers:
            extras.append(self._make_focus_section("Career Signals", fused_evidence.top_careers[:6]))
        if fused_evidence.top_exams:
            extras.append(self._make_focus_section("Exam Signals", fused_evidence.top_exams[:5]))
        if fused_evidence.top_skills:
            extras.append(self._make_focus_section("Skill Signals", fused_evidence.top_skills[:8]))

        return join_non_empty([text] + extras, sep="\n\n")

    # ============================================================
    # Fallback display text
    # ============================================================

    def _fallback_display_text(
        self,
        query_analysis: QueryAnalysis,
        routing_decision: RoutingDecision,
        fused_evidence: FusedEvidence,
    ) -> str:
        if not routing_decision.is_in_domain:
            return (
                "This question is outside the supported career-guidance domain. "
                "Ask about careers, exams, streams, skills, or study paths."
            )

        if query_analysis.intent == "emotional_support":
            return (
                "I may not have enough specific context, but try to focus on one small step you can take next. "
                "Talk to someone you trust and break the problem into smaller parts."
            )

        if not fused_evidence.kg_items and not fused_evidence.rag_items:
            return (
                "I do not have enough reliable evidence to answer fully. "
                "Please provide more details about your stage, stream, degree, interests, or target exam/career."
            )

        return "I could not format the response properly, but relevant evidence was retrieved."

    # ============================================================
    # Section parsing helpers
    # ============================================================

    def _split_into_sections(self, text: str) -> List[tuple[str, str]]:
        """
        Parses model output into titled sections when headings exist.
        Accepts flexible heading styles such as:
        - Direct Answer:
        - 1. Direct Answer
        - ## Direct Answer
        """
        lines = text.splitlines()
        sections: List[tuple[str, str]] = []

        current_title: Optional[str] = None
        current_lines: List[str] = []

        def flush() -> None:
            nonlocal current_title, current_lines
            if current_title and current_lines:
                body = "\n".join(current_lines).strip()
                if body:
                    sections.append((current_title, body))
            current_title = None
            current_lines = []

        for raw_line in lines:
            line = raw_line.strip()

            maybe_heading = self._extract_heading(line)
            if maybe_heading:
                flush()
                current_title = maybe_heading
            else:
                current_lines.append(raw_line)

        flush()

        return sections

    def _extract_heading(self, line: str) -> Optional[str]:
        if not line:
            return None

        cleaned = re.sub(r"^#+\s*", "", line).strip()
        cleaned = re.sub(r"^\d+[\).\-\s]+", "", cleaned).strip()
        cleaned = cleaned.rstrip(":").strip()

        allowed = {
            "Direct Answer",
            "Suitable Options / Relevant Pathways",
            "Why These Fit",
            "Skills Required",
            "Learning Path / Preparation Path",
            "Career Opportunities",
            "Final Advice",
            "Related Exam / Exam Path",
            "Eligibility or Stage-Based Relevance",
            "Preparation / Next Steps",
            "What the available evidence supports",
            "Missing details or limitations",
            "Next Step",
            "Step-by-Step Path",
            "Skills / Preparation Needed",
            "Career or Exam Opportunities",
            "Important Skills",
            "Why These Skills Matter",
            "How to Build Them",
        }

        for title in allowed:
            if cleaned.lower() == title.lower():
                return title

        return None

    def _reassemble_sections(
        self,
        ordered_titles: Sequence[str],
        parsed_sections: Sequence[tuple[str, str]],
        extras: Sequence[str],
    ) -> str:
        lookup = {title.lower(): body for title, body in parsed_sections}
        blocks: List[str] = []

        for title in ordered_titles:
            body = lookup.get(title.lower())
            if body:
                blocks.append(f"{title}:\n{body}")

        # include any leftover sections not in the main order
        used = {title.lower() for title in ordered_titles}
        for title, body in parsed_sections:
            if title.lower() not in used and body:
                blocks.append(f"{title}:\n{body}")

        for extra in extras:
            if clean_text(extra):
                blocks.append(extra)

        return "\n\n".join(blocks).strip()

    # ============================================================
    # Debug context builders
    # ============================================================

    def _build_kg_debug_context(self, fused_evidence: FusedEvidence) -> str:
        if not fused_evidence.kg_items:
            return ""

        lines: List[str] = []
        for idx, item in enumerate(fused_evidence.kg_items, start=1):
            title = clean_text(item.title or "")
            content = clean_text(item.content or "")
            if title and content:
                lines.append(f"{idx}. {title}: {content}")
            elif title:
                lines.append(f"{idx}. {title}")
            elif content:
                lines.append(f"{idx}. {content}")

        return "\n".join(lines).strip()

    def _build_rag_debug_context(self, fused_evidence: FusedEvidence) -> str:
        if not fused_evidence.rag_items:
            return ""

        lines: List[str] = []
        for idx, item in enumerate(fused_evidence.rag_items, start=1):
            title = clean_text(item.title or f"Chunk {idx}")
            text = trim_text(clean_text(item.text or ""), max_chars=500)
            lines.append(f"{idx}. {title}: {text}")

        return "\n".join(lines).strip()

    # ============================================================
    # Small helpers
    # ============================================================

    def _make_focus_section(self, title: str, items: Sequence[str]) -> str:
        cleaned_items = [clean_text(x) for x in items if clean_text(x)]
        if not cleaned_items:
            return ""
        body = "\n".join(f"- {item}" for item in cleaned_items)
        return f"{title}:\n{body}"

    def _deduplicate_strings(self, values: Sequence[str]) -> List[str]:
        seen = set()
        out: List[str] = []

        for value in values:
            cleaned = clean_text(value)
            key = cleaned.lower()
            if cleaned and key not in seen:
                seen.add(key)
                out.append(cleaned)

        return out


# ============================================================
# Convenience function
# ============================================================

def build_chat_response(
    user_query: str,
    query_analysis: QueryAnalysis,
    routing_decision: RoutingDecision,
    fused_evidence: Optional[FusedEvidence] = None,
    llm_result: Optional[LLMGenerationResult] = None,
) -> ChatResponse:
    builder = ResponseBuilder()
    return builder.build(
        user_query=user_query,
        query_analysis=query_analysis,
        routing_decision=routing_decision,
        fused_evidence=fused_evidence,
        llm_result=llm_result,
    )