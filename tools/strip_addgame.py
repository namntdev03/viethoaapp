import re
d = r"D:\viethoagame\app\web"
js = open(d + r"\app.js", encoding="utf-8").read()
a = js.index("// ------------------------------------------------------------- add-game dialog")
b = js.index("// ---------------------------------------------------------------- lifecycle")
js = js[:a] + js[b:]
open(d + r"\app.js", "w", encoding="utf-8").write(js)

h = open(d + r"\index.html", encoding="utf-8").read()
h = re.sub(r"\n    <button class=\"btn btn-soft add-btn\" id=\"addGameBtn\".*?</button>", "", h, flags=re.S)
h = re.sub(r"\n<dialog id=\"addDlg\".*?</dialog>\n", "\n", h, flags=re.S)
h = h.replace("<h1>Chưa có game nào</h1>\n      <p>Bấm “Thêm game” để bắt đầu.</p>", "<h1>Chưa có game nào</h1>\n      <p>Không tìm thấy hồ sơ game trong thư mục games.</p>")
open(d + r"\index.html", "w", encoding="utf-8").write(h)

c = open(d + r"\app.css", encoding="utf-8").read()
c = c.replace(".add-btn { width: 100%; }\n", "")
open(d + r"\app.css", "w", encoding="utf-8").write(c)

for name, txt in (("js", js), ("html", h), ("css", c)):
    left = [l.strip()[:90] for l in txt.splitlines() if re.search(r"addGame|addDlg|add-btn|addForm|addPick|addProbe|Thêm game|A\.probe", l)]
    print(name, "leftovers:", left)
