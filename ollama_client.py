import httpx

OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_MODEL = "qwen3.5:9b"
FALLBACK_MESSAGE = "AI 暂时联系不上,请确认 Ollama 正在运行后再试~"


async def generate_reply(client, messages, model=DEFAULT_MODEL):
    try:
        resp = await client.post(
            "/api/chat",
            json={"model": model, "messages": messages, "stream": False},
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json()["message"]["content"]
    except (httpx.HTTPError, KeyError, ValueError):
        return FALLBACK_MESSAGE
