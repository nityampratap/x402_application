import pytest
from app.orchestration.planner import normalize_claim
from app.agents.web_agent import WebSearchAgent
from app.scoring.confidence import get_confidence_scorer

def test_claim_polarity_normalization():
    """Verify that normalize_claim accurately identifies positive vs negated propositions."""
    # Test A: Positive claims
    norm_a = normalize_claim("BJP is in power in India")
    assert norm_a["polarity"] == "POSITIVE"
    assert norm_a["is_negated"] is False

    # Test B: Single negation claims
    norm_b = normalize_claim("BJP is not in power in India")
    assert norm_b["polarity"] == "NEGATED"
    assert norm_b["is_negated"] is True

    # Test C: Negation variations
    for claim in [
        "Earth is not flat",
        "Antarctica is no longer considered a desert",
        "Google isn't shut down",
        "Tesla didn't miss earnings",
        "Acme Corp failed to acquire Startup XYZ"
    ]:
        norm = normalize_claim(claim)
        assert norm["polarity"] == "NEGATED", f"Failed for claim: {claim}"
        assert norm["is_negated"] is True

    # Test D: Double negation
    norm_d = normalize_claim("It is not false that Earth is round")
    assert norm_d["polarity"] == "POSITIVE"
    assert norm_d["is_negated"] is False


@pytest.mark.asyncio
async def test_agent_stance_polarity_matrix():
    """Verify that WebSearchAgent assigns opposite stances to positive vs negated claims for identical evidence."""
    agent = WebSearchAgent()
    evidence_text = "The Bharatiya Janata Party (BJP) led by Narendra Modi is currently in power in India."

    # Positive claim + Positive evidence → SUPPORTS
    res_pos = await agent._analyze_stance("BJP is in power in India", evidence_text)
    assert res_pos["stance"] in ("supports", "supports")

    # Negated claim + Positive evidence → CONTRADICTS
    res_neg = await agent._analyze_stance("BJP is not in power in India", evidence_text)
    assert res_neg["stance"] == "contradicts"


@pytest.mark.asyncio
async def test_adversarial_earth_flat_polarity():
    """Verify Earth flat vs Earth not flat polarity verdict derivation."""
    scorer = get_confidence_scorer()
    evidence = [{
        "source_url": "https://nasa.gov/earth",
        "is_paid": True,
        "content_summary": "Satellite measurements confirm Earth is an oblate spheroid (spherical planet).",
        "reliability_score": 0.95,
        "stance": "contradicts",
        "stance_reason": "Evidence proves Earth is spherical, contradicting flat claim."
    }]

    # Claim: "Earth is flat" + Contradicting evidence → REFUTED
    report_flat = scorer.calculate_confidence("Earth is flat", evidence)
    assert report_flat.verdict == "REFUTED"
    assert report_flat.overall_score >= 0.70

    # Claim: "Earth is not flat" + Supporting evidence → SUPPORTED
    evidence_not_flat = [{
        "source_url": "https://nasa.gov/earth",
        "is_paid": True,
        "content_summary": "Satellite measurements confirm Earth is an oblate spheroid (spherical planet).",
        "reliability_score": 0.95,
        "stance": "supports",
        "stance_reason": "Evidence confirms Earth is not flat."
    }]
    report_not_flat = scorer.calculate_confidence("Earth is not flat", evidence_not_flat)
    assert report_not_flat.verdict == "SUPPORTED"
    assert report_not_flat.overall_score >= 0.70


@pytest.mark.asyncio
async def test_adversarial_bjp_power_polarity():
    """Verify BJP in power vs BJP not in power verdict matrix."""
    scorer = get_confidence_scorer()

    # Claim: "BJP is in power in India"
    ev_supports = [{
        "source_url": "https://news.gov.in/election",
        "is_paid": False,
        "content_summary": "BJP won the general election and forms the governing national leadership in India.",
        "reliability_score": 0.90,
        "stance": "supports",
        "stance_reason": "Confirms governing status."
    }]
    rep_a = scorer.calculate_confidence("BJP is in power in India", ev_supports)
    assert rep_a.verdict == "SUPPORTED"

    # Claim: "BJP is not in power in India"
    ev_contradicts = [{
        "source_url": "https://news.gov.in/election",
        "is_paid": False,
        "content_summary": "BJP won the general election and forms the governing national leadership in India.",
        "reliability_score": 0.90,
        "stance": "contradicts",
        "stance_reason": "Demonstrates BJP is currently governing."
    }]
    rep_b = scorer.calculate_confidence("BJP is not in power in India", ev_contradicts)
    assert rep_b.verdict == "REFUTED"


@pytest.mark.asyncio
async def test_adversarial_antarctica_coldest_desert():
    """Verify Antarctica coldest desert vs not coldest desert verdict matrix."""
    scorer = get_confidence_scorer()

    # Claim: "Antarctica is considered the coldest desert on the earth"
    ev_desert = [{
        "source_url": "https://nationalgeographic.com/antarctica",
        "is_paid": False,
        "content_summary": "Antarctica is officially classified as the largest cold desert on Earth with minimal precipitation.",
        "reliability_score": 0.92,
        "stance": "supports",
        "stance_reason": "Confirms classification."
    }]
    rep_a = scorer.calculate_confidence("Antarctica is considered the coldest desert on the earth", ev_desert)
    assert rep_a.verdict == "SUPPORTED"

    # Claim: "Antarctica is not considered as the coldest desert on the earth"
    ev_not_desert = [{
        "source_url": "https://nationalgeographic.com/antarctica",
        "is_paid": False,
        "content_summary": "Antarctica is officially classified as the largest cold desert on Earth with minimal precipitation.",
        "reliability_score": 0.92,
        "stance": "contradicts",
        "stance_reason": "Contradicts negative assertion."
    }]
    rep_b = scorer.calculate_confidence("Antarctica is not considered as the coldest desert on the earth", ev_not_desert)
    assert rep_b.verdict == "REFUTED"


