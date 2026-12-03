# Параллельно с поиском качает превью для уже найденных кандидатов: python3 thumbs.py OUTDIR
import json, os, sys, time, urllib.request, urllib.error
OUT = sys.argv[1]
UA = {'User-Agent': 'DealiciousRecipeApp/1.0 (personal recipe app; contact via GitHub danylkutnii-svg)'}
def get(url):
    for i in range(10):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(int(e.headers.get('Retry-After') or 10) + 1 + i * 3); continue
            return None
        except Exception: time.sleep(3)
idle = 0
while idle < 40:
    try: cand = json.load(open(OUT + '/cand.json'))
    except Exception: time.sleep(5); continue
    got = 0
    for key, res in cand.items():
        for i, c in enumerate(res[:3]):
            fn = f'{OUT}/thumbs/{key}_{i}.jpg'
            if os.path.exists(fn): continue
            b = get(c['thumb'])
            if b: open(fn, 'wb').write(b); got += 1
            time.sleep(0.5)
    idle = 0 if got else idle + 1
    print('round', got, flush=True); time.sleep(15)
