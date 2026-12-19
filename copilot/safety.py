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


def check_input(text: str) -> str | None:
    """Stub — full jailbreak detection is Feature 3. Always returns None."""
    return None
