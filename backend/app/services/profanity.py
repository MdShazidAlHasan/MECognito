import re
import unicodedata

LATIN_PATTERNS: tuple[str, ...] = (
    r"shala",
    r"harami",
    r"bolod",
    r"gadha",
    r"gobet",
    r"abal",
    r"chagol",
    r"bokachoda",
    r"chutiya",
    r"chodna",
    r"bal",
    r"faltu",
    r"bodmaish",
    r"itor",
    r"beyadob",
    r"haramjada",
    r"kuttar\s+baccha",
    r"shuyor[\s-]*er\s+baccha",
    r"khankir\s+pola",
    r"madarchod",
    r"banchod",
    r"mathamota",
    r"gadhar\s+baccha",
    r"hell",
    r"crap",
    r"bullshit",
    r"asshole",
    r"bastard",
    r"bitch",
    r"dickhead",
    r"dumbass",
    r"fuck",
    r"motherfucker",
    r"fuckwit",
    r"dipshit",
    r"wanker",
    r"prick",
    r"son\s+of\s+a\s+bitch",
    r"piece\s+of\s+shit",
    r"fuck\s+off",
)

BENGALI_TERMS: tuple[str, ...] = (
    "হারামি",
    "বলদ",
    "গাধা",
    "গবেট",
    "আবাল",
    "ছাগল",
    "বোকাচোদা",
    "চুতিয়া",
    "চোদনা",
    "বাল",
    "ফালতু",
    "বদমাইশ",
    "ইতর",
    "বেয়াদব",
    "হারামজাদা",
    "কুত্তার বাচ্চা",
    "শুয়োরের বাচ্চা",
    "খানকির পোলা",
    "মাদারচোদ",
    "বাঞ্চোদ",
    "মাথামোটা",
    "গাধার বাচ্চা",
)

_LATIN_REGEX = re.compile(
    r"(?<![A-Za-z0-9])(?:" + "|".join(LATIN_PATTERNS) + r")(?![A-Za-z0-9])",
    re.IGNORECASE,
)

_bengali_parts = [
    r"\s+".join(re.escape(part) for part in unicodedata.normalize("NFC", term).split())
    for term in BENGALI_TERMS
]
_BENGALI_REGEX = re.compile(
    r"(?<![\u0980-\u09FF])(?:" + "|".join(_bengali_parts) + r")(?![\u0980-\u09FF])"
)


def contains_blocked_word(text: str) -> bool:
    """Return True if text contains any blocked curse word/phrase."""
    normalized = unicodedata.normalize("NFC", text)
    return bool(_LATIN_REGEX.search(normalized) or _BENGALI_REGEX.search(normalized))


def censor_message(text: str) -> str:
    """Replace the entire message with '****' when any blocked word appears."""
    if contains_blocked_word(text):
        return "****"
    return text
