# Ищет на Wikimedia Commons кандидатов для каждого вида блюда и качает превью 330px.
# python3 candidates.py OUTDIR  → OUTDIR/cand.json, OUTDIR/thumbs/<key>_<i>.jpg
import json, os, re, sys, time, urllib.parse, urllib.request, html
from photomap import Q

OUT = sys.argv[1]; os.makedirs(OUT + '/thumbs', exist_ok=True)
UA = {'User-Agent': 'DealiciousRecipeApp/1.0 (personal recipe app; contact via GitHub danylkutnii-svg)'}
API = 'https://commons.wikimedia.org/w/api.php'
BAD = re.compile(r'map|logo|menu|sign|packag|label|store|shop|market|interior|book|poster|stamp|drawing|illustr|diagram|board|recipe card|'
                 r'advert|screenshot|museum|festival|people|woman|man |girl|boy|chef|kitchen|factory|street|statue|plant|field|tree|flower|seed|raw|'
                 r'package|wrapper|can |tin |box|bottle|jar|cup of|coffee', re.I)

def get(url, binary=False, tries=10):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                d = r.read(); return d if binary else json.loads(d)
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(int(e.headers.get('Retry-After') or 10) + 1 + i * 3); continue
            raise
        except Exception:
            time.sleep(3)
    return None

def search(q, n):
    p = dict(action='query', format='json', generator='search', gsrsearch=q + ' filetype:bitmap', gsrnamespace=6, gsrlimit=25,
             prop='imageinfo', iiprop='url|size|mime|extmetadata', iiurlwidth=330)
    d = get(API + '?' + urllib.parse.urlencode(p))
    if not d or 'query' not in d: return []
    pages = sorted(d['query']['pages'].values(), key=lambda x: x.get('index', 99))
    out = []
    for pg in pages:
        ii = (pg.get('imageinfo') or [{}])[0]; w, h = ii.get('width', 0), ii.get('height', 1)
        t = pg['title']; m = ii.get('extmetadata', {})
        lic = m.get('LicenseShortName', {}).get('value', '')
        if ii.get('mime') != 'image/jpeg' or w < 1000 or not (1.05 <= w / h <= 1.9) or BAD.search(t): continue
        if not re.search(r'CC0|CC BY|Public domain|PD', lic, re.I) or re.search(r'NC|ND', lic): continue
        artist = re.sub(r'<[^>]+>', '', html.unescape(m.get('Artist', {}).get('value', ''))).strip()[:80]
        out.append(dict(title=t, thumb=re.sub(r'^https://thumb\.wikimedia\.org/', 'https://upload.wikimedia.org/', ii['thumburl']).split('?')[0], url=ii['url'], page=ii.get('descriptionurl'), w=w, h=h, lic=lic, artist=artist))
        if len(out) >= n: break
    return out

cf = OUT + '/cand.json'
cand = json.load(open(cf)) if os.path.exists(cf) else {}
for key, q in Q.items():
    if key in cand: continue
    res = search(q, 4); time.sleep(0.5)
    if len(res) < 3:
        res += [x for x in search(q.split()[0] + ' food', 4) if x['title'] not in {y['title'] for y in res}][:4 - len(res)]; time.sleep(1.5)
    cand[key] = res; json.dump(cand, open(cf, 'w'), ensure_ascii=False, indent=0)
    print(key, len(res), flush=True)
print('searched', flush=True)
# второй проход: превью, медленно и с паузой при 429
for key, res in cand.items():
    for i, c in enumerate(res):
        fn = f'{OUT}/thumbs/{key}_{i}.jpg'
        if os.path.exists(fn): continue
        b = get(c['thumb'], binary=True)
        if b: open(fn, 'wb').write(b)
        time.sleep(0.7)
    print('thumbs', key, flush=True)
print('done')
