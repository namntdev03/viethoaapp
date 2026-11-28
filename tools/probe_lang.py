import re
GAME = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data"
b = open(GAME + r"\il2cpp_data\Metadata\global-metadata.dat", "rb").read()
seen = set()
for m in re.finditer(rb"[\x20-\x7e]{3,120}", b):
    s = m.group().decode()
    if re.search(r"Language|Locale|Localiz|CurrentCulture|SetLanguage|GetAllLanguages", s) and s not in seen:
        seen.add(s)
for s in sorted(seen):
    if len(s) < 90 and not s.startswith(("Determ", "Indic", "Whether")):
        print(s)
