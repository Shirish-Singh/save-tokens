"""Dependency-free, deterministic token estimate (~4 chars/token)."""


def estimate_tokens(text):
    if not text:
        return 0
    return max(1, round(len(text) / 4))
