import time
import json
from typing import Dict, Any, Optional
from app.agents.base import AgentResult
from app.core.config import get_settings
from app.x402.client import X402Client

class WebSearchAgent:
    name: str = "WebSearchAgent"
    agent_type: str = "paid_news"

    def __init__(self, x402_client: Optional[X402Client] = None, **kwargs):
        self.x402_client = x402_client or X402Client()

    async def _analyze_stance(self, original_claim: str, evidence_text: str) -> Dict[str, str]:
        """Use Universal NLI Engine to determine whether evidence supports or contradicts the claim."""
        from app.reasoning.claim_understanding import get_claim_understanding_engine
        from app.reasoning.nli_engine import get_nli_engine

        understanding_engine = get_claim_understanding_engine()
        structured_claim = await understanding_engine.parse_claim(original_claim)

        nli_engine = get_nli_engine()
        res = await nli_engine.evaluate_entailment(
            structured_claim=structured_claim,
            evidence_text=evidence_text,
            source_url="web_search_agent",
            is_paid=False
        )

        return {
            "stance": res.get("stance", "insufficient"),
            "stance_reason": res.get("stance_reason", f"Evaluated semantic entailment for claim '{original_claim}'.")
        }

    async def investigate(self, sub_question: str, context: Dict[str, Any]) -> AgentResult:
        start_time = time.time()
        original_claim = context.get("original_claim", sub_question)

        # Clean verbose prompt prefixes from sub_question to get clean search query keywords
        clean_q = sub_question
        for prefix in ["Search live news reports and official statements regarding:", "Verify public background details and press reports regarding:"]:
            if prefix.lower() in clean_q.lower():
                clean_q = clean_q.lower().replace(prefix.lower(), "").strip(" '\":")
        if not clean_q or len(clean_q) < 3:
            clean_q = original_claim

        # Target real x402 paywalled news endpoint
        base_url = get_settings().internal_base_url
        target_url = context.get("news_url") or f"{base_url}/api/v1/paid-news"

        # Invoke real x402 paid GET via SDK wrapHttpxWithPayment
        res = await self.x402_client.paid_get(target_url, params={"q": clean_q})

        exec_ms = int((time.time() - start_time) * 1000)

        if res.success:
            data = res.data or {}
            articles = data.get("articles", [])
            provider = data.get("provider", "News Provider")
            article_count = data.get("article_count", 0)

            if articles:
                headlines = []
                source_url = articles[0].get("url", target_url)
                for a in articles[:5]:
                    title = a.get("title", "")
                    src = a.get("source", "")
                    if title:
                        headlines.append(f"{title} ({src})" if src else title)

                evidence_summary = (
                    f"Paid news search via {provider} for '{sub_question}' "
                    f"retrieved {article_count} articles: " + " | ".join(headlines)
                )
            else:
                source_url = target_url
                evidence_summary = (
                    f"Paid news search via {provider} for '{sub_question}' "
                    f"returned no matching articles."
                )

            # Analyze stance using LLM
            stance_result = await self._analyze_stance(original_claim, evidence_summary)

            return AgentResult(
                agent_name=self.name,
                agent_type=self.agent_type,
                sub_question=sub_question,
                success=True,
                evidence_summary=evidence_summary,
                raw_data=data,
                source_url=source_url,
                is_paid_source=True,
                reliability_score=0.88,
                stance=stance_result["stance"],
                stance_reason=stance_result["stance_reason"],
                execution_time_ms=exec_ms,
                tx_hash=res.tx_hash,
                amount_usdc=res.amount_usdc or 0.001
            )
        else:
            # Fallback to Open Web Live Search if x402 paywall is not reachable or fails
            try:
                import httpx
                import xml.etree.ElementTree as ET
                async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                    rss_url = f"https://news.google.com/rss/search?q={clean_q}&hl=en-US&gl=US&ceid=US:en"
                    open_resp = await client.get(rss_url)
                    if open_resp.status_code == 200:
                        root = ET.fromstring(open_resp.text)
                        items = root.findall(".//item")[:5]
                        if items:
                            headlines = []
                            top_url = items[0].findtext("link", target_url)
                            for it in items:
                                title = it.findtext("title", "")
                                src = it.findtext("source", "Web")
                                if title:
                                    headlines.append(f"{title} ({src})")
                            
                            evidence_summary = (
                                f"Live Web Search (Open Source) for '{clean_q}' "
                                f"retrieved {len(items)} public articles: " + " | ".join(headlines)
                            )

                            # Analyze stance using LLM
                            stance_result = await self._analyze_stance(original_claim, evidence_summary)

                            return AgentResult(
                                agent_name=self.name,
                                agent_type=self.agent_type,
                                sub_question=sub_question,
                                success=True,
                                evidence_summary=evidence_summary,
                                raw_data={"source": "Google News RSS", "count": len(items)},
                                source_url=top_url,
                                is_paid_source=False,
                                reliability_score=0.75,
                                stance=stance_result["stance"],
                                stance_reason=stance_result["stance_reason"],
                                execution_time_ms=exec_ms,
                                amount_usdc=0.0
                            )
            except Exception as e:
                print(f"[WebSearchAgent Web Fallback Error]: {e}")

            error_msg = f"x402 Payment/Request Failed ({res.status.value}): {res.error_details}"
            return AgentResult(
                agent_name=self.name,
                agent_type=self.agent_type,
                sub_question=sub_question,
                success=False,
                evidence_summary=f"Failed to retrieve news evidence for '{sub_question}'. Reason: {error_msg}",
                raw_data={"error_code": res.error_code, "error_details": res.error_details},
                source_url=target_url,
                is_paid_source=True,
                reliability_score=0.0,
                stance="insufficient",
                stance_reason="Evidence retrieval failed.",
                error_message=error_msg,
                execution_time_ms=exec_ms,
                amount_usdc=res.amount_usdc or 0.001
            )
