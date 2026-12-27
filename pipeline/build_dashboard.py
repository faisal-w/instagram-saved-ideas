"""Render the single-file dashboard (data/ideas_dashboard.html) from the database.

usage: python pipeline/build_dashboard.py [--out data/ideas_dashboard.html]
"""
import argparse
import json
import sqlite3

from common import DATA, DB_PATH, ROOT

ap = argparse.ArgumentParser()
ap.add_argument('--out', default=str(DATA / 'ideas_dashboard.html'))
args = ap.parse_args()

db = sqlite3.connect(DB_PATH)
rows = db.execute("""
  SELECT url, coalesce(creator,''), coalesce(taken_at,''), type, topic,
         trim(replace(coalesce(collections,''), 'All posts', ''), '; '),
         CASE WHEN drone_robotics=1 THEN 'Drone & Robotics' ELSE '' END,
         caption, coalesce(vision_description,''), coalesce(vision_text,''), coalesce(topic_source,'')
  FROM v_posts ORDER BY save_order""").fetchall()
import os
thumbs = os.path.join(os.path.dirname(os.path.abspath(args.out)), 'thumbs')  # dashboard loads thumbs/<sc>.jpg relatively
have = set(f[:-4] for f in os.listdir(thumbs)) if os.path.isdir(thumbs) else set()
rows = [r + (int(r[0].rstrip('/').split('/')[-1] in have),) for r in rows]
print(f'thumbnails available: {sum(r[-1] for r in rows)}/{len(rows)}')
template = (ROOT / 'dashboard' / 'template.html').read_text(encoding='utf-8')
payload = json.dumps([list(r) for r in rows], ensure_ascii=False).replace('</', '<\\/')
open(args.out, 'w', encoding='utf-8').write(template.replace('/*DATA*/[]', payload))
print(f'{len(rows)} posts -> {args.out}')
