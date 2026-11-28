"""Background tasks (install / restore) with a streamed log."""
import itertools
import threading
import time
import traceback

_ids = itertools.count(1)
_tasks = {}
_lock = threading.Lock()


class Task:
    def __init__(self, game_id, kind):
        self.id = next(_ids)
        self.game_id = game_id
        self.kind = kind
        self.logs = []
        self.state = "running"          # running | done | error
        self.error = ""
        self.started = time.time()
        self.finished = None

    def log(self, msg):
        self.logs.append(str(msg))

    def snapshot(self, since=0):
        return {"id": self.id, "game": self.game_id, "kind": self.kind, "state": self.state,
                "error": self.error, "logs": self.logs[since:], "next": len(self.logs)}


def start(game_id, kind, fn, on_finish=None):
    """fn(log) runs in a thread. Only one running task per game."""
    from .plugins import PatchError
    with _lock:
        for t in _tasks.values():
            if t.game_id == game_id and t.state == "running":
                raise PatchError("Đang có một tác vụ khác chạy cho game này.")
        t = Task(game_id, kind)
        _tasks[t.id] = t

    def run():
        try:
            fn(t.log)
            t.state = "done"
        except PatchError as e:
            t.error = str(e)
            t.log("Lỗi: " + t.error)
            t.state = "error"
        except Exception as e:      # noqa: BLE001
            t.error = f"Lỗi không mong đợi: {e}"
            t.log(traceback.format_exc())
            t.state = "error"
        finally:
            t.finished = time.time()
            if on_finish:
                try:
                    on_finish()
                except Exception:   # noqa: BLE001
                    pass
    threading.Thread(target=run, daemon=True).start()
    return t


def get(tid):
    return _tasks.get(tid)


def any_running():
    return any(t.state == "running" for t in _tasks.values())


def running(game_id):
    return any(t.state == "running" and t.game_id == game_id for t in list(_tasks.values()))
