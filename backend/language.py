import re

# Common Tanglish vocabulary & informal spellings
_TANGLISH_WORDS = {
    "enna", "ennapa", "ennoda", "enaku", "enakku", "en", "naan", "nan", "nee", "neenga",
    "panra", "panreenga", "pannu", "pannunga", "panna", "pannungo", "sollu", "sollunga",
    "solu", "inniku", "innaiku", "naalaiku", "nethu", "ippo", "eppadi", "epdi", "eppo",
    "enga", "ethu", "yaaru", "romba", "konjam", "nalla", "nallathu", "super", "machan",
    "machi", "bro", "thala", "kathukudu", "kathuko", "podu", "poda", "vaa", "poga",
    "vendum", "venum", "vendaam", "vendam", "iruku", "irukku", "illa", "illai", "aama",
    "la", "da", "pa", "ma", "oru", "indha", "andha", "inga", "anga", "theriyuma",
    "theriyala", "puriyuthu", "puriyala", "vaanga", "kaatu", "kaatunga", "thedu",
    "thedunga", "mudiyuma", "seiyalam", "pathu", "pathi", "pakkalam", "kudu", "kudunga",
    "thango", "tanglish", "tamil", "open pannu", "search pannu", "create pannu",
}

_TAMIL_UNICODE_RE = re.compile(r"[\u0B80-\u0BFF]")


def detect_language(text: str) -> str:
    """
    Detect whether text is 'tamil', 'tanglish', or 'english'.
    Explicit requests like 'Explain this in Tanglish' are honored.
    """
    if not text:
        return "english"

    lower = text.lower().strip()

    # Check explicit language override instructions first
    if "in tanglish" in lower or "tanglish la" in lower or "tanglish-la" in lower:
        return "tanglish"
    if "in tamil" in lower or "tamil la" in lower or "tamil-la" in lower:
        return "tamil"
    if "in english" in lower or "english la" in lower:
        return "english"

    # Tamil script detection
    if _TAMIL_UNICODE_RE.search(text):
        return "tamil"

    # Tanglish keyword matching
    tokens = re.findall(r"[a-zA-Z]+", lower)
    if not tokens:
        return "english"

    matches = sum(1 for tok in tokens if tok in _TANGLISH_WORDS)
    if matches >= 2 or (matches >= 1 and len(tokens) <= 5):
        return "tanglish"
    if any(phrase in lower for phrase in ("open pannu", "search pannu", "create pannu", "enna panra", "enna date", "time enna", "kathukudu")):
        return "tanglish"

    return "english"


def language_label(lang: str) -> str:
    return {
        "tamil": "Tamil (தமிழ்)",
        "tanglish": "Tanglish",
        "english": "English",
    }.get(lang, "English")
