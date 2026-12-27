"""Import the dashboard's "Export progress" JSON into the database (status, star, tags, due, notes, topic changes).

usage: python pipeline/import_progress.py data/ig_ideas_progress_YYYY-MM-DD.json
Topic changes are applied to posts.topic_id with topic_source='manual' (new topic names are created).
Re-run it after build_db.py / merge_vision.py so your manual corrections win over the models.
"""
import datetime
import json
import sqlite3
import sys

from common import DB_PATH

if len(sys.argv) < 2:
    sys.exit(__doc__)
state = json.load(open(sys.argv[1], encoding='utf-8'))
db = sqlite3.connect(DB_PATH)
cols = {r[1] for r in db.execute('PRAGMA table_info(progress)')}
if 'topic_override' not in cols:
    db.execute('ALTER TABLE progress ADD COLUMN topic_override TEXT')
names = {n: i for i, n in db.execute('SELECT id, name FROM topics')}
next_id = max(200, max(names.values()) + 1)
known = {r[0] for r in db.execute('SELECT shortcode FROM posts')}

n = moved = skipped = 0
for sc, s in state.items():
    if sc not in known:
        skipped += 1
        continue
    ts = datetime.datetime.fromtimestamp(s['u'] / 1000).isoformat(timespec='seconds') if s.get('u') else None
    db.execute('INSERT OR REPLACE INTO progress(shortcode,status,starred,tags,due,notes,updated_at,topic_override) '
               'VALUES(?,?,?,?,?,?,?,?)',
               (sc, s.get('s') or None, int(bool(s.get('st'))), ' '.join(s.get('t') or []) or None,
                s.get('due') or None, s.get('n') or None, ts, s.get('tp')))
    n += 1
    if s.get('tp'):
        t = s['tp']
        if t not in names:
            db.execute('INSERT INTO topics VALUES(?,?,?)', (next_id, t, '(created manually)'))
            names[t] = next_id
            next_id += 1
        db.execute("UPDATE posts SET topic_id=?, topic_source='manual' WHERE shortcode=?", (names[t], sc))
        moved += 1
db.commit()
print(f'imported {n} progress rows | topic changes applied {moved} | unknown shortcodes skipped {skipped}')
