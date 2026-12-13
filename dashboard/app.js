/* Tableau de bord de l'étude v2 : rendu des pages, tableaux, graphiques SVG et cartes canvas. */
(function () {
  const D = window.DATA, C = window.CONTENT;
  const CAT_VAR = {OPT: '--st-opt', INF: '--st-inf', POT: '--st-pot', GAP: '--st-gap', PART: '--st-part', VIOL: '--st-viol', NONE: '--st-none', NA: '--st-na'};
  const DARK_TEXT = new Set(['POT', 'GAP', 'PART', 'NONE', 'NA']);
  const SERIES = ['--s1', '--s2', '--s3', '--s4', '--s5', '--s6', '--s7', '--s8'];
  const CLASSES = ['Petit', 'Moyen', 'Grand', 'TrèsGrand'];
  const main = document.getElementById('main');
  const tip = document.getElementById('tip');
  const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const fmt = (v, d = 1) => (v === null || v === undefined || Number.isNaN(v)) ? '–' : Number(v).toLocaleString('fr-FR', {maximumFractionDigits: d, minimumFractionDigits: 0});

  // ---------------------------------------------------------------- utilitaires
  function el(tag, attrs = {}, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === 'html') e.innerHTML = v; else if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v);
    }
    for (const k of kids.flat()) if (k !== null && k !== undefined) e.append(k.nodeType ? k : document.createTextNode(k));
    return e;
  }
  const NS = 'http://www.w3.org/2000/svg';
  function sv(tag, attrs = {}, parent) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    if (parent) parent.append(e);
    return e;
  }
  function svg(w, h) { return sv('svg', {viewBox: `0 0 ${w} ${h}`, width: '100%', role: 'img'}); }
  function showTip(html, ev) {
    tip.innerHTML = html; tip.style.display = 'block';
    const x = Math.min(ev.clientX + 14, window.innerWidth - tip.offsetWidth - 10);
    const y = Math.min(ev.clientY + 14, window.innerHeight - tip.offsetHeight - 10);
    tip.style.left = x + 'px'; tip.style.top = y + 'px';
  }
  function hideTip() { tip.style.display = 'none'; }
  function hover(node, htmlFn) {
    node.addEventListener('mousemove', ev => showTip(htmlFn(), ev));
    node.addEventListener('mouseleave', hideTip);
  }
  function legend(items) {
    return el('div', {class: 'legend'}, items.map(([color, label, hatch]) =>
      el('span', {class: 'pill'}, el('span', {class: 'sw', style: `background:${hatch ? `repeating-linear-gradient(45deg, var(${color}), var(${color}) 3px, var(--surface-1) 3px, var(--surface-1) 5px)` : `var(${color})`}`}), label)));
  }
  function head(no, title, lede) {
    const h = el('h2', {}, el('span', {class: 'no'}, no), title);
    return lede ? [h, el('p', {class: 'lede', html: lede})] : [h];
  }
  function catLegend(cats) { return legend(cats.map(c => [CAT_VAR[c], D.cat_label[c], c === 'NA'])); }
  function quant(a, q) { if (!a.length) return NaN; const p = (a.length - 1) * q, i = Math.floor(p); return a[i] + (a[Math.min(i + 1, a.length - 1)] - a[i]) * (p - i); }

  // ---------------------------------------------------------------- tableaux
  function table(t, opts = {}) {
    if (!t || !t.columns) return el('p', {class: 'muted'}, 'Tableau indisponible (résultats pas encore calculés).');
    const thead = el('thead', {}, el('tr', {}, t.columns.map(c => el('th', {}, c))));
    const tbody = el('tbody', {}, t.rows.map(r => el('tr', {}, r.map(c => el('td', {class: /^-?[\d.,]+( %)?$/.test(c) ? 'num' : ''}, c)))));
    const wrap = el('div', {class: 'tw', style: opts.maxh ? `max-height:${opts.maxh}px` : ''}, el('table', {class: 't'}, thead, tbody));
    const box = el('div', {});
    if (opts.title !== false) box.append(el('div', {class: 'tcap', style: 'margin-top:14px'}, el('b', {}, t.title)));
    box.append(wrap);
    if (t.notes && t.notes.length && opts.notes !== false) box.append(el('div', {class: 'fn'}, t.notes.map(n => el('div', {}, n.replace(/\*\*/g, '').replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')))));
    return box;
  }

  // ---------------------------------------------------------------- graphiques
  function stackedBars(stages, total, cats) {
    const W = 1100, rowH = 34, left = 250, top = 8, H = top + stages.length * rowH + 30;
    const s = svg(W, H), sc = (W - left - 20) / total;
    for (let v = 0; v <= total; v += total > 50 ? 25 : 1) {
      const x = left + v * sc;
      sv('line', {x1: x, x2: x, y1: top, y2: H - 26, class: 'grid'}, s);
      sv('text', {x, y: H - 10, 'text-anchor': 'middle'}, s).textContent = v;
    }
    stages.forEach((st, i) => {
      const y = top + i * rowH;
      const t = sv('text', {x: left - 10, y: y + rowH / 2 + 4, 'text-anchor': 'end', class: 'lbl'}, s);
      t.textContent = st.label;
      let x = left;
      for (const c of cats) {
        const v = st.counts[c] || 0;
        if (!v) continue;
        const w = v * sc;
        const r = sv('rect', {x: x + 1, y: y + 7, width: Math.max(w - 2, 1), height: rowH - 14, style: `fill:var(${CAT_VAR[c]})`}, s);
        if (c === 'NA') r.setAttribute('style', `fill:var(--st-na);stroke:var(--border)`);
        hover(r, () => `<b>${st.label}</b><br>${D.cat_label[c]} : <b>${v}</b> instance(s) (${fmt(100 * v / total)} %)` +
          ((st.examples || {})[c] ? `<br><span class="muted">ex. : ${st.examples[c].slice(0, 4).join(', ')}</span>` : ''));
        if (w > 22) {
          const tx = sv('text', {x: x + w / 2, y: y + rowH / 2 + 4, 'text-anchor': 'middle', style: `fill:${DARK_TEXT.has(c) ? '#191919' : '#ffffff'};font-weight:600;pointer-events:none`}, s);
          tx.textContent = v;
        }
        x += w;
      }
    });
    return s;
  }

  function gapDots(series) {
    const W = 1100, rowH = 30, left = 250, top = 8, H = top + series.length * rowH + 34;
    const all = series.flatMap(s => s.points.map(p => p.gap));
    const xmax = Math.max(5, Math.ceil((Math.max(0, ...all) + 1) / 5) * 5);
    const s = svg(W, H), sc = (W - left - 20) / xmax;
    for (let v = 0; v <= xmax; v += xmax > 20 ? 5 : 1) {
      const x = left + v * sc;
      sv('line', {x1: x, x2: x, y1: top, y2: H - 28, class: 'grid'}, s);
      sv('text', {x, y: H - 12, 'text-anchor': 'middle'}, s).textContent = v + ' %';
    }
    series.forEach((st, i) => {
      const y = top + i * rowH + rowH / 2;
      sv('text', {x: left - 10, y: y + 4, 'text-anchor': 'end', class: 'lbl'}, s).textContent = st.label;
      const g = st.points.map(p => p.gap).sort((a, b) => a - b);
      if (g.length) {
        const m = quant(g, 0.5);
        sv('line', {x1: left + m * sc, x2: left + m * sc, y1: y - 10, y2: y + 10, style: 'stroke:var(--text-1);stroke-width:2.5'}, s);
      }
      st.points.forEach((p, j) => {
        const c = sv('circle', {cx: left + p.gap * sc, cy: y + ((j % 3) - 1) * 4, r: 5, style: 'fill:var(--s1);stroke:var(--surface-1);stroke-width:1.5;opacity:.85'}, s);
        hover(c, () => `<b>${p.name}</b><br>${st.label}<br>écart certifié : <b>${fmt(p.gap, 2)} %</b>`);
      });
    });
    return s;
  }

  function boxes(groups, opts) {
    const W = 1100, H = 300, left = 56, right = 20, top = 14, bottom = 56;
    const s = svg(W, H);
    const vals = groups.flatMap(g => g.values);
    const lo = opts.min ?? Math.floor(Math.min(...vals) / 10) * 10, hi = opts.max ?? Math.ceil(Math.max(...vals) / 10) * 10;
    const y = v => top + (H - top - bottom) * (1 - (v - lo) / (hi - lo));
    for (let v = lo; v <= hi; v += opts.step || 10) {
      sv('line', {x1: left, x2: W - right, y1: y(v), y2: y(v), class: 'grid'}, s);
      sv('text', {x: left - 8, y: y(v) + 4, 'text-anchor': 'end'}, s).textContent = v + (opts.unit || '');
    }
    if (opts.ref !== undefined) {
      sv('line', {x1: left, x2: W - right, y1: y(opts.ref), y2: y(opts.ref), style: 'stroke:var(--text-2);stroke-dasharray:4 3'}, s);
      sv('text', {x: W - right, y: y(opts.ref) - 5, 'text-anchor': 'end'}, s).textContent = opts.refLabel || '';
    }
    const bw = (W - left - right) / groups.length;
    groups.forEach((g, i) => {
      const a = [...g.values].sort((p, q) => p - q), cx = left + bw * (i + 0.5);
      const label = sv('text', {x: cx, y: H - bottom + 18, 'text-anchor': 'middle', class: 'lbl'}, s);
      label.textContent = g.label;
      sv('text', {x: cx, y: H - bottom + 33, 'text-anchor': 'middle'}, s).textContent = `${a.length} inst.`;
      if (!a.length) return;
      const q1 = quant(a, .25), q2 = quant(a, .5), q3 = quant(a, .75), mn = a[0], mx = a[a.length - 1];
      const col = g.color || '--s1';
      sv('line', {x1: cx, x2: cx, y1: y(mx), y2: y(mn), style: `stroke:var(${col})`}, s);
      const r = sv('rect', {x: cx - bw * .22, y: y(q3), width: bw * .44, height: Math.max(1, y(q1) - y(q3)), rx: 4, style: `fill:var(${col});fill-opacity:.25;stroke:var(${col});stroke-width:1.5`}, s);
      sv('line', {x1: cx - bw * .22, x2: cx + bw * .22, y1: y(q2), y2: y(q2), style: 'stroke:var(--text-1);stroke-width:2.5'}, s);
      hover(r, () => `<b>${g.label}</b><br>médiane <b>${fmt(q2)}${opts.unit || ''}</b><br>quartiles ${fmt(q1)} – ${fmt(q3)}<br>min ${fmt(mn)} · max ${fmt(mx)}<br>${a.length} instances`);
    });
    return s;
  }

  function profile(series) {
    const W = 1100, H = 320, left = 56, right = 20, top = 14, bottom = 40;
    const s = svg(W, H), xmin = 0.1, xmax = 900;
    const ymax = Math.max(...series.map(p => p.times.length)) + 5;
    const x = v => left + (W - left - right) * (Math.log10(Math.max(v, xmin)) - Math.log10(xmin)) / (Math.log10(xmax) - Math.log10(xmin));
    const y = v => top + (H - top - bottom) * (1 - v / ymax);
    [0.1, 1, 10, 100, 900].forEach(v => { sv('line', {x1: x(v), x2: x(v), y1: top, y2: H - bottom, class: 'grid'}, s); sv('text', {x: x(v), y: H - bottom + 16, 'text-anchor': 'middle'}, s).textContent = v + ' s'; });
    for (let v = 0; v <= ymax; v += 20) { sv('line', {x1: left, x2: W - right, y1: y(v), y2: y(v), class: 'grid'}, s); sv('text', {x: left - 8, y: y(v) + 4, 'text-anchor': 'end'}, s).textContent = v; }
    series.forEach((p, i) => {
      let d = `M${x(xmin)},${y(0)}`;
      p.times.forEach((t, k) => { d += ` H${x(t)} V${y(k + 1)}`; });
      d += ` H${x(xmax)}`;
      sv('path', {d, style: `fill:none;stroke:var(${SERIES[i]});stroke-width:2.2`}, s);
    });
    const cross = sv('line', {y1: top, y2: H - bottom, style: 'stroke:var(--text-3);stroke-dasharray:3 3;display:none'}, s);
    const ov = sv('rect', {x: left, y: top, width: W - left - right, height: H - top - bottom, style: 'fill:transparent'}, s);
    ov.addEventListener('mousemove', ev => {
      const r = s.getBoundingClientRect(), px = (ev.clientX - r.left) * W / r.width;
      const t = Math.pow(10, Math.log10(xmin) + (px - left) / (W - left - right) * (Math.log10(xmax) - Math.log10(xmin)));
      cross.setAttribute('x1', px); cross.setAttribute('x2', px); cross.style.display = '';
      showTip(`<b>à ${fmt(t, t < 10 ? 1 : 0)} s</b><br>` + series.map((p, i) => `<span class="sw" style="background:var(${SERIES[i]})"></span> ${p.label} : <b>${p.times.filter(v => v <= t).length}</b> prouvées`).join('<br>'), ev);
    });
    ov.addEventListener('mouseleave', () => { cross.style.display = 'none'; hideTip(); });
    const box = el('div', {});
    box.append(s, legend(series.map((p, i) => [SERIES[i], `${p.label} : ${p.times.length} prouvées sur ${p.launched} lancées`])));
    return box;
  }

  function scatter(points) {
    const W = 1100, H = 320, left = 56, right = 20, top = 14, bottom = 40;
    const s = svg(W, H);
    const xmax = Math.max(...points.map(p => p.loads)) + 2, ymin = 0.1, ymax = 1000;
    const x = v => left + (W - left - right) * v / xmax;
    const y = v => top + (H - top - bottom) * (1 - (Math.log10(Math.max(v, ymin)) - Math.log10(ymin)) / (Math.log10(ymax) - Math.log10(ymin)));
    [0.1, 1, 10, 100, 900].forEach(v => { sv('line', {x1: left, x2: W - right, y1: y(v), y2: y(v), class: 'grid'}, s); sv('text', {x: left - 8, y: y(v) + 4, 'text-anchor': 'end'}, s).textContent = v + ' s'; });
    for (let v = 0; v <= xmax; v += 10) { sv('text', {x: x(v), y: H - bottom + 16, 'text-anchor': 'middle'}, s).textContent = v; }
    sv('text', {x: W - right, y: H - 6, 'text-anchor': 'end'}, s).textContent = 'nombre de charges';
    const srcs = [...new Set(points.map(p => p.sources))].sort((a, b) => a - b);
    points.forEach(p => {
      const i = srcs.indexOf(p.sources);
      const c = sv('circle', {cx: x(p.loads), cy: y(p.time), r: p.status === 'OPTIMAL' ? 5 : 6.5,
        style: `fill:${p.status === 'OPTIMAL' ? `var(${SERIES[i]})` : 'none'};stroke:var(${SERIES[i]});stroke-width:${p.status === 'OPTIMAL' ? 1 : 2.2}`}, s);
      hover(c, () => `<b>${p.name}</b><br>${p.loads} charges, ${p.sources} source(s)<br>${p.status === 'OPTIMAL' ? 'prouvée en' : 'non prouvée à'} <b>${fmt(p.time)} s</b>`);
    });
    const box = el('div', {});
    box.append(s, legend(srcs.map((v, i) => [SERIES[i], `${v} source(s)`])), el('div', {class: 'muted', style: 'font-size:12px'}, 'Disque plein : optimum prouvé ; cercle vide : limite de 900 s atteinte.'));
    return box;
  }

  function vbars(groups, seriesDefs, opts) {
    // barres verticales groupées (par classe), une série par couleur
    const W = 1100, H = 300, left = 50, right = 20, top = 14, bottom = 46;
    const s = svg(W, H);
    const vmax = opts.max ?? Math.max(...groups.flatMap(g => seriesDefs.map(sd => g.v[sd.key] || 0))) * 1.1;
    const y = v => top + (H - top - bottom) * (1 - v / vmax);
    const step = opts.step || 10;
    for (let v = 0; v <= vmax; v += step) { sv('line', {x1: left, x2: W - right, y1: y(v), y2: y(v), class: 'grid'}, s); sv('text', {x: left - 8, y: y(v) + 4, 'text-anchor': 'end'}, s).textContent = fmt(v, 0) + (opts.unit || ''); }
    const gw = (W - left - right) / groups.length, bw = Math.min(26, (gw * 0.8) / seriesDefs.length);
    groups.forEach((g, i) => {
      const gx = left + gw * i + (gw - bw * seriesDefs.length) / 2;
      sv('text', {x: left + gw * (i + 0.5), y: H - bottom + 18, 'text-anchor': 'middle', class: 'lbl'}, s).textContent = g.label;
      seriesDefs.forEach((sd, j) => {
        const v = g.v[sd.key] || 0;
        const r = sv('rect', {x: gx + j * bw + 1, y: y(v), width: bw - 2, height: Math.max(0, y(0) - y(v)), rx: 3, style: `fill:var(${SERIES[j]})`}, s);
        hover(r, () => `<b>${g.label}</b> · ${sd.label}<br><b>${fmt(v)}${opts.unit || ''}</b>${opts.tipExtra ? opts.tipExtra(g, sd) : ''}`);
      });
    });
    const box = el('div', {});
    box.append(s, legend(seriesDefs.map((sd, j) => [SERIES[j], sd.label])));
    return box;
  }

  function dumbbell(items) {
    const rowH = 22, left = 250, top = 10, W = 1100;
    const H = top + items.length * rowH + 34;
    const vals = items.flatMap(it => [it.before, it.after].filter(v => v !== null && v !== undefined));
    const xmax = Math.max(5, Math.ceil((Math.max(0, ...vals) + 1) / 5) * 5);
    const s = svg(W, H), sc = (W - left - 30) / xmax;
    for (let v = 0; v <= xmax; v += xmax > 20 ? 5 : 1) { const x = left + v * sc; sv('line', {x1: x, x2: x, y1: top, y2: H - 28, class: 'grid'}, s); sv('text', {x, y: H - 12, 'text-anchor': 'middle'}, s).textContent = v + ' %'; }
    items.forEach((it, i) => {
      const y = top + i * rowH + rowH / 2;
      sv('text', {x: left - 10, y: y + 4, 'text-anchor': 'end', class: 'lbl', style: 'font-size:11px'}, s).textContent = it.name;
      if (it.before === null || it.before === undefined) {
        sv('text', {x: left + 4, y: y + 4}, s).textContent = `pas de solution complète avant (couverture ${fmt(100 * (it.before_cov || 0))} %)` + (it.after !== null && it.after !== undefined ? ` → écart ${fmt(it.after, 2)} %` : (it.after_cov ? ` → couverture ${fmt(100 * it.after_cov)} %` : ''));
        return;
      }
      const a = it.after ?? it.before;
      sv('line', {x1: left + it.before * sc, x2: left + a * sc, y1: y, y2: y, style: 'stroke:var(--text-3);stroke-width:2'}, s);
      const c1 = sv('circle', {cx: left + it.before * sc, cy: y, r: 5, style: 'fill:var(--st-gap)'}, s);
      const c2 = sv('circle', {cx: left + a * sc, cy: y, r: 5.5, style: `fill:var(${it.status === 'OPTIMAL' ? '--st-opt' : '--s1'})`}, s);
      const t = () => `<b>${it.name}</b><br>écart avant : ${fmt(it.before, 2)} %<br>après : <b>${it.status === 'OPTIMAL' ? 'optimum prouvé' : fmt(it.after, 2) + ' %'}</b><br>temps : ${fmt(it.time)} min`;
      hover(c1, t); hover(c2, t);
    });
    const box = el('div', {});
    box.append(s, legend([['--st-gap', 'écart certifié avant E10'], ['--s1', 'après E10 (non prouvée)'], ['--st-opt', 'après E10 : optimum prouvé']]));
    return box;
  }

  // ---------------------------------------------------------------- pages
  const pages = {};

  pages.overview = () => {
    const k = D.kpis;
    main.append(...head('A', 'Résultats détaillés'));
    main.append(el('div', {class: 'kpis'},
      kpi(k.instances, 'instances au total', `${k.usable} au niveau principal`),
      kpi(k.infeasible_total, 'prouvées infaisables', `dont ${k.infeasible_new} nouvelles (test N1b)`),
      kpi(k.optimal, 'optimums prouvés', 'sur les 190 instances principales'),
      kpi(k.feasible, 'avec une solution complète', 'acceptée par verify.py'),
      kpi(k.unsolved, 'non résolues à l\'optimum', 'cibles de l\'expérience 10')));
    const rowsT = CLASSES.map(c => { const b = k.by_class[c]; return [c, b.total, b.infeasible, b.optimal, b.feasible - b.optimal, b.total - b.infeasible - b.feasible]; });
    main.append(table({title: 'Par classe (meilleur résultat, toutes méthodes confondues)', columns: ['Classe', 'Instances', 'Infaisables', 'Optimum prouvé', 'Solution sans preuve', 'Sans solution complète'], rows: rowsT.map(r => r.map(String))}));
    const c1 = el('div', {class: 'card'});
    c1.append(el('h3', {}, 'Progrès incrémental sur les 190 instances'),
      el('p', {class: 'hint'}, 'Une barre par méthode lancée seule ; gris clair : non lancée (règle « 900 s, arrêt après 5 échecs »).'),
      stackedBars(D.charts.incremental, 190, D.cats), catLegend(D.cats));
    main.append(c1);
    const c2 = el('div', {class: 'card'});
    c2.append(el('h3', {}, 'Panel frontière (8 instances difficiles)'),
      el('p', {class: 'hint'}, `${D.charts.panel_names.join(', ')} · 300 s sauf mention.`),
      stackedBars(D.charts.panel, 8, D.cats), catLegend(D.cats.filter(c => c !== 'VIOL' && c !== 'INF')),
      el('h3', {}, 'Écart certifié des solutions complètes'), el('p', {class: 'hint'}, 'Trait : médiane.'),
      gapDots(D.charts.panel_gaps));
    main.append(c2);
  };
  function kpi(v, l, s) { return el('div', {class: 'kpi'}, el('div', {class: 'v'}, fmt(v, 0)), el('div', {class: 'l'}, l), el('div', {class: 's'}, s)); }

  pages.method = () => {
    main.append(...head('B', 'Méthodologie', C.problem));
    main.append(el('div', {class: 'card'}, el('h3', {}, 'Protocole commun'),
      el('div', {class: 'tw'}, el('table', {class: 't'}, el('tbody', {}, C.protocol.map(([a, b]) => el('tr', {}, el('td', {style: 'font-weight:600;white-space:nowrap'}, a), el('td', {html: b}))))))));
    main.append(el('div', {class: 'card'}, el('h3', {}, 'Statuts d\'un résultat'),
      el('div', {class: 'tw'}, el('table', {class: 't'}, el('tbody', {}, C.statuses.map(([c, l, d]) => el('tr', {},
        el('td', {style: 'white-space:nowrap'}, el('span', {class: 'stt'}, el('i', {style: `background:var(${CAT_VAR[c]})`}), l)), el('td', {}, d))))))));
    main.append(el('div', {class: 'card'}, el('h3', {}, 'Les expériences'),
      el('div', {class: 'tw'}, el('table', {class: 't'}, el('thead', {}, el('tr', {}, el('th', {}, 'Exp.'), el('th', {}, 'Question'))),
        el('tbody', {}, C.experiments.map(e => el('tr', {}, el('td', {style: 'white-space:nowrap;font-weight:600'}, e.title), el('td', {}, e.q))))))));
  };

  pages.algos = () => {
    main.append(...head('D', 'Pseudo-code', 'Dans l\'ordre d\'intervention. Formulations complètes : article, sections III à V, et paquet <code>nep/</code>.'));
    const g = el('div', {class: 'algos'});
    C.algorithms.forEach(a => g.append(el('div', {class: 'card'}, el('h3', {}, a.title), el('div', {class: 'muted'}, a.why), el('pre', {class: 'code'}, a.code))));
    main.append(g);
  };

  let currentExp = 'E1';
  pages.exps = () => {
    main.append(...head('E', 'Expériences E1–E10'));
    const tabs = el('div', {class: 'tabs'});
    const body = el('div', {});
    C.experiments.forEach(e => tabs.append(el('button', {class: e.id === currentExp ? 'on' : '', onclick: () => { currentExp = e.id; render('exps'); }}, e.id)));
    main.append(tabs, body);
    const e = C.experiments.find(x => x.id === currentExp);
    const card = el('div', {class: 'card'});
    card.append(el('h3', {}, e.title), el('p', {class: 'q'}, e.q), el('ul', {class: 'concl'}, e.concl.map(c => el('li', {}, c))));
    body.append(card);
    const chart = expChart(e.chart);
    if (chart) body.append(el('div', {class: 'card'}, chart));
    const tc = el('div', {class: 'card'});
    e.tables.forEach(k => tc.append(table(D.tables[k], {maxh: 560})));
    body.append(tc);
  };

  function expChart(kind) {
    const ch = D.charts;
    if (kind === 'e1') {
      const box = el('div', {});
      box.append(el('h3', {}, 'Voronoi libre : contraintes violées par instance (moyenne)'),
        vbars(ch.e1.map(r => ({label: r.cls, v: {L: r.L, P: r.P, source: r.source}})),
          [{key: 'L', label: 'longueur des départs'}, {key: 'P', label: 'puissance des départs'}, {key: 'source', label: 'capacité des sources'}], {step: 5}),
        el('h3', {}, 'Voronoi arrêté avant violation : charges couvertes'),
        boxes(ch.e1.map(r => ({label: r.cls, values: r.cov})), {min: 50, max: 100, unit: ' %', step: 10}));
      return box;
    }
    if (kind === 'e3') {
      const box = el('div', {});
      box.append(el('h3', {}, 'Instances prouvées optimales en fonction du temps (échelle log)'), profile(ch.e3_profile),
        el('h3', {}, 'Temps du PLNE compact selon la taille et le nombre de sources'), scatter(ch.e3_scatter));
      return box;
    }
    if (kind === 'e4') {
      const box = el('div', {});
      box.append(el('h3', {}, 'Bornes inférieures en % de l\'optimum (instances à optimum prouvé)'),
        boxes(ch.e4.map((g, i) => ({label: g.label, values: g.values, color: i === ch.e4.length - 1 ? '--s2' : '--s1'})), {min: 0, max: 130, unit: ' %', step: 20, ref: 100, refLabel: 'optimum'}));
      return box;
    }
    if (kind === 'e7') {
      const box = el('div', {});
      box.append(el('h3', {}, 'Couverture moyenne des charges par chaque algorithme d\'initialisation'),
        vbars(CLASSES.map(c => ({label: c, v: Object.fromEntries(ch.e7.map(a => [a.label, a.cov[c]]))})),
          ch.e7.map(a => ({key: a.label, label: a.label})), {max: 100, unit: ' %', step: 20,
            tipExtra: (g, sd) => { const a = ch.e7.find(x => x.label === sd.key); return `<br>solutions complètes : ${a.full[g.label]}`; }}));
      return box;
    }
    if (kind === 'e10') {
      if (!ch.e10 || !ch.e10.length) return el('p', {class: 'muted'}, 'L\'expérience 10 est en cours : relancer build_data.py pour voir les résultats.');
      const items = [...ch.e10].sort((a, b) => (a.cls > b.cls) - (a.cls < b.cls) || ((b.before ?? -1) - (a.before ?? -1)));
      const box = el('div', {});
      box.append(el('h3', {}, 'Écart certifié avant et après l\'attaque ciblée'), dumbbell(items));
      return box;
    }
    return null;
  }

  // ---------------------------------------------------------------- explorateur d'instances
  let mapState = null;
  pages.maps = () => {
    main.append(...head('F', 'Explorateur d\'instances', 'Deux méthodes côte à côte sur la même instance. Gris : graphe candidat ; bleu : départ valide ; rouge : départ hors limites ou charge non desservie.'));
    const names = Object.keys(D.instances);
    if (!mapState) mapState = {inst: names[0], left: null, right: null};
    const selI = el('select', {onchange: e => { mapState = {inst: e.target.value, left: null, right: null}; render('maps'); }},
      names.map(n => { const o = el('option', {value: n}, `${n} (${D.instances[n].n_loads} charges)`); if (n === mapState.inst) o.selected = true; return o; }));
    main.append(el('div', {class: 'ctrl'}, el('span', {}, 'Instance : '), selI));
    const I = D.instances[mapState.inst];
    const meths = Object.keys(I.solutions);
    const pref = ['attack', 'final', 'compact', 'compact_plus', 'decomp'];
    if (!mapState.left) mapState.left = meths.includes('voronoi_free') ? 'voronoi_free' : meths[0];
    if (!mapState.right) mapState.right = pref.find(m => meths.includes(m)) || meths[meths.length - 1];
    main.append(el('p', {class: 'muted'}, `${I.n_nodes} noeuds, ${I.n_edges} arêtes candidates, ${I.n_sources} source(s), ${I.n_loads} charges, ${I.season}.`));
    main.append(legend([['--text-1', 'source (carré)'], ['--text-2', 'consommateur'], ['--s3', 'producteur (été)'], ['--s1', 'départ valide'], ['--st-viol', 'départ invalide / charge non desservie']]));
    const grid = el('div', {class: 'maps'});
    ['left', 'right'].forEach(side => {
      const sel = el('select', {onchange: e => { mapState[side] = e.target.value; render('maps'); }},
        meths.map(m => { const o = el('option', {value: m}, I.solutions[m].label); if (m === mapState[side]) o.selected = true; return o; }));
      const cv = el('canvas', {});
      const st = el('div', {class: 'stats'});
      grid.append(el('div', {class: 'mapbox'}, sel, st, cv));
      requestAnimationFrame(() => drawMap(cv, I, I.solutions[mapState[side]], st));
    });
    main.append(grid);
  };

  function drawMap(cv, I, sol, statsEl) {
    const dpr = window.devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
    cv.width = W * dpr; cv.height = H * dpr;
    const g = cv.getContext('2d');
    g.scale(dpr, dpr);
    const xs = I.pos.map(p => p[0]), ys = I.pos.map(p => p[1]);
    const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const pad = 14, sc = Math.min((W - 2 * pad) / (x1 - x0 || 1), (H - 2 * pad) / (y1 - y0 || 1));
    const ox = (W - sc * (x1 - x0)) / 2, oy = (H - sc * (y1 - y0)) / 2;
    const P = i => [ox + (I.pos[i][0] - x0) * sc, H - (oy + (I.pos[i][1] - y0) * sc)];
    g.lineWidth = 0.7; g.strokeStyle = css('--edge');
    g.beginPath();
    I.edges.forEach(([a, b]) => { const [ax, ay] = P(a), [bx, by] = P(b); g.moveTo(ax, ay); g.lineTo(bx, by); });
    g.stroke();
    const feederOf = {};
    sol.feeders.forEach((f, fi) => {
      g.lineWidth = f.ok ? 2 : 2.6; g.strokeStyle = css(f.ok ? '--s1' : '--st-viol');
      g.beginPath();
      f.e.forEach(([a, b]) => { const [ax, ay] = P(a), [bx, by] = P(b); g.moveTo(ax, ay); g.lineTo(bx, by); feederOf[a] = feederOf[a] ?? fi; feederOf[b] = feederOf[b] ?? fi; });
      g.stroke();
    });
    const unc = new Set(sol.uncovered);
    for (let i = 0; i < I.kind.length; i++) {
      const k = I.kind[i]; if (k === 'T') continue;
      const [x, y] = P(i);
      if (k === 'S') { g.fillStyle = css('--text-1'); g.fillRect(x - 5, y - 5, 10, 10); continue; }
      g.fillStyle = css(k === 'P' ? '--s3' : '--text-2');
      g.beginPath(); g.arc(x, y, 2.8, 0, 7); g.fill();
      if (unc.has(i)) { g.strokeStyle = css('--st-viol'); g.lineWidth = 2; g.beginPath(); g.arc(x, y, 6.5, 0, 7); g.stroke(); }
    }
    const v = sol.violations || {};
    statsEl.innerHTML = `J = <b>${fmt(sol.J, 2)} km</b> · couverture <b>${fmt(100 * sol.coverage, 1)} %</b> · ${sol.n_feeders} départs · ` +
      (sol.feasible ? '<b style="color:var(--st-opt)">valide</b>' : `<b style="color:var(--st-viol)">invalide</b> (violations L ${v.L || 0}, P ${v.P || 0}, source ${v.source || 0}, n ${v.n || 0}; ${sol.uncovered.length} charges non desservies)`);
    cv.onmousemove = ev => {
      const r = cv.getBoundingClientRect(), mx = ev.clientX - r.left, my = ev.clientY - r.top;
      let best = -1, bd = 100;
      for (let i = 0; i < I.kind.length; i++) { if (I.kind[i] === 'T') continue; const [x, y] = P(i); const d = (x - mx) ** 2 + (y - my) ** 2; if (d < bd) { bd = d; best = i; } }
      if (best < 0) { hideTip(); return; }
      const k = {S: 'source', C: 'consommateur', P: 'producteur'}[I.kind[best]];
      const f = sol.feeders[feederOf[best]];
      showTip(`<b>${k}</b> n° ${best}` + (I.kind[best] !== 'S' ? `<br>demande ${fmt(I.dem[best], 1)} MW` : '') +
        (unc.has(best) ? '<br><b style="color:var(--st-viol)">non desservie</b>' : '') +
        (f && I.kind[best] !== 'S' ? `<br>départ : ${fmt(f.L, 1)} km, ${fmt(f.P, 1)} MW ${f.ok ? '(valide)' : '<b style="color:var(--st-viol)">(viole une limite)</b>'}` : ''), ev);
    };
    cv.onmouseleave = hideTip;
  }

  // ---------------------------------------------------------------- rapport (PDF compilé de l'article)
  pages.report = () => {
    const R = D.report;
    main.append(...head('C', 'Rapport'));
    if (!R) { main.append(el('p', {class: 'muted'}, 'paper/article.pdf est absent : compiler l\'article (paper/main.tex), le copier sous ce nom, puis relancer dashboard/build_data.py.')); return; }
    const box = el('div', {}, el('div', {class: 'ctl'}, el('span', {class: 'ro'}, `${R.name} · ${R.date} · ${fmt(R.kb, 0)} Ko`), el('span', {class: 'sp'}),
      el('a', {class: 'b', href: R.file, target: '_blank', rel: 'noopener'}, 'Ouvrir dans un onglet'),
      el('a', {class: 'b', href: R.file, download: R.name}, 'Télécharger')),
      el('iframe', {class: 'pdf', src: R.file + '#view=FitH', title: 'Rapport ' + R.name}));
    main.append(box);
    // Un serveur statique lancé dans dashboard/ (python -m http.server) ne voit pas paper/ : on le dit au lieu d'afficher une page 404.
    if (location.protocol.startsWith('http')) fetch(R.file, {method: 'HEAD', cache: 'no-store'}).then(r => { if (!r.ok) throw r.status; }).catch(() => {
      box.replaceWith(el('p', {class: 'note'}, `Le PDF (paper/${R.name}) n'est pas accessible par ce serveur, qui ne sert que le dossier dashboard/. `,
        'Lancer le tableau de bord avec dashboard.bat (ou python dashboard/server.py --open), ou ouvrir index.html directement comme fichier.'));
    });
  };

  // ---------------------------------------------------------------- instances difficiles
  pages.hard = () => {
    main.append(...head('G', 'Fiches de l\'expérience 10', 'Phase 2 de l\'algorithme final : 30 min par instance non résolue (diagnostic, LNS multi-échelles, racine avec coupes fortes, élimination d\'arcs, PLNE global).'));
    const F = D.fiches || [];
    if (!F.length) { main.append(el('p', {class: 'muted'}, 'L\'expérience 10 est en cours : relancer build_data.py pour voir les fiches.')); return; }
    const cnt = {OPTIMAL: 0, FEASIBLE: 0, PARTIAL: 0};
    F.forEach(f => cnt[f.status] = (cnt[f.status] || 0) + 1);
    main.append(el('div', {class: 'kpis'}, kpi(F.length, 'instances attaquées', ''), kpi(cnt.OPTIMAL || 0, 'optimum prouvé', ''),
      kpi(cnt.FEASIBLE || 0, 'solution sans preuve', ''), kpi(cnt.PARTIAL || 0, 'sans solution complète', '')));
    if (D.tables.E10) main.append(table(D.tables.E10, {maxh: 420}));
    if (D.tables.E10b) main.append(table(D.tables.E10b, {maxh: 520}));
    F.forEach(f => {
      const d = f.diag || {};
      const color = f.status === 'OPTIMAL' ? 'var(--st-opt)' : f.status === 'FEASIBLE' ? 'var(--s1)' : 'var(--st-part)';
      const res = f.status === 'OPTIMAL' ? 'optimum prouvé' : f.status === 'FEASIBLE' ? `écart ${fmt(100 * f.gap, 2)} %` : `couverture ${fmt(100 * (f.partial_coverage || 0), 1)} %`;
      const det = el('details', {class: 'fiche'});
      det.append(el('summary', {}, f.name, el('span', {class: 'stt'}, el('i', {style: `background:${color}`}), res), el('span', {class: 'muted', style: 'font-weight:400;margin-left:12px;font-size:12.5px'}, `${fmt(f.time / 60, 1)} min`)));
      det.append(el('p', {}, el('b', {}, 'Ce qui posait problème : '), d.problem || '–'));
      det.append(el('p', {class: 'muted'}, `${d.n_loads} charges, ${d.n_sources} sources (${fmt(d.loads_per_source)} par source), ${d.season}, ratio de puissance N1b ${fmt(d.n1b_ratio, 2)}, ${d.exclusive_loads} charges atteintes par une seule source.`));
      det.append(el('div', {class: 'tw'}, el('table', {class: 't'}, el('thead', {}, el('tr', {}, ['Étape', 'Fin (s)', 'J', 'Borne', 'Détail'].map(h => el('th', {}, h)))),
        el('tbody', {}, (f.steps || []).map(s => el('tr', {}, el('td', {}, s.step), el('td', {class: 'num'}, fmt(s.t, 1)),
          el('td', {class: 'num'}, s.J ? fmt(s.J, 2) : (s.coverage ? `couv. ${fmt(100 * s.coverage, 1)} %` : '')), el('td', {class: 'num'}, s.LB ? fmt(s.LB, 2) : ''), el('td', {}, s.detail || '')))))));
      det.append(el('p', {}, el('b', {}, 'Résultat : '), f.status === 'OPTIMAL' ? `optimum ${fmt(f.J, 4)} km (${f.proof})` :
        f.status === 'FEASIBLE' ? `solution ${fmt(f.J, 2)} km, borne ${fmt(f.LB, 2)}, écart certifié ${fmt(100 * f.gap, 2)} %` :
          `pas de solution complète, meilleure couverture sans violation ${fmt(100 * (f.partial_coverage || 0), 1)} %`, ` · ${fmt(f.time / 60, 1)} min`));
      main.append(det);
    });
  };

  // ---------------------------------------------------------------- navigation
  // Les pages de démonstration (demo.js, lab.js) s'enregistrent dans APP.pages avant le premier rendu ;
  // chaque page peut déclarer des fonctions de nettoyage (animations, flux du serveur) via APP.onLeave.
  const leaveHooks = [];
  let current = null, lastHash = null;
  function render(page, sub, fromHistory) {
    hideTip();
    while (leaveHooks.length) { try { leaveHooks.pop()(); } catch (e) { console.error(e); } }
    if (!pages[page]) page = 'home';
    current = page;
    main.innerHTML = '';
    document.querySelectorAll('button.nav').forEach(b => b.classList.toggle('active', b.dataset.page === page));
    pages[page](sub);
    const s = page === 'exps' ? currentExp : (window.APP.subOf ? window.APP.subOf(page) : null);
    const h = '#' + page + (s ? '/' + encodeURIComponent(s) : '');
    if (h !== location.hash) {
      if (lastHash === null || fromHistory) history.replaceState(null, '', h); else history.pushState(null, '', h);
    }
    lastHash = location.hash;
  }
  // Retour / avance du navigateur et liens collés : la page suit l'adresse.
  function fromHash() {
    const [start, sub] = (location.hash || '#home').slice(1).split('/');
    if (start === 'exps' && sub && C.experiments.some(e => e.id === sub)) currentExp = sub;
    render(pages[start] ? start : 'home', sub ? decodeURIComponent(sub) : undefined, true);
  }
  const onNav = () => { if (location.hash !== lastHash) { fromHash(); window.scrollTo(0, 0); } };
  window.addEventListener('hashchange', onNav);
  window.addEventListener('popstate', onNav);
  window.APP = {D, C, el, sv, svg, showTip, hideTip, hover, legend, catLegend, quant, table, stackedBars, kpi, fmt, css,
    pages, render, head, CAT_VAR, CLASSES, SERIES, onLeave: f => leaveHooks.push(f), current: () => current, subOf: null};
  document.querySelectorAll('button.nav').forEach(b => b.addEventListener('click', () => { render(b.dataset.page); window.scrollTo(0, 0); }));
  document.getElementById('gen').textContent = `données : ${D.generated}`;
  const themes = ['auto', 'light', 'dark'];
  let ti = 0;
  document.getElementById('theme').addEventListener('click', e => {
    ti = (ti + 1) % 3;
    if (themes[ti] === 'auto') document.documentElement.removeAttribute('data-theme'); else document.documentElement.setAttribute('data-theme', themes[ti]);
    e.target.textContent = 'thème : ' + {auto: 'auto', light: 'clair', dark: 'sombre'}[themes[ti]];
    window.dispatchEvent(new Event('themechange'));
    if (['overview', 'exps', 'maps', 'hard', 'method', 'algos'].includes(current)) render(current);
  });
  window.addEventListener('resize', () => { if (current === 'maps') render('maps'); });
  document.addEventListener('DOMContentLoaded', fromHash);
})();
