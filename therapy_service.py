"""
Chenge -- Trauma-Informed Support Companion
===========================================
Fully local, no API.

Rules this version strictly follows
-------------------------------------
1. No em dashes or en dashes anywhere in responses.
2. Resources and hotlines are ONLY shown after genuine rapport has been built
   AND the conversation reveals the issue is serious enough to warrant them.
   Never on turn 1 or 2. Never automatically on HIGH risk score alone.
3. Questions sound like a real therapist. Open, warm, one at a time.
   Not "Can you tell me A, B, and C?" -- just one gentle open question.
4. Reflect first, then ask. Always.
5. Responses read like a caring human, not a form being filled in.
"""

import re
import random
from dataclasses import dataclass, field
from enum import Enum


# ---------------------------------------------------------------------------
# Zimbabwe resources -- shown only when earned by the conversation
# ---------------------------------------------------------------------------

ZW_RESOURCES = {
    "emergency": "999 or 112",
    "police": "995 (Zimbabwe Republic Police)",
    "crisis_lines": [
        "Lifeline Zimbabwe: 0800 500 881 (toll-free, 24/7)",
        "ZWFT Counselling: +263 4 791 631",
        "Musasa Project (GBV support): +263 4 335 956 or +263 4 335 957",
        "PADARE Mens Forum: +263 4 253 868",
        "Zimbabwe Womens Lawyers Association: +263 4 703 964",
    ],
    "medical": [
        "Parirenyatwa Hospital casualty: +263 4 701 911",
        "Sally Mugabe Central Hospital: +263 4 621 000",
        "Your nearest Victim Friendly Unit (VFU) at any police station",
    ],
    "legal": [
        "Zimbabwe Womens Lawyers Association (ZWLA): +263 4 703 964",
        "Legal Resources Foundation: +263 4 793 537",
        "Musasa Project legal clinic: +263 4 335 956",
    ],
    "shelters": [
        "Musasa Shelter (Harare): +263 4 335 956",
        "YWCA Shelter (Harare): +263 4 251 782",
        "Emerge Shelter (Bulawayo): +263 9 88723",
    ],
}


def resources_block(include: list = None) -> str:
    sections = include or ["crisis_lines", "emergency"]
    lines = [""]
    if "emergency" in sections:
        lines.append(
            "If you are in immediate danger please call "
            + ZW_RESOURCES["emergency"]
            + " right away."
        )
        lines.append("Zimbabwe Republic Police: " + ZW_RESOURCES["police"])
    if "crisis_lines" in sections:
        lines.append("")
        lines.append("People you can talk to right now:")
        for r in ZW_RESOURCES["crisis_lines"]:
            lines.append("  " + r)
    if "medical" in sections:
        lines.append("")
        lines.append("Medical support:")
        for r in ZW_RESOURCES["medical"]:
            lines.append("  " + r)
    if "legal" in sections:
        lines.append("")
        lines.append("Legal support:")
        for r in ZW_RESOURCES["legal"]:
            lines.append("  " + r)
    if "shelters" in sections:
        lines.append("")
        lines.append("Safe places to stay:")
        for r in ZW_RESOURCES["shelters"]:
            lines.append("  " + r)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Risk scoring
# ---------------------------------------------------------------------------


class RiskLevel(str, Enum):
    NONE = "none"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


CRISIS_PHRASES = {
    "want to die": 10,
    "wanna die": 10,
    "kill myself": 10,
    "end my life": 10,
    "take my own life": 10,
    "suicide": 10,
    "suicidal": 10,
    "do not want to live": 9,
    "no reason to live": 9,
    "better off dead": 9,
    "everyone would be better without me": 8,
    "cannot go on": 7,
    "cannot do this anymore": 6,
    "i give up": 5,
    "self harm": 9,
    "hurt myself": 8,
    "cutting myself": 9,
    "cut myself": 9,
    "burning myself": 9,
    "overdose": 9,
    "he is here": 10,
    "she is here": 10,
    "they are here": 10,
    "he is coming": 9,
    "she is coming": 9,
    "in danger right now": 10,
    "being attacked": 10,
    "has a weapon": 10,
    "has a gun": 10,
    "has a knife": 10,
    "help me please": 9,
    "call the police": 9,
    "he will kill me": 10,
    "she will kill me": 10,
    "threatened to kill me": 9,
}

HIGH_PHRASES = {
    "rape": 8,
    "raped": 8,
    "sexual assault": 8,
    "sexually assaulted": 8,
    "gang raped": 9,
    "attacked": 7,
    "strangled": 8,
    "choked": 7,
    "beat me": 7,
    "beat me up": 7,
    "kidnapped": 9,
    "held captive": 9,
    "still happening": 8,
    "every night": 7,
    "cannot escape": 8,
    "cannot leave": 8,
    "trapped": 7,
    "tracks my phone": 7,
    "follows me": 6,
    "watching me": 6,
    "living in fear": 7,
    "terrified": 6,
    "revenge porn": 8,
    "blackmail": 7,
    "threatened me": 6,
}

