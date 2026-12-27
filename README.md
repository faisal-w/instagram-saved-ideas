# instagram-saved-ideas

Turn your Instagram **Saved** posts into an organized, searchable idea backlog.

- **Export** every saved post (URL, creator, caption, date, type, collections) from your own logged-in Chrome.
- **Topic-model** the captions (TF-IDF + NMF, English + Indonesian stop words) and tag **Drone & Robotics** posts.
- **Vision pass** for posts with no usable caption: download the images and reels, build one contact sheet per post, and label them with a vision model.
- Store everything in **SQLite** (with full-text search).
- Triage in a **single-file HTML dashboard**: set statuses, stars, tags, follow-up dates and notes, and export to CSV.

Everything runs locally. No Instagram password is ever handled by these scripts. They reuse a Chrome session that you log in to yourself.

---

## How it works

```
 Chrome (--remote-debugging-port=9222, logged in by you)
   │  CDP: fetch() runs inside the instagram.com tab (your cookies + CSRF token)
   ▼
 scripts/export_saved.mjs ──► data/all_saved.json
   ▼
 pipeline/build_db.py ──────► data/instagram_saved.db   (topics, Drone & Robotics tag, FTS5)
   ▼  (optional vision pass for uncaptioned posts)
 pipeline/make_sheets.py list ─► scripts/fetch_media.mjs ─► pipeline/make_sheets.py sheets
   ─► vision model (see vision/INSTRUCTIONS.md) ─► pipeline/merge_vision.py
   ▼
 pipeline/build_dashboard.py ► data/ideas_dashboard.html
```

## Requirements

- Google Chrome
- Node.js **22+**. The scripts use the built-in `WebSocket` and `fetch`, so there are no npm dependencies.
- Python **3.10+** with `pip install -r requirements.txt` (scikit-learn, numpy, Pillow)
- `ffmpeg` / `ffprobe` on PATH (vision pass only, to pull frames from reels)

## One-command run

```bash
./run.sh                    # setup -> debug Chrome -> wait for your login -> export -> database -> dashboard
./run.sh --vision           # also download media and build contact sheets for posts without captions
./run.sh --from merge       # after labelling the vision batches: merge them and rebuild the dashboard
./run.sh --only export      # run just one step: setup | chrome | export | db | vision | merge | dashboard
```

What `run.sh` does for you:

- Checks that Node 22+ is installed.
- Picks a Python that has the dependencies, or creates `.venv` and installs them.
- Starts Chrome with the debug port and a separate profile, then waits until you're logged in to Instagram.
- Saves a `reference_export.json` on the first run, so topic IDs stay stable later.
- Opens the dashboard in the debug Chrome when it's done.

You can override these settings with environment variables: `IG_DATA_DIR`, `CDP_PORT`, `CHROME`, `CHROME_PROFILE`, `PYTHON`, and `NO_OPEN=1`. On Windows, run it from Git Bash.

## Quick start (manual steps)

### 1. Start a debug Chrome and log in

Chrome 136+ refuses remote debugging on your default profile, so use a separate profile folder. You log in once, and the session is kept for later runs.

```bash
# Windows (close other Chrome windows first)
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="%USERPROFILE%\ChromeDebug" https://www.instagram.com/

# macOS
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --remote-debugging-port=9222 --user-data-dir="$HOME/ChromeDebug" https://www.instagram.com/
```

Log in to Instagram in that window and leave the tab open. Check that the port is up:

```bash
curl -s http://127.0.0.1:9222/json/version
```

> ⚠️ Anything on your machine can control a browser that has a debugging port open. Close the debug Chrome when you're done.

### 2. Export your saved posts

```bash
node scripts/export_saved.mjs            # -> data/all_saved.json
```

The script pages through **all** saved posts until Instagram reports `more_available=false`, pausing about 1.2 s between requests. Roughly 4,000 posts take about 5 minutes.

### 3. Build the database

```bash
python pipeline/build_db.py
```

To keep topic IDs stable across future re-exports, keep one export as the reference that the model is fit on:

```bash
cp data/all_saved.json data/reference_export.json      # once
python pipeline/build_db.py --reference data/reference_export.json
```

After the first run, read the printed keywords for each topic and give the topics names in **`config/topics.json`**. The labels in this repo are examples taken from the author's data. Collection names are also local. Copy `config/collections.example.json` to `config/collections.json`; the collection IDs appear in the build output.

### 4. (Optional) Vision pass for posts without captions

```bash
python pipeline/make_sheets.py list                      # -> data/media/unclassified.txt
node   scripts/fetch_media.mjs data/media/unclassified.txt  # downloads images/videos (resumable)
python pipeline/make_sheets.py sheets -b 8                # contact sheets + data/vision/batch_N.json
```

Next, have a vision-capable model label each batch following **`vision/INSTRUCTIONS.md`**. Each post becomes one JSON line in `data/vision/batch_N_results.jsonl`:

```json
{"sc": "DhYAGhippp8", "topic": "Viral reels", "confidence": "high", "is_ad": false,
 "description": "Person dancing Just Dance 'Rasputin' in the snow.", "onscreen_text": "Happy Merry White Christmas",
 "drone_robotics": false}
```

The project was built with Hermes Agent, which fans the batches out to parallel sub-agents that use `vision_analyze`. Any model or tool that writes this format works. Then merge the results:

```bash
python pipeline/merge_vision.py
```

Reels are judged from 4 frames, so spoken-only content isn't captured. Media can disappear from Instagram's CDN; those posts stay "Unclassified (media unavailable)".

### 5. Build and open the dashboard

```bash
python pipeline/build_dashboard.py       # -> data/ideas_dashboard.html (open it in Chrome)
```

