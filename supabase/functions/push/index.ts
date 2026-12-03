// Dealicious: push-уведомления. Запускается pg_cron (утро/вечер по Берлину) или кнопкой «Проверить» в приложении.
import webpush from 'npm:web-push@3.6.7';
import { createClient } from 'npm:@supabase/supabase-js@2';

const SITE = 'https://danylkutnii-svg.github.io/dealicious/';
const sb = createClient(Deno.env.get('SUPABASE_URL')!, Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!, { auth: { persistSession: false } });
webpush.setVapidDetails('https://danylkutnii-svg.github.io', Deno.env.get('VAPID_PUBLIC')!, Deno.env.get('VAPID_PRIVATE')!);
const CORS = { 'access-control-allow-origin': '*', 'access-control-allow-headers': 'authorization, content-type, apikey, x-client-info', 'access-control-allow-methods': 'POST, OPTIONS' };
const json = (o: unknown, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { ...CORS, 'content-type': 'application/json' } });
const SKIP = new Set(['salt', 'spices', 'oil', 'water', 'sugar', 'flour', 'broth']);

function berlin(d = new Date()) {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Berlin', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', weekday: 'short', hour12: false }).formatToParts(d).map(x => [x.type, x.value]));
  return { date: `${p.year}-${p.month}-${p.day}`, hour: +p.hour % 24, wd: p.weekday as string };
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
    if (meals.length || exp.length) msgs.push({ kind: 'm', tag: 'morning', url: './#today', t: 'Доброе утро! Меню на сегодня', b: [meals.join('\n'), exp.length ? `⏳ Съешьте скорее: ${exp.slice(0, 4).join(', ')}` : ''].filter(Boolean).join('\n') });
    if (b.wd === 'Mon' || b.wd === 'Thu') {
      const dl = await fetch(SITE + 'data/deals.json').then(r => r.json()).catch(() => null);
      const arr = dl ? (Array.isArray(dl) ? dl : dl.deals || []) : [];
      if (arr.length) { const pc = (x: any) => x.old > x.pr ? Math.round((1 - x.pr / x.old) * 100) : 0;
        const seen = new Set(); const top = arr.filter((x: any) => x.k && C[x.k] && pc(x) >= 20).sort((a: any, c: any) => pc(c) - pc(a)).filter((x: any) => !seen.has(x.k) && seen.add(x.k)).slice(0, 3).map((x: any) => `${ru(x.k, C)} −${pc(x)}%`);
        const fp: any[] = D['home/prefs']?.fp || []; const nz = (x: string) => String(x || '').toLowerCase().replace(/ё/g, 'е').replace(/[^a-zа-я0-9äöüß]+/g, ' ');
        const SN: Record<string, string> = { aldi: 'Aldi', lidl: 'Lidl', kaufland: 'Kaufland', rewe: 'REWE', penny: 'Penny', netto: 'Netto', edeka: 'EDEKA' };
        const hits = fp.map((f: any) => { const ws = nz(f.q).split(' ').filter((w: string) => w.length > 1); const m = arr.filter((d: any) => ws.length && ws.every((w: string) => nz(`${d.b} ${d.ti} ${d.ds || ''}`).includes(w))).sort((a: any, c: any) => a.pr - c.pr); return m[0] ? `${f.q} — ${SN[m[0].st] || m[0].st} ${String(m[0].pr.toFixed(2)).replace('.', ',')} €` : null }).filter(Boolean);
        if (hits.length) msgs.push({ kind: 'd', tag: 'fav', url: './#deals', t: '⭐ Ваши продукты по акции', b: hits.slice(0, 5).join('\n') });
        msgs.push({ kind: 'd', tag: 'deals', url: './#deals', t: '🔥 Новые скидки недели', b: `${arr.filter((x: any) => x.k).length} акций на продукты из рецептов.` + (top.length ? ` Лучшие: ${top.join(', ')}` : '') }) }
    }
  } else if (slot === 'evening' && day && name(day.d)) {
    const r = R[day.d.r]; const miss = (r.i || []).map((x: any) => x[0]).filter((k: string) => !SKIP.has(k) && !(C[k] && C[k].sec === 'spice') && !has(k)).map((k: string) => ru(k, C));
    msgs.push({ kind: 'e', tag: 'evening', url: './#today', t: `Ужин: ${name(day.d)}`, b: miss.length ? `Дома нет: ${miss.slice(0, 5).join(', ')} — загляните в список покупок` : `Всё есть дома, ~${r.t || 30} мин. Можно готовить по шагам ▶️` });
  }
  return msgs;
}
async function send(hh: string, path: string, sub: any, m: any) {
  try { await webpush.sendNotification(sub, JSON.stringify({ title: m.t, body: m.b, tag: m.tag, url: m.url }), { TTL: 6 * 3600, urgency: 'normal' }); return 1 }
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
  const slot = body.slot || (b.hour === 7 ? 'morning' : b.hour === 17 ? 'evening' : '');
  if (!slot) return json({ skip: b.hour });
  const { data: rows } = await sb.from('docs').select('household,path,data').like('path', 'push/%');
  const by: Record<string, any[]> = {}; for (const r of rows || []) (by[r.household] ||= []).push(r);
  let sent = 0;
  for (const [hh, subs] of Object.entries(by)) {
    const D = await household(hh); const ms = await build(D, slot, b);
    if (body.dry) { sent += ms.length; console.log(JSON.stringify(ms)); (body.out ||= []).push(...ms); continue }
    for (const m of ms) for (const s of subs) { const o = s.data || {}; if (!o.sub || o[m.kind] === false) continue; sent += await send(hh, s.path, o.sub, m) }
  }
  return json({ slot, sent, out: body.dry ? body.out : undefined });
});
