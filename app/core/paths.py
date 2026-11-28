"""Shared locations."""
import os

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.join(APP_DIR, "web")
BUILTIN_GAMES = os.path.join(APP_DIR, "games")
STATE_ROOT = os.path.join(os.environ.get("LOCALAPPDATA", APP_DIR), "VietHoaManager")
USER_GAMES = os.path.join(STATE_ROOT, "games")
CONFIG_PATH = os.path.join(STATE_ROOT, "config.json")
SERVER_INFO = os.path.join(STATE_ROOT, "server.json")
WINDOW_PROFILE = os.path.join(STATE_ROOT, "window")
