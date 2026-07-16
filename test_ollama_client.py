import httpx

from ollama_client import generate_reply, FALLBACK_MESSAGE


async def test_generate_reply_success():
    def handler(request):
        return httpx.Response(200, json={"message": {"content": "谜面:一口咬掉牛尾巴"}})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        reply = await generate_reply(client, [{"role": "user", "content": "hi"}])
    assert reply == "谜面:一口咬掉牛尾巴"


async def test_generate_reply_fallback_on_http_error():
    def handler(request):
        return httpx.Response(500)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        reply = await generate_reply(client, [{"role": "user", "content": "hi"}])
    assert reply == FALLBACK_MESSAGE
