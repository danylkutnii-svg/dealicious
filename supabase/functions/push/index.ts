// Dealicious: push-уведомления. pg_cron зовёт каждые 15 минут; функция сама решает, кому что слать (по Берлину).
// С 0:00 до 6:00 — тишина. Утро 7:00 (меню), вечер 17:00 (ужин), часы еды из настроек устройства, вода через 5 ч без отметки,
// «скоро испортится» и скидки (пн/чт) — в случайное время дня.
import webpush from 'npm:web-push@3.6.7';
import { createClient } from 'npm:@supabase/supabase-js@2';
import { EAT, LOG, WATER, EXPIRE, DEALS } from './msgs.ts';

const SITE = 'https://danylkutnii-svg.github.io/dealicious/';
const sb = createClient(Deno.env.get('SUPABASE_URL')!, Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!, { auth: { persistSession: false } });
webpush.setVapidDetails('https://danylkutnii-svg.github.io', Deno.env.get('VAPID_PUBLIC')!, Deno.env.get('VAPID_PRIVATE')!);
const CORS = { 'access-control-allow-origin': '*', 'access-control-allow-headers': 'authorization, content-type, apikey, x-client-info', 'access-control-allow-methods': 'POST, OPTIONS' };
const json = (o: unknown, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { ...CORS, 'content-type': 'application/json' } });
const SKIP = new Set(['salt', 'spices', 'oil', 'water', 'sugar', 'flour', 'broth']);

function berlin(d = new Date()) {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Berlin', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', weekday: 'short', hour12: false }).formatToParts(d).map(x => [x.type, x.value]));
  return { date: `${p.year}-${p.month}-${p.day}`, hour: +p.hour % 24, min: +p.minute, wd: p.weekday as string };
}
let RCACHE: Record<string, any> | null = null, CAT: Record<string, any> | null = null;
async function recipes() {
  if (!RCACHE) { const r = await fetch(SITE + 'data/recipes.json').then(r => r.json()).catch(() => []); RCACHE = Object.fromEntries(r.map((x: any) => [x.id, x])) }
  if (!CAT) CAT = await fetch(SITE + 'data/catalog.json').then(r => r.json()).then(c => c.items || c).catch(() => ({}));
  return { R: RCACHE!, C: CAT! };
}
const ru = (k: string, C: any, nm?: string) => nm || (C[k] && (C[k].ru || C[k].n)) || k;
const daysTo = (d: string, today: string) => Math.round((Date.parse(d) - Date.parse(today)) / 864e5);

