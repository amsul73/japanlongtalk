"""Build a vertical (1080x1920) situational-drama short from an episode folder.

Usage: python3 tools/make_short.py [episode_dir] [voice_set] [bgm]
  episode_dir : default episodes/test01_bento
  voice_set   : folder under <episode>/voice with NN_<speaker>.wav per line (default openai_c)
  bgm         : track name in bgm/ (e.g. B_lofi); overrides the script's [BGM: name] line, 'none' for no music

Needs: ffmpeg/ffprobe, node + playwright (tools/render_overlays.js) for the text overlays.
Output: <episode>/output/short.mp4 (+ timeline.json); optional 4th arg = output file name
        (e.g. short_tiktok.mp4 rendered with the channel's own BGM)
"""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
W, H, FPS = 1080, 1920, 30
PIC_Y, PIC_H = 600, 608                 # 16:9 picture band in the middle
LEAD, GAP, PAUSE, TAIL = 0.8, 0.5, 1.0, 1.6       # GAP between lines: 0.5 s (user, 2026-12-13)
CHIME_LEN = 1.0
SHOW_LOC = False                        # location tag (e.g. コンビニ・レジ) top-left of the picture; off since 2026-12-13
ZOOM = 0.07                             # Ken Burns zoom amount per cut
WHO = {'준': ('ジュン', '#4a8fd8'), '미사키': ('ミサキ', '#e07a8f'), '점원': ('店員', '#3fa66b')}
BGM_GAIN_DB = -22        # applied after bringing the track to -16 LUFS: ~24 LU under the dialogue (user, 2026-12-15)
BGM_REF_LUFS = -16       # downloaded tracks differ a lot (Audio Library: -19 to -11 LUFS), so measure and match first
TAG_NOTE = {'속삭임': 'ひそひそ'}

def run(cmd):
    subprocess.run(cmd, check=True)

def duration(f):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(f)],
                                capture_output=True, text=True, check=True).stdout)

TRIM = ('silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.03,areverse,'
        'silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.06,areverse')

