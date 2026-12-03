# Качает выбранные фото (960px), делает webp 800/400, пишет data/photos.json (авторы и лицензии)
# и data/recipe_photos.json (id рецепта → фото); build.py подхватывает его в recipes.json.
# python3 finalize.py CANDDIR   (CANDDIR/cand.json + CANDDIR/picks.json)
import json, os, sys, io, re, time, zlib
sys.path.insert(0, os.path.dirname(__file__))
from photomap import key_for
import urllib.request, urllib.error
UA = {'User-Agent': 'DealiciousRecipeApp/1.0 (personal recipe app; contact via GitHub danylkutnii-svg)'}
def get(url, binary=True, tries=10):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(int(e.headers.get('Retry-After') or 10) + 1 + i * 3); continue
            raise
        except Exception: time.sleep(3)
from PIL import Image

D = sys.argv[1]; ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
cand = json.load(open(D + '/cand.json')); picks = json.load(open(D + '/picks.json'))
IMG = ROOT + '/img/dish'; os.makedirs(IMG, exist_ok=True)
credits = {}
for key, idx in picks.items():
    if not idx: continue
    for n, i in enumerate(idx):
        c = cand[key][i]; base = f'img/dish/{key}_{n}'
        if not os.path.exists(f'{ROOT}/{base}.webp'):
            big = f'{D}/big/{key}_{i}.jpg'
            url = re.sub(r'/\d+px-', '/960px-', c['thumb'])
            b = open(big, 'rb').read() if os.path.exists(big) else get(url, binary=True)
            if not b: print('FAIL', key, n); continue
            im = Image.open(io.BytesIO(b)).convert('RGB')
            w, h = im.size; t = 4 / 3  # кадрируем к 4:3 по центру
            if w / h > t: nw = int(h * t); im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
            elif w / h < t: nh = int(w / t); im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
            im.resize((800, 600), Image.LANCZOS).save(f'{ROOT}/{base}.webp', 'WEBP', quality=72, method=6)
            im.resize((400, 300), Image.LANCZOS).save(f'{ROOT}/{base}_s.webp', 'WEBP', quality=68, method=6)
            time.sleep(0.7)
        credits[base] = dict(a=c['artist'] or 'автор не указан', l=c['lic'], u=c['page'])
        print(key, n)
json.dump(credits, open(ROOT + '/data/photos.json', 'w'), ensure_ascii=False, separators=(',', ':'))
# если для вида блюда нет хорошего фото — берём похожее
FALLBACK = dict(chickensalad='salad', tunasalad='salad', creamsoup='pumpkinsoup', pelmenisoup='pelmeni', eggs='friedeggs', scrambled='friedeggs',
                omelette='frittata', noodles='lagman', pestopasta='carbonara', creamypasta='carbonara', gnocchi='carbonara', porkbelly='pork', steak='wellington',
                fishcakes='kotlety', cordonbleu='schnitzel', shawarma='gyros', eggplant='moussaka', stuffedpeppers='golubtsy', energyballs='fruit',
                chiapudding='yogurtbowl', granola='yogurtbowl', yogurtbowl='fruit', pancakes='oladyi', tiramisu='pannacotta', plov='friedrice',
                padthai='lagman', beans='chili', cauliflower='vegetables', rice='friedrice', friedpotatoes='wedges', gratin='mashed', camembert='halloumi', pasta='bolognese', tabaka='roastchicken', cabbage='golubtsy', zapekanka='cheesecake', carrotcake='bananabread', tzatziki='greeksalad', hummus='falafel')
recs = json.load(open(ROOT + '/data/recipes.json')); rp = {}
for r in recs:
    k = key_for(r['n'])
    for _ in range(3):
        if any(b.rsplit('_', 1)[0] == f'img/dish/{k}' for b in credits): break
        k = FALLBACK.get(k, k)
    vs = [b for b in credits if b.rsplit('_', 1)[0] == f'img/dish/{k}']
    if vs: rp[r['id']] = sorted(vs)[zlib.crc32(r['id'].encode()) % len(vs)]
json.dump(rp, open(ROOT + '/data/recipe_photos.json', 'w'), ensure_ascii=False, indent=0)
print('photos', len(credits), 'recipes with photo', len(rp), 'of', len(recs))