async function household(hh: string) {
  const { data } = await sb.from('docs').select('path,data').eq('household', hh);
  const D: Record<string, any> = {}; for (const r of data || []) D[r.path] = r.data; return D;
}
async function build(D: Record<string, any>, slot: string, b: ReturnType<typeof berlin>) {
  const { R, C } = await recipes();
  for (const [p, v] of Object.entries(D)) if (p.startsWith('myrecipes/') && v && v.n) R[v.id || p.slice(10)] = v;
  const day = (D['home/plan']?.days || []).find((x: any) => x.date === b.date);
  const name = (s: any) => s && s.r && R[s.r] ? `${R[s.r].e || ''} ${R[s.r].n}`.trim() : null;
  const pantry: Record<string, any> = {}; for (const [p, v] of Object.entries(D)) if (p.startsWith('pantry/')) pantry[p.slice(7)] = v || {};
  const has = (k: string) => pantry[k] && pantry[k].g !== 0;
  const exp = Object.entries(pantry).filter(([, v]) => v.exp && v.g !== 0 && daysTo(v.exp, b.date) <= 1).map(([k, v]) => ru(k, C, v.name));
  const msgs: { t: string, b: string, tag: string, url: string, kind: string }[] = [];
  if (slot === 'morning') {
    const meals = day ? [['🌅', day.b], ['☀️', day.l], ['🌙', day.d]].map(([i, s]) => name(s) ? `${i} ${name(s)}` : null).filter(Boolean) : [];
    if (meals.length) msgs.push({ kind: 'm', tag: 'morning', url: './#today', t: 'Доброе утро! Меню на сегодня', b: meals.join('\n') });
  } else if (slot === 'evening' && day && name(day.d)) {
    const r = R[day.d.r]; const miss = (r.i || []).map((x: any) => x[0]).filter((k: string) => !SKIP.has(k) && !(C[k] && C[k].sec === 'spice') && !has(k)).map((k: string) => ru(k, C));
    msgs.push({ kind: 'e', tag: 'evening', url: './#today', t: `Ужин: ${name(day.d)}`, b: miss.length ? `Дома нет: ${miss.slice(0, 5).join(', ')} — загляните в список покупок` : `Всё есть дома, ~${r.t || 30} мин. Можно готовить по шагам ▶️` });
  }
  return msgs;
}
// ---------- тик каждые 15 минут
const DEF_MT = ['09:00', '13:30', '19:00'];
const WACT = [0, 0, 250, 500, 750];
function waterNorm(p: any) { if (!p) return 2000; const w = +p.weight || (+p.height > 120 ? p.height - 100 : 70); const a = +p.age || 30; const per = a < 30 ? 35 : a < 55 ? 32 : 28; return Math.min(4000, Math.max(1500, Math.round((w * per + WACT[p.act || 2]) / 50) * 50)) }
const toMin = (t: string) => { const [h, m] = String(t).split(':').map(Number); return (h || 0) * 60 + (m || 0) };
const rnd = (a: number, b: number) => a + Math.floor(Math.random() * (b - a));
function pick(st: any, cat: string, arr: string[]) { st.r ||= {}; const used: number[] = st.r[cat] || []; const free = arr.map((_, i) => i).filter(i => !used.includes(i)); const i = free.length ? free[rnd(0, free.length)] : rnd(0, arr.length); st.r[cat] = [...used, i].slice(-Math.min(15, arr.length - 1)); return arr[i] }
async function dealsMsgs(D: Record<string, any>, C: any, st: any) {
  const msgs: any[] = [];
      const dl = await fetch(SITE + 'data/deals.json').then(r => r.json()).catch(() => null);
      const arr = dl ? (Array.isArray(dl) ? dl : dl.deals || []) : [];
      if (arr.length) { const pc = (x: any) => x.old > x.pr ? Math.round((1 - x.pr / x.old) * 100) : 0;
        const seen = new Set(); const top = arr.filter((x: any) => x.k && C[x.k] && pc(x) >= 20).sort((a: any, c: any) => pc(c) - pc(a)).filter((x: any) => !seen.has(x.k) && seen.add(x.k)).slice(0, 3).map((x: any) => `${ru(x.k, C)} −${pc(x)}%`);
        const fp: any[] = D['home/prefs']?.fp || []; const nz = (x: string) => String(x || '').toLowerCase().replace(/ё/g, 'е').replace(/[^a-zа-я0-9äöüß]+/g, ' ');
        const SN: Record<string, string> = { aldi: 'Aldi', lidl: 'Lidl', kaufland: 'Kaufland', rewe: 'REWE', penny: 'Penny', netto: 'Netto', edeka: 'EDEKA' };
        const hits = fp.map((f: any) => { const ws = nz(f.q).split(' ').filter((w: string) => w.length > 1); const m = arr.filter((d: any) => ws.length && ws.every((w: string) => nz(`${d.b} ${d.ti} ${d.ds || ''}`).includes(w))).sort((a: any, c: any) => a.pr - c.pr); return m[0] ? `${f.q} — ${SN[m[0].st] || m[0].st} ${String(m[0].pr.toFixed(2)).replace('.', ',')} €` : null }).filter(Boolean);
        if (hits.length) msgs.push({ kind: 'd', tag: 'fav', url: './#deals', t: '⭐ Ваши продукты по акции', b: hits.slice(0, 5).join('\n') });
        msgs.push({ kind: 'd', tag: 'deals', url: './#deals', t: pick(st, 'd', DEALS), b: `🔥 ${arr.filter((x: any) => x.k).length} акций на продукты из рецептов.` + (top.length ? ` Лучшие: ${top.join(', ')}` : '') }) }
    
  return msgs }
