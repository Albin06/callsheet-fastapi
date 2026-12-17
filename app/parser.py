"""Rule-based parser for pasted scene/cast lists, with optional Claude upgrade."""
import json
import os
import re

import httpx

from .models import Cast, Scene

TIME_RE = re.compile(r"\b(?:(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)|(\d{1,2})[:.](\d{2}))\b", re.I)
SCENE_PREFIXED = re.compile(r"^\s*(?:scene|sc\.?|#)\s*(\d{1,3}[A-Za-z]?)\b[\s.:)\-–—]*(.*)$", re.I)
SCENE_BARE = re.compile(r"^\s*(\d{1,3}[A-Za-z]?)\s*[.)\-–—]\s+(.*)$")
SCENES_HDR = re.compile(r"^\s*(scenes?|schedule|shooting schedule)\s*:?\s*$", re.I)
CAST_HDR = re.compile(r"^\s*(cast|actors?|talent)\s*:?\s*$", re.I)
SEPS = " -–—:,|@"


def _to_hhmm(m: re.Match) -> str | None:
    h = int(m.group(1) or m.group(4))
    mi = int(m.group(2) or m.group(5) or 0)
    ap = (m.group(3) or "").lower()
    if ap:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if ap == "pm" else 0)
    if h > 23 or mi > 59:
        return None
    return f"{h:02d}:{mi:02d}"


def _extract_time(text: str) -> tuple[str, str | None]:
    m = TIME_RE.search(text)
    if not m:
        return text.strip(SEPS), None
    t = _to_hhmm(m)
    if t is None:
        return text.strip(SEPS), None
    return (text[: m.start()] + " " + text[m.end():]).strip(SEPS), t


def _split_cast(text: str) -> tuple[str, str]:
    text = re.sub(r"\s*(?:@|\bat\b|\bcall\b)\s*$", "", text.strip(SEPS), flags=re.I).strip(SEPS)
    if m := re.match(r"^(.+?)\s+as\s+(.+)$", text, re.I):
        return m[1].strip(), m[2].strip()
    if m := re.match(r"^(.+?)\s*\((.+)\)$", text):
        return m[1].strip(), m[2].strip()
    parts = [p.strip() for p in re.split(r"\s+[-–—|]\s+|\s*\|\s*|\s*,\s*", text) if p.strip()]
    if not parts:
        return "", ""
    return parts[0], parts[1] if len(parts) > 1 else ""


def parse_rules(text: str, default_time: str = "07:00") -> dict:
    scenes, cast, mode = [], [], None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if SCENES_HDR.match(line):
            mode = "scenes"
            continue
        if CAST_HDR.match(line):
            mode = "cast"
            continue

        sm = None if mode == "cast" else (SCENE_PREFIXED.match(line) or SCENE_BARE.match(line))
        if sm:
            desc, t = _extract_time(sm.group(2))
            scenes.append(Scene(number=sm.group(1).upper(), description=desc[:300], time=t or default_time))
            continue
        if mode == "scenes":
            continue

        rest, t = _extract_time(line)
        if mode is None and t is None:
            continue
        name, character = _split_cast(rest)
        if name:
            cast.append(Cast(name=name[:300], character=character[:300], call_time=t or default_time))
    return {"scenes": [s.model_dump() for s in scenes], "cast": [c.model_dump() for c in cast]}


async def parse_with_ai(text: str, default_time: str) -> dict | None:
    """Uses Claude when ANTHROPIC_API_KEY is set. Returns None on any failure."""
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return None
    prompt = (
        "Extract a film call sheet from the text below. Reply with JSON only, no prose or code fences, shaped as "
        '{"scenes":[{"number":"12","description":"...","time":"HH:MM"}],'
        '"cast":[{"name":"...","character":"...","call_time":"HH:MM"}]}. '
        f'Use 24-hour HH:MM times. If a time is missing use "{default_time}".\n\n{text}'
    )
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                json={
                    "model": os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5"),
                    "max_tokens": 2000,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
        r.raise_for_status()
        raw = r.json()["content"][0]["text"].strip()
        raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
        data = json.loads(raw)
        scenes = [Scene(**s) for s in data.get("scenes", [])]
        cast = [Cast(**c) for c in data.get("cast", [])]
        return {"scenes": [s.model_dump() for s in scenes], "cast": [c.model_dump() for c in cast]}
    except Exception:
        return None
