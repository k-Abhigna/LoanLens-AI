"""Mask personal identifiers before text is indexed for Q&A or sent to an LLM.

Masked: PAN (ABCDE1234F -> XXXXX1234F), Aadhaar (1234 5678 9012 -> XXXX XXXX 9012) and long
account / card numbers (9-18 digits -> only the last 4 kept). Names, amounts and dates stay,
because underwriting needs them. The last characters are kept so an officer can still tell
two documents' numbers apart.
"""

import re

PAN = re.compile(r"\b(?!XXXXX)([A-Z]{5})(\d{4}[A-Z])\b")
AADHAAR = re.compile(r"(?<![\d,.])(\d{4})[ -]?(\d{4})[ -]?(\d{4})(?![\d,.])")
LONG_NUMBER = re.compile(r"(?<![\d,./-])\d{5,14}(\d{4})(?![\d,./-])")


def mask(text: str) -> str:
    text = PAN.sub(lambda m: "XXXXX" + m.group(2), text)
    text = AADHAAR.sub(lambda m: f"XXXX XXXX {m.group(3)}", text)
    return LONG_NUMBER.sub(lambda m: "X" * (len(m.group(0)) - 4) + m.group(1), text)


def unmasked_identifiers(text: str) -> list[str]:
    """Identifiers still visible in the text (used by tests and the eval)."""
    return [m.group(0) for m in PAN.finditer(text)] + \
        [m.group(0) for m in AADHAAR.finditer(text)] + \
        [m.group(0) for m in LONG_NUMBER.finditer(text)]
