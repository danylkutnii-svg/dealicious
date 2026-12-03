#!/usr/bin/env python3
"""Еженедельное обновление акций для приложения «Что готовим и где дешевле».
Запуск:  python3 weekly_update.py DATA_DIR OUT_DIR
  DATA_DIR — папка с текущими catalog.json, deals.json, history.json (из артефакта)
  OUT_DIR  — куда записать новые deals.json и history.json
Источники: aldi-nord.de/angebote.html, penny.de/angebote, kaufda.de/Angebote/<Produkt>.
Нужны хосты: www.aldi-nord.de, www.penny.de, www.kaufda.de (в сети окружения).
"""
import json, re, sys, os, time, html, subprocess, datetime
DATA, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
CAT = json.load(open(os.path.join(DATA, 'catalog.json')))['items']
TODAY = datetime.date.today()
WEEK_FROM, WEEK_TO = TODAY.isoformat(), (TODAY + datetime.timedelta(days=6)).isoformat()
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36'
STORE = {'ALDI Nord':'aldi','Lidl':'lidl','Kaufland':'kaufland','REWE':'rewe','Penny':'penny',
         'Netto Marken-Discount':'netto','EDEKA':'edeka','E center':'edeka','Marktkauf':'edeka'}
KW = """Haehnchenbrust Haehnchenbrustfilet Haehnchenschenkel Haehnchen Putenbrust Putenschnitzel Rinderhackfleisch Hackfleisch Hackfleisch-gemischt Rindfleisch Schweinefilet Schnitzel Gyros Lachs Lachsfilet Seelachs Thunfisch Garnelen Fischstaebchen Eier Butter Milch Joghurt Skyr Quark Frischkaese Philadelphia Huettenkaese Mozzarella Feta Hirtenkaese Gouda Parmesan Ricotta Grillkaese Sahne Schmand Kartoffeln Suesskartoffeln Reis Nudeln Spaghetti Gnocchi Haferflocken Mehl Zucker Brot Toast Tortilla Wraps Tomaten Gehackte-Tomaten Gurke Paprika Zwiebeln Knoblauch Moehren Karotten Brokkoli Blumenkohl Zucchini Champignons Spinat Salat Eisbergsalat Avocado Aepfel Bananen Orangen Clementinen Zitronen Limetten Beeren Heidelbeeren Tiefkuehlgemuese Erbsen Mais Kichererbsen Linsen Passierte-Tomaten Olivenoel Rapsoel Sonnenblumenoel Pesto Kokosmilch Erdnussbutter Walnuesse Nuesse Mandeln Wuerstchen Bacon Speck Schinken Kohlrabi Lauch Rotkohl Sauerkraut Ingwer""".split()

def get(url):
    for i in range(3):
        try:
            r = subprocess.run(['curl', '-s', '-L', '-m', '30', '-A', UA, url], capture_output=True, timeout=40)
            if r.returncode == 0 and len(r.stdout) > 3000: return r.stdout.decode('utf8', 'ignore')
        except Exception: pass
        time.sleep(2 * (i + 1))
    return ''

def num(s):
    return float(s.replace('.', '').replace(',', '.')) if re.match(r'^\d{1,3}(\.\d{3})+(,\d+)?$', s) else float(s.replace(',', '.'))

def grams(text):
    t = (text or '').replace(' ', ' ')
    m = re.search(r'(\d+)\s*x\s*(\d+(?:[.,]\d+)?)\s*-?\s*(kg|g|ml|l)\b', t, re.I)
    if m:
        n = int(m.group(1)) * num(m.group(2)); u = m.group(3).lower()
        return n * (1000 if u in ('kg', 'l') else 1)
    m = re.search(r'(\d+(?:[.,]\d+)?)\s*-?\s*(kg|g|ml|l|liter)\b', t, re.I)
    if m:
        try: n = num(m.group(1))
        except: return None
        u = m.group(2).lower()
        return n * (1000 if u in ('kg', 'l', 'liter') else 1)
    return None

def perkg(base, price, g):
    b = (base or '').replace(' ', ' ')
    m = re.search(r'(?:1\s*)?(?:kg|l|liter)\s*(?:\(ATG\)\s*)?=\s*(\d+[.,]\d+)', b, re.I) or re.search(r'(\d+[.,]\d+)\s*/\s*(?:kg|l)', b, re.I)
    if m: return float(m.group(1).replace(',', '.'))
    if price and g: return round(price / g * 1000, 2)
    return None

