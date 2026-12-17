"""Reading check for a sentence longform: transcribe every Japanese TTS clip with local Whisper
and list the lines whose transcript differs from the text (and its hiragana reading).
Usage: python tools/asr_check_ci.py longform/<ep>/sentences.json  -> longform/<ep>/asr_report.txt"""
import json, re, subprocess, sys
import numpy as np
from pathlib import Path
from faster_whisper import WhisperModel
sys.path.insert(0, str(Path(__file__).parent))
from longform_lines import say, key, VOICE_JA, VOICE_JA2, RATE_JA2

path = Path(sys.argv[1]); d = json.loads(path.read_text())
model = WhisperModel("medium", device="cpu", compute_type="int8")
def pcm(p):  # decode with ffmpeg (avoids PyAV version issues)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
norm = lambda x: re.sub(r"[\s、。！？!?,.・…ー～「」]", "", x)
out, bad, n = [], 0, 0
for ch in d["chapters"]:
    for s in ch["sentences"]:
        for v, r in [(VOICE_JA, "+0%"), (VOICE_JA2, RATE_JA2)]:
            mp3 = path.parent / "tts" / f"{key(say(s), v, r)}.mp3"
            segs, _ = model.transcribe(pcm(mp3), language="ja", beam_size=5, vad_filter=False)
            t = "".join(x.text for x in segs).strip(); n += 1
            if norm(t) not in (norm(s["ja"]), norm(s["reading"])):
                bad += 1; out.append(f"{v[6:12]} | {s['ja']} | {s['reading']} | ASR: {t}")
out.append(f"diffs {bad} of {n}")
(path.parent / "asr_report.txt").write_text("\n".join(out) + "\n")
print("\n".join(out))
