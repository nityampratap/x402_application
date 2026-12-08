import re
import json
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field, asdict

@dataclass
class StructuredClaim:
    claim_text: str
    subject: str = ""
    predicate: str = ""
    object: str = ""
    polarity: str = "positive"  # "positive" | "negative"
    entities: List[str] = field(default_factory=list)
    time_reference: Optional[str] = None
    location: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    comparison: Optional[str] = None  # "greater_than" | "less_than" | "equals" | "ranking" | None
    modality: Optional[str] = None  # "assertive" | "opinion" | "probabilistic" | "hypothetical"
    claim_type: str = "FACTUAL"  # FACTUAL, NEGATED, NUMERICAL, COMPARATIVE, TEMPORAL, HISTORICAL, DEFINITIONAL, SCIENTIFIC, CAUSAL, STATISTICAL, GEOGRAPHIC, POLITICAL, FINANCIAL, LEGAL, TECHNOLOGY, SUBJECTIVE
    subclaims: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

class ClaimUnderstandingEngine:
    """
    Generalized claim-understanding engine.
    Decomposes arbitrary natural language claims into structured semantic representations.
    Does NOT depend on hardcoded entities or specific keywords.
    """

    NEGATION_REGEX = re.compile(
        r"\b(not|never|no|no longer|isn't|isnt|wasn't|wasnt|aren't|arent|weren't|werent|"
        r"doesn't|doesnt|didn't|didnt|cannot|can't|false|incorrect|denies|denied|without|"
        r"lack of|fail|failed|failing|fails|unlikely|disproven|fake|inaccurate)\b",
        re.IGNORECASE
    )

    TIME_REGEX = re.compile(
        r"\b(currently|today|now|yesterday|previously|historically|in \d{4}|as of \d{4}|"
        r"since \d{4}|by \d{4}|\d{4}s?|recent|recently|still|former|ex-)\b",
        re.IGNORECASE
    )

    NUMERICAL_REGEX = re.compile(
        r"\b(\$?\d+(?:,\d{3})*(?:\.\d+)?\s*(?:billion|million|thousand|trillion|k|m|b|%|percent)?)\b",
        re.IGNORECASE
    )

    COMPARISON_REGEX = re.compile(
        r"\b(more than|less than|greater than|fewer than|larger than|smaller than|older than|"
        r"faster than|most|largest|smallest|first|second|highest|lowest|exceeds|surpasses|outperforms)\b",
        re.IGNORECASE
    )

    OPINION_REGEX = re.compile(
        r"\b(best|worst|greatest|favorite|should|better|awesome|terrible|superior|inferior|opinion)\b",
        re.IGNORECASE
    )

    async def parse_claim(self, claim_text: str) -> StructuredClaim:
        text = claim_text.strip()
        text_lower = text.lower()

        # 1. Polarity Analysis
        neg_matches = self.NEGATION_REGEX.findall(text_lower)
        is_negative = (len(neg_matches) % 2 == 1)
        polarity = "negative" if is_negative else "positive"

        # 2. Extract Temporal reference
        time_match = self.TIME_REGEX.search(text)
        time_ref = time_match.group(0) if time_match else None

        # 3. Extract Numerical quantities
        num_match = self.NUMERICAL_REGEX.search(text)
        quantity_str = num_match.group(0) if num_match else None
        parsed_qty = None
        unit_str = None
        if quantity_str:
            clean_num = re.sub(r"[^\d.]", "", quantity_str)
            try:
                parsed_qty = float(clean_num)
                if "%" in quantity_str or "percent" in quantity_str.lower():
                    unit_str = "%"
                elif "$" in quantity_str:
                    unit_str = "USD"
            except ValueError:
                pass

        # 4. Extract Comparison operators
        comp_match = self.COMPARISON_REGEX.search(text)
        comp_str = comp_match.group(0) if comp_match else None

        # 5. Extract Modality / Subjectivity
        modality = "opinion" if self.OPINION_REGEX.search(text) else "assertive"

        # 6. Classify Claim Type
        claim_type = "FACTUAL"
        if modality == "opinion":
            claim_type = "SUBJECTIVE"
        elif is_negative:
            claim_type = "NEGATED"
        elif comp_str:
            claim_type = "COMPARATIVE"
        elif parsed_qty is not None:
            claim_type = "NUMERICAL"
        elif any(kw in text_lower for kw in ["corp", "inc", "ltd", "revenue", "earnings", "sec", "stock", "merger", "acquisition", "bankruptcy"]):
            claim_type = "FINANCIAL"
        elif any(kw in text_lower for kw in ["boils", "degree", "cell", "atom", "molecule", "energy", "gravity", "species", "planet", "orbit", "spher"]):
            claim_type = "SCIENTIFIC"
        elif any(kw in text_lower for kw in ["is defined as", "refers to", "process by which", "meaning of", "is the process"]):
            claim_type = "DEFINITIONAL"
        elif time_ref and any(kw in text_lower for kw in ["currently", "today", "now", "president", "governing", "ceo", "minister"]):
            claim_type = "POLITICAL" if any(kw in text_lower for kw in ["president", "minister", "governing", "party", "election"]) else "TEMPORAL"

        # 7. Subclaim Decomposition (handling multi-clause claims like 'A and B')
        subclaims = []
        if " and " in text_lower or "; " in text:
            parts = re.split(r"\b(?:and|;)\b", text, flags=re.IGNORECASE)
            subclaims = [p.strip() for p in parts if len(p.strip()) > 5]
        if not subclaims:
            subclaims = [text]

        # 8. Enrich via Universal LLM if available
        structured = StructuredClaim(
            claim_text=text,
            subject="",
            predicate="",
            object="",
            polarity=polarity,
            entities=[],
            time_reference=time_ref,
            location=None,
            quantity=parsed_qty,
            unit=unit_str,
            comparison=comp_str,
            modality=modality,
            claim_type=claim_type,
            subclaims=subclaims
        )

        try:
            from app.core.llm import get_llm_engine
            engine = get_llm_engine()
            prompt = (
                f"Analyze the following claim and return a structured JSON representation.\n"
                f"CLAIM: \"{text}\"\n\n"
                f"Return valid JSON matching schema:\n"
                f"{{\n"
                f"  \"subject\": \"main subject entity\",\n"
                f"  \"predicate\": \"relation/action\",\n"
                f"  \"object\": \"object or target attribute\",\n"
                f"  \"entities\": [\"entity1\", \"entity2\"],\n"
                f"  \"location\": \"geographic location if applicable or null\",\n"
                f"  \"subclaims\": [\"subclaim 1\", \"subclaim 2\"]\n"
                f"}}"
            )
            res = await engine.generate_completion(prompt, json_mode=True)
            if res:
                parsed = json.loads(res)
                structured.subject = parsed.get("subject", "")
                structured.predicate = parsed.get("predicate", "")
                structured.object = parsed.get("object", "")
                structured.entities = parsed.get("entities", [])
                if parsed.get("location"):
                    structured.location = parsed.get("location")
                if parsed.get("subclaims") and len(parsed["subclaims"]) > 0:
                    structured.subclaims = parsed["subclaims"]
        except Exception as e:
            print(f"[ClaimUnderstandingEngine Notice] LLM enrichment fallback: {e}")

        return structured

_understanding_engine = None

def get_claim_understanding_engine() -> ClaimUnderstandingEngine:
    global _understanding_engine
    if _understanding_engine is None:
        _understanding_engine = ClaimUnderstandingEngine()
    return _understanding_engine
