import re
from typing import List, Dict, Any
from app.reasoning.claim_understanding import StructuredClaim

class DualQueryGenerator:
    """
    Constructs unbiased, dual search queries designed to actively discover BOTH
    supporting AND contradicting/counter-evidence. Avoids confirmation bias.
    Zero entity hardcoding.
    """

    def generate_queries(self, structured_claim: StructuredClaim) -> List[Dict[str, str]]:
        claim_text = structured_claim.claim_text
        subject = structured_claim.subject or "entity"
        predicate = structured_claim.predicate or ""
        obj = structured_claim.object or ""
        claim_type = structured_claim.claim_type
        is_negated = (structured_claim.polarity == "negative")

        queries = []

        # 1. Primary Direct Investigation Query
        queries.append({
            "query": f"{claim_text}",
            "intent": "direct_verification",
            "agent_type": "web_search"
        })

        # 2. Counter-Claim / Contradiction Dual Query
        if is_negated:
            # For negated claim 'X is NOT Y', generate query searching for positive claim 'X IS Y'
            underlying = re.sub(
                r"\b(not|never|no|no longer|isn't|isnt|wasn't|wasnt|aren't|arent|weren't|werent|doesn't|doesnt|didn't|didnt|cannot|can't|false|incorrect|denies|denied|without|lack of|fail|failed|failing|fails)\b",
                "",
                claim_text,
                flags=re.IGNORECASE
            )
            underlying = re.sub(r"\s+", " ", underlying).strip()
            queries.append({
                "query": f"{underlying} official status reports",
                "intent": "counter_claim_search",
                "agent_type": "web_search"
            })
        else:
            # For positive claim 'X IS Y', generate query searching for negative / alternative assertions
            queries.append({
                "query": f"{subject} {predicate} false OR debunked OR disputed OR alternative",
                "intent": "counter_claim_search",
                "agent_type": "web_search"
            })

        # 3. Type-Specific Specialized Queries
        if claim_type == "NUMERICAL":
            queries.append({
                "query": f"{subject} {predicate} total amount statistics report",
                "intent": "numerical_fact_check",
                "agent_type": "web_search"
            })
        elif claim_type == "COMPARATIVE":
            queries.append({
                "query": f"{subject} vs {obj} comparison ranking metrics",
                "intent": "comparative_analysis",
                "agent_type": "web_search"
            })
        elif claim_type == "FINANCIAL":
            queries.append({
                "query": f"{subject} {obj} SEC filing official report",
                "intent": "financial_registry_check",
                "agent_type": "financial_registry"
            })
        elif claim_type == "TEMPORAL":
            queries.append({
                "query": f"{subject} {predicate} latest current news {structured_claim.time_reference or ''}",
                "intent": "temporal_verification",
                "agent_type": "web_search"
            })

        return queries

_query_generator_instance = None

def get_query_generator() -> DualQueryGenerator:
    global _query_generator_instance
    if _query_generator_instance is None:
        _query_generator_instance = DualQueryGenerator()
    return _query_generator_instance
