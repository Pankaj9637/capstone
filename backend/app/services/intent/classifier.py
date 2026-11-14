import re
from typing import Tuple, Optional
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from app.services.llm.local_llm import local_chat_model
from app.core.config import settings
from app.core.logging import logger

TAXONOMY = [
    "Greeting",
    "Admissions",
    "Courses and programs",
    "Fees and payments",
    "Examinations and results",
    "Scholarships",
    "Hostel and accommodation",
    "Placements and careers",
    "Academic calendar and deadlines",
    "Campus facilities",
    "Faculty and departments",
    "Contact information",
    "Other",
    "Unclear"
]

KEYWORD_RULES = {
    "Greeting": [
        r"^hi\b", r"^hello\b", r"^hey\b", r"^namaste\b", r"^greetings\b",
        r"^good\s*(morning|afternoon|evening)\b",
        r"\bwho\s+are\s+you\b", r"\bwhat\s+is\s+your\s+name\b", r"\bwhat\s+can\s+you\s+do\b"
    ],
    "Fees and payments": [r"\bfee\b", r"\bfees\b", r"\btuition\b", r"\bpayment\b", r"\brefund\b", r"\bcost\b"],
    "Hostel and accommodation": [r"\bhostel\b", r"\baccommodation\b", r"\broom\b", r"\bmess\b", r"\bcurfew\b", r"\bdorm\b"],
    "Admissions": [r"\badmission\b", r"\badmissions\b", r"\beligibility\b", r"\bapply\b", r"\bapplication\b", r"\bcutoff\b"],
    "Examinations and results": [r"\bexam\b", r"\bexamination\b", r"\bmid-term\b", r"\bresult\b", r"\bgrading\b", r"\bgrade\b"],
    "Scholarships": [r"\bscholarship\b", r"\bwaiver\b", r"\bfinancial aid\b"],
    "Academic calendar and deadlines": [r"\bcalendar\b", r"\bdeadline\b", r"\bcommence\b", r"\bholidays\b", r"\bschedule\b"],
    "Placements and careers": [r"\bplacement\b", r"\bsalary\b", r"\brecruiter\b", r"\bjob\b", r"\bcareer\b", r"\bpackage\b"],
    "Campus facilities": [r"\blibrary\b", r"\bgym\b", r"\bmedical\b", r"\bhospital\b", r"\bsports\b", r"\blab\b"],
    "Contact information": [r"\bcontact\b", r"\bphone\b", r"\bemail\b", r"\boffice\b", r"\bhelpline\b"]
}


class IntentClassifier:
    """Institutional intent classifier for college visitor queries."""

    def __init__(self):
        self.taxonomy = TAXONOMY

    def classify_intent(self, text: str) -> Tuple[str, float]:
        """
        Classifies incoming query into institutional taxonomy.
        Returns (intent_name, confidence_score).
        """
        query_clean = text.lower().strip()
        
        # 0. Instant greeting check
        greeting_words = {"hi", "hello", "hey", "hola", "namaste", "greetings", "hii", "heyy"}
        if query_clean in greeting_words or re.match(r"^(hi|hello|hey|namaste)\b", query_clean):
            return "Greeting", 0.99

        if len(query_clean) < 3:
            return "Unclear", 0.3

        # 1. Deterministic heuristic matching
        best_intent = None
        best_matches = 0

        for intent, patterns in KEYWORD_RULES.items():
            matches = sum(1 for p in patterns if re.search(p, query_clean))
            if matches > best_matches:
                best_matches = matches
                best_intent = intent

        if best_intent and best_matches >= 1:
            confidence = min(0.98, 0.70 + (best_matches * 0.14))
            return best_intent, round(confidence, 2)

        return "Other", 0.50


intent_classifier = IntentClassifier()