## Dashboard

- **🏠 Home page** (opens first):
  - An animated word cloud of topics. Words float, sized by post count, in alternating colours. Hover to highlight a word, click to open that topic, and move the mouse to push the words around.
  - Small summary cards: posts, topics, creators, Drone & Robotics, labelled from images, triaged, starred, topic changed.
  - A Kanban board with one column per status: Not triaged, 💡 Idea, 📌 To follow up, 🚧 In progress, ✅ Done, 🗑 Dismissed. Drag a card to another column to change its status. Double-click a card to open the post. *To follow up* is sorted by due date, and the other columns by most recently updated.
  - All of these follow the current search, type and sidebar filters.
- **🖼 Topics page**: one card per topic with a 3×3 image collage. Click a card to open the topic. Each topic page starts with a 36-image collage; click an image to jump to that post. Thumbnails come from `scripts/fetch_thumbs.mjs` and are stored in `data/thumbs/`. Download them right after exporting, because Instagram's CDN links expire.
- **Fix wrong categories.** Each card has a topic dropdown: choose another topic or pick ➕ *New topic…*. Changed topics are highlighted in yellow and have an ↺ *revert* link, and **✏️ Topic changed** in the sidebar lists everything you've moved. Collages and counts update right away. To save the changes into SQLite, click **Export progress**, put the file in `data/`, then run `python pipeline/import_progress.py data/ig_ideas_progress_*.json`. `run.sh` imports the newest progress file automatically. The posts get `topic_source='manual'`, so your corrections take priority over the models.
- Filter by status, topic, starred, Drone & Robotics, collection, has-notes and your own tags.
- Search covers captions, creators, notes, tags and the text read from images.
- Statuses: 💡 Idea · 📌 To follow up (with a due date) · 🚧 In progress · ✅ Done · 🗑 Dismissed
- 🎲 **Random idea** picks an untriaged post from the current view.
- Every card shows the original post URL with a copy button. Posts labelled by vision also show a "👁 From image" box.

Your progress is stored in the browser's `localStorage`, keyed by shortcode, so it survives rebuilds of the HTML. Use **Export progress** to back it up or move it to another browser, and **Export filtered CSV** for spreadsheets.

## Database

`data/instagram_saved.db`. See `pipeline/schema.sql`.

| Table / view | Contents |
|---|---|
| `posts` | One row per post: url, creator, caption, date, type, topic, Drone & Robotics flag, vision fields |
| `topics` | id, name, top keywords (ids ≥ 100 were added by the vision pass) |
| `collections`, `post_collections` | Collections and which posts are in them |
| `progress` | Status, star, tags, due date, notes (empty until you import your progress) |
| `posts_fts` | FTS5 full-text index over creator and caption |
| `v_posts` | Everything joined together. Start here. |

```sql
SELECT topic, count(*) FROM v_posts GROUP BY topic ORDER BY 2 DESC;
SELECT url, creator, caption FROM v_posts WHERE drone_robotics = 1;
SELECT p.url FROM posts_fts f JOIN posts p USING (shortcode) WHERE posts_fts MATCH 'esp32 OR arduino';
SELECT url, topic, vision_description FROM v_posts WHERE topic_source = 'vision';
```

## Project layout

```
scripts/            Node: Chrome DevTools Protocol export + media download
  lib/cdp.mjs         tiny CDP client + in-page Instagram API helper
  export_saved.mjs    all saved posts -> data/all_saved.json
  fetch_media.mjs     images/videos for a list of shortcodes (vision pass)
  fetch_thumbs.mjs    one thumbnail per post -> data/thumbs/ (topic collages, cards, Kanban)
  cdp_eval.mjs        debug: run JS in a tab of the debug Chrome
  screenshot.mjs      debug: screenshot a tab of the debug Chrome
pipeline/           Python: database, topics, vision prep/merge, dashboard
  common.py           paths, stop words, Drone & Robotics regexes
  schema.sql          SQLite schema
  build_db.py         export -> SQLite (+ NMF topics, FTS)
  make_sheets.py      list uncaptioned posts / build contact sheets + batches
  merge_vision.py     apply vision labels
  import_progress.py  dashboard progress export (status, notes, topic changes) -> SQLite
  build_dashboard.py  SQLite -> single-file HTML
dashboard/template.html
vision/INSTRUCTIONS.md  labelling brief for the vision model
config/topics.json      topic id -> label (edit for your data)
data/                   all personal output (git-ignored)
```

Set `IG_DATA_DIR` to keep data somewhere other than `./data`, and `CDP_URL` if Chrome isn't on `127.0.0.1:9222`.

## Privacy & terms

- `data/`, `*.db`, generated dashboards, progress exports and `config/collections.json` are git-ignored. **Never commit your export.** It contains other people's content and your saved-post history.
- The scripts call the same private web endpoints that instagram.com uses, and only for your own account. They're slow and paced on purpose. Automated access may conflict with Instagram's Terms of Use, so use this at your own risk for personal backup and organisation.
- Instagram can change or remove these endpoints at any time. For example, `/api/v1/collections/list/` already returns 404, which is why collection membership comes from each post's `saved_collection_ids`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Chrome not reachable at http://127.0.0.1:9222` | The debug Chrome was closed. Start it again with the command in step 1. |
| `No open tab whose URL contains "instagram.com"` | Open instagram.com in the debug Chrome. |
| HTTP 401/403 or HTML responses | The session expired. Log in again in the debug Chrome. |
| Export stops early | It shouldn't, because there is no page cap. Check the `END page … more_available=false` line. |
| `UnicodeEncodeError` on Windows | Already handled in `common.py`. If you see it, run with `PYTHONIOENCODING=utf-8`. |
