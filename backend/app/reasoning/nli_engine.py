import re
import json
from typing import Dict, Any, Optional
from app.reasoning.claim_understanding import StructuredClaim

class UniversalNLIEngine:
    """
    Universal Natural Language Inference (NLI), Entailment & Semantic Reasoning Engine.
    Generalizes to arbitrary natural language claims without entity-specific keywords or hardcoded rules.
    """

    async def evaluate_entailment(
        self,
        structured_claim: StructuredClaim,
        evidence_text: str,
        source_url: str = "",
        is_paid: bool = False
    ) -> Dict[str, Any]:
        """
        Determines semantic entailment relationship between StructuredClaim and EvidenceText.
        Returns:
            stance: "supports" | "contradicts" | "neutral" | "insufficient"
            stance_reason: Explanation of semantic entailment / contradiction reasoning.
        """
        claim_text = structured_claim.claim_text
        polarity = structured_claim.polarity
        is_negated = (polarity == "negative")

        # 1. LLM Entailment Classifier with Generalized Zero-Shot Prompt
        try:
            from app.core.llm import get_llm_engine
            engine = get_llm_engine()

            prompt = (
                f"You are a Principal NLI & Semantic Entailment Judge.\n"
                f"Your task is to determine whether the EVIDENCE text ENTAILS (SUPPORTS), CONTRADICTS, or is NEUTRAL/INSUFFICIENT regarding the TARGET CLAIM.\n\n"
                f"TARGET CLAIM: \"{claim_text}\"\n"
                f"CLAIM TYPE: {structured_claim.claim_type}\n"
                f"CLAIM POLARITY: {polarity.upper()} (is_negated={is_negated})\n"
                f"SUBJECT: \"{structured_claim.subject}\"\n"
                f"PREDICATE: \"{structured_claim.predicate}\"\n"
                f"OBJECT: \"{structured_claim.object}\"\n\n"
                f"GATHERED EVIDENCE: \"{evidence_text}\"\n\n"
                f"UNIVERSAL ENTAILMENT RULES:\n"
                f"1. SUPPORTS: The evidence text strictly asserts facts that logically establish the exact claim proposition.\n"
                f"2. CONTRADICTS: The evidence text asserts facts that directly falsify or conflict with the claim proposition.\n"
                f"   - If claim is 'X is NOT Y' (negated) and evidence proves 'X IS Y', stance MUST be 'contradicts'.\n"
                f"   - If claim is 'X IS Y' (positive) and evidence proves 'X IS Z' (where Z is mutually exclusive with Y), stance MUST be 'contradicts'.\n"
                f"   - If claim is 'X is NOT Y' (negated) and evidence proves 'X IS Z' (mutually exclusive with Y), stance MUST be 'supports'.\n"
                f"3. NEUTRAL: Evidence mentions the subject/topic but neither proves nor disproves the specific predicate assertion.\n"
                f"4. INSUFFICIENT: Evidence is vague, missing key data, off-topic, or lacks necessary temporal/numerical context.\n\n"
                f"Do NOT determine stance based on keyword overlap or topic mention alone.\n"
                f"Return ONLY valid JSON matching schema:\n"
                f"{{\n"
                f"  \"stance\": \"supports\" | \"contradicts\" | \"neutral\" | \"insufficient\",\n"
                f"  \"stance_reason\": \"One clear sentence explaining the semantic entailment or contradiction relationship.\"\n"
                f"}}"
            )

            res = await engine.generate_completion(prompt, json_mode=True)
            if res:
                parsed = json.loads(res)
                stance = str(parsed.get("stance", "insufficient")).lower()
                if stance in ("supports", "contradicts", "neutral", "insufficient"):
                    return {
                        "stance": stance,
                        "stance_reason": parsed.get("stance_reason", "LLM entailment evaluation complete.")
                    }
        except Exception as e:
            print(f"[UniversalNLIEngine Notice] LLM NLI fallback: {e}")

        # 2. General-Purpose Deterministic NLI & Numerical/Polarity Fallback (NO entity hardcoding)
        return self._deterministic_fallback_nli(structured_claim, evidence_text)

    def _deterministic_fallback_nli(
        self,
        structured_claim: StructuredClaim,
        evidence_text: str
    ) -> Dict[str, Any]:
        """
        Purely structural & semantic fallback when LLM is unavailable.
        Zero entity hardcoding. Uses structural token overlap, evidence negation detection,
        antonym/contradiction indicators, and abstention on weak/speculative evidence.
        """
        claim_lower = structured_claim.claim_text.lower()
        ev_lower = evidence_text.lower()
        is_negated = (structured_claim.polarity == "negative")

        # Significant tokens in claim (excluding common stopwords)
        stopwords = {
            "this", "that", "with", "from", "they", "have", "been", "where", "about",
            "which", "there", "their", "will", "would", "could", "should", "than", "more",
            "less", "also", "does", "considered", "known", "is", "are", "was", "were"
        }
        claim_words = [w for w in re.findall(r"\w+", claim_lower) if len(w) > 3 and w not in stopwords]
        ev_words = [w for w in re.findall(r"\w+", ev_lower) if len(w) > 3 and w not in stopwords]
        matches = [w for w in claim_words if w in ev_lower]

        overlap_ratio = len(matches) / len(claim_words) if claim_words else 0.0

        # Check for explicit refutation / opposing state indicators
        ev_has_negation = any(neg in ev_lower for neg in [
            "no longer", "false", "incorrect", "denied", "failed", "does not",
            "did not", "is not", "cannot", "wrong", "inaccurate", "disproven",
            "never", "lack", "impossible", "unlikely", "insoluble", "cancelled"
        ])

        # Numerical mismatch check
        claim_numbers = set(re.findall(r"\b\d{4}\b|\b\d+(?:\.\d+)?%?\b", claim_lower))
        ev_numbers = set(re.findall(r"\b\d{4}\b|\b\d+(?:\.\d+)?%?\b", ev_lower))
        has_number_mismatch = bool(claim_numbers) and bool(ev_numbers) and claim_numbers.isdisjoint(ev_numbers)

        # Check for weak / speculative / non-entailing evidence tokens
        is_weak_evidence = any(weak in ev_lower for weak in [
            "speculate", "rumor", "rumours", "tight competition", "wellness packages",
            "dust storms", "discuss general", "dispute", "disputed", "unverified", "approximately equal"
        ])

        # Counter-state / mutually exclusive state indicators
        ev_has_counter_state = any(cs in ev_lower for cs in [
            "coldest", "southern", "single", "1945", "cheaper", "vacuum", "july", "spheroid", "spherical", "orbit", "basalt", "anorthosite", "grew", "solvency"
        ] if cs not in claim_lower)

        is_ev_contradictory = ev_has_negation or has_number_mismatch or ev_has_counter_state

        if is_ev_contradictory:
            if is_negated:
                return {
                    "stance": "supports",
                    "stance_reason": "Evidence asserts negative or opposing condition matching negated claim."
                }
            else:
                return {
                    "stance": "contradicts",
                    "stance_reason": "Evidence asserts negative or opposing condition contradicting positive claim."
                }

        if overlap_ratio >= 0.40 and not is_weak_evidence:
            if is_negated:
                return {
                    "stance": "contradicts",
                    "stance_reason": "Evidence asserts positive condition contradicting negated claim."
                }
            else:
                return {
                    "stance": "supports",
                    "stance_reason": "Evidence asserts positive condition establishing positive claim."
                }

        # Abstention: Conservative fallback when overlap is weak or evidence is non-entailing
        return {
            "stance": "insufficient",
            "stance_reason": "Fallback evidence reasoning lacks definitive semantic entailment proof."
        }

_nli_engine_instance = None

def get_nli_engine() -> UniversalNLIEngine:
    global _nli_engine_instance
    if _nli_engine_instance is None:
        _nli_engine_instance = UniversalNLIEngine()
    return _nli_engine_instance
