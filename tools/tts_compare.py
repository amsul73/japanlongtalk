"""Read the test-short script aloud with one TTS engine and join it into a single dialogue file.
Usage: python3 tools/tts_compare.py openai|openai_a|openai_b|openai_c|edge|voicevox|azure [episodes/<ep>] [역할=캐릭터/스타일 ...]
       e.g. python tools/tts_compare.py azure episodes/ep02_pointcard     (episode folder defaults to episodes/test01_bento)
       python3 tools/tts_compare.py azure_list / azure_audition   # needs AZURE_SPEECH_KEY + AZURE_SPEECH_REGION
       python3 tools/tts_compare.py azure_variants   # extra takes of lines listed in AZ_VARIANTS -> voice/azure_variants/
       python3 tools/tts_compare.py voicevox_list   # installed VOICEVOX voices
       python3 tools/tts_compare.py audition        # sample every candidate voice into voice/audition/
       python3 tools/tts_compare.py audition_join   # join existing samples into all_<role>.mp3 + time list
       python3 tools/tts_compare.py audition_pick   # join only the shortlist (VV_PICKS) into pick_<role>.mp3
Output: episodes/test01_bento/voice/<engine>/NN_<speaker>.wav and dialogue_<engine>.mp3"""
import json, re, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EP = ROOT / 'episodes/test01_bento'
GAP, PAUSE = 0.5, 1.0    # seconds between lines / for [쉼: 1초]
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
    'edge': {    # Microsoft Edge read-aloud voices, same as the japaneseword-shorts channel (Nanami / Keita, rate +0%).
                 # Only Keita and Nanami exist for ja-JP, so the clerk is Nanami pitched up and a bit faster.
        '준': ('ja-JP-KeitaNeural', '+0%', '+0Hz'),
        '미사키': ('ja-JP-NanamiNeural', '+0%', '+0Hz'),
        '점원': ('ja-JP-NanamiNeural', '+6%', '+15Hz'),
    },
    'azure': {   # Azure AI Speech (official API). (voice, speaking style or None)
        '준': ('ja-JP-KeitaNeural', None),          # set A picked 2026-12-10
        '미사키': ('ja-JP-NanamiNeural', None),     # default style, used from test01 on (2026-12-13)
        '점원': ('ja-JP-MayuNeural', None),
    },
    'voicevox': {  # speaker names / styles, resolved to ids from the engine
        '준': ('剣崎雌雄', 'ノーマル'),               # picked from the audition (ids 21 / 31)
        '미사키': ('No.7', '読み聞かせ'),
        '점원': ('雨晴はう', 'ノーマル'),
    },
}

def parse_script():
    items = []
    for line in (EP / 'script.txt').read_text(encoding='utf-8').splitlines():
        if m := re.match(r'^(\S+?)\((.*?)\):\s*(.+)$', line):
            items.append(('line', m[1], m[2], m[3]))
        elif m := re.match(r'^\[쉼:\s*([\d.]*)', line):
            items.append(('pause', float(m[1] or PAUSE)))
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
    for word, reading in TTS_READINGS.items():   # Edge takes no SSML, so swap in the reading (subtitles keep kanji)
        text = text.replace(word, reading)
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
    text = text.replace('…', '')            # 「え…？」 was read as a flat 「ええ。」
    q = json.loads(urllib.request.urlopen(urllib.request.Request(
        f'{VV_HOST}/audio_query?speaker={sid}&text={urllib.parse.quote(text)}', method='POST')).read())
    if text.rstrip().endswith(('？', '?')) and q.get('accent_phrases'):
        ap = q['accent_phrases'][-1]
        ap['is_interrogative'] = True                       # rising question intonation
        voiced = [m for m in ap.get('moras', []) if m.get('pitch', 0) > 0]
        if len(ap.get('moras', [])) <= 2 and voiced:         # 1-mora 「え？」 stayed flat: lift it by hand
            voiced[-1]['pitch'] += 0.35
    q = json.dumps(q).encode()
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

