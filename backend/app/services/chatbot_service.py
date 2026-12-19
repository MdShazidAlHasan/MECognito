from dataclasses import dataclass, field
import re
import secrets

from app.services.profanity import censor_message
from app.services.session_service import ADJECTIVES, AVATARS, NOUNS, GuestRecord
from datetime import datetime, timezone

BOT_WAIT_TIMEOUT_SECONDS = 30.0
BOT_MIN_REPLIES = 7
BOT_MAX_REPLIES = 15
BOT_OPENER_DELAY_SECONDS = 3.5
BOT_TYPING_MIN_SECONDS = 0.8
BOT_TYPING_MAX_SECONDS = 1.9
BOT_FAREWELL_LEAVE_DELAY_SECONDS = 1.1
BOT_IDLE_TIMEOUT_SECONDS = 90.0

BOT_DEPARTMENTS: list[str | None] = ["CSE", "EEE", "Civil (CE)", None]
BOT_BATCHES: list[str | None] = ["18th", "19th", "20th", "21st", None]
BOT_INTEREST_POOL: list[str] = [
    "Technology",
    "Music",
    "Gaming",
    "Movies",
    "Coding",
    "Campus Life",
    "Books",
    "Late Night Talks",
]

_OPENERS: list[str] = [
    "Hey! Ki obostha?",
    "Hi! Kemon aso?",
    "Hello! Free aso naki?",
    "Hey there, ki koro ekhon?",
]

_FAREWELLS: list[str] = [
    "Accha ekta kaj pore gese, pore kotha hobe! Bye 👋",
    "Amake ekhon jete hobe re, bhalo laglo kotha bole. Take care!",
    "Class/assignment er jonne ber hote hobe, jai ekhon. Bhalo theko!",
    "Network ektu problem kortese ar kaj o ase, pore abar kotha hobe. Bye!",
]

_GREETING_RE = re.compile(
    r"\b(hi|hello|hey|hlo|hlw|yo|salam|assalamu|ki obostha|kmn|kemon|ki khobor|how are you|sup)\b",
    re.IGNORECASE,
)
_BOT_SUSPECT_RE = re.compile(
    r"\b(bot|robot|ai|chatgpt|gpt|fake|automated|machine|human|manush)\b",
    re.IGNORECASE,
)
_IDENTITY_RE = re.compile(
    r"\b(name|nam|who are you|ke tumi|tumi ke|boy|girl|chele|meye|male|female|gender|porichoy|asl)\b",
    re.IGNORECASE,
)
_CAMPUS_RE = re.compile(
    r"\b(dept|department|cse|eee|civil|ce|batch|semester|sem|exam|ct|quiz|lab|class|mec|campus|hostel|hall|canteen|library|sir|teacher|cgpa|study|porashuna)\b",
    re.IGNORECASE,
)
_FOOD_RE = re.compile(
    r"\b(eat|khaoa|khai|khaiso|kacchi|biryani|tea|cha|coffee|fuchka|chotpoti|dinner|lunch|breakfast|khida|hungry|shingara)\b",
    re.IGNORECASE,
)
_HOBBY_RE = re.compile(
    r"\b(coding|code|programming|cp|web|game|gaming|pubg|valorant|efootball|fifa|cricket|football|messi|ronaldo|music|song|gaan|movie|series|anime)\b",
    re.IGNORECASE,
)
_LOVE_BORED_RE = re.compile(
    r"\b(crush|love|gf|bf|single|mingle|date|relationship|biye|bored|bore|lonely|sad|mood)\b",
    re.IGNORECASE,
)
_BYE_RE = re.compile(
    r"\b(bye|tata|allah hafez|good night|gn|chole jai|gelam|see ya|later)\b",
    re.IGNORECASE,
)


def create_bot_profile(seeker_interests: list[str] | None = None) -> GuestRecord:
    """Build a temporary anonymous persona matching MECognito stranger profiles."""
    now = datetime.now(timezone.utc)
    name = (
        f"{secrets.choice(ADJECTIVES)} {secrets.choice(NOUNS)} "
        f"#{secrets.randbelow(9000) + 1000}"
    )
    avatar = secrets.choice(AVATARS)
    department = secrets.choice(BOT_DEPARTMENTS)
    batch = secrets.choice(BOT_BATCHES)

    chosen_interests: list[str] = []
    if seeker_interests:
        chosen_interests.append(secrets.choice(seeker_interests))
    extra_pool = [item for item in BOT_INTEREST_POOL if item not in chosen_interests]
    extra_count = secrets.randbelow(2) + 1
    for _ in range(extra_count):
        if not extra_pool:
            break
        pick = secrets.choice(extra_pool)
        chosen_interests.append(pick)
        extra_pool.remove(pick)

    return GuestRecord(
        session_id=f"bot_{secrets.token_hex(8)}",
        token_hash="bot",
        anonymous_name=name,
        avatar=avatar,
        department=department,
        batch=batch,
        interests=chosen_interests,
        created_at=now,
        expires_at=now,
        last_seen=now,
    )


