# Контактный лист кандидатов: python3 sheet.py OUTDIR key1 key2 ... → OUTDIR/sheet_<first>.jpg
import json, os, sys
from PIL import Image, ImageDraw
OUT = sys.argv[1]; keys = sys.argv[2:]
W, H = 240, 160
img = Image.new('RGB', (W * 4 + 120, H * len(keys)), 'white'); d = ImageDraw.Draw(img)
for r, k in enumerate(keys):
    d.text((4, r * H + 70), k[:16], fill='black')
    for i in range(4):
        fn = f'{OUT}/thumbs/{k}_{i}.jpg'
        if not os.path.exists(fn): continue
        t = Image.open(fn).convert('RGB'); t.thumbnail((W - 6, H - 6))
        img.paste(t, (120 + i * W, r * H)); d.text((124 + i * W, r * H + 2), str(i), fill='yellow')
img.save(f'{OUT}/sheet_{keys[0]}.jpg', quality=80); print(f'{OUT}/sheet_{keys[0]}.jpg')
