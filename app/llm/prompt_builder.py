from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.config.prompts import (
    CAREER_GUIDANCE_PROMPT,
    EMOTIONAL_SUPPORT_PROMPT,
    INSUFFICIENT_DATA_PROMPT,
    OUT_OF_DOMAIN_PROMPT,
    RESPONSE_STYLE_PROMPT,
    RULE_ENGINE_PROMPT,
    SYSTEM_PROMPT,
)
from app.config.settings import MAX_CONTEXT_LENGTH
from app.models.response_schema import (
    FusedEvidence,
    QueryAnalysis,
    RoutingDecision,
)
from app.utils.helpers import clean_text, join_non_empty, trim_text


class PromptBuilder:
    """
    Build final prompts for the LLM from:
    - user query
    - query analysis
    - routing decision
    - fused evidence

    Responsibilities:
    - choose the right prompt template
    - inject extracted entities
    - inject fused KG and RAG evidence
    - enforce evidence-grounded answering
    - define answer structure and style

    Must NOT:
    - call the model
    - retrieve evidence
    - decide routing
    """

    def __init__(self, max_context_length: int = MAX_CONTEXT_LENGTH) -> None:
        self.max_context_length = max_context_length

    # ============================================================
    # Public API
    # ============================================================

    def build(
        self,
        user_query: str,
        analysis: QueryAnalysis,
        fused_evidence: Optional[FusedEvidence] = None,
        routing_decision: Optional[RoutingDecision] = None,
        extra_instruction: str = "",
    ) -> Dict[str, Any]:
        """
        Build the full prompt package for the LLM.

        Returns a dict with:
        - system_prompt
        - user_prompt
        - evidence_block
        - metadata
        """
        fused_evidence = fused_evidence or FusedEvidence()
        system_prompt = self._build_system_prompt(
            analysis=analysis,
            fused_evidence=fused_evidence,
            routing_decision=routing_decision,
        )
        evidence_block = self._build_evidence_block(fused_evidence)
        user_prompt = self._build_user_prompt(
            user_query=user_query,
            analysis=analysis,
            fused_evidence=fused_evidence,
            routing_decision=routing_decision,
            evidence_block=evidence_block,
            extra_instruction=extra_instruction,
        )

        return {
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "evidence_block": evidence_block,
            "metadata": {
                "intent": analysis.intent,
                "route": routing_decision.route if routing_decision else None,
                "is_in_domain": routing_decision.is_in_domain if routing_decision else True,
                "kg_count": len(fused_evidence.kg_items),
                "rag_count": len(fused_evidence.rag_items),
                "warnings": fused_evidence.warnings,
            },
        }

    # ============================================================
    # System prompt building
    # ============================================================

    def _build_system_prompt(
        self,
        analysis: QueryAnalysis,
        fused_evidence: FusedEvidence,
        routing_decision: Optional[RoutingDecision],
    ) -> str:
        prompt_parts: List[str] = [SYSTEM_PROMPT.strip()]

        task_prompt = self._choose_task_prompt(
            analysis=analysis,
            fused_evidence=fused_evidence,
            routing_decision=routing_decision,
        )
        if task_prompt:
            prompt_parts.append(task_prompt.strip())

        prompt_parts.append(RESPONSE_STYLE_PROMPT.strip())
        prompt_parts.append(RULE_ENGINE_PROMPT.strip())
        prompt_parts.append(self._build_hallucination_guardrails())

        return "\n\n".join(part for part in prompt_parts if part.strip())

    def _choose_task_prompt(
        self,
        analysis: QueryAnalysis,
        fused_evidence: FusedEvidence,
        routing_decision: Optional[RoutingDecision],
    ) -> str:
        if routing_decision and not routing_decision.is_in_domain:
            return OUT_OF_DOMAIN_PROMPT

        if analysis.intent == "emotional_support":
            return EMOTIONAL_SUPPORT_PROMPT

        no_evidence = not fused_evidence.kg_items and not fused_evidence.rag_items
        if no_evidence:
            return INSUFFICIENT_DATA_PROMPT

        return CAREER_GUIDANCE_PROMPT

    def _build_hallucination_guardrails(self) -> str:
        return """
Hallucination guardrails:
- Use only the provided evidence as the source of factual content.
- Do not mention any exam, course, degree, stream, qualification, salary, institute, or career option unless it appears explicitly in the provided evidence.
- Do not add facts from general knowledge.
- Do not infer missing academic stages. Never convert 10th into 10+2, 12th into undergraduate, or degree into postgraduate unless the evidence explicitly states it.
- If the evidence does not mention an exam, explicitly say that no exam is supported by the available evidence.
- If the evidence is incomplete, say "based on available evidence" or "insufficient data".
- Do not present guesses, assumptions, or common knowledge as facts.
- Keep the answer practical, honest, and student-friendly.
""".strip()

    # ============================================================
    # User prompt building
    # ============================================================

    def _build_user_prompt(
        self,
        user_query: str,
        analysis: QueryAnalysis,
        fused_evidence: FusedEvidence,
        routing_decision: Optional[RoutingDecision],
        evidence_block: str,
        extra_instruction: str = "",
    ) -> str:
        sections: List[str] = []

        sections.append("User Question:")
        sections.append(clean_text(user_query))

        query_frame = self._build_query_frame(analysis, routing_decision)
        if query_frame:
            sections.append("")
            sections.append("Structured Query Frame:")
            sections.append(query_frame)

        if fused_evidence.warnings:
            sections.append("")
            sections.append("Evidence Warnings:")
            sections.append("\n".join(f"- {clean_text(w)}" for w in fused_evidence.warnings if clean_text(w)))

        if evidence_block:
            sections.append("")
            sections.append("Available Evidence:")
            sections.append(evidence_block)

        sections.append("")
        sections.append("Instructions for Answer:")
        sections.append(self._build_answer_instructions(analysis, fused_evidence, routing_decision))

        if extra_instruction and clean_text(extra_instruction):
            sections.append("")
            sections.append("Additional Instruction:")
            sections.append(clean_text(extra_instruction))

        return "\n".join(section for section in sections if section is not None).strip()

    def _build_query_frame(
        self,
        analysis: QueryAnalysis,
        routing_decision: Optional[RoutingDecision],
    ) -> str:
        entities = analysis.entities

        lines = [
            f"- Intent: {analysis.intent}",
            f"- Language: {analysis.language}",
            f"- Safe Query: {analysis.is_safe}",
        ]

        if routing_decision:
            lines.append(f"- Route: {routing_decision.route}")
            lines.append(f"- In Domain: {routing_decision.is_in_domain}")

        if entities.stage:
            lines.append(f"- Stage: {entities.stage}")
        if entities.stream:
            lines.append(f"- Stream: {entities.stream}")
        if entities.degree:
            lines.append(f"- Degree: {entities.degree}")
        if entities.career:
            lines.append(f"- Primary Career: {entities.career}")
        if entities.careers:
            lines.append(f"- Career Mentions: {', '.join(entities.careers[:6])}")
        if entities.exam:
            lines.append(f"- Primary Exam: {entities.exam}")
        if entities.exams:
            lines.append(f"- Exam Mentions: {', '.join(entities.exams[:6])}")
        if entities.interests:
            lines.append(f"- Interests: {', '.join(entities.interests[:6])}")
        if entities.skills:
            lines.append(f"- Skill Mentions: {', '.join(entities.skills[:8])}")
        if entities.job_type:
            lines.append(f"- Job Type Preference: {entities.job_type}")
        if analysis.domain_signals:
            lines.append(f"- Domain Confidence: {analysis.domain_signals.confidence:.2f}")

        return "\n".join(lines)

    def _build_answer_instructions(
        self,
        analysis: QueryAnalysis,
        fused_evidence: FusedEvidence,
        routing_decision: Optional[RoutingDecision],
    ) -> str:
        instructions: List[str] = []

        if routing_decision and not routing_decision.is_in_domain:
            instructions.extend(
                [
                    "Respond briefly and politely.",
                    "State that the query is outside the supported career-guidance domain.",
                    "Invite the user to ask about careers, exams, streams, skills, or study paths.",
                ]
            )
            return "\n".join(f"- {item}" for item in instructions)

        if analysis.intent == "emotional_support":
            instructions.extend(
                [
                    "Respond calmly and supportively.",
                    "Acknowledge the user's feelings briefly.",
                    "Offer practical next steps.",
                    "Do not diagnose any medical or psychiatric condition.",
                    "If the evidence is not relevant, rely on safe and general supportive language only.",
                ]
            )
            return "\n".join(f"- {item}" for item in instructions)

        if not fused_evidence.kg_items and not fused_evidence.rag_items:
            instructions.extend(
                [
                    "State clearly that there is insufficient data.",
                    "Give only safe, general guidance without inventing facts.",
                    "Mention what extra user details would help improve the answer.",
                ]
            )
            return "\n".join(f"- {item}" for item in instructions)

        instructions.extend(
            [
                "Answer the user's exact question directly.",
                "Use only the provided evidence as the basis of the answer.",
                "Do not add facts from general knowledge.",
                "Do not introduce unsupported exams, careers, courses, qualifications, institutes, salaries, or alternative paths.",
                "If an exam or requirement is not present in the evidence, state that it is not supported by the available evidence.",
                "Preserve the user's stage exactly. If the query says after 10th, do not rewrite it as 10+2 unless the evidence explicitly says so.",
                "If the evidence only supports a later stage, state that clearly instead of pretending the transition is already valid.",
                "Do not exaggerate certainty.",
                "If evidence is partial, explicitly say so.",
            ]
        )

        if analysis.intent in {"career_guidance", "career_recommendation"}:
            instructions.extend(
                [
                    "Structure the answer with these sections:",
                    "1. Direct Answer",
                    "2. Suitable Options / Relevant Pathways",
                    "3. Why These Fit",
                    "4. Skills Required",
                    "5. Learning Path or Preparation Path",
                    "6. Career Opportunities",
                    "7. Final Advice",
                ]
            )
        elif analysis.intent == "exam_guidance":
            instructions.extend(
                [
                    "Structure the answer with these sections:",
                    "1. Direct Answer",
                    "2. Related Exam / Exam Path",
                    "3. Eligibility or Stage-Based Relevance",
                    "4. Preparation / Next Steps",
                    "5. Final Advice",
                ]
            )
        elif analysis.intent == "eligibility_check":
            instructions.extend(
                [
                    "Structure the answer with these sections:",
                    "1. Direct Answer",
                    "2. What the available evidence supports",
                    "3. Missing details or limitations",
                    "4. Next Step",
                ]
            )
        elif analysis.intent == "learning_path":
            instructions.extend(
                [
                    "Structure the answer with these sections:",
                    "1. Direct Answer",
                    "2. Step-by-Step Path",
                    "3. Skills / Preparation Needed",
                    "4. Career or Exam Opportunities",
                    "5. Final Advice",
                    "If the evidence only shows a later stage like 10+2, explicitly say that the available evidence starts from that later stage.",
                    "Do not mention any exam unless it appears explicitly in the evidence.",
                ]
            )
        elif analysis.intent == "skills_guidance":
            instructions.extend(
                [
                    "Structure the answer with these sections:",
                    "1. Direct Answer",
                    "2. Important Skills",
                    "3. Why These Skills Matter",
                    "4. How to Build Them",
                    "5. Final Advice",
                ]
            )
        else:
            instructions.extend(
                [
                    "Keep the answer structured and practical.",
                    "Use short headings where useful.",
                ]
            )

        if fused_evidence.top_careers:
            instructions.append(
                f"When relevant, stay grounded only in these evidence-supported career names: {', '.join(fused_evidence.top_careers[:6])}."
            )

        if fused_evidence.top_exams:
            instructions.append(
                f"When relevant, stay grounded only in these evidence-supported exam names: {', '.join(fused_evidence.top_exams[:6])}."
            )
        else:
            instructions.append("Do not mention any exam unless it appears explicitly in the evidence.")

        return "\n".join(f"- {item}" for item in instructions)

    # ============================================================
    # Evidence formatting
    # ============================================================

    def _build_evidence_block(self, fused_evidence: FusedEvidence) -> str:
        sections: List[str] = []

        kg_block = self._format_kg_block(fused_evidence)
        rag_block = self._format_rag_block(fused_evidence)
        summary_block = self._format_summary_block(fused_evidence)

        if summary_block:
            sections.append(summary_block)
        if kg_block:
            sections.append(kg_block)
        if rag_block:
            sections.append(rag_block)

        full_text = "\n\n".join(section for section in sections if section.strip())
        return trim_text(full_text, max_chars=self.max_context_length)

    def _format_summary_block(self, fused_evidence: FusedEvidence) -> str:
        lines: List[str] = []

        if fused_evidence.top_careers:
            lines.append(f"Top Careers: {', '.join(fused_evidence.top_careers[:6])}")
        if fused_evidence.top_exams:
            lines.append(f"Top Exams: {', '.join(fused_evidence.top_exams[:6])}")
        if fused_evidence.top_skills:
            lines.append(f"Top Skills: {', '.join(fused_evidence.top_skills[:8])}")

        if not lines:
            return ""

        return "[EVIDENCE SUMMARY]\n" + "\n".join(lines)

    def _format_kg_block(self, fused_evidence: FusedEvidence) -> str:
        if not fused_evidence.kg_items:
            return ""

        lines = ["[KNOWLEDGE GRAPH FACTS]"]
        for idx, item in enumerate(fused_evidence.kg_items, start=1):
            title = clean_text(item.title or "")
            content = clean_text(item.content or "")

            if title and content:
                lines.append(f"{idx}. {title}: {content}")
            elif title:
                lines.append(f"{idx}. {title}")
            elif content:
                lines.append(f"{idx}. {content}")

        return "\n".join(lines)

    def _format_rag_block(self, fused_evidence: FusedEvidence) -> str:
        if not fused_evidence.rag_items:
            return ""

        lines = ["[DOCUMENT EVIDENCE]"]
        for idx, item in enumerate(fused_evidence.rag_items, start=1):
            meta = item.metadata or {}
            career = clean_text(str(meta.get("career") or ""))
            section = clean_text(str(meta.get("section") or ""))
            pages = clean_text(str(meta.get("pages") or ""))

            header_parts = []
            if career:
                header_parts.append(f"Career={career}")
            if section:
                header_parts.append(f"Section={section}")
            if pages:
                header_parts.append(f"Pages={pages}")

            header = " | ".join(header_parts)
            text = clean_text(item.text or "")

            if header:
                lines.append(f"{idx}. {header}")
                lines.append(f"   {text}")
            else:
                lines.append(f"{idx}. {text}")

        return "\n".join(lines)


# ============================================================
# Convenience function
# ============================================================

def build_prompt_package(
    user_query: str,
    analysis: QueryAnalysis,
    fused_evidence: Optional[FusedEvidence] = None,
    routing_decision: Optional[RoutingDecision] = None,
    extra_instruction: str = "",
) -> Dict[str, Any]:
    builder = PromptBuilder()
    return builder.build(
        user_query=user_query,
        analysis=analysis,
        fused_evidence=fused_evidence,
        routing_decision=routing_decision,
        extra_instruction=extra_instruction,
    )