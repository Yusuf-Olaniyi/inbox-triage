import re

# One pattern per urgent reason in the guidelines' checklist.
# Tune these on the DEV split only. Never look at test mistakes to change a rule.
URGENT_PATTERNS: dict[str, re.Pattern[str]] = {
    "safety": re.compile(r"\b(burn(ed|t)?|injur\w*|spark\w*|recall\w*|unsafe|dangerous|hurt|safe)\b", re.I),
    "money": re.compile(
        r"charged (twice|two times|anyway)|(two|three|identical|duplicate) (charges|payments)"
        r"|took .* but|haven'?t (bought|ordered)",
        re.I,
    ),
    "dispute": re.compile(r"\b(chargeback|dispute|lawyer|legal|consumer protection|false advertising|report(ing)? (you|your|this))\b", re.I),
    "security": re.compile(r"\b(hacked|someone changed|never placed|login alert|lock my account)\b|asking for my (card )?pin", re.I),
    "preventable": re.compile(r"(hasn'?t|has not|not yet) shipped|before it|still (says )?processing|out for delivery", re.I),
    "shop_broken": re.compile(r"\b(checkout|blank page|pay now|same problem|everyone)\b", re.I),
}


def urgent_reasons(text: str) -> list[str]:
    """Names of the urgent reasons whose pattern matches the text."""
    return [name for name, pattern in URGENT_PATTERNS.items() if pattern.search(text)]


def predict_urgent(text: str) -> bool:
    return bool(urgent_reasons(text))
