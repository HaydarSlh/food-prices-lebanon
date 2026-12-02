"""Render the captured proof_50_records.py output into two terminal-style PNGs."""
from PIL import Image, ImageDraw, ImageFont

SRC = "proof_output.txt"
FONT = "C:/Windows/Fonts/consola.ttf"
SIZE = 30
PAD = 34
BG = (24, 24, 27)
FG = (228, 228, 231)
HI = (134, 239, 172)   # the OK / summary lines
DIM = (161, 161, 170)  # rule lines

lines = open(SRC, encoding="utf-8").read().splitlines()

# Split on the second source banner so each image is one source.
split = next(i for i, l in enumerate(lines) if l.startswith("SOURCE 2")) - 1
blocks = {
    "proof_source1_wfp.png": lines[:split],
    "proof_source2_worldbank.png": lines[split:],
}

font = ImageFont.truetype(FONT, SIZE)
probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
cw = probe.textlength("M" * 100, font=font) / 100
lh = int(SIZE * 1.32)

for name, block in blocks.items():
    block = [l.rstrip() for l in block]
    while block and not block[-1]:
        block.pop()
    width = int(max(probe.textlength(l, font=font) for l in block)) + PAD * 2
    height = lh * len(block) + PAD * 2
    img = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(img)
    for i, line in enumerate(block):
        if set(line) == {"="}:
            color = DIM
        elif line.startswith(("OK:", "SOURCE", "Date range", "HDX resource")):
            color = HI
        else:
            color = FG
        d.text((PAD, PAD + i * lh), line, font=font, fill=color)
    img.save(name)
    print(f"{name}: {width}x{height}px, {len(block)} lines, {int(width / cw)} cols")
