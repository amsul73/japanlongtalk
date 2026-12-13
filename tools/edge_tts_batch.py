"""Generate Edge TTS mp3 for every line of a sentence-series longform (run where Edge is reachable, e.g. GitHub Actions).
Usage: python tools/edge_tts_batch.py longform/sample01/sentences.json  -> longform/sample01/tts/<key>.mp3"""
import asyncio, sys
from pathlib import Path
import edge_tts
sys.path.insert(0, str(Path(__file__).parent))
from longform_lines import all_lines, key, load

CONCURRENCY = 4


async def one(sem, text, voice, rate, f):
    async with sem:
        for attempt in range(5):
            try:
                await edge_tts.Communicate(text, voice, rate=rate).save(str(f))
                print("ok", voice, rate, text, flush=True)
                return
            except Exception as e:
                print("retry", attempt, e, flush=True)
                f.unlink(missing_ok=True)
                await asyncio.sleep(3 * (attempt + 1))
        raise SystemExit(f"failed: {text}")


async def main(path):
    out = Path(path).parent / "tts"
    out.mkdir(exist_ok=True)
    sem = asyncio.Semaphore(CONCURRENCY)
    jobs = [one(sem, t, v, r, out / f"{key(t, v, r)}.mp3") for t, v, r in all_lines(load(path))
            if not (out / f"{key(t, v, r)}.mp3").exists()]
    await asyncio.gather(*jobs)
    print(len(jobs), "generated")

asyncio.run(main(sys.argv[1]))
