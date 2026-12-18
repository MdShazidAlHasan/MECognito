const LATIN_PATTERNS: readonly string[] = [
  "shala",
  "harami",
  "bolod",
  "gadha",
  "gobet",
  "abal",
  "chagol",
  "bokachoda",
  "chutiya",
  "chodna",
  "bal",
  "faltu",
  "bodmaish",
  "itor",
  "beyadob",
  "haramjada",
  "kuttar\\s+baccha",
  "shuyor[\\s-]*er\\s+baccha",
  "khankir\\s+pola",
  "madarchod",
  "banchod",
  "mathamota",
  "gadhar\\s+baccha",
  "hell",
  "crap",
  "bullshit",
  "asshole",
  "bastard",
  "bitch",
  "dickhead",
  "dumbass",
  "fuck",
  "motherfucker",
  "fuckwit",
  "dipshit",
  "wanker",
  "prick",
  "son\\s+of\\s+a\\s+bitch",
  "piece\\s+of\\s+shit",
  "fuck\\s+off",
];

const BENGALI_TERMS: readonly string[] = [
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
];

function escapeRegex(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

const LATIN_REGEX = new RegExp(
  `(?:^|[^A-Za-z0-9])(?:${LATIN_PATTERNS.join("|")})(?:$|[^A-Za-z0-9])`,
  "i"
);

const bengaliParts = BENGALI_TERMS.map((term) =>
  term
    .normalize("NFC")
    .split(/\s+/)
    .map(escapeRegex)
    .join("\\s+")
);

const BENGALI_REGEX = new RegExp(
  `(?:^|[^\\u0980-\\u09FF])(?:${bengaliParts.join("|")})(?:$|[^\\u0980-\\u09FF])`
);

export function containsBlockedWord(text: string): boolean {
  const normalized = text.normalize("NFC");
  return LATIN_REGEX.test(normalized) || BENGALI_REGEX.test(normalized);
}

export function censorMessage(text: string): string {
  return containsBlockedWord(text) ? "****" : text;
}