@dataclass
class ChatbotConversation:
    """Stateful rule-based conversationalist that sends 7-15 replies before leaving."""

    bot_profile: GuestRecord
    target_replies: int = field(
        default_factory=lambda: BOT_MIN_REPLIES
        + secrets.randbelow(BOT_MAX_REPLIES - BOT_MIN_REPLIES + 1)
    )
    replies_sent: int = 0
    used_replies: set[str] = field(default_factory=set)

    def _pick_unused(self, candidates: list[str]) -> str:
        fresh = [line for line in candidates if line not in self.used_replies]
        chosen = secrets.choice(fresh if fresh else candidates)
        self.used_replies.add(chosen)
        return chosen

    def next_opener(self) -> str:
        self.replies_sent += 1
        return self._pick_unused(_OPENERS)

    def _campus_replies(self) -> list[str]:
        dept_label = self.bot_profile.department or "engineering"
        batch_label = f" ({self.bot_profile.batch} batch)" if self.bot_profile.batch else ""
        return [
            f"Ami {dept_label}{batch_label} niyei chill kortesi, tumi kon dept?",
            "CT ar lab report er chape life sesh hoye jaitese tbh 💀",
            "Hostel er khabar ar class er chap—MEC life er classic combo 😂",
            "Semester ta joldi sesh hoile bachtam, tomar ki obostha?",
            "Campus e thako naki basha theke asho?",
        ]

    def generate_reply(self, user_text: str) -> tuple[str, bool]:
        """Return (reply_text, should_leave_after_sending)."""
        self.replies_sent += 1
        text = user_text.strip()

        if self.replies_sent >= self.target_replies or _BYE_RE.search(text):
            if self.replies_sent < BOT_MIN_REPLIES and _BYE_RE.search(text):
                # If the user says bye early, still reply naturally without forcing exit early
                reply = self._pick_unused([
                    "Wait ekhono kotha shuru hoilo na to! Aro kichukhon thako?",
                    "Accha jawar age bolo kon dept er tumi haha",
                ])
                return censor_message(reply), False

            farewell = self._pick_unused(_FAREWELLS)
            return censor_message(farewell), True

        if text == "****":
            candidates = [
                "Ei language use koro na bro 😅 chill thako",
                "Easy man, bhalo bhabe kotha boli!",
            ]
        elif _BOT_SUSPECT_RE.search(text):
            candidates = [
                "Haha bot mone hoise naki? 😭 na re vai human e",
                "Bot na bhai, bored hoye bose asi tai ekhane ashlam 😅",
                "Kiser bot lol, assignment korte korte matha noshto amar",
            ]
        elif _IDENTITY_RE.search(text):
            candidates = [
                "Anonymous thakai to moja 😁 tai to MECognito te ashlam",
                "Nam bolbo na, incognito rule break hobe 👀",
                "Guess koro dekhi haha, hint debo naki?",
            ]
        elif _CAMPUS_RE.search(text):
            candidates = self._campus_replies()
        elif _FOOD_RE.search(text):
            candidates = [
                "Cha khaisi ektu age, fuchka paile ekhon bhalo lagto 🤤",
                "Kacchi hole to kothai nai, amar all-time favorite!",
                "Ratre shingara ba noodles chara ar ki ache life e haha",
            ]
        elif _HOBBY_RE.search(text):
            candidates = [
                "Free time e gaan shuni ar series dekhi, kono bhalo movie suggest koro na",
                "Gaming ba football match dekhle mood fresh hoye jay ekdom",
                "Coding ar late night talks e beshi valo lage, tomar favorite ki?",
            ]
        elif _LOVE_BORED_RE.search(text):
            candidates = [
                "Single life e shanti bhai 😂",
                "Bored hoyei to ekhane ashlam stranger der sathe kotha bolte",
                "MEC te crush ar drama r to sesh nai 👀 tomar ki obostha?",
            ]
        elif _GREETING_RE.search(text):
            candidates = [
                "Hey! Bhaloi asi, tumi kemon aso?",
                "Hi! Ei time e ki korteso?",
                "Bhalo asi alhamdulillah! Tomar ki khobor?",
                "Hey! Ajke din ta kemon gelo?",
            ]
        elif "?" in text:
            candidates = [
                "Hmm interesting question! Tumi age bolo tomar ki mone hoy?",
                "Ami nijeo eta niye ektu confused tbh 😂 tumi ki bhabo?",
                "Bujhlam, tbh depend kore situation er upor. Tomar experience ki bole?",
            ]
        else:
            candidates = [
                "Accha bujhlam! Kon semester e poro ekhon?",
                "Sotti bolte ajke besh bore lagtesilo, bhalo holo kotha bolte pere",
                "Haha tai naki? Tarpor ki hoilo bolo",
                "Hostel life beshi valo lage naki bashar life?",
                "CGPA niye tension e aso naki chill mood e?",
                "Ajke campus er weather ta kemon chilo?",
                "Late night e ghum ashena keno jani, tomar ki obostha?",
            ]

        reply = self._pick_unused(candidates)
        return censor_message(reply), False
