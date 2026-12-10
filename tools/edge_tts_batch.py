"""Generate Edge TTS mp3 for every line of a sentence-series longform (run where Edge is reachable, e.g. GitHub Actions).
Usage: python tools/edge_tts_batch.py longform/sample01/sentences.json  -> longform/sample01/tts/<key>.mp3"""
import asyncio, sys
from pathlib import Path
import edge_tts
sys.path.insert(0, str(Path(__file__).parent))
from longform_lines import all_lines, key, load


async def main(path):
    out = Path(path).parent / "tts"
    out.mkdir(exist_ok=True)
    for text, voice, rate in all_lines(load(path)):
        f = out / f"{key(text, voice, rate)}.mp3"
        if f.exists():
            continue
        for attempt in range(4):
            try:
                await edge_tts.Communicate(text, voice, rate=rate).save(str(f))
                print("ok", voice, rate, text)
                break
            except Exception as e:
                print("retry", attempt, e)
                await asyncio.sleep(3 * (attempt + 1))
        else:
            raise SystemExit(f"failed: {text}")

asyncio.run(main(sys.argv[1]))
