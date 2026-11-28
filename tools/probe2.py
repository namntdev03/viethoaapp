import UnityPy, collections

GAME = r"D:\Steam\steamapps\common\Leaf it Alone\Leaf it Alone_Data"
env = UnityPy.load(GAME + r"\resources.assets")
print("unity version:", [f.unity_version for f in env.files.values()] if hasattr(env, "files") else "?")
cnt = collections.Counter(o.type.name for o in env.objects)
print(cnt.most_common(15))

TARGET = 38484784
best = None
for o in env.objects:
    if o.byte_start <= TARGET < o.byte_start + o.byte_size:
        best = o
print("object containing I2Languages string:", best and (best.path_id, best.type.name, best.byte_start, best.byte_size))

for o in env.objects:
    if o.type.name == "MonoBehaviour":
        try:
            t = o.read_typetree()
            print("MB", o.path_id, o.byte_size, t.get("m_Name"), list(t.keys())[:6])
        except Exception as e:
            print("MB", o.path_id, o.byte_size, "ERR", type(e).__name__, str(e)[:120])
