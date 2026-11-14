import re
from typing import List, Dict, Set
from app.core.config import settings
from app.core.logging import logger


# Domain-specific terminology mapping for college knowledge retrieval
INSTITUTIONAL_SYNONYMS: Dict[str, List[str]] = {
    "fees": ["tuition fees", "fee schedule", "charges", "payment"],
    "cost": ["fees", "tuition", "charges"],
    "hostel": ["hostel accommodation", "room occupancy", "boarding"],
    "stay": ["hostel", "accommodation"],
    "admission": ["eligibility criteria", "application process", "intake capacity"],
    "apply": ["application form", "registration", "admissions"],
    "late fee": ["delayed payment penalty", "surcharge", "installment default"],
    "overdue": ["late fee", "penalty", "default"],
    "ug": ["undergraduate", "bachelor degree", "b.des", "bba", "b.sc", "b.tech"],
    "pg": ["postgraduate", "master degree", "diploma", "m.tech"],
    "scholarship": ["financial aid", "merit scholarship", "fee waiver"],
    "placement": ["recruitment", "overseas jobs", "internship", "hiring"],
    "vc": ["vice chancellor", "apoorva palkar"],
    "head": ["vice chancellor", "director", "chairperson"],
    "foreign language": ["japanese", "german", "hebrew", "french"],
    "swachh bharat": ["sant gadge baba", "housekeeping", "facility management"],
    "btech": ["b.tech", "computer technology", "mechatronics engineering", "information technology"],
    "b.tech": ["btech", "computer technology", "mechatronics engineering", "information technology"],
    "ct": ["computer technology", "b.tech in computer technology", "skill program in computer technology"],
    "location": ["campuses", "centres", "pune", "thane", "nagpur", "mumbai", "kharghar", "vidyavihar", "campus details and addresses"],
    "locations": ["campuses", "centres", "pune", "thane", "nagpur", "mumbai", "kharghar", "vidyavihar", "campus details and addresses"],
    "campus": ["pune campus", "thane campus", "nagpur campus", "kharghar campus", "vidyavihar campus", "campuses at"],
    "campuses": ["pune campus", "thane campus", "nagpur campus", "kharghar campus", "vidyavihar campus", "campuses at"],
    "where": ["campuses at", "campus locations", "pune", "thane", "nagpur", "kharghar", "mumbai"],
    "branch": ["specialisation", "programme", "course", "department"],
    "branches": ["specialisations", "programmes", "courses", "departments"],
}


class QueryTransformer:
    """
    Query Transformation & Expansion service.
    Normalizes colloquial student queries into institutional terminology
    and generates targeted query variations for higher retrieval recall.
    """

    def __init__(self):
        self.synonyms = INSTITUTIONAL_SYNONYMS

    def expand_terms(self, query: str) -> List[str]:
        """
        Rule-based fast deterministic expansion:
        Identifies colloquial keywords and appends corresponding formal institutional terms.
        """
        lowered = query.lower()
        expanded_terms: Set[str] = set()

        for trigger, expansions in self.synonyms.items():
            # Match whole word or exact phrase
            pattern = r'\b' + re.escape(trigger) + r'\b'
            if re.search(pattern, lowered):
                expanded_terms.update(expansions)

        return list(expanded_terms)

    def generate_search_queries(self, raw_query: str) -> List[str]:
        """
        Generates a bounded set of query variations (typically 2):
        1. Original visitor query (preserves raw intent)
        2. Expanded institutional query (incorporates formal terms)
        """
        queries = [raw_query.strip()]
        expansions = self.expand_terms(raw_query)

        if expansions:
            # Combine top 3-4 institutional expansion terms with the query
            expanded_query = f"{raw_query} {' '.join(expansions[:4])}"
            queries.append(expanded_query)

        return queries


# Global singleton
query_transformer = QueryTransformer()
