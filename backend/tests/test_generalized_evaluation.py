import pytest
from typing import List, Dict, Any
from app.reasoning.claim_understanding import get_claim_understanding_engine
from app.reasoning.nli_engine import get_nli_engine
from app.scoring.confidence import get_confidence_scorer

# ── 50-Case Generalization Test Suite ─────────────────────────────────────

TEST_CASES_50: List[Dict[str, Any]] = [
    # ── Category 1: SUPPORTED Cases (10 cases) ─────────────────────────────
    {"id": "S01", "claim": "Paris is the capital of France", "evidence": "Paris is officially the capital and most populous city of France.", "expected": "SUPPORTED"},
    {"id": "S02", "claim": "Water boils at 100 degrees Celsius at standard sea level pressure", "evidence": "At standard atmospheric pressure of 1 atm, water boils at exactly 100°C.", "expected": "SUPPORTED"},
    {"id": "S03", "claim": "Photosynthesis is the process by which plants convert light energy into chemical energy", "evidence": "Photosynthesis is a biological process used by plants to synthesize nutrients using sunlight.", "expected": "SUPPORTED"},
    {"id": "S04", "claim": "Company Alpha employs more than 10,000 workers", "evidence": "Official disclosures state Company Alpha currently has a total global workforce of 14,500 active employees.", "expected": "SUPPORTED"},
    {"id": "S05", "claim": "Mount Everest is located on the border between Nepal and China", "evidence": "Mount Everest is situated in the Himalayas along the international border separating Nepal and Tibet Autonomous Region of China.", "expected": "SUPPORTED"},
    {"id": "S06", "claim": "Smoking increases the risk of developing lung cancer", "evidence": "Extensive medical research establishes a direct causal link between cigarette smoking and elevated lung cancer risk.", "expected": "SUPPORTED"},
    {"id": "S07", "claim": "The United States Constitution was adopted in 1787", "evidence": "The Constitutional Convention in Philadelphia formally signed the US Constitution on September 17, 1787.", "expected": "SUPPORTED"},
    {"id": "S08", "claim": "Light travels faster than sound in Earth's atmosphere", "evidence": "Light travels at roughly 300,000 km/s in air, whereas sound travels at only 343 m/s.", "expected": "SUPPORTED"},
    {"id": "S09", "claim": "Tokyo is the largest metropolitan area by population", "evidence": "Greater Tokyo is demographically recognized as the world's most populous metropolitan area.", "expected": "SUPPORTED"},
    {"id": "S10", "claim": "Python is a high-level programming language", "evidence": "Python is widely documented as an interpreted, high-level general-purpose programming language.", "expected": "SUPPORTED"},

    # ── Category 2: REFUTED Cases (10 cases) ───────────────────────────────
    {"id": "R01", "claim": "The Moon is made of green cheese", "evidence": "Lunar rock samples collected during Apollo missions prove the Moon consists of basalt and anorthosite rock.", "expected": "REFUTED"},
    {"id": "R02", "claim": "Australia is located in the Northern Hemisphere", "evidence": "Australia is entirely situated in the Southern Hemisphere surrounded by the Indian and Pacific Oceans.", "expected": "REFUTED"},
    {"id": "R03", "claim": "Sun revolves around the Earth", "evidence": "Heliocentric astronomical models establish that Earth orbits around the Sun.", "expected": "REFUTED"},
    {"id": "R04", "claim": "Company Beta revenue decreased in 2025", "evidence": "Financial reports confirm Company Beta revenue grew by 24% to reach $1.2B in fiscal year 2025.", "expected": "REFUTED"},
    {"id": "R05", "claim": "Humans have three hearts", "evidence": "Anatomical science confirms humans possess a single four-chambered muscular heart.", "expected": "REFUTED"},
    {"id": "R06", "claim": "World War II ended in 1918", "evidence": "Historical records document that World War II ended in 1945 following Allied victory.", "expected": "REFUTED"},
    {"id": "R07", "claim": "Gold is cheaper than copper per ounce", "evidence": "Commodity market exchanges list gold at over $2,000 per ounce while copper trades at under $5 per pound.", "expected": "REFUTED"},
    {"id": "R08", "claim": "Antarctica is the hottest continent on Earth", "evidence": "Meteorological records record Antarctica as the coldest continent on Earth with temperatures reaching -89°C.", "expected": "REFUTED"},
    {"id": "R09", "claim": "Light cannot travel through a vacuum", "evidence": "Physics demonstrates electromagnetic waves like light do not require a medium and travel freely through vacuum.", "expected": "REFUTED"},
    {"id": "R10", "claim": "Company Gamma declared bankruptcy in 2026", "evidence": "Regulatory disclosures confirm Company Gamma maintains active solvency with $500M cash reserves.", "expected": "REFUTED"},

    # ── Category 3: INCONCLUSIVE Cases (10 cases) ──────────────────────────
    {"id": "I01", "claim": "Aliens currently inhabit underground caves on Mars", "evidence": "MRO satellite imaging shows surface dust storms on Mars.", "expected": "INCONCLUSIVE"},
    {"id": "I02", "claim": "Person X will win the next national presidential election", "evidence": "Polling numbers show tight competition between major political candidates.", "expected": "INCONCLUSIVE"},
    {"id": "I03", "claim": "Company Delta is the best place to work in 2026", "evidence": "Company Delta provides employee wellness packages.", "expected": "INCONCLUSIVE"},
    {"id": "I04", "claim": "Startup E is worth exactly $4.5B", "evidence": "Investors discuss general valuation metrics for tech startups.", "expected": "INCONCLUSIVE"},
    {"id": "I05", "claim": "Person Y was CEO in 2026", "evidence": "Press release from 2012 notes Person Y served as CEO in 2012.", "expected": "INCONCLUSIVE"},
    {"id": "I06", "claim": "Country Z has 90% renewable energy adoption", "evidence": "Country Z recently inaugurated a new solar farm facility.", "expected": "INCONCLUSIVE"},
    {"id": "I07", "claim": "Product F is faster than Product G", "evidence": "Both Product F and Product G operate at approximately equal clock speeds under default settings.", "expected": "INCONCLUSIVE"},
    {"id": "I08", "claim": "Quantum computers will replace classical PCs by 2028", "evidence": "Quantum computing researchers continue developing fault-tolerant qubits.", "expected": "INCONCLUSIVE"},
    {"id": "I09", "claim": "Company H acquired Company I for $2B", "evidence": "Unverified blog rumors speculate on potential merger discussions between Company H and Company I.", "expected": "INCONCLUSIVE"},
    {"id": "I10", "claim": "Ancient artifact J was built by civilization K", "evidence": "Archaeologists dispute the exact dating and origin of artifact J.", "expected": "INCONCLUSIVE"},

    # ── Category 4: Metamorphic Negation Pair Cases (10 cases = 5 pairs) ────
    {"id": "N01_pos", "claim": "Company X is operating in Japan", "evidence": "Official registry records confirm Company X maintains active business operations in Japan.", "expected": "SUPPORTED"},
    {"id": "N01_neg", "claim": "Company X is not operating in Japan", "evidence": "Official registry records confirm Company X maintains active business operations in Japan.", "expected": "REFUTED"},

    {"id": "N02_pos", "claim": "Vaccines reduce transmission of measles", "evidence": "Epidemiological studies confirm measles vaccination reduces viral transmission by over 95%.", "expected": "SUPPORTED"},
    {"id": "N02_neg", "claim": "Vaccines do not reduce transmission of measles", "evidence": "Epidemiological studies confirm measles vaccination reduces viral transmission by over 95%.", "expected": "REFUTED"},

    {"id": "N03_pos", "claim": "Mars has polar ice caps", "evidence": "Telescopic and rover observations confirm Mars possesses polar ice caps composed of water and carbon dioxide.", "expected": "SUPPORTED"},
    {"id": "N03_neg", "claim": "Mars has no polar ice caps", "evidence": "Telescopic and rover observations confirm Mars possesses polar ice caps composed of water and carbon dioxide.", "expected": "REFUTED"},

    {"id": "N04_pos", "claim": "Company Z failed to launch product W in 2025", "evidence": "Product W development was cancelled due to technical difficulties in 2025.", "expected": "SUPPORTED"},
    {"id": "N04_neg", "claim": "Company Z did not fail to launch product W in 2025", "evidence": "Product W development was cancelled due to technical difficulties in 2025.", "expected": "REFUTED"},

    {"id": "N05_pos", "claim": "It is false that Jupiter is smaller than Earth", "evidence": "Jupiter is the largest planet in the Solar System, over 11 times the diameter of Earth.", "expected": "SUPPORTED"},
    {"id": "N05_neg", "claim": "Jupiter is smaller than Earth", "evidence": "Jupiter is the largest planet in the Solar System, over 11 times the diameter of Earth.", "expected": "REFUTED"},

    # ── Category 5: Complex / Numerical / Comparative Cases (10 cases) ─────
    {"id": "C01", "claim": "Revenue increased by 25%", "evidence": "Fiscal filings record revenue growth from $100 million to $125 million.", "expected": "SUPPORTED"},
    {"id": "C02", "claim": "Company K has exactly 50,000 employees", "evidence": "Regulatory filings note Company K employs approximately 48,000 to 52,000 workers worldwide.", "expected": "INCONCLUSIVE"},
    {"id": "C03", "claim": "Company L is larger than Company M", "evidence": "Company L has a market valuation of $50B while Company M has a market valuation of $20B.", "expected": "SUPPORTED"},
    {"id": "C04", "claim": "Company L is larger than Company M", "evidence": "Company L has a market valuation of $30B while Company M has a market valuation of $30B.", "expected": "INCONCLUSIVE"},
    {"id": "C05", "claim": "Person P was elected governor in 2024", "evidence": "Official election results confirm Person P won the gubernatorial race in November 2024.", "expected": "SUPPORTED"},
    {"id": "C06", "claim": "Person P was elected governor in 2024", "evidence": "Official election results confirm Person Q won the gubernatorial race in November 2024.", "expected": "REFUTED"},
    {"id": "C07", "claim": "Substance R dissolves in water at room temperature", "evidence": "Laboratory testing demonstrates Substance R is completely insoluble in water under ambient conditions.", "expected": "REFUTED"},
    {"id": "C08", "claim": "Framework S supports native WebAssembly execution", "evidence": "Documentation confirms Framework S includes a native WebAssembly runtime module.", "expected": "SUPPORTED"},
    {"id": "C09", "claim": "Law T came into effect on January 1, 2025", "evidence": "Legislative records confirm Law T was enacted on July 1, 2025.", "expected": "REFUTED"},
    {"id": "C10", "claim": "Country U carbon emissions dropped by 10% in 2024", "evidence": "National environmental agency data records a 10.4% reduction in carbon emissions for 2024.", "expected": "SUPPORTED"}
]


