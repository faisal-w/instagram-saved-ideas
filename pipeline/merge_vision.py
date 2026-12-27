"""Apply vision labels (data/vision/batch_*_results.jsonl) to posts the caption model left unclassified.

usage: python pipeline/merge_vision.py
Safe to re-run (only touches posts with topic_id = -1 or already labelled by vision).
"""
import glob
import json
import sqlite3

from common import DATA, DB_PATH

VISION = DATA / 'vision'
db = sqlite3.connect(DB_PATH)

expected = set()
for f in glob.glob(str(VISION / 'batch_*.json')):
    if not f.endswith('_results.jsonl'):
        expected |= {x['sc'] for x in json.load(open(f, encoding='utf-8'))}
results, bad = {}, 0
for f in sorted(glob.glob(str(VISION / 'batch_*_results.jsonl'))):
    for line in open(f, encoding='utf-8'):
        if line.strip():
            try:
                r = json.loads(line)
                results[r['sc']] = r
            except (json.JSONDecodeError, KeyError):
                bad += 1
print(f'expected {len(expected)} | results {len(set(results) & expected)} | bad lines {bad} | '
      f'missing {sorted(expected - set(results))[:10]}')

names = {n: i for i, n in db.execute('SELECT id, name FROM topics')}
next_id = max(100, max(names.values()) + 1)
for sc, r in results.items():
    t = (r.get('topic') or 'Other').strip()
    if t not in names:
        db.execute('INSERT INTO topics VALUES(?,?,?)', (next_id, t, '(added from image analysis)'))
        names[t] = next_id
        next_id += 1
    dr = int(bool(r.get('drone_robotics')))
    db.execute("""UPDATE posts SET topic_id=?, topic_source='vision', vision_description=?, vision_text=?,
                  vision_confidence=?, is_ad=?, drone_robotics=MAX(coalesce(drone_robotics,0), ?),
                  drone_robotics_sub=coalesce(drone_robotics_sub, CASE WHEN ? THEN 'vision' END)
                  WHERE shortcode=? AND (topic_id=-1 OR topic_source='vision')""",
               (names[t], r.get('description'), r.get('onscreen_text'), r.get('confidence'),
                int(bool(r.get('is_ad'))), dr, dr, sc))
db.execute("UPDATE topics SET name='Unclassified (media unavailable)' WHERE id=-1")
db.commit()

q = lambda s: db.execute(s).fetchall()
print('labelled by vision', q("SELECT count(*) FROM posts WHERE topic_source='vision'")[0][0],
      '| still unclassified', q('SELECT count(*) FROM posts WHERE topic_id=-1')[0][0])
print('confidence', q("SELECT vision_confidence, count(*) FROM posts WHERE topic_source='vision' GROUP BY 1"))
for name, n in q("SELECT t.name, count(*) n FROM posts p JOIN topics t ON t.id=p.topic_id "
                 "WHERE topic_source='vision' GROUP BY 1 ORDER BY n DESC"):
    print(f'{n:5}  {name}')
