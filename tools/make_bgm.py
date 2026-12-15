"""Original background music sketches for the shorts, written as MIDI and played through a GM soundfont.
Usage: python3 tools/make_bgm.py [outdir]          (default: bgm/)
Needs: fluidsynth + a GM soundfont (Ubuntu: apt install fluidsynth fluid-soundfont-gm), pip install mido, ffmpeg.
Each track: 60 s, no lyrics, fade in/out, loudness -16 LUFS (lower it under dialogue when mixing).
All notes are composed here (chord progressions + simple melodies), so the music is our own."""
import random, subprocess, sys
from pathlib import Path
import mido

SF2 = '/usr/share/sounds/sf2/FluidR3_GM.sf2'
TPB = 480                                   # MIDI ticks per beat

class Song:
    def __init__(self, bpm):
        self.bpm, self.events = bpm, []     # (tick, msg)
        self.ch = {}

    def inst(self, name, program, ch, vol=100, pan=64, reverb=40):
        self.ch[name] = ch
        if ch != 9:
            self.events.append((0, mido.Message('program_change', channel=ch, program=program)))
        for cc, v in ((7, vol), (10, pan), (91, reverb)):
            self.events.append((0, mido.Message('control_change', channel=ch, control=cc, value=v)))

    def note(self, name, beat, pitch, length, vel=80):
        ch, t0, t1 = self.ch[name], int(beat * TPB), int((beat + length) * TPB) - 10
        self.events.append((t0, mido.Message('note_on', channel=ch, note=pitch, velocity=max(1, min(127, vel)))))
        self.events.append((t1, mido.Message('note_off', channel=ch, note=pitch, velocity=0)))

    def cc(self, name, beat, control, value):
        self.events.append((int(beat * TPB), mido.Message('control_change', channel=self.ch[name], control=control, value=value)))

    def save(self, path):
        mid = mido.MidiFile(ticks_per_beat=TPB)
        tr = mido.MidiTrack(); mid.tracks.append(tr)
        tr.append(mido.MetaMessage('set_tempo', tempo=mido.bpm2tempo(self.bpm)))
        now = 0
        for t, m in sorted(self.events, key=lambda e: (e[0], e[1].type == 'note_on')):
            tr.append(m.copy(time=t - now)); now = t
        mid.save(path)

def melody(song, name, start, notes, vel=72, jitter=6):
    """notes: list of (pitch or None, beats)."""
    b = start
    for p, d in notes:
        if p is not None:
            song.note(name, b, p, d * 0.95, vel + random.randint(-jitter, jitter))
        b += d
    return b

# ---------- A: calm acoustic (guitar arpeggio + piano melody), D major, 84 BPM ----------
def track_a():
    s = Song(84)
    s.inst('gtr', 25, 0, vol=92, pan=50, reverb=50)      # steel acoustic guitar
    s.inst('pno', 0, 1, vol=88, pan=76, reverb=60)       # piano
    s.inst('bass', 32, 2, vol=80, reverb=20)             # acoustic bass
    s.inst('dr', 0, 9, vol=55, reverb=30)
    D, A, Bm, G = (50, [62, 66, 69, 74]), (45, [61, 64, 69, 73]), (47, [62, 66, 71, 74]), (43, [62, 67, 71, 74])
    prog = [D, A, Bm, G, D, A, G, A]
    mel = [[(78, 1), (76, .5), (74, .5), (76, 2)], [(73, 1), (76, 1), (81, 2)],
           [(78, 1.5), (76, .5), (74, 1), (71, 1)], [(74, 3), (None, 1)],
           [(78, 1), (81, 1), (83, 1), (81, 1)], [(78, 2), (76, 2)],
           [(74, 1), (76, 1), (78, 1), (79, .5), (78, .5)], [(76, 4)]]
    bars = [prog[i % 8] for i in range(20)] + [D, D]
    for i, (root, ch) in enumerate(bars):
        b = i * 4
        for k in range(8):                                   # fingerpicked 8ths: root, then chord tones
            p = root + 12 if k in (0, 4) else ch[[0, 1, 2, 3, 2, 1][(k - 1) % 6]]
            s.note('gtr', b + k * .5, p, .9 if i < 21 else 3.8, 58 + (8 if k in (0, 4) else 0) + random.randint(-4, 4))
            if i == 21: break
        s.note('bass', b, root - 12, 1.9, 70); s.note('bass', b + 2, root - 12 + (7 if i < 21 else 0), 1.9, 62)
        if 4 <= i < 20:                                       # piano melody from bar 5, soft shaker under it
            melody(s, 'pno', b, mel[i % 8], vel=66)
            for k in range(8):
                s.note('dr', b + k * .5, 70, .4, 34 if k % 2 else 42)
    return s

