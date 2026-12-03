import json, re, sys, os, hashlib
sys.path.insert(0, os.path.dirname(__file__))
from catalog import C, SECTIONS
D = os.path.dirname(__file__)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data')
os.makedirs(OUT, exist_ok=True)

PORK = {'pelmeni', 'porkbelly', 'chorizo', 'mince', 'porkfil', 'schnitzel', 'gyros', 'bacon', 'sausage', 'ham', 'salami'}
MEAT = PORK | {'chicken', 'chthigh', 'chmini', 'turkey', 'beefmince', 'beef', 'duck', 'lamb', 'steak', 'liver', 'nuggets'}
FISH = {'salmon', 'fishwhite', 'tuna', 'shrimp', 'fishsticks', 'mussels', 'herring'}
HUES = {'pp': [150, 170, 120, 190, 95], 'tasty': [25, 35, 12, 45, 340]}

recipes, seen, errs = [], set(), []
# Подробные шаги поверх исходных: steps_*.txt, строки «название | шаг / шаг»
STEPS = {}
for fn in sorted(os.listdir(D)):
    if fn.startswith('steps_') and fn.endswith('.txt'):
        for line in open(os.path.join(D, fn), encoding='utf8'):
            line = line.strip()
            if not line or line.startswith('#'): continue
            nm, st = line.split('|', 1); STEPS[nm.strip()] = st.strip()
for fn in ['r%d.txt' % i for i in range(1, 13)]:
    p = os.path.join(D, fn)
    if not os.path.exists(p): continue
    for ln, line in enumerate(open(p, encoding='utf8'), 1):
        line = line.strip()
        if not line or line.startswith('#'): continue
        parts = [x.strip() for x in line.split('|')]
        if len(parts) not in (7, 8): errs.append(f'{fn}:{ln} parts={len(parts)}'); continue
        lv = int(parts.pop()) if len(parts) == 8 else 0
        name, emoji, style, meals, mins, ing, steps = parts
        steps = STEPS.pop(name, steps)
        if name in seen: errs.append(f'dup {name}'); continue
        seen.add(name)
        items = []
        for tok in ing.split():
            k, g = tok.split(':')
            if k not in C: errs.append(f'{fn}:{ln} unknown {k}'); continue
            items.append([k, float(g)])
        kcal = sum(C[k][3] * g / 100 for k, g in items) / 2
        pr = sum(C[k][4] * g / 100 for k, g in items) / 2
        fat = sum(C[k][5] * g / 100 for k, g in items) / 2
        carb = sum(C[k][6] * g / 100 for k, g in items) / 2
        y = 4 if kcal > 950 else 2
        kcal, pr, fat, carb = kcal * 2 / y, pr * 2 / y, fat * 2 / y, carb * 2 / y
        keys = {k for k, _ in items}
        tags = []
        if keys & PORK: tags.append('pork')
        if keys & FISH: tags.append('fish')
        if not keys & (MEAT | FISH): tags.append('veg')
        if pr >= 30 or (pr * 4 / max(kcal, 1) >= 0.3 and pr >= 20): tags.append('protein')
        rid = 'r' + hashlib.md5(name.encode()).hexdigest()[:7]
        h = HUES[style][int(rid[1:3], 16) % 5]
        recipes.append(dict(id=rid, n=name, e=emoji, s=style, m=meals.split(','), t=int(mins), i=items,
            st=[x.strip() for x in steps.split(' / ')], y=y, k=round(kcal), p=round(pr), f=round(fat), c=round(carb), tg=tags, h=h))
        if lv: recipes[-1]['lv'] = lv

errs += [f'steps for unknown recipe: {n}' for n in STEPS]
print('recipes', len(recipes), 'errors', len(errs)); print('\n'.join(errs[:40]))
from collections import Counter
print(Counter(r['s'] for r in recipes), Counter(m for r in recipes for m in r['m']))
print('kcal range', min(r['k'] for r in recipes), max(r['k'] for r in recipes))
for r in sorted(recipes, key=lambda r: r['k'])[:5] + sorted(recipes, key=lambda r: -r['k'])[:8]:
    print(r['k'], r['p'], r['n'])

cat = {k: dict(de=v[0], ru=v[1], sec=v[2], kc=v[3], p=v[4], f=v[5], c=v[6], pk=v[7], pack=v[8], pc=v[9], keep=v[10]) for k, v in C.items()}
json.dump(dict(items=cat, sections=SECTIONS), open(f'{OUT}/catalog.json', 'w'), ensure_ascii=False, separators=(',', ':'))
RP = f'{OUT}/recipe_photos.json'  # фото блюд с Wikimedia Commons (scripts/photos/finalize.py)
if os.path.exists(RP):
    rp = json.load(open(RP))
    for r in recipes:
        if r['id'] in rp: r['ph'] = rp[r['id']]
json.dump(recipes, open(f'{OUT}/recipes.json', 'w'), ensure_ascii=False, separators=(',', ':'))

for f in os.listdir(OUT): print(f, os.path.getsize(f'{OUT}/{f}'))
