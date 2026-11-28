from PIL import Image
SCR = r"C:\Users\Admin\AppData\Local\Temp\claude\d5c3432d1ee7bdd2\e5cf3db2-d834-4779-9aa3-eea92d595bd1\scratchpad"
d = open(r"D:\viethoagame\work\ds2_ishimura_sans_bold.tg4d", "rb").read()
img = Image.frombytes("RGBA", (512, 512), d[:512 * 512], "bcn", 3)
print(img.size, "alpha extrema", img.getchannel("A").getextrema(), "rgb extrema", [img.getchannel(c).getextrema() for c in "RGB"])
# show alpha as white-on-black plus RGB over checker for visibility
a = img.getchannel("A").convert("RGB")
a.save(SCR + r"\ds2_ishimura_alpha.png")
img.convert("RGB").save(SCR + r"\ds2_ishimura_rgb.png")
print("saved")
