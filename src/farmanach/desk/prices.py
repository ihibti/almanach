from __future__ import annotations

PRICE_SOURCE = "https://docs.mistral.ai/inference/pricing, read on 2026-12-05"
USD_PER_MILLION_TOKENS: dict[str, tuple[float, float]] = {
    "mistral-large-4-0": (0.70, 2.10),
    "mistral-small-latest": (0.15, 0.60),
}


def cost_usd(model: str, tokens_in: int, tokens_out: int) -> float | None:
    price = USD_PER_MILLION_TOKENS.get(model)
    if price is None:
        return None
    return (tokens_in * price[0] + tokens_out * price[1]) / 1_000_000