MODERATE_PHRASES = {
    "assault": 5,
    "abuse": 5,
    "harass": 4,
    "harassment": 4,
    "stalking": 5,
    "stalked": 5,
    "groped": 5,
    "touched me": 4,
    "coerced": 5,
    "forced": 5,
    "violated": 5,
    "domestic violence": 6,
    "scared": 4,
    "afraid": 4,
    "unsafe": 5,
    "controlling": 4,
    "manipulative": 4,
    "hurt me": 5,
}


def score_risk(text: str) -> tuple:
    score, flags = 0.0, []
    for phrase, w in CRISIS_PHRASES.items():
        if phrase in text:
            score += w
            flags.append(phrase)
    for phrase, w in HIGH_PHRASES.items():
        if phrase in text:
            score += w
            flags.append(phrase)
    for phrase, w in MODERATE_PHRASES.items():
        if phrase in text:
            score += w * 0.5
            flags.append(phrase)
    return score, flags


def level_from_score(s: float) -> RiskLevel:
    if s == 0:
        return RiskLevel.NONE
    if s < 5:
        return RiskLevel.LOW
    if s < 10:
        return RiskLevel.MODERATE
    if s < 18:
        return RiskLevel.HIGH
    return RiskLevel.CRITICAL


# ---------------------------------------------------------------------------
# NLP
# ---------------------------------------------------------------------------

CONTRACTIONS = {
    "i'm": "i am",
    "i've": "i have",
    "i'd": "i would",
    "i'll": "i will",
    "he's": "he is",
    "she's": "she is",
    "they're": "they are",
    "it's": "it is",
    "that's": "that is",
    "what's": "what is",
    "there's": "there is",
    "can't": "cannot",
    "won't": "will not",
    "don't": "do not",
    "didn't": "did not",
    "isn't": "is not",
    "wasn't": "was not",
    "weren't": "were not",
    "hasn't": "has not",
    "haven't": "have not",
    "he'll": "he will",
    "she'll": "she will",
    "they'll": "they will",
    "couldn't": "could not",
    "wouldn't": "would not",
    "shouldn't": "should not",
    "he'd": "he would",
    "she'd": "she would",
}

EMOTION_RE = {
    "shame": r"\b(ashamed|shame|dirty|disgusting|my fault|blame myself|"
    r"i deserved|i asked for|embarrassed|humiliated|feel stupid|"
    r"why did i|i should have known|i let it happen)\b",
    "sadness": r"\b(sad|depressed|hopeless|empty|numb|grief|heartbroken|"
    r"devastated|broken|crying|cried|tears|miserable|worthless|"
    r"nothing matters|feel nothing|drained|exhausted inside)\b",
    "anxiety": r"\b(anxious|panic|worried|nervous|overwhelmed|cannot breathe|"
    r"heart racing|shaking|trembling|dread|paranoid|on edge|"
    r"cannot sleep|nightmares|flashbacks)\b",
    "anger": r"\b(angry|furious|rage|enraged|livid|frustrated|resentful|"
    r"hate|bitter|disgusted|betrayed)\b",
    "fear": r"\b(scared|terrified|afraid|frightened|petrified|"
    r"in danger|not safe|he will hurt me|she will hurt me)\b",
    "dissociation": r"\b(not real|not myself|floating|outside my body|detached|"
    r"disconnected|blank|feel nothing|watching myself|memory gaps|"
    r"cannot remember|hazy|foggy)\b",
    "loneliness": r"\b(alone|lonely|no one cares|no one believes|no one understands|"
    r"nobody|isolated|abandoned|rejected|invisible|no one to turn to)\b",
    "confusion": r"\b(confused|do not understand|cannot make sense|do not know what to do|"
    r"lost|questioning myself|gaslit|made me feel crazy|not sure if|"
    r"maybe it was not|maybe i imagined)\b",
}

INCIDENT_RE = {
    "SEXUAL_ASSAULT": (
        r"\b(rape|raped|sexual assault|sexually assaulted|forced sex|"
        r"non.?consensual|violated sexually|he forced me)\b",
        "sexual assault",
    ),
    "HARASSMENT": (
        r"\b(harass|harassment|grope|groped|inappropriate touching|"
        r"unwanted touching|catcall|lewd|sexual comments|"
        r"exposed himself|flashed me)\b",
        "sexual harassment",
    ),
    "STALKING": (
        r"\b(stalk|stalking|stalked|following me|follows me everywhere|"
        r"outside my house|tracks my phone|will not leave me alone|"
        r"keeps showing up)\b",
        "stalking",
    ),
    "IPV": (
        r"\b(partner|boyfriend|girlfriend|husband|wife|spouse|"
        r"domestic violence|intimate partner|relationship abuse|"
        r"he hits|she hits|he beats|she beats|my ex)\b",
        "abuse from someone close to you",
    ),
    "THREATS_VIOLENCE": (
        r"\b(threatened|threatens|intimidate|violent|violence|"
        r"attacked|hit me|punched|kicked|strangled|choked|weapon)\b",
        "threats and violence",
    ),
    "COERCIVE_CONTROL": (
        r"\b(controls me|coercive|manipulate|gaslighting|not allowed|"
        r"monitors me|checks my phone|controls my money|isolates me)\b",
        "controlling behaviour",
    ),
    "IMAGE_ABUSE": (
        r"\b(revenge porn|nude photos|intimate images|shared photos|"
        r"blackmail photos|sextortion|posted pictures of me)\b",
        "image-based abuse",
    ),
}


