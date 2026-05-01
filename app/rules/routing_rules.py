from __future__ import annotations

from typing import Dict, List, Literal, Set


RouteType = Literal[
    "kg_only",
    "rag_only",
    "kg_rag",
    "llm_fallback",
    "controlled_reject",
]


# ============================================================
# Supported intents / domains
# ============================================================

ALLOWED_DOMAINS: Set[str] = {
    "career_guidance",
    "career_recommendation",
    "exam_guidance",
    "eligibility_check",
    "learning_path",
    "skills_guidance",
    "emotional_support",
    "out_of_domain",
    "unknown",
}


# ============================================================
# Clear out-of-domain topics
# Keep this explicit and conservative.
# ============================================================

OUT_OF_DOMAIN_TOPICS: Set[str] = {
    "cricket",
    "football",
    "movie",
    "actor",
    "actress",
    "song",
    "weather",
    "sports score",
    "stock market",
    "share market",
    "programming bug",
    "coding bug",
    "debug my code",
    "recipe",
    "politics",
    "shopping",
    "travel booking",
    "medical diagnosis",
    "legal advice",
    "iphone",
    "android phone",
    "laptop price",
}


# ============================================================
# Strong and weak domain signals
# Strong = enough to strongly suggest education/career domain
# Weak   = useful support signals but not enough alone
# ============================================================

STRONG_STAGE_KEYWORDS: List[str] = [
    "10th",
    "12th",
    "class 10",
    "class 12",
    "intermediate",
    "diploma",
    "iti",
    "undergraduate",
    "graduation",
    "postgraduate",
    "after 10th",
    "after 12th",
    "after diploma",
    "after iti",
    "after degree",
    "after btech",
    "after b.e",
    "after bsc",
    "after bcom",
    "after ba",
    "after bba",
]

STRONG_EDUCATION_KEYWORDS: List[str] = [
    "study",
    "studies",
    "course",
    "courses",
    "stream",
    "streams",
    "education",
    "higher studies",
    "subject",
    "subjects",
    "college",
    "degree",
    "diploma",
    "qualification",
    "academic",
    "academics",
]

WEAK_EDUCATION_KEYWORDS: List[str] = [
    "future",
    "option",
    "options",
    "best",
    "good",
    "better",
    "choose",
    "choice",
    "next",
]

# ============================================================
# Natural student-language phrases
# These are important because students do not write formal queries.
# ============================================================

STUDY_PATH_PHRASES: List[str] = [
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
    "which stream should i take",
    "what stream should i take",
    "how to become",
    "career path",
    "learning path",
    "roadmap",
    "step by step",
]

CAREER_QUERY_PHRASES: List[str] = [
    "career options",
    "career recommendation",
    "recommend a career",
    "suitable career",
    "which career",
    "what career",
    "future career options",
    "what jobs can i get",
    "what job can i get",
    "career choices",
    "career guidance",
    "unfamiliar career options",
]

SKILL_QUERY_PHRASES: List[str] = [
    "skills required",
    "required skills",
    "technical skills",
    "soft skills",
    "what skills do i need",
    "which skills do i need",
    "what skills",
    "which skills",
    "learn skills",
    "improve skills",
    "develop skills",
]

INTEREST_KEYWORDS: List[str] = [
    "i am interested in",
    "interested in",
    "i like",
    "i love",
    "i enjoy",
    "passionate about",
    "good at",
    "strong in",
    "want to work in",
]

EMOTIONAL_SUPPORT_KEYWORDS: List[str] = [
    "career confusion",
    "confused about my career",
    "stressed about my future",
    "worried about career",
    "career tension",
    "feeling lost",
    "don't know what to do with my career",
    "do not know what to do with my career",
    "i am confused",
    "i'm confused",
    "i feel lost",
    "not sure what to do",
]


# ============================================================
# Factual / exam / eligibility terms
# ============================================================

FACTUAL_KEYWORDS: List[str] = [
    "eligibility",
    "eligible",
    "requirement",
    "requirements",
    "criteria",
    "qualification",
    "qualifications",
    "age limit",
    "cutoff",
    "selection process",
    "syllabus",
    "exam pattern",
    "admission process",
]

EXAM_QUERY_KEYWORDS: List[str] = [
    "exam",
    "exams",
    "entrance exam",
    "competitive exam",
    "entrance test",
    "competitive test",
    "government exam",
    "exam after 12th",
    "exam after degree",
    "civil services",
]


# ============================================================
# Domain entity keywords
# ============================================================

STREAM_KEYWORDS: List[str] = [
    "mpc",
    "bipc",
    "cec",
    "mec",
    "commerce",
    "science",
    "arts",
    "humanities",
]

