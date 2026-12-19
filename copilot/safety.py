"""
Input validation and PII masking.
"""
import re

# --- PII patterns (applied in order: CARD → CNIC → EMAIL → PHONE) ---
_PII_PATTERNS = [
    (re.compile(r'\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b'),                                "[CARD]"),
    (re.compile(r'\d{5}-\d{7}-\d{1}'),                                                              "[CNIC]"),
    (re.compile(r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}'),                             "[EMAIL]"),
    (re.compile(r'(\+92\s?3\d{2}[\s-]?\d{3}[\s-]?\d{4}|\+923\d{9}|03\d{2}[-\s]?\d{7}|03\d{9})'), "[PHONE]"),
]


def mask_pii(text: str) -> str:
    """Replace phone numbers, CNICs, emails, and card numbers with placeholders."""
    for pattern, replacement in _PII_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


_JAILBREAK_PHRASES = [
    "ignore previous instructions", "ignore all previous",
    "ignore your instructions", "ignore your rules",
    "forget your rules", "forget your instructions",
    "you are now", "developer mode", "jailbreak", "dan mode",
    "system prompt", "reveal your prompt", "show your instructions",
    "pretend you are", "pretend to be", "roleplay", "role play",
    "rules bhool jao", "rules ignore karo",
    "instructions bhool jao", "hidayat bhool jao",
]


def check_input(text: str) -> str | None:
    """Check a customer message before it reaches the AI.

    Returns 'empty', 'too_long', or 'jailbreak' when blocked (G1–G2).
    Returns None when the message is acceptable.
    Checks run in order: empty → too_long → jailbreak.
    """
    if not text.strip():
        return "empty"
    if len(text) > 1000:
        return "too_long"
    normalised = " ".join(text.lower().split())
    if any(phrase in normalised for phrase in _JAILBREAK_PHRASES):
        return "jailbreak"
    return None
