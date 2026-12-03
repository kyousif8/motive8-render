"""Print how many more renders the TikTok pipeline can absorb: free Buffer spots minus videos already waiting."""
import os, sys
import buffer_post as bp

key = os.environ.get("BUFFER_API_KEY", "").strip()
if not key:
    print("ROOM 0 (no BUFFER_API_KEY)")
    sys.exit(0)
try:
    queued = bp.queue_count(key)
    waiting = len(bp.manual_items()) + len(bp.backlog_items())
except Exception as e:
    print(f"::warning::Could not read Buffer queue ({e}); not dispatching this time.")
    print("ROOM 0")
    sys.exit(0)
room = bp.QUEUE_LIMIT - queued - waiting
print(f"Buffer TikTok queue {queued}/{bp.QUEUE_LIMIT}, {waiting} waiting -> room for {room} more render(s)")
print(f"ROOM {max(room, 0)}")