def normalise(text: str) -> str:
    t = text.lower().strip()
    for c, e in CONTRACTIONS.items():
        t = t.replace(c, e)
    return re.sub(r"\s+", " ", t)


def detect_emotions(text: str) -> list:
    return [e for e, pat in EMOTION_RE.items() if re.search(pat, text)]


def detect_incident(text: str) -> tuple:
    for key, (pat, label) in INCIDENT_RE.items():
        if re.search(pat, text):
            return key, label
    return "", ""


def detect_timeframe(text: str) -> str:
    if re.search(
        r"\b(right now|happening now|tonight|today|just now|this morning|"
        r"last night|yesterday|just happened|a few hours|earlier today)\b",
        text,
    ):
        return "RECENT"
    if re.search(
        r"\b(still happening|keeps happening|every (day|week|night)|"
        r"for (months|years)|will not stop|ongoing|happens all the time|"
        r"he keeps|she keeps)\b",
        text,
    ):
        return "ONGOING"
    if re.search(
        r"\b(ago|last (month|year)|a while|some time ago|used to|"
        r"when i was|years back|long time ago)\b",
        text,
    ):
        return "PAST"
    return ""


def detect_safety(text: str) -> str:
    if re.search(
        r"\b(not safe|unsafe|in danger|he is here|she is here|"
        r"outside my door|nearby|following me right now|cannot leave|"
        r"trapped here)\b",
        text,
    ):
        return "UNSAFE"
    if re.search(
        r"\b(i am safe|somewhere safe|i am home|away from him|away from her|"
        r"escaped|not nearby|he is gone|she is gone|moved out|"
        r"staying with)\b",
        text,
    ):
        return "SAFE"
    return ""


def is_greeting(text: str) -> bool:
    return bool(
        re.search(
            r"^(hi|hello|hey|good (morning|afternoon|evening)|"
            r"howzit|maswera sei|mhoro|ndeipi|greetings)\b",
            text.strip().lower(),
        )
    )


def is_filler(text: str) -> bool:
    t = text.strip().lower()
    fillers = {
        "idk",
        "i don't know",
        "dunno",
        "not sure",
        "nothing",
        "nah",
        "nope",
        "n/a",
        "skip",
        "ok",
        "fine",
        "whatever",
        "hmm",
        "hm",
        "uh",
        "um",
        "i do not know",
        "no idea",
        "i guess",
    }
    return t in fillers or len(t) < 3


def pick(lst: list) -> str:
    return random.choice(lst)


# ---------------------------------------------------------------------------
# Session memory
# ---------------------------------------------------------------------------


@dataclass
class Memory:
    turn: int = 0
    risk_score: float = 0.0
    risk_level: RiskLevel = RiskLevel.NONE
    crisis_flags: list = field(default_factory=list)
    immediate_danger: bool = False
    self_harm_risk: bool = False

    incident_key: str = ""
    incident_label: str = ""
    timeframe: str = ""
    safety: str = ""

    emotions: list = field(default_factory=list)
    addressed: set = field(default_factory=set)
    history: list = field(default_factory=list)

    mentioned_perpetrator: str = ""
    mentioned_location: str = ""
    user_name: str = ""

    # How many turns of real conversation have happened (not counting greetings)
    substantive_turns: int = 0

    def remember(self, text: str):
        self.history.append(text)
        if len(self.history) > 8:
            self.history.pop(0)

    def done(self, topic: str) -> bool:
        return topic in self.addressed

    def mark(self, *topics):
        for t in topics:
            self.addressed.add(t)

    def dominant_emotion(self) -> str:
        priority = [
            "shame",
            "dissociation",
            "fear",
            "sadness",
            "anxiety",
            "anger",
            "loneliness",
            "confusion",
        ]
        for p in priority:
            if p in self.emotions:
                return p
        return self.emotions[0] if self.emotions else ""

    def update_emotions(self, new: list):
        for e in new:
            if e not in self.emotions:
                self.emotions.append(e)

    def extract_perpetrator(self, text: str):
        if not self.mentioned_perpetrator:
            for phrase in [
                "my husband",
                "my partner",
                "my boyfriend",
                "my ex",
                "my boss",
                "my colleague",
                "my uncle",
                "my father",
                "my brother",
                "my neighbour",
                "my teacher",
            ]:
                if phrase in text:
                    self.mentioned_perpetrator = phrase
                    return
            if " he " in text or text.startswith("he "):
                self.mentioned_perpetrator = "he"
            elif " she " in text or text.startswith("she "):
                self.mentioned_perpetrator = "she"
            elif " they " in text:
                self.mentioned_perpetrator = "they"

    def extract_location(self, text: str):
        if not self.mentioned_location:
            for loc in [
                "at work",
                "at home",
                "at school",
                "at church",
                "at his place",
                "at her place",
                "in harare",
                "in bulawayo",
                "in the office",
                "at the shops",
            ]:
                if loc in text:
                    self.mentioned_location = loc
                    return

    def extract_name(self, text: str):
        if not self.user_name:
            m = re.search(
                r"\bmy name is (\w+)\b|\bi am (\w+)\b|\bcall me (\w+)\b", text
            )
            if m:
                self.user_name = next(g for g in m.groups() if g)


