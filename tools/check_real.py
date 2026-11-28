import sys
sys.path.insert(0, r"D:\viethoagame\app")
import engine
g = engine.find_game()
print("found game:", g)
st = engine.status(g)
print("state:", st["state"], "|", st["detail"], "| steam build:", st["build"], "| running:", engine.is_game_running())
print("state dir:", engine.STATE_DIR, "| backup exists:", __import__("os").path.exists(engine.BACKUP_DIR))
