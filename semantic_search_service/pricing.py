"""Per-model API prices (USD per million tokens) for cost estimates.

An unknown model gives no estimate (None) instead of a wrong one. Prices are the
standard Anthropic API rates for prompts up to 100K tokens; keep this table in
step with the models the service is allowed to use.
"""

# model id -> (input $/MTok, output $/MTok)
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}


def estimate_cost(model, input_tokens, output_tokens):
    prices = PRICES.get(model)
    if prices is None:
        return None
    input_price, output_price = prices
    return input_tokens * input_price / 1_000_000 + output_tokens * output_price / 1_000_000