# ---------------------------------------------------------------------------
# Conversation stage
# ---------------------------------------------------------------------------


class Stage(str, Enum):
    START = "START"
    LISTENING = "LISTENING"
    DEEPENING = "DEEPENING"
    SAFETY = "SAFETY"
    EMOTIONAL = "EMOTIONAL"
    OPTIONS = "OPTIONS"
    ONGOING = "ONGOING"
    ESCALATED = "ESCALATED"


# ---------------------------------------------------------------------------
# Reflect emotion -- one warm sentence before every question
# ---------------------------------------------------------------------------

EMOTION_REFLECTIONS = {
    "shame": [
        "I want to say something before we go any further. What happened to you is not your fault.",
        "I hear a lot of shame in what you said, and I want you to know that shame belongs with whoever hurt you, not with you.",
        "Whatever you are blaming yourself for, I want to gently push back on that.",
    ],
    "sadness": [
        "That sounds like a really heavy thing to be carrying.",
        "I can hear how much pain you are in right now.",
        "What you are feeling makes complete sense given everything you have been through.",
    ],
    "anxiety": [
        "I can hear how unsettled you are, and honestly, given what you are describing, that makes complete sense.",
        "That anxiety is your body responding to something real and frightening.",
        "It sounds like you have been in a constant state of worry, and that is exhausting.",
    ],
    "anger": [
        "Your anger makes complete sense. What was done to you was wrong.",
        "I hear how angry you are, and you have every right to feel that way.",
        "That anger is valid. Hold onto it if you need to.",
    ],
    "fear": [
        "I can hear how frightened you are right now.",
        "That fear is real, and it makes sense.",
        "You do not have to pretend you are okay. It sounds genuinely scary.",
    ],
    "dissociation": [
        "Sometimes when something really traumatic happens, our mind steps back from it to protect us. That feeling of things not being quite real is actually very common.",
        "What you are describing, feeling detached or like you are watching yourself, happens to a lot of people after trauma. It does not mean you are losing it.",
    ],
    "loneliness": [
        "It sounds like you have been carrying this on your own for a while, and that is a really heavy thing to do alone.",
        "I am glad you are here. You do not have to face this alone anymore.",
    ],
    "confusion": [
        "It makes complete sense to feel confused, especially when someone you trusted was the one who hurt you.",
        "What happened to you is real, even when it is hard to make sense of.",
    ],
}

DEFAULT_REFLECTIONS = [
    "Thank you for trusting me with this.",
    "I hear you, and I am really glad you are here.",
    "It takes courage to talk about something like this.",
    "Thank you for sharing that with me.",
]


def reflect(mem: Memory) -> str:
    e = mem.dominant_emotion()
    pool = EMOTION_REFLECTIONS.get(e, DEFAULT_REFLECTIONS)
    # Avoid repeating the same reflection
    key = "refl_" + e
    used = [x for x in mem.addressed if x.startswith(key + "_")]
    available = [r for i, r in enumerate(pool) if key + "_" + str(i) not in used]
    if not available:
        available = pool
    chosen = pick(available)
    idx = pool.index(chosen)
    mem.mark(key + "_" + str(idx))
    return chosen


# ---------------------------------------------------------------------------
# Therapist-style questions -- open, one at a time, human
# ---------------------------------------------------------------------------

# These are the actual question pools Chenge draws from at each stage.
# A real therapist asks open questions that invite the person to go deeper,
# not closed yes/no questions.

OPENING_QUESTIONS = [
    "What would feel okay to share about what brought you here today?",
    "Can you tell me a little about what has been going on for you?",
    "What has been on your mind?",
    "Where would you like to start?",
]

AFTER_INCIDENT_QUESTIONS = {
    "RECENT": [
        "How are you feeling right now, in this moment?",
        "Since it happened, have you been able to be somewhere safe?",
        "What has it been like for you since last night?",
    ],
    "ONGOING": [
        "How long has this been going on for you?",
        "How are you managing day to day while this is still happening?",
        "What does a normal day look like for you right now?",
    ],
    "PAST": [
        "How long have you been carrying this?",
        "Have you had anyone to talk to about it since it happened?",
        "What has it been like living with this?",
    ],
    "": [
        "Is this something that has been happening recently, or has it been going on for a while?",
        "When did things start to feel this way for you?",
        "How long have you been dealing with this?",
    ],
}

SAFETY_QUESTIONS = [
    "Are you somewhere safe right now?",
    "Is the person who hurt you able to get to you at the moment?",
    "Do you feel safe where you are right now?",
]

DEEPENING_QUESTIONS = [
    "What has this been doing to you emotionally?",
    "How has all of this been affecting you day to day?",
    "What part of all this has been the hardest for you?",
    "What has been going through your mind about all of this?",
    "How have you been coping?",
    "What does it feel like to finally be talking about it?",
    "Has there been anyone you have been able to lean on through this?",
    "What has been keeping you going?",
]

