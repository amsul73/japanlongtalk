"""Read the test-short script aloud with one TTS engine and join it into a single dialogue file.
Usage: python3 tools/tts_compare.py openai|openai_a|openai_b|openai_c|edge|voicevox
Output: episodes/test01_bento/voice/<engine>/NN_<speaker>.wav and dialogue_<engine>.mp3"""
import json, re, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EP = ROOT / 'episodes/test01_bento'
GAP, PAUSE = 0.25, 1.0   # seconds between lines / for [쉼: 1초]
OPENAI_SPEED = 1.15      # slightly faster than default

# Voice cast per engine (speaker ids from the script)
CAST = {
    'openai': {  # gpt-4o-mini-tts voices + speaking instructions
        '준': ('ash', "A friendly young man in his early 20s speaking simple, natural standard Japanese, slightly shy, clear and unhurried."),
        '미사키': ('coral', "A cheerful, warm Japanese woman in her 20s speaking natural Tokyo Japanese to a close friend."),
        '점원': ('sage', "A polite young Japanese convenience-store clerk using a bright, clear customer-service tone."),
    },
    'openai_a': {  # newest voices
        '준': ('cedar', "A friendly young man in his early 20s speaking simple, natural standard Japanese, relaxed and clear."),
        '미사키': ('marin', "A cheerful, warm Japanese woman in her 20s speaking natural Tokyo Japanese to a close friend."),
        '점원': ('shimmer', "A polite young Japanese convenience-store clerk using a bright, clear customer-service tone."),
    },
    'openai_c': {  # CHOSEN 2026-12-08: matched to the character sheets: calm, gentle pair + sage clerk
        '준': ('cedar', "A gentle, kind young man in his early 20s with a soft smile. Calm, warm, slightly soft-spoken; simple natural standard Japanese, relaxed and clear."),
        '미사키': ('marin', "A calm, gentle and kind Japanese woman in her mid 20s, soft and warm like a caring friend. Natural Tokyo Japanese, not over-excited."),
        '점원': ('sage', "A polite young Japanese convenience-store clerk using a bright, clear customer-service tone."),
    },
    'openai_b': {
        '준': ('echo', "A friendly young man in his early 20s speaking simple, natural standard Japanese, relaxed and clear."),
        '미사키': ('nova', "A cheerful, warm Japanese woman in her 20s speaking natural Tokyo Japanese to a close friend."),
        '점원': ('sage', "A polite young Japanese convenience-store clerk using a bright, clear customer-service tone."),
    },
    'edge': {    # Microsoft Edge read-aloud voices (same as the existing shorts channel).
                 # Only Keita and Nanami exist for ja-JP, so the clerk is Nanami pitched up and a bit faster.
        '준': ('ja-JP-KeitaNeural', '+0%', '+0Hz'),
        '미사키': ('ja-JP-NanamiNeural', '+0%', '+0Hz'),
        '점원': ('ja-JP-NanamiNeural', '+6%', '+15Hz'),
    },
    'voicevox': {  # speaker names / styles, resolved to ids from the engine
        '준': ('玄野武宏', 'ノーマル'),
        '미사키': ('冥鳴ひまり', 'ノーマル'),
        '점원': ('雨晴はう', 'ノーマル'),
    },
}

def parse_script():
    items = []
    for line in (EP / 'script.txt').read_text(encoding='utf-8').splitlines():
        if m := re.match(r'^(\S+?)\((.*?)\):\s*(.+)$', line):
            items.append(('line', m[1], m[2], m[3]))
        elif re.match(r'^\[쉼:', line):
            items.append(('pause',))
    return items

def say_openai(speaker, tag, text, out, cast='openai'):
    voice, instr = CAST[cast][speaker]
    if tag == '속삭임':
        instr += " Whisper this line softly, close to the listener's ear."
    instr += " Speak only Japanese with native pronunciation and natural pitch accent."
    payload = {'model': 'gpt-4o-mini-tts', 'voice': voice, 'input': text,
               'instructions': instr, 'response_format': 'wav'}
    if cast != 'openai':   # the first 'openai' sample was made at default speed
        payload['speed'] = OPENAI_SPEED
    body = json.dumps(payload).encode()
    req = urllib.request.Request('https://api.openai.com/v1/audio/speech', body,
                                 {'Content-Type': 'application/json'})
    out.write_bytes(urllib.request.urlopen(req, timeout=120).read())

def say_edge(speaker, tag, text, out):
    import asyncio, edge_tts
    voice, rate, pitch = CAST['edge'][speaker]
    mp3 = out.with_suffix('.mp3')
    asyncio.run(edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(str(mp3)))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(mp3), str(out)], check=True)
    mp3.unlink()

_vv_ids = {}
def say_voicevox(speaker, tag, text, out, host='http://127.0.0.1:50021'):
    if not _vv_ids:
        for s in json.load(urllib.request.urlopen(f'{host}/speakers')):
            for st in s['styles']:
                _vv_ids[(s['name'], st['name'])] = st['id']
    sid = _vv_ids[CAST['voicevox'][speaker]]
    q = urllib.request.urlopen(urllib.request.Request(
        f'{host}/audio_query?speaker={sid}&text={urllib.parse.quote(text)}', method='POST')).read()
    req = urllib.request.Request(f'{host}/synthesis?speaker={sid}', q, {'Content-Type': 'application/json'})
    out.write_bytes(urllib.request.urlopen(req).read())

def main(engine):
    import urllib.parse  # noqa: F401  (used by voicevox)
    if engine.startswith('openai'):
        say = lambda *a: say_openai(*a, cast=engine)
    else:
        say = {'edge': say_edge, 'voicevox': say_voicevox}[engine]
    d = EP / 'voice' / engine
    d.mkdir(parents=True, exist_ok=True)
    parts, n = [], 0
    for it in parse_script():
        if it[0] == 'pause':
            parts.append(('sil', PAUSE)); continue
        _, speaker, tag, text = it
        n += 1
        f = d / f'{n:02d}_{speaker}.wav'
        say(speaker, tag, text, f)
        parts += [('wav', f), ('sil', GAP)]
        print(f'{n:02d} {speaker}: {text}')
    # join: normalise every piece to 24 kHz mono, then concat
    args, filters = [], []
    for i, (kind, v) in enumerate(parts):
        if kind == 'wav':
            args += ['-i', str(v)]
        else:
            args += ['-f', 'lavfi', '-t', str(v), '-i', 'anullsrc=r=24000:cl=mono']
        filters.append(f'[{i}:a]aresample=24000,aformat=channel_layouts=mono[a{i}]')
    filt = ';'.join(filters) + ';' + ''.join(f'[a{i}]' for i in range(len(parts))) + f'concat=n={len(parts)}:v=0:a=1[out]'
    out = EP / 'voice' / f'dialogue_{engine}.mp3'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', *args, '-filter_complex', filt,
                    '-map', '[out]', '-b:a', '128k', str(out)], check=True)
    dur = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(out)],
                         capture_output=True, text=True).stdout.strip()
    print(f'-> {out.relative_to(ROOT)} ({float(dur):.1f}s)')

if __name__ == '__main__':
    import urllib.parse
    main(sys.argv[1])
