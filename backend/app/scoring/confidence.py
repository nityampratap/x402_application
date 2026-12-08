from typing import List, Dict, Any
from dataclasses import dataclass

@dataclass
class ConfidenceReport:
    overall_score: float
    paid_evidence_weight: float
    free_evidence_weight: float
    reliability_average: float
    consensus_summary: str
    verdict: str = "INCONCLUSIVE"  # SUPPORTED, REFUTED, INCONCLUSIVE

class ConfidenceScorer:
    """
    Stance-aware confidence scorer.
    
    The score reflects whether evidence SUPPORTS or CONTRADICTS the claim,
    weighted by each source's reliability. Simply finding reliable sources
    that mention the topic does NOT mean the claim is true.
    """

    # Stance multipliers: how each stance affects the confidence direction
    STANCE_WEIGHTS = {
        "supports":     +1.0,   # Full positive weight
        "contradicts":  -1.0,   # Full negative weight (LOWERS confidence)
        "neutral":       0.0,   # No directional weight
        "insufficient":  0.0,   # No directional weight
    }

    def calculate_confidence(self, claim: str, evidence_items: List[Dict[str, Any]]) -> ConfidenceReport:
        if not evidence_items:
            return ConfidenceReport(
                overall_score=0.0,
                paid_evidence_weight=0.0,
                free_evidence_weight=0.0,
                reliability_average=0.0,
                consensus_summary="No evidence items gathered.",
                verdict="INCONCLUSIVE"
            )

        supports_score = 0.0
        contradicts_score = 0.0
        neutral_count = 0
        paid_count = 0
        free_count = 0
        total_reliability = 0.0

        for item in evidence_items:
            reliability = item.get("reliability_score", 0.5)
            is_paid = item.get("is_paid", False)
            stance = item.get("stance", "insufficient").lower()

            # Paid sources get 1.5x weight multiplier
            source_weight = 1.5 if is_paid else 1.0

            if is_paid:
                paid_count += 1
            else:
                free_count += 1

            total_reliability += reliability

            weighted_contribution = reliability * source_weight

            if stance == "supports":
                supports_score += weighted_contribution
            elif stance == "contradicts":
                contradicts_score += weighted_contribution
            else:
                neutral_count += 1

        total_items = len(evidence_items)
        avg_reliability = total_reliability / total_items if total_items > 0 else 0.0

        # --- Core verdict & stance scoring logic ---
        support_items = sum(1 for i in evidence_items if i.get("stance", "").lower() == "supports")
        contradict_items = sum(1 for i in evidence_items if i.get("stance", "").lower() == "contradicts")
        insufficient_items = sum(1 for i in evidence_items if i.get("stance", "").lower() in ("insufficient", "neutral", ""))

        if support_items > 0 and contradict_items == 0:
            verdict = "SUPPORTED"
            # High confidence in SUPPORTED verdict scaling with evidence strength
            confidence = min(0.65 + supports_score * 0.15, 0.98)
        elif contradict_items > 0 and support_items == 0:
            verdict = "REFUTED"
            # High confidence in REFUTED verdict scaling with evidence strength
            confidence = min(0.65 + contradicts_score * 0.15, 0.98)
        elif support_items > 0 and contradict_items > 0:
            total_decisive = supports_score + contradicts_score
            support_ratio = supports_score / total_decisive if total_decisive > 0 else 0.5
            contradict_ratio = contradicts_score / total_decisive if total_decisive > 0 else 0.5

            if support_ratio > 0.65:
                verdict = "SUPPORTED"
                confidence = 0.50 + support_ratio * 0.40
            elif contradict_ratio > 0.65:
                verdict = "REFUTED"
                confidence = 0.50 + contradict_ratio * 0.40
            else:
                verdict = "INCONCLUSIVE"
                confidence = 0.40
        else:
            # All evidence is neutral/insufficient — inconclusive
            verdict = "INCONCLUSIVE"
            confidence = 0.30

        # Apply neutral / insufficient evidence dampening
        if neutral_count > 0 and total_items > 0:
            neutral_ratio = neutral_count / total_items
            if neutral_ratio > 0.5:
                confidence = confidence * (1.0 - neutral_ratio * 0.25)

        normalized_score = round(min(max(confidence, 0.05), 0.98), 2)

        consensus_summary = (
            f"Analyzed {total_items} evidence sources ({paid_count} paid x402, {free_count} open web). "
            f"Stance breakdown: {support_items} supporting, {contradict_items} contradicting, {neutral_count} neutral/insufficient. "
            f"Final Verdict: {verdict} ({int(normalized_score * 100)}% Confidence)."
        )

        return ConfidenceReport(
            overall_score=normalized_score,
            paid_evidence_weight=paid_count * 1.5,
            free_evidence_weight=free_count * 1.0,
            reliability_average=round(avg_reliability, 2),
            consensus_summary=consensus_summary,
            verdict=verdict
        )

    async def calculate_confidence_async(self, claim: str, evidence_items: List[Dict[str, Any]]) -> ConfidenceReport:
        """
        Two-pass scoring:
        1. First compute stance-based verdict & confidence from agent-reported stances
        2. Then refine with a final LLM judge call
        """
        # Pass 1: Stance-based scoring
        report = self.calculate_confidence(claim, evidence_items)
        
        if not evidence_items:
            return report

        # Pass 2: LLM Final Judge
        try:
            from app.core.llm import get_llm_engine
            engine = get_llm_engine()

            ev_lines = []
            for i, item in enumerate(evidence_items):
                stance = item.get("stance", "insufficient")
                stance_reason = item.get("stance_reason", "N/A")
                source_type = "PAID x402" if item.get("is_paid") else "OPEN WEB"
                ev_lines.append(
                    f"- Evidence {i+1} [{source_type}] (Stance: {stance.upper()}): "
                    f"{item.get('content_summary', 'N/A')}\n"
                    f"  Stance Reason: {stance_reason}"
                )
            ev_block = "\n".join(ev_lines)

            prompt = (
                f"You are the Lead EvidenceOS Verification AI Judge.\n"
                f"Your task is to determine the FINAL VERDICT for the target claim based on gathered evidence.\n\n"
                f"TARGET CLAIM: \"{claim}\"\n\n"
                f"GATHERED EVIDENCE & STANCES:\n{ev_block}\n\n"
                f"CRITICAL VERDICT RULES:\n"
                f"1. \"verdict\": MUST be 'SUPPORTED', 'REFUTED', or 'INCONCLUSIVE'.\n"
                f"   - SUPPORTED: Evidence predominantly confirms the claim as true.\n"
                f"   - REFUTED: Evidence predominantly demonstrates the claim is false/inaccurate.\n"
                f"   - INCONCLUSIVE: Evidence is missing, contradictory, or insufficient.\n"
                f"2. \"confidence_score\": MUST be a float from 0.05 to 0.98 representing how confident you are IN THIS VERDICT (not claim truth probability).\n"
                f"   - When evidence contradicts claim proposition P, verdict MUST be 'REFUTED' with high verdict confidence.\n"
                f"   - When evidence entails claim proposition P, verdict MUST be 'SUPPORTED' with high verdict confidence.\n"
                f"   - When evidence is conflicting, missing, or vague, verdict MUST be 'INCONCLUSIVE'.\n\n"
                f"Return ONLY valid JSON:\n{{\n"
                f"  \"verdict\": \"SUPPORTED\" | \"REFUTED\" | \"INCONCLUSIVE\",\n"
                f"  \"confidence_score\": 0.90,\n"
                f"  \"consensus_summary\": \"Two sentence explanation of your verdict and evidence findings\"\n"
                f"}}"
            )

            res_text = await engine.generate_completion(prompt, json_mode=True)
            if res_text:
                import json
                parsed = json.loads(res_text)
                ai_score = parsed.get("confidence_score")
                ai_summary = parsed.get("consensus_summary")
                ai_verdict = parsed.get("verdict")

                if ai_verdict in ("SUPPORTED", "REFUTED", "INCONCLUSIVE"):
                    report.verdict = ai_verdict

                if ai_score is not None:
                    clean_score = round(min(max(float(ai_score), 0.05), 0.98), 2)
                    blended = round(report.overall_score * 0.4 + clean_score * 0.6, 2)
                    report.overall_score = blended

                if ai_summary:
                    report.consensus_summary = (
                        f"[{report.verdict}] {ai_summary} "
                        f"(Verdict Confidence: {int(report.overall_score * 100)}%)"
                    )

        except Exception as e:
            print(f"[ConfidenceScorer LLM Judge Error]: {e}")

        return report

_scorer_instance = None

def get_confidence_scorer() -> ConfidenceScorer:
    global _scorer_instance
    if _scorer_instance is None:
        _scorer_instance = ConfidenceScorer()
    return _scorer_instance