def join_files(files, out, labels, gap=1.0):
    """Concatenate wavs with a gap; write out (mp3) and out.txt time list; return the list lines."""
    args, filters, lines, t = [], [], [], 0.0
    for i, (f, label) in enumerate(zip(files, labels)):
        dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                    '-of', 'csv=p=0', str(f)], capture_output=True, text=True).stdout)
        lines.append(f'{int(t // 60):02d}:{t % 60:04.1f}  {label}')
        t += dur + gap
        args += ['-i', str(f)]
        filters.append(f'[{i}:a]aresample=24000,aformat=channel_layouts=mono,apad=pad_dur={gap}[a{i}]')
    filt = ';'.join(filters) + ';' + ''.join(f'[a{i}]' for i in range(len(files))) + f'concat=n={len(files)}:v=0:a=1[out]'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', *args, '-filter_complex', filt,
                    '-map', '[out]', '-b:a', '128k', str(out)], check=True)
    out.with_suffix('.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f'\n[{out.name}]  (시간  목소리)')
    print('\n'.join(lines))
    return lines

# ---------- Azure AI Speech ----------
# TTS-only readings (subtitles keep the original text). Edge/Azure Nanami read 温めますか as ぬくめますか.
TTS_READINGS = {'温めますか': 'あたためますか', '温かい': 'あたたかい'}

def az_conf():
    import os
    key, region = os.environ.get('AZURE_SPEECH_KEY'), os.environ.get('AZURE_SPEECH_REGION')
    if not key or not region:
        raise SystemExit('AZURE_SPEECH_KEY / AZURE_SPEECH_REGION 환경 변수가 없어요. 안내대로 setx 로 등록한 뒤 명령 프롬프트를 새로 여세요.')
    base = os.environ.get('AZURE_TTS_ENDPOINT', f'https://{region}.tts.speech.microsoft.com')
    return key, base

def az_voice(name):
    return name if name.startswith('ja-JP-') else f'ja-JP-{name}Neural'

# Lines that need acting beyond plain text: script text -> takes (label, SSML body). The first take is used by
# `azure`; `azure_variants` renders all of them to choose from. contour = (position, pitch change) points.
AZ_VARIANTS = {
    'ポ、ポイント…？': [   # ep02: Jun is lost; same rising contour as the えっ？ take B
        ('rising', 'ポ、<prosody rate="-10%" contour="(0%,+0%) (100%,+50%)">ポイント…？</prosody>'),
    ],
    'おめし…？': [         # ep03
        ('rising', '<prosody rate="-10%" contour="(0%,+0%) (100%,+50%)">おめし…？</prosody>'),
    ],
    'えっ？': [
        ('B_ett',      '<prosody contour="(0%,+0%) (100%,+50%)">えっ？</prosody>'),   # chosen 2026-12-13
        ('A_rising',   '<prosody rate="-10%" contour="(0%,-5%) (60%,+10%) (100%,+60%)">え？</prosody>'),
        ('C_stammer',  'え<break time="250ms"/><prosody contour="(0%,+5%) (100%,+55%)">えっ？</prosody>'),
        ('D_long',     '<prosody rate="-20%" contour="(0%,-10%) (40%,-10%) (100%,+70%)">ええ？</prosody>'),
        ('E_e_ett',    '<prosody pitch="+8%" contour="(0%,+0%) (100%,+45%)">え、えっ？</prosody>'),
    ],
}

def az_synth(voice, style, text, out, raw_body=None):
    from xml.sax.saxutils import escape
    key, base = az_conf()
    body = raw_body if raw_body is not None else escape(text)
    for word, reading in TTS_READINGS.items():
        body = body.replace(escape(word), f'<sub alias="{reading}">{escape(word)}</sub>')
    if style:
        body = f'<mstts:express-as style="{style}">{body}</mstts:express-as>'
    ssml = ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
            'xmlns:mstts="https://www.w3.org/2001/mstts" xml:lang="ja-JP">'
            f'<voice name="{az_voice(voice)}">{body}</voice></speak>')
    req = urllib.request.Request(f'{base}/cognitiveservices/v1', ssml.encode('utf-8'), {
        'Ocp-Apim-Subscription-Key': key, 'Content-Type': 'application/ssml+xml',
        'X-Microsoft-OutputFormat': 'riff-24khz-16bit-mono-pcm', 'User-Agent': 'tts-compare'})
    out.write_bytes(urllib.request.urlopen(req, timeout=60).read())

def say_azure(speaker, tag, text, out):
    voice, style = CAST['azure'][speaker]
    take = AZ_VARIANTS.get(text, [(None, None)])[0][1]
    az_synth(voice, style, text, out, raw_body=take)

def azure_variants():
    """Render every take in AZ_VARIANTS for the speaker who says that line; joined into one file to compare."""
    d = EP / 'voice' / 'azure_variants'
    d.mkdir(parents=True, exist_ok=True)
    n = 0
    for it in parse_script():
        if it[0] != 'line':
            continue
        n += 1
        _, speaker, tag, text = it
        if text not in AZ_VARIANTS:
            continue
        voice, style = CAST['azure'][speaker]
        files, labels = [], []
        for label, body in AZ_VARIANTS[text]:
            f = d / f'{n:02d}_{speaker}_{label}.wav'
            az_synth(voice, style, text, f, raw_body=body)
            files.append(f); labels.append(label)
            print(f'{n:02d} {speaker} {label}')
        join_files(files, d / f'{n:02d}_takes.mp3', labels, gap=1.2)

