"""Real-model smoke test; no medical content or secret output."""

import argparse
import asyncio
import json
import time

import httpx

from medsim.config import Settings
from medsim.providers import HTTPModelProvider, ProviderError


async def model_check() -> int:
    """Check configured model with a real, non-medical completion."""
    settings = Settings()
    start = time.monotonic()
    async with httpx.AsyncClient() as client:
        provider = HTTPModelProvider(settings, client)
        try:
            result = await provider.complete("请简短介绍什么是模拟教学，不涉及医学建议。")
        except ProviderError:
            print(json.dumps({"status": "FAIL", "model": settings.llm_model}))
            return 1
    print(json.dumps({
        "status": "PASS", "model": settings.llm_model,
        "elapsed_ms": round((time.monotonic() - start) * 1000),
        "response_chars": len(result),
    }))
    return 0


def main() -> int:
    """Run command-line entry point."""
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["model-check"])
    parser.parse_args()
    return asyncio.run(model_check())


if __name__ == "__main__":
    raise SystemExit(main())