rows, status = [], {}
def ddmm(sec):
    m = re.search(r'(\d{1,2})-(\d{1,2})', sec)
    if not m: return WEEK_FROM
    d = datetime.date(TODAY.year, int(m.group(2)), int(m.group(1)))
    if (d - TODAY).days > 180: d = d.replace(year=TODAY.year - 1)
    if (TODAY - d).days > 180: d = d.replace(year=TODAY.year + 1)
    return d.isoformat()

# --- ALDI Nord (direct)
s = get('https://www.aldi-nord.de/angebote.html')
FOODSEC = ('Obst', 'Fleisch', 'Aktion', 'Wochenend', 'Gekuehlte', 'Haltbare', 'Snacks', 'Gourmet', 'Fisch', 'Kuehl', 'Brot', 'Molkerei')
n0 = len(rows)
for g in re.finditer(r'<div class="product-tile-grid section" id="([^"]*)"(.*?)(?=<div class="product-tile-grid section"|$)', s, re.S):
    sec, body = g.group(1), g.group(2)
    if not any(k in sec for k in FOODSEC): continue
    fr = ddmm(sec)
    for t in body.split('<div class="product-tile" ')[1:]:
        def f(p):
            m = re.search(p, t, re.S); return html.unescape(re.sub('<[^>]+>', '', m.group(1))).strip() if m else ''
        p = re.sub(r'[^\d.]', '', f(r'tag-current-price-amount">(.*?)</span>'))
        if not p: continue
        unit = f(r'tag-sales-unit">(.*?)</span>'); g_ = grams(unit); brand = f(r'data-testid="brand-name">(.*?)</p>')
        to = (datetime.date.fromisoformat(fr) + datetime.timedelta(days=5)).isoformat()
        rows.append(dict(store='aldi', brand=brand.title(), title=f(r'data-testid="product-name">(.*?)</h2>'), desc=unit, price=float(p), old=None,
                         g=g_, pkg=perkg(f(r'tag-base-price">(.*?)</span>'), float(p), g_), frm=fr, to=to, src='aldi-nord.de'))
status['aldi'] = len(rows) - n0

# --- Penny (direct, JSON-LD)
s = get('https://www.penny.de/angebote')
NONFOOD = ('Drogerie', 'Garten', 'Haushalt', 'Kinderwelt', 'Pflanzen', 'Sport', 'Getränke', 'Partyspaß')
n0 = len(rows)
for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
    try: d = json.loads(m.group(1))
    except Exception: continue
    for gph in (d.get('@graph', []) if isinstance(d, dict) else []):
        if gph.get('@type') != 'OfferCatalog' or any(k in (gph.get('name') or '') for k in NONFOOD): continue
        for it in gph.get('itemListElement', []):
            p = it.get('item', {}); o = p.get('offers', {})
            if not o.get('price'): continue
            desc = p.get('description') or ''; g_ = grams(desc)
            rows.append(dict(store='penny', brand='', title=p.get('name') or '', desc=desc + (' · только с приложением' if 'App' in (o.get('description') or '') else ''),
                             price=float(o['price']), old=None, g=g_, pkg=perkg(desc, float(o['price']), g_), frm=o.get('validFrom') or '', to=o.get('validThrough') or '', src='penny.de'))
status['penny'] = len(rows) - n0

# --- kaufDA product pages (all chains)
kd_ok = 0
for k in KW:
    s = get('https://www.kaufda.de/Angebote/' + k)
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', s, re.S)
    if not m: continue
    try: o = json.loads(m.group(1))['props']['pageProps']['pageInformation']['offers']
    except Exception: continue
    kd_ok += 1
    for grp in ('main', 'otherPublishers', 'topRanked'):
        g = o.get(grp) or {}
        for it in (g.get('items') if isinstance(g, dict) else g) or []:
            if it.get('type') != 'OFFER': continue
            st = STORE.get(it.get('publisherName')); pr = (it.get('prices') or {})
            if not st or not pr.get('mainPrice'): continue
            fr, to = (it.get('validFrom') or '')[:10], (it.get('validUntil') or '')[:10]
            if (to and to < WEEK_FROM) or (fr and fr > WEEK_TO): continue
            desc = (it.get('description') or '')[:90]; g_ = grams(desc) or grams(it.get('title'))
            rows.append(dict(store=st, brand=(it.get('brand') or '').strip(), title=(it.get('title') or '').strip(), desc=desc, price=pr['mainPrice'],
                             old=pr.get('secondaryPrice') or None, g=g_, pkg=perkg(pr.get('priceByBaseUnit'), pr['mainPrice'], g_), frm=fr, to=to, src='kaufDA'))
    time.sleep(0.4)