def trimmed(wav, out):
    """Copy of a line clip without its leading/trailing silence (Azure/Edge add ~1s each side)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    run(['ffmpeg', '-v', 'error', '-y', '-i', str(wav), '-af', TRIM, '-ar', '48000', str(out)])
    return out

def parse(ep):
    """Script -> header + ordered events (scene, cut, chime, line, pause)."""
    lines = (ep / 'script.txt').read_text(encoding='utf-8').splitlines()
    head, events = {}, []
    for i, ln in enumerate(lines):
        if m := re.match(r'^제목:\s*(.+?)\s*\|\s*(.+)$', ln):
            head['jp'], head['kr'] = m[1], m[2]
        elif (m := re.match(r'^\[BGM:\s*(.+?)\]', ln)) and 'bgm' not in head:
            head['bgm'] = m[1].strip()
        elif m := re.match(r'^라벨:\s*(.+)$', ln):       # optional small chip above the title, e.g. 편의점 #1
            head['chip'] = m[1].strip()
        elif m := re.match(r'^##\s*장면\s*\d+\s*\|\s*(.+?)\s*\|\s*(.+)$', ln):
            events.append(('scene', m[1], m[2]))
        elif m := re.match(r'^\[컷:\s*(.+?)\]', ln):
            events.append(('cut', m[1]))
        elif re.match(r'^\[효과음:', ln):
            events.append(('chime',))
        elif m := re.match(r'^\[쉼:\s*([\d.]*)', ln):
            events.append(('pause', float(m[1] or PAUSE)))
        elif m := re.match(r'^(\S+?)\((.*?)\):\s*(.+)$', ln):
            kr = lines[i + 1][1:].strip() if i + 1 < len(lines) and lines[i + 1].startswith('=') else ''
            events.append(('line', m[1], m[2], m[3], kr))
    return head, events

def timeline(ep, events, voice):
    t, n = LEAD, 0
    cuts, scenes, subs, clips, chimes = [], [], [], [], []
    for ev in events:
        if ev[0] == 'scene':
            scenes.append({'start': 0.0 if not scenes else t, 'jp': ev[1], 'kr': ev[2]})
        elif ev[0] == 'cut':
            cuts.append({'start': 0.0 if not cuts else t, 'name': ev[1]})
        elif ev[0] == 'chime':
            chimes.append(t); t += CHIME_LEN
        elif ev[0] == 'pause':
            t += ev[1]
        elif ev[0] == 'line':
            n += 1
            _, who, tag, jp, kr = ev
            src = ep / 'voice' / voice / f'{n:02d}_{who}.wav'
            if not src.exists():
                raise SystemExit(f'missing voice clip: {src}')
            wav = trimmed(src, ep / 'output' / 'work' / 'clips' / f'{n:02d}.wav')
            d = duration(wav)
            clips.append({'start': t, 'wav': str(wav)})
            name, color = WHO.get(who, (who, '#888'))
            if tag in TAG_NOTE:
                name += f'・{TAG_NOTE[tag]}'
            subs.append({'id': f'{n:02d}', 'start': t, 'who': name, 'color': color, 'jp': jp, 'kr': kr})
            t += d + GAP
    total = t - GAP + TAIL
    for lst in (cuts, scenes, subs):           # each item lasts until the next one (or the end)
        for a, b in zip(lst, lst[1:] + [None]):
            a['end'] = b['start'] if b else total
    for sub in subs:                           # a line's subtitle never runs over into the next picture
        later = [c['start'] for c in cuts if c['start'] > sub['start']]
        if later:
            sub['end'] = min(sub['end'], later[0])
    return {'total': total, 'cuts': cuts, 'scenes': scenes, 'subs': subs, 'clips': clips, 'chimes': chimes}

def find_image(ep, name):
    for ext in ('.png', '.jpg', '.jpeg', '.webp'):
        if (f := ep / 'images' / f'{name}{ext}').exists():
            return f
    raise SystemExit(f'image not found for cut: {name}')

def lufs(f):
    """Integrated loudness of a file (EBU R128)."""
    err = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(f), '-af', 'ebur128', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', err)[-1])

def build_audio(tl, out, bgm=None):
    """Place each line (and a soft generic door chime) at its time, then loudness-normalise for YouTube."""
    args, parts = [], []
    for i, c in enumerate(tl['clips']):
        args += ['-i', c['wav']]
        parts.append(f'[{i}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={int(c["start"] * 1000)}:all=1[a{i}]')
    k = len(tl['clips'])
    for j, t in enumerate(tl['chimes']):     # two soft tones, not any store's real jingle
        args += ['-f', 'lavfi', '-i', 'sine=f=1318.5:d=0.45', '-f', 'lavfi', '-i', 'sine=f=1046.5:d=0.6']
        a, b = k, k + 1
        parts.append(f'[{a}:a]afade=t=out:st=0.05:d=0.4,volume=0.18[c{j}a];[{b}:a]afade=t=out:st=0.05:d=0.55,volume=0.18[c{j}b];'
                     f'[c{j}a][c{j}b]concat=n=2:v=0:a=1,aresample=48000,aformat=channel_layouts=stereo,'
                     f'adelay={int(t * 1000)}:all=1[ch{j}]')
        k += 2
    labels = ''.join(f'[a{i}]' for i in range(len(tl['clips']))) + ''.join(f'[ch{j}]' for j in range(len(tl['chimes'])))
    n = len(tl['clips']) + len(tl['chimes'])
    T = tl['total']
    filt = ';'.join(parts) + f';{labels}amix=inputs={n}:normalize=0:duration=longest,apad,atrim=0:{T:.3f},' \
                             'loudnorm=I=-14:TP=-1.5:LRA=11'
    filt += '[out]'
    voice = out.with_name('voice.wav') if bgm else out
    run(['ffmpeg', '-y', '-loglevel', 'error', *args, '-filter_complex', filt, '-map', '[out]',
         '-ar', '48000', '-c:a', 'pcm_s16le', str(voice)])
    if bgm:
        gain = BGM_GAIN_DB + (BGM_REF_LUFS - lufs(bgm))
        print(f'BGM {bgm.name}: gain {gain:+.1f} dB')
    if bgm:   # music under the normalised dialogue, looped if shorter (separate pass: loudnorm + amix in one graph lost the tail)
        run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(voice), '-stream_loop', '-1', '-i', str(bgm), '-filter_complex',
             f'[1:a]aresample=48000,aformat=channel_layouts=stereo,volume={gain:.2f}dB,'
             f'afade=t=in:d=0.5,afade=t=out:st={T - 2:.3f}:d=2[bg];'
             f'[0:a][bg]amix=inputs=2:normalize=0:duration=first,atrim=0:{T:.3f},alimiter=limit=0.84:level=disabled[out]',
             '-map', '[out]', '-ar', '48000', '-c:a', 'pcm_s16le', str(out)])

MAX_MB = 9.5      # keep every upload under 10 MB (the PC uploader's file limit)
TARGET_MB = 9.0

def fit_size(out):
    """Re-encode the video stream (2-pass) so the file stays under MAX_MB; audio is copied."""
    if out.stat().st_size <= MAX_MB * 1e6:
        return
    dur = duration(out)
    abr = float(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries',
                                'stream=bit_rate', '-of', 'csv=p=0', str(out)],
                               capture_output=True, text=True).stdout.strip() or 192000)
    vbr = int(TARGET_MB * 8e6 / dur - abr - 30000)          # 30k for container overhead
    tmp = out.with_name(out.stem + '.fit.mp4')
    log = out.parent / 'work' / 'x264pass'
    common = ['ffmpeg', '-y', '-loglevel', 'error', '-i', str(out), '-c:v', 'libx264', '-preset', 'slow',
              '-b:v', str(vbr), '-pix_fmt', 'yuv420p', '-passlogfile', str(log)]
    run(common + ['-pass', '1', '-an', '-f', 'mp4', '/dev/null' if sys.platform != 'win32' else 'NUL'])
    run(common + ['-pass', '2', '-c:a', 'copy', '-movflags', '+faststart', str(tmp)])
    tmp.replace(out)
    print(f'   size fitted: {out.stat().st_size / 1e6:.2f} MB (video {vbr // 1000} kb/s)')

def build_video(ep, tl, ov, audio, out):
    args, f = [], []
    for i, c in enumerate(tl['cuts']):
        dur = c['end'] - c['start']
        frames = max(1, round(dur * FPS))
        args += ['-loop', '1', '-framerate', str(FPS), '-t', f'{dur:.3f}', '-i', str(find_image(ep, c['name']))]
        zin = i % 2 == 0                         # alternate zoom-in / zoom-out with a slight sideways drift
        z = f'1+{ZOOM}*on/{frames}' if zin else f'{1 + ZOOM}-{ZOOM}*on/{frames}'
        drift = 1 if i % 4 < 2 else -1
        x = f'(iw-iw/zoom)/2+{drift}*(iw-iw/zoom)/4*(on/{frames}-0.5)'
        f.append(f'[{i}:v]split[b{i}][p{i}];'
                 f'[b{i}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=38,'
                 f'eq=brightness=-0.22:saturation=0.85[bg{i}];'
                 f'[p{i}]scale=3240:1824:force_original_aspect_ratio=increase,crop=3240:1824,'
                 f"zoompan=z='{z}':x='{x}':y='(ih-ih/zoom)/2':d=1:s={W}x{PIC_H}:fps={FPS}[fg{i}];"
                 f'[bg{i}][fg{i}]overlay=0:{PIC_Y},trim=end_frame={frames},setpts=PTS-STARTPTS,setsar=1,format=yuv420p[v{i}]')
    nc = len(tl['cuts'])
    f.append(''.join(f'[v{i}]' for i in range(nc)) + f'concat=n={nc}:v=1:a=0[base]')
    # overlays: title for the whole video, location per scene, subtitle per line
    layers = [('title', 0.0, tl['total'])] + \
             [(f'loc_{i}', s['start'], s['end']) for i, s in enumerate(tl['scenes']) if SHOW_LOC] + \
             [(f'sub_{s["id"]}', s['start'], s['end']) for s in tl['subs']]
    cur, k = 'base', nc
    for j, (name, a, b) in enumerate(layers):
        args += ['-i', str(ov / f'{name}.png')]
        nxt = f'o{j}'
        f.append(f"[{cur}][{k}:v]overlay=0:0:enable='between(t,{a:.3f},{b - 0.001:.3f})'[{nxt}]")
        cur, k = nxt, k + 1
    args += ['-i', str(audio)]
    run(['ffmpeg', '-y', '-loglevel', 'error', '-stats', *args, '-filter_complex', ';'.join(f),
         '-map', f'[{cur}]', '-map', f'{k}:a', '-r', str(FPS), '-c:v', 'libx264', '-preset', 'medium', '-crf', '20',
         '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', str(out)])

def main():
    ep = ROOT / (sys.argv[1] if len(sys.argv) > 1 else 'episodes/test01_bento')
    voice = sys.argv[2] if len(sys.argv) > 2 else 'openai_c'
    head, events = parse(ep)
    tl = timeline(ep, events, voice)
    out_dir = ep / 'output'
    work = out_dir / 'work'
    work.mkdir(parents=True, exist_ok=True)
    states = {'title': {'jp': head['jp'], 'kr': head['kr'], 'chip': head.get('chip', '')},
              'locs': [{'id': i, 'jp': s['jp'], 'kr': s['kr']} for i, s in enumerate(tl['scenes'])],
              'subs': tl['subs']}
    (work / 'states.json').write_text(json.dumps(states, ensure_ascii=False, indent=1), encoding='utf-8')
    run(['node', str(ROOT / 'tools' / 'render_overlays.js'), str(work / 'states.json'), str(work / 'overlays')])
    name = sys.argv[3] if len(sys.argv) > 3 else head.get('bgm')
    bgm = ROOT / 'bgm' / f'{name}.mp3' if name and name != 'none' else None
    if bgm and not bgm.exists():
        print(f'(BGM "{name}" not found in bgm/, rendering without music)'); bgm = None
    build_audio(tl, work / 'audio.wav', bgm)
    out = out_dir / (sys.argv[4] if len(sys.argv) > 4 else 'short.mp4')
    build_video(ep, tl, work / 'overlays', work / 'audio.wav', out)
    fit_size(out)
    (out_dir / 'timeline.json').write_text(json.dumps(tl, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'-> {out.relative_to(ROOT)} ({duration(out):.1f}s)')

if __name__ == '__main__':
    main()
