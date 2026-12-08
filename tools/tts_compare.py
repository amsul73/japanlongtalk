"""Read the test-short script aloud with one TTS engine and join it into a single dialogue file.
Usage: python3 tools/tts_compare.py openai|openai_a|openai_b|openai_c|edge|voicevox [역할=캐릭터/스타일 ...]
       python3 tools/tts_compare.py voicevox_list   # installed VOICEVOX voices
       python3 tools/tts_compare.py audition        # sample every candidate voice into voice/audition/
       python3 tools/tts_compare.py audition_join   # join existing samples into all_<role>.mp3 + time list
       python3 tools/tts_compare.py audition_pick   # join only the shortlist (VV_PICKS) into pick_<role>.mp3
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

VV_HOST = 'http://127.0.0.1:50021'
WHISPER_STYLES = ('ささやき', 'ヒソヒソ', '囁き')
_vv_styles = {}   # speaker name -> {style name: id}

def vv_styles():
    if not _vv_styles:
        for s in json.load(urllib.request.urlopen(f'{VV_HOST}/speakers')):
            _vv_styles[s['name']] = {st['name']: st['id'] for st in s['styles']}
    return _vv_styles

def vv_find(name):
    """Exact speaker name, else the first installed speaker whose name contains it."""
    styles = vv_styles()
    if name in styles:
        return name
    return next((n for n in styles if name in n), None)

def vv_id(name, style=None, whisper=False):
    real = vv_find(name)
    if real is None:
        raise SystemExit(f'VOICEVOX speaker not found: {name}  (see: python tools/tts_compare.py voicevox_list)')
    st = vv_styles()[real]
    if whisper:
        for w in WHISPER_STYLES:
            if w in st:
                return st[w]
    if style in st:
        return st[style]
    return st.get('ノーマル', st.get('ふつう', next(iter(st.values()))))

def vv_synth(sid, text, out):
    q = urllib.request.urlopen(urllib.request.Request(
        f'{VV_HOST}/audio_query?speaker={sid}&text={urllib.parse.quote(text)}', method='POST')).read()
    req = urllib.request.Request(f'{VV_HOST}/synthesis?speaker={sid}', q, {'Content-Type': 'application/json'})
    out.write_bytes(urllib.request.urlopen(req).read())

def say_voicevox(speaker, tag, text, out):
    name, style = CAST['voicevox'][speaker]
    if name.isdigit():          # style id picked from the audition file name
        sid = int(name)
        if tag == '속삭임':      # use the same speaker's whisper style if it has one
            for real, st in vv_styles().items():
                if sid in st.values():
                    sid = vv_id(real, None, whisper=True); break
    else:
        sid = vv_id(name, style, whisper=(tag == '속삭임'))
    vv_synth(sid, text, out)

# Candidate voices for the audition (names that are not installed are skipped).
VV_CANDIDATES = {
    '준': ['剣崎雌雄', '雀松朱司', '白上虎太郎', '青山龍星', '栗田まろん', '黒沢冴白', '離途', '麒ヶ島宗麟', '玄野武宏'],
    '미사키': ['No.7', '九州そら', 'WhiteCUL', '琴詠ニア', '小夜', '春日部つむぎ', '四国めたん', '後鬼', '中部つるぎ', '東北ずん子', '冥鳴ひまり'],
}
AUDITION_TEXT = {
    '준': 'あ！はい、お願いします！　うん！温かい！',
    '미사키': 'お腹すいたね。　ジュン、できたね！',
}

def voicevox_list():
    for name, st in vv_styles().items():
        print(f'{name}: ' + ', '.join(f'{k}({v})' for k, v in st.items()))

def voicevox_audition():
    d = EP / 'voice' / 'audition'
    d.mkdir(parents=True, exist_ok=True)
    for role, names in VV_CANDIDATES.items():
        for name in names:
            real = vv_find(name)
            if real is None:
                print(f'  skip (not installed): {name}'); continue
            for style, sid in vv_styles()[real].items():
                if style in WHISPER_STYLES:
                    continue
                f = d / f'{role}_{sid}_{real}_{style}.wav'.replace('/', '_')
                vv_synth(sid, AUDITION_TEXT[role], f)
                print(f'{role}: {real} / {style}')
    print(f'-> {d}')
    audition_join()

# Shortlist matched to the character sheets: not childlike, not too mature. (speaker, style)
VV_PICKS = {
    '준': [('剣崎雌雄', 'ノーマル'), ('雀松朱司', 'ノーマル'), ('栗田まろん', 'ノーマル'),
           ('離途', 'ノーマル'), ('黒沢冴白', 'ノーマル')],
    '미사키': [('No.7', 'ノーマル'), ('No.7', '読み聞かせ'), ('九州そら', 'ノーマル'), ('WhiteCUL', 'ノーマル'),
             ('琴詠ニア', 'ノーマル'), ('東北ずん子', 'ノーマル'), ('後鬼', '人間ver.')],
}

def audition_join(gap=1.0, picks=None):
    """Join the audition samples per role into one file, with a time list to know who is who."""
    d = EP / 'voice' / 'audition'
    for role in VV_CANDIDATES:
        files = sorted(d.glob(f'{role}_*.wav'), key=lambda f: int(f.name.split('_')[1]))
        if picks:
            want = [f"{n}_{st}".replace('/', '_') for n, st in picks[role]]
            files = [f for f in files if any(f.stem.split('_', 2)[2] == w or
                                             (f.stem.split('_', 2)[2].startswith(w.split('_')[0]) and f.stem.endswith('_' + w.rsplit('_', 1)[1]))
                                             for w in want)]
        if not files:
            continue
        args, filters, lines, t = [], [], [], 0.0
        for i, f in enumerate(files):
            dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                        '-of', 'csv=p=0', str(f)], capture_output=True, text=True).stdout)
            lines.append(f'{int(t // 60):02d}:{t % 60:04.1f}  {f.stem[len(role) + 1:]}')
            t += dur + gap
            args += ['-i', str(f)]
            filters.append(f'[{i}:a]aresample=24000,aformat=channel_layouts=mono,apad=pad_dur={gap}[a{i}]')
        filt = ';'.join(filters) + ';' + ''.join(f'[a{i}]' for i in range(len(files))) + f'concat=n={len(files)}:v=0:a=1[out]'
        prefix = 'pick' if picks else 'all'
        out = d / f'{prefix}_{role}.mp3'
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', *args, '-filter_complex', filt,
                        '-map', '[out]', '-b:a', '128k', str(out)], check=True)
        (d / f'{prefix}_{role}.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
        print(f'\n[{out.name}]  (시간  번호_캐릭터_스타일)')
        print('\n'.join(lines))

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
    # VOICEVOX overrides by style id (number in the audition file name) or name:
    #   python tools/tts_compare.py voicevox 준=21 미사키=29        python tools/tts_compare.py voicevox 준=剣崎雌雄
    for arg in sys.argv[2:]:
        role, voice = arg.split('=', 1)
        name, _, style = voice.partition('/')
        CAST['voicevox'][role] = (name, style or 'ノーマル')
    cmd = sys.argv[1]
    if cmd == 'voicevox_list':
        voicevox_list()
    elif cmd == 'audition':
        voicevox_audition()
    elif cmd == 'audition_join':
        audition_join()
    elif cmd == 'audition_pick':
        audition_join(picks=VV_PICKS)
    else:
        main(cmd)