async function tick(hh: string, D: Record<string, any>, subs: any[], b: ReturnType<typeof berlin>, opt: any) {
  const { R, C } = await recipes(); const now = Date.now(); const hm = b.hour * 60 + b.min; const out: any[] = [];
  const people: any[] = D['home/settings']?.people || []; const log = D['log/' + b.date] || {}; const water = D['water/' + b.date] || {};
  const day = (D['home/plan']?.days || []).find((x: any) => x.date === b.date);
  const pantry: Record<string, any> = {}; for (const [p, v] of Object.entries(D)) if (p.startsWith('pantry/')) pantry[p.slice(7)] = v || {};
  let fixed: any[] | null = null;
  for (const s of subs) {
    const o = s.data || {}; const id = s.path.slice(5); const who = o.who || 'a'; const pp = people.find(x => x.id === who);
    let st = opt.state || D['pstate/' + id] || {};
    if (st.d !== b.date) st = { d: b.date, c: {}, wv: +water[who] || 0, wt: now, xr: rnd(600, 1200), dr: rnd(540, 1140), r: st.r || {} };
    const ms: any[] = [];
    if (b.min < 15 && (b.hour === 7 || b.hour === 17)) { fixed ||= await build(D, b.hour === 7 ? 'morning' : 'evening', b); for (const m of fixed) if (o[m.kind] !== false) ms.push(m) }
    const cnt = ((log[who] || []) as any[]).length;
    if (o.f !== false) for (const T of (Array.isArray(o.mt) && o.mt.length ? o.mt : DEF_MT)) {
      const tm = toMin(T);
      if (hm >= tm && hm < tm + 15 && !st.c[T]) {
        st.c[T] = { n: cnt }; const sl = day && (tm < 660 ? day.b : tm < 960 ? day.l : day.d); const dish = sl && sl.r && R[sl.r] ? `${R[sl.r].e || ''} ${R[sl.r].n}`.trim() : '';
        ms.push({ kind: 'f', tag: 'eat', url: './#today', t: pick(st, 'f', EAT), b: dish ? `По меню: ${dish}` : 'Загляни — подскажу, что приготовить из холодильника 🧊' })
      }
      const c = st.c[T];
      if (c && !c.l && hm >= tm + 90 && hm < tm + 150) { c.l = 1; if (cnt <= c.n) { const kc = ((log[who] || []) as any[]).reduce((a, x) => a + (+x.k || 0), 0);
        ms.push({ kind: 'f', tag: 'log', url: './#eat', t: pick(st, 'l', LOG), b: kc ? `Сегодня записано ${kc} ккал. Нажми, чтобы добавить` : 'Сегодня ещё ничего не записано. Нажми — это быстро', actions: [{ action: 'eat', title: '✍️ Отметить' }], aurl: { eat: './#eat' } }) } }
    }
    if (o.w !== false) {
      const amt = +water[who] || 0; if (st.wv !== amt) { st.wv = amt; st.wt = now }
      const norm = waterNorm(pp);
      if (amt < norm && now - st.wt >= 5 * 3600e3 && b.hour < 23) { st.wt = now;
        ms.push({ kind: 'w', tag: 'water', url: './#today', t: pick(st, 'w', WATER), b: `Выпито ${(amt / 1000).toFixed(1).replace('.', ',')} из ${(norm / 1000).toFixed(1).replace('.', ',')} л`, actions: [{ action: 'w250', title: '💧 +250 мл' }, { action: 'w500', title: '💧 +500 мл' }], aurl: { w250: './#w250', w500: './#w500' } }) }
    }
    if (o.x !== false && !st.xs && hm >= st.xr) { st.xs = 1;
      const exp = Object.entries(pantry).filter(([, v]) => v.exp && v.g !== 0 && daysTo(v.exp, b.date) <= 1 && daysTo(v.exp, b.date) >= 0).map(([k, v]) => ({ n: ru(k, C, v.name), d: daysTo(v.exp, b.date) }));
      if (exp.length) ms.push({ kind: 'x', tag: 'expire', url: './#fridge', t: pick(st, 'x', EXPIRE).replace('{item}', exp[0].n), b: exp.slice(0, 4).map(x => `⏳ ${x.n} — ${x.d ? 'до завтра' : 'сегодня последний день'}`).join('\n') + '\nНажми — подскажу, что приготовить' }) }
    if (o.d !== false && (b.wd === 'Mon' || b.wd === 'Thu') && !st.ds && hm >= st.dr) { st.ds = 1; ms.push(...await dealsMsgs(D, C, st)) }
    for (const m of ms) { if (opt.dry) out.push({ who, ...m }); else out.push(await send(hh, s.path, o.sub, m)) }
    if (!opt.dry) await sb.from('docs').upsert({ household: hh, path: 'pstate/' + id, data: st, updated_at: new Date().toISOString() });
    else out.push({ who, state: st });
  }
  return out }