@pytest.mark.asyncio
async def test_adversarial_alien_inconclusive():
    """Verify irrelevant / vague claims return INCONCLUSIVE."""
    scorer = get_confidence_scorer()
    ev_vague = [{
        "source_url": "https://delhi.gov.in/about",
        "is_paid": False,
        "content_summary": "Delhi is a major metropolitan city and capital region of India.",
        "reliability_score": 0.85,
        "stance": "insufficient",
        "stance_reason": "Article makes no mention of extraterrestrial beings."
    }]
    rep = scorer.calculate_confidence("Aliens currently live in Delhi", ev_vague)
    assert rep.verdict == "INCONCLUSIVE"


@pytest.mark.asyncio
async def test_mandatory_demo_claims_matrix():
    """
    Mandatory Acceptance Test: Verify exact 4 demo claims:
    1. 'Earth is flat' -> REFUTED
    2. 'Earth is not flat' -> SUPPORTED
    3. 'Antarctica is a desert' -> SUPPORTED
    4. 'Antarctica is not a desert' -> REFUTED
    """
    scorer = get_confidence_scorer()

    # Fact A: Earth is spherical
    earth_ev_refute = [{
        "source_url": "https://nasa.gov/earth",
        "is_paid": True,
        "content_summary": "NASA measurements confirm Earth is an oblate spheroid.",
        "reliability_score": 0.95,
        "stance": "contradicts"
    }]
    earth_ev_support = [{
        "source_url": "https://nasa.gov/earth",
        "is_paid": True,
        "content_summary": "NASA measurements confirm Earth is an oblate spheroid.",
        "reliability_score": 0.95,
        "stance": "supports"
    }]

    rep_1 = scorer.calculate_confidence("Earth is flat", earth_ev_refute)
    assert rep_1.verdict == "REFUTED"
    assert rep_1.overall_score >= 0.70

    rep_2 = scorer.calculate_confidence("Earth is not flat", earth_ev_support)
    assert rep_2.verdict == "SUPPORTED"
    assert rep_2.overall_score >= 0.70

    # Fact B: Antarctica is a cold desert
    antarctica_ev_support = [{
        "source_url": "https://nationalgeographic.com/antarctica",
        "is_paid": False,
        "content_summary": "Antarctica is officially classified as a polar desert.",
        "reliability_score": 0.92,
        "stance": "supports"
    }]
    antarctica_ev_refute = [{
        "source_url": "https://nationalgeographic.com/antarctica",
        "is_paid": False,
        "content_summary": "Antarctica is officially classified as a polar desert.",
        "reliability_score": 0.92,
        "stance": "contradicts"
    }]

    rep_3 = scorer.calculate_confidence("Antarctica is a desert", antarctica_ev_support)
    assert rep_3.verdict == "SUPPORTED"
    assert rep_3.overall_score >= 0.70

    rep_4 = scorer.calculate_confidence("Antarctica is not a desert", antarctica_ev_refute)
    assert rep_4.verdict == "REFUTED"
    assert rep_4.overall_score >= 0.70


@pytest.mark.asyncio
async def test_no_evidence_gives_inconclusive():
    """Verify that an empty evidence list returns INCONCLUSIVE with score 0.0."""
    scorer = get_confidence_scorer()
    report = scorer.calculate_confidence("Some unevidenced claim", [])
    assert report.verdict == "INCONCLUSIVE"
    assert report.overall_score == 0.0


@pytest.mark.asyncio
async def test_conflicting_evidence_gives_inconclusive():
    """Verify that evenly balanced conflicting evidence returns INCONCLUSIVE."""
    scorer = get_confidence_scorer()
    evidence = [
        {"source_url": "https://sourceA.com", "is_paid": False, "reliability_score": 0.8, "stance": "supports"},
        {"source_url": "https://sourceB.com", "is_paid": False, "reliability_score": 0.8, "stance": "contradicts"}
    ]
    report = scorer.calculate_confidence("Controversial disputed claim", evidence)
    assert report.verdict == "INCONCLUSIVE"


@pytest.mark.asyncio
async def test_x402_paid_evidence_increases_confidence_not_verdict_direction():
    """Verify that paid x402 evidence increases weight without altering verdict stance direction."""
    scorer = get_confidence_scorer()
    
    paid_contradict = [{
        "source_url": "https://paid-registry.com/sec",
        "is_paid": True,
        "content_summary": "Official SEC filing confirms no merger occurred.",
        "reliability_score": 0.95,
        "stance": "contradicts"
    }]
    report = scorer.calculate_confidence("Acme completed merger", paid_contradict)
    assert report.verdict == "REFUTED"
    assert report.paid_evidence_weight > 0.0

