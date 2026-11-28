import random, sys
sys.path.insert(0, r"D:\viethoagame\tools")
import ds2lib, refpack
random.seed(5)
def rt(data, cap, exact=False):
    s, used = ds2lib.compress_stream(data, 0, cap, exact)
    try:
        d = refpack.decompress(s)
    except Exception as e:
        return f"DECODE ERROR {e} (len={len(s)}, used={used})"
    ok = d == data[:used]
    return f"ok={ok} used={used}/{len(data)} stream={len(s)}/{cap} decoded={len(d)}"
cases = {
    "short text": b"hello world hello world hello world!",
    "zeros": bytes(5000),
    "text 3k": (b"The quick brown fox jumps over the lazy dog. " * 70),
    "random 2k": bytes(random.randrange(256) for _ in range(2000)),
    "mixed": bytes(random.choice([0, 0, 0, 1, 2]) for _ in range(4000)),
}
for name, data in cases.items():
    print(f"{name:12s} cap=big      ", rt(data, 10 ** 6))
    print(f"{name:12s} cap=700 exact", rt(data, 700, True))