DEGREE_KEYWORDS: List[str] = [
    "btech",
    "b.e",
    "be",
    "bsc",
    "b.sc",
    "bcom",
    "b.com",
    "ba",
    "bba",
    "mbbs",
    "diploma",
    "iti",
    "mtech",
    "mba",
    "mca",
    "degree",
]

EXAM_KEYWORDS: List[str] = [
    "upsc",
    "ias",
    "ips",
    "ifs",
    "neet",
    "jee",
    "gate",
    "cat",
    "clat",
    "ssc",
    "rrb",
    "tnpsc",
    "civil services",
]

CAREER_KEYWORDS: List[str] = [
    "doctor",
    "engineer",
    "software engineer",
    "data scientist",
    "teacher",
    "lawyer",
    "chartered accountant",
    "ias officer",
    "ips officer",
    "designer",
    "scientist",
    "nurse",
    "pilot",
    "journalist",
    "business analyst",
    "musician",
    "physicist",
    "astrophysicist",
    "veterinarian",
    "pharmacist",
    "architect",
    "psychologist",
]

JOB_TYPE_KEYWORDS: List[str] = [
    "government job",
    "government jobs",
    "govt job",
    "govt jobs",
    "private job",
    "private jobs",
    "public sector",
    "startup",
    "startups",
    "business",
    "entrepreneurship",
]


# ============================================================
# Intent helper groups
# ============================================================

LEARNING_PATH_KEYWORDS: List[str] = sorted(
    set(STUDY_PATH_PHRASES + STRONG_STAGE_KEYWORDS + ["preparation path"])
)

RECOMMENDATION_KEYWORDS: List[str] = sorted(
    set(CAREER_QUERY_PHRASES + ["best career", "best course", "suitable option", "suitable options"])
)

SKILL_KEYWORDS: List[str] = sorted(set(SKILL_QUERY_PHRASES))


# ============================================================
# Combined domain vocabularies
# ============================================================

STRONG_DOMAIN_KEYWORDS: List[str] = sorted(
    set(
        STRONG_STAGE_KEYWORDS
        + STRONG_EDUCATION_KEYWORDS
        + STUDY_PATH_PHRASES
        + CAREER_QUERY_PHRASES
        + SKILL_QUERY_PHRASES
        + FACTUAL_KEYWORDS
        + EXAM_QUERY_KEYWORDS
        + STREAM_KEYWORDS
        + DEGREE_KEYWORDS
        + EXAM_KEYWORDS
        + CAREER_KEYWORDS
        + JOB_TYPE_KEYWORDS
    )
)

WEAK_DOMAIN_KEYWORDS: List[str] = sorted(
    set(
        WEAK_EDUCATION_KEYWORDS
        + ["career", "careers", "job", "jobs", "future", "opportunity", "opportunities", "path", "pathway"]
    )
)

CAREER_DOMAIN_KEYWORDS: List[str] = sorted(
    set(
        STRONG_DOMAIN_KEYWORDS
        + WEAK_DOMAIN_KEYWORDS
        + INTEREST_KEYWORDS
        + EMOTIONAL_SUPPORT_KEYWORDS
    )
)


# ============================================================
# Routing policy
# Keep this simple.
# ============================================================

INTENT_ROUTE_PREFERENCE: Dict[str, RouteType] = {
    "career_guidance": "kg_rag",
    "career_recommendation": "kg_rag",
    "exam_guidance": "kg_rag",
    "eligibility_check": "kg_only",
    "learning_path": "kg_rag",
    "skills_guidance": "rag_only",
    "emotional_support": "llm_fallback",
    "out_of_domain": "controlled_reject",
    "unknown": "llm_fallback",
}

RETRIEVAL_TRIGGER_RULES: Dict[str, Dict[str, bool]] = {
    "career_guidance": {"use_kg": True, "use_rag": True},
    "career_recommendation": {"use_kg": True, "use_rag": True},
    "exam_guidance": {"use_kg": True, "use_rag": True},
    "eligibility_check": {"use_kg": True, "use_rag": False},
    "learning_path": {"use_kg": True, "use_rag": True},
    "skills_guidance": {"use_kg": False, "use_rag": True},
    "emotional_support": {"use_kg": False, "use_rag": False},
    "out_of_domain": {"use_kg": False, "use_rag": False},
    "unknown": {"use_kg": False, "use_rag": False},
}


# ============================================================
# Minimal thresholds
# Keep only the few that are actually useful.
# ============================================================

MIN_DOMAIN_SIGNAL_CONFIDENCE = 0.35
WEAK_IN_DOMAIN_CONFIDENCE = 0.20
SHORT_QUERY_TOKEN_TOLERANCE = 2