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
  // 보종 기준 종형은 간편심사 이력 조건을 적용하지 않으므로 기본 조건도 나이와 성별만 적는다
  const refAgeSexText = () => `${S['기준조건']['나이']}${t('condAgeUnit')} ${txt.sexText(S['기준조건']['성별'])}`;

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

  // 5. 궤도 아스트롤라베와 교집합 성좌, 실크 광섬유 번들로 구성한 축소 시냅스 다이어그램
  function graphNodesSVG(maxW) {
    const H = 124;
    const W = Math.max(132, Math.min(216, maxW || 196));
    const sx = W / 200;
    const fx = v => (v * sx).toFixed(1);

    const cx = 98 * sx, cy = 62;
    const rx1 = 44 * sx, ry1 = 36;
    const rx2 = 25 * sx, ry2 = 20;

    // 3중 곡면 궤도 아크(L1 좌측 자오선, 중앙 교집합 아스트롤라베 타원, L3 우측 계보 아크)
    const orbits = `<ellipse cx="${cx.toFixed(1)}" cy="${cy}" rx="${rx1.toFixed(1)}" ry="${ry1}" fill="none" stroke="var(--line-2)" stroke-width="0.9" stroke-dasharray="2.5 2.5"/>`
      + `<ellipse cx="${cx.toFixed(1)}" cy="${cy}" rx="${rx2.toFixed(1)}" ry="${ry2}" fill="var(--gold-soft)" fill-opacity="0.32" stroke="var(--line-2)" stroke-width="1"/>`
      + `<path d="M${fx(26)} 22 Q${fx(10)} 62 ${fx(26)} 102" fill="none" stroke="var(--line-2)" stroke-width="1"/>`
      + `<path d="M${fx(172)} 22 Q${fx(188)} 62 ${fx(172)} 102" fill="none" stroke="var(--line-2)" stroke-width="1"/>`
      + `<line x1="${fx(18)}" y1="${H}" x2="${fx(18)}" y2="${H + 8}" stroke="var(--axis)" stroke-width="1"/>`
      + `<line x1="${cx.toFixed(1)}" y1="${H}" x2="${cx.toFixed(1)}" y2="${H + 8}" stroke="var(--axis)" stroke-width="1"/>`
      + `<line x1="${fx(180)}" y1="${H}" x2="${fx(180)}" y2="${H + 8}" stroke="var(--axis)" stroke-width="1"/>`;

    const pOurs = { x: 18 * sx, y: 62 };
    const pPeerA = { x: 132 * sx, y: 26 };
    const pPeerB = { x: 132 * sx, y: 98 };

    const cOnly = { x: 58 * sx, y: 62 };
    const cShared = { x: 98 * sx, y: 58 };
    const cMiss = { x: 134 * sx, y: 62 };

    const hTop = { x: 180 * sx, y: 38 };
    const hBot = { x: 180 * sx, y: 86 };

    const silk = (a, b, bendY, stroke, sw, op) => {
      const mx = ((a.x + b.x) * 0.5).toFixed(1);
      const my = ((a.y + b.y) * 0.5 + bendY).toFixed(1);
      return `<path class="hm-syn-fiber" d="M${a.x.toFixed(1)} ${a.y.toFixed(1)} Q${mx} ${my} ${b.x.toFixed(1)} ${b.y.toFixed(1)}" fill="none" stroke="${stroke}" stroke-width="${sw}" stroke-linecap="round"${op ? ` opacity="${op}"` : ''}/>`;
    };

    const fibers = [
      silk(pOurs, cOnly, -8, 'var(--gold-line)', 1.7, 0.94),
      silk(pOurs, cShared, -12, 'var(--gold-line)', 1.4, 0.82),
      silk(pPeerA, cShared, -6, 'var(--ink-1)', 1.25, 0.76),
      silk(pPeerB, cShared, 8, 'var(--ink-1)', 1.25, 0.76),
      silk(pPeerA, cMiss, 6, 'var(--red)', 1.4, 0.88),
      silk(pPeerB, cMiss, -6, 'var(--red)', 1.4, 0.88),
      silk(cShared, hTop, -10, 'var(--ink-2)', 1.0, 0.66),
      silk(cMiss, hBot, 10, 'var(--red)', 1.15, 0.78),
      // 온톨로지 담보 관계 아치
      `<path class="hm-syn-fiber" d="M${cOnly.x.toFixed(1)} ${cOnly.y} Q${cx.toFixed(1)} 22 ${cMiss.x.toFixed(1)} ${cMiss.y}" fill="none" stroke="var(--ink-0)" stroke-width="1.1" stroke-dasharray="3 2.5" opacity="0.72"/>`,
    ].join('');

    const diamond = (x, y, r, fill, stroke, sw) =>
      `<polygon points="${x.toFixed(1)},${(y - r).toFixed(1)} ${(x + r).toFixed(1)},${y.toFixed(1)} ${x.toFixed(1)},${(y + r).toFixed(1)} ${(x - r).toFixed(1)},${y.toFixed(1)}" fill="${fill}" stroke="${stroke}" stroke-width="${sw || 1.2}"/>`;

    const jewels = [
      // 당사 종형 엠블럼
      `<circle cx="${pOurs.x.toFixed(1)}" cy="${pOurs.y}" r="6.4" fill="var(--panel-t)" stroke="var(--gold-line)" stroke-width="1.6"/>`,
      diamond(pOurs.x, pOurs.y, 3.2, 'var(--red)', 'none', 0),
      // 타사 종형 엠블럼
      `<circle cx="${pPeerA.x.toFixed(1)}" cy="${pPeerA.y}" r="4.8" fill="var(--panel-t)" stroke="var(--ink-0)" stroke-width="1.3"/>`,
      `<circle cx="${pPeerA.x.toFixed(1)}" cy="${pPeerA.y}" r="1.8" fill="var(--ink-0)"/>`,
      `<circle cx="${pPeerB.x.toFixed(1)}" cy="${pPeerB.y}" r="4.8" fill="var(--panel-t)" stroke="var(--slate-solid)" stroke-width="1.3"/>`,
      `<circle cx="${pPeerB.x.toFixed(1)}" cy="${pPeerB.y}" r="1.8" fill="var(--slate-solid)"/>`,
      // L2 교집합 성좌 주얼리 노드 3종(단독 골드 / 3사 공통 크라운 / 타사 공백 레드)
      `<circle cx="${cOnly.x.toFixed(1)}" cy="${cOnly.y}" r="6.5" fill="var(--gold-soft)" stroke="var(--gold-line)" stroke-width="1.2"/>`,
      diamond(cOnly.x, cOnly.y, 3.8, 'var(--gold)', 'var(--gold-line)', 1.0),
      `<circle cx="${cShared.x.toFixed(1)}" cy="${cShared.y}" r="7.4" fill="var(--panel-t)" stroke="var(--ink-0)" stroke-width="1.4"/>`,
      `<circle cx="${cShared.x.toFixed(1)}" cy="${cShared.y}" r="2.8" fill="var(--ink-0)"/>`,
      `<circle cx="${cMiss.x.toFixed(1)}" cy="${cMiss.y}" r="7.0" fill="var(--panel-t)" stroke="var(--red)" stroke-width="1.2" stroke-dasharray="2.5 2"/>`,
      diamond(cMiss.x, cMiss.y, 3.8, 'var(--red)', 'var(--top-line)', 0.8),
      // L3 계보 아크 허브
      diamond(hTop.x, hTop.y, 4.8, 'var(--panel-t)', 'var(--ink-0)', 1.2),
      diamond(hBot.x, hBot.y, 4.8, 'var(--panel-t)', 'var(--red)', 1.2),
    ].join('');

    return `<svg class="hm-svg" width="${W}" height="${H + 8}" viewBox="0 0 ${W} ${H + 8}" aria-hidden="true" focusable="false"><g class="hm-bar-g" style="--pd:240ms">${orbits}${fibers}${jewels}</g></svg>`;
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
    const vh = window.innerHeight || 1080;
    if (vw < 1000 || vh > vw) {
      if (vw >= 680 && vh > vw) {
        const half = Math.max(240, Math.floor((vw - 72) / 2));
        const full = Math.max(300, vw - 52);
        return { market: half, gate: half, cover: half, insight: half, graph: full };
      }
      const w = Math.max(260, vw - 36);
      return { market: w, gate: w, cover: w, insight: w, graph: w };
    }
    const pad = vw >= 1600 ? 48 : 32;
    const wrapW = Math.max(600, vw - pad * 2 - 28);
    const hPad = vw >= 1600 ? 36 : 24;
    const edgePad = vw >= 1600 ? 22 : 16;
    return {
      market: Math.floor(wrapW * (1.38 / 5.40)) - edgePad,
      gate: Math.floor(wrapW * (0.90 / 5.40)) - hPad,
      cover: Math.floor(wrapW * (1.50 / 5.40)) - hPad,
      insight: Math.floor(wrapW * (0.86 / 5.40)) - hPad,
      graph: Math.floor(wrapW * (0.76 / 5.40)) - edgePad,
    };
  }

  function renderHome(panel, c, why) {
    const base = c.base || S['기준별'][c.baseId];
    if (!base) { panel.innerHTML = ''; return; }
    const metrics = App.ringTabMetrics(c);
    const maxW = colBudgets();
    const svgByTab = {
      market: metrics.market.na ? '' : marketPillarsSVG(c, maxW.market),
      gate: metrics.gate.na ? '' : gatePillarsSVG(c, maxW.gate),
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
      const extraTag = m.na
        ? `<span class="hm-sub" title="${esc(m.naTip || '')}">${esc(m.subText)}</span>`
        : id === 'market' && m.subText
          ? `<span class="hm-sub">${esc(m.subText)}</span>`
          : (m.fullBadge ? `<span class="tag" title="${esc(t('fullScopeHint'))}">${esc(t('fullScopeBadge'))}</span>` : '');
      const descHTML = groupDescHTML(id, base, c);
      return `<button type="button" class="hm-grp" id="tab-${id}" data-rtab="${id}" data-aim="rect" tabindex="${idx === 0 ? 0 : -1}">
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
      ? `<p class="hp-ref">${esc(t('briefOffCondTpl', { cond: App.condSegOnly(), ref: c.line ? refAgeSexText() : refCondText() }))}${lim ? ' ' + esc(lim) : ''}</p>`
      : '';
    const listHTML = `<div class="panel flat">
      ${refBanner}
      <ol class="hp-list">${rows.map((b, idx) => {
        const go = ROW_GO[b['줄']] || { tab: 'market', grp: '' };
        const nm = rowName(b);
        const sc = b['범위'] === '전체 고객군' ? 'all' : 'base';
        return `<li class="hp-row">
          <button type="button" class="hp-hit" data-go="${esc(go.tab)}"${go.grp ? ` data-grp="${esc(go.grp)}"` : ''} aria-label="${esc(`${nm}: ${b['문장']}`)}"></button>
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