# ---------- B: lo-fi (swung electric piano 7th chords, soft drums, bass), 74 BPM ----------
def track_b():
    s = Song(74)
    s.inst('ep', 4, 0, vol=96, reverb=55)                 # electric piano
    s.inst('bass', 33, 1, vol=86, reverb=15)              # fingered bass
    s.inst('vib', 11, 2, vol=70, pan=80, reverb=70)       # vibraphone
    s.inst('pad', 89, 3, vol=58, reverb=80)               # warm pad: holds each chord so the bed never drops out
    s.inst('dr', 0, 9, vol=70, reverb=25)
    sw = 1 / 6                                             # swing: off-beat 8ths pushed late
    prog = [(41, [52, 57, 60, 64]), (40, [50, 55, 59, 62]), (38, [48, 53, 57, 60]), (43, [53, 57, 59, 64])]  # Fmaj7 Em7 Dm7 G9sus
    lick = [[(None, 1.5), (72, .5 + sw), (76, .5 - sw), (79, 1.5)], [(77, 1), (76, 1), (74, 2)],
            [(None, 2), (69, .5 + sw), (72, .5 - sw), (74, 1)], [(72, 3), (None, 1)]]
    for i in range(18):
        b, (root, ch) = i * 4, prog[i % 4]
        s.cc('ep', b, 64, 0); s.cc('ep', b + 0.05, 64, 127)  # re-pedal each bar: chords ring into the next one
        for at, ln, v in ((0, 1.6 + sw, 64), (1.5 + sw, 1.4 - sw, 54), (3, 1.05, 48)):
            for j, p in enumerate(ch):
                s.note('ep', b + at + j * 0.02, p, ln, v + random.randint(-5, 5))
        for j, p in enumerate(ch):
            s.note('pad', b, p, 4.05, 44)
        s.note('bass', b, root - 12, 1.6 + sw, 80); s.note('bass', b + 1.5 + sw, root - 12, 1.0 - sw, 64)
        s.note('bass', b + 2.5 + sw, root - 5, 1.55 - sw, 70)
        if i >= 2:                                         # drums come in at bar 3
            for k in range(8):
                s.note('dr', b + k * .5 + (sw if k % 2 else 0), 42, .3, (40 if k % 2 else 52) + random.randint(-6, 6))
            for at in (0, 2.5 + sw):
                s.note('dr', b + at, 36, .5, 78)
            for at in (1, 3):
                s.note('dr', b + at, 37 if i % 4 else 38, .5, 58)
        if 6 <= i < 16:
            melody(s, 'vib', b, lick[i % 4], vel=60)
    s.cc('ep', 72, 64, 0); s.cc('ep', 72.05, 64, 127)
    s.note('ep', 72, 41, 4, 50)
    for j, p in enumerate([53, 57, 60, 64]):
        s.note('ep', 72 + j * .05, p, 4, 50)
    return s

