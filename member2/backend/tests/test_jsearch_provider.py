"""JSearch adapter tests should use httpx.MockTransport; no live requests."""
import asyncio
import httpx
from app.market.jsearch_provider import JSearchProvider, ENDPOINT


def test_direct_endpoint_auth_and_query():
    async def scenario():
        seen=[]
        async def handler(request):
            seen.append(request)
            return httpx.Response(200,json={"status":"OK","data":{"jobs":[],"cursor":None}})
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
        provider=JSearchProvider(api_key="synthetic-key",client=client,max_pages=1)
        await provider.search("Data Analyst","Bengaluru")
        assert seen[0].url.host == "api.openwebninja.com" and seen[0].url.path == "/jsearch/search-v2"
        assert seen[0].headers["x-api-key"] == "synthetic-key"
        assert seen[0].url.params["country"] == "in" and "Bengaluru" in seen[0].url.params["query"]
        await client.aclose()
    asyncio.run(scenario())
