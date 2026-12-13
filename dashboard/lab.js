/* 4. Calcul en direct : relancer une ou plusieurs méthodes sur une instance et suivre le calcul (server.py + live_worker.py). */
(function () {
  const A = window.APP, D = A.D, X = A.demo;
  const {el, sv, svg, hover, legend, fmt} = A;
  const main = document.getElementById('main');
  const {km, pct, dur, INFO, statusText, statusChip, shortStatus, stt, CLS, SEASON, CMPI, fig, tab, mapKey, KEY_BASE} = X;
  const GROUPS = [
    ['Heuristiques constructives', ['voronoi_free', 'random', 'voronoi', 'sweep', 'savings', 'mergetree', 'tomato']],
    ['PLNE exacts', ['naive', 'compact', 'compact_ws']],
    ['Hybride', ['final']],
  ];
  const ORDER = GROUPS.flatMap(g => g[1]);
  const COLOR = {final: '--s1', compact: '--s7', compact_ws: '--s3', naive: '--s4'};
  const colorOf = m => COLOR[m] || '--s2';
  const LONG = new Set(['naive', 'compact', 'compact_ws', 'final']);
  const LS = {inst: null, cls: 'all', q: '', methods: new Set(['voronoi', 'savings', 'mergetree', 'compact', 'final']), tl: 60, threads: 2, parallel: true,
    online: null, info: null, list: null, geo: {}, run: null, sel: 'best', ui: null};
  const prevSub = A.subOf;
  A.subOf = page => page === 'lab' ? LS.inst : (prevSub ? prevSub(page) : null);

  // ---------------------------------------------------------------- serveur
  // Page ouverte comme fichier (double-clic) : pas de serveur possible, on n'appelle pas l'API.
  const FILE_MODE = location.protocol === 'file:';
  async function ping() {
    try {
      if (FILE_MODE) throw new Error('file');
      const r = await fetch('api/ping', {cache: 'no-store'});
      if (!r.ok) throw new Error(r.status);
      LS.info = await r.json();
      LS.online = true;
    } catch (e) { LS.online = false; }
    const s = document.getElementById('srv');
    if (s) {
      const busy = LS.run && !LS.run.done;
      s.innerHTML = '';
      s.append(el('span', {class: 'dot' + (LS.online ? (busy ? ' busy' : ' on') : '')}),
        el('span', {}, 'serveur de calcul : ' + (LS.online ? (busy ? 'occupé' : `actif, Gurobi ${LS.info.gurobi || '?'}`) : 'arrêté')));
    }
    return LS.online;
  }
  document.addEventListener('DOMContentLoaded', () => ping());

  async function instances() {
    if (LS.list) return LS.list;
    if (LS.online) {
      try { LS.list = await (await fetch('api/instances')).json(); return LS.list; } catch (e) { /* repli ci-dessous */ }
    }
    LS.list = D.compare.instances.map(i => ({name: i.name, cls: i.cls, season: i.season, density: i.dens, n_loads: i.loads, n_sources: i.sources, n_nodes: i.nodes, infeasible_folder: false}));
    return LS.list;
  }
  async function geometry(name) {
    if (LS.geo[name]) return LS.geo[name];
    const tr = window.TRACES && window.TRACES[name];
    if (tr) return (LS.geo[name] = tr.geo);
    if (X.IDX.some(x => x.name === name)) { try { return (LS.geo[name] = (await X.loadTrace(name)).geo); } catch (e) { /* repli : serveur */ } }
    if (FILE_MODE || !LS.online) throw new Error('géométrie disponible seulement avec le serveur local');
    const r = await fetch('api/geo?name=' + encodeURIComponent(name));
    if (!r.ok) throw new Error('géométrie indisponible');
    return (LS.geo[name] = await r.json());
  }

  // ---------------------------------------------------------------- calcul
  async function launch() {
    if (!LS.inst || !LS.methods.size) return;
    stop(true);
    const methods = ORDER.filter(m => LS.methods.has(m));
    const geo = await geometry(LS.inst);
    const r = await fetch('api/run', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({name: LS.inst, methods, time_limit: LS.tl, threads: LS.threads, parallel: LS.parallel})});
    const js = await r.json();
    if (!r.ok) { alert(js.error || 'échec du lancement'); return; }
    const run = {id: js.id, name: LS.inst, geo, methods, tl: js.time_limit, threads: js.threads, parallel: LS.parallel, t0: performance.now(), done: false,
      lanes: Object.fromEntries(methods.map(m => [m, {m, events: [], state: 'attente', dirty: true, built: null, t0: null, t1: null}])), feed: []};
    LS.run = run; LS.sel = 'best';
    const es = new EventSource('api/stream?id=' + run.id);
    run.es = es;
    es.onmessage = msg => {
      const ev = JSON.parse(msg.data);
      if (ev.k === 'eof') { run.done = true; es.close(); ping(); refresh(true); return; }
      const ln = run.lanes[ev.m];
      if (!ln) return;
      const now = performance.now();
      if (ev.k === 'spawn') ln.state = 'démarrage';
      else if (ev.k === 'loading' || ev.k === 'loaded') ln.state = 'chargement';
      else if (ev.k === 'begin') { ln.state = 'en cours'; ln.t0 = now; }
      else if (ev.k === 'end') { ln.state = 'terminé'; ln.t1 = now; ln.events.push(ev); }
      else if (ev.k === 'error') { ln.state = 'erreur'; ln.err = ev.msg; ln.t1 = now; run.feed.push({m: ev.m, t: ev.wall, h: `<b style="color:var(--st-viol)">erreur</b> : ${esc(ev.msg || '')}`}); }
      else if (ev.k === 'stopped') { ln.state = 'arrêté'; ln.t1 = now; }
      if (!['spawn', 'loading', 'loaded', 'end', 'error', 'stopped'].includes(ev.k)) ln.events.push(ev);
      ln.dirty = true;
    };
    es.onerror = () => { if (run.done) es.close(); };
    ping();
    A.render('lab');
  }
  function stop(silent) {
    const run = LS.run;
    if (!run || run.done) return;
    fetch('api/stop?id=' + run.id, {method: 'POST'}).catch(() => {});
    if (run.es) run.es.close();
    Object.values(run.lanes).forEach(l => { if (!['terminé', 'erreur'].includes(l.state)) { l.state = 'arrêté'; l.t1 = performance.now(); } });
    run.done = true;
    ping();
    if (!silent) A.render('lab');
  }
  const esc = s => String(s).replace(/[&<>]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c]));

  function laneRun(ln) {
    if (ln.dirty || !ln.built) { ln.built = ln.events.length ? X.buildRun(ln.events, LS.run.geo, ln.m) : null; ln.dirty = false; }
    return ln.built;
  }
  function laneBest(ln) {
    // meilleur état connu d'une méthode : réseau, J, couverture, borne
    const r = laneRun(ln);
    if (!r) return null;
    const f = r.frames[r.frames.length - 1];
    const own = X.owners(LS.run.geo, f.net);
    const lbs = [...r.series.lp.map(p => p[1]), ...r.series.bnd.map(p => p[2])].filter(v => v !== null && v !== undefined);
    const e = r.end;
    return {r, f, J: e ? e.J : f.J, cov: e ? e.cov : own.cov, feasible: e ? e.feasible : null, lb: e && e.LB ? e.LB : (lbs.length ? Math.max(...lbs) : null), end: e};
  }

  // ---------------------------------------------------------------- page
  A.pages.lab = async sub => {
    if (sub) LS.inst = sub;
    main.append(...A.head('4', 'Calcul en direct', 'Chaque méthode tourne dans son propre processus sur cette machine, avec les algorithmes et Gurobi de l\'étude ; réseaux, bornes et temps arrivent au fil du calcul. Rien n\'est écrit dans les résultats de campagne.'));
    const holder = el('div', {}, el('p', {class: 'empty'}, el('span', {class: 'spin'}), ' connexion au serveur de calcul…'));
    main.append(holder);
    await ping();
    if (!document.body.contains(holder)) return;
    holder.innerHTML = '';
    if (!LS.online) holder.append(el('p', {class: 'note', style: 'margin:0 0 18px'},
      el('b', {}, 'Serveur de calcul arrêté. '), FILE_MODE ? 'La page est ouverte comme fichier : ' : 'Arrêter l\'ancien serveur statique s\'il tourne, puis ',
      'lancer ', el('code', {}, 'dashboard.bat'), ' (ou ', el('code', {}, 'python dashboard/server.py --open'), ' depuis la racine du dépôt). Les sections 1 à 3 fonctionnent sans lui. ',
      el('button', {class: 'b', style: 'height:24px;margin-left:6px', onclick: () => A.render('lab')}, 'Réessayer')));
    const list = await instances();
    if (!LS.inst) LS.inst = (X.IDX.find(x => x.cls === 'Moyen') || X.IDX[0] || list[0]).name;
    const grid = el('div', {class: 'labg'});
    holder.append(grid);
    grid.append(form(list), results());
  };

  function form(list) {
    const box = el('div', {class: 'form'});
    // ---- instance
    const q = el('input', {type: 'search', placeholder: 'filtrer : N250, S6, 0.20, Hiver…', value: LS.q, 'aria-label': 'Rechercher une instance', style: 'flex:1;min-width:0'});
    const cls = el('select', {'aria-label': 'Taille', onchange: e => { LS.cls = e.target.value; fill(); }});
    [['all', 'toutes'], ['Petit', 'Petit'], ['Moyen', 'Moyen'], ['Grand', 'Grand'], ['TrèsGrand', 'Très grand']].forEach(([v, l]) => { const o = el('option', {value: v}, l); if (LS.cls === v) o.selected = true; cls.append(o); });
    const ul = el('div', {class: 'ilist', role: 'listbox'});
    const traced = new Set(X.IDX.map(x => x.name));
    function fill() {
      ul.innerHTML = '';
      const words = LS.q.toLowerCase().split(/\s+/).filter(Boolean);
      list.filter(r => (LS.cls === 'all' || r.cls === LS.cls) && words.every(w => r.name.toLowerCase().includes(w))).forEach(r => {
        const ci = CMPI[r.name];
        const tags = [String(r.n_loads)];
        if (r.infeasible_folder || (ci && ci.inf)) tags.push('inf.'); else if (ci && ci.opt) tags.push('opt.');
        ul.append(el('button', {class: r.name === LS.inst ? 'on' : '', role: 'option', title: r.name, onclick: () => { LS.inst = r.name; A.render('lab'); }},
          el('span', {style: 'overflow:hidden;text-overflow:ellipsis'}, r.name + (traced.has(r.name) ? '*' : '')), el('small', {}, tags.join(' · '))));
      });
      const on = ul.querySelector('.on');
      if (on) on.scrollIntoView({block: 'nearest'});
    }
    q.addEventListener('input', () => { LS.q = q.value; fill(); });
    const cur = list.find(r => r.name === LS.inst);
    const ci = CMPI[LS.inst];
    box.append(el('fieldset', {}, el('legend', {}, 'Instance'),
      el('div', {style: 'display:flex;gap:6px;margin-top:4px'}, q, cls), ul,
      el('div', {class: 'info'}, 'charges · opt. : optimum connu · inf. : infaisable · * : trace enregistrée'),
      el('div', {class: 'info', style: 'color:var(--text-2);margin-top:8px'}, cur ? `${CLS[cur.cls]} · densité ${String(cur.density).replace('.', ',')} · ${SEASON[cur.season]} · ${cur.n_loads} charges, ${cur.n_sources} sources, ${fmt(cur.n_nodes, 0)} noeuds` : '',
        ci && ci.ub ? el('div', {}, `Référence : ${km(ci.ub, 2)}${ci.opt ? ' (optimum prouvé)' : ci.lb ? `, borne ${km(ci.lb, 2)}` : ''}`) : (ci && ci.inf ? el('div', {}, 'Prouvée infaisable.') : null),
        traced.has(LS.inst) ? el('div', {}, el('a', {href: '#anim/' + encodeURIComponent(LS.inst), onclick: e => { e.preventDefault(); A.render('anim', LS.inst); }}, 'Trace enregistrée (section 2)')) : null)));
    requestAnimationFrame(fill);
    // ---- méthodes
    const boxes = {};
    const presets = el('div', {class: 'presets'}, ...[
      ['heuristiques', ['voronoi_free', 'random', 'voronoi', 'sweep', 'savings', 'mergetree', 'tomato']],
      ['course PLNE', ['compact', 'final']], ['démo', ['voronoi', 'savings', 'mergetree', 'compact', 'final']], ['tout', ORDER], ['aucune', []],
    ].map(([l, ms]) => el('button', {onclick: () => { LS.methods = new Set(ms); Object.entries(boxes).forEach(([m, b]) => { b.checked = LS.methods.has(m); }); warn(); }}, l)));
    const mc = el('div', {class: 'mcheck'});
    GROUPS.forEach(([g, ms]) => {
      mc.append(el('div', {class: 'fam'}, g));
      ms.forEach(m => {
        const cb = el('input', {type: 'checkbox'});
        cb.checked = LS.methods.has(m);
        cb.addEventListener('change', () => { if (cb.checked) LS.methods.add(m); else LS.methods.delete(m); warn(); });
        boxes[m] = cb;
        mc.append(el('label', {title: INFO[m].how}, cb, INFO[m].name, el('small', {}, INFO[m].exp)));
      });
    });
    box.append(el('fieldset', {}, el('legend', {}, 'Méthodes'), presets, mc));
    // ---- paramètres
    const tl = el('input', {type: 'range', min: 10, max: 600, step: 10, value: LS.tl, 'aria-label': 'Limite de temps'});
    const tlo = el('output', {}, dur(LS.tl));
    tl.addEventListener('input', () => { LS.tl = +tl.value; tlo.textContent = dur(LS.tl); warn(); });
    const maxT = Math.max(1, Math.min(8, (LS.info && LS.info.cores) || 8));
    const th = el('input', {type: 'range', min: 1, max: maxT, step: 1, value: Math.min(LS.threads, maxT), 'aria-label': 'Threads par PLNE'});
    const tho = el('output', {}, String(LS.threads));
    th.addEventListener('input', () => { LS.threads = +th.value; tho.textContent = th.value; warn(); });
    const par = el('select', {'aria-label': 'Ordonnancement', style: 'width:100%', onchange: e => { LS.parallel = e.target.value === '1'; warn(); }});
    [['1', 'en parallèle (course)'], ['0', 'l\'une après l\'autre']].forEach(([v, l]) => { const o = el('option', {value: v}, l); if ((LS.parallel ? '1' : '0') === v) o.selected = true; par.append(o); });
    const wbox = el('div', {});
    const running = LS.run && !LS.run.done;
    const go = el('button', {class: 'b pri', style: 'flex:1', onclick: () => launch()}, running ? 'Relancer' : 'Lancer');
    const st = el('button', {class: 'b', onclick: () => stop()}, 'Arrêter');
    go.disabled = !LS.online; st.disabled = !running;
    box.append(el('fieldset', {}, el('legend', {}, 'Paramètres'),
      el('div', {class: 'rowf'}, el('span', {}, 'Limite par PLNE'), tl, tlo),
      el('div', {class: 'rowf'}, el('span', {}, 'Threads par PLNE'), th, tho),
      el('div', {class: 'rowf', style: 'grid-template-columns:112px 1fr'}, el('span', {}, 'Exécution'), par), wbox,
      el('div', {style: 'display:flex;gap:8px;margin-top:12px'}, go, st)));
    function warn() {
      wbox.innerHTML = '';
      const ms = [...LS.methods];
      const nm = ms.filter(m => LONG.has(m)).length;
      const msgs = [];
      if (!ms.length) msgs.push('Cocher au moins une méthode.');
      if (cur && ['Grand', 'TrèsGrand'].includes(cur.cls) && ms.some(m => ['naive', 'compact', 'compact_ws'].includes(m)))
        msgs.push('Grande instance : un PLNE sans bon départ peut dépasser fortement sa limite (observé : 5 600 s pour 300 s, racine non terminée).');
      if (cur && cur.cls === 'TrèsGrand' && ms.includes('naive')) msgs.push('PLNE naïf sur une très grande instance : mémoire importante.');
      if (LS.parallel && nm * (LS.threads + 1) > 12) msgs.push(`Environ ${nm * (LS.threads + 1)} coeurs occupés ; rester vers 10 sur ce portable.`);
      const est = LS.parallel ? (nm ? LS.tl : 10) : nm * LS.tl + 10;
      wbox.append(el('div', {class: 'info'}, `Durée maximale prévue : ~${dur(est)}.`));
      msgs.forEach(m => wbox.append(el('p', {class: 'note', style: 'font-size:12px'}, m)));
      go.disabled = !LS.online || !ms.length;
    }
    warn();
    return box;
  }

  function results() {
    const col = el('div', {style: 'min-width:0'});
    const run = LS.run && LS.run.name === LS.inst ? LS.run : null;
    const lanesBox = el('div', {});
    const cv = el('canvas', {}), ov = el('div', {class: 'ov'});
    const show = el('span', {});
    const mapFig = fig('4.1', el('div', {}, run ? el('div', {class: 'ctl', style: 'margin-top:0'}, el('span', {class: 'lab'}, 'réseau affiché'), show) : null,
      el('div', {class: 'bigmap'}, cv, ov, el('div', {class: 'zoomhint'}, 'molette : zoom · double-clic : recadrer')), mapKey([...KEY_BASE, ['bad', 'hors limites']], true)),
      run ? `Meilleur réseau courant sur <span class="mono">${LS.inst}</span>.` : `Instance <span class="mono">${LS.inst}</span>, avant calcul.`);
    const chartBox = el('div', {});
    const chartFig = fig('4.2', chartBox, 'Meilleure solution complète (trait épais) et borne inférieure (trait fin) ; heuristiques : un point à la fin. Temps depuis le lancement, échelle log.');
    const logBox = el('div', {class: 'log', style: 'max-height:300px'});
    if (run) col.append(lanesBox, mapFig, chartFig, el('div', {class: 'lh'}, 'Journal'), logBox);
    else {
      col.append(el('p', {class: 'empty', style: 'padding-top:0'}, LS.run && !LS.run.done ? `Un calcul tourne sur ${LS.run.name}. ` : '', 'Choisir les méthodes, puis « Lancer ».'), mapFig);
      mapFig.style.marginTop = '0';
    }
    let map = null, lastSig = '', lastFrame = null;
    geometry(LS.inst).then(geo => {
      if (!document.body.contains(cv)) return;
      map = new X.NetMap(cv, geo, {interactive: true});
      A.onLeave(() => { map.destroy(); window.removeEventListener('mouseup', map.up); });
      if (!run) { ov.textContent = X.describe(geo); map.setState({net: new Set()}, false); }
      refresh(true);
    }).catch(e => { ov.textContent = 'Géométrie indisponible : ' + e.message; });
    LS.ui = {
      refresh(force) {
        if (!run || !map) return;
        const lanes = run.methods.map(m => run.lanes[m]);
        const bests = Object.fromEntries(lanes.map(l => [l.m, laneBest(l)]));
        // méthode affichée
        let shown = LS.sel;
        if (shown === 'best' || !bests[shown]) {
          let b = null;
          lanes.forEach(l => {
            const x = bests[l.m];
            if (!x || !x.f.net.size) return;
            const key = [-(x.cov >= 1 - 1e-9 && x.feasible !== false ? 1 : 0), -x.cov, x.J ?? Infinity];
            if (!b || key[0] < b.key[0] || (key[0] === b.key[0] && (key[1] < b.key[1] || (key[1] === b.key[1] && key[2] < b.key[2])))) b = {m: l.m, key};
          });
          shown = b ? b.m : null;
        }
        const sig = run.methods.map(m => run.lanes[m].state).join() + LS.sel;
        if (force || sig !== lastSig) {
          lastSig = sig;
          const s = el('select', {'aria-label': 'Réseau affiché', onchange: e => { LS.sel = e.target.value; refresh(true); }});
          [['best', 'le meilleur'], ...run.methods.map(m => [m, INFO[m].name])].forEach(([v, l]) => { const o = el('option', {value: v}, l); if (LS.sel === v) o.selected = true; s.append(o); });
          show.innerHTML = '';
          show.append(s);
        }
        if (shown && bests[shown]) {
          const x = bests[shown];
          if (x.f !== lastFrame) { lastFrame = x.f; map.setState(X.stateOf(x.f), true); }
          ov.innerHTML = `J <b>${x.J ? fmt(x.J, 2) : '–'}</b> km · ${INFO[shown].name} · couv. ${pct(x.cov, 0)}` + (x.end ? ` · ${shortStatus(x.end)}` : '');
        }
        // ---- tableau des méthodes
        const tb = el('tbody', {});
        lanes.forEach(l => {
          const x = bests[l.m];
          const el0 = l.t0 ? ((l.t1 || performance.now()) - l.t0) / 1000 : null;
          const stc = l.state === 'en cours' ? stt('--accent', 'en cours', 'run') :
            l.state === 'terminé' ? statusChip(x && x.end) : l.state === 'erreur' ? stt('--st-viol', 'erreur') : stt('--st-none', l.state);
          if (l.state === 'erreur' && l.err) stc.title = l.err;
          const gap = x && x.J && x.lb && x.feasible !== false && x.cov >= 1 - 1e-9 ? Math.max(0, (x.J - x.lb) / x.J) : null;
          tb.append(el('tr', {class: shown === l.m ? 'sel' : '', onclick: () => { LS.sel = l.m; refresh(true); }},
            el('td', {}, el('span', {class: 'sw', style: `background:var(${colorOf(l.m)});margin-right:8px`}), INFO[l.m].name),
            el('td', {}, stc), el('td', {class: 'num'}, el0 !== null ? dur(x && x.end ? x.end.time : el0) : '–'),
            el('td', {class: 'num'}, x && x.J ? fmt(x.J, 2) : '–'), el('td', {class: 'num'}, x ? pct(x.cov, 0) : '–'),
            el('td', {class: 'num'}, x && x.lb ? fmt(x.lb, 1) : '–'), el('td', {class: 'num'}, x && x.end && x.end.status === 'OPTIMAL' ? '0 %' : gap !== null ? pct(gap, 2) : '–')));
          if (l.state === 'erreur' && l.err) tb.append(el('tr', {}, el('td', {colspan: 7, class: 'mono', style: 'font-size:11px;white-space:pre-wrap;color:var(--text-2)'}, l.err.slice(-600))));
        });
        const ci = CMPI[run.name];
        const mode = run.parallel ? 'en parallèle' : 'l\'une après l\'autre';
        let ref = '';
        if (ci && ci.ub) ref = `Référence de campagne : ${km(ci.ub, 2)}${ci.opt ? ' (optimum prouvé)' : ''}${ci.lb && !ci.opt ? ', meilleure borne ' + km(ci.lb, 2) : ''}. `;
        const heads = ['Méthode', 'État', 'Temps', 'J (km)', 'Couverture', 'Borne (km)', 'Écart'].map((h, i) => el('th', {class: i >= 2 ? 'num' : ''}, h));
        lanesBox.innerHTML = '';
        lanesBox.append(tab('4.1', `Calcul ${run.done ? 'terminé' : 'en cours'} sur <span class="mono">${run.name}</span> : limite ${dur(run.tl)} par PLNE, ${run.threads} thread${run.threads > 1 ? 's' : ''}, ${mode}. Cliquer une ligne pour afficher son réseau.`,
          el('table', {class: 'bt hov lanes'}, el('thead', {}, el('tr', {}, heads)), tb)),
          el('p', {class: 'fn', style: 'margin-top:-20px;margin-bottom:20px'}, ref + 'Écart = (J − borne) / J, avec la borne de la méthode elle-même.'));
        // ---- courbes
        chartBox.innerHTML = '';
        chartBox.append(liveChart(run, lanes, bests, ci),
          legend([...new Set(run.methods.map(m => LONG.has(m) ? m : 'heur'))].map(m => [m === 'heur' ? '--s2' : colorOf(m), m === 'heur' ? 'heuristiques' : INFO[m].name])));
        // ---- journal
        const items = [];
        lanes.forEach(l => { const r = laneRun(l); if (r) r.feed.forEach(f => items.push({...f, m: l.m, w: (l.t0 ? (l.t0 - run.t0) / 1000 : 0) + f.t})); });
        run.feed.forEach(f => items.push({...f, w: f.t}));
        items.sort((a, b) => b.w - a.w);
        logBox.innerHTML = '';
        items.slice(0, 80).forEach(x => logBox.append(el('div', {html: `<span class="tm">${dur(x.w)}</span><span><span style="color:var(--text-3)">${INFO[x.m] ? INFO[x.m].name : ''} ·</span> ${x.h}</span>`})));
      },
    };
    A.onLeave(() => { LS.ui = null; });
    return col;
  }

  function refresh(force) { if (LS.ui) LS.ui.refresh(force); }
  function tick() {
    const run = LS.run;
    if (run && LS.ui && (!run.done || Object.values(run.lanes).some(l => l.dirty))) refresh(false);
    setTimeout(tick, 300);
  }
  tick();

  function liveChart(run, lanes, bests, ci) {
    const W = 760, H = 270, L = 48, R = 12, T = 16, B = 38;
    const s = svg(W, H);
    const now = (performance.now() - run.t0) / 1000;
    const tmax = Math.max(5, ...lanes.map(l => l.t0 ? ((l.t1 || performance.now()) - run.t0) / 1000 : 0), run.done ? 0 : now);
    const x = v => L + (W - L - R) * Math.log10(1 + v) / Math.log10(1 + tmax);
    const pts = [];
    lanes.forEach(l => {
      const b = bests[l.m];
      if (!b) return;
      const off = l.t0 ? (l.t0 - run.t0) / 1000 : 0;
      const sols = [...b.r.series.sol.filter(p => p.J !== null).map(p => [p.t + off, p.J]), ...b.r.series.lns.filter(p => !p.unc).map(p => [p.t + off, p.J])];
      if (b.end && b.end.feasible && b.end.J) sols.push([b.end.t + off, b.end.J]);
      const lbs = [...b.r.series.lp.map(p => [p[0] + off, p[1]]), ...b.r.series.bnd.map(p => [p[0] + off, p[2]])].filter(p => p[1] !== null && p[1] > 0);
      pts.push({l, sols: sols.sort((a, c) => a[0] - c[0]), lbs: lbs.sort((a, c) => a[0] - c[0]), off});
    });
    const vals = pts.flatMap(p => [...p.sols.map(q => q[1]), ...p.lbs.map(q => q[1])]);
    if (ci && ci.ub) vals.push(ci.ub);
    if (!vals.length) { sv('text', {x: W / 2, y: H / 2, 'text-anchor': 'middle'}, s).textContent = 'en attente des premières solutions'; return s; }
    const ref = Math.min(...vals);
    let lo = Math.max(Math.min(...vals), ref * 0.55), hi = Math.min(Math.max(...vals), ref * 1.6);
    const pad = (hi - lo) * 0.07 || 5; lo -= pad; hi += pad;
    const y = v => T + (H - T - B) * (1 - (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo));
    const step = Math.pow(10, Math.floor(Math.log10((hi - lo) / 4)));
    for (let v = Math.ceil(lo / step) * step; v <= hi; v += step * ((hi - lo) / step > 8 ? 2 : 1)) { sv('line', {x1: L, x2: W - R, y1: y(v), y2: y(v), class: 'grid'}, s); sv('text', {x: L - 6, y: y(v) + 4, 'text-anchor': 'end'}, s).textContent = fmt(v, 0); }
    [0, 1, 5, 10, 30, 60, 120, 300, 600, 1200, 1800].filter(v => v <= tmax).forEach(v => { sv('line', {x1: x(v), x2: x(v), y1: T, y2: H - B, class: 'grid'}, s); sv('text', {x: x(v), y: H - B + 16, 'text-anchor': 'middle'}, s).textContent = v < 60 ? v + ' s' : v / 60 + ' min'; });
    sv('text', {x: L - 6, y: T - 5, 'text-anchor': 'end', class: 'ax'}, s).textContent = 'J (km)';
    sv('text', {x: W - R, y: H - 4, 'text-anchor': 'end', class: 'ax'}, s).textContent = 'temps depuis le lancement (échelle log)';
    if (ci && ci.ub) {
      sv('line', {x1: L, x2: W - R, y1: y(ci.ub), y2: y(ci.ub), style: `stroke:var(${ci.opt ? '--st-opt' : '--text-3'});stroke-width:1.2`}, s);
      sv('text', {x: L + 6, y: y(ci.ub) - 5, 'text-anchor': 'start', style: 'font-size:11px;paint-order:stroke;stroke:var(--surface-1);stroke-width:4px;stroke-linejoin:round'}, s).textContent = (ci.opt ? 'optimum ' : 'meilleure connue ') + km(ci.ub, 1);
    }
    pts.forEach(p => {
      const c = LONG.has(p.l.m) ? colorOf(p.l.m) : '--s2';
      const end = p.l.t1 ? (p.l.t1 - run.t0) / 1000 : now;
      if (!LONG.has(p.l.m)) {
        const b = bests[p.l.m];
        if (b && b.end && b.end.J) {
          const dot = sv('circle', {cx: x((b.end.t || 0) + p.off), cy: y(b.end.J), r: 5, style: b.end.feasible ? `fill:var(${c});stroke:var(--surface-1);stroke-width:2` : `fill:var(--surface-1);stroke:var(${b.end.viol ? '--st-viol' : '--st-part'});stroke-width:2`}, s);
          hover(dot, () => `<b>${INFO[p.l.m].name}</b><br>${km(b.end.J, 2)} · ${statusText(b.end)}<br>${dur(b.end.time)}`);
        }
        return;
      }
      let bj = Infinity, d = '';
      p.sols.forEach(([t, J]) => { if (J < bj - 1e-9) { d += d ? ` H${x(t)} V${y(J)}` : `M${x(t)},${y(J)}`; bj = J; } });
      if (d) sv('path', {d: d + ` H${x(end)}`, style: `fill:none;stroke:var(${c});stroke-width:2.2`}, s);
      let bl = -Infinity, d2 = '';
      p.lbs.forEach(([t, v]) => { if (v > bl + 1e-9) { d2 += d2 ? ` H${x(t)} V${y(v)}` : `M${x(t)},${y(v)}`; bl = v; } });
      if (d2) sv('path', {d: d2 + ` H${x(end)}`, style: `fill:none;stroke:var(${c});stroke-width:1.3;opacity:.5`}, s);
    });
    if (!run.done) sv('line', {x1: x(now), x2: x(now), y1: T, y2: H - B, style: 'stroke:var(--text-3)'}, s);
    return s;
  }
})();
