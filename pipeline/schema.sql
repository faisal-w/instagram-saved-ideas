CREATE TABLE topics(
  id INTEGER PRIMARY KEY,          -- NMF topic id; -1 = unclassified; ids >= 100 added by the vision step
  name TEXT,
  keywords TEXT
);
CREATE TABLE collections(id TEXT PRIMARY KEY, name TEXT);
CREATE TABLE posts(
  shortcode TEXT PRIMARY KEY,
  url TEXT UNIQUE,
  creator TEXT,
  creator_name TEXT,
  taken_at TEXT,                   -- YYYY-MM-DD the post was published
  type TEXT,                       -- clips | carousel_container | feed | ad
  caption TEXT,
  topic_id INTEGER REFERENCES topics(id),
  topic_score REAL,
  drone_robotics INTEGER,
  drone_robotics_sub TEXT,         -- drone | robotics | drone+robotics | vision
  save_order INTEGER,              -- 0 = most recently saved
  exported_at TEXT,
  topic_source TEXT DEFAULT 'caption-model',  -- caption-model | vision
  vision_description TEXT,
  vision_text TEXT,
  vision_confidence TEXT,
  is_ad INTEGER
);
CREATE TABLE post_collections(
  shortcode TEXT REFERENCES posts,
  collection_id TEXT REFERENCES collections,
  PRIMARY KEY(shortcode, collection_id)
);
CREATE TABLE progress(              -- your follow-up state (import from the dashboard's "Export progress")
  shortcode TEXT PRIMARY KEY REFERENCES posts,
  status TEXT, starred INTEGER, tags TEXT, due TEXT, notes TEXT, updated_at TEXT,
  topic_override TEXT              -- topic you picked in the dashboard (applied to posts.topic_id, source 'manual')
);
CREATE INDEX ix_topic ON posts(topic_id);
CREATE INDEX ix_creator ON posts(creator);
CREATE INDEX ix_date ON posts(taken_at);
CREATE VIRTUAL TABLE posts_fts USING fts5(shortcode UNINDEXED, creator, caption);
CREATE VIEW v_posts AS
SELECT p.*, t.name AS topic,
  (SELECT group_concat(c.name, '; ') FROM post_collections pc JOIN collections c ON c.id = pc.collection_id
    WHERE pc.shortcode = p.shortcode) AS collections,
  g.status, g.starred, g.tags, g.due, g.notes
FROM posts p
LEFT JOIN topics t ON t.id = p.topic_id
LEFT JOIN progress g USING (shortcode);