async function send(hh: string, path: string, sub: any, m: any) {
  try { await webpush.sendNotification(sub, JSON.stringify({ title: m.t, body: m.b, tag: m.tag, url: m.url, actions: m.actions, aurl: m.aurl }), { TTL: 6 * 3600, urgency: 'normal' }); return 1 }
  catch (e: any) { if (e && (e.statusCode === 404 || e.statusCode === 410)) await sb.from('docs').delete().eq('household', hh).eq('path', path); console.log('push fail', e?.statusCode, e?.body); return 0 }
}

Deno.serve(async req => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: CORS });
  const body = await req.json().catch(() => ({}));
  const b = berlin();
  // Тест из приложения: только для своего дома
  if (body.test) {
    const jwt = (req.headers.get('authorization') || '').replace(/^Bearer\s+/i, '');
    const { data: u } = await sb.auth.getUser(jwt); if (!u?.user) return json({ error: 'auth' }, 401);
    const { data: mem } = await sb.from('members').select('household').eq('user_id', u.user.id).maybeSingle(); if (!mem) return json({ error: 'house' }, 403);
    const D = await household(mem.household); const ep = String(body.endpoint || '');
    const subs = Object.entries(D).filter(([p, v]) => p.startsWith('push/') && v?.sub?.endpoint === ep);
    if (!subs.length) return json({ error: 'nosub' }, 404);
    const ms = [...await build(D, 'morning', b), ...await build(D, 'evening', b)];
    const m = ms[0] || { t: 'Dealicious 🥗', b: 'Уведомления работают! Утром пришлём меню, вечером — что на ужин.', tag: 'test', url: './' };
    let n = 0; for (const [p, v] of subs) n += await send(mem.household, p, v.sub, m); return json({ sent: n });
  }
  if (req.headers.get('x-cron') !== Deno.env.get('CRON_TOKEN')) return json({ error: 'forbidden' }, 403);
  if (body.at) { const [h, m] = String(body.at).split(':').map(Number); b.hour = h; b.min = m || 0; if (body.wd) b.wd = body.wd }
  if (b.hour < 6) return json({ quiet: b.hour });
  const { data: rows } = await sb.from('docs').select('household,path,data').like('path', 'push/%');
  const by: Record<string, any[]> = {}; for (const r of rows || []) (by[r.household] ||= []).push(r);
  if (body.dry && body.hh && !by[body.hh]) { const D = await household(body.hh); by[body.hh] = (D['home/settings']?.people || []).map((p: any) => ({ path: 'push/dry' + p.id, data: { who: p.id, mt: body.mt } })) }
  const res: any[] = [];
  for (const [hh, subs] of Object.entries(by)) { if (body.hh && hh !== body.hh) continue; const D = await household(hh); res.push(...await tick(hh, D, subs, b, { dry: !!body.dry, state: body.state })) }
  return json({ at: `${b.hour}:${String(b.min).padStart(2, '0')}`, sent: body.dry ? undefined : res.reduce((a, x) => a + (+x || 0), 0), out: body.dry ? res : undefined });
});
