import re
p = r"D:\viethoagame\app\web\app.js"
s = open(p, encoding="utf-8").read()

a = s.index("// ------------------------------------------------------------------ editor")
b = s.index("// ------------------------------------------------------------- game select")
s = s[:a] + s[b:]

a = s.index("let qTimer;")
m = "document.addEventListener('visibilitychange', () => { if (document.hidden) flush(); });\n"
b = s.index(m) + len(m)
s = s[:a] + s[b:]

# click-handler cases that belonged to the editor
for case in ("open-editor", "close-editor", "copy-en", "prev", "next", "next-todo"):
    s = re.sub(r"\n    case '%s':[^\n]*" % re.escape(case), "", s)

s = s.replace("  if (gi) { if (S.view === 'editor') await showOverview(); return selectGame(gi.dataset.id); }",
              "  if (gi) return selectGame(gi.dataset.id);")
s = s.replace("  const row = e.target.closest('.row-item');\n  if (row) return select(Number(row.dataset.i), true);\n", "")
s = s.replace("  await flush();\n", "")
s = s.replace(" && S.view === 'overview'", "")
s = s.replace("if (S.view === 'overview') renderOverview();", "renderOverview();")
s = s.replace("if (S.id === g.id && S.view === 'overview') renderOverview();", "if (S.id === g.id) renderOverview();")
s = s.replace("  S.id = id; S.str = null; S.strFor = null; S.sel = -1; S.dirty = {};\n", "  S.id = id;\n")
s = s.replace("  S.view = 'overview'; $('#editorView').hidden = true; $('#overview').hidden = false;\n", "")
s = s.replace("  str: null, strFor: null, filter: 'all', group: '', q: '', filtered: [], sel: -1,\n  dirty: {}, saveTimer: null,\n", "")
s = s.replace("games: [], status: {}, id: null, view: 'overview', summary: {}, art: {},", "games: [], status: {}, id: null, summary: {}, art: {},")
s = s.replace("const ROW_H = 58;                                  // keep in sync with --row-h\n", "")
s = s.replace("    await loadGames(r.id); toast('Đã thêm game. Bấm “Chỉnh sửa bản dịch” để bắt đầu dịch.');",
              "    await loadGames(r.id); toast('Đã thêm game.');")
open(p, "w", encoding="utf-8").write(s)

left = [m.group(0) for m in re.finditer(r".*(S\.str|S\.view|flush|showEditor|showOverview|S\.dirty|S\.sel|editorView|ROW_H|viewport|inspector|strSearch|TAGS).*", s)]
print("leftover references:", len(left))
for l in left: print("  ", l.strip()[:140])