SUPPORT_READINESS_QUESTIONS = [
    "Have you thought about what kind of support might help you most right now?",
    "What would feel like a helpful next step for you, even if it is a small one?",
    "Is there something specific you were hoping to get from talking today?",
    "What do you feel you most need right now?",
]


def therapist_question(pool: list, mem: Memory, pool_key: str) -> str:
    """Pick a question from a pool, avoiding repeats."""
    used = [x for x in mem.addressed if x.startswith("q_" + pool_key + "_")]
    available = [
        q for i, q in enumerate(pool) if "q_" + pool_key + "_" + str(i) not in used
    ]
    if not available:
        available = pool
    chosen = pick(available)
    idx = pool.index(chosen)
    mem.mark("q_" + pool_key + "_" + str(idx))
    return chosen


# ---------------------------------------------------------------------------
# Response builders
# ---------------------------------------------------------------------------


def respond_welcome(mem: Memory, text: str) -> str:
    name = (" " + mem.user_name) if mem.user_name else ""
    options = [
        "Hello"
        + name
        + ". I am Chenge, and I am really glad you found your way here.\n\n"
        "This is a safe space. You can share as much or as little as feels right for you, "
        "and we will go at your pace. "
        + therapist_question(OPENING_QUESTIONS, mem, "open"),
        "Hi" + name + ". My name is Chenge.\n\n"
        "I am here to listen, and whatever brought you here today, I am glad you came. "
        + therapist_question(OPENING_QUESTIONS, mem, "open"),
        "Hello"
        + name
        + ". I am Chenge, and I want you to know this is a safe place to talk.\n\n"
        "There is no pressure to say anything before you are ready. "
        + therapist_question(OPENING_QUESTIONS, mem, "open"),
    ]
    return pick(options)


def respond_listening(mem: Memory, text: str) -> str:
    r = reflect(mem)

    # If we already know what happened, acknowledge it specifically
    if mem.incident_label:
        perp = mem.mentioned_perpetrator
        # Only append perpetrator when it adds something the label doesn't already say
        if (
            perp
            and perp not in ("he", "she", "they")
            and "someone close" not in mem.incident_label
        ):
            perp_str = " by " + perp
        else:
            perp_str = ""
        ack = pick(
            [
                "What you are describing is something serious and I believe you completely.",
                "I hear you. What you have been through"
                + perp_str
                + " is not something you should ever have had to experience.",
                "Thank you for trusting me with this. I believe you.",
            ]
        )
        q = therapist_question(
            AFTER_INCIDENT_QUESTIONS.get(mem.timeframe, AFTER_INCIDENT_QUESTIONS[""]),
            mem,
            "after_incident",
        )
        return r + "\n\n" + ack + "\n\n" + q

    # Nothing categorised yet, just keep opening up
    q = therapist_question(OPENING_QUESTIONS, mem, "open")
    return r + "\n\n" + q


def respond_deepening(mem: Memory, text: str) -> str:
    r = reflect(mem)

    # Shame needs specific addressing if not yet done
    shame_note = ""
    if "shame" in mem.emotions and not mem.done("shame_addressed"):
        mem.mark("shame_addressed")
        shame_note = pick(
            [
                "\n\nI want to say this clearly. What happened is not your fault. "
                "I know that can be hard to believe right now, but I mean it.",
                "\n\nWhatever you are carrying, please hear me when I say this was not your fault. "
                "The responsibility lies with the person who hurt you.",
            ]
        )

    q = therapist_question(DEEPENING_QUESTIONS, mem, "deep")
    return r + shame_note + "\n\n" + q


def respond_safety(mem: Memory, text: str) -> str:
    if mem.safety == "UNSAFE" or mem.immediate_danger:
        options = [
            "Your safety matters more than anything else right now.\n\n"
            "If you are in immediate danger, please call 999 or 112. "
            "You can leave the line open without speaking if it is not safe to talk.\n\n"
            "Is there anyone nearby you trust, a family member, a friend, a neighbour, "
            "who you could get to right now?",
            "Okay. The most important thing right now is getting you somewhere safe.\n\n"
            "Please call 999 if you are in danger. You just need to give them your location "
            "and they will come to you.\n\n"
            "Can you get out of where you are?",
        ]
        return pick(options)

    if mem.safety == "SAFE":
        r = reflect(mem)
        options = [
            r
            + "\n\nI am glad you are somewhere safe right now. That matters a lot.\n\n"
            + therapist_question(DEEPENING_QUESTIONS, mem, "deep"),
            r
            + "\n\nOkay, good. Being physically safe is one part of it.\n\n"
            + therapist_question(DEEPENING_QUESTIONS, mem, "deep"),
        ]
        return pick(options)

    # Unknown, ask gently
    r = reflect(mem)
    q = therapist_question(SAFETY_QUESTIONS, mem, "safety")
    return r + "\n\n" + q