def az_voices():
    key, base = az_conf()
    req = urllib.request.Request(f'{base}/cognitiveservices/voices/list', headers={'Ocp-Apim-Subscription-Key': key})
    return [v for v in json.load(urllib.request.urlopen(req, timeout=60)) if v.get('Locale') == 'ja-JP']

def az_is_hd(v):
    # Dragon HD voices (e.g. ja-JP-Nanami:DragonHDLatestNeural) are NOT covered by the F0 free allowance.
    return ':' in v['ShortName'] or 'HD' in v['ShortName']

def az_entries():
    """Numbered (role, voice, style, label, info) in the same order as the first audition run."""
    out, n = [], {'준': 0, '미사키': 0}
    for v in az_voices():
        role = '준' if v.get('Gender') == 'Male' else '미사키'
        tag = v.get('VoiceTag', {})
        info = ', '.join(tag.get('VoicePersonalities', []) + tag.get('TailoredScenarios', []))
        for style in [None] + v.get('StyleList', []):
            n[role] += 1
            label = v['ShortName'].removeprefix('ja-JP-') + (f'/{style}' if style else '')
            out.append((role, n[role], v, style, label, info))
    return out

def azure_list():
    for role, num, v, style, label, info in az_entries():
        hd = '  [HD: 무료 한도 제외, 과금 가능]' if az_is_hd(v) else ''
        print(f"{role} {num:02d}  {label}  - {info or '공식 설명 없음'}{hd}")

def azure_audition():
    """Every non-HD ja-JP Azure voice (and its styles) reads the role's sample; joined per role."""
    d = EP / 'voice' / 'audition_azure'
    d.mkdir(parents=True, exist_ok=True)
    made = {'준': [], '미사키': []}
    for role, num, v, style, label, info in az_entries():
        if az_is_hd(v):
            print(f'  skip {label} (HD, 무료 한도 제외)'); continue
        safe = re.sub(r'[\\/:*?"<>|]', '_', label)   # ':' would make a hidden NTFS stream on Windows
        f = d / f"{role}_{num:02d}_{safe}.wav"
        try:
            az_synth(v['ShortName'], style, AUDITION_TEXT[role], f)
        except Exception as e:  # some voices/styles may not be available in every region
            print(f'  skip {label}: {e}'); continue
        made[role].append((f, f'{num:02d} {label}  - {info}' if info else f'{num:02d} {label}'))
        print(f'{role} {num:02d}: {label}')
    for role, items in made.items():
        if items:
            join_files([f for f, _ in items], d / f'all_{role}.mp3', [l for _, l in items])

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
        prefix = 'pick' if picks else 'all'
        join_files(files, d / f'{prefix}_{role}.mp3', [f.stem[len(role) + 1:] for f in files], gap)

def main(engine):
    import urllib.parse  # noqa: F401  (used by voicevox)
    if engine.startswith('openai'):
        say = lambda *a: say_openai(*a, cast=engine)
    else:
        say = {'edge': say_edge, 'voicevox': say_voicevox, 'azure': say_azure}[engine]
    d = EP / 'voice' / engine
    d.mkdir(parents=True, exist_ok=True)
    parts, n = [], 0
    for it in parse_script():
        if it[0] == 'pause':
            parts.append(('sil', it[1])); continue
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
    #   python tools/tts_compare.py azure 준=Naoki 미사키=Mayu 점원=Nanami/customerservice
    cmd = sys.argv[1]
    for arg in sys.argv[2:]:
        if arg.startswith('episodes'):          # episode folder
            EP = ROOT / arg.rstrip('/\\')
            if not (EP / 'script.txt').exists():
                raise SystemExit(f'script.txt 가 없어요: {EP}')
            continue
        role, voice = arg.split('=', 1)
        name, _, style = voice.partition('/')
        if cmd == 'azure':
            CAST['azure'][role] = (name, style or None)
        else:
            CAST['voicevox'][role] = (name, style or 'ノーマル')
    if cmd == 'voicevox_list':
        voicevox_list()
    elif cmd == 'audition':
        voicevox_audition()
    elif cmd == 'audition_join':
        audition_join()
    elif cmd == 'azure_list':
        azure_list()
    elif cmd == 'azure_audition':
        azure_audition()
    elif cmd == 'azure_variants':
        azure_variants()
    elif cmd == 'audition_pick':
        audition_join(picks=VV_PICKS)
    else:
        main(cmd)
