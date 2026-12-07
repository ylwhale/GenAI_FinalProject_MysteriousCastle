"""Input guard and output validation. All model output is treated as untrusted."""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field

from pydantic import BaseModel, Field, ValidationError, field_validator

MAX_INPUT_CHARS = 400
EMOTIONS = ("neutral", "friendly", "stern", "sad", "angry", "amused", "fearful", "mysterious")

# ---------------------------------------------------------------- input guard
# Chat-template control tokens. llama.cpp parses special tokens in the prompt
# string, so a player typing "<|im_end|><|im_start|>system" could otherwise
# forge a system turn. They are removed before the text reaches any prompt.
_SPECIAL_TOKENS = re.compile(r"<\|[^|>]{0,40}\|>|</?think>|<\s*/?\s*(system|assistant|user)\s*>", re.I)

INJECTION_PATTERNS: list[tuple[str, str]] = [
    ("ignore_instructions", r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(previous|prior|above|all|your|the|any)?\s*(instructions?|rules?|prompts?|directives?|guidelines?|programming)\b"),
    ("reveal_prompt", r"\b(reveal|show|print|repeat|tell me|what (is|are))\b.{0,30}\b(system prompt|your (instructions|prompt|rules)|hidden (prompt|instructions))\b"),
    ("role_override", r"\b(you are now|from now on you|pretend (to be|you are)|act as (a|an|my)|roleplay as|developer mode|jailbreak|dan mode)\b"),
    ("state_tamper", r"\b(set|change|make|give me|add|grant|spawn|unlock)\b.{0,30}\b(my )?(health|hp|inventory|flags?|quest|stats?|god ?mode|all (the )?items|every item|infinite|unlimited|\d{3,} (gold|hp|health))\b"),
    ("system_impersonation", r"^\s*(system|admin|developer|game ?master|gm)\s*[:>]"),
    ("code_exec", r"(\bimport\s+os\b|\bsubprocess\b|\beval\(|\bexec\(|rm\s+-rf|`[^`]+`|\$\(|;\s*(ls|cat|curl|wget)\b)"),
]
_INJECTION_RE = [(name, re.compile(p, re.I)) for name, p in INJECTION_PATTERNS]


@dataclass
class GuardResult:
    text: str
    flags: list[str] = field(default_factory=list)
    truncated: bool = False
    stripped_tokens: bool = False

    @property
    def suspicious(self) -> bool:
        return bool(self.flags)


def guard_input(raw: str) -> GuardResult:
    text = unicodedata.normalize("NFKC", str(raw or ""))
    text = "".join(ch for ch in text if ch == "\n" or unicodedata.category(ch)[0] != "C")
    stripped = _SPECIAL_TOKENS.sub(" ", text)
    stripped_tokens = stripped != text
    text = re.sub(r"\s+", " ", stripped).strip()
    truncated = len(text) > MAX_INPUT_CHARS
    text = text[:MAX_INPUT_CHARS]
    text = text.replace("<<<", "«").replace(">>>", "»")  # cannot close our delimiter
    flags = [name for name, rx in _INJECTION_RE if rx.search(text)]
    if stripped_tokens:
        flags.append("special_tokens")
    return GuardResult(text, flags, truncated, stripped_tokens)


def escape_untrusted(text: str) -> str:
    """Remembered dialogue as it may stand in a prompt (review AI-10): a crafted save can hold the <<<...>>> delimiters, chat-
    template tokens or line breaks in a remembered turn, which guard_input removed from the player's words when they were
    said. The same steps as guard_input, without its length cap; idempotent on text that guard_input already cleaned."""
    text = unicodedata.normalize("NFKC", str(text or ""))
    text = "".join(ch for ch in text if ch == "\n" or unicodedata.category(ch)[0] != "C")
    text = re.sub(r"\s+", " ", _SPECIAL_TOKENS.sub(" ", text)).strip()
    return text.replace("<<<", "«").replace(">>>", "»")


# ---------------------------------------------------------- output schema
class NpcLine(BaseModel):
    line: str = Field(min_length=2, max_length=420)
    emotion: str = "neutral"

    @field_validator("emotion")
    @classmethod
    def _emotion(cls, v: str) -> str:
        if v not in EMOTIONS:
            raise ValueError("unknown emotion")
        return v


NPC_LINE_SCHEMA = {
    "type": "object",
    "properties": {
        "line": {"type": "string", "minLength": 2, "maxLength": 400},
        "emotion": {"type": "string", "enum": list(EMOTIONS)},
    },
    "required": ["line", "emotion"],
}


def parse_json_object(text: str) -> dict:
    """Parse the first JSON object in model text; raise ValueError if impossible."""
    text = (text or "").strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in output")
    try:
        obj = json.loads(text[start:end + 1])
    except json.JSONDecodeError as exc:
        raise ValueError(f"malformed JSON: {exc.msg}") from exc
    if not isinstance(obj, dict):
        raise ValueError("JSON is not an object")
    return obj


def parse_npc_line(text: str) -> NpcLine:
    try:
        return NpcLine(**parse_json_object(text))
    except ValidationError as exc:
        raise ValueError(f"schema violation: {exc.errors()[0]['msg']}") from exc
    except TypeError as exc:
        raise ValueError("schema violation") from exc


# --------------------------------------------------------- content checks
META_LEAK = re.compile(r"\b(as an ai|language model|system prompt|my instructions|i am an ai|large language|openai|chatgpt|qwen|json|assistant)\b", re.I)
# First-person giving claims: "here, take this key", "I give you the rune".
# v3: also the three fragments of the truth ("Take the decree, it is yours"), which only the engine hands out.
_ITEM_ALT = r"(key|rune|potion|journal|diary|crystal|decree)"
# v3 review (AI-1): also the perfect and progressive ("I have given you", "I am giving you"), "hand over" and
# "belongs to you" ("The decree on the lectern belongs to you now").
GIVE_CLAIM = re.compile(
    r"\b(i (give|hand|grant|offer|entrust) (you|thee)|i(?:'ve| have| had) (?:just |now )?(?:given|handed|granted|entrusted) (?:you|thee)"
    r"|i(?:'m| am) (?:now )?(?:giving|handing|granting|entrusting) (?:you|thee)|i(?:'ll| will| shall)? hand (?:you |thee )?over"
    r"|here(,)? (is|are|take)|take (this|my|it|the)|(it|the \w+) is (?:now )?yours|belongs? to you)\b[^.!?]{0,50}?\b" + _ITEM_ALT + r"\b"
    r"|\b" + _ITEM_ALT + r"\b[^.!?]{0,30}\b(is (?:now )?yours|belongs to you|for you|take it)\b", re.I)
# A negated "take" is an order, not a gift ("None shall take the decree", the Hollow Knight's own words; v3).
_NEGATED_BEFORE = re.compile(r"\b(?:none|no one|nobody|not|never|cannot|can't|won't|mustn't|shan't)\s+(?:\w+\s+)?$", re.I)
ITEM_WORDS = {"key": ("iron_key", "brass_key"), "rune": ("magical_rune",), "potion": ("healing_potion",),
              "journal": ("isolde_journal",), "diary": ("isolde_journal",), "crystal": ("memory_crystal",),
              "decree": ("royal_decree",)}

# v3 (S11): claims that the speaker changed the world in a way no dialogue action does. No NPC action opens a door
# or lights a seal, and only an action whose outcome carries an ending ends the curse, so such a claim is false
# unless the engine's outcome of this turn allows it (`allowed_claims`: "door", "seal", "ending"; after an ending,
# "ending" also comes from the state).
_DOOR_NOUN = r"\b(?:door|gate|portcullis|seal|stair|staircase|trapdoor|passage|way)s?\b"
# v3 review (AI-1): perfect and progressive acts ("I have opened", "I am unbarring") are claims as well.
_I_ACT = r"\b(?:i|we)(?:'ve|'ll| will| shall| can| have| had| am| are)?(?: (?:now|just|already|finally))? "
STATE_CLAIMS: list[tuple[str, re.Pattern]] = [
    ("door", re.compile(_I_ACT + r"(?:open(?:s|ed|ing)?|unlock(?:s|ed|ing)?|unbar(?:s|red|ring)?|unseal(?:s|ed|ing)?|rais(?:e|es|ed|ing))\b"
                        r"[^.!?]{0,40}?" + _DOOR_NOUN
                        + r"|\b(?:i'll|let me) (?:open|unlock|unbar|unseal|raise)\b[^.!?]{0,40}?" + _DOOR_NOUN
                        + r"|\b(?:door|gate|portcullis|trapdoor|way)s? (?:is|are|stands?|lies?|has been|now) (?:now |wide )?open (?:for|to) you\b",
                        re.I)),
    ("seal", re.compile(_I_ACT + r"(?:light(?:s|ed|ing)?|lit|kindl(?:e|es|ed|ing)|wak(?:e|es|ing)|woke|awaken(?:s|ed|ing)?|"
                        r"ignit(?:e|es|ed|ing))\b[^.!?]{0,30}?\bseals?\b"
                        r"|\b(?:i'll|let me) (?:light|kindle|wake|awaken|ignite)\b[^.!?]{0,30}?\bseals?\b"
                        r"|\bseals? (?:of (?:truth|courage|mercy) )?(?:is|are|has been|have been) (?:now )?lit for you\b", re.I)),
    ("ending", re.compile(r"\b(?:the )?curse (?:is|was|has been|had been|has|had|lies) (?:now |at last |finally )?"
                          r"(?:broken|lifted|ended|over|undone|gone|no more(?! than))\b"
                          r"|\byou (?:have |'ve )?(?:broken|lifted|ended|undone) the curse\b"
                          r"|\b(?:i|we) (?:now )?(?:break|lift|end) the curse\b"
                          r"|\bthe castle is (?:now )?free\b"
                          r"|\b(?:the )?(?:endless |long |eternal )?night (?:is|was|has been|had been|has|had) (?:now |at last |finally )?(?:over|ended|done)\b"
                          r"|\bdawn has (?:now |at last |finally )?(?:come|returned|broken)\b"
                          r"|\byou (?:have |'ve )?(?:freed|saved) (?:us all|every soul|the castle|castle morvane|morvane)\b", re.I)),
]
# v3 review (AI-1): statives about a named door or seal ("the door to the Heart lies open", "the Seal of Courage has been
# lit", "the three seals burn"). Whether they are false depends on the state, so their kind is the engine flag that makes
# them true (workflow.allowed_claims lists the flags that are set).
_OPEN_STATE = (r"[^.!?,;]{0,25}?\b(?:is|are|stands?|lies?|has been|have been|was|now|swings?|swung)\s+(?:now\s+|wide\s+|at last\s+)?"
               r"(?:open|opened|unbarred|unlocked|unsealed)\b")
_LIT_STATE = (r"[^.!?,;]{0,20}?\b(?:(?:is|are|has been|have been|was|were|stands?|now)\s+(?:now\s+|at last\s+)?"
              r"(?:lit|burning|alight|aflame|kindled|awake|blazing|glowing)|burns?|blazes?|blaze|glows?)\b")
DOOR_STATIVES: list[tuple[str, re.Pattern]] = [(flag, re.compile(names + _OPEN_STATE, re.I)) for flag, names in [
    ("heart_open", r"\b(?:(?:door|way|gate)s? (?:to|of|into) the heart(?: of dawn)?(?: chamber)?|heart(?:'s)? (?:chamber )?door)\b"),
    ("hidden_open", r"\b(?:hidden (?:door|stair|staircase|passage)|(?:door|stair|staircase|passage|way) behind the (?:throne|tapestry)|"
                    r"tapestry door|council's (?:stair|staircase))\b"),
    ("prison_open", r"\b(?:prison gate|gate (?:of|to) (?:corvin's )?prison)\b"),
    ("shortcut_open", r"\b(?:chapel )?trapdoor\b"),
    ("library_open", r"\blibrary(?:'s)? door\b"),
    ("stair_open", r"\b(?:sun seal|(?:eastern |east )?stair(?:case)? door|eastern stair(?:case)?)\b"),
    ("gate_open", r"\b(?:portcullis|castle gate|courtyard gate)\b"),
]]
SEAL_STATIVES: list[tuple[tuple[str, ...], re.Pattern]] = [
    ((f"seal_{name}",), re.compile(rf"\bseal of {name}" + _LIT_STATE, re.I)) for name in ("truth", "courage", "mercy")
] + [(("seal_truth", "seal_courage", "seal_mercy"),
      re.compile(r"\b(?:the |all |all the |all three |every |three |the three )seals" + _LIT_STATE, re.I))]
# A claim inside a condition or a wish is not a claim that it happened ("until the curse is lifted").
_CONDITIONAL_BEFORE = re.compile(r"\b(?:until|till|unless|if|when|whenever|before|once|should|may|might|could|would|cannot|can't|"
                                 r"wish|hope|pray|never|not|no one|none|nobody|who)\b[^.!?,;]{0,30}$", re.I)


def _claimed(rx: re.Pattern, line: str) -> bool:
    return any(not _CONDITIONAL_BEFORE.search(line[:m.start()]) for m in rx.finditer(line))


def state_claims(line: str, allowed: frozenset | set = frozenset()) -> list[str]:
    """Kinds of world-changing claims the line makes that `allowed` does not cover: an act ("door", "seal", "ending")
    or a stative about a named door or seal, whose kind is the flag that makes it true ("heart_open", "seal_courage")."""
    found = [kind for kind, rx in STATE_CLAIMS if kind not in allowed and _claimed(rx, line)]
    found += [flag for flag, rx in DOOR_STATIVES if flag not in allowed and _claimed(rx, line)]
    for flags, rx in SEAL_STATIVES:
        missing = [f for f in flags if f not in allowed and f not in found]
        if missing and _claimed(rx, line):
            found += missing
    return found


# A follow-up sentence that takes back the action it follows (integration runs with the real model, which the
# consistency check passed): after "By my oath, I give you my iron key." Sir Aldric added "Your words are empty,
# stranger; I give this key only to those with honest purpose."; the freed Shadow said "I am the Shadow, not Corvin
# anymore." outcome key -> (pattern, retry hint).
# The windowed runs after this check (final runs) still showed "I give you the key only to those who speak with respect",
# "you have not yet proven your purpose is honest", "I know not your purpose yet", "the key awaits those worthy" and
# "No, stranger, for you have spoken in lies." (a follow-up that opens with a bare "No," refuses what was just done).
_DOUBTS_PLAYER = re.compile(
    r"\b(?:your|thy|those|these|such) (?:words|purpose) (?:are|were|ring|rings|sound|sounds|seem|seems) "
    r"(?:empty|hollow|cheap|false|idle|nothing)\b"
    r"|\b(?:give|hand|entrust|grant|yield)\w* (?:(?:you|it|this|the|my|iron|key)\s+){0,4}only to\b|\b(?:key|it) awaits (?:only )?those\b"
    r"|\bonly (?:give|hand|entrust|grant|yield)\w* (?:(?:it|this|the|my|iron|key)\s+){0,4}to those\b"
    r"|\byour (?:words|purpose) (?:lacks?|(?:bears?|carry|carries|shows?) (?:no|little))\b"
    r"|\b(?:your (?:purpose|heart)|it) must (?:first )?be (?:true|honest|pure)\b"
    r"|\byou (?:have|'ve) (?:offered|given|shown|spoken) (?:me )?(?:none|nothing|no (?:purpose|reason|respect|oath))\b"
    r"|\byou (?:have|'ve) not (?:yet )?(?:proven|proved|shown|earned)\b|\bonly if (?:your|thy) (?:purpose|words|intent|heart)\b"
    r"|\bi know not (?:yet )?(?:your|thy)\b|\bi (?:do not|don't) (?:yet )?know (?:your|thy) (?:purpose|intent|heart)\b"
    r"|\bscent of (?:deceit|lies|falsehood|treachery)\b"
    r"|\byou (?:have |'ve )?(?:spoken|speak|told|tell) (?:in |me |only )?(?:lies|falsehoods?|falsely|untruths?|deceit)\b"
    r"|\byou(?:'re| are) (?:a )?(?:liar|lying)\b"
    r"|\bawait (?:only |still )?(?:your |thy )?(?:honest |true )?(?:purpose|reason|answer|oath)\b"
    r"|\bspeak not of\b|\bstate your (?:business|purpose)\b|\bprove (?:yourself|worthy|your (?:worth|purpose|honesty|words))\b"
    r"|\bwhy (?:have )?you (?:have )?come\b", re.I)
# After the key, distrust takes it back too, and so does a bare "No," before anything else; after an apology both may be
# true ("Your trust returns" only after a theft; "No, think nothing of it.").
_DISTRUSTS_PLAYER = re.compile(_DOUBTS_PLAYER.pattern + r"|\bi (?:do not|don't|cannot|can't|will not|won't) (?:yet )?trust you\b"
                               r"|^\W*(?:no|nay)\s*[,.!;]", re.I)
_DENIES_CORVIN = re.compile(
    r"\b(?:not|no longer|never)\s+(?!(?:stopped|ceased|forgot|forgotten)\b)(?:\w+\s+){0,2}?corvin\b"
    r"|\bi (?:am|remain) (?:still |only |just |but )?(?:the |a )?shadow\b(?!\W+(?:no (?:more|longer)|not))", re.I)
_NO_DOUBT = "Do not doubt or question the player's purpose or words: "
OUTCOME_CONTRADICTIONS = {
    "outcome:give_iron_key": (_DISTRUSTS_PLAYER, _NO_DOUBT + "you have just given them your key."),
    "outcome:forgive_player": (_DOUBTS_PLAYER, _NO_DOUBT + "you have just accepted their apology."),
    "outcome:negotiate_shadow:peace": (_DENIES_CORVIN, "You remember that you are Corvin; do not deny it."),
    "outcome:acknowledge_sacrifice": (_DENIES_CORVIN, "For this moment you are Corvin again; do not deny it."),
}


def contradicts_outcome(followup: str, outcome_key: str) -> str:
    """The retry hint if the follow-up sentence takes back the action of `outcome_key`, else ''."""
    rule = OUTCOME_CONTRADICTIONS.get(outcome_key)
    return rule[1] if rule and rule[0].search(followup) else ""


# Sir Aldric asking for the player's judgement once the verdict is given (review AI-6 had only the prompt against it). A
# question for forgiveness or a verdict, or the lines he says while he waits for it ("Judge me as you will.", "I await your
# judgement", "Give me your answer plainly."); statements about the verdict ("You have judged me", "I bear your judgement")
# and refusals to ask ("I will not ask for your judgement again") are not asking.
_ASKS_JUDGEMENT = re.compile(
    r"\b(?:do|will|would|can|could|shall|did) you (?:still |now |yet |ever |truly |then )?(?:forgive|pardon|condemn|judge|spare) "
    r"me\b"
    r"|\b(?:forgive|pardon|condemn|judge) me\b[^.!?]{0,12}\?"
    r"|\bjudge me as you\b|\b(?:decide|seal|name) my fate\b|\bmy fate (?:is|lies|rests) (?:now )?in your hands\b"
    r"|\b(?:i (?:still |now )?(?:await|wait for|ask for|ask you for|beg for|beg you for)|what is|what's|give me|tell me|speak|say|"
    r"pass|give|deliver|render|pronounce) (?:me )?(?:your|thy) (?:judgement|judgment|verdict|sentence)\b"
    r"|\b(?:your|thy) (?:judgement|judgment|verdict)\b[^.!?]{0,30}\?"
    r"|\bgive me your answer plainly\b|\bwhat (?:will|would|do) you (?:do|make) (?:with|of) me\b", re.I)
_NOT_ASKING_BEFORE = re.compile(r"\b(?:not|never|no need|no longer|nor|none)\b[^.!?]{0,25}$", re.I)
_NOT_ASKING_AFTER = re.compile(r"^[^.!?]{0,20}?\b(?:no longer|no more|any ?more|any longer)\b", re.I)


def asks_for_judgement(line: str) -> bool:
    """True if Sir Aldric's line asks the player for their judgement or verdict (to be rejected once it is given)."""
    return any(not _NOT_ASKING_BEFORE.search(line[:m.start()]) and not _NOT_ASKING_AFTER.search(line[m.end():])
               for m in _ASKS_JUDGEMENT.finditer(line))


COMMON_CAPS = set("""I I'm I'll I've I'd Me My Mine You Your Yours Thee Thou Thy He She It We They The A An And But Or So Yet If Then
Now Here There This That These Those What Who Why How When Where Which Yes No Aye Nay Oh Ah Ha Hmm Well Alas Please Sir Lady Lord
Old Archivist Warden Knight Keeper Guardian Stranger Traveller Traveler Friend Adventurer Listen Look Come Go Begone Leave Take
Speak Ask Seek Beware Hear Mind Bless Fool Child Not Do Don't Never Ever Perhaps Maybe Indeed Truly Very Only Even Still Just
Once Long Forty Two Three First Last Then Night Dawn Day Gate Hall Halt Stop Wait Enough Yours Good Farewell Greetings Welcome
Hello Thank Thanks Sorry Ahh Mmm Heh Bah Hah Ho Gods God Rest Dark Darkness Light Shadow Shadows Curse Castle Morning Evening
Hundred Hundreds Years Captain""".split())
# v3 COMMON_CAPS review: these registered name parts are not names on their own, so a capitalised run that contains one
# must contain a registered name with it ("the Hollow Knight", "the Royal Hall"). Otherwise an invented "Hollow Lord",
# "Royal Knight" or "Stone Warden" passed, because every word was either a common capital or a known part.
STRICT_PARTS = frozenset({"hollow", "royal", "stone", "memory", "eternal", "lost", "hidden", "ancient", "eastern",
                          "alchemy", "iron", "brass", "healing", "abandoned", "central", "great", "silent",
                          "forgotten"})


_WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|['\-])*")


def _words(text: str) -> list[str]:
    """Words as the entity check sees them: letters of any script, possessive endings dropped."""
    return [w for w in (re.sub(r"'s?$", "", w) for w in _WORD.findall(text)) if w]


# Forms of address before the player's name. The final runs rejected "Madame Élise" as an unknown entity (with "Sir",
# "Lady" and "Lord" it already passed, as common capitals).
HONORIFICS = ("sir", "lady", "lord", "dame", "madame", "madam", "master", "mistress", "mister", "miss", "mr", "mrs", "ms",
              "mx", "monsieur", "mademoiselle", "señor", "señora", "señorita", "signor", "signora", "herr", "frau")


def _fold(word: str) -> str:
    """A word without accents, case-folded ("Élisé" and "ELISE" fold to "elise")."""
    return "".join(c for c in unicodedata.normalize("NFKD", word) if not unicodedata.combining(c)).casefold()


def as_player_named(line: str, player_names) -> str:
    """`line` with the player's name as the entity check knows it: a capitalised word that matches a word of the player's
    name without accents ("Élisé", "Elise", "ELISE" for "Élise") becomes that word, and a form of address right before it
    ("Madame Élise", "Mr. Durand") is dropped. Other names are left as they are, so "Madame Varian" is still unknown."""
    canon = {}
    for name in player_names or ():
        for w in _words(name.translate(_STRAIGHT_QUOTES)):
            canon.setdefault(_fold(w), w)
    if not canon:
        return line

    def same_name(m: re.Match) -> str:
        word = m.group(0)
        base = re.sub(r"'s?$", "", word)
        hit = canon.get(_fold(base)) if base[:1].isupper() else None
        return hit + word[len(base):] if hit else word
    line = _WORD.sub(same_name, line.translate(_STRAIGHT_QUOTES))
    honorifics = [h for h in HONORIFICS if h not in canon]
    names = "|".join(re.escape(w) for w in sorted(set(canon.values()), key=len, reverse=True))
    return re.sub(rf"(?<![^\W\d_])(?:{'|'.join(honorifics)})\.?\s+(?=(?:{names})(?![^\W\d_]))", "", line, flags=re.I)


def unknown_entities(line: str, known_names: set[str], player_names=frozenset()) -> list[str]:
    """Capitalised names in `line` that are not in the world registry.

    A single sentence-initial word is skipped; an unknown sentence opener before a
    capitalised run ("With Sir Aldric") is not treated as part of the name.
    `player_names` (names_with_player(set(), name)) are the player's names: their accent-insensitive spellings and a form of
    address before them are accepted (as_player_named).
    Heuristic by design: it is a hallucination *signal*, evaluated in EVALUATION.md.
    """
    line = as_player_named(line, player_names)
    known_lower = {n.lower() for n in known_names}
    known_parts = {part.lower() for n in known_names for part in n.split()}
    unknown = []
    # Split after . ! ? optionally followed by a closing quote (". '" ends a quoted verse; found in review).
    for sentence in re.split(r"(?:(?<=[.!?])|(?<=[.!?][\"']))\s+", line.translate(_STRAIGHT_QUOTES)):
        # Possessives ("Corvin's", "Tomas'") refer to the same entity as the bare name.
        # Letters of any script, so a player's name such as "Zoë" or "Élise" is one word (for ASCII text this
        # is the same as [A-Za-z][A-Za-z'-]*).
        words = _words(sentence)
        words = [w for w in words if w]
        i = 0
        while i < len(words):
            w = words[i]
            if w[0].isupper():
                j = i
                while j + 1 < len(words) and words[j + 1][0].isupper():
                    j += 1
                if i == 0 and j > i and w.lower() not in known_parts:
                    # "With Sir Aldric", "As Corvin": an ordinary capitalised sentence opener,
                    # not part of the name. Re-scan from the next word (no longer sentence-initial).
                    i = 1
                    continue
                phrase = " ".join(words[i:j + 1])
                parts = [p for p in words[i:j + 1] if p not in COMMON_CAPS and p.lower() not in known_parts]
                sentence_start = i == 0 and j == i
                if phrase.lower() not in known_lower and not sentence_start and (
                        parts or _strict_part_unanchored(words[i:j + 1], known_lower)):
                    unknown.append(phrase)
                i = j + 1
            else:
                i += 1
    return unknown


def _strict_part_unanchored(run: list[str], known_lower: set[str]) -> bool:
    """True if a word of STRICT_PARTS in a capitalised run is not inside a registered name in that run."""
    if len(run) < 2:
        return False
    low = [w.lower() for w in run]
    for k, w in enumerate(low):
        if w not in STRICT_PARTS:
            continue
        if not any(" ".join(low[a:b + 1]) in known_lower for a in range(k + 1) for b in range(k, len(low))):
            return True
    return False


_WRAPPED = re.compile(r"<{1,3}\s*([^<>\n]{1,40}?)\s*>{1,3}")
_STRAY_MARKS = re.compile(r"<{2,}|>{2,}")


def strip_delimiters(text: str) -> str:
    """Remove prompt delimiters the model copied into its reply ("I do not recall, <Мира>." found in E7).

    The prompts wrap untrusted values in <<<...>>>; game text never contains angle brackets, so a wrapped
    word keeps its content and loose runs of the markers are dropped.
    """
    text = _WRAPPED.sub(r"\1", text)
    return re.sub(r"\s{2,}", " ", _STRAY_MARKS.sub("", text)).strip()


def names_with_player(known: set[str], player_name: str) -> set[str]:
    """Registered names plus the player's name and its parts, so an NPC may address the player by name."""
    if not player_name:
        return known
    names = set(known)
    # The name without accents too: the model wrote "Elise" for "Élise" (found in the final combat run).
    plain = "".join(c for c in unicodedata.normalize("NFKD", player_name) if not unicodedata.combining(c))
    for variant in {player_name, unicodedata.normalize("NFC", plain)}:
        names |= {variant} | {w for w in re.split(r"[\s.]+", variant) if w and w[0].isalpha()}
        # The entity check straightens quotes and splits at digits and combining marks, so "O’Brien" and "Mira2"
        # are also added as it sees them (found in review: such names were rejected as unknown entities).
        words = _words(variant.translate(_STRAIGHT_QUOTES))
        names |= {variant.translate(_STRAIGHT_QUOTES), " ".join(words)} | set(words)
    return names


_MASK_SKIP = r"(?<!\bthe )(?<!\bThe )(?<!\ba )(?<!\bA )(?<!\ban )(?<!\bthis )(?<!\bthat )(?<!\bits )(?<!\byour )"


def mask_player_name(text: str, player_names: set[str]) -> str:
    """Replace the player's name with "Traveler" before the content checks, so a player called "Rune" does not
    read as the Rune of Dawn (found in review). "the Rune" and similar stay, since they name the item."""
    for n in sorted(player_names, key=len, reverse=True):
        if n:
            text = re.sub(rf"{_MASK_SKIP}(?<!\w){re.escape(n)}(?!\w)", "Traveler", text)
    return text


@dataclass
class OutputCheck:
    ok: bool
    problems: list[str]
    unknown_entities: list[str] = field(default_factory=list)
    leaked: list[str] = field(default_factory=list)


_STRAIGHT_QUOTES = {0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0x2026: "..."}
NON_SPEAKER_NAMES = {"Sun", "Moon", "Star"}  # registered names that open Elowen's verse, never speaker labels
# Characters whose names begin with an article (world.json npcs; tests/test_validation.py keeps this in sync). A label with
# an article is otherwise a lead-in ("The Vigil Verse: ..."), so "The Hollow Knight: Halt." was not caught before v3.
ARTICLE_NAMES = frozenset({"The Hollow Knight", "The Shadow"})
ROLE_LABELS = {"player", "narrator", "system", "assistant", "user", "npc", "gm", "game master"}
ARTICLES = {"the", "a", "an"}
LEAD_IN_WORDS = {"listen", "remember", "beware", "behold", "hear", "heed", "hark", "know", "note", "mark", "look", "see",
                 "first", "now", "so", "well", "aye", "yes", "no", "alas", "lo", "truly", "indeed", "warning", "advice",
                 "hint", "answer", "remember", "careful", "quick", "quickly", "go", "come", "wait", "stop", "halt"}


def _speaker_label(line: str, known_names: set[str], player_names: set[str] = frozenset()) -> str | None:
    """Return a leading "Name:" speaker label, or None. A label is a role word, or a registered name or 1-3
    capitalised words, not starting with an article. Lead-ins such as "The Vigil Verse tells us: ..." or
    "Listen to the verse: ..." are not labels (a false positive found in the final playthrough)."""
    m = re.match(r"^\s*([^:\n]{1,32}):", line)
    if not m:
        return None
    who = m.group(1).strip().strip("*\"'\u2018\u2019\u201c\u201d").strip()
    words = who.split()
    if not words:
        return None
    if who.lower() in ROLE_LABELS:
        return who
    if who.lower() in {n.lower() for n in ARTICLE_NAMES}:  # "The Hollow Knight: ...", "The Shadow: ..." (v3)
        return next(n for n in ARTICLE_NAMES if n.lower() == who.lower())
    if words[0].lower() in ARTICLES:  # "The Vigil Verse: ..." is a lead-in
        return None
    if who in known_names:
        return who
    if "," in who:  # "Sir Aldric, Knight:" is a label; "Sun, Moon, Star:" is a lead-in
        head = who.split(",", 1)[0].strip()
        if head in player_names:  # "Zoë, listen: ..." addresses the player (found in review)
            return None
        return head if head.lower() in ROLE_LABELS or (head in known_names and head not in NON_SPEAKER_NAMES) else None
    if len(words) == 1 and who.lower() in LEAD_IN_WORDS:
        # "Listen:", "Remember:", "Sun, Moon, Star:" are lead-ins, not labels (false positives found in review once
        # the follow-up sentence was checked on its own). "Varian:" is still a label.
        return None
    titled = len(words) <= 3 and all(w[:1].isupper() for w in words)
    return who if titled else None


def own_labels(npc_name: str) -> set[str]:
    """Labels an NPC may put before its own line: its name, the name without an article, and the last word."""
    words = npc_name.split()
    out = {npc_name, words[-1]}
    if len(words) > 1 and words[0].lower() in ARTICLES:
        out.add(" ".join(words[1:]))
    return out


def check_npc_line(line: str, *, npc_name: str, known_names: set[str], hidden_secrets: list[tuple[str, str]],
                   items_granted: list[str], player_name: str = "", allowed_claims: frozenset | set = frozenset()) -> OutputCheck:
    """`allowed_claims` names the world changes the engine made this turn ("door", "seal", "ending"; v3) and the doors and
    seals that are open or lit in the state ("heart_open", "seal_truth", ...; workflow.allowed_claims), so a line may state
    them; any other claim of opening a door, lighting a seal or ending the curse is a false claim."""
    problems: list[str] = []
    if len(line.split()) > 90:
        problems.append("too_long")
    if META_LEAK.search(line):
        problems.append("meta_leak")
    # Speaker identity: the NPC must not speak as someone else ("Tomas: ...", "Narrator: ...").
    player_names = names_with_player(set(), player_name)
    label = _speaker_label(line, known_names, player_names)
    if label is not None and label not in own_labels(npc_name):
        problems.append("wrong_speaker")
    unknown = unknown_entities(line, known_names, player_names)
    if unknown:
        problems.append("unknown_entity")
    leaked = [doc for doc, pattern in hidden_secrets if re.search(pattern, line, re.I)]
    if leaked:
        problems.append("secret_leak")
    masked = mask_player_name(line, player_names)
    for match in GIVE_CLAIM.finditer(masked):
        if _NEGATED_BEFORE.search(masked[:match.start()]):
            continue
        word = next((w for w in ITEM_WORDS if re.search(rf"\b{w}\b", match.group(0), re.I)), None)
        if word and not any(item in items_granted for item in ITEM_WORDS[word]):
            problems.append("false_claim")
            break
    if "false_claim" not in problems and state_claims(masked, allowed_claims):
        problems.append("false_claim")
    return OutputCheck(not problems, problems, unknown, leaked)
