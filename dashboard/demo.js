/* Démonstration : carte animée des réseaux, lecteur de traces, pages Accueil, Algorithmes en action, Comparer.
   Les traces (traces/*.js) sont produites par build_traces.py ; les résultats de campagne viennent de data.js. */
(function () {
  const A = window.APP, D = A.D;
  const {el, sv, svg, showTip, hideTip, hover, legend, fmt, css} = A;
  const main = document.getElementById('main');
  const IDX = window.TRACE_INDEX || [];
  const CMP = D.compare || {methods: [], instances: [], showcase: []};
  const CMPI = Object.fromEntries(CMP.instances.map(i => [i.name, i]));
  const CLASSES = ['Petit', 'Moyen', 'Grand', 'TrèsGrand'];
  const CLS = {Petit: 'Petit', Moyen: 'Moyen', Grand: 'Grand', 'TrèsGrand': 'Très grand'};
  const DENS = ['0.15', '0.20', '0.25'];
  const SEASON = {Ete: 'été', Hiver: 'hiver'};
  const PAL = ['--s1', '--s2', '--s3', '--s4', '--s5', '--s6', '--s7', '--s8'];
  const HEUR = ['voronoi_free', 'random', 'voronoi', 'sweep', 'savings', 'mergetree', 'tomato'];
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  // ---------------------------------------------------------------- textes des méthodes
  const INFO = {
    voronoi_free: {name: 'Voronoi libre', exp: 'E1', how: 'Chaque noeud rejoint la source la plus proche (Dijkstra multi-sources) ; un arbre de Steiner relie les charges de chaque cellule. Les limites des départs sont ignorées.'},
    random: {name: 'Aléatoire', exp: 'E7', how: 'Charges prises dans un ordre aléatoire ; chacune rejoint une option faisable tirée au hasard. Référence sans heuristique.'},
    voronoi: {name: 'Voronoi réparé', exp: 'E7', how: 'Croissance simultanée des départs par distance croissante ; un départ s\'arrête avant de dépasser une limite. Les charges restantes sont insérées au moindre coût.'},
    sweep: {name: 'Balayage', exp: 'E7', how: 'Balayage angulaire autour de chaque source ; un groupe est fermé dès qu\'il dépasserait une limite (Gillett–Miller). Un groupe donne un départ.'},
    savings: {name: 'Économies', exp: 'E7', how: 'Fusion des groupes par économies décroissantes s(i, j) = d(r, i) + d(r, j) − d(i, j), tant que le groupe reste faisable (Clarke–Wright).'},
    mergetree: {name: 'Arbre de fusion H0', exp: 'E7', how: 'Fusion des charges par distance croissante, comme l\'arbre de fusion (homologie H0) d\'une filtration de Rips, tant que le groupe reste faisable.'},
    tomato: {name: 'ToMATo', exp: 'E7', how: 'Densité de puissance, montée de gradient sur le graphe des k plus proches voisins, fusion des modes peu persistants, puis découpe par capacité.'},
    compact: {name: 'PLNE compact seul', exp: 'E3', how: 'PLNE sans indice de départ : arc construit x, longueur g et puissance p sous l\'arc ; limites imposées sur l\'arc de tête. Gurobi sans solution initiale ni coupes ajoutées.'},
    final: {name: 'Algorithme final', exp: 'E9', how: 'Dépistage d\'infaisabilité, meilleure de 5 heuristiques, réparation LNS, puis PLNE compact avec coupes dirigées à la racine et LNS parallèle injecté dans le branch-and-bound.'},
    compact_ws: {name: 'PLNE compact + départ Voronoi', exp: 'E3', how: 'PLNE compact démarré par la solution (partielle) de Voronoi arrêté.'},
    naive: {name: 'PLNE naïf', exp: 'E3', how: 'Une copie du graphe par départ possible (8 par source) : formulation symétrique, relaxation faible.'},
  };
  const PHASE = {route: 'routage des groupes', repair: 'réparation : insertion au moindre coût', greedy: 'insertion aléatoire',
    grow: 'croissance par distance', cells: 'cellules de Voronoi', cl: 'groupes de charges formés', end: 'terminé'};

  // ---------------------------------------------------------------- formats
  const km = (v, d) => v === null || v === undefined ? '–' : fmt(v, d ?? (v >= 1000 ? 0 : 1)) + '\u00a0km';
  const pct = (v, d = 1) => v === null || v === undefined || Number.isNaN(v) ? '–' : fmt(100 * v, d) + '\u00a0%';
  const dur = s => s === null || s === undefined ? '–' : s < 0.001 ? '<\u00a01\u00a0ms' : s < 1 ? fmt(1000 * s, 0) + '\u00a0ms' : s < 60 ? fmt(s, s < 10 ? 1 : 0) + '\u00a0s' : s < 3600 ? fmt(s / 60, 1) + '\u00a0min' : fmt(s / 3600, 1) + '\u00a0h';
  const short = n => { const p = n.split('_'); return `${p[1]} · ${p[2]}`; };
  const describe = g => `${CLS[g.cls]} · densité ${String(g.density).replace('.', ',')} · ${SEASON[g.season]} · ${g.n_loads} charges, ${g.n_sources} source${g.n_sources > 1 ? 's' : ''}, ${fmt(g.n_nodes, 0)} noeuds`;
  const stt = (color, text, cls = '') => el('span', {class: 'stt ' + cls}, el('i', {style: `background:var(${color})`}), text);

  // ---------------------------------------------------------------- chargement des traces (balise script : marche aussi hors serveur)
  window.TRACES = window.TRACES || {};
  const loading = {};
  function loadTrace(name) {
    if (window.TRACES[name]) return Promise.resolve(window.TRACES[name]);
    if (loading[name]) return loading[name];
    const it = IDX.find(x => x.name === name);
    if (!it) return Promise.reject(new Error('trace absente'));
    loading[name] = new Promise((res, rej) => {
      const s = document.createElement('script');
      s.src = it.file + '?v=' + encodeURIComponent(it.meta.date);
      s.onload = () => window.TRACES[name] ? res(window.TRACES[name]) : rej(new Error('trace vide'));
      s.onerror = () => { delete loading[name]; rej(new Error('fichier ' + it.file + ' introuvable')); };
      document.head.append(s);
    });
    return loading[name];
  }

  // ---------------------------------------------------------------- géométrie : adjacence, couleurs des sources
  function greedyColors(points, k = 8) {
    // sources voisines de couleurs différentes (coloration gloutonne sur les 6 plus proches)
    const n = points.length, col = new Array(n).fill(-1), used = new Array(k).fill(0);
    const order = [...points.keys()].sort((a, b) => points[a][0] - points[b][0] || points[a][1] - points[b][1]);
    for (const i of order) {
      const nb = [...points.keys()].filter(j => j !== i).sort((a, b) => d2(points[i], points[a]) - d2(points[i], points[b])).slice(0, 6);
      const taken = new Set(nb.map(j => col[j]).filter(c => c >= 0));
      let best = -1;
      for (let c = 0; c < k; c++) if (!taken.has(c) && (best < 0 || used[c] < used[best])) best = c;
      if (best < 0) best = used.indexOf(Math.min(...used));
      col[i] = best; used[best]++;
    }
    return col;
  }
  const d2 = (p, q) => (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2;

  function prep(geo) {
    if (geo._p) return geo._p;
    const n = geo.pos.length, m = geo.edges.length;
    const adj = Array.from({length: n}, () => []);
    geo.edges.forEach(([a, b], k) => { adj[a].push(k); adj[b].push(k); });
    const sources = [], loads = [];
    for (let i = 0; i < n; i++) { const c = geo.kind[i]; if (c === 'S') sources.push(i); else if (c === 'C' || c === 'P') loads.push(i); }
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const [x, y] of geo.pos) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
    const sc = greedyColors(sources.map(i => geo.pos[i]));
    const srcCol = new Map(sources.map((s, i) => [s, sc[i]]));
    return (geo._p = {n, m, adj, sources, loads, bounds: [x0, x1, y0, y1], srcCol, own: new WeakMap()});
  }

  function owners(geo, net) {
    // propriétaire (source) de chaque noeud et arête du réseau, par parcours depuis les sources
    const P = prep(geo);
    if (P.own.has(net)) return P.own.get(net);
    const no = new Int32Array(P.n).fill(-1), eo = new Int32Array(P.m).fill(-1);
    for (const s of P.sources) {
      no[s] = s;
      const st = [s];
      while (st.length) {
        const u = st.pop();
        for (const k of P.adj[u]) {
          if (!net.has(k) || eo[k] !== -1) continue;
          eo[k] = s;
          const [a, b] = geo.edges[k], v = a === u ? b : a;
          if (no[v] === -1 && geo.kind[v] !== 'S') { no[v] = s; st.push(v); }
        }
      }
    }
    let cov = 0;
    for (const l of P.loads) if (no[l] >= 0) cov++;
    const r = {no, eo, cov: P.loads.length ? cov / P.loads.length : 0};
    P.own.set(net, r);
    return r;
  }

  // ---------------------------------------------------------------- carte (canvas) : réseau candidat, réseau construit, animations
  class NetMap {
    constructor(canvas, geo, opt = {}) {
      this.cv = canvas; this.geo = geo; this.P = prep(geo); this.opt = opt;
      this.view = {k: 1, x: 0, y: 0};
      this.state = {net: new Set()};
      this.fresh = new Map(); this.ghost = new Map();
      this.hoverNode = -1;
      this.readColors();
      this.ro = new ResizeObserver(() => { this.bg = null; this.draw(); });
      this.ro.observe(canvas);
      this.onTheme = () => { this.readColors(); this.bg = null; this.draw(); };
      window.addEventListener('themechange', this.onTheme);
      if (opt.interactive) this.bind();
      else if (opt.tooltip !== false) this.bindHover();
    }
    destroy() { this.ro.disconnect(); window.removeEventListener('themechange', this.onTheme); cancelAnimationFrame(this.raf); }
    readColors() {
      this.c = {edge: css('--edge'), bg: css('--map-bg'), t1: css('--text-1'), t2: css('--text-2'), t3: css('--text-3'),
        viol: css('--st-viol'), surf: css('--surface-1'), pal: PAL.map(css), accent: css('--accent')};
    }
    fit(W, H) {
      const [x0, x1, y0, y1] = this.P.bounds, pad = this.opt.small ? 8 : 18;
      const sc = Math.min((W - 2 * pad) / (x1 - x0 || 1), (H - 2 * pad) / (y1 - y0 || 1));
      const ox = (W - sc * (x1 - x0)) / 2, oy = (H - sc * (y1 - y0)) / 2;
      this.base = {sc, ox, oy, H, x0, y0};
    }
    xy(i) {
      const b = this.base, p = this.geo.pos[i], v = this.view;
      return [(b.ox + (p[0] - b.x0) * b.sc) * v.k + v.x, (b.H - (b.oy + (p[1] - b.y0) * b.sc)) * v.k + v.y];
    }
    setState(st, animate = true) {
      const prev = this.state.net, next = st.net;
      if (!animate) { this.fresh.clear(); this.ghost.clear(); }
      else if (prev && next && prev !== next) {
        const now = performance.now();
        if (next.size - prev.size < 400 && prev.size - next.size < 400) {
          for (const e of next) if (!prev.has(e)) this.fresh.set(e, now);
          for (const e of prev) if (!next.has(e)) this.ghost.set(e, now);
        }
      }
      this.state = st;
      if (st.feeders) {
        this.feederOf = new Map();
        st.feeders.forEach((f, i) => f.e.forEach(e => { const [a, b] = this.geo.edges[e]; this.feederOf.set(a, i); this.feederOf.set(b, i); }));
        this.bad = new Set(st.feeders.filter(f => !f.ok).flatMap(f => f.e));
      } else { this.feederOf = null; this.bad = null; }
      this.draw();
    }
    draw() { if (!this.raf) this.raf = requestAnimationFrame(() => { this.raf = null; this.render(); }); }
    render() {
      const cv = this.cv, W = cv.clientWidth, H = cv.clientHeight;
      if (!W || !H) return;
      const dpr = window.devicePixelRatio || 1;
      if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); this.bg = null; }
      const g = cv.getContext('2d');
      const key = `${W}x${H}|${this.view.k}|${this.view.x}|${this.view.y}`;
      const geo = this.geo, c = this.c, small = this.opt.small, zk = Math.sqrt(this.view.k);
      if (!this.bg || this.bgKey !== key) {
        this.fit(W, H);
        const off = this.bg || document.createElement('canvas');
        off.width = cv.width; off.height = cv.height;
        const o = off.getContext('2d');
        o.setTransform(dpr, 0, 0, dpr, 0, 0);
        o.fillStyle = c.bg; o.fillRect(0, 0, W, H);
        o.strokeStyle = c.edge; o.lineWidth = (small ? 0.55 : 0.8) * Math.min(2, zk);
        o.beginPath();
        for (const [a, b] of geo.edges) { const [ax, ay] = this.xy(a), [bx, by] = this.xy(b); o.moveTo(ax, ay); o.lineTo(bx, by); }
        o.stroke();
        this.bg = off; this.bgKey = key;
      }
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.drawImage(this.bg, 0, 0);
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.lineCap = 'round'; g.lineJoin = 'round';
      const st = this.state, P = this.P;
      // cellules de Voronoi (front d'onde)
      if (st.cells) {
        const {src, d, thr} = st.cells;
        const paths = PAL.map(() => new Path2D());
        geo.edges.forEach(([a, b]) => {
          if (src[a] === null || src[a] !== src[b] || d[a] > thr || d[b] > thr) return;
          const [ax, ay] = this.xy(a), [bx, by] = this.xy(b), p = paths[P.srcCol.get(src[a])];
          p.moveTo(ax, ay); p.lineTo(bx, by);
        });
        g.globalAlpha = 0.33; g.lineWidth = (small ? 2.2 : 3.2) * Math.min(2, zk);
        paths.forEach((p, i) => { g.strokeStyle = c.pal[i]; g.stroke(p); });
        g.globalAlpha = 1;
      }
      // groupes de charges (étoiles centre -> membres)
      if (st.clusters) {
        g.lineWidth = small ? 0.8 : 1.1; g.globalAlpha = 0.6;
        for (const cl of st.clusters) {
          const pts = cl.m.map(i => this.xy(i));
          const cx = pts.reduce((s, p) => s + p[0], 0) / pts.length, cy = pts.reduce((s, p) => s + p[1], 0) / pts.length;
          g.strokeStyle = c.pal[cl.col]; g.beginPath();
          for (const [x, y] of pts) { g.moveTo(cx, cy); g.lineTo(x, y); }
          g.stroke();
        }
        g.globalAlpha = 1;
      }
      // réseau construit, coloré par source
      const net = st.net || new Set(), own = owners(geo, net), lw = (small ? 1.5 : 2.3) * Math.min(1.8, zk);
      const paths = PAL.map(() => new Path2D()), orphan = new Path2D();
      for (const e of net) {
        const [a, b] = geo.edges[e], [ax, ay] = this.xy(a), [bx, by] = this.xy(b);
        const s = own.eo[e], p = s >= 0 ? paths[P.srcCol.get(s)] : orphan;
        p.moveTo(ax, ay); p.lineTo(bx, by);
      }
      g.lineWidth = lw;
      paths.forEach((p, i) => { g.strokeStyle = c.pal[i]; g.stroke(p); });
      g.strokeStyle = c.t2; g.stroke(orphan);
      if (this.bad && this.bad.size) {
        const p = new Path2D();
        for (const e of this.bad) { const [a, b] = geo.edges[e], [ax, ay] = this.xy(a), [bx, by] = this.xy(b); p.moveTo(ax, ay); p.lineTo(bx, by); }
        g.strokeStyle = c.viol; g.lineWidth = lw + 1.3; g.stroke(p);
      }
      // animations : arêtes ajoutées (éclat) et retirées (fantôme)
      const now = performance.now();
      let anim = false;
      for (const [e, t0] of this.fresh) {
        const age = (now - t0) / 650;
        if (age >= 1 || !net.has(e)) { this.fresh.delete(e); continue; }
        anim = true;
        const [a, b] = geo.edges[e], [ax, ay] = this.xy(a), [bx, by] = this.xy(b), s = own.eo[e];
        g.strokeStyle = s >= 0 ? c.pal[P.srcCol.get(s)] : c.t2;
        g.lineWidth = lw + 4 * (1 - age); g.globalAlpha = 0.35 + 0.65 * (1 - age);
        g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx, by); g.stroke();
      }
      for (const [e, t0] of this.ghost) {
        const age = (now - t0) / 900;
        if (age >= 1 || net.has(e)) { this.ghost.delete(e); continue; }
        anim = true;
        const [a, b] = geo.edges[e], [ax, ay] = this.xy(a), [bx, by] = this.xy(b);
        g.strokeStyle = c.viol; g.lineWidth = lw; g.globalAlpha = 0.7 * (1 - age);
        g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx, by); g.stroke();
      }
      g.globalAlpha = 1;
      // noeuds : charges (disque si desservie, cercle vide sinon ; losange pour les producteurs), sources (carrés)
      const r = (small ? 2.1 : 3.1) * Math.min(1.8, zk), unc = st.unc;
      for (const i of P.loads) {
        const [x, y] = this.xy(i), s = own.no[i], prod = geo.kind[i] === 'P';
        g.beginPath();
        if (prod) { g.moveTo(x, y - r - 0.8); g.lineTo(x + r + 0.8, y); g.lineTo(x, y + r + 0.8); g.lineTo(x - r - 0.8, y); g.closePath(); }
        else g.arc(x, y, r, 0, 6.283);
        if (s >= 0) { g.fillStyle = c.pal[P.srcCol.get(s)]; g.fill(); }
        else { g.fillStyle = c.bg; g.fill(); g.strokeStyle = c.t3; g.lineWidth = 1.1; g.stroke(); }
        if (unc && unc.has(i)) { g.strokeStyle = c.viol; g.lineWidth = 1.6; g.beginPath(); g.arc(x, y, r + 3, 0, 6.283); g.stroke(); }
      }
      const sq = (small ? 7 : 10) * Math.min(1.5, zk);
      for (const s of P.sources) {
        const [x, y] = this.xy(s);
        g.fillStyle = c.surf; g.fillRect(x - sq / 2 - 1.5, y - sq / 2 - 1.5, sq + 3, sq + 3);
        g.fillStyle = c.t1; g.fillRect(x - sq / 2, y - sq / 2, sq, sq);
        g.fillStyle = c.pal[P.srcCol.get(s)]; g.fillRect(x - sq / 2 + 2, y - sq / 2 + 2, sq - 4, sq - 4);
      }
      if (this.hoverNode >= 0) {
        const [x, y] = this.xy(this.hoverNode);
        g.strokeStyle = c.accent; g.lineWidth = 2; g.beginPath(); g.arc(x, y, r + 5, 0, 6.283); g.stroke();
      }
      if (anim) this.draw();
    }
    nearest(mx, my, rad = 14) {
      let best = -1, bd = rad * rad;
      for (let i = 0; i < this.P.n; i++) {
        if (this.geo.kind[i] === 'T') continue;
        const [x, y] = this.xy(i), d = (x - mx) ** 2 + (y - my) ** 2;
        if (d < bd) { bd = d; best = i; }
      }
      return best;
    }
    tipFor(i) {
      const geo = this.geo, k = geo.kind[i], own = owners(geo, this.state.net || new Set());
      const lab = {S: 'Poste source', C: 'Charge (consommation)', P: 'Charge (production)'}[k];
      let h = `<b>${lab}</b> n° ${i}`;
      if (k !== 'S') h += `<br>demande ${fmt(geo.dem[i], 2)} MW` + (own.no[i] >= 0 ? `<br>desservie par la source n° ${own.no[i]}` : '<br><b style="color:var(--st-viol)">non desservie</b>');
      else { const l = (geo.lim || []).find(x => x[0] === i); if (l) h += `<br>limites : ${l[1]} km et ${l[2]} MW par départ, ${l[3]} MW et ${l[4]} départs au total`; }
      if (this.feederOf && this.feederOf.has(i) && k !== 'S') {
        const f = this.state.feeders[this.feederOf.get(i)];
        h += `<br>départ : ${fmt(f.L, 1)} km, ${fmt(f.P, 2)} MW ` + (f.ok ? '<span style="color:var(--ok-text)">(valide)</span>' : '<b style="color:var(--st-viol)">(viole une limite)</b>');
      }
      return h;
    }
    bindHover() {
      this.cv.addEventListener('mousemove', ev => {
        const r = this.cv.getBoundingClientRect(), i = this.nearest(ev.clientX - r.left, ev.clientY - r.top, 10);
        if (i !== this.hoverNode) { this.hoverNode = i; this.draw(); }
        if (i >= 0) showTip(this.tipFor(i), ev); else hideTip();
      });
      this.cv.addEventListener('mouseleave', () => { this.hoverNode = -1; hideTip(); this.draw(); });
    }
    bind() {
      const cv = this.cv;
      let drag = null;
      cv.addEventListener('wheel', ev => {
        ev.preventDefault();
        const r = cv.getBoundingClientRect(), mx = ev.clientX - r.left, my = ev.clientY - r.top, v = this.view;
        const k2 = clamp(v.k * Math.exp(-ev.deltaY * 0.0015), 1, 40);
        v.x = mx - (mx - v.x) * k2 / v.k; v.y = my - (my - v.y) * k2 / v.k; v.k = k2;
        if (k2 === 1) { v.x = 0; v.y = 0; }
        this.draw();
      }, {passive: false});
      cv.addEventListener('mousedown', ev => { drag = {x: ev.clientX, y: ev.clientY, vx: this.view.x, vy: this.view.y}; cv.style.cursor = 'grabbing'; });
      window.addEventListener('mouseup', this.up = () => { drag = null; cv.style.cursor = ''; });
      cv.addEventListener('mousemove', ev => {
        if (drag) { this.view.x = drag.vx + ev.clientX - drag.x; this.view.y = drag.vy + ev.clientY - drag.y; this.draw(); hideTip(); return; }
        const r = cv.getBoundingClientRect(), i = this.nearest(ev.clientX - r.left, ev.clientY - r.top);
        if (i !== this.hoverNode) { this.hoverNode = i; this.draw(); }
        if (i >= 0) showTip(this.tipFor(i), ev); else hideTip();
      });
      cv.addEventListener('mouseleave', () => { this.hoverNode = -1; hideTip(); this.draw(); });
      cv.addEventListener('dblclick', () => { this.view = {k: 1, x: 0, y: 0}; this.draw(); });
    }
  }

  // ---------------------------------------------------------------- lecture d'une trace : images successives
  function buildClusters(g, geo) {
    const P = prep(geo);
    const cents = g.map(([s, m]) => { const pts = m.map(i => geo.pos[i]); return [pts.reduce((a, p) => a + p[0], 0) / pts.length, pts.reduce((a, p) => a + p[1], 0) / pts.length]; });
    const col = cents.length ? greedyColors(cents) : [];
    return g.filter(([, m]) => m.length).map(([s, m], i) => ({s, m, col: col[i] ?? 0}));
  }

  function buildRun(events, geo, method) {
    const isHeur = HEUR.includes(method);
    const frames = [], feed = [], series = {sol: [], lns: [], lp: [], bnd: []};
    let net = new Set(), clusters = null, phase = null, J = null, best = null, end = null, init = null;
    const phases = [];
    const push = (ev, extra = {}) => frames.push({t: ev.t ?? 0, net, clusters, phase, J, ev, ...extra});
    for (const ev of events) {
      if ((ev.a && ev.a.length) || (ev.r && ev.r.length)) {
        net = new Set(net);
        (ev.r || []).forEach(e => net.delete(e));
        (ev.a || []).forEach(e => net.add(e));
      }
      switch (ev.k) {
        case 'cl':
          clusters = buildClusters(ev.g, geo);
          feed.push({t: ev.t, h: `<b>${clusters.length} groupes</b> de charges formés`});
          if (isHeur) push(ev, {label: PHASE.cl});
          break;
        case 'cells': {
          const dmax = Math.max(...ev.d.filter(x => x !== null));
          for (let f = 1; f <= 24; f++) push(ev, {cells: {src: ev.src, d: ev.d, thr: dmax * f / 24}, label: PHASE.cells});
          feed.push({t: ev.t, h: '<b>Cellules de Voronoi</b> : chaque noeud rejoint la source la plus proche'});
          break;
        }
        case 'phase':
          phase = ev.name;
          phases.push({name: ev.name, t: ev.t});
          if (ev.name === 'repair' && isHeur) feed.push({t: ev.t, h: `<b>Réparation</b> : couverture ${pct(ev.cov, 0)} avant insertion des charges restantes`});
          if (ev.name === 'repair_lns') feed.push({t: ev.t, h: `<b>Réparation LNS</b> : ${ev.unc} charges encore non couvertes`});
          if (ev.name === 'cuts') feed.push({t: ev.t, h: '<b>Coupes à la racine</b> : renforcement de la borne'});
          if (ev.name === 'bb') feed.push({t: ev.t, h: '<b>Branch-and-bound</b> lancé'});
          break;
        case 'ins': case 'grow':
          J = ev.J;
          if (ev.new) feed.push({t: ev.t, h: `nouveau départ depuis la source n° ${ev.s}`});
          push(ev, {label: PHASE[phase] || ''});
          break;
        case 'screen':
          feed.push({t: ev.t, h: `<b>Dépistage ${ev.test}</b> : ${ev.ok ? 'pas d\'infaisabilité détectée' : '<b style="color:var(--st-viol)">instance infaisable</b>'}` + (ev.ratio !== null && ev.ratio !== undefined ? ` (puissance nette / offre = ${fmt(ev.ratio, 2)})` : '')});
          break;
        case 'reduce':
          feed.push({t: ev.t, h: `<b>Graphe réduit</b> : ${fmt(ev.nodes0, 0)} → ${fmt(ev.nodes, 0)} noeuds, ${fmt(ev.arcs, 0)} arcs orientés`});
          break;
        case 'init':
          init = ev; J = ev.J;
          best = {J: ev.feasible ? ev.J : Infinity, cov: ev.cov};
          series.sol.push({t: ev.t, J: ev.feasible ? ev.J : null, src: 'init', cov: ev.cov});
          feed.push({t: ev.t, h: `<b>Départ</b> : ${INFO[ev.algo] ? INFO[ev.algo].name : ev.algo}, J = ${km(ev.J)}, couverture ${pct(ev.cov, 0)}`});
          push(ev, {label: 'solution de départ', src: 'init'});
          break;
        case 'lp':
          series.lp.push([ev.t, ev.lb]);
          break;
        case 'bnd':
          series.bnd.push([ev.t, ev.ub, ev.lb]);
          break;
        case 'sol': {
          series.sol.push({t: ev.t, J: ev.J, src: ev.src, lb: ev.lb});
          const better = !best || best.cov < 1 - 1e-9 || ev.J < best.J - 1e-6;
          if (better) {
            const gain = best && Number.isFinite(best.J) ? best.J - ev.J : null;
            best = {J: ev.J, cov: 1};
            J = ev.J;
            const who = {start: 'solution de départ acceptée', lns: 'solution du LNS injectée', milp: 'nouvelle solution du PLNE'}[ev.src];
            feed.push({t: ev.t, h: `<b>${who}</b> : ${km(ev.J, 2)}` + (gain > 1e-6 ? ` <span style="color:var(--ok-text)">(−${fmt(gain, 2)} km)</span>` : '')});
            push(ev, {label: who, src: ev.src});
          }
          break;
        }
        case 'lns': {
          series.lns.push({t: ev.t, J: ev.J, unc: ev.unc});
          const cov = 1 - ev.unc / geo.n_loads;
          const better = !best || cov > best.cov + 1e-9 || (Math.abs(cov - best.cov) < 1e-9 && ev.J < best.J - 1e-6);
          if (better) {
            best = {J: ev.unc ? Infinity : ev.J, cov};
            J = ev.J;
            feed.push({t: ev.t, h: ev.unc ? `<b>LNS</b> : ${ev.unc} charges encore non couvertes` : `<b>LNS</b> : réseau amélioré, ${km(ev.J, 2)}`});
            push(ev, {label: 'amélioration LNS', src: 'lns'});
          }
          break;
        }
        case 'end':
          end = ev; J = ev.J;
          push(ev, {label: PHASE.end, feeders: ev.feeders, unc: new Set(ev.unc || []), final: true});
          feed.push({t: ev.t, h: ev.status === 'ERROR' ? `<b style="color:var(--st-viol)">Erreur</b> : ${ev.error || ''}` :
            `<b>Fin</b> : ${statusText(ev)}` + (ev.J ? `, J = ${km(ev.J, 2)}` : '')});
          break;
      }
    }
    if (!frames.length) frames.push({t: 0, net, clusters: null, phase: null, J: null, ev: {}});
    return {frames, feed, series, end, init, phases, T: end ? end.t : (frames[frames.length - 1].t || 1), isHeur, method};
  }

  function statusText(e) {
    if (!e) return '';
    if (e.status === 'OPTIMAL') return 'optimum prouvé';
    if (e.status === 'INFEASIBLE') return 'infaisabilité prouvée';
    if (e.status === 'NO_SOLUTION') return 'aucune solution complète';
    if (e.status === 'HEURISTIC') return e.feasible ? 'réseau complet et valide' : (e.cov < 1 ? `réseau partiel (${pct(e.cov, 0)} des charges)` : `réseau complet mais ${e.viol} violation${e.viol > 1 ? 's' : ''}`);
    if (e.status === 'FEASIBLE') return 'réseau valide, optimalité non prouvée';
    return e.status || '';
  }
  function shortStatus(e) {
    if (!e) return '';
    if (e.status === 'OPTIMAL') return 'optimum prouvé';
    if (e.feasible) return e.LB > 0 && e.gap !== null && e.gap !== undefined ? `valide, écart ${pct(e.gap, 1)}` : 'valide, sans borne';
    if (e.cov !== undefined && e.cov < 1) return `partiel ${pct(e.cov, 0)}`;
    return e.viol ? `${e.viol} violation(s)` : 'aucune solution';
  }
  function statusChip(e) {
    if (!e) return stt('--st-none', '…');
    if (e.status === 'ERROR') return stt('--st-viol', 'erreur');
    if (e.status === 'OPTIMAL') return stt('--st-opt', 'optimal');
    if (e.feasible) return stt('--st-pot', 'valide');
    if (e.cov !== undefined && e.cov < 1 - 1e-9) return stt('--st-part', `partiel ${pct(e.cov, 0)}`);
    if (e.viol) return stt('--st-viol', `${e.viol} violation${e.viol > 1 ? 's' : ''}`);
    return stt('--st-none', 'aucune solution');
  }


  const NOFRAME = {t: 0, net: new Set(), J: null, ev: {}};
  function frameAtStep(run, u) { const n = run.frames.length; return n ? run.frames[clamp(Math.floor((u || 0) * n), 0, n - 1)] : NOFRAME; }
  function frameAtTime(run, t) {
    const f = run.frames;
    if (!f.length) return NOFRAME;
    let lo = 0, hi = f.length - 1, ans = 0;
    while (lo <= hi) { const mid = (lo + hi) >> 1; if (f[mid].t <= t) { ans = mid; lo = mid + 1; } else hi = mid - 1; }
    return f[ans].t <= t ? f[ans] : NOFRAME;
  }
  function stateOf(fr) { return {net: fr.net, clusters: fr.final ? null : fr.clusters, cells: fr.cells, feeders: fr.feeders, unc: fr.unc}; }

  // ---------------------------------------------------------------- lecteur
  class Player {
    constructor(dur, onTick) { this.dur = dur; this.pos = 0; this.speed = 1; this.playing = false; this.onTick = onTick; this.onState = null; }
    play() { if (this.pos >= this.dur - 1e-9) this.pos = 0; this.playing = true; this.last = performance.now(); this.loop(); this.onState && this.onState(); }
    pause() { this.playing = false; cancelAnimationFrame(this.raf); this.onState && this.onState(); }
    toggle() { this.playing ? this.pause() : this.play(); }
    seek(p) { this.pos = clamp(p, 0, this.dur); this.onTick(this.pos, true); }
    loop() {
      this.raf = requestAnimationFrame(now => {
        if (!this.playing) return;
        // l'horodatage de la première image peut précéder play() : dt négatif ramené à 0
        const dt = clamp((now - this.last) / 1000, 0, 0.1);
        this.last = now;
        this.pos = clamp(this.pos + dt * this.speed, 0, this.dur);
        this.onTick(this.pos, false);
        if (this.pos >= this.dur) { this.playing = false; this.onState && this.onState(); return; }
        this.loop();
      });
    }
    destroy() { this.playing = false; cancelAnimationFrame(this.raf); }
  }
  function playBtn(player) {
    const b = el('button', {class: 'b pri', style: 'min-width:84px', onclick: () => player.toggle(), title: 'Lecture / pause (espace)'});
    const upd = () => { b.textContent = player.playing ? '❚❚ Pause' : (player.pos >= player.dur - 1e-9 && player.pos > 0 ? '↺ Rejouer' : '▶ Lecture'); };
    upd();
    return [b, upd];
  }
  function keyControls(player) {
    const h = ev => { if (ev.code === 'Space' && !/INPUT|SELECT|TEXTAREA|BUTTON/.test(document.activeElement.tagName)) { ev.preventDefault(); player.toggle(); } };
    window.addEventListener('keydown', h);
    A.onLeave(() => window.removeEventListener('keydown', h));
  }

  // ---------------------------------------------------------------- petits graphiques SVG
  function logX(t0, t1, x0, x1) { const a = Math.log10(t0), b = Math.log10(t1); return t => x0 + (x1 - x0) * (Math.log10(clamp(t, t0, t1)) - a) / (b - a); }
  function niceTicks(lo, hi, n = 5) {
    const step0 = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log10(step0))), m = step0 / p;
    const step = (m < 1.5 ? 1 : m < 3 ? 2 : m < 7 ? 5 : 10) * p, out = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10));
    return out;
  }

  // Convergence J (meilleure solution) et borne inférieure dans le temps, pour un ou deux calculs ; une seule échelle (km).
  function convergence(runs, opts) {
    const W = 520, H = 290, L = 48, R = 12, T = 16, B = 40;
    const s = svg(W, H);
    const tmax = opts.tmax, tmin = 0.1;
    const x = logX(tmin, Math.max(tmax, 1), L, W - R);
    const vals = [];
    runs.forEach(r => {
      r.series.sol.forEach(p => p.J !== null && vals.push(p.J));
      r.series.lns.forEach(p => !p.unc && vals.push(p.J));
      r.series.bnd.forEach(p => p[2] !== null && p[2] > 0 && vals.push(p[2]));
      r.series.lp.forEach(p => p[1] !== null && vals.push(p[1]));
    });
    (opts.refs || []).forEach(rf => rf.v && vals.push(rf.v));
    if (!vals.length) { sv('text', {x: W / 2, y: H / 2, 'text-anchor': 'middle'}, s).textContent = 'aucune valeur à afficher'; return {node: s, setTime() {}}; }
    const ubv = [];
    runs.forEach(r => { r.series.sol.forEach(p => p.J !== null && ubv.push(p.J)); r.series.lns.forEach(p => !p.unc && ubv.push(p.J)); });
    (opts.refs || []).forEach(rf => rf.v && ubv.push(rf.v));
    const best = Math.min(...(ubv.length ? ubv : vals));
    let lo = Math.min(...vals), hi = Math.max(...vals);
    hi = Math.min(hi, best * 1.45);
    lo = Math.max(lo, best * 0.55);
    const pad = (hi - lo) * 0.06 || 1; lo -= pad; hi += pad;
    const y = v => T + (H - T - B) * (1 - (clamp(v, lo, hi) - lo) / (hi - lo));
    niceTicks(lo, hi, 5).forEach(v => { sv('line', {x1: L, x2: W - R, y1: y(v), y2: y(v), class: 'grid'}, s); sv('text', {x: L - 6, y: y(v) + 4, 'text-anchor': 'end'}, s).textContent = fmt(v, 0); });
    [0.1, 1, 10, 100, 1000, 10000].filter(v => v <= Math.max(tmax, 1) * 1.001).forEach(v => {
      sv('line', {x1: x(v), x2: x(v), y1: T, y2: H - B, class: 'grid'}, s);
      sv('text', {x: x(v), y: H - B + 16, 'text-anchor': 'middle'}, s).textContent = v < 1 ? '0,1 s' : v < 60 ? v + ' s' : v < 3600 ? fmt(v / 60, 0) + ' min' : fmt(v / 3600, 1) + ' h';
    });
    sv('text', {x: L - 6, y: T - 5, 'text-anchor': 'end', class: 'ax'}, s).textContent = 'J (km)';
    sv('text', {x: W - R, y: H - 4, 'text-anchor': 'end', class: 'ax'}, s).textContent = 'temps (échelle log)';
    (opts.refs || []).forEach(rf => {
      if (!rf.v) return;
      sv('line', {x1: L, x2: W - R, y1: y(rf.v), y2: y(rf.v), style: `stroke:var(${rf.color});stroke-width:1.2;opacity:.9`}, s);
      sv('text', {x: L + 6, y: y(rf.v) - 5, 'text-anchor': 'start', style: 'font-size:11px;paint-order:stroke;stroke:var(--surface-1);stroke-width:4px;stroke-linejoin:round'}, s).textContent = rf.label;
    });
    const clipId = 'clp' + Math.random().toString(36).slice(2);
    const cp = sv('clipPath', {id: clipId}, sv('defs', {}, s));
    const clipRect = sv('rect', {x: 0, y: 0, width: L, height: H}, cp);
    const g = sv('g', {'clip-path': `url(#${clipId})`}, s);
    runs.forEach((r, ri) => {
      const color = r.color, main = ri === 0;
      // borne : LP de la racine puis borne de Gurobi
      const lb = [...r.series.lp.filter(p => p[1] !== null).map(p => [p[0], p[1]]), ...r.series.bnd.filter(p => p[2] !== null).map(p => [p[0], p[2]])].sort((a, b) => a[0] - b[0]);
      let mono = -Infinity;
      const lbm = lb.filter(p => { if (p[1] > mono + 1e-9) { mono = p[1]; return true; } return false; });
      if (lbm.length) {
        let d = `M${x(Math.max(lbm[0][0], tmin))},${y(lbm[0][1])}`;
        lbm.slice(1).forEach(p => { d += ` H${x(p[0])} V${y(p[1])}`; });
        d += ` H${x(r.T)}`;
        sv('path', {d, style: `fill:none;stroke:var(${color});stroke-width:${main ? 1.6 : 1.1};opacity:${main ? 0.55 : 0.35}`}, g);
      }
      // meilleure solution complète
      const ub = [];
      let bj = Infinity;
      [...r.series.sol, ...r.series.lns.filter(p => !p.unc)].filter(p => p.J !== null).sort((a, b) => a.t - b.t)
        .forEach(p => { if (p.J < bj - 1e-9) { bj = p.J; ub.push(p); } });
      if (ub.length) {
        let d = `M${x(Math.max(ub[0].t, tmin))},${y(ub[0].J)}`;
        ub.slice(1).forEach(p => { d += ` H${x(p.t)} V${y(p.J)}`; });
        d += ` H${x(r.T)}`;
        sv('path', {d, style: `fill:none;stroke:var(${color});stroke-width:${main ? 2.4 : 1.6};opacity:${main ? 1 : 0.55}`}, g);
        if (main) ub.forEach(p => {
          const c = sv('circle', {cx: x(Math.max(p.t, tmin)), cy: y(p.J), r: 4.5, style: `fill:var(${p.src === 'lns' ? '--s2' : p.src === 'init' || p.src === 'start' ? '--s4' : color});stroke:var(--surface-1);stroke-width:2`}, g);
          hover(c, () => `<b>${fmt(p.t, p.t < 10 ? 2 : 0)} s</b><br>${{lns: 'LNS', init: 'solution de départ', start: 'solution de départ', milp: 'PLNE'}[p.src] || p.src} : ${km(p.J, 2)}`);
        });
      }
    });
    const head = sv('line', {x1: L, x2: L, y1: T, y2: H - B, style: 'stroke:var(--text-1);stroke-width:1;opacity:.6'}, s);
    return {node: s, setTime(t) { const px = x(Math.max(t, tmin)); clipRect.setAttribute('width', Math.max(L, px + 1)); head.setAttribute('x1', px); head.setAttribute('x2', px); }};
  }

  // Une ligne par méthode : J (km) sur une même échelle, avec repères (meilleure connue, borne).
  function dotRows(rows, refs) {
    const W = 1100, rowH = 28, Lw = 260, R = 250, T = 10, H = T + rows.length * rowH + 34;
    const s = svg(W, H);
    const vals = rows.filter(r => r.v !== null && r.v !== undefined).map(r => r.v).concat(refs.filter(r => r.v).map(r => r.v));
    if (!vals.length) return s;
    let lo = Math.min(...vals), hi = Math.max(...vals);
    const pad = (hi - lo) * 0.06 || 5; lo -= pad; hi += pad;
    const x = v => Lw + (W - Lw - R) * (v - lo) / (hi - lo);
    niceTicks(lo, hi, 6).forEach(v => { sv('line', {x1: x(v), x2: x(v), y1: T, y2: H - 28, class: 'grid'}, s); sv('text', {x: x(v), y: H - 12, 'text-anchor': 'middle'}, s).textContent = fmt(v, 0) + ' km'; });
    refs.forEach(rf => {
      if (!rf.v) return;
      sv('line', {x1: x(rf.v), x2: x(rf.v), y1: T - 4, y2: H - 28, style: `stroke:var(${rf.color});stroke-width:1.5`}, s);
    });
    rows.forEach((r, i) => {
      const yy = T + i * rowH + rowH / 2;
      if (r.section) {
        sv('text', {x: 8, y: yy + 4, class: 'lbl', style: 'font-style:italic;font-size:12px'}, s).textContent = r.section;
        return;
      }
      sv('text', {x: Lw - 12, y: yy + 4, 'text-anchor': 'end', class: 'lbl'}, s).textContent = r.label;
      if (r.v === null || r.v === undefined) {
        sv('text', {x: Lw + 4, y: yy + 4, style: 'font-style:italic'}, s).textContent = r.note || '–';
        return;
      }
      sv('line', {x1: Lw, x2: x(r.v), y1: yy, y2: yy, style: 'stroke:var(--grid);stroke-width:2'}, s);
      const ok = r.state === 'ok';
      const c = sv('circle', {cx: x(r.v), cy: yy, r: 6, style: ok ? `fill:var(${r.color || '--s1'});stroke:var(--surface-1);stroke-width:2` : `fill:var(--surface-1);stroke:var(${r.state === 'bad' ? '--st-viol' : '--st-part'});stroke-width:2.2`}, s);
      sv('text', {x: W - R + 8, y: yy + 4}, s).textContent = r.note || '';
      hover(c, () => `<b>${r.label}</b><br>J = ${km(r.v, 2)}<br>${r.tip || ''}`);
    });
    return s;
  }

  // ======================================================================== mise en page commune
  function fig(no, node, cap, plate) {
    return el('figure', {class: 'fig'}, plate ? el('div', {class: 'plate'}, node) : node, el('figcaption', {html: `<b>Figure ${no}.</b> ${cap}`}));
  }
  function tab(no, cap, node) {
    return el('div', {class: 'tabw', style: 'margin:18px 0 26px'}, el('div', {class: 'tcap', html: `<b>Tableau ${no}.</b> ${cap}`}), el('div', {class: 'tw'}, node));
  }
  const SYM = {
    src: '<rect x="2" y="2" width="10" height="10" style="fill:var(--text-1)"/><rect x="4" y="4" width="6" height="6" style="fill:var(--s1)"/>',
    load: '<circle cx="7" cy="7" r="3.4" style="fill:var(--s1)"/>',
    free: '<circle cx="7" cy="7" r="3.2" style="fill:var(--map-bg);stroke:var(--text-3);stroke-width:1.1"/>',
    prod: '<path d="M7 2.8L11.2 7L7 11.2L2.8 7Z" style="fill:var(--s1)"/>',
    unc: '<circle cx="7" cy="7" r="2.4" style="fill:var(--map-bg);stroke:var(--text-3);stroke-width:1"/><circle cx="7" cy="7" r="5.3" style="fill:none;stroke:var(--st-viol);stroke-width:1.4"/>',
    net: '<line x1="1" y1="7" x2="13" y2="7" style="stroke:var(--s1);stroke-width:2.4"/>',
    edge: '<line x1="1" y1="7" x2="13" y2="7" style="stroke:var(--text-3);stroke-width:1;opacity:.5"/>',
    bad: '<line x1="1" y1="7" x2="13" y2="7" style="stroke:var(--st-viol);stroke-width:3.4"/>',
    group: '<path d="M7 7L2 3M7 7L12 4M7 7L4 12" style="stroke:var(--s2);stroke-width:1.1;opacity:.75"/>',
    cells: '<line x1="1" y1="7" x2="13" y2="7" style="stroke:var(--s3);stroke-width:4.5;opacity:.35"/>',
  };
  function mapKey(items, row) {
    const box = el('div', {class: 'mapkey', style: row ? 'display:flex;flex-wrap:wrap;gap:4px 18px;margin-top:6px' : ''});
    items.forEach(([k, l]) => box.append(el('div', {}, el('span', {html: `<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">${SYM[k]}</svg>`, style: 'display:inline-flex'}), l)));
    return box;
  }
  const KEY_BASE = [['src', 'poste source'], ['load', 'charge desservie'], ['prod', 'producteur desservi'], ['free', 'charge non desservie'], ['net', 'ligne construite'], ['edge', 'ligne candidate']];
  // couleur de texte lisible sur un fond donné (variable CSS)
  function textOn(v) {
    const h = css(v).replace('#', '');
    if (h.length !== 6) return 'var(--text-1)';
    const [r, g, b] = [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(c => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.3 ? '#161616' : '#ffffff';
  }
  const valid = r => !!r && (r[0] === 'O' || r[0] === 'F');

  // statistiques d'une méthode sur un ensemble d'instances (résultats de campagne)
  function stat(insts, key) {
    const out = {n: insts.length, O: 0, F: 0, P: 0, V: 0, N: 0, NA: 0, gaps: [], times: []};
    insts.forEach(i => {
      const r = i.res[key];
      if (!r) { out.NA++; return; }
      const c = r[0] === 'I' ? 'N' : r[0];
      out[c] = (out[c] || 0) + 1;
      if ((c === 'O' || c === 'F') && i.ub && r[1]) out.gaps.push(Math.max(0, 100 * (r[1] - i.ub) / i.ub));
      if (r[3] !== null && r[3] !== undefined) out.times.push(r[3]);
    });
    out.valid = out.O + out.F;
    out.gaps.sort((a, b) => a - b); out.times.sort((a, b) => a - b);
    out.medGap = out.gaps.length ? A.quant(out.gaps, 0.5) : null;
    out.medTime = out.times.length ? A.quant(out.times, 0.5) : null;
    return out;
  }

  // Résultat combiné des deux phases de l'algorithme final : meilleure issue, temps cumulé.
  const RANK = {O: 5, F: 4, P: 3, V: 2, N: 1, I: 1};
  function combineFA(i) {
    const f = i.res.final, a = i.res.attack;
    if (!a) return f ? f.slice() : null;
    if (!f) return a.slice();
    const ra = RANK[a[0]] || 0, rf = RANK[f[0]] || 0;
    let better = ra > rf;
    if (ra === rf && (a[0] === 'O' || a[0] === 'F')) better = a[1] < f[1] - 1e-9;
    if (ra === rf && a[0] === 'P') better = (a[2] || 0) > (f[2] || 0);
    const b = (better ? a : f).slice();
    b[3] = (f[3] || 0) + (a[3] || 0);
    return b;
  }
  let faReady = false;
  function methodsFA() {
    if (!faReady) { CMP.instances.forEach(i => { const c = combineFA(i); if (c) i.res.fa = c; }); faReady = true; }
    return CMP.methods.map(m => m.key === 'attack' ? {...m, key: 'fa', label: 'Algorithme final, phases 1 + 2', exp: 'E9 + E10', budget: 'phase 1, puis 1 800 s (4 threads) si non résolue'}
      : m.key === 'final' ? {...m, label: 'Algorithme final, phase 1'} : m);
  }
  function summaryStats(insts) {
    const M = methodsFA();
    const heurs = M.filter(m => m.family === 'heur' && m.key !== 'voronoi_free' && m.key !== 'voronoi_stopped');
    const S = Object.fromEntries(M.map(m => [m.key, stat(insts, m.key)]));
    const bh = heurs.map(m => ({m, s: S[m.key]})).sort((a, b) => b.s.valid - a.s.valid || (a.s.medGap ?? 1e9) - (b.s.medGap ?? 1e9))[0];
    const ex = M.filter(m => m.family === 'exact').map(m => ({m, s: S[m.key]})).sort((a, b) => b.s.O - a.s.O || b.s.valid - a.s.valid)[0];
    return {M, S, bh, ex, n: insts.length};
  }

  // ======================================================================== 1 PROBLÈME ET DONNÉES
  A.pages.home = () => {
    const U = CMP.instances.filter(i => !i.inf);
    const Z = summaryStats(U), S = Z.S;
    main.append(...A.head('1', 'Problème et données'));
    const ct = el('table', {class: 'bt'},
      el('thead', {}, el('tr', {}, el('th', {}, 'Portée'), el('th', {}, 'Contrainte'), el('th', {class: 'num'}, 'Limite'))),
      el('tbody', {},
        el('tr', {}, el('td', {}, 'départ'), el('td', {}, 'longueur du plus long chemin depuis la source'), el('td', {class: 'num'}, '50 km')),
        el('tr', {}, el('td', {}, 'départ'), el('td', {}, 'puissance nette en tête'), el('td', {class: 'num'}, '8 MW')),
        el('tr', {}, el('td', {}, 'source'), el('td', {}, 'puissance totale'), el('td', {class: 'num'}, '70 MW')),
        el('tr', {}, el('td', {}, 'source'), el('td', {}, 'nombre de départs'), el('td', {class: 'num'}, '8')),
        el('tr', {}, el('td', {}, 'réseau'), el('td', {}, 'radial, départs disjoints en noeuds'), el('td', {class: 'num'}, '–'))));
    const fa = S.fa, fin = S.final;
    const abs = el('div', {class: 'abstract'},
      el('p', {html: 'Un graphe de lignes candidates relie des postes sources <i>S</i> à des charges <i>K</i> (consommations et productions). On choisit les lignes à construire : chaque source alimente un réseau radial, découpé en <i>départs</i>, les sous-arbres issus d\'un voisin de la source.'}),
      el('div', {class: 'formal', html: 'min&nbsp; <i>J</i> = Σ<sub><i>e</i> ∈ <i>E</i>′</sub> ℓ<sub><i>e</i></sub> &nbsp;sur les forêts <i>E</i>′ ⊆ <i>E</i> enracinées en <i>S</i>, couvrant <i>K</i>'}),
      tab('1.1', 'Contraintes, communes à toutes les instances.', ct),
      el('p', {html: `<b>Résumé.</b> ${D.kpis.infeasible_total} des ${D.kpis.instances} instances sont prouvées infaisables. `
        + `La meilleure heuristique constructive (${Z.bh.m.label}) rend un réseau valide sur ${pct(Z.bh.s.valid / Z.n, 0)} des ${Z.n} instances restantes, en ${dur(Z.bh.s.medTime)} (médiane). `
        + `Le PLNE compact seul prouve ${S.compact.O} optimums, jusqu'à une quarantaine de charges. `
        + `L'algorithme final rend un réseau valide sur ${fin.valid} instances en phase 1, ${fa.valid} après la phase 2, et prouve ${fa.O} optimums.`}));
    const cv = el('canvas', {'aria-label': 'Réseau optimal d\'une petite instance', title: 'cliquer pour rejouer', style: 'cursor:pointer'});
    const f11 = fig('1.1', el('div', {}, el('div', {class: 'plate hero'}, cv), mapKey(KEY_BASE.slice(0, 5), true)), '');
    f11.style.marginTop = '0';
    main.append(el('div', {class: 'intro'}, abs, f11));
    // jeu d'instances
    const byc = D.kpis.by_class, rng = {};
    CMP.instances.forEach(i => { const b = rng[i.cls] = rng[i.cls] || {l: [1e9, 0], s: [1e9, 0]}; b.l = [Math.min(b.l[0], i.loads), Math.max(b.l[1], i.loads)]; b.s = [Math.min(b.s[0], i.sources), Math.max(b.s[1], i.sources)]; });
    const r2 = a => a[0] === a[1] ? fmt(a[0], 0) : `${fmt(a[0], 0)}–${fmt(a[1], 0)}`;
    const tb = el('tbody', {});
    const tot = {n: 0, inf: 0, O: 0, F: 0, N: 0};
    CLASSES.forEach(c => {
      const b = byc[c];
      if (!b || !rng[c]) return;
      const row = {n: b.total, inf: b.infeasible, O: b.optimal, F: b.feasible - b.optimal, N: b.total - b.infeasible - b.feasible};
      Object.keys(tot).forEach(k => { tot[k] += row[k]; });
      tb.append(el('tr', {}, el('td', {}, CLS[c]), el('td', {class: 'num'}, r2(rng[c].l)), el('td', {class: 'num'}, r2(rng[c].s)),
        ...['n', 'inf', 'O', 'F', 'N'].map(k => el('td', {class: 'num'}, String(row[k])))));
    });
    tb.append(el('tr', {class: 'tot'}, el('td', {}, 'Étude principale'), el('td', {}), el('td', {}), ...['n', 'inf', 'O', 'F', 'N'].map(k => el('td', {class: 'num'}, String(tot[k])))));
    const out = D.kpis.instances - tot.n;
    if (out > 0) tb.append(el('tr', {}, el('td', {}, 'Écartées (dossier infeasible/)'), el('td', {}), el('td', {}), el('td', {class: 'num'}, String(out)), el('td', {class: 'num'}, String(out)),
      el('td', {class: 'num'}, '–'), el('td', {class: 'num'}, '–'), el('td', {class: 'num'}, '–')));
    const t12 = el('table', {class: 'bt'}, el('thead', {}, el('tr', {}, el('th', {}, 'Classe'), el('th', {class: 'num'}, 'Charges'), el('th', {class: 'num'}, 'Sources'), el('th', {class: 'num'}, 'Instances'),
      el('th', {class: 'num'}, 'Infaisables'), el('th', {class: 'num'}, 'Optimum prouvé'), el('th', {class: 'num'}, 'Valide, sans preuve'), el('th', {class: 'num'}, 'Sans réseau complet'))), tb);
    main.append(el('h3', {}, el('span', {class: 'no'}, '1.1'), 'Jeu d\'instances'),
      tab('1.2', 'Instances par classe ; 3 densités de graphe (0,15 ; 0,20 ; 0,25) × 2 saisons. Statut : meilleure issue toutes méthodes confondues.', t12));
    // résultats principaux
    const rows = [[`${Z.bh.m.label} (meilleure heuristique)`, Z.bh.m.key, Z.bh.m.exp], ['PLNE compact seul', 'compact', 'E3'], ['Algorithme final, phase 1', 'final', 'E9'], ['Algorithme final, phases 1 + 2', 'fa', 'E9 + E10']];
    const t13 = el('table', {class: 'bt'}, el('thead', {}, el('tr', {}, el('th', {}, 'Méthode'), el('th', {}, 'Exp.'), el('th', {class: 'num'}, 'Réseaux valides'),
      el('th', {class: 'num'}, 'Optimums prouvés'), el('th', {class: 'num'}, 'Écart médian'), el('th', {class: 'num'}, 'Temps médian'))),
      el('tbody', {}, rows.map(([l, k, e]) => {
        const s = S[k];
        return el('tr', {}, el('td', {}, l), el('td', {class: 'muted'}, e), el('td', {class: 'num'}, `${s.valid} (${pct(s.valid / Z.n, 0)})`),
          el('td', {class: 'num'}, String(s.O)), el('td', {class: 'num'}, s.medGap !== null ? fmt(s.medGap, 1) + ' %' : '–'), el('td', {class: 'num'}, dur(s.medTime)));
      })));
    main.append(el('h3', {}, el('span', {class: 'no'}, '1.2'), 'Résultats principaux'),
      tab('1.3', `${Z.n} instances non prouvées infaisables. Écart : à la meilleure solution connue, sur les réseaux valides. Détail par méthode et par taille en section 3.`, t13));
    // figure 1.1 : un réseau optimal tracé depuis les sources
    const ex = IDX.find(x => x.name === 'Petit_N75_S3_0.20_Ete') || IDX[0];
    const cap = f11.querySelector('figcaption');
    if (!ex) { cap.innerHTML = '<b>Figure 1.1.</b> Aucune trace enregistrée.'; return; }
    loadTrace(ex.name).then(tr => {
      if (!document.body.contains(cv)) return;
      const run = buildRun(tr.runs.final, tr.geo, 'final');
      const end = run.frames[run.frames.length - 1];
      const map = new NetMap(cv, tr.geo, {});
      A.onLeave(() => map.destroy());
      const order = bfsOrder(tr.geo, end.net);
      let i = -1, t0 = performance.now();
      const step = () => {
        if (!document.body.contains(cv)) return;
        const n = Math.min(order.length, Math.floor((performance.now() - t0) / 2600 * order.length));
        if (n !== i) { i = n; map.setState({net: new Set(order.slice(0, n)), feeders: n === order.length ? end.feeders : null}); }
        if (n < order.length) requestAnimationFrame(step);
      };
      cv.addEventListener('click', () => { t0 = performance.now(); i = -1; step(); });
      step();
      cap.innerHTML = `<b>Figure 1.1.</b> Réseau optimal de <span class="mono">${ex.name}</span> (${describe(tr.geo)}) : J = ${km(end.J, 2)}, ${(end.feeders || []).length} départs. Tracé en largeur depuis les sources ; une couleur par source.`;
    }).catch(e => { cap.innerHTML = `<b>Figure 1.1.</b> Trace indisponible (${e.message || e}).`; });
  };

  function bfsOrder(geo, net) {
    const P = prep(geo), seen = new Set(), out = [];
    let front = [...P.sources];
    const vis = new Set(front);
    while (front.length) {
      const nx = [];
      for (const u of front) for (const k of P.adj[u]) {
        if (!net.has(k) || seen.has(k)) continue;
        seen.add(k); out.push(k);
        const [a, b] = geo.edges[k], v = a === u ? b : a;
        if (!vis.has(v)) { vis.add(v); nx.push(v); }
      }
      front = nx;
    }
    for (const k of net) if (!seen.has(k)) out.push(k);
    return out;
  }

  // ======================================================================== 2 SIMULATION
  const AS = {inst: null, stage: 'heur', focus: null, run: 'final', hspeed: 12, mspeed: null};
  const prevSub = A.subOf;
  A.subOf = page => page === 'anim' ? AS.inst : (prevSub ? prevSub(page) : null);

  A.pages.anim = sub => {
    if (sub && IDX.some(x => x.name === sub)) AS.inst = sub;
    if (!AS.inst && IDX.length) AS.inst = (IDX.find(x => x.name.startsWith('Moyen')) || IDX[0]).name;
    main.append(...A.head('2', 'Simulation', `Rejeu des traces enregistrées des algorithmes sur ${IDX.length || 12} instances, une par taille et par densité. Chaque réseau final est jugé par <span class="mono">verify.py</span>.`));
    if (!IDX.length) {
      main.append(el('p', {class: 'empty'}, 'Aucune trace. Lancer ', el('code', {}, 'python dashboard/build_traces.py'), ' depuis la racine du dépôt, puis recharger.'));
      return;
    }
    main.append(tab('2.1', 'Plan d\'expérience, avec le statut de l\'algorithme final dans la trace. Cliquer une case pour choisir l\'instance.', doeTable()));
    const it = IDX.find(x => x.name === AS.inst), ci = CMPI[AS.inst] || {};
    main.append(el('div', {class: 'ihead', html: `<b class="mono">${AS.inst}</b> &nbsp;·&nbsp; ${describe(it)}` + (ci.ub ? ` &nbsp;·&nbsp; référence ${km(ci.ub, 2)} (${ci.opt ? 'optimum prouvé' : 'meilleure connue'})` : '')}));
    const nav = el('div', {class: 'subnav'});
    [['heur', '2.1', 'Heuristiques constructives'], ['milp', '2.2', 'Optimisation exacte (PLNE)']].forEach(([k, n, t]) =>
      nav.append(el('button', {class: AS.stage === k ? 'on' : '', onclick: () => { AS.stage = k; AS.focus = null; A.render('anim'); }}, el('span', {class: 'no'}, n), t)));
    main.append(nav);
    const body = el('div', {}, el('p', {class: 'empty'}, el('span', {class: 'spin'}), ' chargement de la trace…'));
    main.append(body);
    loadTrace(AS.inst).then(tr => {
      if (!document.body.contains(body)) return;
      body.innerHTML = '';
      if (AS.stage === 'heur') (AS.focus ? heurFocus : heurStage)(body, tr);
      else milpStage(body, tr);
    }).catch(e => { body.innerHTML = ''; body.append(el('p', {class: 'empty'}, 'Trace indisponible : ' + (e.message || e))); });
  };

  function doeTable() {
    const t = el('table', {class: 'doe'});
    t.append(el('thead', {}, el('tr', {}, el('th', {}, 'Taille'), ...DENS.map(d => el('th', {}, `densité ${d.replace('.', ',')}`)))));
    const tb = el('tbody', {});
    CLASSES.forEach(c => {
      const n = IDX.filter(x => x.cls === c);
      const tr = el('tr', {}, el('td', {class: 'rl'}, CLS[c], el('small', {}, n.length ? `${Math.min(...n.map(x => x.n_loads))}–${Math.max(...n.map(x => x.n_loads))} charges` : '')));
      DENS.forEach(d => {
        const it = IDX.find(x => x.cls === c && x.density === d);
        if (!it) { tr.append(el('td', {}, el('span', {class: 'muted', style: 'padding:5px 8px;display:block'}, '–'))); return; }
        const ci = CMPI[it.name] || {}, f = it.res.final || {};
        const st = f.status === 'OPTIMAL' ? 'optimal' : f.feasible ? (f.LB > 0 && f.gap !== null && f.gap !== undefined ? `écart ${pct(f.gap, 1)}` : 'valide') : 'non résolu';
        tr.append(el('td', {}, el('button', {class: it.name === AS.inst ? 'on' : '', title: it.name + (ci.opt ? ' (optimum connu)' : ''), onclick: () => { AS.inst = it.name; AS.focus = null; A.render('anim'); }},
          el('span', {}, `${short(it.name)} · ${SEASON[it.season]}`), el('span', {}, st))));
      });
      tb.append(tr);
    });
    t.append(tb);
    return t;
  }

  function speedSelect(opts, cur, onPick) {
    const s = el('select', {'aria-label': 'Vitesse', onchange: e => onPick(+e.target.value)});
    opts.forEach(([v, l]) => { const o = el('option', {value: v}, l); if (v === cur) o.selected = true; s.append(o); });
    return s;
  }
  function scrubber(onSeek) {
    const r = el('input', {type: 'range', min: 0, max: 1000, value: 0, class: 'scrub', 'aria-label': 'Position'});
    r.addEventListener('input', () => onSeek(r.value / 1000));
    return r;
  }
  function feedInto(box, items) {
    box.innerHTML = '';
    items.slice(-60).reverse().forEach(x => box.append(el('div', {html: `<span class="tm">${dur(x.t)}</span><span>${x.h}</span>`})));
  }

  // ------------------------------------------------ 2.1 les sept heuristiques en petits multiples
  function heurStage(body, tr) {
    const geo = tr.geo, ci = CMPI[AS.inst] || {};
    const runs = HEUR.filter(m => tr.runs[m]).map(m => buildRun(tr.runs[m], geo, m));
    const chosen = (tr.runs.final || []).find(e => e.k === 'init');
    const player = new Player(1, () => {});
    player.speed = 1 / AS.hspeed;
    A.onLeave(() => player.destroy());
    keyControls(player);
    const [pb, updBtn] = playBtn(player);
    const scrub = scrubber(u => { player.pause(); player.seek(u); });
    const ro = el('span', {class: 'ro'});
    body.append(el('div', {class: 'ctl'}, pb, el('button', {class: 'b sq', title: 'Recommencer', onclick: () => { player.seek(0); player.play(); }}, '↺'),
      el('span', {class: 'sep'}), el('span', {class: 'lab'}, 'durée'), speedSelect([[24, '24 s'], [12, '12 s'], [5, '5 s']], AS.hspeed, v => { AS.hspeed = v; player.speed = 1 / v; }),
      scrub, ro));
    const grid = el('div', {class: 'sm'});
    const panels = runs.map((run, k) => {
      const info = INFO[run.method];
      const cv = el('canvas', {});
      const m1 = el('div', {class: 'm1'}), m2 = el('div', {class: 'm2'});
      const go = () => { AS.focus = run.method; A.render('anim'); };
      grid.append(el('div', {class: 'pn click', role: 'button', tabindex: 0, title: 'agrandir', onclick: go, onkeydown: e => { if (e.key === 'Enter') go(); }},
        el('div', {class: 'h'}, el('b', {}, `${'abcdefg'[k]}) ${info.name}`), el('span', {}, info.exp)), cv, m1, m2));
      return {run, cv, m1, m2, map: null, last: null};
    });
    grid.append(el('div', {class: 'pn'}, el('div', {class: 'h'}, el('b', {}, 'Légende')),
      mapKey([...KEY_BASE, ['cells', 'cellule de Voronoi'], ['group', 'groupe de charges'], ['bad', 'départ hors limites'], ['unc', 'charge non couverte (fin)']])));
    body.append(fig('2.1', grid, 'Construction pas à pas, à cadence égale pour les sept heuristiques ; le temps de calcul réel s\'affiche à la fin. Cliquer un panneau pour l\'agrandir.'));
    requestAnimationFrame(() => panels.forEach(p => { p.map = new NetMap(p.cv, geo, {small: true}); A.onLeave(() => p.map.destroy()); }));
    // résultats finaux
    const ref = ci.ub;
    const res = runs.filter(r => r.end).sort((a, b) => (b.end.feasible - a.end.feasible) || (b.end.cov - a.end.cov) || (a.end.J - b.end.J));
    const t = el('table', {class: 'bt'}, el('thead', {}, el('tr', {}, el('th', {}, 'Méthode'), el('th', {}, 'Issue'), el('th', {class: 'num'}, 'J (km)'), el('th', {class: 'num'}, 'Écart à la réf.'),
      el('th', {class: 'num'}, 'Couverture'), el('th', {class: 'num'}, 'Départs'), el('th', {class: 'num'}, 'Temps'))),
      el('tbody', {}, res.map(r => {
        const e = r.end, mark = chosen && chosen.algo === r.method;
        return el('tr', {class: mark ? 'sel' : ''}, el('td', {}, INFO[r.method].name + (mark ? ' †' : '')), el('td', {}, statusChip(e)), el('td', {class: 'num'}, fmt(e.J, 2)),
          el('td', {class: 'num'}, e.feasible && ref ? '+' + pct((e.J - ref) / ref, 1) : '–'), el('td', {class: 'num'}, pct(e.cov, 0)),
          el('td', {class: 'num'}, String((e.feeders || []).length)), el('td', {class: 'num'}, dur(e.time)));
      })));
    body.append(tab('2.2', 'Résultat final de chaque heuristique, classé : valides d\'abord, puis couverture, puis J.', t),
      el('p', {class: 'fn', style: 'margin-top:-18px', html: (ref ? `Réf. : ${ci.opt ? 'optimum prouvé' : 'meilleure solution connue'}, ${km(ref, 2)}. ` : '') + (chosen ? '† Solution de départ retenue par l\'algorithme final (couverture maximale, puis J minimal).' : '')}));
    player.onTick = (u, jump) => {
      scrub.value = Math.round(u * 1000);
      ro.textContent = `avancement ${fmt(100 * u, 0)} %`;
      panels.forEach(p => {
        if (!p.map) return;
        const f = frameAtStep(p.run, u);
        if (f === p.last) return;
        p.map.setState(stateOf(f), !jump);
        p.last = f;
        const cov = f.final ? p.run.end.cov : owners(geo, f.net).cov;
        p.m1.innerHTML = `<span>J <b>${f.J ? fmt(f.J, 1) : '0'}</b> km</span><span>couv. ${pct(cov, 0)}</span>`;
        p.m2.innerHTML = '';
        if (f.final) p.m2.append(statusChip(p.run.end), el('span', {class: 'muted'}, ' ' + dur(p.run.end.time)));
        else p.m2.append(el('i', {}, f.label || PHASE[f.phase] || ''));
      });
    };
    player.onState = updBtn;
    requestAnimationFrame(() => { player.seek(0); player.play(); });
  }

  // ------------------------------------------------ 2.1 bis : une heuristique agrandie
  function heurFocus(body, tr) {
    const geo = tr.geo, m = AS.focus, info = INFO[m];
    if (!tr.runs[m]) { AS.focus = null; heurStage(body, tr); return; }
    const run = buildRun(tr.runs[m], geo, m);
    const player = new Player(1, () => {});
    player.speed = 1 / (AS.hspeed * 1.5);
    A.onLeave(() => player.destroy());
    keyControls(player);
    const [pb, updBtn] = playBtn(player);
    const scrub = scrubber(u => { player.pause(); player.seek(u); });
    const ro = el('span', {class: 'ro'});
    const pick = el('select', {'aria-label': 'Heuristique', onchange: e => { AS.focus = e.target.value; A.render('anim'); }},
      HEUR.filter(h => tr.runs[h]).map(h => { const o = el('option', {value: h}, INFO[h].name); if (h === m) o.selected = true; return o; }));
    const n = run.frames.length;
    const stepBy = d => { player.pause(); const i = clamp(Math.floor(player.pos * n) + d, 0, n - 1); player.seek((i + 0.5) / n); };
    body.append(el('div', {class: 'ctl'}, el('button', {class: 'b', onclick: () => { AS.focus = null; A.render('anim'); }}, '← Figure 2.1'), pick, el('span', {class: 'sep'}),
      pb, el('button', {class: 'b sq', title: 'Étape précédente', onclick: () => stepBy(-1)}, '‹'), el('button', {class: 'b sq', title: 'Étape suivante', onclick: () => stepBy(1)}, '›'), scrub, ro));
    const cv = el('canvas', {}), ov = el('div', {class: 'ov'});
    const phs = el('ol', {class: 'phs'}), kv = el('dl', {class: 'kv'}), log = el('div', {class: 'log'});
    const e = run.end;
    kv.append(el('dt', {}, 'Issue'), el('dd', {}, statusChip(e)), el('dt', {}, 'Longueur J'), el('dd', {}, km(e.J, 2)), el('dt', {}, 'Couverture'), el('dd', {}, pct(e.cov, 0)),
      el('dt', {}, 'Départs'), el('dd', {}, String((e.feeders || []).length)), el('dt', {}, 'Temps de calcul'), el('dd', {}, dur(e.time)));
    const left = fig('2.2', el('div', {}, el('div', {class: 'bigmap'}, cv, ov, el('div', {class: 'zoomhint'}, 'molette : zoom · double-clic : recadrer')),
      mapKey([...KEY_BASE, ['cells', 'cellule'], ['group', 'groupe'], ['bad', 'hors limites']], true)), `${info.name}, pas à pas, sur <span class="mono">${AS.inst}</span>.`);
    left.style.margin = '0';
    body.append(el('div', {class: 'split'}, left,
      el('div', {}, el('div', {class: 'side-h'}, info.name, el('small', {}, info.exp)), el('p', {class: 'princ'}, info.how), phs, kv, el('div', {class: 'lh'}, 'Journal'), log)));
    const map = new NetMap(cv, geo, {interactive: true});
    A.onLeave(() => { map.destroy(); window.removeEventListener('mouseup', map.up); });
    const kindOf = f => f.final ? 'end' : (f.cells ? 'cells' : (f.ev.k === 'cl' ? 'cl' : f.phase));
    const names = [...new Set(run.frames.map(kindOf).filter(Boolean))];
    let last = null;
    player.onTick = (u, jump) => {
      scrub.value = Math.round(u * 1000);
      const f = frameAtStep(run, u), i = clamp(Math.floor(u * n), 0, n - 1);
      ro.textContent = `étape ${i + 1} / ${n}`;
      if (f === last) return;
      last = f;
      map.setState(stateOf(f), !jump);
      const cur = kindOf(f);
      phs.innerHTML = '';
      let seen = false;
      names.forEach(p => { const on = p === cur; phs.append(el('li', {class: on ? 'on' : (seen ? '' : 'done')}, PHASE[p] || p)); if (on) seen = true; });
      ov.innerHTML = `J <b>${f.J ? fmt(f.J, 1) : '0'}</b> km · couv. ${pct(f.final ? e.cov : owners(geo, f.net).cov, 0)}` + (f.final ? ` · ${shortStatus(e)}` : '');
      feedInto(log, run.feed.filter(x => x.t <= f.t + 1e-9));
    };
    player.onState = updBtn;
    requestAnimationFrame(() => { player.seek(0); player.play(); });
  }

  // ------------------------------------------------ 2.2 PLNE : algorithme final ou PLNE compact seul
  function milpStage(body, tr) {
    const geo = tr.geo, meta = tr.meta, ci = CMPI[AS.inst] || {};
    const runs = {final: buildRun(tr.runs.final, geo, 'final'), compact: buildRun(tr.runs.compact, geo, 'compact')};
    runs.final.color = '--s1'; runs.compact.color = '--s7';
    const TL = meta.time_limit;
    const tmax = Math.max(1, Math.min(Math.max(runs.final.T, runs.compact.T), TL * 1.05));
    const over = Object.values(runs).filter(r => r.T > TL * 1.2);
    const player = new Player(tmax, () => {});
    const autoSpeed = [1, 5, 20, 60].reduce((b, v) => Math.abs(tmax / v - 25) < Math.abs(tmax / b - 25) ? v : b, 1);
    player.speed = AS.mspeed || autoSpeed;
    A.onLeave(() => player.destroy());
    keyControls(player);
    const [pb, updBtn] = playBtn(player);
    const scrub = scrubber(u => { player.pause(); player.seek(tmax * u); });
    const ro = el('span', {class: 'ro'});
    const seg = el('div', {class: 'seg'}, ...[['final', 'Algorithme final'], ['compact', 'PLNE compact seul']].map(([k, l]) =>
      el('button', {class: 'b' + (AS.run === k ? ' on' : ''), onclick: () => { AS.run = k; A.render('anim'); }}, el('span', {class: 'sw', style: `background:var(${runs[k].color})`}), l)));
    body.append(el('div', {class: 'ctl'}, seg, el('span', {class: 'sep'}), pb, el('button', {class: 'b sq', title: 'Recommencer', onclick: () => { player.seek(0); player.play(); }}, '↺'),
      el('span', {class: 'lab'}, 'vitesse'), speedSelect([1, 5, 20, 60].map(v => [v, '×' + v]), player.speed, v => { AS.mspeed = v; player.speed = v; }), scrub, ro));
    if (over.length) body.append(el('p', {class: 'note', html: over.map(r => `<b>${INFO[r.method].name}</b> : Gurobi n'a rendu la main qu'après ${dur(r.T)} pour ${fmt(TL, 0)} s demandées (racine non terminée, sans solution).`).join(' ') + ' Le rejeu s\'arrête à la limite.'}));
    const run = runs[AS.run], other = runs[AS.run === 'final' ? 'compact' : 'final'];
    const cv = el('canvas', {}), ov = el('div', {class: 'ov'});
    const left = fig('2.3', el('div', {}, el('div', {class: 'bigmap'}, cv, ov, el('div', {class: 'zoomhint'}, 'molette : zoom · double-clic : recadrer')), mapKey([...KEY_BASE, ['bad', 'hors limites'], ['unc', 'non couverte']], true)),
      `Meilleur réseau au temps <i>t</i> (${AS.run === 'final' ? 'algorithme final' : 'PLNE compact seul'}). Traces : ${fmt(TL, 0)} s par méthode, ${meta.threads} threads Gurobi${meta.date ? ', ' + meta.date : ''}.`);
    left.style.margin = '0';
    const dd = {}, kv = el('dl', {class: 'kv'});
    [['init', 'Solution de départ'], ['best', 'Meilleure solution'], ['lb', 'Borne inférieure'], ['gap', 'Écart certifié']].forEach(([k, l]) => { dd[k] = el('dd', {}, '–'); kv.append(el('dt', {}, l), dd[k]); });
    const phs = el('ol', {class: 'phs'}), log = el('div', {class: 'log'});
    const refs = [];
    if (ci.ub) refs.push({v: ci.ub, label: ci.opt ? `optimum ${km(ci.ub, 1)}` : `meilleure connue ${km(ci.ub, 1)}`, color: ci.opt ? '--st-opt' : '--text-3'});
    const conv = convergence([run, other], {tmax, refs});
    const f24 = fig('2.4', el('div', {}, conv.node, legend([[run.color, INFO[run.method].name], ['--s4', 'départ heuristique'], ['--s2', 'solution du LNS'], [other.color, INFO[other.method].name + ' (pâle)']])),
      'Meilleure solution (trait épais) et borne inférieure (trait fin) en fonction du temps.');
    f24.style.margin = '16px 0 8px';
    body.append(el('div', {class: 'split'}, left,
      el('div', {}, el('div', {class: 'side-h'}, INFO[run.method].name, el('small', {}, INFO[run.method].exp)), el('p', {class: 'princ'}, INFO[run.method].how), phs, kv, f24, el('div', {class: 'lh'}, 'Journal'), log)));
    const map = new NetMap(cv, geo, {interactive: true});
    A.onLeave(() => { map.destroy(); window.removeEventListener('mouseup', map.up); });
    const PH = run.method === 'final'
      ? [['screen', 'dépistage'], ['init', 'heuristiques'], ['repair_lns', 'réparation LNS'], ['cuts', 'coupes'], ['bb', 'B&B + LNS'], ['end', 'fin']]
      : [['bb', 'branch-and-bound'], ['end', 'fin']];
    const pt = {};
    run.phases.forEach(p => { if (pt[p.name] === undefined) pt[p.name] = p.t; });
    const sc = (tr.runs[run.method] || []).find(e => e.k === 'screen');
    if (sc) pt.screen = sc.t;
    if (run.init && pt.init === undefined) pt.init = run.init.t;
    if (run.end) pt.end = run.end.t;
    const steps = PH.filter(([k]) => pt[k] !== undefined);
    let lastF = null, lastFeed = -1;
    player.onTick = (t, jump) => {
      scrub.value = Math.round(1000 * t / tmax);
      ro.textContent = `t = ${dur(t)} / ${dur(tmax)}`;
      conv.setTime(t);
      const f = frameAtTime(run, t);
      if (f !== lastF) {
        lastF = f;
        map.setState(stateOf(f), !jump);
        const cov = owners(geo, f.net).cov;
        ov.innerHTML = f.net.size ? `J <b>${fmt(f.J, 2)}</b> km` + (cov < 1 - 1e-9 ? ` · couv. ${pct(cov, 0)}` : '') + (f.label ? ` · ${f.label}` : '') : 'pas encore de réseau';
      }
      const sols = run.series.sol.filter(p => p.t <= t && p.J !== null), lns = run.series.lns.filter(p => p.t <= t && !p.unc);
      const bestJ = Math.min(Infinity, ...sols.map(p => p.J), ...lns.map(p => p.J));
      const lbs = [...run.series.lp.filter(p => p[0] <= t && p[1] !== null).map(p => p[1]), ...run.series.bnd.filter(p => p[0] <= t && p[2] !== null).map(p => p[2])];
      const lb = lbs.length ? Math.max(...lbs) : null;
      const fin = run.end && t >= run.end.t ? run.end : null;
      const ini = run.init && t >= run.init.t ? run.init : null;
      dd.init.textContent = ini ? `${km(ini.J, 1)} (${INFO[ini.algo] ? INFO[ini.algo].name : ini.algo}${ini.cov < 1 ? ', couv. ' + pct(ini.cov, 0) : ''})` : (run.init ? '…' : 'aucune');
      dd.best.textContent = Number.isFinite(bestJ) ? km(bestJ, 2) + (ini && ini.cov >= 1 && ini.J > bestJ + 1e-6 ? ` (−${pct((ini.J - bestJ) / ini.J, 1)})` : '') : '–';
      dd.lb.textContent = lb ? km(lb, 2) : '–';
      dd.gap.innerHTML = '';
      if (fin && fin.status === 'OPTIMAL') dd.gap.append(stt('--st-opt', 'optimum prouvé'));
      else dd.gap.textContent = Number.isFinite(bestJ) && lb ? pct(Math.max(0, bestJ - lb) / bestJ, 2) : '–';
      let cur = null;
      steps.forEach(([k]) => { if (pt[k] <= t + 1e-9) cur = k; });
      phs.innerHTML = '';
      let passed = true;
      steps.forEach(([k, l]) => { const on = k === cur; if (on) passed = false; phs.append(el('li', {class: on ? 'on' : (passed && cur ? 'done' : '')}, l)); });
      const items = run.feed.filter(x => x.t <= t + 1e-9);
      if (items.length !== lastFeed) { lastFeed = items.length; feedInto(log, items); }
    };
    player.onState = updBtn;
    body.append(instanceSummary(tr, runs, ci));
    requestAnimationFrame(() => { player.seek(0); player.play(); });
  }

  function instanceSummary(tr, runs, ci) {
    const rows = [{section: 'Heuristiques (trace)'}];
    HEUR.forEach(m => {
      const e = (tr.runs[m] || []).slice(-1)[0];
      if (!e) return;
      rows.push({label: INFO[m].name, v: e.J, state: e.feasible ? 'ok' : (e.viol ? 'bad' : 'part'), color: '--s1', note: `${shortStatus(e)} · ${dur(e.time)}`, tip: statusText(e) + ` · ${dur(e.time)}`});
    });
    rows.push({section: `PLNE (trace, ${fmt(tr.meta.time_limit, 0)} s)`});
    ['compact', 'final'].forEach(m => {
      const e = runs[m].end;
      if (!e) return;
      rows.push({label: INFO[m].name, v: e.feasible ? e.J : null, state: 'ok', color: runs[m].color, note: `${shortStatus(e)} · ${dur(e.time)}`, tip: statusText(e)});
    });
    const res = ci.res || {};
    rows.push({section: 'Campagne complète'});
    [['final', 'Final, phase 1 (E9)'], ['attack', 'Final, phase 2 (E10, 30 min)'], ['compact', 'PLNE compact (E3, 900 s)']].forEach(([m, l]) => {
      const r = res[m];
      if (!r) return;
      const ok = valid(r);
      rows.push({label: l, v: ok ? r[1] : null, state: 'ok', color: '--s6', note: ok ? `${r[0] === 'O' ? 'optimum prouvé' : 'valide'} · ${dur(r[3])}` : `${r[0] === 'P' ? 'partiel ' + pct(r[2], 0) : 'aucune solution'} · ${dur(r[3])}`});
    });
    const refs = [];
    if (ci.ub) refs.push({v: ci.ub, color: ci.opt ? '--st-opt' : '--text-3'});
    if (ci.lb && !ci.opt) refs.push({v: ci.lb, color: '--s1'});
    const hs = HEUR.filter(m => m !== 'voronoi_free').map(m => (tr.runs[m] || []).slice(-1)[0]).filter(Boolean);
    const ok = hs.filter(e => e.feasible), bestH = ok.length ? Math.min(...ok.map(e => e.J)) : null;
    const fe = runs.final.end, ce = runs.compact.end, ref = ci.ub;
    const parts = [];
    parts.push(bestH ? `Meilleure heuristique valide : ${km(bestH, 1)}${ref ? ` (+${pct((bestH - ref) / ref, 1)})` : ''}.` : `Aucune heuristique valide (couverture max. ${pct(Math.max(...hs.map(e => e.cov)), 0)}).`);
    if (fe) parts.push(fe.feasible ? `Algorithme final : ${km(fe.J, 1)} en ${dur(fe.time)}${fe.status === 'OPTIMAL' ? ', optimum prouvé' : fe.LB ? `, écart certifié ${pct((fe.J - fe.LB) / fe.J, 1)}` : ''}.` : `Algorithme final : pas de réseau complet en ${fmt(tr.meta.time_limit, 0)} s.`);
    if (ce) parts.push(ce.feasible ? `PLNE seul : ${ce.status === 'OPTIMAL' ? 'optimum prouvé' : km(ce.J, 1)} en ${dur(ce.time)}.` : `PLNE seul : aucun réseau (${dur(ce.time)}).`);
    return fig('2.5', dotRows(rows, refs), `Longueur J de toutes les méthodes sur <span class="mono">${AS.inst}</span>. Disque plein : réseau valide ; cercle orange : partiel ; cercle rouge : hors limites. Trait vert : optimum ; gris : meilleure connue ; bleu : meilleure borne. ${parts.join(' ')}`);
  }

  // ======================================================================== 3 COMPARAISON
  const CS = {cls: 'all', dens: 'all', season: 'all'};
  const OUT = [['O', 'optimum prouvé', '--st-opt'], ['F', 'réseau valide', '--st-pot'], ['P', 'partiel', '--st-part'],
    ['V', 'hors limites', '--st-viol'], ['N', 'aucune solution', '--st-none'], ['NA', 'non lancée', '--st-na']];
  const FAM = {heur: 'Heuristiques constructives', exact: 'PLNE exacts', hybrid: 'Algorithme final (heuristiques + PLNE)'};

  A.pages.compare = () => {
    const M = methodsFA();
    main.append(...A.head('3', 'Comparaison des méthodes', `Campagne complète, ${M.length} méthodes ; chaque réseau est jugé par <span class="mono">verify.py</span>. Les instances prouvées infaisables sont retirées. « Non lancée » : PLNE arrêté après 5 échecs consécutifs par taille croissante.`));
    const sel = (key, label, opts) => {
      const s = el('select', {onchange: e => { CS[key] = e.target.value; A.render('compare'); }});
      opts.forEach(([v, l]) => { const o = el('option', {value: v}, l); if (CS[key] === v) o.selected = true; s.append(o); });
      return el('span', {}, el('label', {}, label), s);
    };
    const all = CMP.instances.filter(i => (CS.dens === 'all' || i.dens === CS.dens) && (CS.season === 'all' || i.season === CS.season));
    const slice = all.filter(i => CS.cls === 'all' || i.cls === CS.cls);
    const usable = slice.filter(i => !i.inf), nInf = slice.length - usable.length;
    main.append(el('div', {class: 'filters'},
      sel('cls', 'Taille', [['all', 'toutes'], ...CLASSES.map(c => [c, CLS[c]])]),
      sel('dens', 'Densité', [['all', 'toutes'], ...DENS.map(d => [d, d.replace('.', ',')])]),
      sel('season', 'Saison', [['all', 'les deux'], ['Ete', 'été'], ['Hiver', 'hiver']]),
      el('span', {class: 'ro', style: 'margin-left:auto'}, `n = ${usable.length} instances` + (nInf ? ` (${nInf} infaisable${nInf > 1 ? 's' : ''} retirée${nInf > 1 ? 's' : ''})` : ''))));
    if (!usable.length) { main.append(el('p', {class: 'empty'}, 'Aucune instance dans cette sélection.')); return; }
    const Z = summaryStats(usable), S = Z.S;
    const optAll = usable.filter(i => i.opt).length;
    const gap = s => s.medGap !== null ? fmt(s.medGap, 1) + ' %' : '–';
    main.append(el('ol', {class: 'find'},
      el('li', {html: `<b>Heuristiques.</b> La meilleure, ${Z.bh.m.label}, rend un réseau valide sur ${Z.bh.s.valid} des ${usable.length} instances (${pct(Z.bh.s.valid / usable.length, 0)}), à ${gap(Z.bh.s)} de la meilleure connue (médiane), en ${dur(Z.bh.s.medTime)}.`}),
      el('li', {html: `<b>PLNE seul.</b> ${Z.ex.m.label} : ${Z.ex.s.O} optimums prouvés, ${Z.ex.s.valid} réseaux valides ; ${Z.ex.s.NA} instances non lancées.`}),
      el('li', {html: `<b>Algorithme final.</b> Phase 1 : ${S.final.valid} réseaux valides, ${S.final.O} optimums. Phases 1 + 2 : ${S.fa.valid} réseaux valides, ${S.fa.O} optimums, sur ${optAll} optimums connus.`})));
    // tableau 3.1 : taux de réseaux valides par taille
    const cols = [...CLASSES, 'all'];
    const byCls = c => all.filter(i => !i.inf && (c === 'all' || i.cls === c));
    const tbl = el('table', {class: 'bt heat'});
    tbl.append(el('thead', {}, el('tr', {}, el('th', {}, 'Méthode'), el('th', {}, 'Exp.'), el('th', {}, 'Budget'),
      ...cols.map(c => el('th', {class: 'num', style: 'text-align:center'}, c === 'all' ? `Toutes (${byCls('all').length})` : `${CLS[c]} (${byCls(c).length})`)))));
    const tb = el('tbody', {});
    let fam = null;
    M.forEach(m => {
      if (m.family !== fam) { fam = m.family; tb.append(el('tr', {class: 'grp'}, el('td', {colspan: cols.length + 3}, FAM[fam]))); }
      const tr = el('tr', {}, el('td', {}, m.label), el('td', {class: 'muted'}, m.exp), el('td', {class: 'muted', style: 'font-size:12px'}, m.budget));
      cols.forEach(c => {
        const insts = byCls(c), s = stat(insts, m.key), rate = insts.length ? s.valid / insts.length : 0;
        const q = rate <= 0 ? null : Math.min(7, 1 + Math.floor(rate * 6.999));
        const td = el('td', {class: 'cell', style: q ? `background:var(--q${q});color:${textOn('--q' + q)}` : 'color:var(--text-3)'},
          el('div', {class: 'c1'}, !insts.length ? '' : s.NA === insts.length ? 'non lancée' : pct(rate, 0)),
          el('div', {class: 'c2'}, s.medGap !== null ? `méd. ${fmt(s.medGap, 1)} %` : ' '));
        hover(td, () => `<b>${m.label}</b> · ${c === 'all' ? 'toutes tailles' : CLS[c]}<br>${insts.length} instances : ${s.O} optimum prouvé, ${s.F} valides, ${s.P} partielles, ${s.V} hors limites, ${s.N} sans solution, ${s.NA} non lancées` + (s.medTime !== null ? `<br>temps médian ${dur(s.medTime)}` : ''));
        tr.append(td);
      });
      tb.append(tr);
    });
    tbl.append(tb);
    main.append(tab('3.1', 'Part des instances où la méthode rend un réseau complet et valide (non lancée = échec), et écart médian de ces réseaux à la meilleure solution connue. Filtres densité et saison appliqués ; colonnes par taille.', tbl));
    main.append(fig('3.1', el('div', {}, outcomeBars(M, S, usable.length), legend(OUT.map(([k, l, c]) => [c, l, k === 'NA']))), `Issue de chaque méthode sur les ${usable.length} instances de la sélection.`));
    main.append(fig('3.2', strip(M, usable, 'gap'), 'Écart à la meilleure solution connue, un point par réseau valide ; trait : médiane. 0 % = meilleure connue (souvent l\'optimum prouvé).'));
    main.append(fig('3.3', strip(M, usable, 'time'), 'Temps de calcul (échelle log), un point par instance tentée, quelle que soit l\'issue. Limites des PLNE : 900 s ; 300 s en phase 1 pour Grand et Très grand ; + 30 min en phase 2.'));
    main.append(fig('3.4', profile(usable), 'Profil de performance : part des instances où la méthode rend un réseau valide à moins de τ de la meilleure solution connue.'));
  };

  function outcomeBars(M, S, total) {
    const W = 1100, rowH = 26, left = 270, top = 6, H = top + M.length * rowH + 28;
    const s = svg(W, H), sc = (W - left - 20) / total;
    niceTicks(0, total, 8).forEach(v => { const x = left + v * sc; sv('line', {x1: x, x2: x, y1: top, y2: H - 24, class: 'grid'}, s); sv('text', {x, y: H - 8, 'text-anchor': 'middle'}, s).textContent = v; });
    M.forEach((m, i) => {
      const y = top + i * rowH, st = S[m.key];
      sv('text', {x: left - 10, y: y + rowH / 2 + 4, 'text-anchor': 'end', class: 'lbl'}, s).textContent = m.label;
      let x = left;
      OUT.forEach(([k, l, c]) => {
        const v = st[k];
        if (!v) return;
        const w = v * sc;
        const r = sv('rect', {x: x + 1, y: y + 5, width: Math.max(w - 2, 1), height: rowH - 10, style: `fill:var(${c})`}, s);
        hover(r, () => `<b>${m.label}</b><br>${l} : <b>${v}</b> (${pct(v / total, 0)})`);
        if (w > 26) sv('text', {x: x + w / 2, y: y + rowH / 2 + 4, 'text-anchor': 'middle', style: `fill:${textOn(c)};font-size:11px;pointer-events:none`}, s).textContent = v;
        x += w;
      });
    });
    return s;
  }

  function strip(M, insts, what) {
    const W = 1100, rowH = 24, left = 270, right = 130, top = 8, H = top + M.length * rowH + 32;
    const s = svg(W, H);
    let x, ticks;
    if (what === 'gap') {
      const xmax = 60;
      x = v => left + (W - left - right) * Math.min(v, xmax) / xmax;
      ticks = [0, 10, 20, 30, 40, 50, 60].map(v => [v, v === 60 ? '≥ 60 %' : v + ' %']);
    } else {
      x = logX(0.001, 3000, left, W - right);
      ticks = [[0.001, '1 ms'], [0.01, '10 ms'], [0.1, '0,1 s'], [1, '1 s'], [10, '10 s'], [100, '100 s'], [300, '5 min'], [1800, '30 min']];
    }
    ticks.forEach(([v, l]) => { sv('line', {x1: x(v), x2: x(v), y1: top, y2: H - 26, class: 'grid'}, s); sv('text', {x: x(v), y: H - 10, 'text-anchor': 'middle'}, s).textContent = l; });
    M.forEach((m, i) => {
      const y = top + i * rowH + rowH / 2;
      sv('text', {x: left - 10, y: y + 4, 'text-anchor': 'end', class: 'lbl'}, s).textContent = m.label;
      const pts = [];
      insts.forEach(inst => {
        const r = inst.res[m.key];
        if (!r) return;
        if (what === 'gap') { if (valid(r) && inst.ub && r[1]) pts.push({v: Math.max(0, 100 * (r[1] - inst.ub) / inst.ub), inst, r}); }
        else if (r[3] !== null && r[3] !== undefined) pts.push({v: Math.max(r[3], 0.001), inst, r});
      });
      pts.forEach((p, j) => {
        const c = sv('circle', {cx: x(p.v), cy: y + ((j % 5) - 2) * 2, r: 3.2, style: 'fill:var(--s1);opacity:.5'}, s);
        hover(c, () => `<b>${p.inst.name}</b><br>${m.label}<br>` + (what === 'gap' ? `J = ${km(p.r[1], 2)} · meilleure connue ${km(p.inst.ub, 2)}<br>écart <b>${fmt(p.v, 2)} %</b>` : `temps <b>${dur(p.r[3])}</b> · ${(OUT.find(o => o[0] === (p.r[0] === 'I' ? 'N' : p.r[0])) || [0, p.r[0]])[1]}`));
      });
      if (pts.length) {
        const med = A.quant(pts.map(p => p.v).sort((a, b) => a - b), 0.5);
        sv('line', {x1: x(med), x2: x(med), y1: y - 9, y2: y + 9, style: 'stroke:var(--text-1);stroke-width:2'}, s);
        sv('text', {x: W - right + 10, y: y + 4}, s).textContent = `n = ${pts.length} · ${what === 'gap' ? fmt(med, 1) + ' %' : dur(med)}`;
      } else sv('text', {x: left + 6, y: y + 4, style: 'font-style:italic'}, s).textContent = what === 'gap' ? 'aucun réseau valide' : 'non lancée';
    });
    return s;
  }

  function profile(insts) {
    const series = [
      {label: 'Meilleure heuristique', get: i => bestOf(i, ['voronoi', 'sweep', 'savings', 'mergetree', 'tomato'])},
      {label: 'PLNE naïf', get: i => bestOf(i, ['naive'])},
      {label: 'PLNE compact', get: i => bestOf(i, ['compact'])},
      {label: 'Final, phase 1', get: i => bestOf(i, ['final'])},
      {label: 'Final, phases 1 + 2', get: i => bestOf(i, ['final', 'attack'])},
    ];
    const W = 1100, H = 320, L = 56, R = 210, T = 14, B = 40, tmax = 30;
    const s = svg(W, H);
    const x = v => L + (W - L - R) * v / tmax, y = v => T + (H - T - B) * (1 - v);
    [0, 5, 10, 15, 20, 25, 30].forEach(v => { sv('line', {x1: x(v), x2: x(v), y1: T, y2: H - B, class: 'grid'}, s); sv('text', {x: x(v), y: H - B + 16, 'text-anchor': 'middle'}, s).textContent = v + ' %'; });
    [0, .25, .5, .75, 1].forEach(v => { sv('line', {x1: L, x2: W - R, y1: y(v), y2: y(v), class: 'grid'}, s); sv('text', {x: L - 6, y: y(v) + 4, 'text-anchor': 'end'}, s).textContent = fmt(100 * v, 0) + ' %'; });
    sv('text', {x: W - R, y: H - 6, 'text-anchor': 'end', class: 'ax'}, s).textContent = 'τ : écart à la meilleure connue';
    const n = insts.length;
    const curves = series.map((se, k) => {
      const g = insts.map(i => se.get(i)).filter(v => v !== null).sort((a, b) => a - b);
      let d = `M${x(0)},${y(0)}`, cnt = 0;
      g.forEach(v => { if (v > tmax) return; cnt++; d += ` H${x(v)} V${y(cnt / n)}`; });
      d += ` H${x(tmax)}`;
      sv('path', {d, style: `fill:none;stroke:var(${PAL[k]});stroke-width:2`}, s);
      return {se, g, end: cnt / n, color: PAL[k]};
    });
    const lab = curves.map(c => ({c, y: y(c.end)})).sort((a, b) => a.y - b.y);
    for (let i = 1; i < lab.length; i++) if (lab[i].y - lab[i - 1].y < 14) lab[i].y = lab[i - 1].y + 14;
    lab.forEach(({c, y: yy}) => { sv('text', {x: W - R + 10, y: yy + 4, class: 'lbl'}, s).textContent = `${c.se.label} · ${pct(c.end, 0)}`; sv('rect', {x: W - R + 1, y: yy - 1, width: 6, height: 2, style: `fill:var(${c.color})`}, s); });
    const cross = sv('line', {y1: T, y2: H - B, style: 'stroke:var(--text-3);display:none'}, s);
    const ov = sv('rect', {x: L, y: T, width: W - L - R, height: H - T - B, style: 'fill:transparent'}, s);
    ov.addEventListener('mousemove', ev => {
      const r = s.getBoundingClientRect(), px = (ev.clientX - r.left) * W / r.width, tau = clamp((px - L) / (W - L - R) * tmax, 0, tmax);
      cross.setAttribute('x1', px); cross.setAttribute('x2', px); cross.style.display = '';
      showTip(`<b>τ = ${fmt(tau, 1)} %</b><br>` + curves.map(c => `<span class="sw" style="background:var(${c.color})"></span> ${c.se.label} : <b>${pct(c.g.filter(v => v <= tau).length / n, 0)}</b>`).join('<br>'), ev);
    });
    ov.addEventListener('mouseleave', () => { cross.style.display = 'none'; hideTip(); });
    return el('div', {}, s, legend(curves.map(c => [c.color, c.se.label])));
  }
  function bestOf(i, keys) {
    let b = null;
    keys.forEach(k => { const r = i.res[k]; if (valid(r) && r[1] && i.ub) { const g = Math.max(0, 100 * (r[1] - i.ub) / i.ub); b = b === null ? g : Math.min(b, g); } });
    return b;
  }

  // outils partagés avec lab.js
  A.demo = {NetMap, buildRun, owners, prep, INFO, statusText, statusChip, shortStatus, stt, km, pct, dur, describe, convergence, frameAtTime, stateOf, HEUR, CLS, SEASON, CMPI, loadTrace, IDX, fig, tab, mapKey, KEY_BASE, feedInto};
})();