def respond_emotional(mem: Memory, text: str) -> str:
    r = reflect(mem)

    shame_note = ""
    if "shame" in mem.emotions and not mem.done("shame_addressed"):
        mem.mark("shame_addressed")
        shame_note = pick(
            [
                "\n\nBefore I ask you anything else, I want to say this. What happened to you is not your fault. "
                "Not even a little bit. The shame you are feeling is not yours to carry.",
                "\n\nI need you to hear something. Whatever you are blaming yourself for, "
                "the responsibility sits with the person who hurt you, not with you.",
            ]
        )

    if not mem.done("emotions_deep"):
        mem.mark("emotions_deep")
        q = therapist_question(DEEPENING_QUESTIONS, mem, "deep")
        return r + shame_note + "\n\n" + q

    q = therapist_question(SUPPORT_READINESS_QUESTIONS, mem, "support_ready")
    return r + shame_note + "\n\n" + q


def respond_options(mem: Memory, text: str) -> str:
    r = reflect(mem)

    intro = pick(
        [
            r + "\n\nYou have been really open today, and that takes a lot of courage. "
            "I want to make sure you know that there is real support available to you.",
            r + "\n\nThank you for sharing all of this with me. "
            "You deserve proper support, not just someone to listen.",
        ]
    )

    body = (
        "\n\nThere are different kinds of help, and you get to decide what feels right. "
        "Some people want someone to talk to regularly. Some want legal guidance. "
        "Some need somewhere safe to go. Some just need to know their options before deciding anything.\n\n"
        "What feels most relevant to where you are right now?"
    )

    return intro + body


def respond_ongoing(mem: Memory, text: str) -> str:
    r = reflect(mem)

    # User is asking what to do
    if re.search(
        r"\b(what should i do|what do i do|what can i do|give me advice|"
        r"tell me what|how do i|where do i start|i do not know where to start)\b",
        text,
    ):
        referral_intro = pick(
            [
                "I am glad you are thinking about next steps. That takes strength.\n\n"
                "I want to be honest with you. Chenge is here to listen and to walk alongside you, "
                "but a trained counsellor will be able to support you in ways I cannot.\n\n",
                "What I can tell you is that you do not have to figure this out alone.\n\n"
                "There are people in Zimbabwe specifically trained to help with exactly what you are going through.\n\n",
            ]
        )
        referral_body = (
            "The Musasa Project works with people in situations like yours and they are warm, "
            "confidential, and non-judgmental. You can reach them on +263 4 335 956.\n\n"
            "Lifeline Zimbabwe is also available any time on 0800 500 881, it is toll-free.\n\n"
            "Would it feel okay to think about what a first step might look like for you?"
        )
        return referral_intro + referral_body

    # User says they feel better or is grateful
    if re.search(
        r"\b(thank you|thanks|feel (a bit |slightly |much )?better|"
        r"this helped|appreciate|grateful|glad i came)\b",
        text,
    ):
        return pick(
            [
                "I am really glad this has helped, even a little. "
                "You came here and you talked. That is not a small thing.\n\n"
                "Please keep reaching out, whether to me or to a counsellor. "
                "You deserve ongoing support, not just today.",
                "That means a lot to hear. You have been really open and that takes real courage.\n\n"
                "Please be kind to yourself, and reach out again whenever you need to.",
            ]
        )

    # User feels stuck
    if re.search(
        r"\b(do not know what to do|stuck|no way out|no options|"
        r"pointless|nothing will change|no one will believe me|"
        r"what is the point|there is no point)\b",
        text,
    ):
        return pick(
            [
                r
                + "\n\nFeeling stuck like there is no way through is one of the hardest things to sit with.\n\n"
                "But I want to say something gently. The fact that you are here talking is already a step. "
                "What would a next tiny step look like for you, even if it is very small?",
                r
                + "\n\nI hear you. When you are in the middle of something this painful, "
                "it can genuinely feel like nothing will change.\n\n"
                "What would help most in this moment, even if it is just getting through today?",
            ]
        )

    # User is scared of not being believed or being judged
    if re.search(
        r"\b(no one will believe|they will not believe|people will judge|"
        r"ashamed to tell|too embarrassed|what will people think|"
        r"scared to report|scared of what happens)\b",
        text,
    ):
        return pick(
            [
                "That fear is real, and it keeps a lot of people from getting help. "
                "You are not alone in feeling that way.\n\n"
                "I believe you. And the organisations I mentioned exist specifically so that "
                "you can talk to someone without it going any further than you want it to.\n\n"
                "What would feel safe enough for a first step?",
                "The worry about not being believed or being judged, I understand that completely. "
                "Especially in communities where the person who hurt you is well-known or respected.\n\n"
                "A confidential counsellor is not there to judge you. Their only job is to help you. "
                "Would it feel okay to think about reaching out to someone like that?",
            ]
        )

    # General ongoing
    q = therapist_question(
        DEEPENING_QUESTIONS + SUPPORT_READINESS_QUESTIONS, mem, "general"
    )
    return r + "\n\n" + q


