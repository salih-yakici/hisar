"""LiteLLMUsage: takım süzgeci, sayfalama, iç model adının sızmaması (ADR-018, ANAYASA §7.5)."""
from datetime import date

import httpx

from modules.platform.adapters.litellm_usage import LiteLLMUsage

DAY = {"date": "2026-10-04", "metrics": {"api_requests": 5, "failed_requests": 1, "prompt_tokens": 100,
                                         "completion_tokens": 20, "spend": 0.5},
       "breakdown": {
           "models": {"ollama_chat/qwen2.5:14b": {"metrics": {"api_requests": 5}}},
           "model_groups": {"strong": {"metrics": {"api_requests": 5}}},
           "api_keys": {"h1": {"metrics": {"api_requests": 4}, "metadata": {"key_alias": "acme/uretim", "team_id": "T"}},
                        "hX": {"metrics": {"api_requests": 9}, "metadata": {"key_alias": "rakip/x", "team_id": "BASKA"}}}}}


async def test_team_days_uses_aliases_and_team_filter():
    seen = []

    def handler(request):
        seen.append(dict(request.url.params))
        return httpx.Response(200, json={"results": [DAY], "metadata": {"has_more": False, "total_pages": 1}})

    src = LiteLLMUsage(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "http://litellm:4000", "mk")
    days = await src.team_days("T", date(2026, 10, 1), date(2026, 10, 4))
    assert seen[0]["team_ids"] == "T"
    d = days[0]
    assert d.metrics.requests == 5 and d.metrics.tokens == 120
    assert set(d.by_model) == {"strong"}                                   # iç model adı yok
    assert set(d.by_key) == {"h1"}                                         # başka takımın anahtarı düşer


async def test_tag_totals_keeps_only_requested_tags_and_pages():
    pages = [
        {"results": [{"date": "2026-10-03", "breakdown": {"entities": {
            "t:A:assistant:ik": {"metrics": {"api_requests": 2}}, "t:B:assistant:x": {"metrics": {"api_requests": 7}}}}}],
         "metadata": {"has_more": True, "total_pages": 2}},
        {"results": [{"date": "2026-10-04", "breakdown": {"entities": {
            "t:A:assistant:ik": {"metrics": {"api_requests": 3}}}}}], "metadata": {"has_more": False, "total_pages": 2}},
    ]

    def handler(request):
        return httpx.Response(200, json=pages[int(request.url.params["page"]) - 1])

    src = LiteLLMUsage(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "http://litellm:4000", "mk")
    out = await src.tag_totals(["t:A:assistant:ik"], date(2026, 10, 1), date(2026, 10, 4))
    assert {k: v.requests for k, v in out.items()} == {"t:A:assistant:ik": 5}