status['kaufda_pages'] = kd_ok

seen, out = set(), []
for r in rows:
    if not r['title']: continue
    k = (r['store'], r['title'].lower(), round(r['price'], 2))
    if k in seen: continue
    seen.add(k); out.append(r)

# map to catalog keys: (include regex, exclude regex)
EXC_PREP = r'salat-menü|panini|pasta mit|tortelloni|spaghetteria|likör|aspik|salami|flammkuchen|puffer|marzipan|cheestring|käsestangen|plunder|fächer|riegel|chips|eis|schokolade|kekse|drink|getränk|saft|bonbon|praline|torte|kuchen|sauce|soße|dressing|aufstrich|wurst|nuggets|fertig|snack|creme|keks|gebäck|brötchen|müsli'
MAP = [
 ('pelmeni', r'pelmeni|maultaschen-?pelmeni|wareniki', ''),
 ('tortell', r'tortelloni|tortellini|ravioli|cappelletti', r'sauce|soße|salat|maggi|dose|konserve'),
 ('nuggets', r'nuggets|chicken.?(crispies|bites|wings.*paniert)', r'sauce|soße|dip|fisch|vegan|veggie'),
 ('tkpizza', r'pizza', r'teig|tomaten|gewürz|käse$|thunfisch|baguette|snack|brötchen|schnecke|sauce|soße|mehl|stein|flammkuchen'),
 ('fries', r'pommes|frites|wedges|kroketten', r'sauce|soße|salz|gewürz|chips'),
 ('duck', r'entenbrust|entenkeule|\bente\b|barbarie', r'leber|pastete'),
 ('lamb', r'lamm', r'salat|wurst|fell'),
 ('steak', r'rumpsteak|hüftsteak|rindersteak|ribeye|rib-eye|entrecote|filetsteak|flanksteak', r'gewürz|sauce'),
 ('porkbelly', r'schweinebauch|bauchscheiben|pork belly', r'speck|bacon'),
 ('liver', r'hähnchenleber|geflügelleber|putenleber', r'wurst|pastete'),
 ('chorizo', r'chorizo', ''),
 ('mussels', r'miesmuschel|muscheln', r'nudeln|pasta'),
 ('herring', r'matjes|hering|bismarck', r'salat|creme|dip'),
 ('tofu', r'\btofu', r'wurst|snack|drink'),
 ('quinoa', r'quinoa', r'riegel|chips|salat|snack'),
 ('mie', r'mie.?nudeln|mie-nudel|ramen|wok-?nudeln|udon', r'instant|suppe|snack|cup|becher'),
 ('ricenood', r'reisnudel|glasnudel', r'suppe|snack|instant'),
 ('semolina', r'grieß', r'pudding|brei|klößchen|nocken'),
 ('mascarp', r'mascarpone', r'creme|dessert|tiramisu|torte'),
 ('cheddar', r'cheddar', r'chips|sauce|soße|snack|burger|cracker'),
 ('camembert', r'camembert|\bbrie\b', r'creme|back|panier'),
 ('pumpkin', r'kürbis', r'kern|suppe|öl|brot|kuchen|dekor|zier|chips'),
 ('eggplant', r'aubergine', r'creme|dip|aufstrich'),
 ('greenbeans', r'grüne bohnen|brechbohnen|prinzessbohnen|buschbohnen|keniabohnen', ''),
 ('mango', r'\bmango', r'saft|drink|chutney|smoothie|joghurt|eis|getrocknet|nektar|sorbet|lassi'),
 ('pineapple', r'ananas', r'saft|drink|nektar|joghurt|eis|getrocknet'),
 ('chicken', r'hähnchen.?brust|hähnchenbrust', r'innenfilet|wurst|aufschnitt|salami|aspik|nuggets|bio'),
 ('chmini', r'innenfilet|ministeak', ''),
 ('chthigh', r'hähnchen.?schenkel|hähnchenunterschenkel|maispoularde', ''),
 ('turkey', r'puten.?brust|putenschnitzel', r'aufschnitt|wurst|salami|schenkel'),
 ('beefmince', r'rinderhack|rinder-hack|hackfleisch vom rind', ''),
 ('mince', r'hackfleisch|gemischtes hack', r'rind|fertig'),
 ('beef', r'rindergulasch|rinderroulade|rindfleisch|suppenfleisch|rinder-?steak|rumpsteak', r'wurst|salami|brühe|konserve'),
 ('porkfil', r'schweinefilet|schweine-filet', ''),
 ('schnitzel', r'schnitzel|schweinenacken|schälrippe|kotelett', r'puten|hähnchen|wiener art|fertig|soße'),
 ('gyros', r'gyros', r'soße|sauce|gewürz'),
 ('bacon', r'bacon|speckwürfel|frühstücksspeck|bauchspeck', ''),
 ('sausage', r'wiener|würstchen|bockwurst|cevapcici|bratwurst', r'brot'),
 ('ham', r'kochschinken|hinterschinken|katenschinken|schinken', r'gulasch|gyros|lyoner|nudeln|spicker|wurst'),
 ('salmon', r'lachsfilet|lachsrückenfilet|lachs-filet', r'räucher|geräuchert|seelachs'),
 ('fishwhite', r'seelachs|alaska|kabeljau', r'stäbchen'),
 ('tuna', r'thunfisch', r'katzen|felix|hund|pizza'),
 ('shrimp', r'garnele|shrimp|gambas', r'chips'),
 ('fishsticks', r'fischstäbchen', ''),
 ('egg', r'\beier\b|frische eier|bio-eier|freilandeier', r'likör|wachtel|nudeln|salat'),
 ('butter', r'\bbutter\b|kærgården|kaergarden|süßrahmbutter|meersalzbutter', r'butterkeks|erdnuss|butternote|plätzchen|toffee|kekse|brezel'),
 ('milk', r'\bmilch\b|vollmilch|frischmilch|haltbare milch', r'schokolade|reis|milka|kakao|kondens|alpenmilch|eis|brötchen|riegel|schnitte|ziegen'),
 ('yogurt', r'joghurt|jogurt', r'griech|ecke|drink|riegel|schokolade|gums|frucht'),
 ('greekyog', r'griech.*joghurt|joghurt.*griech', ''),
 ('skyr', r'\bskyr\b', r'drink'),
 ('quark', r'\bquark\b|magerquark|speisequark', r'kuchen|creme|dessert|tasche'),
 ('cottage', r'körniger frischkäse|hüttenkäse|cottage', ''),
 ('cream', r'schlagsahne|sahne 30|schlagrahm', r'spray|torte|eis'),
 ('cookcream', r'kochsahne|cremefine|cuisine|culinesse|kochcreme', r''),
 ('sourcream', r'schmand|saure sahne|crème fraîche|creme fraiche', ''),
 ('creamch', r'frischkäse|philadelphia', r'körnig|torte|kuchen|röllchen|brötchen|bagel'),
 ('mozz', r'mozzarella', r'pasta|fächer|panini|salat|cheestring|stangen|pizza|tortelloni|sticks'),
 ('feta', r'\bfeta\b|hirtenkäse|schafskäse|weißkäse', r'creme|pasta|salat'),
 ('gouda', r'gouda|maasdamer|emmentaler|käsescheiben|landkäse|kasländer|reibekäse|gerieben', r'creme|stangen|brot'),
 ('parmesan', r'parmigiano|parmesan|grana padano|hartkäse', r''),
 ('halloumi', r'halloumi|grillkäse|hellim', ''),
 ('ricotta', r'ricotta', r'tortelloni|ravioli|pasta'),
 ('potato', r'speisekartoffeln|kartoffeln\b', r'puffer|chips|salat|püree|knödel|marzipan|gratin'),
 ('sweetpot', r'süßkartoffel', r'pommes|chips'),
 ('onion', r'^zwiebeln|speisezwiebeln|gemüsezwiebeln', r'rote|röst|lauchzw|frühlings'),
 ('redonion', r'rote zwiebeln', ''),
 ('garlic', r'knoblauch', r'öl|sauce|soße|brot|baguette|creme|wurst'),
 ('carrot', r'möhren|karotten', r'saft|kuchen|cake'),
 ('tomcan', r'tomaten stücke|polpa|oro di parma|gehackte tomaten|pizzatomaten|geschälte tomaten', ''),
 ('tomato', r'^tomaten|rispentomaten|romatomaten|strauchtomaten|fleischtomaten', r'dose|passiert|gehackt|mark|sauce|soße|getrocknet|cherry|mini'),
 ('cherry', r'cherry|cocktailtomaten|mini-roma|snacktomaten|datteltomaten', r'sauce|soße'),
 ('cucumber', r'\bgurke\b|salatgurke|gurken\b', r'gewürz|essig|einlegegurken|cornichons'),
 ('pepper', r'paprika', r'chips|gewürz|pulver|wurst|creme|salami|soße|sauce|schote'),
 ('zucchini', r'zucchini', ''),
 ('broccoli', r'brokkoli|broccoli', r'tk|tiefgefroren'),
 ('cauli', r'blumenkohl', ''),
 ('mushroom', r'champignon|pilze|egerling', r'creme|sauce|soße|suppe'),
 ('spinach', r'babyspinat|blattspinat frisch|spinat', r'rahm|tk|tiefgefroren|tortelloni|lasagne|pasta|gnocchi|ricotta|spaghetteria|teigtaschen'),
 ('tkspinach', r'rahm-?spinat|blattspinat.*(tk|tiefgefroren)|spinat.*tiefgefroren', ''),
 ('lettuce', r'eisberg|salatmix|kopfsalat|feldsalat|salatherzen|romana|lollo|blattsalat', r'menü|dressing|kartoffel|nudel'),
 ('rucola', r'rucola', ''),
 ('cabbage', r'weißkohl|spitzkohl|wirsing', ''),
 ('redcab', r'rotkohl|apfelrotkohl|blaukraut', ''),
 ('leek', r'lauch|porree', r'frühlings|zwiebel'),
 ('kohlrabi', r'kohlrabi', ''),
 ('beet', r'rote bete', ''),
 ('avocado', r'avocado', r'creme|dip|öl'),
 ('lemon', r'zitrone', r'saft|limo|tee|kuchen|likör'),
 ('lime', r'limette', r'saft|limo'),
 ('ginger', r'ingwer', r'shot|tee|saft|bier|ale|keks'),
 ('herbs', r'petersilie|dill|schnittlauch|basilikum|koriander', r'tk|gefroren|gewürz'),
 ('scallion', r'frühlingszwiebel|lauchzwiebel', ''),
 ('apple', r'äpfel|apfel\b|tafeläpfel|adventsäpfel', r'saft|mus|kuchen|strudel|chips|schorle|rotkohl|glühwein|tasche|ring'),
 ('banana', r'banane', r'chips|brot|milch'),
 ('orange', r'orange|clementine|mandarine', r'saft|limo|schokolade|likör|marmelade'),
 ('berries', r'heidelbeere|blaubeere|himbeere|erdbeere', r'tk|tiefgefroren|joghurt|konfitüre|marmelade|eis|actimel|jogurt|kekse|sirup|drink'),
 ('kiwi', r'\bkiwi', r''),
 ('tkberries', r'beerenmischung|beeren.*(tk|tiefgefroren)|waldfrüchte', ''),
 ('tkveg', r'pfannengemüse|gemüsemischung|wokgemüse|tiefkühlgemüse|kaisergemüse|buttergemüse', ''),
 ('peas', r'erbsen', r'chips|snack|kicher'),
 ('rice', r'langkornreis|\breis\b|parboiled|milchreis', r'waffel|basmati|jasmin|reisnudel|katzen|hund|drink|milch|essig|cracker|snack|kuchen'),
 ('basmati', r'basmati|jasminreis', ''),
 ('pasta', r'spaghetti|penne|fusilli|nudeln|farfalle|tagliatelle|rigatoni|maccheroni|pasta', r'vollkorn|sauce|soße|tortelloni|ravioli|gefüllt|fertig|salat|spaghetteria|lasagne|suppe|asia|instant|mit '),
 ('wholepasta', r'vollkorn.*(nudeln|spaghetti|penne|pasta)', ''),
 ('lasagna', r'lasagneplatten|lasagne-?blätter', ''),
 ('gnocchi', r'gnocchi', r'sauce'),
 ('oats', r'haferflocken|porridge', r'riegel|keks|drink'),
 ('flour', r'weizenmehl|\bmehl\b|dinkelmehl', r'tortilla|backmischung'),
 ('sugar', r'\bzucker\b|feinzucker|kristallzucker|rohrzucker', r'puder|vanille|frei|zero|watte|stange|guss|hut'),
 ('honey', r'\bhonig\b', r'senf|nüsse|bonbon|kuchen|riegel|ziegenkäse|flammkuchen|tee'),
 ('lentils', r'linsen', r'chips|suppe|eintopf|snack|nudeln'),
 ('chickpeas', r'kichererbsen', r'chips|snack'),
 ('kidney', r'kidney', ''),
 ('corn', r'gemüsemais|mais\b|zuckermais', r'chips|pop|waffel|stärke|tortilla|kolben'),
 ('tomcan', r'gehackte tomaten|tomaten.*(dose|stückig)|pizzatomaten|geschälte tomaten', ''),
 ('passata', r'passierte tomaten|passata', ''),
 ('coconut', r'kokosmilch', r'drink'),
 ('pesto', r'pesto', ''),
 ('oil', r'olivenöl|rapsöl|sonnenblumenöl|bratöl', r'thunfisch|sardine|tomaten|chips'),
 ('pb', r'erdnussbutter|erdnusscreme|erdnussmus', r'cups|riegel|keks|schokolade'),
 ('nuts', r'walnüsse|walnusskerne|mandeln|haselnüsse|cashew|nusskerne|nussmischung|studentenfutter', r'schokolade|kekse|krokant|gebrannt|drink|milch|riegel|chips|creme|marzipan|nougat|pralinen'),
 ('choco', r'zartbitter', r'kekse|keks|eis|drink|riegel'),
 ('olives', r'oliven\b', r'öl'),
 ('pickles', r'gewürzgurken|cornichons', ''),
 ('sauerkraut', r'sauerkraut', ''),
 ('bread', r'vollkornbrot|roggenbrot|mischbrot|sonnenblumenbrot|dinkelbrot|eiweißbrot', r'chips|aufstrich'),
 ('toast', r'toast', r'brötchen|toaster|chips'),
 ('wrap', r'tortilla|wraps', r'chips|nachos'),
 ('buns', r'burger.?brötchen|burger buns', ''),
 ('pizzadough', r'pizzateig', ''),
 ('puff', r'blätterteig', r'minis|gebäck|pasteten|stangen|herzen|schnecke'),
 ('baguette', r'baguette', r'creme|knoblauch|pizza|snack'),
 ('protein', r'proteinpulver|whey|eiweißpulver', ''),
]
CMAP = [(k, re.compile(a, re.I), re.compile(b, re.I) if b else None) for k, a, b in MAP]
PREP = re.compile(EXC_PREP, re.I)
FLAV = re.compile(r'piccolinis|paprika sahne|cracker|lyoner|spinat-käse|börek|vanill|essigspray|waffel|onigiri|thunfisch-salat|nacho|knusper|sahnejoghurt|feinjoghurt|trinkgenuss|vitamin water|erdbeer-|dillhappen|basilikum-knoblauch|spinat-ricotta|surimi|räucher|vegan|schinkenmett|nuggetz|schinkenspeck|rosmarinschinken|schwarzwälder|kalbs-schnitzel|quark-genuss|quark-traum|croissant|aspik|geschmack|zwerge|quarkig|baby|granat|wasser|smoothie|nektar|konfitüre|fruchtaufstrich|frucht |dessert|pudding|actimel|eiscreme|kinder|tee\b', re.I)

