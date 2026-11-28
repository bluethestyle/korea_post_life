/* 시안 4 첫 화면(전체 요약: 5개 수직 축 섹션의 상단 수치, 중앙 상시 설명, 하단 축소 차트)과 결론 목록 창.
   모든 화면 문구는 core.js 의 COPY 표(App.t)에서 읽고, 수치는 sales.json 과 cover.json 에서 읽는다. */
(function () {
  'use strict';
  const { ui, txt } = App;
  const { esc, fmt } = ui;
  const S = App.S;
  const t = (k, v) => App.t(k, v);

  const ROW_NAME_KEY = { '가': 'briefRowGa', '나': 'briefRowNa', '다': 'briefRowDa', '라': 'briefRowRa', '마': 'briefRowMa' };
  const ROW_GO = {
    '가': { tab: 'market', grp: '' },
    '나': { tab: 'market', grp: 'rev' },
    '다': { tab: 'gate', grp: '' },
    '라': { tab: 'cover', grp: '' },
    '마': { tab: 'insight', grp: '' },
  };
  const rowName = b => (ROW_NAME_KEY[b['줄']] ? t(ROW_NAME_KEY[b['줄']]) : '');
  const lineOf = (base, k) => ((base && base['브리핑']) || []).find(x => x['줄'] === k) || null;
  const refCondText = () => `${S['기준조건']['나이']}${t('condAgeUnit')} ${txt.sexText(S['기준조건']['성별'])}, ${txt.sinceText(S['기준조건']['이력'])}`;

  function limitLine(c) {
    const L = c.limit;
    if (!L) return null;
    const who = `${c.st.age}${t('condAgeUnit')} ${txt.sexText(c.st.sex)}`;
    const kind = txt.vkind(c.baseId);
    if (!L.hit) return t('briefLimitOutTpl', { who, kind, lo: L.lo, hi: L.hi });
    const extra = `${L.hit.pend ? t('briefLimitPend') : ''}${L.table['성별같음'] ? t('briefLimitSameSex') : ''}`;
    return t('briefLimitInTpl', { who, max: fmt(L.hit.max), lo: L.hit.lo, hi: L.hit.hi, extra });
  }

  ui.registerLegend('brief', 'homeLegendTitle', () => `<dl class="legend">
      <dt><i class="cq m-only" aria-hidden="true"></i></dt><dd>${esc(t('homeLgGold'))}</dd>
      <dt><i class="cq m-ours" aria-hidden="true"></i></dt><dd>${esc(t('homeLgWorse'))}</dd>
      <dt><i class="cq m-both" aria-hidden="true"></i></dt><dd>${esc(t('homeLgNeutral'))}</dd>
      <dt>${ui.IC.open}</dt><dd>${esc(t('homeLgOutline'))}</dd>
      <dt>${ui.IC.hatch}</dt><dd>${esc(t('homeLgEmpty'))}</dd>
      <dt>${ui.IC.only}</dt><dd>${esc(t('homeLgRed'))}</dd>
      <dt>${ui.flagText(t('flagShort'))}</dt><dd>${esc(t('lgFlag'))}</dd>
    </dl>`);

  // 1. 고객군과 시장 축소 기둥 24개(이력과 나이 네 무리 x 여섯 마디, 폭 8px, 사이 4px, 최대 120px, 최소 6px)
  function marketPillarsSVG(c, maxW) {
    const m = App.mapOf(c.st.renewal);
    const hospIdx = (m['행'] || []).map((r, i) => ({ r, i })).filter(x => x.r['종류'] === '입원');
    const surgIdx = (m['행'] || []).map((r, i) => ({ r, i })).filter(x => x.r['종류'] === '수술만');
    const cols = m['열'] || [];
    const groups = [];
    [hospIdx, surgIdx].forEach(periods => {
      cols.forEach((_, ci) => {
        groups.push(periods.map(p => (m['칸'][p.i] || [])[ci] || null));
      });
    });
    const totBars = groups.reduce((a, g) => a + g.length, 0);
    const gCnt = Math.max(0, groups.length - 1);
    const iCnt = Math.max(0, totBars - groups.length);
    let pw = 8, gap = 4, gGap = 10;
    const H = 124;
    if (maxW && totBars * pw + iCnt * gap + gCnt * gGap > maxW) {
      gap = 3; gGap = 7;
      if (totBars * pw + iCnt * gap + gCnt * gGap > maxW) {
        gap = 2; gGap = 5;
        pw = Math.max(5, Math.floor((maxW - iCnt * gap - gCnt * gGap) / Math.max(1, totBars)));
      }
    }
    let x = 0, barIdx = 0;
    const rects = [];
    const ticks = [];
    groups.forEach((cells, gi) => {
      if (gi > 0) x += gGap - gap;
      cells.forEach((cell, ci) => {
        const cc = c.cellCounts(cell);
        const h = cc.total > 0 && cc.openAny > 0 ? Math.max(6, Math.round((cc.openAny / cc.total) * 120)) : 6;
        const y = H - h;
        let cls = 'pil-empty';
        let extra = '';
        if (cc.state === 'worse') cls = 'pil-fill-worse';
        else if (cc.state === 'only') {
          cls = 'pil-fill-gold';
          extra = `<line x1="${x + 1}" y1="${y + 2.5}" x2="${x + pw - 1}" y2="${y + 2.5}" stroke="var(--gold-edge)" stroke-width="1.2"/>`;
        } else if (cc.state === 'both') cls = 'pil-fill-neutral';
        else if (cc.state === 'unknown') cls = 'pil-hatch';
        const dMs = Math.min(320, barIdx * 6);
        barIdx++;
        rects.push(`<g class="hm-bar-g" style="--pd:${dMs}ms"><rect class="${cls}" x="${x + 0.5}" y="${y + 0.5}" width="${pw - 1}" height="${Math.max(5, h - 0.5)}"/>${extra}</g>`);
        if (ci === 0 || ci === cells.length - 1) {
          ticks.push(`<line x1="${x + pw / 2}" y1="${H}" x2="${x + pw / 2}" y2="${H + 8}" stroke="var(--axis)" stroke-width="1"/>`);
        }
        x += pw + gap;
      });
    });
    const W = Math.max(40, x - gap);
    return `<svg class="hm-svg" width="${W}" height="${H + 8}" viewBox="0 0 ${W} ${H + 8}" aria-hidden="true" focusable="false">${rects.join('')}${ticks.join('')}</svg>`;
  }

  // 2. 가입 관문 축소 기둥(고지 유형마다 기둥 하나, 폭 20px, 사이 10px, 유형이 늘면 높이는 두고 사이 간격부터 줄임)
  function gatePillarsSVG(c, maxW) {
    const m = App.mapOf(c.st.renewal);
    const rows = c.gateFlowRows(m, c.seg ? c.seg.cell : null);
    if (!rows.length) return '';
    const maxP = Math.max(1, ...rows.map(r => r.total));
    let pw = 20, gap = 10;
    const H = 124;
    if (rows.length > 1 && maxW && rows.length * pw + (rows.length - 1) * gap > maxW) {
      gap = Math.max(4, Math.floor((maxW - rows.length * pw) / (rows.length - 1)));
      if (rows.length * pw + (rows.length - 1) * gap > maxW) {
        pw = Math.max(12, Math.floor((maxW - (rows.length - 1) * gap) / rows.length));
      }
    }
    const W = rows.length * pw + (rows.length - 1) * gap;
    const els = [];
    rows.forEach((r, idx) => {
      const x = idx * (pw + gap);
      const outH = r.total > 0 ? Math.max(14, Math.round((r.total / maxP) * 120)) : 8;
      const fillH = r.total > 0 && r.finalPass > 0 ? Math.max(5, Math.round((r.finalPass / maxP) * 120)) : 0;
      const oy = H - outH;
      const dMs = Math.min(320, 70 + idx * 14);
      let bar = '';
      if (r.total === 0 || r.finalPass === 0) {
        bar = `<rect class="pil-empty" x="${x + 0.5}" y="${oy + 0.5}" width="${pw - 1}" height="${outH - 0.5}"/>`;
      } else {
        const fy = H - fillH;
        bar = `<rect class="pil-outline" x="${x + 0.5}" y="${oy + 0.5}" width="${pw - 1}" height="${outH - 0.5}"/><rect class="pil-fill-neutral" x="${x + 1}" y="${fy + 0.5}" width="${pw - 2}" height="${Math.max(1, fillH - 0.5)}"/>`;
      }
      els.push(`<g class="hm-bar-g" style="--pd:${dMs}ms">${bar}</g>`);
      els.push(`<line x1="${x + pw / 2}" y1="${H}" x2="${x + pw / 2}" y2="${H + 8}" stroke="var(--axis)" stroke-width="1"/>`);
    });
    return `<svg class="hm-svg" width="${W}" height="${H + 8}" viewBox="0 0 ${W} ${H + 8}" aria-hidden="true" focusable="false">${els.join('')}</svg>`;
  }

  // 3. 담보 비교 축소 기둥(치료 단계마다 판정별 상대 수를 쌓은 기둥 하나, 폭 36px, 사이 16px)
  function coverPillarsSVG(c, maxW) {
    const stages = c.coverStageStacks(c.baseId);
    const maxS = Math.max(1, ...stages.map(s => s.sum));
    let pw = 36, gap = 16;
    const H = 124;
    if (stages.length > 1 && maxW && stages.length * pw + (stages.length - 1) * gap > maxW) {
      gap = Math.max(6, Math.floor((maxW - stages.length * pw) / (stages.length - 1)));
      if (stages.length * pw + (stages.length - 1) * gap > maxW) {
        pw = Math.max(22, Math.floor((maxW - (stages.length - 1) * gap) / stages.length));
      }
    }
    const W = stages.length * pw + (stages.length - 1) * gap;
    const els = [];
    stages.forEach((s, idx) => {
      const x = idx * (pw + gap);
      const dMs = Math.min(320, 130 + idx * 16);
      const segEls = [];
      if (s.sum <= 0) {
        if (s.oursCnt > 0) {
          const cx = x + pw / 2, cy = H - 7;
          segEls.push(`<polygon class="pil-fill-gold" points="${cx},${cy - 7} ${cx + 7},${cy} ${cx},${cy + 7} ${cx - 7},${cy}"/>`);
        } else {
          segEls.push(`<rect class="pil-empty" x="${x + 0.5}" y="${H - 7.5}" width="${pw - 1}" height="7.5"/>`);
        }
      } else {
        const totH = Math.max(14, Math.round((s.sum / maxS) * 120));
        const parts = [
          { v: s.better, cls: 'pil-fill-gold', goldCap: true },
          { v: s.neutral, cls: 'pil-fill-neutral' },
          { v: s.worse, cls: 'pil-fill-worse' },
          { v: s.wait, cls: 'pil-hatch' },
          { v: s.miss, cls: 'pil-hatch-pale' },
        ].filter(p => p.v > 0);
        let curY = H;
        let remV = s.sum;
        let remH = totH;
        parts.forEach((p, pi) => {
          const h = pi === parts.length - 1 ? remH : Math.max(2, Math.round((p.v / remV) * remH));
          const y = curY - h;
          segEls.push(`<rect class="${p.cls}" x="${x + 0.5}" y="${y + 0.5}" width="${pw - 1}" height="${Math.max(1.5, h - 0.5)}"/>`);
          if (p.goldCap && h >= 5) {
            segEls.push(`<line x1="${x + 2}" y1="${y + 3}" x2="${x + pw - 2}" y2="${y + 3}" stroke="var(--gold-edge)" stroke-width="1.2"/>`);
          }
          curY = y;
          remV -= p.v;
          remH = Math.max(0, remH - h);
        });
      }
      els.push(`<g class="hm-bar-g" style="--pd:${dMs}ms">${segEls.join('')}</g>`);
      els.push(`<line x1="${x + pw / 2}" y1="${H}" x2="${x + pw / 2}" y2="${H + 8}" stroke="var(--axis)" stroke-width="1"/>`);
    });
    return `<svg class="hm-svg" width="${W}" height="${H + 8}" viewBox="0 0 ${W} ${H + 8}" aria-hidden="true" focusable="false">${els.join('')}</svg>`;
  }

  // 4. 영업 인사이트 축소 기둥(분류마다 기둥 하나, 폭 36px, 높이는 건수)
  function insightPillarsSVG(c, maxW) {
    const cats = S['분류'] || [];
    const base = c.base || S['기준별'][c.baseId];
    const pSet = new Set(c.activePeerOrgs || []);
    const cntMap = {};
    if (c.peerScope === 'all' && base && base['분류집계']) {
      Object.assign(cntMap, base['분류집계']);
    } else if (base) {
      (base['포인트'] || []).forEach(id => {
        const p = S['포인트'][id];
        if (p && (p['관련기관코드'] || []).some(o => pSet.has(o))) {
          cntMap[p['분류']] = (cntMap[p['분류']] || 0) + 1;
        }
      });
    }
    const vals = cats.map(nm => cntMap[nm] || 0);
    const maxV = Math.max(1, ...vals);
    let pw = 36, gap = 10;
    const H = 124;
    if (cats.length > 1 && maxW && cats.length * pw + (cats.length - 1) * gap > maxW) {
      gap = Math.max(5, Math.floor((maxW - cats.length * pw) / (cats.length - 1)));
      if (cats.length * pw + (cats.length - 1) * gap > maxW) {
        pw = Math.max(22, Math.floor((maxW - (cats.length - 1) * gap) / cats.length));
      }
    }
    const W = cats.length * pw + (cats.length - 1) * gap;
    const els = [];
    cats.forEach((nm, idx) => {
      const v = vals[idx];
      const x = idx * (pw + gap);
      const dMs = Math.min(320, 190 + idx * 16);
      let bar = '';
      if (v <= 0) {
        bar = `<rect class="pil-empty" x="${x + 0.5}" y="${H - 5.5}" width="${pw - 1}" height="5.5"/>`;
      } else {
        const h = Math.max(10, Math.round((v / maxV) * 120));
        const y = H - h;
        let cls = 'pil-fill-neutral';
        let extra = '';
        if (nm === '앞세울 강점') {
          cls = 'pil-fill-gold';
          extra = `<line x1="${x + 2}" y1="${y + 3}" x2="${x + pw - 2}" y2="${y + 3}" stroke="var(--gold-edge)" stroke-width="1.2"/>`;
        } else if (nm === '조건 열위 방어') {
          cls = 'pil-fill-worse';
        } else if (nm === '개정 검토 후보') {
          cls = 'pil-hatch-pale';
        }
        bar = `<rect class="${cls}" x="${x + 0.5}" y="${y + 0.5}" width="${pw - 1}" height="${h - 0.5}"/>${extra}`;
      }
      els.push(`<g class="hm-bar-g" style="--pd:${dMs}ms">${bar}</g>`);
      els.push(`<line x1="${x + pw / 2}" y1="${H}" x2="${x + pw / 2}" y2="${H + 8}" stroke="var(--axis)" stroke-width="1"/>`);
    });
    return `<svg class="hm-svg" width="${W}" height="${H + 8}" viewBox="0 0 ${W} ${H + 8}" aria-hidden="true" focusable="false">${els.join('')}</svg>`;
  }

  // 5. 3계층 프리즘 허브와 곡선 번들로 구성한 축소 시냅스 다이어그램
  function graphNodesSVG(maxW) {
    const H = 124;
    const W = Math.max(132, Math.min(216, maxW || 196));
    const sx = W / 200;
    const fx = v => (v * sx).toFixed(1);

    const x1 = 22 * sx, x2 = 100 * sx, x3 = 178 * sx;
    const l1 = [
      { x: x1, y: 40, dot: 'var(--gold-line)' },
      { x: x1, y: 86, dot: 'var(--red)' },
    ];
    const l2 = [
      { x: x2, y: 24, rx: 8.2 * sx, ry: 4.0, hh: 6.4, top: 'var(--gold)', left: 'var(--gold)', right: 'var(--gold-map)', edge: 'var(--gold-line)', hi: 'var(--gold-edge)' },
      { x: x2, y: 60, rx: 9.2 * sx, ry: 4.5, hh: 7.4, top: 'var(--fog-1)', left: 'var(--worse)', right: 'var(--neutral-pil)', edge: 'var(--ink-0)', hi: 'var(--top-line)' },
      { x: x2, y: 96, rx: 8.2 * sx, ry: 4.0, hh: 6.4, top: 'var(--red-hi)', left: 'var(--red)', right: 'var(--red-deep)', edge: 'var(--red)', hi: 'var(--top-line)' },
    ];
    const l3 = [
      { x: x3, y: 42, dot: 'var(--gold-line)' },
      { x: x3, y: 86, dot: 'var(--red)' },
    ];

    const stems = [x1, x2, x3].map((x, idx) => {
      const topY = idx === 1 ? 12 : 30;
      return `<line x1="${x.toFixed(1)}" y1="${topY}" x2="${x.toFixed(1)}" y2="${H}" stroke="var(--line-2)" stroke-width="1" stroke-dasharray="2 2"/>`
        + `<line x1="${x.toFixed(1)}" y1="${H}" x2="${x.toFixed(1)}" y2="${H + 8}" stroke="var(--axis)" stroke-width="1"/>`;
    }).join('');

    const curve = (a, b, stroke, sw, op) => {
      const dx = (b.x - a.x) * 0.48;
      const c1x = (a.x + dx).toFixed(1), c2x = (b.x - dx).toFixed(1);
      return `<path class="hm-syn-fiber" d="M${a.x.toFixed(1)} ${a.y} C${c1x} ${a.y} ${c2x} ${b.y} ${b.x.toFixed(1)} ${b.y}" fill="none" stroke="${stroke}" stroke-width="${sw}" stroke-linecap="round"${op ? ` opacity="${op}"` : ''}/>`;
    };

    const fibers = [
      // 배경 교차 번들
      curve(l1[0], l2[2], 'var(--line-2)', 0.9, 0.7),
      curve(l1[1], l2[0], 'var(--line-2)', 0.9, 0.7),
      curve(l2[0], l3[1], 'var(--line-2)', 0.9, 0.7),
      curve(l2[2], l3[0], 'var(--line-2)', 0.9, 0.7),
      // 주 경로 번들(L1 -> L2)
      curve(l1[0], l2[0], 'var(--gold-line)', 1.5, 0.92),
      curve(l1[0], l2[1], 'var(--ink-1)', 1.2, 0.74),
      curve(l1[1], l2[1], 'var(--ink-1)', 1.25, 0.8),
      curve(l1[1], l2[2], 'var(--red)', 1.45, 0.9),
      // 주 경로 번들(L2 -> L3)
      curve(l2[0], l3[0], 'var(--gold-line)', 1.5, 0.92),
      curve(l2[1], l3[0], 'var(--ink-1)', 1.2, 0.74),
      curve(l2[1], l3[1], 'var(--ink-1)', 1.25, 0.8),
      curve(l2[2], l3[1], 'var(--red)', 1.45, 0.9),
    ].join('');

    const prism = p => {
      const cx = p.x, cy = p.y, rx = p.rx, ry = p.ry, hh = p.hh;
      const topPts = `${cx.toFixed(1)},${(cy - hh - ry).toFixed(1)} ${(cx + rx).toFixed(1)},${(cy - hh).toFixed(1)} ${cx.toFixed(1)},${(cy - hh + ry).toFixed(1)} ${(cx - rx).toFixed(1)},${(cy - hh).toFixed(1)}`;
      const leftPts = `${(cx - rx).toFixed(1)},${(cy - hh).toFixed(1)} ${cx.toFixed(1)},${(cy - hh + ry).toFixed(1)} ${cx.toFixed(1)},${(cy + hh + ry).toFixed(1)} ${(cx - rx).toFixed(1)},${(cy + hh).toFixed(1)}`;
      const rightPts = `${cx.toFixed(1)},${(cy - hh + ry).toFixed(1)} ${(cx + rx).toFixed(1)},${(cy - hh).toFixed(1)} ${(cx + rx).toFixed(1)},${(cy + hh).toFixed(1)} ${cx.toFixed(1)},${(cy + hh + ry).toFixed(1)}`;
      const ridge = `M${(cx - rx).toFixed(1)} ${(cy - hh).toFixed(1)} L${cx.toFixed(1)} ${(cy - hh + ry).toFixed(1)} L${(cx + rx).toFixed(1)} ${(cy - hh).toFixed(1)} M${cx.toFixed(1)} ${(cy - hh + ry).toFixed(1)} L${cx.toFixed(1)} ${(cy + hh + ry).toFixed(1)}`;
      return `<g class="hm-syn-prism">`
        + `<polygon points="${leftPts}" fill="${p.left}" stroke="${p.edge}" stroke-width="1" stroke-linejoin="round"/>`
        + `<polygon points="${rightPts}" fill="${p.right}" stroke="${p.edge}" stroke-width="1" stroke-linejoin="round"/>`
        + `<polygon points="${topPts}" fill="${p.top}" stroke="${p.edge}" stroke-width="1.1" stroke-linejoin="round"/>`
        + `<path d="${ridge}" fill="none" stroke="${p.hi}" stroke-width="0.8" stroke-opacity="0.55"/>`
        + `</g>`;
    };

    const endNode = (n, isDiamond) => {
      const r = Math.max(5.2, 6.2 * sx);
      if (isDiamond) {
        const pts = `${n.x.toFixed(1)},${(n.y - r).toFixed(1)} ${(n.x + r).toFixed(1)},${n.y} ${n.x.toFixed(1)},${(n.y + r).toFixed(1)} ${(n.x - r).toFixed(1)},${n.y}`;
        return `<polygon points="${pts}" fill="var(--fog-1)" stroke="var(--ink-0)" stroke-width="1.2"/>`
          + `<circle cx="${n.x.toFixed(1)}" cy="${n.y}" r="2.2" fill="${n.dot}"/>`;
      }
      const s = r * 1.75;
      return `<rect x="${(n.x - s / 2).toFixed(1)}" y="${(n.y - s / 2).toFixed(1)}" width="${s.toFixed(1)}" height="${s.toFixed(1)}" fill="var(--fog-1)" stroke="var(--ink-0)" stroke-width="1.2"/>`
        + `<rect x="${(n.x - 2).toFixed(1)}" y="${(n.y - 2).toFixed(1)}" width="4" height="4" fill="${n.dot}"/>`;
    };

    const slabFloor = `<line x1="${fx(10)}" y1="${H - 4}" x2="${fx(34)}" y2="${H - 4}" stroke="var(--line-2)" stroke-width="1.5"/>`
      + `<line x1="${fx(84)}" y1="${H - 4}" x2="${fx(116)}" y2="${H - 4}" stroke="var(--ink-2)" stroke-width="1.5"/>`
      + `<line x1="${fx(166)}" y1="${H - 4}" x2="${fx(190)}" y2="${H - 4}" stroke="var(--line-2)" stroke-width="1.5"/>`;

    const hubs = l2.map(prism).join('');
    const leftNodes = l1.map(n => endNode(n, false)).join('');
    const rightNodes = l3.map(n => endNode(n, true)).join('');
    return `<svg class="hm-svg" width="${W}" height="${H + 8}" viewBox="0 0 ${W} ${H + 8}" aria-hidden="true" focusable="false"><g class="hm-bar-g" style="--pd:240ms">${stems}${slabFloor}${fibers}${hubs}${leftNodes}${rightNodes}</g></svg>`;
  }

  function groupDescHTML(id, base, c) {
    if (!base) return '';
    const fullBadge = c && c.peerScope !== 'all' ? ' ' + ui.fullScopeTag() : '';
    if (id === 'market') {
      const bGa = lineOf(base, '가'), bNa = lineOf(base, '나');
      return `<p class="hm-desc-main">${esc(bGa ? bGa['문장'] : '')}${fullBadge}</p>${bNa ? `<p class="hm-desc-sub">${esc(bNa['문장'])}</p>` : ''}`;
    }
    if (id === 'gate') {
      const bDa = lineOf(base, '다');
      return `<p class="hm-desc-main">${esc(bDa ? bDa['문장'] : '')}${fullBadge}</p>`;
    }
    if (id === 'cover') {
      const bRa = lineOf(base, '라');
      return `<p class="hm-desc-main">${esc(bRa ? bRa['문장'] : '')}${fullBadge}</p>`;
    }
    if (id === 'insight') {
      const bMa = lineOf(base, '마');
      return `<p class="hm-desc-main">${esc(bMa ? bMa['문장'] : '')}${fullBadge}</p>`;
    }
    if (id === 'graph') {
      return `<p class="hm-desc-main">${esc(t('grCenterDesc'))}</p>`;
    }
    return '';
  }

  function colBudgets() {
    const vw = window.innerWidth || 1920;
    if (vw < 1000) {
      const w = Math.max(260, vw - 36);
      return { market: w, gate: w, cover: w, insight: w, graph: w };
    }
    const pad = vw >= 1600 ? 48 : 32;
    const wrapW = Math.max(600, vw - pad * 2 - 28);
    const hPad = vw >= 1600 ? 36 : 24;
    const edgePad = vw >= 1600 ? 22 : 16;
    return {
      market: Math.floor(wrapW * (1.38 / 5.40)) - edgePad,
      gate: Math.floor(wrapW * (1.00 / 5.40)) - hPad,
      cover: Math.floor(wrapW * (1.16 / 5.40)) - hPad,
      insight: Math.floor(wrapW * (0.98 / 5.40)) - hPad,
      graph: Math.floor(wrapW * (0.88 / 5.40)) - edgePad,
    };
  }

  function renderHome(panel, c, why) {
    const base = c.base || S['기준별'][c.baseId];
    if (!base) { panel.innerHTML = ''; return; }
    const metrics = App.ringTabMetrics(c);
    const maxW = colBudgets();
    const svgByTab = {
      market: marketPillarsSVG(c, maxW.market),
      gate: gatePillarsSVG(c, maxW.gate),
      cover: coverPillarsSVG(c, maxW.cover),
      insight: insightPillarsSVG(c, maxW.insight),
      graph: graphNodesSVG(maxW.graph),
    };
    const groupsHTML = App.SCREEN_IDS.map((id, idx) => {
      const m = metrics[id];
      let bigHTML = '<span class="hm-big hm-big-empty" aria-hidden="true"></span>';
      if (!m.isGraph && m.val != null) {
        const den = m.denom != null ? `<small>/${esc(fmt(m.denom))}</small>` : '';
        bigHTML = `<span class="hm-big num"><span class="hm-val" data-count-to="${esc(m.val)}">${esc(fmt(m.val))}</span>${den}</span>`;
      }
      const extraTag = id === 'market' && m.subText
        ? `<span class="hm-sub">${esc(m.subText)}</span>`
        : (m.fullBadge ? `<span class="tag" title="${esc(t('fullScopeHint'))}">${esc(t('fullScopeBadge'))}</span>` : '');
      const descHTML = groupDescHTML(id, base, c);
      return `<button type="button" class="hm-grp" id="tab-${id}" data-rtab="${id}" data-aim="rect" tabindex="${idx === 0 ? 0 : -1}">
        ${m.flag ? ui.flag(m.flag) : ''}
        <div class="hm-head">
          ${bigHTML}
          <span class="hm-name"><span>${esc(m.name)}</span>${extraTag}</span>
        </div>
        ${descHTML ? `<div class="hm-desc">${descHTML}</div>` : ''}
        <span class="hm-stem" aria-hidden="true"><i class="hm-dia"></i></span>
        <div class="hm-pils">${svgByTab[id]}</div>
      </button>`;
    }).join('');

    panel.innerHTML = `<div class="hm-stage${why === 'tab' && App.motionOn() ? ' hm-enter' : ''}">
      <div class="hm-axis-wrap" data-main-axis="1" data-scrub-row="1" role="group" aria-label="${esc(t('tabsAria'))}">
        <div class="ax-ruler hm-ruler" aria-hidden="true"><span>100</span><span>50</span><span>0</span></div>
        ${groupsHTML}
      </div>
    </div>`;

    if (why === 'tab') App.countUp(panel);
  }

  function renderTextModal(c) {
    const base = c.base || S['기준별'][c.baseId];
    const rows = (base && base['브리핑']) || [];
    const lim = !c.isRef ? limitLine(c) : '';
    const refBanner = !c.isRef
      ? `<p class="hp-ref">${esc(t('briefOffCondTpl', { cond: App.condSegOnly(), ref: refCondText() }))}${lim ? ' ' + esc(lim) : ''}</p>`
      : '';
    const listHTML = `<div class="panel flat">
      ${refBanner}
      <ol class="hp-list">${rows.map((b, idx) => {
        const go = ROW_GO[b['줄']] || { tab: 'market', grp: '' };
        const nm = rowName(b);
        const sc = b['범위'] === '전체 고객군' ? 'all' : 'base';
        return `<li class="hp-row">
          <button type="button" class="hp-hit" data-go="${esc(go.tab)}"${go.grp ? ` data-grp="${esc(go.grp)}"` : ''} aria-label="${esc(`${nm}: ${b['문장']}`)}"></button>
          ${b['원문대조'] ? ui.flag(b['원문대조글']) : ''}
          <span class="hp-no num"><span class="z">0</span>${idx + 1}</span>
          <span class="hp-cat"><span>${esc(nm)}</span>${ui.scope(sc)}</span>
          <p class="hp-sent">${esc(b['문장'])}</p>
          <span class="hp-chev" aria-hidden="true">${ui.IC.chevR}</span>
        </li>`;
      }).join('')}</ol>
    </div>`;
    return {
      kicker: t('homePathRoot'),
      title: t('homeListHeadTpl', { n: fmt(rows.length) }),
      badges: [ui.fullScopeTag()].filter(Boolean),
      actions: ui.btn(t('actCopySum'), { sm: true, ghost: true, icon: 'copy', attrs: 'data-act="copy-summary"' }),
      html: listHTML,
    };
  }

  function homeActions() {
    return ui.btn(t('actModeText'), { sm: true, ghost: true, icon: 'table', attrs: 'id="home-text-btn" data-home-modal="1"' });
  }

  document.addEventListener('click', e => {
    const mb = e.target.closest && e.target.closest('[data-home-modal]');
    if (mb) {
      e.stopPropagation();
      App.openModal({ trigger: mb, render: renderTextModal });
    }
  });

  function copySummary(c) {
    const base = c.base || S['기준별'][c.baseId];
    if (!base) return;
    const rows = (base['브리핑'] || []).map(b => [b['줄'], rowName(b), b['범위'], b['문장'], App.label(b['갈곳'])]);
    App.copyRows(t('briefCopyCols').split(','), rows, { title: t('briefCopyTitle') });
  }

  App.on('resize', () => {
    if (App.state.tab !== 'brief') return;
    const p = document.getElementById('home-panel');
    if (p && !p.hidden) renderHome(p, App.ctx(), 'resize');
  });

  App.registerTab({ id: 'brief', renderHome, actions: homeActions, copySummary });
})();
