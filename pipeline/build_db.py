"""Build the SQLite database from an export: topic model + Drone & Robotics tag + full-text search.

usage: python pipeline/build_db.py [--export data/all_saved.json] [--reference data/reference_export.json] [-k 25]

The NMF topic model is fit on --reference (defaults to the export itself). Keep a fixed reference export
so topic ids, and therefore the labels in config/topics.json, stay stable when you re-export later;
new posts are assigned with model.transform().
"""
import argparse
import collections
import datetime
import json
import os
import sqlite3

import numpy as np
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer

from common import DATA, DB_PATH, clean, collection_names, drone_robotics, shortcode, stopwords, topic_names

ap = argparse.ArgumentParser()
ap.add_argument('--export', default=str(DATA / 'all_saved.json'))
ap.add_argument('--reference', default=None, help='export used to fit the topic model (default: --export)')
ap.add_argument('-k', type=int, default=25, help='number of topics')
args = ap.parse_args()

posts = json.load(open(args.export, encoding='utf-8'))
ref = json.load(open(args.reference, encoding='utf-8')) if args.reference else posts
stop = stopwords()
doc = lambda p: clean((p.get('caption') or '') + ' ' + (p.get('creator') or ''), stop)

# --- topic model ------------------------------------------------------------
ref_docs = [doc(p) for p in ref]
fit_docs = [d for d in ref_docs if len(d.split()) >= 3]
vec = TfidfVectorizer(max_df=0.4, min_df=4, ngram_range=(1, 2), max_features=20000, sublinear_tf=True)
X = vec.fit_transform(fit_docs)
nmf = NMF(n_components=args.k, random_state=0, init='nndsvda', max_iter=600).fit(X)
terms = np.array(vec.get_feature_names_out())
keywords = {k: ', '.join(terms[c.argsort()[::-1][:10]]) for k, c in enumerate(nmf.components_)}


def assign(p):
    d = doc(p)
    if len(d.split()) < 3:
        return -1, 0.0  # no / too-short caption -> handled by the vision step
    w = nmf.transform(vec.transform([d]))[0]
    return (int(w.argmax()), float(w.max())) if w.max() > 0 else (-1, 0.0)


# --- database -----------------------------------------------------------------
if DB_PATH.exists():
    os.replace(DB_PATH, str(DB_PATH) + '.bak')
db = sqlite3.connect(DB_PATH)
db.executescript(open(os.path.join(os.path.dirname(__file__), 'schema.sql'), encoding='utf-8').read())

names = topic_names()
db.executemany('INSERT INTO topics VALUES(?,?,?)',
               [(-1, names.get(-1, 'Unclassified (no caption)'), '(no/too-short caption)')] +
               [(k, names.get(k, f'Topic {k}'), keywords[k]) for k in range(args.k)])
db.execute("INSERT INTO collections VALUES('all','All posts')")
cnames = collection_names()
for cid in {c for p in posts for c in p.get('collection_ids', [])}:
    db.execute('INSERT INTO collections VALUES(?,?)', (cid, cnames.get(cid, f'Collection {cid}')))

now = datetime.datetime.now().isoformat(timespec='seconds')
seen = set()
for order, p in enumerate(posts):
    sc = shortcode(p['url'])
    if sc in seen:
        continue
    seen.add(sc)
    t, s = assign(p)
    dr, sub = drone_robotics((p.get('caption') or '') + ' ' + (p.get('creator') or ''))
    db.execute('INSERT INTO posts(shortcode,url,creator,creator_name,taken_at,type,caption,topic_id,topic_score,'
               'drone_robotics,drone_robotics_sub,save_order,exported_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
               (sc, p['url'], p.get('creator'), p.get('creator_name'), p.get('taken_at'), str(p.get('type') or ''),
                p.get('caption') or '', t, round(s, 4), dr, sub, order, now))
    db.execute("INSERT INTO post_collections VALUES(?, 'all')", (sc,))
    for c in p.get('collection_ids', []):
        db.execute('INSERT INTO post_collections VALUES(?,?)', (sc, c))
    db.execute('INSERT INTO posts_fts VALUES(?,?,?)', (sc, p.get('creator') or '', p.get('caption') or ''))
db.commit()

q = lambda s: db.execute(s).fetchall()
print('posts', q('SELECT count(*) FROM posts')[0][0], '| export rows', len(posts))
print('collections', q('SELECT c.name, count(*) FROM post_collections pc JOIN collections c ON c.id=pc.collection_id GROUP BY 1'))
print('drone & robotics', q('SELECT count(*) FROM posts WHERE drone_robotics=1')[0][0])
for name, n, kw in q('SELECT t.name, count(*) n, t.keywords FROM posts p JOIN topics t ON t.id=p.topic_id GROUP BY t.id ORDER BY n DESC'):
    print(f'{n:5}  {name:32}  {kw[:70]}')
print('db ->', DB_PATH)