def match(r):
    t = (r['title'] + ' ' + r['desc']).lower()
    tt = r['title'].lower()
    if FLAV.search(t) or len(tt.split()) > 5: return None
    for k, a, b in CMAP:
        if a.search(tt) or (a.search(t) and k in ('egg',)):
            if b and b.search(t): continue
            # prepared foods rarely map, except where the keyword is itself the item
            if PREP.search(tt) and k not in ('gouda', 'sausage', 'cookcream', 'ham', 'bacon', 'tkspinach', 'pesto', 'creamch', 'tortell', 'nuggets', 'tkpizza', 'pelmeni', 'fries'): continue
            return k
    return None

for r in out:
    r['key'] = match(r)
    k = r['key']
    if k and r['pkg'] is None and k == 'egg' and r['g'] is None:
        m = re.search(r'(\d+)\s*(?:st|stück|er)', (r['desc'] + ' ' + r['title']).lower())
        if m: r['g'] = int(m.group(1)) * 60; r['pkg'] = round(r['price'] / r['g'] * 1000, 2)
    if k == 'egg' and r['pkg'] is None:
        m = re.search(r'je ei = (\d+[.,]\d+)', (r['desc'] or '').lower())
    if k and r['pkg'] is None:
        d = (r['desc'] + ' ' + r['title']).lower()
        if re.search(r'je kg|kg-preis|1 kg\b|lose', d) and not r['g']: r['pkg'] = r['price']; r['g'] = 1000
        elif CAT[k]['pc']:
            m = re.search(r'(\d+)\s*-?\s*(?:stück|st\.|er)', d)
            n = int(m.group(1)) if m else 1
            r['g'] = n * CAT[k]['pc']; r['pkg'] = round(r['price'] / r['g'] * 1000, 2)
    # sanity: drop absurd per-kg vs base (e.g. pack parsed wrong)
    if k and r['pkg']:
        base = CAT[k]['pk']
        if base and (r['pkg'] > base * 4 or r['pkg'] < base * 0.15): r['key'] = None
    r['price'] = round(r['price'], 2)
    if r['old'] is not None: r['old'] = round(r['old'], 2)


