"""Every spoken line of a sentence-series longform: (text, voice, rate). Shared by TTS and renderer."""
import hashlib, json

VOICE_KO = "ko-KR-SunHiNeural"
VOICE_JA = "ja-JP-NanamiNeural"
VOICE_JA2 = "ja-JP-KeitaNeural"
RATE_JA2 = "-15%"


def say(s):
    return s.get("say") or s["ja"]


def all_lines(data):
    out = [(data["intro_ko"], VOICE_KO, "+0%")]
    for r in data["rounds"]:
        out.append((r["say_ko"], VOICE_KO, "+0%"))
    for ch in data["chapters"]:
        out.append((ch["name_ko"], VOICE_KO, "+0%"))
        for s in ch["sentences"]:
            out += [(s["ko"], VOICE_KO, "+0%"), (say(s), VOICE_JA, "+0%"), (say(s), VOICE_JA2, RATE_JA2)]
    seen, uniq = set(), []
    for x in out:
        if x not in seen:
            seen.add(x); uniq.append(x)
    return uniq


def key(text, voice, rate):
    return hashlib.md5(f"{voice}|{rate}|{text}".encode()).hexdigest()[:12]


def load(path):
    return json.load(open(path, encoding="utf-8"))
