import os, sys, time
sys.path.insert(0, r"D:\viethoagame\app")
from core import registry, plugins
final_install = len(sys.argv) > 1 and sys.argv[1] == "keep"
p = registry.get_profile("dead-space-2"); assert p, "profile not found"
pl = plugins.get_plugin(p); d = pl.locate(); print("locate:", d)
log = lambda s: print("  >", s)
print("status 0:", pl.status(d))
if not final_install:
    t = time.time(); pl.install(d, log); print("status after install:", pl.status(d), round(time.time() - t, 1), "s")
    t = time.time(); pl.restore(d, log); print("status after restore:", pl.status(d), round(time.time() - t, 1), "s")
pl.install(d, log); print("final status:", pl.status(d))