# --- write deals.json
NAMES = {'aldi': 'Aldi', 'lidl': 'Lidl', 'kaufland': 'Kaufland', 'rewe': 'REWE', 'penny': 'Penny', 'netto': 'Netto', 'edeka': 'EDEKA'}
deals = [dict(st=d['store'], b=d['brand'], ti=d['title'], ds=d['desc'], pr=d['price'], old=d['old'], g=d['g'], kg=d['pkg'],
              fr=d['frm'], to=d['to'], k=d['key'], src=d['src']) for d in out]
cnt = {s: sum(1 for d in deals if d['st'] == s) for s in NAMES}
stores = {s: {'ok': cnt[s] > 0, 'n': cnt[s]} for s in NAMES}
stores['lidl']['note'] = 'частично: только товары, найденные через kaufDA'
stores['edeka']['note'] = 'EDEKA / E center / Marktkauf'
iso = TODAY.isocalendar()
meta = dict(week=f'KW {iso[1]} · {TODAY.strftime("%d.%m")}–{(TODAY + datetime.timedelta(days=6)).strftime("%d.%m.%Y")}',
            updated=TODAY.isoformat(), stores=stores)
if len([d for d in deals if d['k']]) < 60:
    print('ABORT: too few mapped deals', len(deals), status); sys.exit(2)
json.dump(dict(meta=meta, deals=deals), open(os.path.join(OUT, 'deals.json'), 'w'), ensure_ascii=False, separators=(',', ':'))

# --- history.json: best €/kg per product per store, one entry per update, last 30
hp = os.path.join(DATA, 'history.json')
hist = json.load(open(hp)) if os.path.exists(hp) else {'weeks': []}
snap = {}
for d in deals:
    if d['k'] and d['kg']:
        cur = snap.setdefault(d['k'], {})
        if d['st'] not in cur or d['kg'] < cur[d['st']]: cur[d['st']] = d['kg']
hist['weeks'] = [w for w in hist['weeks'] if w['d'] != TODAY.isoformat()] + [{'d': TODAY.isoformat(), 'p': snap}]
hist['weeks'] = hist['weeks'][-30:]
json.dump(hist, open(os.path.join(OUT, 'history.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print('OK deals', len(deals), 'mapped', sum(1 for d in deals if d['k']), 'per store', cnt, status)
