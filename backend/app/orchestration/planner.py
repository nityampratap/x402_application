import os
import json
import re
from typing import Dict, Any, List
from app.orchestration.state import InvestigationPlan
from app.core.config import get_settings
from app.reasoning.claim_understanding import get_claim_understanding_engine
from app.reasoning.query_generator import get_query_generator

def normalize_claim(claim: str) -> Dict[str, Any]:
    """
    Decomposes raw claim into normalized semantic representation with explicit polarity analysis.
    Distinguishes positive vs negated propositions (e.g. 'X is Y' vs 'X is not Y').
    """
    claim_lower = claim.lower().strip()
    
    negation_pattern = re.compile(
        r"\b(not|never|no|no longer|isn't|isnt|wasn't|wasnt|aren't|arent|weren't|werent|doesn't|doesnt|didn't|didnt|cannot|can't|false|incorrect|denies|denied|without|lack of|fail|failed|failing|fails)\b",
        re.IGNORECASE
    )
    negation_matches = negation_pattern.findall(claim_lower)
    
    is_negated = (len(negation_matches) % 2 == 1)
    
    cleaned_prop = negation_pattern.sub("", claim_lower)
    cleaned_prop = re.sub(r"\s+", " ", cleaned_prop).strip()

    return {
        "raw_claim": claim,
        "polarity": "NEGATED" if is_negated else "POSITIVE",
        "is_negated": is_negated,
        "negation_terms": negation_matches,
        "underlying_proposition": cleaned_prop
    }

class ClaimPlanner:
    def __init__(self):
        self.settings = get_settings()
        self.understanding_engine = get_claim_understanding_engine()
        self.query_generator = get_query_generator()

    async def create_plan(self, claim: str, image_url: str = "") -> InvestigationPlan:
        structured_claim = await self.understanding_engine.parse_claim(claim)
        normalized = normalize_claim(claim)
        normalized["structured_claim"] = structured_claim.to_dict()

        # Generate dual queries (direct investigation + counter-claim queries)
        generated_queries = self.query_generator.generate_queries(structured_claim)

        sub_questions = []
        for q in generated_queries:
            sub_questions.append({
                "question": q["query"],
                "agent_type": q["agent_type"]
            })

        has_image = bool(image_url and image_url.strip()) or any(kw in claim.lower() for kw in ["image", "photo", "picture", "screenshot", "chart", "diagram", "document scan"])
        if has_image:
            sub_questions.append({
                "question": f"Perform multimodal visual analysis and visual verification on image reference regarding: '{claim}'",
                "agent_type": "image_analysis"
            })

        return InvestigationPlan(claim=claim, sub_questions=sub_questions, normalized_claim=normalized)

_planner_instance = None

def get_planner() -> ClaimPlanner:
    global _planner_instance
    if _planner_instance is None:
        _planner_instance = ClaimPlanner()
    return _planner_instance
