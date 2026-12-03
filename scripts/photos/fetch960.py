# Качает сразу 960px для первых N кандидатов (один запрос на фото — Wikimedia сильно ограничивает частоту),
# превью для контактного листа делает локально. python3 fetch960.py OUTDIR [N]
import json, os, re, sys, time, io, urllib.request, urllib.error
from PIL import Image
OUT = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 2
os.makedirs(OUT + '/big', exist_ok=True)
UA = {'User-Agent': 'DealiciousRecipeApp/1.0 (personal recipe app; contact via GitHub danylkutnii-svg)'}
cand = json.load(open(OUT + '/cand.json'))
picks = json.load(open(OUT + '/picks.json')) if os.path.exists(OUT + '/picks.json') else {}
todo = [(k, i) for i in range(N) for k, v in cand.items() if i < len(v)]
todo.sort(key=lambda x: (x[0] in picks, x[1]))  # сначала ещё не отобранные
if os.path.exists(OUT + '/todo.txt'):  # явный список «ключ:номер»
    todo = [(l.split(':')[0], int(l.split(':')[1])) for l in open(OUT + '/todo.txt').read().split() if l.split(':')[0] in cand and int(l.split(':')[1]) < len(cand[l.split(':')[0]])]
for k, i in todo:
    fn = f'{OUT}/big/{k}_{i}.jpg'
    if os.path.exists(fn): continue
    url = re.sub(r'/\d+px-', '/960px-', cand[k][i]['thumb'])
    for t in range(12):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r: b = r.read()
            open(fn, 'wb').write(b)
            th = f'{OUT}/thumbs/{k}_{i}.jpg'
            if not os.path.exists(th):
                im = Image.open(io.BytesIO(b)).convert('RGB'); im.thumbnail((330, 330)); im.save(th, quality=80)
            print('ok', k, i, flush=True); time.sleep(4); break
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(int(e.headers.get('Retry-After') or 10) + 2); continue
            print('err', k, i, e.code, flush=True); break
        except Exception as e:
            time.sleep(5)
print('done', flush=True)
