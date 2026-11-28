import re
h = r"D:\viethoagame\app\web\index.html"
s = open(h, encoding="utf-8").read()
s = re.sub(r"\n      <!-- ===== Trình sửa bản dịch ===== -->.*?\n    </section>\n  </main>", "\n    </section>\n  </main>", s, flags=re.S)
s = re.sub(r"\n                <div class=\"summary-actions\">.*?</div>", "", s, flags=re.S)
open(h, "w", encoding="utf-8").write(s)

c = r"D:\viethoagame\app\web\app.css"
t = open(c, encoding="utf-8").read()
a = t.index("/* ---------- editor ---------- */")
b = t.index("/* ---------- dialogs / toasts ---------- */")
t = t[:a] + t[b:]
t = t.replace(".summary-actions { margin-top: 14px; }\n", "")
t = re.sub(r"@media \(max-width: 1100px\)[^\n]*\n", "", t)
t = t.replace("  .hero-body, .body, #editorView { padding-left: 16px; padding-right: 16px; }", "  .hero-body, .body { padding-left: 16px; padding-right: 16px; }")
t = re.sub(r"  \.grid-head, \.row-item \{[^\n]*\n  \.grid-head span:nth-child\(2\)[^\n]*\n", "", t)
open(c, "w", encoding="utf-8").write(t)
print("editorView" in s, "Chỉnh sửa" in s, "grid-head" in t, "viewport" in t)
