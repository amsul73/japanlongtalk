"""Split a joined dialogue file (e.g. dialogue_azure.mp3 made on the PC) back into one trimmed clip per script line.
Usage: python3 tools/split_dialogue.py <dialogue.mp3> episodes/<ep> [voice_set]     (voice_set default: azure_split)
The script says how many lines there are (N); the N-1 longest silences are the gaps between lines
(Azure pads each clip with ~1 s, so gaps between lines are far longer than pauses inside a line).
Writes <ep>/voice/<voice_set>/NN_<speaker>.wav (48 kHz mono, leading/trailing silence trimmed)."""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from make_short import parse, TRIM

def silences(src):
    err = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(src), '-af', 'silencedetect=noise=-45dB:d=0.3', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r'silence_start: (-?[\d.]+)', err)]
    ends = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', err)]
    total = float(re.findall(r'Duration: (\d+):(\d+):([\d.]+)', err)[0][2]) + \
        60 * float(re.findall(r'Duration: (\d+):(\d+):([\d.]+)', err)[0][1])
    return list(zip(starts, ends)), total

def main():
    src, ep = Path(sys.argv[1]), ROOT / sys.argv[2]
    out = ep / 'voice' / (sys.argv[3] if len(sys.argv) > 3 else 'azure_split')
    lines = [ev for ev in parse(ep)[1] if ev[0] == 'line']
    sil, total = silences(src)
    inner = [s for s in sil if s[0] > 0.05 and s[1] < total - 0.05]          # not the file's own head/tail
    if len(inner) < len(lines) - 1:
        raise SystemExit(f'found {len(inner)} gaps but the script has {len(lines)} lines')
    gaps = sorted(sorted(inner, key=lambda s: s[1] - s[0], reverse=True)[:len(lines) - 1])
    shortest, longest_inside = min(b - a for a, b in gaps), max([b - a for a, b in inner if (a, b) not in gaps] or [0])
    print(f'gaps between lines: shortest {shortest:.2f}s; longest pause kept inside a line: {longest_inside:.2f}s')
    if longest_inside > shortest * 0.8:
        print('WARNING: those two are close: check the split by listening to a few clips')
    cuts = [0.0] + [(a + b) / 2 for a, b in gaps] + [total]
    out.mkdir(parents=True, exist_ok=True)
    for i, ev in enumerate(lines):
        f = out / f'{i + 1:02d}_{ev[1]}.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{cuts[i]:.3f}', '-to', f'{cuts[i + 1]:.3f}', '-i', str(src),
                        '-af', TRIM, '-ar', '48000', '-ac', '1', str(f)], check=True)
        d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(f)],
                                 capture_output=True, text=True).stdout)
        print(f'{f.name:16s} {d:5.2f}s  {ev[3]}')

if __name__ == '__main__':
    main()
