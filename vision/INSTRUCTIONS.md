Vision classification instructions (all batches)

Your input JSON file (named in your goal) is a list of Instagram saved posts that had no usable caption.
Each item has: sc (shortcode), image (local JPG: contact sheet of up to 4 video frames or carousel slides, or one image),
kind, creator, caption (may be empty/hashtags), alt (Instagram auto alt-text), duration.

For EVERY item, in order:
1. vision_analyze(image_url=<image>, question="Describe what this Instagram post is about in 1-2 sentences, transcribe key on-screen text, and say if it is an ad/product promo.")
   You may call vision_analyze for several items in parallel in one turn (up to ~6 at a time).
2. Pick a topic. It MUST be exactly one of these existing names when one fits:
   Startups & VC | Used cars (ID) | Property Jakarta | Open-source projects | Data science | Indonesian tips & business |
   Mercedes/BMW (ID) | Cybersecurity & OSINT | Startup ideas | Claude & prompting | Robotics & DIY electronics |
   Family & parenting | Quant trading & finance | Classic Land Rover & cars | Satire (doggieteaches) | Travel & resorts |
   RAG & AI agents | Jakarta cafes & spots | E-bikes | Business buying & guides | OSINT/security (Spanish) |
   Drones & defense | Viral reels | Local LLMs & GPUs | GitHub repos
   Only if none fits, use one of: Ads & products | Humor & entertainment | Health & fitness | Food & drink |
   News & politics | Religion & spirituality | Education & learning | Music & dance | Art & design | Other
   Hints: AI models/GPU/hardware -> Local LLMs & GPUs; agents/automation -> RAG & AI agents; prompting/ChatGPT tips ->
   Claude & prompting; dev tools/repos -> GitHub repos or Open-source projects. Property anywhere -> Property Jakarta.
   Cars for sale -> Used cars (ID). Funny reels -> Viral reels or Humor & entertainment. Ads: pick the subject topic if
   it clearly fits one above (e.g. GPU cloud ad -> Local LLMs & GPUs), else Ads & products; always set is_ad.
3. Immediately append ONE JSON line for the item to your output .jsonl file (named in your goal), using write tools
   (read the file and rewrite it with the new line appended, or use the terminal with a heredoc-free method such as
   python -I on a small script file you write in a scratch folder outside the repo). Fields:
   {"sc": "...", "topic": "...", "confidence": "high|medium|low", "is_ad": true/false,
    "description": "1-2 sentences", "onscreen_text": "key text, <=200 chars", "drone_robotics": true/false}
   Batching: you may append several lines at once after a group of parallel vision calls.

Resume: if the output file already has lines, skip those shortcodes. Never skip an item; if an image fails, write
topic "Other", confidence "low", description "image unreadable". Write in English.
Finish by verifying the output line count equals the number of input items; reply with counts per topic.
