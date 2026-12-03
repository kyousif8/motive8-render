"""Move videos from the waiting line (backlog release / waiting folder) into free Buffer TikTok queue spots."""
import os, sys
import buffer_post as bp

key = os.environ.get("BUFFER_API_KEY", "").strip()
if not key:
    print("No BUFFER_API_KEY; nothing to drain.")
    sys.exit(0)
try:
    room = bp.QUEUE_LIMIT - bp.queue_count(key)
    waiting = bp.manual_items() + bp.backlog_items()
    print(f"Queue has {room} free spot(s); {len(waiting)} video(s) waiting.")
    for name, item in waiting[:max(room, 0)]:
        if bp.post(key, item["file"], item["caption"], item.get("url")):
            bp.remove_waiting(name)
        else:
            print(f"{item['file']} stays in the waiting line.")
            break
except Exception as e:
    print(f"::warning::Drain step error: {e}")
