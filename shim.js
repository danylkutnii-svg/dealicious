// Dealicious: вход, общий «дом» и синхронизация через Supabase.
// Даёт странице тот же интерфейс claude.use('db' | 'user' | 'desktop'), что был в Claude.
(function () {
  const CFG = window.DEALICIOUS_CFG || {};
  const sb = window.supabase.createClient(CFG.url, CFG.key, { auth: { persistSession: true, autoRefreshToken: true } });
  window.__sb = sb;
  const LS = (k, v) => { try { if (v === undefined) return JSON.parse(localStorage.getItem('dl_' + k)); localStorage.setItem('dl_' + k, JSON.stringify(v)) } catch (e) { return null } };
  let deferredPrompt = null;
  window.addEventListener('beforeinstallprompt', e => { e.preventDefault(); deferredPrompt = e });
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});

  // ---------- auth gate
  let ready;
  const readyP = new Promise(r => ready = r);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  function gate(html) {
    let g = document.getElementById('gate');
    if (!g) { g = document.createElement('div'); g.id = 'gate'; document.body.appendChild(g) }
    g.innerHTML = `<div class="gbox"><div style="font-size:56px;text-align:center">🥗</div><h1 style="text-align:center;margin:6px 0 2px">Dealicious</h1><p class="note" style="text-align:center;margin:0 0 18px">Что готовим и где дешевле</p>${html}</div>`;
    return g
  }
  function closeGate() { const g = document.getElementById('gate'); if (g) g.remove() }
  function loginView(err, mode) {
    mode = mode || 'in';
    const g = gate(`<form id="gf"><label class="fld"><span>Почта</span><input type="email" id="ge" autocomplete="email" required value="${esc(LS('email') || '')}"></label>
      <label class="fld"><span>Пароль${mode === 'up' ? ' (минимум 6 символов)' : ''}</span><input type="password" id="gp" autocomplete="${mode === 'up' ? 'new-password' : 'current-password'}" required minlength="6"></label>
      ${err ? `<p class="banner">${esc(err)}</p>` : ''}
      <button class="btn pri full" id="gb">${mode === 'up' ? 'Зарегистрироваться' : 'Войти'}</button></form>
      <button class="btn full" id="gm" style="margin-top:10px">${mode === 'up' ? 'Уже есть аккаунт — войти' : 'Первый раз? Создать аккаунт'}</button>`);
    g.querySelector('#gm').onclick = () => loginView('', mode === 'up' ? 'in' : 'up');
    g.querySelector('#gf').onsubmit = async e => {
      e.preventDefault(); const email = g.querySelector('#ge').value.trim(), pw = g.querySelector('#gp').value;
      LS('email', email); g.querySelector('#gb').disabled = true; g.querySelector('#gb').textContent = 'Секунду…';
      const r = mode === 'up' ? await sb.auth.signUp({ email, password: pw }) : await sb.auth.signInWithPassword({ email, password: pw });
      if (r.error) { const m = r.error.message || ''; return loginView(/Invalid login/i.test(m) ? 'Неверная почта или пароль.' : /registered/i.test(m) ? 'Такая почта уже зарегистрирована — войдите.' : /network|fetch/i.test(m) ? 'Нет интернета.' : m, mode) }
      if (!r.data.session) return loginView('Подтвердите почту по ссылке из письма и войдите.', 'in');
      afterLogin()
    }
  }
  async function myHousehold() {
    const { data: u, error: ue } = await sb.auth.getUser();
    if (ue) { if (ue.status === 401 || ue.status === 403) return { noauth: true }; throw ue }
    if (!u || !u.user) return { noauth: true };
    const { data, error } = await sb.from('members').select('household').eq('user_id', u.user.id).maybeSingle();
    if (error) throw error; return { hh: data ? data.household : null, uid: u.user.id }
  }
  function houseView(err) {
    const g = gate(`<p style="margin-top:0">Чтобы вы вдвоём видели одно и то же меню, список и кладовку, нужен общий «дом».</p>
      <form id="jf"><label class="fld"><span>У меня есть код от второго человека</span><input type="text" id="jc" placeholder="Например K7Q2XP" autocomplete="off" style="text-transform:uppercase"></label>
      <button class="btn pri full">Присоединиться</button></form>
      <div class="note" style="text-align:center;margin:14px 0">или</div>
      <button class="btn full" id="nh">Создать новый дом</button>${err ? `<p class="banner" style="margin-top:12px">${esc(err)}</p>` : ''}
      <button class="btn full" id="lo" style="margin-top:22px;opacity:.7">Выйти из аккаунта</button>`);
    g.querySelector('#jf').onsubmit = async e => { e.preventDefault(); const c = g.querySelector('#jc').value.trim().toUpperCase(); if (!c) return;
      const { data, error } = await sb.rpc('join_household', { code: c }); if (error || !data) return houseView('Код не найден. Проверьте буквы и цифры.'); afterLogin() };
    g.querySelector('#nh').onclick = async () => { const { error } = await sb.rpc('create_household'); if (error) return houseView(error.message); afterLogin() };
    g.querySelector('#lo').onclick = async () => { await sb.auth.signOut(); loginView() };
  }
  let HH = null, UID = null;
  let booted = false;
  async function afterLogin() {
    try {
      const r = await myHousehold();
      if (r.noauth) { if (booted) { localStorage.removeItem('dl_hh'); location.reload(); return } return loginView() }
      if (!r.hh) { if (booted) { localStorage.removeItem('dl_hh'); location.reload(); return } return houseView() }
      UID = r.uid; LS('uid', UID);
      if (booted && r.hh === HH) return;
      if (booted) { LS('hh', r.hh); location.reload(); return }
      HH = r.hh; LS('hh', HH); closeGate(); booted = true; ready(true)
    } catch (e) {
      // нет сети: работаем с последним известным домом
      if (booted) return;
      if (LS('hh') && LS('uid')) { HH = LS('hh'); UID = LS('uid'); closeGate(); booted = true; ready(true) } else gate('<p class="banner">Нет интернета. Для первого входа нужно подключение.</p>')
    }
  }
  window.dealiciousLogout = async () => { await sb.auth.signOut(); localStorage.removeItem('dl_hh'); localStorage.removeItem('dl_cache'); location.reload() };
  window.dealiciousHouse = () => HH;

  // ---------- db adapter (Firestore-like)
  function makeDb() {
    const cache = new Map(Object.entries(LS('cache') || {}));
    const docSubs = new Map(), colSubs = new Map();
    let loaded = false, saveT = 0;
    const persist = () => { clearTimeout(saveT); saveT = setTimeout(() => LS('cache', Object.fromEntries(cache)), 300) };
    const snapDoc = (p, fromCache) => ({ exists: cache.has(p), data: () => structuredClone(cache.get(p)), metadata: { fromCache: !!fromCache } });
    const snapCol = c => ({ docs: [...cache.entries()].filter(([p]) => p.startsWith(c + '/') && p.split('/').length === 2).map(([p, d]) => ({ id: p.slice(c.length + 1), data: () => structuredClone(d) })) });
    const emit = p => { (docSubs.get(p) || []).forEach(f => f(snapDoc(p, !loaded))); const c = p.split('/')[0]; (colSubs.get(c) || []).forEach(f => f(snapCol(c))) };
    const emitAll = () => { for (const p of docSubs.keys()) (docSubs.get(p) || []).forEach(f => f(snapDoc(p, !loaded))); for (const c of colSubs.keys()) (colSubs.get(c) || []).forEach(f => f(snapCol(c))) };
    // pending writes survive offline / reload
    let queue = LS('queue') || [];
    const flushQ = async () => {
      while (queue.length) {
        const w = queue[0]; let r;
        if (w.del) r = await sb.from('docs').delete().eq('household', HH).eq('path', w.p);
        else r = await sb.from('docs').upsert({ household: HH, path: w.p, data: w.d, updated_at: new Date().toISOString() });
        if (r.error) { if (/fetch|network/i.test(r.error.message || '')) return; console.warn(r.error) }
        queue.shift(); LS('queue', queue)
      }
    };
    window.addEventListener('online', () => { flushQ(); load() });
    async function load() {
      const all = []; let from = 0;
      for (;;) { const { data, error } = await sb.from('docs').select('path,data').eq('household', HH).range(from, from + 999); if (error) return; all.push(...data); if (data.length < 1000) break; from += 1000 }
      const pend = new Set(queue.map(w => w.p));
      for (const k of [...cache.keys()]) if (!pend.has(k)) cache.delete(k);
      for (const r of all) if (!pend.has(r.path)) cache.set(r.path, r.data);
      loaded = true; persist(); emitAll()
    }
    sb.channel('hh-' + HH).on('postgres_changes', { event: '*', schema: 'public', table: 'docs', filter: 'household=eq.' + HH }, pl => {
      const rec = pl.eventType === 'DELETE' ? pl.old : pl.new; if (!rec || !rec.path) return;
      if (queue.some(w => w.p === rec.path)) return;
      if (pl.eventType === 'DELETE') cache.delete(rec.path); else cache.set(rec.path, rec.data);
      persist(); emit(rec.path)
    }).subscribe(st => { if (st === 'SUBSCRIBED' && loaded) load() });
    document.addEventListener('visibilitychange', () => { if (!document.hidden) { flushQ(); load() } });
    flushQ().then(load);
    const write = (p, d) => { cache.set(p, structuredClone(d)); persist(); queue = queue.filter(w => w.p !== p).concat({ p, d }); LS('queue', queue); emit(p); return flushQ() };
    const remove = p => { cache.delete(p); persist(); queue = queue.filter(w => w.p !== p).concat({ p, del: true }); LS('queue', queue); emit(p); return flushQ() };
    const doc = p => ({
      set: d => write(p, d), delete: () => remove(p),
      onSnapshot: (fn, err) => { (docSubs.get(p) || docSubs.set(p, new Set()).get(p)).add(fn); if (cache.size || loaded) setTimeout(() => fn(snapDoc(p, !loaded))); return () => docSubs.get(p).delete(fn) }
    });
    return {
      doc,
      collection: c => ({ doc: id => doc(c + '/' + id), onSnapshot: (fn) => { (colSubs.get(c) || colSubs.set(c, new Set()).get(c)).add(fn); if (cache.size || loaded) setTimeout(() => fn(snapCol(c))); return () => colSubs.get(c).delete(fn) } })
    }
  }

  let dbInst = null;
  window.claude = {
    use: async name => {
      if (name === 'db') { await readyP; return dbInst || (dbInst = makeDb()) }
      if (name === 'user') { await readyP; return { id: async () => UID } }
      if (name === 'desktop') return {
        install: {
          state: async () => (matchMedia('(display-mode: standalone)').matches || navigator.standalone) ? 'standalone' : deferredPrompt ? 'available' : 'manual',
          request: async () => { if (!deferredPrompt) return; deferredPrompt.prompt(); await deferredPrompt.userChoice; deferredPrompt = null }
        }
      };
      return null
    }
  };
  sb.auth.onAuthStateChange(ev => { if (ev === 'SIGNED_OUT') { HH = null } });
  // старт: если вход уже был — сразу пускаем (работает и без интернета)
  if (LS('hh') && LS('uid')) { HH = LS('hh'); UID = LS('uid'); booted = true; ready(true); if (navigator.onLine) afterLogin() }
  else document.addEventListener('DOMContentLoaded', async () => { const { data } = await sb.auth.getSession(); data.session ? afterLogin() : loginView() });
})();
