#!/usr/bin/env python3
"""Добавляет новые рецепты в recipes.json.
Запуск: python3 add_recipes.py DATA_DIR NEW_RECIPES.txt OUT_DIR
Формат строки (рецепт на 2 порции, граммы):
Название | эмодзи | pp или tasty | b,l,d,s | минуты | key:граммы key:граммы ... | Шаг 1. / Шаг 2. / Шаг 3.
key — только ключи из catalog.json (items). Строки на # игнорируются. Дубли по названию пропускаются.
"""
import json, sys, os, hashlib
DATA, SRC, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
C = json.load(open(os.path.join(DATA, 'catalog.json')))['items']
recipes = json.load(open(os.path.join(DATA, 'recipes.json')))
names = {r['n'].lower() for r in recipes}
PORK = {'mince', 'porkfil', 'schnitzel', 'gyros', 'bacon', 'sausage', 'ham', 'salami'}
MEAT = PORK | {'chicken', 'chthigh', 'chmini', 'turkey', 'beefmince', 'beef'}
FISH = {'salmon', 'fishwhite', 'tuna', 'shrimp', 'fishsticks'}
HUES = {'pp': [150, 170, 120, 190, 95], 'tasty': [25, 35, 12, 45, 340]}
added, errs = 0, []
for ln, line in enumerate(open(SRC, encoding='utf8'), 1):
    line = line.strip()
    if not line or line.startswith('#'): continue
    parts = [x.strip() for x in line.split('|')]
    if len(parts) != 7: errs.append(f'{ln}: нужно 7 частей, есть {len(parts)}'); continue
    name, emoji, style, meals, mins, ing, steps = parts
    if name.lower() in names: errs.append(f'{ln}: уже есть «{name}»'); continue
    if style not in HUES: errs.append(f'{ln}: стиль {style}'); continue
    items, bad = [], False
    for tok in ing.split():
        k, g = tok.split(':')
        if k not in C: errs.append(f'{ln}: нет в каталоге {k}'); bad = True; continue
        items.append([k, float(g)])
    if bad or not items: continue
    tot = lambda f: sum(C[k][f] * g / 100 for k, g in items) / 2
    kcal, pr, fat, carb = tot('kc'), tot('p'), tot('f'), tot('c')
    y = 4 if kcal > 950 else 2
    kcal, pr, fat, carb = (v * 2 / y for v in (kcal, pr, fat, carb))
    keys = {k for k, _ in items}
    tags = (['pork'] if keys & PORK else []) + (['fish'] if keys & FISH else []) + (['veg'] if not keys & (MEAT | FISH) else [])
    if pr >= 30 or (pr * 4 / max(kcal, 1) >= 0.3 and pr >= 20): tags.append('protein')
    rid = 'r' + hashlib.md5(name.encode()).hexdigest()[:7]
    recipes.append(dict(id=rid, n=name, e=emoji, s=style, m=meals.split(','), t=int(mins), i=items,
                        st=[x.strip() for x in steps.split(' / ')], y=y, k=round(kcal), p=round(pr), f=round(fat), c=round(carb),
                        tg=tags, h=HUES[style][int(rid[1:3], 16) % 5]))
    names.add(name.lower()); added += 1
os.makedirs(OUT, exist_ok=True)
json.dump(recipes, open(os.path.join(OUT, 'recipes.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print('added', added, 'total', len(recipes)); print('\n'.join(errs))
