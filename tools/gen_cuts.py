"""Generate an episode's scene cuts with OpenAI gpt-image-2 (edits endpoint + reference images).
Usage: python3 tools/gen_cuts.py episodes/<ep> [cut ...]      (no cut names = every cut in cuts.json, in order)
<ep>/cuts.json: {"cut_name": {"refs": [...], "who": ["JUN", ...], "scene": "..."}, ...}
  refs: MAN_BASE | MAN_SHEET | WOMAN_SHEET | WALK (test01 night street) | STORE (test01 store + clerk)
        | cut:<name> (an already generated cut of this episode, e.g. the same counter for continuity)
Cuts whose refs point at other cuts of the episode wait for those; the rest run in parallel.
Writes <ep>/images/<cut>_raw.png (1536x1024) and <cut>.png (16:9 centre crop); logs usage."""
import base64, io, json, subprocess, sys, concurrent.futures as cf
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from gen_cuts_test01 import JUN, MISAKI, CLERK, STYLE, END   # one source for the character and style text

C, T1 = ROOT / 'characters', ROOT / 'episodes/test01_bento/images'
REFS = {'MAN_BASE': C / 'man_base.jpg', 'MAN_SHEET': C / 'man_sheet.jpg', 'WOMAN_SHEET': C / 'woman_sheet.jpg',
        'WALK': T1 / 'cut01_walk.jpg', 'STORE': T1 / 'cut02_counter_raw.png'}
WHO = {'JUN': JUN, 'MISAKI': MISAKI, 'CLERK': CLERK}
ROLE = {'MAN_BASE': "Jun", 'MAN_SHEET': "Jun's character sheet", 'WOMAN_SHEET': "Misaki's character sheet",
        'WALK': "the style reference (a quiet residential street near the convenience store)",
        'STORE': "the style reference: the convenience store and its clerk (keep her face, short black bob, white shirt and navy apron)"}

def ref_path(ep, r):
    return ep / 'images' / f'{r[4:]}_raw.png' if r.startswith('cut:') else REFS[r]

def gen(ep, name, c):
    roles = ' '.join(f'Image {i}: ' + (f'the same location, art style and people as in this earlier scene of the story '
                                       '(keep the clerk exactly the same if she appears)' if r.startswith('cut:') else ROLE[r]) + '.'
                     for i, r in enumerate(c['refs'], 1))
    prompt = '\n'.join([roles + " Keep the characters' faces, hairstyles and outfits exactly as in their references.",
                        STYLE, *[WHO[w] for w in c['who']], 'Scene: ' + c['scene'], END])
    cmd = ['curl', '-sS', '--max-time', '400', 'https://api.openai.com/v1/images/edits',
           '-F', 'model=gpt-image-2', '-F', 'size=1536x1024', '-F', 'quality=medium', '-F', 'n=1',
           '--form-string', f'prompt={prompt}']
    for r in c['refs']:
        cmd += ['-F', f'image[]=@{ref_path(ep, r)}']
    d = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    if 'error' in d:
        return f'{name}: ERROR {d["error"]}'
    im = Image.open(io.BytesIO(base64.b64decode(d['data'][0]['b64_json'])))
    out = ep / 'images'
    im.save(out / f'{name}_raw.png')
    w, h = im.size; nh = round(w * 9 / 16); top = (h - nh) // 2
    im.crop((0, top, w, top + nh)).save(out / f'{name}.png')
    with (out / 'usage.jsonl').open('a') as f:
        f.write(json.dumps({'cut': name, 'usage': d.get('usage')}) + '\n')
    u = d.get('usage') or {}
    return f"{name}: ok, in={u.get('input_tokens')} out={u.get('output_tokens')}"

def main():
    ep = ROOT / sys.argv[1]
    cuts = json.loads((ep / 'cuts.json').read_text(encoding='utf-8'))
    todo = sys.argv[2:] or list(cuts)
    (ep / 'images').mkdir(parents=True, exist_ok=True)
    done = {n for n in cuts if (ep / 'images' / f'{n}_raw.png').exists() and n not in todo}
    while todo:          # waves: a cut runs once every cut it references exists
        ready = [n for n in todo if all(not r.startswith('cut:') or r[4:] in done for r in cuts[n]['refs'])]
        if not ready:
            raise SystemExit(f'cannot resolve refs for: {todo}')
        with cf.ThreadPoolExecutor(4) as ex:
            for n, res in zip(ready, ex.map(lambda n: gen(ep, n, cuts[n]), ready)):
                print(res)
                if 'ERROR' not in res:
                    done.add(n)
        todo = [n for n in todo if n not in ready]

if __name__ == '__main__':
    main()
