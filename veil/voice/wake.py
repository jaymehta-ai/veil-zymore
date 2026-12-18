"""Wake-word detection, fuzzy phonetic matching, and command extraction for Veil."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Common Whisper phonetic approximations for default/popular agent names.
_PHONETIC_ALIASES: dict[str, tuple[str, ...]] = {
    "veil": ("veil", "whale", "vail", "vale", "veal", "weil", "bail", "well"),
    "jarvis": ("jarvis", "jarvus", "jervis", "garvis", "charvis"),
    "friday": ("friday",),
}

_GREETING_PREFIX = r"(?:hey|hi|ok|okay|yo|hello|please|yo,)?[\s,]*"
_FILLER_AFTER = r"^[\s,.:;!?-]+"


@dataclass(frozen=True)
class WakeMatch:
    matched: bool
    wake_only: bool
    command: str


def normalize_wake_word(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\s-]", "", (name or "").strip()).lower()
    return cleaned or "veil"


def _candidate_forms(wake_word: str) -> list[str]:
    base = normalize_wake_word(wake_word)
    forms = [base]
    for alias in _PHONETIC_ALIASES.get(base, ()):
        if alias not in forms:
            forms.append(alias)
    return forms


def _edit_distance_at_most_one(a: str, b: str) -> bool:
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1 or min(la, lb) < 4:
        return False
    if la == lb:
        return sum(ca != cb for ca, cb in zip(a, b)) <= 1
    if la > lb:
        a, b = b, a
    i = j = diffs = 0
    while i < len(a) and j < len(b):
        if a[i] != b[j]:
            diffs += 1
            if diffs > 1:
                return False
            j += 1
        else:
            i += 1
            j += 1
    return True


def match_wake_word(transcript: str, wake_word: str = "Veil", enabled: bool = True) -> WakeMatch:
    """Check if transcript addresses the configured agent name / wake word and strip it.

    Returns ``WakeMatch(matched=True, wake_only=..., command=...)``.
    When ``enabled`` is False, all non-empty transcripts match as direct commands.
    """
    raw = (transcript or "").strip()
    if not raw:
        return WakeMatch(matched=False, wake_only=False, command="")
    if not enabled:
        return WakeMatch(matched=True, wake_only=False, command=raw)

    target = normalize_wake_word(wake_word)
    forms = _candidate_forms(target)
    escaped = "|".join(re.escape(f) for f in forms)

    # 1. Match at start of utterance (optionally preceded by hey/hi/ok/okay)
    m_start = re.match(
        rf"^\s*{_GREETING_PREFIX}\b({escaped})\b(.*)$",
        raw,
        flags=re.IGNORECASE,
    )
    if m_start:
        rest = re.sub(_FILLER_AFTER, "", m_start.group(2) or "").strip()
        return WakeMatch(matched=True, wake_only=(len(rest) == 0), command=rest)

    # 2. Fuzzy 1-edit match on the leading 1-2 words (for custom agent names Whisper slightly mangles)
    tokens = list(re.finditer(r"[A-Za-z0-9']+", raw))
    if tokens and " " not in target:
        first_idx = 0
        first_low = tokens[0].group(0).lower()
        if first_low in {"hey", "hi", "ok", "okay", "hello", "yo"} and len(tokens) > 1:
            first_idx = 1
        cand_tok = tokens[first_idx]
        if _edit_distance_at_most_one(cand_tok.group(0).lower(), target):
            rest = re.sub(_FILLER_AFTER, "", raw[cand_tok.end() :]).strip()
            return WakeMatch(matched=True, wake_only=(len(rest) == 0), command=rest)

    # 3. Also recognize trailing "... , Jarvis"
    m_end = re.match(
        rf"^(.+?)[\s,]+\b({escaped})\b[.!?]*\s*$",
        raw,
        flags=re.IGNORECASE,
    )
    if m_end:
        cmd = (m_end.group(1) or "").strip().rstrip(",")
        return WakeMatch(matched=True, wake_only=(len(cmd) == 0), command=cmd)

    return WakeMatch(matched=False, wake_only=False, command="")