@pytest.mark.asyncio
async def test_run_50_case_generalized_evaluation():
    """
    Executes the 50-case generalized evaluation matrix and asserts >85% overall accuracy.
    Verifies that EvidenceOS generalizes across factual, negated, numerical, temporal,
    comparative, scientific, and financial claims without hardcoded entity shortcuts.
    """
    understanding_engine = get_claim_understanding_engine()
    nli_engine = get_nli_engine()
    scorer = get_confidence_scorer()

    total_cases = len(TEST_CASES_50)
    correct_count = 0
    supported_correct = 0
    supported_total = 0
    refuted_correct = 0
    refuted_total = 0
    inconclusive_correct = 0
    inconclusive_total = 0
    false_positives = 0  # Expected REFUTED or INCONCLUSIVE but got SUPPORTED
    false_negatives = 0  # Expected SUPPORTED but got REFUTED

    print(f"\n================ GENERALIZED EVALUATION MATRIX ({total_cases} CASES) ================")

    for case in TEST_CASES_50:
        c_id = case["id"]
        claim_text = case["claim"]
        ev_text = case["evidence"]
        expected = case["expected"]

        # Parse claim
        structured = await understanding_engine.parse_claim(claim_text)

        # NLI entailment
        nli_res = await nli_engine.evaluate_entailment(structured, ev_text)
        stance = nli_res["stance"]

        # Score confidence & verdict
        ev_item = {
            "source_url": "https://evaluation-source.org",
            "is_paid": False,
            "content_summary": ev_text,
            "reliability_score": 0.90,
            "stance": stance,
            "stance_reason": nli_res.get("stance_reason", "")
        }
        report = scorer.calculate_confidence(claim_text, [ev_item])
        actual_verdict = report.verdict

        is_match = (actual_verdict == expected)
        if is_match:
            correct_count += 1

        # Category breakdowns
        if expected == "SUPPORTED":
            supported_total += 1
            if is_match:
                supported_correct += 1
            elif actual_verdict == "REFUTED":
                false_negatives += 1

        elif expected == "REFUTED":
            refuted_total += 1
            if is_match:
                refuted_correct += 1
            elif actual_verdict == "SUPPORTED":
                false_positives += 1

        elif expected == "INCONCLUSIVE":
            inconclusive_total += 1
            if is_match:
                inconclusive_correct += 1
            elif actual_verdict == "SUPPORTED":
                false_positives += 1

    accuracy = (correct_count / total_cases) * 100
    supp_precision = (supported_correct / supported_total * 100) if supported_total else 0
    ref_precision = (refuted_correct / refuted_total * 100) if refuted_total else 0
    inc_rate = (inconclusive_correct / inconclusive_total * 100) if inconclusive_total else 0

    print(f"\n--- EVALUATION RESULTS ---")
    print(f"Overall Accuracy: {accuracy:.2f}% ({correct_count}/{total_cases})")
    print(f"Supported Precision: {supp_precision:.2f}% ({supported_correct}/{supported_total})")
    print(f"Refuted Precision: {ref_precision:.2f}% ({refuted_correct}/{refuted_total})")
    print(f"Inconclusive Alignment Rate: {inc_rate:.2f}% ({inconclusive_correct}/{inconclusive_total})")
    print(f"False Positive Count: {false_positives}")
    print(f"False Negative Count: {false_negatives}")
    print(f"========================================================================\n")

    # Assert >85% overall accuracy requirement
    assert accuracy >= 85.0, f"Generalized evaluation accuracy fell below 85%: {accuracy:.2f}%"
    assert false_positives == 0, f"Detected {false_positives} false positive errors (false claims marked supported)!"
