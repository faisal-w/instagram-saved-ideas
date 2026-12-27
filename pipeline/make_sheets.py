"""Vision prep: list posts the caption model could not classify, then build one review image per post.

usage:
  python pipeline/make_sheets.py list            -> writes data/media/unclassified.txt (feed it to fetch_media.mjs)
  python pipeline/make_sheets.py sheets [-b 8]   -> data/media/sheets/<shortcode>.jpg + data/vision/batch_N.json

Videos become 4 frames spread across the clip (needs ffmpeg/ffprobe on PATH); carousels use up to 4 slides.
"""
import argparse
import json
import os
import sqlite3
import subprocess

from PIL import Image

from common import DATA, DB_PATH

MEDIA = DATA / 'media'
SHEETS = MEDIA / 'sheets'
VISION = DATA / 'vision'

ap = argparse.ArgumentParser()
ap.add_argument('cmd', choices=['list', 'sheets'])
ap.add_argument('-b', '--batches', type=int, default=8)
args = ap.parse_args()

if args.cmd == 'list':
    db = sqlite3.connect(DB_PATH)
    codes = [r[0] for r in db.execute("SELECT shortcode FROM posts WHERE topic_id=-1 ORDER BY save_order")]
    MEDIA.mkdir(parents=True, exist_ok=True)
    (MEDIA / 'unclassified.txt').write_text('\n'.join(codes))
    print(len(codes), 'unclassified posts ->', MEDIA / 'unclassified.txt')
    raise SystemExit


def frames(mp4):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', mp4],
                         capture_output=True, text=True).stdout.strip()
    dur = float(out or 10)
    files = []
    for k in range(4):
        f = mp4[:-4] + f'_f{k}.jpg'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(dur * (k + .5) / 4), '-i', mp4,
                        '-frames:v', '1', '-vf', 'scale=400:-1', f])
        if os.path.exists(f):
            files.append(f)
    return files, dur


def open_ok(paths):
    ims = []
    for p in paths:
        try:
            ims.append(Image.open(p).convert('RGB'))
        except Exception:
            pass  # CDN returned an error page instead of media
    return ims


SHEETS.mkdir(parents=True, exist_ok=True)
VISION.mkdir(parents=True, exist_ok=True)
meta = json.loads((MEDIA / 'meta.json').read_text(encoding='utf-8'))
done, missing = [], []
for sc in (MEDIA / 'unclassified.txt').read_text().split():
    m = meta.get(sc, {})
    files = m.get('files') or []
    vids = [f for f in files if f.endswith('.mp4')]
    imgs = [f for f in files if f.endswith('.jpg')]
    dur = None
    ims = []
    if vids:
        fr, dur = frames(vids[0])
        ims = open_ok(fr)
    if not ims:
        ims = open_ok(imgs[:4])
    if not ims:
        missing.append(sc)
        continue
    h = 520
    ims = [i.resize((max(1, int(i.width * h / i.height)), h)) for i in ims]
    sheet = Image.new('RGB', (sum(i.width for i in ims) + 8 * (len(ims) - 1), h), 'white')
    x = 0
    for i in ims:
        sheet.paste(i, (x, 0))
        x += i.width + 8
    path = SHEETS / f'{sc}.jpg'
    sheet.save(path, quality=82)
    done.append(dict(sc=sc, image=str(path), kind='video frames' if vids else ('carousel slides' if len(imgs) > 1 else 'image'),
                     creator=m.get('user'), caption=(m.get('caption') or '')[:200],
                     alt=' | '.join(m.get('accessibility', []))[:300], duration=dur))

for old in VISION.glob('batch_*.json'):
    old.unlink()
for k in range(args.batches):
    (VISION / f'batch_{k}.json').write_text(json.dumps(done[k::args.batches], ensure_ascii=False, indent=1), encoding='utf-8')
print('sheets', len(done), '| no usable media', len(missing), missing[:10])
print('batches ->', VISION, '(results go to batch_N_results.jsonl, see vision/INSTRUCTIONS.md)')
