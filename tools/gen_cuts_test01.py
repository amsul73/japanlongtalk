"""Generate test-short cuts with OpenAI gpt-image-2 (edits endpoint, reference images).
Usage: python3 tools/gen_cuts_test01.py cut02_counter [cut03_jun_confused ...]   -> writes <cut>_raw.png and <cut>.png (16:9 crop)"""
import base64, io, json, subprocess, sys, concurrent.futures as cf
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
EP = ROOT/'episodes/test01_bento/images'
LOG = EP/"usage.jsonl"
C = ROOT/'characters'
MAN_BASE, MAN_SHEET, WOMAN_SHEET, WALK = C/'man_base.jpg', C/'man_sheet.jpg', C/'woman_sheet.jpg', EP/'cut01_walk.jpg'
CUT02 = EP/'cut02_counter_raw.png'

JUN = ("Jun: a handsome Korean man in his early 20s, medium-short black hair with soft volume and bangs "
       "swept to one side, dark gray eyes, light gray crew-neck sweatshirt over a white T-shirt, dark navy "
       "chino pants, white sneakers.")
MISAKI = ("Misaki: a likable Japanese woman in her early-to-mid 20s, shoulder-length dark brown hair with soft "
          "waves and see-through bangs, dark brown eyes, cream knit cardigan over a light blue collared blouse, "
          "long dark brown pleated midi skirt, white sneakers.")
CLERK = ("Clerk: a friendly young Japanese woman store clerk in her early 20s, short black bob hair, plain white "
         "shirt with a navy apron, no logo, no name tag text.")
STYLE = ("ART STYLE: match the style reference image exactly: soft anime-webtoon illustration with thin warm-brown "
         "line art, soft watercolor-like cel shading with gentle paper texture, warm muted palette, gentle warm "
         "lighting. Not crisp digital anime, not cool-toned, not photorealistic, not 3D.")
END = ("Wide cinematic landscape composition; keep heads and important content inside the central 16:9 area "
       "with some headroom above the heads. No readable text anywhere, no brand logos, no watermark.")

CUTS = {
  'cut02_counter': dict(refs=[MAN_SHEET, WOMAN_SHEET, WALK], roles="Image 1 is Jun's character sheet. Image 2 is Misaki's character sheet. Image 3 is the style reference.",
    who=[JUN, MISAKI, CLERK],
    scene="Scene: inside a bright, clean Japanese convenience store at night. Jun stands at the checkout counter, placing a boxed lunch (bento) on the counter. The clerk stands behind the counter, smiling politely. Misaki stands just behind Jun. Medium shot from the side of the counter, register and a small snack display on the counter, shelves of drinks and snacks in the background."),
  'cut02a_ask': dict(refs=[MAN_SHEET, WOMAN_SHEET, CUT02], roles="Image 1 is Jun's character sheet. Image 2 is Misaki's character sheet. Image 3 is the style and location reference: the same convenience store and the same clerk (keep her face, short black bob, white shirt and navy apron).",
    who=[JUN, MISAKI, CLERK],
    scene="Scene: just inside the entrance of the same convenience store at night. Jun politely asks the clerk a question with a slight bow and an open hand, a little unsure. The clerk, standing near the end of the counter, smiles kindly and points toward the back of the store with an open hand. Misaki stands next to Jun with her canvas tote bag, smiling. Store aisles with snacks and drinks in the background. Medium wide shot."),
  'cut02b_found': dict(refs=[MAN_SHEET, WOMAN_SHEET, CUT02], roles="Image 1 is Jun's character sheet. Image 2 is Misaki's character sheet. Image 3 is the style and location reference (the same convenience store).",
    who=[JUN, MISAKI],
    scene="Scene: inside the same convenience store at night, in front of a refrigerated open shelf full of boxed lunches (bento) and rice balls. Jun has just found the bento and picks one up with a delighted 'found it!' face. Misaki stands behind him smiling. Bright cool shelf lights mixed with warm store light. Medium shot from the side of the shelf."),
  'cut03_jun_confused': dict(refs=[MAN_BASE, MAN_SHEET, CUT02], roles="Image 1 and image 2 show Jun. Image 3 is the style and location reference (the same convenience store).",
    who=[JUN],
    scene="Scene: close-up of Jun at the convenience store checkout counter at night, looking puzzled and slightly embarrassed, eyebrows raised, small confused expression, lips slightly parted. The bright store interior softly blurred in the background."),
  'cut04_whisper': dict(refs=[MAN_SHEET, WOMAN_SHEET, CUT02], roles="Image 1 is Jun's character sheet. Image 2 is Misaki's character sheet. Image 3 is the style and location reference (the same convenience store and the same clerk).",
    who=[JUN, MISAKI],
    scene="Scene: at the same convenience store checkout counter at night. Misaki leans toward Jun and whispers to him with a playful smile, one hand raised near her mouth. Jun listens with a surprised look. Medium close two-shot, the clerk softly blurred in the background."),
  'cut05_handover': dict(refs=[MAN_SHEET, WOMAN_SHEET, CUT02], roles="Image 1 is Jun's character sheet. Image 2 is Misaki's character sheet. Image 3 is the style and location reference: the same convenience store and the same clerk (keep her face, short black bob, white shirt and navy apron).",
    who=[JUN, MISAKI, CLERK],
    scene="Scene: at the same convenience store at night. Across the checkout counter, the clerk hands a warm boxed lunch with a pair of disposable wooden chopsticks to Jun, who receives it with both hands and a happy smile. Misaki stands beside Jun, smiling. A microwave oven is visible behind the counter. Medium shot."),
  'cut06_ending': dict(refs=[MAN_SHEET, WOMAN_SHEET, WALK], roles="Image 1 is Jun's character sheet. Image 2 is Misaki's character sheet. Image 3 is the style and location reference: the same convenience store and the same quiet residential street at night.",
    who=[JUN, MISAKI],
    scene="Scene: outside the same convenience store, on the same street as image 3, at night. Jun and Misaki walk away from the store side by side, smiling at each other. Jun holds the warm boxed lunch with both hands. Warm streetlights, full bodies visible, wide shot."),
}

def gen(name):
    c = CUTS[name]
    prompt = "\n".join([c['roles'] + " Keep the characters' faces, hairstyles and outfits exactly as in their sheets.", STYLE, *c['who'], c['scene'], END])
    cmd = ['curl', '-sS', '--max-time', '400', 'https://api.openai.com/v1/images/edits',
           '-F', 'model=gpt-image-2', '-F', 'size=1536x1024', '-F', 'quality=medium', '-F', 'n=1',
           '--form-string', f'prompt={prompt}']
    for r in c['refs']:
        cmd += ['-F', f'image[]=@{r}']
    d = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    if 'error' in d:
        return f'{name}: ERROR {d["error"]}'
    im = Image.open(io.BytesIO(base64.b64decode(d['data'][0]['b64_json'])))
    im.save(EP / f'{name}_raw.png')
    w, h = im.size; nh = round(w * 9 / 16); top = (h - nh) // 2
    im.crop((0, top, w, top + nh)).save(EP / f'{name}.png')
    with LOG.open('a') as f:
        f.write(json.dumps({'cut': name, 'usage': d.get('usage')}) + '\n')
    u = d.get('usage', {})
    return f"{name}: ok, in={u.get('input_tokens')} out={u.get('output_tokens')}"

if __name__ == '__main__':
    with cf.ThreadPoolExecutor(4) as ex:
        for r in ex.map(gen, sys.argv[1:]):
            print(r)
