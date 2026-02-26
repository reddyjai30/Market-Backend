from __future__ import annotations

import asyncio
import json

import httpx

API = "http://localhost:8000/api/v1"

PAYLOAD = {
    "product_idea": "Premium pasta authentic italian 100% durum wheat 454g",
    "keywords": ["premium pasta", "durum wheat"],
    "category": "pasta",
    "region": "US",
    "price_min": 2,
    "price_max": 12,
    "sources": {"ecommerce": True, "social": False},
}


async def one_request(client: httpx.AsyncClient, idx: int):
    r = await client.post(f"{API}/jobs", json=PAYLOAD)
    return idx, r.status_code, r.text[:160]


async def main(concurrency: int = 10, requests: int = 30):
    async with httpx.AsyncClient(timeout=30) as client:
        tasks = [one_request(client, i) for i in range(requests)]
        results = await asyncio.gather(*tasks)

    ok = sum(1 for _, status, _ in results if status < 400)
    print(json.dumps({"requests": requests, "ok": ok, "failed": requests - ok}, indent=2))
    for item in results[:5]:
        print(item)


if __name__ == "__main__":
    asyncio.run(main())