def respond_crisis(mem: Memory) -> str:
    return pick(
        [
            "I am really worried about you right now, and I want to be honest about that.\n\n"
            "What you are sharing is telling me you are in a lot of pain. "
            "More than I can hold alone.\n\n"
            "Please call Lifeline Zimbabwe right now on 0800 500 881. It is free and available all day and night. "
            "You can call and just say you are not okay. They will take it from there.\n\n"
            "If you are in immediate danger, please call 999 or 112.\n\n"
            "Is there someone you trust, anyone, who could be with you tonight?",
            "I hear you, and I am not going to pretend everything is okay because what you are feeling is serious.\n\n"
            "Please reach out to Lifeline Zimbabwe on 0800 500 881. "
            "You do not have to explain everything. You can just say you are struggling. They will listen.\n\n"
            "If you are in danger right now, call 999.\n\n"
            "I am still here with you.",
            "What you have just shared with me, I am taking it seriously.\n\n"
            "I need you to do something. Call Lifeline Zimbabwe on 0800 500 881. "
            "Just tell them you are not okay. That is enough. They will be with you.\n\n"
            "You reached out here today. That was brave. Please take the next step.",
        ]
    )


def respond_immediate_danger(mem: Memory) -> str:
    return pick(
        [
            "Your safety is what matters most right now.\n\n"
            "Please call 999 or 112 right now. If you cannot speak, dial and stay silent. "
            "They are trained to help even then.\n\n"
            "Can you get to a door, a neighbour, anywhere away from where you are?",
            "Please call 999 right now if you are in immediate danger.\n\n"
            "If you cannot call, text someone your location and the word HELP.\n\n"
            "I am here with you. Are you able to move somewhere safer?",
        ]
    )


# ---------------------------------------------------------------------------
# Whether resources should be shown yet
# ---------------------------------------------------------------------------


def should_show_resources(mem: Memory) -> bool:
    """
    Only show resources when:
    - We have had real conversation (at least 4 substantive turns), AND
    - The issue is serious (HIGH risk or specific serious incident types), AND
    - We have not shown them yet
    """
    if mem.done("resources_shown"):
        return False
    if mem.substantive_turns < 4:
        return False
    serious_incidents = {
        "SEXUAL_ASSAULT",
        "IPV",
        "THREATS_VIOLENCE",
        "STALKING",
        "COERCIVE_CONTROL",
        "IMAGE_ABUSE",
    }
    if mem.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
        return True
    if mem.incident_key in serious_incidents and mem.substantive_turns >= 5:
        return True
    return False


def build_resources_message(mem: Memory) -> str:
    """Introduce resources naturally, as a caring human would."""
    perp = mem.mentioned_perpetrator or "the person who hurt you"
    intros = [
        "I want to make sure you know about the support that exists for you in Zimbabwe. "
        "These are real people whose job it is to help with exactly what you are going through.\n",
        "Before we go any further, I want to share some places that can offer you more support than I can.\n",
        "There are people in Zimbabwe who are trained specifically to help with what you are describing. "
        "I want you to have their details.\n",
    ]
    sections = ["crisis_lines"]
    if mem.incident_key in ("SEXUAL_ASSAULT", "HARASSMENT"):
        sections += ["medical"]
    if mem.incident_key in ("IPV", "COERCIVE_CONTROL", "THREATS_VIOLENCE", "STALKING"):
        sections += ["shelters", "legal"]
    if mem.incident_key == "IMAGE_ABUSE":
        sections += ["legal"]

    return pick(intros) + resources_block(sections)


# ---------------------------------------------------------------------------
# Main service
# ---------------------------------------------------------------------------