# ---------- C: bright cafe (nylon guitar strum, marimba melody, pizzicato), C major, 100 BPM ----------
def track_c():
    s = Song(100)
    s.inst('gtr', 24, 0, vol=90, pan=44, reverb=40)       # nylon guitar
    s.inst('mel', 12, 1, vol=92, pan=80, reverb=50)       # marimba
    s.inst('glk', 9, 3, vol=55, pan=90, reverb=60)        # glockenspiel (2nd pass doubling)
    s.inst('piz', 45, 2, vol=82, reverb=40)               # pizzicato strings
    s.inst('dr', 0, 9, vol=60, reverb=25)
    C, Am, F, G = (48, [60, 64, 67, 72]), (45, [60, 64, 69, 72]), (41, [60, 65, 69, 72]), (43, [59, 62, 67, 71])
    prog = [C, Am, F, G]
    mel = [[(76, .5), (79, .5), (81, 1), (79, 1), (76, 1)], [(76, 1), (74, .5), (72, .5), (74, 2)],
           [(72, 1), (74, 1), (76, 1), (77, 1)], [(79, 3), (None, 1)],
           [(84, 1), (81, 1), (79, 1), (76, 1)], [(81, 1), (79, .5), (76, .5), (74, 2)],
           [(72, 1), (76, 1), (74, 1), (72, 1)], [(71, 1), (74, 1), (79, 2)]]
    strum = [(0, 66), (1, 50), (1.5, 56), (2.5, 52), (3, 58)]
    for i in range(24):
        b, (root, ch) = i * 4, prog[i % 4]
        for at, v in strum:
            for j, p in enumerate(ch):
                s.note('gtr', b + at + j * 0.025, p, .45, v + random.randint(-4, 4))
        for at, p in ((0, root - 12), (1, root - 5), (2, root - 12), (3, root - 5)):
            s.note('piz', b + at, p + 12, .4, 72)
        if i >= 2:
            for k in range(4):
                s.note('dr', b + k + .5, 42, .2, 38); s.note('dr', b + k, 70, .2, 30)
            s.note('dr', b, 36, .5, 60); s.note('dr', b + 2, 36, .5, 52)
        if 4 <= i < 20:
            melody(s, 'mel', b, mel[i % 8], vel=74)
            if i >= 12:
                melody(s, 'glk', b, mel[i % 8], vel=46)
    for j, p in enumerate([48, 60, 64, 67, 72]):
        s.note('gtr', 96 + j * .04, p, 4, 62)
    s.note('mel', 96, 84, 3, 70)
    return s

TRACKS = {'A_calm_acoustic': track_a, 'B_lofi': track_b, 'C_bright_cafe': track_c}

def render(name, song, out, length=60.0):
    mid, wav = out / f'{name}.mid', out / f'{name}_raw.wav'
    song.save(mid)
    subprocess.run(['fluidsynth', '-ni', '-g', '0.6', '-r', '44100', '-F', str(wav), SF2, str(mid)],
                   check=True, capture_output=True)
    af = f'atrim=0:{length},afade=t=in:d=1,afade=t=out:st={length - 3}:d=3'
    if name.startswith('B_'):                          # lo-fi colour: darker top end + a little tape hiss
        af = 'lowpass=f=5200,' + af
        hiss = ['-f', 'lavfi', '-t', str(length), '-i', 'anoisesrc=color=pink:amplitude=0.004:r=44100']
        fc = f'[0:a]{af}[m];[1:a]highpass=f=1500,aformat=channel_layouts=stereo[n];[m][n]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5[o]'
        cmd = ['ffmpeg', '-v', 'error', '-y', '-i', str(wav), *hiss, '-filter_complex', fc, '-map', '[o]']
    else:
        cmd = ['ffmpeg', '-v', 'error', '-y', '-i', str(wav), '-af', af + ',loudnorm=I=-16:TP=-1.5']
    subprocess.run([*cmd, '-ar', '44100', '-b:a', '192k', str(out / f'{name}.mp3')], check=True)
    wav.unlink()
    print('->', out / f'{name}.mp3')

if __name__ == '__main__':
    random.seed(7)
    out = Path(sys.argv[1] if len(sys.argv) > 1 else 'bgm')
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in TRACKS.items():
        render(name, fn(), out)