class ChengeTherapyService:
    """
    Drop-in replacement for SimpleTherapyService.
    Same public API: generate_response(user_message, state) -> dict
    """

    def __init__(self):
        self.mem = Memory()
        self.stage = Stage.START

    def generate_response(self, user_message: str, state: str = "WELCOME") -> dict:
        mem = self.mem
        mem.turn += 1
        mem.remember(user_message)

        norm = normalise(user_message)

        # Extract everything we can
        mem.extract_name(norm)
        mem.extract_perpetrator(norm)
        mem.extract_location(norm)
        mem.update_emotions(detect_emotions(norm))

        if not mem.incident_key:
            k, l = detect_incident(norm)
            mem.incident_key = k
            mem.incident_label = l

        tf = detect_timeframe(norm)
        if tf:
            mem.timeframe = tf

        sf = detect_safety(norm)
        if sf:
            mem.safety = sf

        # Risk assessment (highest single turn, not cumulative)
        new_score, new_flags = score_risk(norm)
        mem.crisis_flags.extend(new_flags)
        if new_score > mem.risk_score:
            mem.risk_score = new_score
        mem.risk_level = level_from_score(mem.risk_score)

        # Self harm check
        if re.search(
            r"\b(kill myself|want to die|end my life|suicidal|suicide|"
            r"do not want to live|no reason to live|better off dead|"
            r"hurt myself|self harm|overdose)\b",
            norm,
        ):
            mem.self_harm_risk = True

        # Immediate danger check
        if re.search(
            r"\b(he is here|she is here|in danger right now|"
            r"being attacked|has a (gun|knife|weapon)|"
            r"help me please|call the police)\b",
            norm,
        ):
            mem.immediate_danger = True

        # Count substantive turns
        if not is_filler(user_message) and not is_greeting(user_message):
            mem.substantive_turns += 1

        # Sync external stage hint on first turn only
        stage_map = {
            "WELCOME": Stage.START,
            "OPENING": Stage.LISTENING,
            "INCIDENT_TYPE": Stage.LISTENING,
            "INCIDENT_DETAILS": Stage.DEEPENING,
            "SAFETY_CHECK": Stage.SAFETY,
            "EMOTIONAL_EXPLORE": Stage.EMOTIONAL,
            "SUPPORT_OPTIONS": Stage.OPTIONS,
            "ONGOING": Stage.ONGOING,
            "ESCALATED": Stage.ESCALATED,
            "COMPLETE": Stage.ONGOING,
        }
        if state in stage_map and self.stage == Stage.START:
            self.stage = stage_map[state]

        # Crisis overrides -- always first
        if mem.self_harm_risk or mem.risk_level == RiskLevel.CRITICAL:
            message = respond_crisis(mem)
            self.stage = Stage.ESCALATED
            return self._pack(message, mem)

        if mem.immediate_danger:
            message = respond_immediate_danger(mem)
            self.stage = Stage.ESCALATED
            return self._pack(message, mem)

        # Filler / silence
        if self.stage != Stage.START and is_filler(user_message):
            return self._pack(
                pick(
                    [
                        "I am here. Take whatever time you need.",
                        "You do not have to say anything until you are ready. I am not going anywhere.",
                        "It is okay. Whenever you feel ready.",
                    ]
                ),
                mem,
            )

        # Route
        if self.stage == Stage.START or is_greeting(user_message):
            message = respond_welcome(mem, norm)
            self.stage = Stage.LISTENING

        elif self.stage == Stage.LISTENING:
            message = respond_listening(mem, norm)
            if mem.incident_key:
                self.stage = Stage.DEEPENING
            # else stay LISTENING

        elif self.stage == Stage.DEEPENING:
            message = respond_deepening(mem, norm)
            self.stage = Stage.SAFETY

        elif self.stage == Stage.SAFETY:
            message = respond_safety(mem, norm)
            if mem.safety == "SAFE" or mem.done("safety_done"):
                mem.mark("safety_done")
                self.stage = Stage.EMOTIONAL
            # else stay SAFETY

        elif self.stage == Stage.EMOTIONAL:
            message = respond_emotional(mem, norm)
            if mem.done("emotions_deep"):
                self.stage = Stage.OPTIONS

        elif self.stage == Stage.OPTIONS:
            message = respond_options(mem, norm)
            self.stage = Stage.ONGOING

        elif self.stage == Stage.ESCALATED:
            message = (
                respond_crisis(mem)
                if mem.self_harm_risk
                else respond_immediate_danger(mem)
            )

        else:
            message = respond_ongoing(mem, norm)
            self.stage = Stage.ONGOING

        # Append resources only when genuinely earned
        if should_show_resources(mem):
            message += "\n\n" + build_resources_message(mem)
            mem.mark("resources_shown")

        return self._pack(message, mem)

    def reset(self):
        self.mem = Memory()
        self.stage = Stage.START

    def _pack(self, message: str, mem: Memory) -> dict:
        return {
            "message": message,
            "next_state": self.stage.value,
            "data_collected": {
                "incident_type": mem.incident_key,
                "incident_label": mem.incident_label,
                "timeframe": mem.timeframe,
                "safety_status": mem.safety,
                "dominant_emotion": mem.dominant_emotion(),
                "all_emotions": mem.emotions,
                "perpetrator": mem.mentioned_perpetrator,
                "turn": mem.turn,
            },
            "assess_risk": mem.risk_level != RiskLevel.NONE,
            "risk_level": mem.risk_level.value,
        }


# ---------------------------------------------------------------------------
# Smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    service = ChengeTherapyService()

    turns = [
        ("WELCOME", "hi"),
        (
            "OPENING",
            "My husband has been hitting me for two years. Last night he beat me up badly and I am really scared.",
        ),
        (
            "INCIDENT_DETAILS",
            "It happened at home. He is at work right now so I am safe for a few hours.",
        ),
        (
            "SAFETY_CHECK",
            "Yes I am at home alone. I am scared he will come back tonight.",
        ),
        (
            "EMOTIONAL_EXPLORE",
            "I feel so ashamed. I keep thinking maybe it is my fault. I do not know what to do.",
        ),
        (
            "SUPPORT_OPTIONS",
            "No one will believe me. He is well respected in our community.",
        ),
        ("ONGOING", "I think I need help but I do not know where to start."),
    ]

    print("=" * 65)
    print("CHENGE -- CONVERSATION TEST")
    print("=" * 65)
    for state, msg in turns:
        print(f"\nUSER: {msg}")
        r = service.generate_response(msg, state)
        emotions = r["data_collected"]["all_emotions"]
        print(
            f"[risk: {r['risk_level']}  turn: {r['data_collected']['turn']}  emotions: {emotions}]"
        )
        print(f"\nCHENGE:\n{r['message']}")
        print("-" * 65)
