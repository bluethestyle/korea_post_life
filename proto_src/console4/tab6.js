/* 탭 6 관계 그래프(tab6.js):
   - proto_src/graph/graph.json(#graph-data)을 쉬는 시간이나 처음 열 때 읽고, 수는 summary, 엣지 속성, 집합의 크기에서만 읽는다.
   - 보기 방식 셋: 담보별 연결(보유 조합 그룹 네트워크), 종형 구성(동심 타원 방사형), 시장 동향(회사별 격자). 요청 38.
*/
(function () {
  const { ui, txt, t } = App;
  const { esc, fmt } = ui;

  // 노드와 엣지 종류는 번호가 아니라 graph.json 의 자료 이름으로 찾는다(ensureGraph 에서 채움)
  let NK = {};
  let EK = {};

  let G = null;
  let lastLeftEl = null;
  let lastCenterEl = null;
  let lastScopeSig = '';
  let edgeDrawRaf = 0;

  const state = {
    preset: 'cover',     // 'cover' | 'variant' | 'news'
    varIdx: null,        // 종형 구성 보기의 종형 노드 번호
    vf: { renew: null, main: false, dom: null, rev: false }, // 종형 구성 필터(6절 9, 10번)
    nf: 'week',          // 시장 동향 필터: 'week' 이번 주차 통과 | 'allweek' 전체 주차 통과 | 'all' 전체
    selNode: null,       // node index
    selEdge: null,       // edge key ('e:12' | 'vb:v:d' | 'vs:v:s')
    selCat: null,        // 시장 동향에서 선택한 동향 분류 키('MKC:' + cat)
    focusNode: null,     // roving tabindex node index
    selStd: null,        // 담보별 연결에서 선택한 표준담보 노드 번호
    selGroup: null,      // 담보별 연결에서 선택한 그룹 키
    expSlot: null,       // 요약 노드로 접은 타사 종형 가운데 펼친 슬롯(4.3의 6번)
    filter: null,        // 'f:<판정 필터>' | 'cls:<보유 구분>' | 'dom:<보장 대분류>'
    query: '',
  };

  let undoStack = [];
  let trail = [];
  let renderedEdges = new Map(); // edgeKey -> descriptor
  let hoveredEdgeEl = null;

  function ensureGraph() {
    if (G) return G;
    const scriptEl = document.getElementById('graph-data');
    let raw = { snapshot_at: '', kinds: [], ekinds: [], nodes: [], edges: [], keys: [] };
    if (scriptEl && scriptEl.textContent.trim()) {
      try { raw = JSON.parse(scriptEl.textContent); } catch (e) { console.error(e); }
    }
    App.addLabels(raw['표시명']);
    // 종류는 번호가 아니라 자료 이름(kinds, ekinds)으로 찾고, 화면 이름은 kindLabels, ekindLabels 에서 읽는다
    const kinds = raw.kinds || [];
    const ekinds = raw.ekinds || [];
    const kindLabels = raw.kindLabels && raw.kindLabels.length === kinds.length ? raw.kindLabels : kinds;
    const ekindLabels = raw.ekindLabels && raw.ekindLabels.length === ekinds.length ? raw.ekindLabels : ekinds;
    NK = Object.fromEntries(kinds.map((nm, i) => [nm, i]));
    EK = Object.fromEntries(ekinds.map((nm, i) => [nm, i]));
    const keys = raw.keys || [];
    const dec = obj => {
      const out = {};
      if (!obj) return out;
      for (const [k, v] of Object.entries(obj)) out[keys[+k] || k] = v;
      return out;
    };
    const N = (raw.nodes || []).map((a, i) => ({
      i,
      id: a[0],
      k: a[1],
      l: a[2],
      o: a[3] || null,
      p: dec(a[4]),
    }));
    // edges(판매~발표)와 edges2(보유, 결합제약, 개정 따위)를 함께 색인한다
    const E = (raw.edges || []).concat(raw.edges2 || []).map((a, i) => ({
      i,
      s: a[0],
      t: a[1],
      k: a[2],
      p: dec(a[3]),
    }));

    const kOrg = NK['회사'], kVar = NK['종형'], kRider = NK['특약'], kBen = NK['급부'], kStd = NK['표준담보'], kDom = NK['보장 대분류'];
    const eInc = EK['포함'], eMap = EK['매핑'], eCls = EK['분류'], eRel = EK['담보 관계'], eHeld = EK['보유'];

    const byId = new Map();
    const orgNames = {};
    N.forEach(n => {
      byId.set(n.id, n.i);
      if (n.k === kOrg && n.o) orgNames[n.o] = n.l;
    });

    const adj = N.map(() => []);
    const varRiders = new Map();
    const riderVars = new Map();
    const riderBens = new Map();
    const benRiders = new Map();
    const benStds = new Map();
    const stdBens = new Map();
    const stdDom = new Map();
    const domStds = new Map();
    const stdRels = new Map();
    const heldBy = new Map();   // 종형 노드 번호 -> Map(표준담보 노드 번호 -> 보유 엣지)
    const heldOf = new Map();   // 표준담보 노드 번호 -> [보유 종형 노드 번호]

    const pushArr = (map, k, v) => {
      let arr = map.get(k);
      if (!arr) { arr = []; map.set(k, arr); }
      arr.push(v);
    };

    E.forEach(e => {
      const ns = N[e.s], nt = N[e.t];
      if (!ns || !nt) return;
      adj[e.s].push({ e: e.i, j: e.t, ek: e.k, isOut: true });
      adj[e.t].push({ e: e.i, j: e.s, ek: e.k, isOut: false });
      if (e.k === eInc && ns.k === kVar && nt.k === kRider) {
        pushArr(varRiders, e.s, e.t);
        pushArr(riderVars, e.t, e.s);
      } else if (e.k === eInc && ns.k === kRider && nt.k === kBen) {
        pushArr(riderBens, e.s, e.t);
        pushArr(benRiders, e.t, e.s);
      } else if (e.k === eMap && ns.k === kBen && nt.k === kStd) {
        pushArr(benStds, e.s, { std: e.t, e: e.i });
        pushArr(stdBens, e.t, { ben: e.s, e: e.i });
      } else if (e.k === eCls && ns.k === kStd && nt.k === kDom) {
        stdDom.set(e.s, { dom: e.t, e: e.i });
        pushArr(domStds, e.t, e.s);
      } else if (e.k === eRel && ns.k === kStd && nt.k === kStd) {
        pushArr(stdRels, e.s, { other: e.t, e: e.i, dir: 'out' });
        pushArr(stdRels, e.t, { other: e.s, e: e.i, dir: 'in' });
      } else if (e.k === eHeld && ns.k === kVar && nt.k === kStd) {
        let m = heldBy.get(e.s);
        if (!m) { m = new Map(); heldBy.set(e.s, m); }
        m.set(e.t, e);
        pushArr(heldOf, e.t, e.s);
      }
    });

    G = {
      snapshotAt: raw.snapshot_at || '',
      summary: raw.summary || null,
      kinds,
      ekinds,
      kindLabels,
      ekindLabels,
      N,
      E,
      nBaseEdges: (raw.edges || []).length,
      byId,
      orgNames,
      adj,
      varRiders,
      riderVars,
      riderBens,
      benRiders,
      benStds,
      stdBens,
      stdDom,
      domStds,
      stdRels,
      heldBy,
      heldOf,
    };
    return G;
  }

  // 앞 화면이 쉬는 동안 그래프 색인을 미리 만들어 탭 전환 때 긴 작업이 생기지 않게 한다(1-10)
  setTimeout(() => {
    const warm = () => {
      if (!G && document.getElementById('graph-data')) {
        try { ensureGraph(); } catch (e) { /* */ }
      }
    };
    if (typeof requestIdleCallback === 'function') requestIdleCallback(warm, { timeout: 1500 });
    else setTimeout(warm, 120);
  }, 320);

  // 회사 이름: 그래프의 회사 노드 이름을 먼저 쓰고, 없거나 기관코드와 같으면 txt.orgShort(2절)
  function orgLabel(code) {
    if (!code) return '';
    const nm = G && G.orgNames && G.orgNames[code];
    if (nm && nm !== code) return nm;
    return txt.orgShort(code) || code;
  }

  // ---------- 담보별 연결의 자료 계층: 보유 조합 그룹(3.4), 표시(5.3), 판정 필터(5.4) ----------
  // 관계 그래프 안의 보장 대분류 차례. 자료에 없는 대분류가 생기면 끝에 붙인다(3.11)
  const DOM_ORDER = ['암보장', '뇌혈관보장', '뇌심장보장', '심장보장', '공통보장'];
  // 담보 관계 엣지는 지금 자료에서 도착 노드가 넓은 담보다. 자료의 방향이 바뀌면 이 값 하나만 바꾼다
  const REL_TARGET_IS_WIDE = true;
  const CAUSE_REL = '관계 담보로 덮음';
  const MARKS = ['sole', 'peer-rel', 'ours-wide', 'ours-part', 'wait'];
  // 판정 필터 다섯: 이름은 까닭 키의 표시명(App.label)으로 읽는다(5.4). 왼쪽 패널에서는 두 묶음으로 나눈다(3차 개선):
  // cmp 는 양쪽이 함께 보유한 담보의 급부 조건 비교 결과, st 는 보유 차이(관련 담보로 보장)와 검수 상태(검수 대기)
  const FILTERS = [
    { id: 'win', cause: '나음', grp: 'cmp' },
    { id: 'lose', cause: '못함', grp: 'cmp' },
    { id: 'diff', cause: '단정 주의', grp: 'cmp' },
    { id: 'rel', cause: CAUSE_REL, grp: 'st' },
    { id: 'wait', cause: '검토 대기', grp: 'st' },
  ];

  function domOrder(g) {
    if (g.domOrder) return g.domOrder;
    const out = DOM_ORDER.slice();
    g.N.forEach(n => { if (n.k === NK['보장 대분류'] && !out.includes(n.l)) out.push(n.l); });
    g.domOrder = out;
    return out;
  }

  function domOf(g, si) {
    const dm = g.stdDom.get(si);
    if (dm && g.N[dm.dom]) return g.N[dm.dom].l;
    return String((g.N[si] && g.N[si].p['보장대분류']) || '');
  }

  // 화면에 놓을 종형: 기준 종형과 비교 범위로 거른 비교 대상 종형(c.peerIds, 기관코드 순)
  function sceneTypes(g, c) {
    const out = [];
    const bi = g.byId.get(c.baseId);
    if (bi != null) out.push(bi);
    (c.peerIds || []).forEach(id => {
      const ni = g.byId.get(id);
      if (ni != null && !out.includes(ni)) out.push(ni);
    });
    return out;
  }

  // 타사 4개사 이상의 보유 타사 수 구간(8.1). n 타사 수, k 보유 타사 수, h = n/2 올림
  function binOf(ours, k, n) {
    const h = Math.ceil(n / 2);
    if (ours) return k === 0 ? 'only' : k === n ? 'all' : k >= h ? 'many' : 'few';
    return k === n ? 'p-all' : k >= h ? 'p-many' : k >= 2 ? 'p-few' : 'p-one';
  }
  const BIN_ORDER = ['only', 'few', 'many', 'all', 'p-all', 'p-many', 'p-few', 'p-one'];

  // 보유 엣지로 정한 (기준 종형, 비교 범위)의 담보와 보유 조합 그룹
  const sceneCache = new Map();
  function sceneOf(g, c) {
    const types = sceneTypes(g, c);
    const sig = types.join(',');
    if (sceneCache.has(sig)) return sceneCache.get(sig);
    const codes = types.map(vi => g.N[vi].o || '');
    const nPeer = Math.max(0, types.length - 1);
    const slotsOf = new Map();
    types.forEach((vi, slot) => {
      const m = g.heldBy.get(vi);
      if (!m) return;
      for (const si of m.keys()) {
        let a = slotsOf.get(si);
        if (!a) { a = []; slotsOf.set(si, a); }
        a.push(slot);
      }
    });
    const stds = Array.from(slotsOf.keys()).sort((a, b) => a - b);
    const info = new Map();
    const groupMap = new Map();
    stds.forEach(si => {
      const slots = slotsOf.get(si).slice().sort((a, b) => a - b);
      const ours = slots[0] === 0;
      const kp = slots.length - (ours ? 1 : 0);
      const cls = ours && kp === 0 ? 'only' : ours ? 'shared' : 'peer';
      const bin = nPeer > 3 ? binOf(ours, kp, nPeer) : null;
      const key = bin ? 'bin:' + bin : slots.map(s => codes[s]).join(',');
      let bens = 0;
      const per = slots.map(s => {
        const e = g.heldBy.get(types[s]).get(si);
        const p = e ? e.p : {};
        bens += +(p['급부수'] || 0);
        return { slot: s, vi: types[s], code: codes[s], e };
      });
      const it = { si, slots, ours, kp, cls, key, bin, bens, per, dom: domOf(g, si) };
      info.set(si, it);
      let grp = groupMap.get(key);
      if (!grp) {
        grp = { key, cls, bin, slots: bin ? null : slots, members: [] };
        groupMap.set(key, grp);
      }
      grp.members.push(si);
    });
    const groups = Array.from(groupMap.values()).sort((a, b) => {
      if (a.bin || b.bin) return BIN_ORDER.indexOf(a.bin) - BIN_ORDER.indexOf(b.bin);
      return a.key < b.key ? -1 : a.key > b.key ? 1 : 0;
    });
    const sc = { sig, types, codes, nPeer, stds, info, groups, groupMap };
    sceneCache.set(sig, sc);
    return sc;
  }

  // 담보 비교 탭과 같은 판정 자료(App.cover)에서 한 담보의 판정과 관련 담보 근거를 읽는다(5.2)
  const coverRowCache = new Map();
  function coverRow(baseId, sid) {
    let m = coverRowCache.get(baseId);
    if (!m) {
      m = new Map();
      const B = App.cover && App.cover.rawB(baseId);
      ((B && B.rows) || []).forEach(r => m.set(r[0], r));
      coverRowCache.set(baseId, m);
    }
    return m.get(sid) || null;
  }

  function coverOf(c, sid) {
    const cv = App.cover;
    if (!cv || !cv.hasRow(c.baseId, sid)) return null;
    const pv = cv.peerVerdicts(c.baseId, sid, c) || [];
    const row = coverRow(c.baseId, sid);
    const ours = row && row[1] && row[1][0];
    const oursRel = ours && typeof ours === 'object' && !(ours.i && ours.i.length) && ours.c ? ours.c : null;
    const cols = cv.peerCols(c.baseId) || [];
    const peerRel = peerId => {
      const k = cols.indexOf(peerId);
      const cell = k > 0 && row && row[1] ? row[1][k] : null;
      return cell && cell.c ? cell.c : null;
    };
    return { pv, row, oursRel, peerRel };
  }

  // 표시(data-gr-mark): sole, peer-rel, ours-wide, ours-part, wait(5.3)
  function marksOf(g, c, sc, si) {
    const it = sc.info.get(si);
    if (!it) return [];
    const cov = coverOf(c, g.N[si].id);
    if (!cov) return [];
    const out = [];
    if (it.cls === 'only') {
      out.push(cov.pv.some(x => x.v && x.v.cause === CAUSE_REL) ? 'peer-rel' : 'sole');
    } else if (it.cls === 'peer' && cov.oursRel) {
      if (cov.oursRel[0] === '넓은 담보') out.push('ours-wide');
      else if (cov.oursRel[0] === '부분 담보') out.push('ours-part');
    }
    if (it.per.some(x => x.e && ((+x.e.p['매핑검수대기급부수'] || 0) > 0 || (+x.e.p['추출검수대기급부수'] || 0) > 0))) out.push('wait');
    return out;
  }

  // 판정 필터: 비교 범위의 타사 가운데 1개사라도 해당하면 그 담보를 강조한다(5.4)
  function filterHit(fid, cov, marks) {
    if (fid === 'wait' && marks.includes('wait')) return true;
    if (!cov) return false;
    if (fid === 'rel' && cov.oursRel) return true;
    const table = (App.cover && App.cover.rawMeta().table) || {};
    return cov.pv.some(({ v }) => {
      if (!v) return false;
      if (fid === 'win') return v.cause === '나음';
      if (fid === 'lose') return v.cause === '못함';
      // 관계 담보로 덮음(한쪽만 보유, 다른 쪽은 관련 담보로 보장)도 칩은 diff 이지만 양쪽 보유 담보의 비교가 아니므로 rel 로만 센다
      if (fid === 'diff') return v.cause !== CAUSE_REL && !!(table[v.cause] && table[v.cause]['칩'] === 'diff');
      if (fid === 'wait') return v.cause === '검토 대기';
      if (fid === 'rel') return v.cause === CAUSE_REL;
      return false;
    });
  }

  // 한 장면의 담보마다 판정, 표시, 필터 결과를 한 번에 계산한다
  const judgeCache = new Map();
  function judgeOf(g, c, sc) {
    const sig = `${c.baseId}|${sc.sig}`;
    if (judgeCache.has(sig)) return judgeCache.get(sig);
    const per = new Map();
    const counts = Object.fromEntries(FILTERS.map(f => [f.id, 0]));
    sc.stds.forEach(si => {
      const cov = coverOf(c, g.N[si].id);
      const marks = marksOf(g, c, sc, si);
      const hits = new Set(FILTERS.filter(f => filterHit(f.id, cov, marks)).map(f => f.id));
      hits.forEach(id => { counts[id] += 1; });
      per.set(si, { cov, marks, hits });
    });
    const out = { per, counts };
    judgeCache.set(sig, out);
    return out;
  }

  function scopeSig(c) {
    return `${c.baseId}|${c.peerScope}|${(c.activePeerOrgs || []).join(',')}`;
  }

  function cloneStateSnap() {
    return JSON.stringify({
      preset: state.preset,
      varIdx: state.varIdx,
      vf: state.vf,
      nf: state.nf,
      selNode: state.selNode,
      selEdge: state.selEdge,
      selCat: state.selCat,
      focusNode: state.focusNode,
      selStd: state.selStd,
      selGroup: state.selGroup,
      expSlot: state.expSlot,
      filter: state.filter,
    });
  }


  function restoreStateSnap(rawStr) {
    const o = JSON.parse(rawStr);
    state.preset = o.preset;
    state.varIdx = o.varIdx ?? null;
    state.vf = Object.assign({ renew: null, main: false, dom: null, rev: false }, o.vf || {});
    state.nf = o.nf || 'week';
    state.selNode = o.selNode;
    state.selEdge = o.selEdge;
    state.selCat = o.selCat ?? null;
    state.focusNode = o.focusNode ?? null;
    state.selStd = o.selStd ?? null;
    state.selGroup = o.selGroup ?? null;
    state.expSlot = o.expSlot ?? null;
    state.filter = o.filter ?? null;
  }


  function pushUndo() {
    const s = cloneStateSnap();
    if (undoStack.length && undoStack[undoStack.length - 1] === s) return;
    undoStack.push(s);
    if (undoStack.length > 40) undoStack.shift();
    // 담보나 그룹 선택은 왼쪽 영역을 다시 그리지 않으므로 실행 취소 버튼 상태를 여기서 맞춘다
    syncLeftActive();
  }

  // sel: 담보나 그룹 선택 항목. 선택은 바로 앞의 선택 항목을 바꾸고, 선택을 풀면 빠진다(탐색 경로가 지금 상태를 보이게)
  function recordTrail(label, sel) {
    const snap = cloneStateSnap();
    const last = trail[trail.length - 1];
    if (last && (last.label === label || (sel && last.sel))) {
      last.label = label;
      last.snap = snap;
      last.sel = !!sel;
      return;
    }
    trail.push({ label, snap, sel: !!sel });
    if (trail.length > 10) trail.shift();
  }

  // 담보별 연결로 돌아오면 탐색 경로를 보기 이름과 지금 선택으로 맞춘다
  function syncCoverTrail() {
    let i = trail.length - 1;
    while (i > 0 && !(trail[i].label === t('grPresetCover') && !trail[i].sel)) i--;
    trail = trail.slice(0, i + 1);
    if (!trail.length) trail.push({ label: t('grPresetCover'), snap: cloneStateSnap(), sel: false });
    const g = ensureGraph();
    if (state.selStd != null) recordTrail(g.N[state.selStd].l, true);
    else if (state.selGroup && net.lay && net.lay.sc.groupMap.has(state.selGroup)) recordTrail(groupLines(net.lay.sc, net.lay.sc.groupMap.get(state.selGroup))[0], true);
  }

  function dropSelTrail() {
    while (trail.length > 1 && trail[trail.length - 1].sel) trail.pop();
  }


  function initPresetState(presetName, c, keepHistory, varIdx) {
    const g = ensureGraph();
    if (!keepHistory) {
      undoStack = [];
      trail = [];
    }
    state.preset = presetName;
    state.selNode = null;
    state.selEdge = null;
    state.selCat = null;
    state.focusNode = null;
    state.selStd = null;
    state.selGroup = null;
    if (presetName === 'variant') {
      // 보기 방식에서 고르면 기준 종형으로 시작한다(6절). 탐색 경로는 "종형 구성 > 종형명"(4.11)
      const vi = varIdx ?? g.byId.get(c.baseId) ?? (g.N.find(n => n.k === NK['종형'] && n.o === 'EPOST') || {}).i;
      if (state.varIdx !== vi) state.vf = { renew: null, main: false, dom: null, rev: false };
      // 종형 구성에서 다른 종형으로 넘어가면 경로의 종형명만 바꾼다
      if (keepHistory && trail.length >= 2 && trail[trail.length - 2].label === t('grPresetVariant') && !trail[trail.length - 1].sel) trail.pop();
      state.varIdx = vi ?? null;
      recordTrail(t('grPresetVariant'));
      if (vi != null) recordTrail(fullVarName(g, vi));
      return;
    }
    if (presetName === 'news') {
      state.nf = 'week';
      recordTrail(t('grPresetNews'));
      return;
    }
    // 기본 보기 방식: 담보별 연결(보유 조합 그룹 네트워크, 3절)
    state.preset = 'cover';
    recordTrail(t('grPresetCover'));
  }













  function renderLeftZone(leftEl) {
    if (!leftEl) return;
    const presets = [
      { id: 'cover', nm: t('grPresetCover'), sub: t('grPresetCoverSub') },
      { id: 'variant', nm: t('grPresetVariant'), sub: t('grPresetVariantSub') },
      { id: 'news', nm: t('grPresetNews'), sub: t('grPresetNewsSub') },
    ];
    leftEl.innerHTML = `<div class="gr-left-wrap">
      <div>
        <span class="gr-sec-k">${esc(t('grLeftHead'))}</span>
        <div class="gr-presets" role="listbox" aria-label="${esc(t('grPresetsAria'))}">
          ${presets.map(p => `<button type="button" class="gr-preset${state.preset === p.id ? ' is-on' : ''}" role="option" aria-selected="${state.preset === p.id}" data-gr-preset="${p.id}" data-aim="rect" data-tip-title="${esc(p.nm)}" data-tip-sub="${esc(p.sub)}">
            <span class="gp-t">${esc(p.nm)}</span>
            <span class="gp-s">${esc(p.sub)}</span>
          </button>`).join('')}
        </div>
      </div>
      <div class="gr-tools">
        <div class="gr-search-box">
          <label class="gr-sec-k" for="gr-search">${esc(t('grSearchLabel'))}</label>
          <input id="gr-search" class="gr-search-in" type="search" autocomplete="off" placeholder="${esc(t('grSearchPh'))}" value="${esc(state.query)}">
          <div id="gr-sugg" class="gr-sugg" hidden></div>
        </div>
        <div class="gr-ctrl-row" role="group" aria-label="${esc(t('grNavAria'))}">
          <button type="button" class="btn sm ghost" id="gr-btn-undo" data-gr-act="undo"${undoStack.length ? '' : ' disabled'}>${esc(t('grUndoBtn'))}</button>
          <button type="button" class="btn sm ghost" id="gr-btn-reset" data-gr-act="reset">${esc(t('grResetBtn'))}</button>
        </div>
      </div>
      ${state.preset === 'cover' ? netLeftHTML(ensureGraph(), App.ctx()) : state.preset === 'variant' ? vtLeftHTML(ensureGraph()) : mkLeftHTML(ensureGraph(), App.ctx())}
      <div class="gr-left-more" aria-hidden="true" hidden>${esc(t('grLeftMore'))}</div>
    </div>`;
    syncLeftMore();
  }

  // ---------- 왼쪽 범례: 접기와 펼치기, 지금 그려진 기호와 선만 보이기(2차 개선) ----------
  let legOpen = true;
  function legendBlockHTML(body) {
    return `<div class="gr-legend${legOpen ? '' : ' is-closed'}" id="gr-legend">
      <button type="button" class="gr-lg-tg" data-gr-legtg="1" aria-expanded="${legOpen}" aria-controls="gr-legend-body" title="${esc(t('grLgTgTip'))}"><span class="gr-lg-ic" aria-hidden="true">${App.legendIcon || ''}</span><span class="gr-sec-k">${esc(t('grLegendHead'))}</span><span class="gr-lg-tg-s">${esc(t(legOpen ? 'grLegendHide' : 'grLegendShow'))}</span><svg class="gr-lg-chev" width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="M1.5 3.5L5 7l3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.5"/></svg></button>
      <div class="gr-lg-body" id="gr-legend-body"${legOpen ? '' : ' hidden'}>${body}</div>
    </div>`;
  }
  // 지금 보기와 선택 상태에서 화면에 그리는 기호와 선의 목록. 범례는 이 목록에 든 것만 보인다.
  // 담보별 연결은 상태(배치, 비교 결과, 선택, 펼침)에서 계산하고, netSVG 와 hotEdgesHTML, expEdgesHTML 이 그리는 규칙과 같아야 한다.
  // 종형 구성은 그려진 SVG 에서 찾는다. 담보 원의 표시 기호를 그리는 규칙을 바꾸면 여기의 marks 도 같이 고친다.
  function legendDrawn(g, c) {
    if (state.preset === 'cover') {
      const lay = net.lay && net.lay.sc === sceneOf(g, c) ? net.lay : null;
      const sc = lay ? lay.sc : sceneOf(g, c);
      const jd = lay ? lay.jd : judgeOf(g, c, sc);
      const doms = domOrder(g);
      const dIdx = si => { const i = doms.indexOf(sc.info.get(si).dom); return i < 0 ? 4 : Math.min(i, 4); };
      // 요청 43 5번: 실제로 그려지는 규칙(tab6.css 의 .gr-mk, .is-keep, .is-on)과 같게 계산한다. 호버는 일시적이라 넣지 않는다.
      // 선택 강조(.is-keep)가 있으면 그 노드(그룹 선택은 그룹의 담보, 담보 선택은 focusSets 의 노드)의 표시 기호만,
      // 선택이 없으면 필터 대상(.is-on, 선택이 없을 때만 is-flt)의 표시 기호만 보인다. 검수 대기(점선 테두리)는 늘 그려진다.
      const si = state.selStd != null && sc.info.has(state.selStd) ? state.selStd : null;
      const gk = state.selGroup && sc.groupMap.has(state.selGroup) ? state.selGroup : null;
      const fs = lay && (si != null || gk) ? focusSets(g, lay, si != null ? { t: 'std', si } : { t: 'group', key: gk }) : null;
      const fset = lay && !fs && state.filter ? filterSet(g, lay) : null;
      const shown = fs ? fs.nodes : fset;
      const anyMark = !!state.filter || si != null || !!gk;
      const marks = new Set();
      sc.stds.forEach(s => jd.per.get(s).marks.forEach(m => { if (m === 'wait' || (lay ? shown && shown.has(s) : anyMark)) marks.add(m); }));
      const edges = new Set();
      const ex = lay && si != null && net.ex && net.ex.si === si ? net.ex : null;
      // 번들 엣지는 담보를 펼치면(is-exp) 보이지 않는다(tab6.css 의 요청 43 5번)
      if ((!lay || lay.bundles.length) && !ex) edges.add('bundle');
      if (lay && si != null) {
        if (!ex) edges.add('held');
        netRelEdges(g, sc, si).map(x => x.e).concat(evidenceEdges(g, lay, si)).forEach(e => edges.add(e.p['관계'] === '통합' ? 'rel-uni' : 'rel-inc'));
        // 펼친 담보의 선은 종류와 관계없이 모두 빨강 선택 강조선(.gr-e-sum)으로 그려진다
        if (ex && ex.edges.length) edges.add('sel');
      } else if (lay && gk) {
        // 그룹 선택: 그 그룹과 회사 앵커를 잇는 번들 엣지를 빨강으로(.is-ssel)
        if (lay.bundles.some(b => b.key === gk)) edges.add('sel');
      } else if (state.selNode != null && g.N[state.selNode] && g.N[state.selNode].k === NK['종형']) edges.add('held');
      // 노드: 회사 종형(이중 원)은 늘, 회사별 요약 노드는 담보를 선택해 펼쳤을 때
      const nodes = new Set(['anchor']);
      if (ex && ex.nodes.length) nodes.add('sum');
      // 번호 상자와 지시선은 번호 방식으로 그렸을 때만, 필터 대상의 굵은 테두리는 필터가 선택 없이 켜져 있을 때만
      const cs = net.callShown;
      const call = !!(cs && cs.mode === 'num' && cs.items && cs.items.length);
      const fltOn = !!(fset && fset.size);
      return { cls: new Set(sc.groups.map(grp => grp.cls)), dom: new Set(sc.stds.map(dIdx)), marks, ring: sc.nPeer > 3, edges, nodes, call, fltOn };
    }
    if (state.preset === 'news') {
      const lay = alt.lay && alt.lay.kind === 'mk' ? alt.lay : null;
      const out = { cmp: false, other: false, cat: false, passed: false, below: false, pub: false, catEdge: false };
      if (!lay) return Object.assign(out, { cmp: true, other: true, cat: true, passed: true, below: true, pub: true, catEdge: true });
      lay.nodes.forEach(nd => {
        if (nd.kind === 'o') out[nd.cmp ? 'cmp' : 'other'] = true;
        else if (nd.kind === 'c') out.cat = true;
        else out[g.N[nd.ni].p['선별상태'] === 'below' ? 'below' : 'passed'] = true;
      });
      out.pub = lay.edges.length > 0;
      out.catEdge = lay.cedges.length > 0;
      return out;
    }
    const svg = lastCenterEl && lastCenterEl.querySelector('#gr-vt-svg');
    const has = sel => (svg ? !!svg.querySelector(sel) : true);
    return { rider: has('.gr-v-r'), ben: has('.gr-v-b'), mwait: has('.gr-v.is-mwait'), wait: has('.gr-v.is-wait'), newrev: has('.gr-v-newrev'), link: has('.gr-v-link'),
      more: has('.gr-vmore'), inc: has('.gr-ve-inc'), map: has('.gr-ve-map'), relInc: has('.gr-e-rel-inc'), relUni: has('.gr-e-rel-uni'), cons: has('.gr-ve-cons') };
  }
  function legendBodyHTML(g, c) {
    const drawn = legendDrawn(g, c);
    if (state.preset === 'cover') {
      const sc = sceneOf(g, c);
      const sig = sceneTypes(g, c).join(',');
      const note = basis.noteSig === sig ? `<p class="gr-lg-note" role="status">${esc(t('grBasisNote'))}</p>` : '';
      return note + legendItemsHTML(g, true, sc.nPeer > 3, drawn) + `<p class="gr-lg-foot">${esc(t('grLegendDrawnNote'))}</p>`;
    }
    return altLegendHTML(g, drawn) + `<p class="gr-lg-foot">${esc(t('grLegendDrawnNote'))}</p>`;
  }
  // 선택이나 그리기가 끝난 뒤 범례 내용을 지금 그려진 것에 맞춘다(바뀐 경우에만 다시 쓴다)
  let legendRaf = 0;
  function syncLegend() {
    if (legendRaf) return;
    legendRaf = requestAnimationFrame(() => {
      legendRaf = 0;
      if (App.state.tab !== 'graph' || !lastLeftEl) return;
      const body = lastLeftEl.querySelector('#gr-legend-body');
      if (!body) return;
      const html = legendBodyHTML(ensureGraph(), App.ctx());
      if (body.dataset.sig !== html) {
        const fk = document.activeElement && body.contains(document.activeElement) ? document.activeElement.dataset.grFilter : null;
        body.innerHTML = html;
        body.dataset.sig = html;
        if (fk) { const b = body.querySelector(`[data-gr-filter="${CSS.escape(fk)}"]`); if (b) b.focus({ preventScroll: true }); }
      }
      syncLeftMore();
    });
  }
  // 왼쪽 패널 아래로 더 있는 내용이 있으면 아래쪽에 안내 줄을 보인다
  function syncLeftMore() {
    const zl = lastLeftEl;
    const more = zl && zl.querySelector('.gr-left-more');
    if (!more) return;
    const rest = zl.scrollHeight - zl.clientHeight - zl.scrollTop;
    more.hidden = !(innerWidth >= 1000 && rest > 4);
  }
  function syncLegBtn() {
    document.querySelectorAll('[data-legend="graph"]').forEach(b => {
      // 왼쪽 범례의 접기 버튼과 같은 동작이므로 같은 문구(범례 접기, 범례 펼치기)를 툴팁으로 보인다
      if (App.state.tab === 'graph' && innerWidth >= 1000) {
        b.setAttribute('aria-expanded', String(legOpen));
        b.setAttribute('aria-controls', 'gr-legend-body');
        b.title = t(legOpen ? 'grLegendHide' : 'grLegendShow');
      } else if (b.getAttribute('aria-controls') === 'gr-legend-body') {
        b.setAttribute('aria-expanded', 'false');
        b.setAttribute('aria-controls', 'help-pop');
        b.title = b.getAttribute('aria-label') || '';
      }
    });
  }
  function setLegOpen(v, reveal) {
    legOpen = v;
    const box = lastLeftEl && lastLeftEl.querySelector('#gr-legend');
    if (box) {
      box.classList.toggle('is-closed', !v);
      const tg = box.querySelector('[data-gr-legtg]');
      tg.setAttribute('aria-expanded', String(v));
      tg.querySelector('.gr-lg-tg-s').textContent = t(v ? 'grLegendHide' : 'grLegendShow');
      box.querySelector('#gr-legend-body').hidden = !v;
      if (v) syncLegend();
      if (v && reveal) box.scrollIntoView({ block: 'nearest' });
    }
    syncLegBtn();
    syncLeftMore();
  }
  let legObs = null;
  function watchLegBtn() {
    const bar = document.getElementById('th-act-btns');
    if (legObs || !bar || typeof MutationObserver === 'undefined') return;
    legObs = new MutationObserver(syncLegBtn);
    legObs.observe(bar, { childList: true });
  }
  // 오른쪽 위 "범례" 버튼: 관계 그래프 탭(1,000px 이상)에서는 왼쪽 범례를 펼치고 접는다. 1,000px 미만은 왼쪽 범례가 없으므로 지금처럼 창으로 보인다
  window.addEventListener('click', e => {
    if (App.state.tab !== 'graph' || innerWidth < 1000) return;
    const b = e.target.closest && e.target.closest('[data-legend="graph"]');
    if (!b) return;
    e.stopPropagation();
    e.preventDefault();
    setLegOpen(!legOpen, true);
  }, true);
  window.addEventListener('resize', () => { if (App.state.tab === 'graph') { syncLegBtn(); syncLeftMore(); } });

  function trailNavHTML() {
    const trailHTML = trail.map((tr, idx) => {
      const isLast = idx === trail.length - 1;
      return `${idx > 0 ? '<span class="gr-tr-sep" aria-hidden="true">&gt;</span>' : ''}<button type="button" class="gr-tr-btn${isLast ? ' is-cur' : ''}" data-gr-trail="${idx}">${esc(tr.label)}</button>`;
    }).join('');
    return `<nav class="gr-trail" aria-label="${esc(t('grTrailLabel'))}"><span class="gr-trail-k">${esc(t('grTrailLabel'))}</span>${trailHTML}</nav>`;
  }

  // 담보별 연결 화면: 캐시한 배치가 있으면 바로, 없으면 계산한 뒤 그린다(3.12)
  function rerenderNet(g, c) {
    renderedEdges = new Map();
    const isNarrow = innerWidth < 1000;
    const old = lastCenterEl.querySelector('#gr-net');
    if (isNarrow) {
      lastCenterEl.innerHTML = `<div class="gr-wrap" id="gr-stage-root">${trailNavHTML()}<div class="gr-nl">${netNarrowHTML(g, c)}</div></div>`;
      net.lay = null;
      syncLeftActive();
      return;
    }
    const nav = lastCenterEl.querySelector('#gr-stage-root > .gr-trail');
    if (old && nav) nav.outerHTML = trailNavHTML();
    else lastCenterEl.innerHTML = `<div class="gr-wrap" id="gr-stage-root">${trailNavHTML()}<div class="gr-net" id="gr-net"></div></div>`;
    const host = lastCenterEl.querySelector('#gr-net');
    host.classList.remove('is-scroll');
    alt.lay = null;
    // 탭 전환 중이라 가운데 영역의 크기가 아직 잡히지 않았으면 다음 프레임에 다시 잰다
    const [W, H] = netArea(host);
    if (W < 200 || H < 200) {
      if ((net.retry = (net.retry || 0) + 1) < 30) requestAnimationFrame(() => { if (App.state.tab === 'graph' && state.preset === 'cover') rerenderGraph(false); });
      return;
    }
    net.retry = 0;
    net.W = W; net.H = H;
    syncLeftActive();
    const key = layoutKey(g, c, W, H);
    const draw = lay => {
      if (!lastCenterEl || !lastCenterEl.contains(host) || App.state.tab !== 'graph' || state.preset !== 'cover') return;
      if (layoutKey(ensureGraph(), App.ctx(), net.W, net.H) !== key) return;
      net.hover = null;
      // 조건이 바뀌었으면(같은 그래프 영역 크기) 지금 보이는 위치에서 새 위치로 옮긴다(4.9). 리사이즈는 트랜지션 없이
      const prevSvg = host.querySelector('#gr-net-svg');
      const prevLay = net.lay;
      // 종형 구성에서 돌아오면 가운데 상자와 바깥 타원의 표준담보에서 출발한다(4.4, 6절 14번)
      const vtSvg = host.querySelector('#gr-vt-svg');
      const prev = vtSvg ? (moveDur() ? capturePosVt(vtSvg, lay) : null)
        : prevSvg && prevLay && prevLay !== lay && prevLay.W === lay.W && prevLay.H === lay.H && layoutKeyOf(prevLay) !== layoutKeyOf(lay) ? capturePos(prevSvg) : null;
      endMove();
      if (prev && moveDur()) net.moving = true;
      renderNetInto(host, lay);
      if (net.moving && !startMove(host.querySelector('#gr-net-svg'), prev, lay)) { net.moving = false; applyNetState(); }
      requestAnimationFrame(() => App.updateSelLink(false));
      syncLegend();
      if (!lay.fontsOk && document.fonts) document.fonts.ready.then(() => { if (state.preset === 'cover') rerenderGraph(false); });
      warmLayouts(W, H);
    };
    if (layoutCache.has(key) || !old || !host.firstChild) draw(layoutSync(g, c, W, H));
    else layoutChunked(g, c, W, H, draw);
  }

  function syncLeftActive() {
    const undoBtn = lastLeftEl && lastLeftEl.querySelector('#gr-btn-undo');
    if (undoBtn) undoBtn.disabled = undoStack.length === 0;
    if (lastLeftEl) {
      lastLeftEl.querySelectorAll('[data-gr-preset]').forEach(btn => {
        const on = btn.dataset.grPreset === state.preset;
        btn.classList.toggle('is-on', on);
        btn.setAttribute('aria-selected', String(on));
      });
      lastLeftEl.querySelectorAll('[data-gr-vf]').forEach(btn => {
        const [k, v] = btn.dataset.grVf.split(':');
        const on = k === 'renew' ? state.vf.renew === v : k === 'dom' ? state.vf.dom === v : !!state.vf[k];
        btn.classList.toggle('is-on', on);
        btn.setAttribute('aria-pressed', String(on));
      });
      lastLeftEl.querySelectorAll('[data-gr-nf]').forEach(btn => {
        const on = btn.dataset.grNf === state.nf;
        btn.classList.toggle('is-on', on);
        btn.setAttribute('aria-pressed', String(on));
      });
      lastLeftEl.querySelectorAll('[data-gr-filter]').forEach(btn => {
        const on = btn.dataset.grFilter === state.filter;
        btn.classList.toggle('is-on', on);
        btn.setAttribute('aria-pressed', String(on));
        const num = btn.classList.contains('gr-flt') && btn.querySelector('.num');
        if (num) {
          const off = !on && !+num.textContent.replace(/,/g, '');
          btn.classList.toggle('is-off', off);
          if (off) { btn.setAttribute('aria-disabled', 'true'); btn.title = t('grFilterZeroTip'); } else { btn.removeAttribute('aria-disabled'); btn.removeAttribute('title'); }
        }
      });
      // 필터를 바꾸면 그려진 표시 기호가 달라지므로 범례도 맞춘다
      syncLegend();
    }
  }

  function rerenderGraph(animate) {
    const g = ensureGraph();
    if (!lastCenterEl) return;
    if (edgeDrawRaf) { cancelAnimationFrame(edgeDrawRaf); edgeDrawRaf = 0; }
    hoveredEdgeEl = null;
    const curC = App.ctx();
    if (state.preset === 'cover') { rerenderNet(g, curC); return; }
    renderAltView(g, curC, animate);
  }


  function restoreGraphNodeFocus(ni) {
    if (ni == null || !lastCenterEl) return;
    state.focusNode = ni;
    const svg = altSvg();
    const target = svg ? svg.querySelector(`[data-gr-idx="${ni}"]`) : lastCenterEl.querySelector(`.gr-nl-it[data-gr-idx="${ni}"]`);
    if (svg && target) setRoving(svg, target);
    if (target) { try { target.focus({ preventScroll: true }); } catch (e) { /* */ } }
  }



  // ---------- 담보별 연결: 보유 조합 그룹 네트워크(3절) ----------
  // 앵커(종형) 고정, 1단계 그룹 원 배치, 2단계 그룹 안 포스 배치. 난수 없이 FNV-1a 해시 지터만 쓴다(3.12)
  const NET_MARGIN = 20;
  const NET_GROUP_GAP = 14;
  const NET_FS = 13;
  const NET_ITERS = 300;
  const net = {
    lay: null,          // 지금 그린 배치
    W: 0, H: 0,
    hover: null,        // { t: 'std'|'anchor'|'group', id }
    pending: 0,         // 조각 계산 중인 요청 번호
    warmT: 0,
    resizeT: 0,
  };
  const layoutCache = new Map();

  function fnv1a(str) {
    let h = 0x811C9DC5;
    const bytes = new TextEncoder().encode(str);
    for (let i = 0; i < bytes.length; i++) {
      h ^= bytes[i];
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return h >>> 0;
  }
  const hashUnit = (key, salt) => fnv1a(salt + ':' + key) / 4294967296;

  let measureCtx = null;
  let measureFamily = '';
  function textW(s, weight) {
    if (!measureCtx) {
      measureCtx = document.createElement('canvas').getContext('2d');
      measureFamily = getComputedStyle(document.body).fontFamily || 'sans-serif';
    }
    measureCtx.font = `${weight || 400} ${NET_FS}px ${measureFamily}`;
    return measureCtx.measureText(String(s)).width;
  }
  // 실제 글꼴의 줄 높이(getBBox 와 같은 fontBoundingBox)
  let lineMetrics = null;
  function textAsc() { if (!lineMetrics) lineMetricsCalc(); return lineMetrics[0]; }
  function textLineH() { if (!lineMetrics) lineMetricsCalc(); return lineMetrics[0] + lineMetrics[1]; }
  function lineMetricsCalc() {
    textW('가');
    const m = measureCtx.measureText('가Ag');
    const asc = m.fontBoundingBoxAscent || NET_FS * 0.9, desc = m.fontBoundingBoxDescent || NET_FS * 0.3;
    lineMetrics = [asc, desc];
  }
  const fontsReady = () => !document.fonts || document.fonts.status === 'loaded';

  function fullVarName(g, vi) {
    const n = g.N[vi];
    return String((n.p && n.p['종형명']) || n.l || '');
  }
  const orgOf = code => (code === 'EPOST' ? t('grOurs') : orgLabel(code));

  // 앵커 이름표의 종형명: 14자를 넘으면 자료의 종형명을 줄이지 않고 두 줄로 나눈다(3차 개선 6번).
  // 띄어쓰기 자리 가운데 두 줄 중 긴 줄이 가장 짧아지는 곳에서 나누되, 괄호 안에서 나누는 자리는 6자만큼 덜 고른다
  const VAR_LINE_MAX = 14;
  function varNameLines(nm) {
    if (nm.length <= VAR_LINE_MAX) return [nm];
    let best = null;
    let depth = 0;
    for (let i = 0; i < nm.length; i++) {
      const ch = nm[i];
      if (ch === '(') depth += 1;
      else if (ch === ')') depth = Math.max(0, depth - 1);
      else if (ch === ' ') {
        const a = nm.slice(0, i), b = nm.slice(i + 1);
        if (!a || !b) continue;
        const score = Math.max(a.length, b.length) + (depth > 0 ? 6 : 0);
        if (!best || score < best[0]) best = [score, a, b];
      }
    }
    if (!best) return [nm.slice(0, VAR_LINE_MAX - 1) + '…'];
    const cut = s => (s.length > VAR_LINE_MAX + 4 ? s.slice(0, VAR_LINE_MAX + 3) + '…' : s);
    return [cut(best[1]), cut(best[2])];
  }
  function anchorLines(g, sc, slot) {
    const vi = sc.types[slot];
    if (slot === 0) return [t('grBaseAnchorTpl', { org: t('grOurs') })].concat(varNameLines(fullVarName(g, vi)));
    if (sc.nPeer > 3) return [orgOf(sc.codes[slot])];
    return [orgOf(sc.codes[slot])].concat(varNameLines(fullVarName(g, vi)));
  }

  // 그룹 라벨 두 행(11절)
  function rangeText(a, b) { return a === b ? fmt(a) : `${fmt(a)}~${fmt(b)}`; }
  function groupLines(sc, grp) {
    const n = grp.members.length;
    const line2 = grp.cls === 'peer' ? t('grGrpCntMissTpl', { n: fmt(n), miss: App.label('우체국에 없음') }) : t('grGrpCntTpl', { n: fmt(n) });
    let line1 = '';
    if (grp.bin) {
      const np = sc.nPeer, h = Math.ceil(np / 2);
      line1 = grp.bin === 'only' ? t('grGrpOnly')
        : grp.bin === 'all' ? t('grGrpAll')
          : grp.bin === 'few' ? t('grBinOursTpl', { rng: rangeText(1, h - 1) })
            : grp.bin === 'many' ? t('grBinOursTpl', { rng: rangeText(h, np - 1) })
              : grp.bin === 'p-all' ? t('grBinPeerAllTpl', { n: fmt(np) })
                : grp.bin === 'p-many' ? t('grBinPeerTpl', { rng: rangeText(h, np - 1) })
                  : grp.bin === 'p-few' ? t('grBinPeerTpl', { rng: rangeText(2, h - 1) })
                    : t('grBinPeerOne');
    } else {
      const slots = grp.slots;
      if (grp.cls === 'only') line1 = t('grGrpOnly');
      else if (slots.length === sc.types.length) line1 = t('grGrpAll');
      else if (slots.length === 1) line1 = t('grGrpOneTpl', { org: orgOf(sc.codes[slots[0]]) });
      else line1 = t('grGrpManyTpl', { orgs: slots.map(s => orgOf(sc.codes[s])).join(', ') });
    }
    return [line1, line2];
  }

  function netCtxFor(baseId, scope) {
    const base = App.S['기준별'][baseId];
    const raw = (base && base['맞붙는종형']) || [];
    let orgs;
    if (scope === 'life' || scope === 'nonlife') orgs = App.PEER_ORGS.filter(o => App.orgSector(o) === scope);
    else orgs = App.PEER_ORGS.slice();
    const set = new Set(orgs);
    const peerIds = scope === 'all' ? raw.slice() : raw.filter(id => set.has((txt.vinfo(id) || {})['기관코드']));
    return { baseId, peerIds, peerScope: scope, activePeerOrgs: orgs };
  }

  // 3.5절 1번: 담보마다의 목표점
  function nodeTarget(sc, it, anc, k) {
    const hs = it.slots;
    if (hs.length === 1) {
      const a = anc[hs[0]];
      let ox, oy;
      if (hs[0] === 0) { const th = 110 * Math.PI / 180; ox = Math.cos(th); oy = Math.sin(th); } else {
        const dx = a.x - anc[0].x, dy = a.y - anc[0].y, d = Math.hypot(dx, dy) || 1;
        ox = dx / d; oy = dy / d;
      }
      return [a.x + ox * 62 * k, a.y + oy * 62 * k];
    }
    const e = hs[0] === 0;
    const ps = hs.filter(s => s !== 0);
    const wb = e && ps.length ? 0.5 : (e ? 1 : 0);
    const wp = ps.length ? (1 - wb) / ps.length : 0;
    let tx = e ? wb * anc[0].x : 0, ty = e ? wb * anc[0].y : 0;
    ps.forEach(s => { tx += wp * anc[s].x; ty += wp * anc[s].y; });
    return [tx, ty];
  }

  function pushOutRect(x, y, r, box, gap) {
    const x0 = box[0] - r - gap, y0 = box[1] - r - gap, x1 = box[2] + r + gap, y1 = box[3] + r + gap;
    if (x0 < x && x < x1 && y0 < y && y < y1) {
      const c = [[x - x0, -1, 0], [x1 - x, 1, 0], [y - y0, 0, -1], [y1 - y, 0, 1]];
      let m = c[0];
      for (let i = 1; i < 4; i++) if (c[i][0] < m[0]) m = c[i];
      return [x + m[1] * m[0], y + m[2] * m[0]];
    }
    return [x, y];
  }

  // d3-force 와 같은 형식의 시뮬레이션(forceX, forceY, forceManyBody(distanceMax), forceCollide). 몇 회마다 yield 해 조각 실행이 가능하다
  function* simulate(nodes, fixed, boxes, links, P) {
    const n = nodes.length;
    const X = new Float64Array(n), Y = new Float64Array(n), R = new Float64Array(n);
    const vx = new Float64Array(n), vy = new Float64Array(n);
    nodes.forEach((nd, i) => { X[i] = nd.x; Y[i] = nd.y; R[i] = nd.r; });
    const W = P.W, H = P.H, gap = P.gap;
    const clampX = (x, r) => Math.min(Math.max(x, NET_MARGIN + r), W - NET_MARGIN - r);
    const clampY = (y, r) => Math.min(Math.max(y, NET_MARGIN + r), H - NET_MARGIN - r);
    const groups = new Map();
    nodes.forEach((nd, i) => {
      if (nd.g == null) return;
      let a = groups.get(nd.g);
      if (!a) { a = []; groups.set(nd.g, a); }
      a.push(i);
    });
    const qd2 = P.qdmax * P.qdmax;
    let alpha = 1;
    const iters = P.iters || NET_ITERS;
    const adecay = 1 - Math.pow(0.001, 1 / iters);
    const vk = 0.6;
    for (let it = 0; it < iters; it++) {
      alpha += (0 - alpha) * adecay;
      for (let i = 0; i < n; i++) {
        const nd = nodes[i];
        const kk = P.kt * alpha;
        vx[i] += (nd.tx - X[i]) * kk;
        vy[i] += (nd.ty - Y[i]) * kk;
      }
      if (P.kg > 0) {
        for (const mem of groups.values()) {
          if (mem.length < 2) continue;
          let cx = 0, cy = 0;
          mem.forEach(i => { cx += X[i]; cy += Y[i]; });
          cx /= mem.length; cy /= mem.length;
          mem.forEach(i => { vx[i] += (cx - X[i]) * P.kg * alpha; vy[i] += (cy - Y[i]) * P.kg * alpha; });
        }
      }
      for (const [a, b, L, s] of links) {
        const dx = X[b] + vx[b] - X[a] - vx[a], dy = Y[b] + vy[b] - Y[a] - vy[a];
        const d = Math.hypot(dx, dy) || 1e-6;
        const f = (d - L) / d * alpha * s;
        vx[b] -= dx * f * 0.5; vy[b] -= dy * f * 0.5;
        vx[a] += dx * f * 0.5; vy[a] += dy * f * 0.5;
      }
      for (let i = 0; i < n; i++) {
        const xi = X[i], yi = Y[i], ri = R[i], gi = nodes[i].g;
        for (let j = i + 1; j < n; j++) {
          let dx = X[j] - xi, dy = Y[j] - yi;
          let l2 = dx * dx + dy * dy;
          if (l2 < qd2) {
            if (l2 < 1) {
              const key = String(i * 7919 + j);
              dx = (hashUnit(key, 'jx') - 0.5) * 1e-3;
              dy = (hashUnit(key, 'jy') - 0.5) * 1e-3;
              l2 = Math.max(dx * dx + dy * dy, 1e-6);
            }
            const q = (gi != null && gi === nodes[j].g ? P.qSame : P.qDiff) * alpha / Math.max(l2, 1);
            vx[i] += dx * q; vy[i] += dy * q;
            vx[j] -= dx * q; vy[j] -= dy * q;
          }
          const dx2 = X[j] + vx[j] - xi - vx[i], dy2 = Y[j] + vy[j] - yi - vy[i];
          const rr = ri + R[j] + gap;
          const m2 = dx2 * dx2 + dy2 * dy2;
          if (m2 < rr * rr) {
            const l = Math.sqrt(m2) || 1e-3;
            const f = (rr - l) / l * 0.8;
            const wj = R[j] * R[j] / (ri * ri + R[j] * R[j]);
            vx[i] -= dx2 * f * wj; vy[i] -= dy2 * f * wj;
            vx[j] += dx2 * f * (1 - wj); vy[j] += dy2 * f * (1 - wj);
          }
        }
        for (const fx of fixed) {
          const dx2 = X[i] + vx[i] - fx.x, dy2 = Y[i] + vy[i] - fx.y;
          const rr = ri + fx.r + gap;
          const m2 = dx2 * dx2 + dy2 * dy2;
          if (m2 < rr * rr) {
            const l = Math.sqrt(m2) || 1e-3;
            const f = (rr - l) / l * 0.8;
            vx[i] += dx2 * f; vy[i] += dy2 * f;
          }
        }
      }
      for (let i = 0; i < n; i++) {
        vx[i] *= vk; vy[i] *= vk;
        X[i] += vx[i]; Y[i] += vy[i];
        for (const bx of boxes) { const p = pushOutRect(X[i], Y[i], R[i], bx, gap); X[i] = p[0]; Y[i] = p[1]; }
        if (nodes[i].gR != null) { const p = contain(X[i], Y[i], R[i], nodes[i]); X[i] = p[0]; Y[i] = p[1]; }
        X[i] = clampX(X[i], R[i]); Y[i] = clampY(Y[i], R[i]);
      }
      if ((it & 7) === 7) yield;
    }
    // 좌표를 0.01px로 반올림해 그리므로 정리 단계는 간격에 0.05px 여유를 둔다
    yield* relax(X, Y, R, fixed, boxes, gap + 0.05, nodes, clampX, clampY, false);
    // 뒤 절반의 정리로 그룹 원 밖에 남은 노드가 있으면 원 안으로 넣는 제한을 끝까지 걸고 한 번 더 정리한다
    const outside = nodes.some((nd, i) => nd.gR != null && Math.hypot(X[i] - nd.gx, Y[i] - nd.gy) + R[i] > nd.gR - 0.04);
    if (outside) yield* relax(X, Y, R, fixed, boxes, gap + 0.05, nodes, clampX, clampY, true);
    nodes.forEach((nd, i) => { nd.x = X[i]; nd.y = Y[i]; });
  }

  function contain(x, y, r, nd) {
    const dx = x - nd.gx, dy = y - nd.gy;
    const lim = Math.max(nd.gR - r - 0.05, 0);   // 0.01px 반올림 여유
    const d = Math.hypot(dx, dy);
    if (d > lim && d > 0) return [nd.gx + dx / d * lim, nd.gy + dy / d * lim];
    return [x, y];
  }

  // 위치만 옮겨 겹침과 간격 부족을 없앤다(최대 300회). 앞 절반은 그룹 원 밖으로 나간 노드도 되돌린다(3.5절 4번, 3.6절)
  function* relax(X, Y, R, fixed, boxes, gap, nodes, clampX, clampY, containAll) {
    const n = X.length;
    const maxIter = 300;
    for (let it = 0; it < maxIter; it++) {
      let moved = false;
      for (let i = 0; i < n; i++) {
        for (let j = i + 1; j < n; j++) {
          let dx = X[j] - X[i], dy = Y[j] - Y[i];
          const rr = R[i] + R[j] + gap;
          const l2 = dx * dx + dy * dy;
          if (l2 < rr * rr - 1e-6) {
            let l = Math.sqrt(l2);
            if (l < 1e-6) { dx = 1; dy = 0; l = 1; }
            const m = (rr - l) / 2 / l * 1.01;
            X[i] -= dx * m; Y[i] -= dy * m;
            X[j] += dx * m; Y[j] += dy * m;
            moved = true;
          }
        }
        for (const fx of fixed) {
          const dx = X[i] - fx.x, dy = Y[i] - fx.y;
          const rr = R[i] + fx.r + gap;
          const l2 = dx * dx + dy * dy;
          if (l2 < rr * rr - 1e-6) {
            const l = Math.sqrt(l2) || 1e-6;
            const m = (rr - l) / l * 1.01;
            X[i] += dx * m; Y[i] += dy * m;
            moved = true;
          }
        }
      }
      for (let i = 0; i < n; i++) {
        for (const bx of boxes) {
          const p = pushOutRect(X[i], Y[i], R[i], bx, gap);
          if (p[0] !== X[i] || p[1] !== Y[i]) { X[i] = p[0]; Y[i] = p[1]; moved = true; }
        }
        if (nodes[i].gR != null && (containAll || it < maxIter / 2)) {
          const p = contain(X[i], Y[i], R[i], nodes[i]);
          if (Math.abs(p[0] - X[i]) + Math.abs(p[1] - Y[i]) > 1e-6) { X[i] = p[0]; Y[i] = p[1]; moved = true; }
        }
        const cx = clampX(X[i], R[i]), cy = clampY(Y[i], R[i]);
        if (cx !== X[i] || cy !== Y[i]) { X[i] = cx; Y[i] = cy; moved = true; }
      }
      if (!moved) return;
      if ((it & 7) === 7) yield;
    }
  }

  function boxHit(b, placed, circles, W, H) {
    if (b[0] < 0 || b[1] < 0 || b[2] > W || b[3] > H) return true;
    for (const q of placed) if (b[0] < q[2] && q[0] < b[2] && b[1] < q[3] && q[1] < b[3]) return true;
    for (const [x, y, r] of circles) {
      const cx = Math.min(Math.max(x, b[0]), b[2]), cy = Math.min(Math.max(y, b[1]), b[3]);
      if ((cx - x) * (cx - x) + (cy - y) * (cy - y) < r * r) return true;
    }
    return false;
  }

  // 배치 전체(앵커, 그룹 원, 노드, 라벨, 번들 엣지)를 계산하는 생성기
  function* layoutGen(g, c, W, H) {
    const t0 = performance.now();
    const sc = sceneOf(g, c);
    const jd = judgeOf(g, c, sc);
    const k = Math.min(1, Math.sqrt((W * H) / (945 * 620)));
    const gap = k < 1 ? 3 : 4;
    const doms = domOrder(g);
    // 앵커(3.3)
    const nP = sc.nPeer;
    const bx = 0.15 * W, cy = H / 2, rx = 0.80 * W, ry = 0.40 * H;
    const tm = nP <= 1 ? 0 : nP <= 3 ? 50 : Math.min(74, 50 + 3 * (nP - 3));
    const anc = sc.types.map((vi, slot) => {
      const lines = anchorLines(g, sc, slot);
      const lw = Math.max(...lines.map((s, i) => textW(s, i === 0 ? 600 : 400))) + 4;
      const lh = textLineH() + (lines.length - 1) * (NET_FS + 3);
      let x, y, r;
      if (slot === 0) { x = bx; y = cy; r = 15 * k; } else {
        const th = (nP === 1 ? 0 : -tm + 2 * tm * (slot - 1) / (nP - 1)) * Math.PI / 180;
        r = 12 * k;
        x = Math.min(bx + rx * Math.cos(th), W - NET_MARGIN - lw - r - 8);
        y = cy + ry * Math.sin(th);
      }
      let box;
      if (slot === 0) {
        let lx = x - lw / 2;
        lx = Math.max(2, Math.min(W - 2 - lw, lx));
        box = [lx, y - r - 4 - lh, lx + lw, y - r - 4];
      } else box = [x + r + 4, y - lh / 2, x + r + 4 + lw, y + lh / 2];
      return { slot, vi, id: g.N[vi].id, code: sc.codes[slot], key: slot === 0 ? 'base' : sc.codes[slot], x, y, r, lines, box, lw };
    });
    // 타사가 많으면 오른쪽 끝에서 세로로 모인 앵커 옆으로 이웃 앵커의 라벨이 지나간다. 다른 앵커나 라벨에 걸리면 라벨을 앵커 왼쪽으로 옮긴다
    if (nP > 3) {
      const hitC = (b, a) => { const px = Math.max(b[0], Math.min(a.x, b[2])), py = Math.max(b[1], Math.min(a.y, b[3])); return Math.hypot(px - a.x, py - a.y) < a.r + 1; };
      const hitB = (b, q) => b[0] < q[2] && q[0] < b[2] && b[1] < q[3] && q[1] < b[3];
      const bad = (a, b) => anc.some(o => o !== a && (hitC(b, o) || (o.slot !== 0 && hitB(b, o.box))));
      anc.forEach(a => {
        if (a.slot === 0 || !bad(a, a.box)) return;
        // 후보: 오른쪽에서 바깥쪽(위쪽 앵커는 위, 아래쪽 앵커는 아래)으로 조금씩 옮긴 자리, 그다음 왼쪽
        const out = a.y < cy ? -1 : 1, lh = a.box[3] - a.box[1];
        const dys = [0, 4, 8, 12, 16].map(d => d * out).concat([4, 8].map(d => -d * out));
        const cands = [];
        [1, -1].forEach(side => dys.forEach(dy => {
          const x0 = side > 0 ? a.x + a.r + 4 : a.x - a.r - 4 - a.lw;
          cands.push([x0, a.box[1] + dy, x0 + a.lw, a.box[1] + dy + lh]);
        }));
        const ok = cands.find(b => b[0] >= 2 && b[2] <= W - 2 && b[1] >= 2 && b[3] <= H - 2 && !bad(a, b));
        if (ok) a.box = ok;
      });
    }
    const boxes = anc.map(a => a.box);
    const fixed = anc.map(a => ({ x: a.x, y: a.y, r: a.r }));
    // 노드 크기(3.7): 반지름 r, 충돌 반지름 cr
    const rad = new Map(), crad = new Map(), tgt = new Map();
    sc.stds.forEach(si => {
      const it = sc.info.get(si);
      const r = (5 + 5 * Math.sqrt(Math.min(it.bens, 16) / 16)) * k;
      const marks = jd.per.get(si).marks;
      const glyph = marks.some(m => m !== 'wait') || nP > 3;
      rad.set(si, r);
      crad.set(si, glyph ? r + 3 : r);
      tgt.set(si, nodeTarget(sc, it, anc, k));
    });
    // 1단계: 그룹 원(3.5)
    const gnodes = sc.groups.map(grp => {
      const mem = grp.members;
      let tx = 0, ty = 0, s2 = 0, mx = 0;
      mem.forEach(si => {
        tx += tgt.get(si)[0]; ty += tgt.get(si)[1];
        const cr = crad.get(si);
        s2 += (cr + gap / 2 + 1) * (cr + gap / 2 + 1);
        mx = Math.max(mx, cr);
      });
      tx /= mem.length; ty /= mem.length;
      const R = Math.max(Math.sqrt(s2 / 0.60), mx + 1);
      let x0 = tx + (hashUnit(grp.key, 'gx') - 0.5) * 10, y0 = ty + (hashUnit(grp.key, 'gy') - 0.5) * 10;
      x0 = Math.min(Math.max(x0, NET_MARGIN + R), W - NET_MARGIN - R);
      y0 = Math.min(Math.max(y0, NET_MARGIN + R), H - NET_MARGIN - R);
      return { key: grp.key, x: x0, y: y0, r: R, tx, ty, g: null };
    });
    yield* simulate(gnodes, fixed, boxes, [], { W, H, gap: NET_GROUP_GAP, qSame: 0, qDiff: -30, qdmax: 40, kg: 0, kt: 0.10 });
    const gpos = new Map(gnodes.map(gn => [gn.key, { x: gn.x, y: gn.y, R: gn.r }]));
    // 화면 가장자리 제한으로 그룹 원이 타사 앵커 이름표 쪽으로 밀려 붙으면 이름표를 위아래나 왼쪽으로 옮긴다(3차 개선 6번)
    {
      const near = b => gnodes.some(gn => { const px = Math.max(b[0], Math.min(gn.x, b[2])), py = Math.max(b[1], Math.min(gn.y, b[3])); return Math.hypot(px - gn.x, py - gn.y) < gn.r + 8; });
      const hitA = (b, a) => anc.some(o => o !== a && (Math.hypot(Math.max(b[0], Math.min(o.x, b[2])) - o.x, Math.max(b[1], Math.min(o.y, b[3])) - o.y) < o.r + 4 || (b[0] < o.box[2] && o.box[0] < b[2] && b[1] < o.box[3] && o.box[1] < b[3])));
      anc.forEach((a, i) => {
        if (a.slot === 0 || !near(a.box)) return;
        const lh = a.box[3] - a.box[1], cands = [];
        [1, -1].forEach(side => [0, -8, 8, -16, 16, -24, 24, -32, 32].forEach(dy => {
          const x0 = side > 0 ? a.x + a.r + 4 : a.x - a.r - 4 - a.lw;
          cands.push([x0, a.box[1] + dy, x0 + a.lw, a.box[1] + dy + lh]);
        }));
        const ok = cands.find(b => b[0] >= 2 && b[2] <= W - 2 && b[1] >= 2 && b[3] <= H - 2 && !near(b) && !hitA(b, a));
        if (ok) { a.box = ok; boxes[i] = ok; }
      });
    }
    // 2단계: 그룹 안 포스 배치(3.6 안 A)
    const nodes = sc.stds.map(si => {
      const it = sc.info.get(si);
      const gg = gpos.get(it.key);
      const ng = sc.groupMap.get(it.key).members.length;
      let tx = gg.x, ty = gg.y;
      const di = doms.indexOf(it.dom);
      if (ng >= 4 && di >= 0 && di < 5) {
        const ang = (-90 + 72 * di) * Math.PI / 180;
        tx += Math.cos(ang) * gg.R * 0.42;
        ty += Math.sin(ang) * gg.R * 0.42;
      }
      const cr = crad.get(si);
      const jit = Math.min(24, gg.R);
      const sid = g.N[si].id;
      let x0 = tx + (hashUnit(sid, 'x') - 0.5) * jit, y0 = ty + (hashUnit(sid, 'y') - 0.5) * jit;
      x0 = Math.min(Math.max(x0, NET_MARGIN + cr), W - NET_MARGIN - cr);
      y0 = Math.min(Math.max(y0, NET_MARGIN + cr), H - NET_MARGIN - cr);
      return { si, r: cr, g: it.key, gx: gg.x, gy: gg.y, gR: gg.R, tx, ty, x: x0, y: y0 };
    });
    const pos = new Map(nodes.map((nd, i) => [nd.si, i]));
    const links = [];
    sc.stds.forEach(si => {
      (g.stdRels.get(si) || []).forEach(rl => {
        if (rl.dir !== 'out' || !pos.has(rl.other)) return;
        if (sc.info.get(si).key !== sc.info.get(rl.other).key) return;
        links.push([pos.get(si), pos.get(rl.other), 40, 0.02]);
      });
    });
    yield* simulate(nodes, fixed, boxes, links, { W, H, gap, qSame: -10, qDiff: -40, qdmax: 90, kg: 0.03, kt: 0.10 });
    const npos = new Map(nodes.map(nd => [nd.si, { x: nd.x, y: nd.y, r: rad.get(nd.si), cr: crad.get(nd.si) }]));
    // 번들 엣지(3.8)
    const bundles = [];
    sc.groups.forEach(grp => {
      const gg = gpos.get(grp.key);
      const slots = grp.slots || Array.from(new Set(grp.members.flatMap(si => sc.info.get(si).slots))).sort((a, b) => a - b);
      slots.forEach(slot => {
        if (nP > 3 && slot !== 0) return;
        const a = anc[slot];
        const n = grp.slots ? grp.members.length : grp.members.filter(si => sc.info.get(si).slots.includes(slot)).length;
        if (!n) return;
        const dx = gg.x - a.x, dy = gg.y - a.y, d = Math.hypot(dx, dy) || 1;
        const ux = dx / d, uy = dy / d;
        bundles.push({ slot, key: grp.key, n, w: Math.min(6, 0.6 + 0.18 * n),
          x1: a.x + ux * a.r, y1: a.y + uy * a.r, x2: gg.x - ux * gg.R, y2: gg.y - uy * gg.R });
      });
    });
    yield;
    // 그룹 라벨(3.9): 담보 수가 많은 그룹부터 여덟 방향, 그다음 22px 더 떨어진 여덟 곳, 막히면 배지
    const placed = boxes.slice();
    const gCircles = Array.from(gpos.values()).map(v => [v.x, v.y, v.R]);
    const aCircles = anc.map(a => [a.x, a.y, a.r]);
    const glabels = new Map();
    const dirs = [[0, -1], [0, 1], [1, 0], [-1, 0], [1, -1], [-1, -1], [1, 1], [-1, 1]];
    sc.groups.slice().sort((a, b) => b.members.length - a.members.length || (a.key < b.key ? -1 : 1)).forEach(grp => {
      const gg = gpos.get(grp.key);
      const lines = groupLines(sc, grp);
      const w = Math.max(textW(lines[0], 600), textW(lines[1], 400)) + 4;
      const h = textLineH() + (NET_FS + 3);
      let hit = null;
      // 번들 엣지가 라벨을 관통하지 않는 자리를 먼저 찾고(2차 개선, 비평 5번), 없으면 예전 기준(엣지 무시)으로 찾는다
      for (const avoid of [true, false]) {
        for (const off of [4, 26]) {
          for (const [ux0, uy0] of dirs) {
            const dl = Math.hypot(ux0, uy0);
            const ux = ux0 / dl, uy = uy0 / dl;
            const px = gg.x + ux * (gg.R + off), py = gg.y + uy * (gg.R + off);
            const x0 = ux0 > 0 ? px : ux0 < 0 ? px - w : px - w / 2;
            const y0 = uy0 > 0 ? py : uy0 < 0 ? py - h : py - h / 2;
            const b = [x0, y0, x0 + w, y0 + h];
            if (avoid && bundles.some(e => segHitsBox(e.x1, e.y1, e.x2, e.y2, b, e.w / 2 + 1))) continue;
            if (!boxHit(b, placed, gCircles.concat(aCircles), W, H)) {
              hit = { box: b, lines, lead: off > 4 ? [gg.x + ux * gg.R, gg.y + uy * gg.R, px, py] : null };
              break;
            }
          }
          if (hit) break;
        }
        if (hit) break;
      }
      if (!hit) {
        // 배지는 그룹 원 둘레에 둔다. 12시부터 시계 방향으로 노드, 앵커, 다른 라벨에 걸리지 않는 첫 자리
        const bw = textW(fmt(grp.members.length), 600) + 12, bh = textLineH() + 2;
        const at = deg => { const a = deg * Math.PI / 180, x = gg.x + gg.R * Math.sin(a), y = gg.y - gg.R * Math.cos(a); return [x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2]; };
        const nodeC = Array.from(npos.values()).map(v => [v.x, v.y, v.r]).concat(aCircles);
        let bb = null;
        for (let d = 0; d < 360 && !bb; d += 22.5) { const b = at(d); if (!boxHit(b, placed, nodeC, W, H)) bb = b; }
        hit = { box: bb || at(0), lines, badge: true };
      }
      placed.push(hit.box);
      glabels.set(grp.key, hit);
    });
    yield;
    // 담보 이름 라벨(3.9): 우체국만, 우체국과 타사, 타사만 차례로, 큰 노드부터 오른쪽, 왼쪽, 위, 아래
    const rank = { only: 0, shared: 1, peer: 2 };
    const nCircles = sc.stds.map(si => { const p = npos.get(si); return [p.x, p.y, p.r]; }).concat(aCircles);
    const slabels = new Map();
    sc.stds.slice().sort((a, b) => (rank[sc.info.get(a).cls] - rank[sc.info.get(b).cls]) || (rad.get(b) - rad.get(a)) || (a - b)).forEach(si => {
      const p = npos.get(si);
      const nm = g.N[si].l;
      const w = textW(nm, 400), h = textLineH();
      const cands = [
        [p.x + p.r + 2, p.y - h / 2], [p.x - p.r - 2 - w, p.y - h / 2],
        [p.x - w / 2, p.y - p.r - 2 - h], [p.x - w / 2, p.y + p.r + 2],
      ];
      for (const [x0, y0] of cands) {
        const b = [x0, y0, x0 + w, y0 + h];
        // 번들 엣지 위에 얹힌 이름은 엣지 라벨처럼 읽히므로 선분과 겹치는 자리는 쓰지 않는다
        if (!boxHit(b, placed, nCircles, W, H) && !bundles.some(e => segHitsBox(e.x1, e.y1, e.x2, e.y2, b, e.w / 2 + 1))) { placed.push(b); slabels.set(si, b); break; }
      }
    });
    return { sc, jd, W, H, k, gap, anc, gpos, npos, bundles, glabels, slabels, ms: performance.now() - t0, fontsOk: fontsReady() };
  }

  function runSync(gen) {
    let r = gen.next();
    while (!r.done) r = gen.next();
    return r.value;
  }

  function layoutKey(g, c, W, H) {
    return `cover|${c.baseId}|${sceneTypes(g, c).join(',')}|${c.peerScope}|${W}|${H}`;
  }

  function layoutSync(g, c, W, H) {
    const key = layoutKey(g, c, W, H);
    if (layoutCache.has(key)) return layoutCache.get(key);
    const lay = runSync(layoutGen(g, c, W, H));
    if (lay.fontsOk) layoutCache.set(key, lay);
    return lay;
  }

  // 예열 전에 조건이 바뀌면 그 조건의 계산을 프레임당 8ms 이하로 나눠 실행한다(3.12)
  function layoutChunked(g, c, W, H, done) {
    const key = layoutKey(g, c, W, H);
    if (layoutCache.has(key)) { done(layoutCache.get(key)); return; }
    const ticket = ++net.pending;
    const gen = layoutGen(g, c, W, H);
    const step = () => {
      if (ticket !== net.pending) return;
      const t0 = performance.now();
      let r;
      do { r = gen.next(); } while (!r.done && performance.now() - t0 < 8);
      if (r.done) {
        if (r.value.fontsOk) layoutCache.set(key, r.value);
        done(r.value);
      } else requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  // 탭에 들어오면 기준 종형 다섯 x 비교 범위 셋을 지금 그래프 영역 크기로 미리 계산한다(지금 조건부터)
  function warmLayouts(W, H) {
    if (net.warmT || typeof requestIdleCallback !== 'function') return;
    const g = ensureGraph();
    const cur = App.ctx();
    const list = [];
    const bases = Object.keys(App.S['기준별'] || {});
    ['all', 'life', 'nonlife'].forEach(sc => bases.forEach(b => list.push(netCtxFor(b, sc))));
    list.sort((a, b) => (b.baseId === cur.baseId && b.peerScope === cur.peerScope) - (a.baseId === cur.baseId && a.peerScope === cur.peerScope));
    let gen = null, cc = null;
    const work = dl => {
      net.warmT = 0;
      if (net.W !== W || net.H !== H) return;
      while (dl.timeRemaining() > 2) {
        if (!gen) {
          while (list.length && layoutCache.has(layoutKey(g, list[0], W, H))) list.shift();
          if (!list.length) return;
          cc = list.shift();
          gen = layoutGen(g, cc, W, H);
        }
        const r = gen.next();
        if (r.done) {
          if (r.value.fontsOk) layoutCache.set(layoutKey(g, cc, W, H), r.value);
          gen = null;
        }
      }
      net.warmT = requestIdleCallback(work, { timeout: 2000 });
    };
    net.warmT = requestIdleCallback(work, { timeout: 2000 });
  }

  // ---------- 담보별 연결 그리기 ----------
  const f1 = v => Math.round(v * 100) / 100;
  const MARK_KEY = { sole: 'grMkSole', 'peer-rel': 'grMkPeerRel', 'ours-wide': 'grMkOursWide', 'ours-part': 'grMkOursPart', wait: 'grMkWait' };
  const stdNames = ids => ids.map(id => { const ni = ensureGraph().byId.get(id); return ni != null ? ensureGraph().N[ni].l : id; }).join(', ');

  function markLines(g, c, lay, si) {
    const sc = lay.sc, jd = lay.jd.per.get(si), it = sc.info.get(si);
    const out = [];
    jd.marks.forEach(m => {
      if (m === 'ours-wide' || m === 'ours-part') {
        const covs = txt.josa(stdNames(jd.cov.oursRel[1] || []), '으로');
        out.push(t(m === 'ours-wide' ? 'grMkOursWideTpl' : 'grMkOursPartTpl', { covs }));
      } else if (m === 'wait') {
        it.per.forEach(x => {
          const a = +(x.e.p['매핑검수대기급부수'] || 0), b = +(x.e.p['추출검수대기급부수'] || 0);
          const parts = [];
          if (a) parts.push(t('grWaitMapTpl', { n: fmt(a) }));
          if (b) parts.push(t('grWaitExtTpl', { n: fmt(b) }));
          if (parts.length) out.push(`${orgOf(x.code)} ${parts.join(', ')}`);
        });
      } else out.push(t(MARK_KEY[m]));
    });
    return out;
  }

  function verdictChips(lay, si) {
    const jd = lay.jd.per.get(si);
    if (!jd.cov) return [];
    return jd.cov.pv.filter(x => x.v).map(x => [x.v.kind, `${orgOf((txt.vinfo(x.peer) || {})['기관코드'])} ${App.cover.chipText(x.v)}`]);
  }

  // 표시 기호 뒤에는 무채색 배경 원을 두어 어두운 담보 원이나 굵은 테두리 위에서도 보이게 한다(3차 개선 8번)
  function markGlyph(m, r) {
    const d = r * 0.7071;
    const bg = (cx, cy, br) => `<circle class="gr-mk gr-mk-bg" cx="${cx}" cy="${cy}" r="${br}"/>`;
    if (m === 'sole' || m === 'peer-rel') {
      const cx = f1(d + 1), cy = f1(-d - 1), h = 4.24;
      return bg(cx, cy, 5.2) + `<path class="gr-mk gr-mk-${m}" d="M${cx} ${f1(cy - h)}L${f1(cx + h)} ${cy}L${cx} ${f1(cy + h)}L${f1(cx - h)} ${cy}Z"/>`;
    }
    if (m === 'ours-wide') return bg(f1(d + 1), f1(d + 1), 4.4) + `<circle class="gr-mk gr-mk-wide" cx="${f1(d + 1)}" cy="${f1(d + 1)}" r="3"/>`;
    if (m === 'ours-part') {
      const cx = f1(d + 1), cy = f1(d + 1);
      return bg(cx, cy, 4.4) + `<circle class="gr-mk gr-mk-part-o" cx="${cx}" cy="${cy}" r="3"/><path class="gr-mk gr-mk-part-f" d="M${cx} ${f1(cy - 3)}A3 3 0 0 0 ${cx} ${f1(cy + 3)}Z"/>`;
    }
    return '';
  }

  function svgTextLines(x, y, lines, anchor, cls) {
    return `<text class="${cls}" x="${f1(x)}" y="${f1(y)}" text-anchor="${anchor}">${lines.map((s, i) => `<tspan x="${f1(x)}" dy="${i === 0 ? 0 : NET_FS + 3}"${i === 0 ? ' class="gl-1"' : ''}>${esc(s)}</tspan>`).join('')}</text>`;
  }

  // 보유 비율 링 차트(8.1의 5번): 바탕 원과 12시부터 시계 방향으로 채운 호
  function ringSVG(R, f) {
    const bg = `<circle class="gr-ring-bg" r="${f1(R)}"/>`;
    if (!(f > 0)) return `<g class="gr-ring" aria-hidden="true">${bg}</g>`;
    if (f >= 1) return `<g class="gr-ring" aria-hidden="true">${bg}<circle class="gr-ring-fg" r="${f1(R)}"/></g>`;
    const a = 2 * Math.PI * f;
    const d = `M0 ${f1(-R)}A${f1(R)} ${f1(R)} 0 ${f > 0.5 ? 1 : 0} 1 ${f1(R * Math.sin(a))} ${f1(-R * Math.cos(a))}`;
    return `<g class="gr-ring" aria-hidden="true">${bg}<path class="gr-ring-fg" d="${d}"/></g>`;
  }

  function netSVG(g, c, lay) {
    const sc = lay.sc;
    const W = lay.W, H = lay.H;
    const domIdx = si => { const i = domOrder(g).indexOf(sc.info.get(si).dom); return i < 0 ? 4 : Math.min(i, 4); };
    const parts = [];
    parts.push(`<defs><pattern id="gr-hatch" patternUnits="userSpaceOnUse" width="5" height="5" patternTransform="rotate(135)"><line class="gr-hatch-l" x1="0" y1="0" x2="0" y2="5"/></pattern></defs>`);
    // 그룹 원
    parts.push('<g class="gr-l-groups">');
    sc.groups.forEach(grp => {
      const gg = lay.gpos.get(grp.key);
      const lines = groupLines(sc, grp);
      const domCnt = domCountText(g, grp.members);
      parts.push(`<circle class="gr-g gr-g-${grp.cls}" cx="${f1(gg.x)}" cy="${f1(gg.y)}" r="${f1(gg.R)}" data-gr-group="${esc(grp.key)}" data-gr-count="${grp.members.length}" data-aim="circle" data-tip-title="${esc(lines[0])}" data-tip-sub="${esc([lines[1], domCnt, t('grTipGroupHint')].filter(Boolean).join(' / '))}"/>`);
    });
    parts.push('</g>');
    // 번들 엣지
    parts.push('<g class="gr-l-edges">');
    lay.bundles.forEach(b => {
      parts.push(`<line class="gr-e gr-e-bundle" data-tip-title="${esc(t('grLgBundle'))}" x1="${f1(b.x1)}" y1="${f1(b.y1)}" x2="${f1(b.x2)}" y2="${f1(b.y2)}" stroke-width="${f1(b.w)}" data-gr-ekind="보유" data-gr-bundle="1" data-gr-s="${esc(lay.anc[b.slot].id)}" data-gr-t="${esc(b.key)}" data-gr-slot="${b.slot}"/>`);
    });
    parts.push('</g><g class="gr-l-hot"></g><g class="gr-l-xe"></g><g class="gr-l-ghost" aria-hidden="true"></g><g class="gr-l-cl" aria-hidden="true"></g>');
    // 표준담보 노드
    parts.push('<g class="gr-l-nodes">');
    sc.stds.forEach(si => {
      const p = lay.npos.get(si);
      const it = sc.info.get(si);
      const jd = lay.jd.per.get(si);
      const n = g.N[si];
      const grpName = groupLines(sc, sc.groupMap.get(it.key))[0];
      const chips = verdictChips(lay, si);
      const more = chips.length > 3 ? t('grTipMoreTpl', { n: fmt(chips.length - 3) }) : '';
      const benNote = it.per.map(x => t('grBenCntTpl', { org: orgOf(x.code), n: fmt(+(x.e.p['급부수'] || 0)) })).join(', ');
      // 타사 4개사 이상: 어느 타사가 보유했는지 위치로 드러나지 않으므로 보유 비율 링 차트와 툴팁 문장(8.1의 5번)
      const ringTx = sc.nPeer > 3 ? t('grRingTpl', { n: fmt(sc.nPeer), k: fmt(it.kp) }) : '';
      const sub = [it.dom, grpName, ringTx].concat(markLines(g, c, lay, si), [benNote, more]).filter(Boolean).join(' / ');
      const wait = jd.marks.includes('wait');
      parts.push(`<g class="gr-n gr-n-${it.cls}${wait ? ' is-wait' : ''}" style="--gr-sh:${(3 / p.r).toFixed(3)}" transform="translate(${f1(p.x)} ${f1(p.y)})" tabindex="-1" role="button" aria-label="${esc(n.l)}" data-gr-fk="n:${esc(n.id)}" data-gr-id="${esc(n.id)}" data-gr-idx="${si}" data-gr-kind="표준담보" data-gr-r="${f1(p.r)}" data-gr-group="${esc(it.key)}" data-gr-cls="${it.cls}" data-gr-mark="${jd.marks.join(' ')}" data-aim="circle" data-tip-title="${esc(n.l)}" data-tip-sub="${esc(sub)}"${chips.length ? ` data-tip-chips="${esc(JSON.stringify(chips.slice(0, 3)))}"` : ''}>`
        + `<circle class="gr-n-c" r="${f1(p.r)}" style="fill:var(--gr-dom-${domIdx(si)})"/>`
        + (sc.nPeer > 3 ? ringSVG(p.r + 2, it.kp / sc.nPeer) : '')
        + jd.marks.filter(m => m !== 'wait').map(m => markGlyph(m, p.r)).join('')
        + '</g>');
    });
    parts.push('</g>');
    // 앵커
    parts.push('<g class="gr-l-anchors">');
    lay.anc.forEach(a => {
      const vs = g.summary && g.summary['종형'] && g.summary['종형'][a.id];
      const held = g.heldBy.get(a.vi);
      const dc = vs && vs['보장분야별'] ? domOrder(g).map(d => (vs['보장분야별']['CAT:' + d] ? `${d} ${fmt(vs['보장분야별']['CAT:' + d])}` : '')).filter(Boolean).join(', ') : '';
      const sub = [orgOf(a.code), fullVarName(g, a.vi), t('grAnchorHeldTpl', { n: fmt(held ? held.size : 0) }), dc].filter(Boolean).join(' / ');
      parts.push(`<g class="gr-a${a.slot === 0 ? ' is-base' : ''}" transform="translate(${f1(a.x)} ${f1(a.y)})" tabindex="-1" role="button" aria-label="${esc(fullVarName(g, a.vi))}" data-gr-fk="a:${esc(a.key)}" data-gr-slot="${a.slot}" data-gr-id="${esc(a.id)}" data-gr-idx="${a.vi}" data-gr-kind="종형" data-gr-r="${f1(a.r)}" data-gr-akey="${esc(a.key)}" data-aim="circle" data-tip-title="${esc(fullVarName(g, a.vi))}" data-tip-sub="${esc(sub)}"><circle class="gr-a-o" r="${f1(a.r + 4)}"/><circle class="gr-a-c" r="${f1(a.r)}"/></g>`);
    });
    parts.push('</g><g class="gr-l-exp"></g>');
    // 라벨
    parts.push('<g class="gr-l-labels">');
    lay.anc.forEach(a => {
      const b = a.box;
      const x = a.slot === 0 ? (b[0] + b[2]) / 2 : b[0] + 2;   // 왼쪽으로 옮긴 라벨도 상자 왼쪽에서 시작한다
      parts.push(`<g class="gr-lb gr-lb-a" data-gr-lb="anchor" data-gr-lbox="${[b[0], b[1], b[2], b[3]].map(f1).join(',')}">${svgTextLines(x, b[1] + textAsc(), a.lines, a.slot === 0 ? 'middle' : 'start', 'gr-tx')}</g>`);
    });
    sc.groups.forEach(grp => {
      const gl = lay.glabels.get(grp.key);
      const b = gl.box;
      if (gl.badge) {
        parts.push(`<g class="gr-lb gr-lb-badge" tabindex="-1" role="button" aria-label="${esc(gl.lines.join(', '))}" data-gr-fk="g:${esc(grp.key)}" data-gr-lb="badge" data-gr-glabel="${esc(grp.key)}" data-gr-lbox="${b.map(f1).join(',')}" data-aim="rect" data-tip-title="${esc(gl.lines[0])}" data-tip-sub="${esc(gl.lines[1])}"><rect x="${f1(b[0])}" y="${f1(b[1])}" width="${f1(b[2] - b[0])}" height="${f1(b[3] - b[1])}"/><text class="gr-tx" x="${f1((b[0] + b[2]) / 2)}" y="${f1(b[1] + 1 + textAsc())}" text-anchor="middle">${fmt(grp.members.length)}</text></g>`);
        return;
      }
      const lead = gl.lead ? `<line class="gr-lead" x1="${f1(gl.lead[0])}" y1="${f1(gl.lead[1])}" x2="${f1(gl.lead[2])}" y2="${f1(gl.lead[3])}"/>` : '';
      parts.push(`${lead}<g class="gr-lb gr-lb-g gr-lb-g-${grp.cls}" tabindex="-1" role="button" aria-label="${esc(gl.lines.join(', '))}" data-gr-fk="g:${esc(grp.key)}" data-gr-lb="group" data-gr-glabel="${esc(grp.key)}" data-gr-lbox="${b.map(f1).join(',')}" data-aim="rect" data-tip-title="${esc(gl.lines[0])}" data-tip-sub="${esc([gl.lines[1], domCountText(g, grp.members), t('grTipGroupHint')].filter(Boolean).join(' / '))}"><rect class="gr-lb-hit" rx="3" x="${f1(b[0] - 3)}" y="${f1(b[1] - 2)}" width="${f1(b[2] - b[0] + 6)}" height="${f1(b[3] - b[1] + 4)}"/>${svgTextLines(b[0] + 2, b[1] + textAsc(), gl.lines, 'start', 'gr-tx')}</g>`);
    });
    lay.slabels.forEach((b, si) => {
      parts.push(`<text class="gr-tx gr-lb-s" data-gr-lb="std" data-gr-for="${esc(g.N[si].id)}" data-gr-lbox="${b.map(f1).join(',')}" x="${f1(b[0])}" y="${f1(b[1] + textAsc())}">${esc(g.N[si].l)}</text>`);
    });
    parts.push('</g><g class="gr-l-cb" aria-hidden="true"></g><g class="gr-l-dom" aria-hidden="true"></g>');
    return `<svg class="gr-net-svg" id="gr-net-svg" xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc(t('grNetAria'))}" data-gr-w="${W}" data-gr-h="${H}" data-gr-k="${f1(lay.k)}" data-gr-ms="${f1(lay.ms)}">${parts.join('')}</svg>`;
  }

  function domCountText(g, members) {
    const cnt = new Map();
    members.forEach(si => { const d = domOf(g, si); cnt.set(d, (cnt.get(d) || 0) + 1); });
    return domOrder(g).filter(d => cnt.get(d)).map(d => `${d} ${fmt(cnt.get(d))}`).join(', ');
  }

  // 그래프 영역 크기: 가운데 영역(#z-center)에서 탐색 경로 행을 뺀 폭과 높이(3.1)
  function netArea(host) {
    const zc = document.getElementById('z-center');
    if (!zc || !host) return [0, 0];
    const cs = getComputedStyle(zc);
    const W = Math.floor(host.clientWidth);
    const H = Math.floor(zc.getBoundingClientRect().bottom - parseFloat(cs.paddingBottom) - host.getBoundingClientRect().top);
    return [W, H];
  }

  function netRelEdges(g, sc, si) {
    const out = [];
    (g.stdRels.get(si) || []).forEach(rl => { if (sc.info.has(rl.other)) out.push({ e: g.E[rl.e], other: rl.other }); });
    return out;
  }

  // 근거 경로(5.3): 덮는 담보까지 바로 이어지는 담보 관계 엣지, 없으면 화면에 있는 중간 담보 하나를 거치는 경로
  function evidenceEdges(g, lay, si) {
    const sc = lay.sc, jd = lay.jd.per.get(si);
    if (!jd || !jd.cov) return [];
    let targets = [];
    if (jd.marks.includes('ours-wide') || jd.marks.includes('ours-part')) targets = jd.cov.oursRel[1] || [];
    else if (jd.marks.includes('peer-rel')) {
      jd.cov.pv.forEach(x => { if (x.v && x.v.cause === CAUSE_REL) { const pr = jd.cov.peerRel(x.peer); if (pr) targets = targets.concat(pr[1] || []); } });
    }
    const out = new Set();
    targets.forEach(id => {
      const ti = g.byId.get(id);
      if (ti == null || !sc.info.has(ti)) return;
      const direct = (g.stdRels.get(si) || []).find(rl => rl.other === ti);
      if (direct) { out.add(direct.e); return; }
      for (const rl of (g.stdRels.get(si) || [])) {
        if (!sc.info.has(rl.other)) continue;
        const second = (g.stdRels.get(rl.other) || []).find(r2 => r2.other === ti);
        if (second) { out.add(rl.e); out.add(second.e); break; }
      }
    });
    return Array.from(out).map(ei => g.E[ei]);
  }

  function lineBetween(p, q, rp, rq) {
    const dx = q.x - p.x, dy = q.y - p.y, d = Math.hypot(dx, dy) || 1;
    const ux = dx / d, uy = dy / d;
    return [p.x + ux * rp, p.y + uy * rp, q.x - ux * rq, q.y - uy * rq];
  }

  function hotEdgesHTML(g, lay, focus) {
    if (!focus) return '';
    const sc = lay.sc;
    const out = [];
    const heldLine = (slot, si) => {
      const a = lay.anc[slot], p = lay.npos.get(si);
      const [x1, y1, x2, y2] = lineBetween(a, p, a.r, p.r);
      const he = g.heldBy.get(a.vi) && g.heldBy.get(a.vi).get(si);
      out.push(`<line class="gr-e gr-e-held" x1="${f1(x1)}" y1="${f1(y1)}" x2="${f1(x2)}" y2="${f1(y2)}" data-gr-ekind="보유" data-gr-s="${esc(a.id)}" data-gr-t="${esc(g.N[si].id)}"${he ? ` data-gr-key="e:${he.i}"` : ''} data-tip-title="${esc(t('grLgHeldOne'))}"/>`);
    };
    const relLine = e => {
      const p = lay.npos.get(e.s), q = lay.npos.get(e.t);
      if (!p || !q) return;
      const [x1, y1, x2, y2] = lineBetween(p, q, p.r, q.r);
      const kind = e.p['관계'] === '통합' ? 'uni' : 'inc';
      out.push(`<line class="gr-e gr-e-rel gr-e-rel-${kind}" x1="${f1(x1)}" y1="${f1(y1)}" x2="${f1(x2)}" y2="${f1(y2)}" data-gr-ekind="담보 관계" data-gr-s="${esc(g.N[e.s].id)}" data-gr-t="${esc(g.N[e.t].id)}" data-gr-key="e:${e.i}" data-tip-title="${esc(kind === 'uni' ? t('grLgRelUni') : t('grLgRelInc'))}"/>`);
    };
    if (focus.t === 'std') {
      const it = sc.info.get(focus.si);
      if (!it) return '';
      // 펼친 담보는 종형에서 특약, 급부를 거쳐 담보로 가는 엣지가 보유를 보이므로 개별 보유 엣지를 겹쳐 그리지 않는다
      if (!(net.ex && net.ex.si === focus.si)) it.slots.forEach(slot => heldLine(slot, focus.si));
      const seen = new Set();
      netRelEdges(g, sc, focus.si).forEach(({ e }) => { seen.add(e.i); relLine(e); });
      evidenceEdges(g, lay, focus.si).forEach(e => { if (!seen.has(e.i)) { seen.add(e.i); relLine(e); } });
    } else if (focus.t === 'anchor') {
      sc.stds.forEach(si => { if (sc.info.get(si).slots.includes(focus.slot)) heldLine(focus.slot, si); });
      // 타사 4개사 이상은 기본 화면에 기준 종형의 번들 엣지만 있으므로, 타사 앵커를 호버하면 그 타사의 번들 엣지를 그린다(8.1의 4번)
      if (sc.nPeer > 3 && focus.slot !== 0) {
        const a = lay.anc[focus.slot];
        sc.groups.forEach(grp => {
          const n = grp.members.filter(si => sc.info.get(si).slots.includes(focus.slot)).length;
          if (!n) return;
          const gg = lay.gpos.get(grp.key);
          const [x1, y1, x2, y2] = lineBetween(a, gg, a.r, gg.R);
          out.push(`<line class="gr-e gr-e-bundle is-keep" stroke-width="${f1(Math.min(6, 0.6 + 0.18 * n))}" x1="${f1(x1)}" y1="${f1(y1)}" x2="${f1(x2)}" y2="${f1(y2)}" data-gr-ekind="보유" data-gr-s="${esc(a.id)}" data-gr-t="${esc(grp.key)}" data-tip-title="${esc(t('grLgBundle'))}"/>`);
        });
      }
    }
    return out.join('');
  }

  // 그룹을 호버하거나 선택하면 그룹 안 보장 대분류 구역마다 "대분류 n" 을 그 구역 쪽 원 바깥에 표시한다(명암만으로 구분하기 어려워서, 비평 2번).
  // 선택한 그룹은 번호 상자보다 먼저 둔 칩(calloutPlan 의 dom)을 그대로 쓰고, 호버한 그룹은 보이는 담보 이름과 번호 상자, 지시선을 피해 둔다.
  // 이름은 무채색 칩(굵은 글자와 배경)으로 담보 이름과 구분한다(3차 개선 9번). 자리가 없어도 칩을 빼지 않는다(요청 43 3번)
  function domZoneHTML(g, lay, key, plan) {
    const res = plan && plan.domKey === key && plan.dom ? plan.dom : placeDomChips(g, lay, key, plan, !plan);
    return res.items.map(z => `<g class="gr-dz" data-gr-lb="dom" data-gr-lbox="${z.box.map(f1).join(',')}"><rect rx="3" x="${f1(z.box[0])}" y="${f1(z.box[1])}" width="${f1(z.box[2] - z.box[0])}" height="${f1(z.box[3] - z.box[1])}"/><text class="gr-tx" x="${f1(z.box[0] + z.px)}" y="${f1(z.box[1] + z.py + textAsc())}">${esc(z.tx)}</text></g>`).join('');
  }

  // 강조할 노드와 앵커, 그룹(호버, 선택, 필터)
  function focusSets(g, lay, focus) {
    const sc = lay.sc;
    const nodes = new Set(), anchors = new Set(), groups = new Set();
    if (focus.t === 'std') {
      const it = sc.info.get(focus.si);
      if (!it) return null;
      nodes.add(focus.si);
      it.slots.forEach(s => anchors.add(s));
      groups.add(it.key);
      netRelEdges(g, sc, focus.si).forEach(({ other }) => nodes.add(other));
      evidenceEdges(g, lay, focus.si).forEach(e => { nodes.add(e.s); nodes.add(e.t); });
    } else if (focus.t === 'anchor') {
      anchors.add(focus.slot);
      sc.stds.forEach(si => { if (sc.info.get(si).slots.includes(focus.slot)) { nodes.add(si); groups.add(sc.info.get(si).key); } });
    } else if (focus.t === 'group') {
      groups.add(focus.key);
      (sc.groupMap.get(focus.key) || { members: [] }).members.forEach(si => nodes.add(si));
      const grp = sc.groupMap.get(focus.key);
      if (grp) (grp.slots || []).forEach(s => anchors.add(s));
    }
    return { nodes, anchors, groups };
  }

  function filterSet(g, lay) {
    const f = state.filter;
    if (!f) return null;
    const sc = lay.sc;
    const out = new Set();
    sc.stds.forEach(si => {
      const it = sc.info.get(si);
      if (f.startsWith('f:') && lay.jd.per.get(si).hits.has(f.slice(2))) out.add(si);
      else if (f.startsWith('cls:') && it.cls === f.slice(4)) out.add(si);
      else if (f.startsWith('dom:') && it.dom === f.slice(4)) out.add(si);
    });
    return out;
  }

  // ---------- 대상 담보 번호(3차 개선 3번, 요청 43 1~3번) ----------
  // 그룹을 선택했거나 필터를 켰을 때 대상 담보를 빠짐없이 보인다. 노드마다 번호 상자를 그룹 원 둘레 바깥에 두고 지시선으로 잇고,
  // 상세 패널에 같은 번호의 목록을 보인다. 번호 차례는 상세 패널의 목록 차례(그룹 차례, 보장 대분류 차례, 담보 차례)와 같다.
  // 대상이 적을 때의 이름표 방식은 기준 해상도에서 이름표가 겹치지 않게 들어가지 않는 상태가 있어 번호 방식 하나로 정리했다(요청 43 2번).
  // 그룹 선택이면 보장 대분류 집계 칩도 함께 두고, 번호 상자와 지시선과 칩이 서로 겹치지 않게 한다(요청 43 3번)
  const CLS_KEY = { only: 'grClsOnly', shared: 'grClsShared', peer: 'grClsPeer' };
  function domSorted(g, sis) {
    const doms = domOrder(g);
    return sis.slice().sort((a, b) => {
      const da = doms.indexOf(domOf(g, a)), db = doms.indexOf(domOf(g, b));
      return (da < 0 ? 99 : da) - (db < 0 ? 99 : db) || a - b;
    });
  }
  function calloutTarget(g, lay) {
    const sc = lay.sc;
    if (state.selStd != null && sc.info.has(state.selStd)) return null;
    if (state.selGroup && sc.groupMap.has(state.selGroup)) return { kind: 'group', key: state.selGroup, list: domSorted(g, sc.groupMap.get(state.selGroup).members) };
    const flt = filterSet(g, lay);
    if (!flt || !flt.size) return null;
    const list = [];
    sc.groups.forEach(grp => { list.push(...domSorted(g, grp.members.filter(si => flt.has(si)))); });
    return { kind: 'flt', f: state.filter, list };
  }
  function calloutPlan(g, lay, tg) {
    const ck = `${tg.kind}|${tg.key || tg.f}|${tg.list.join(',')}`;
    if (net.call && net.call.lay === lay && net.call.k === ck) return net.call.p;
    const t0 = performance.now();
    // 배치 차례 몇 가지(원 둘레 차례, 자리 후보가 적은 것 먼저, 안쪽 노드 먼저, 바깥 노드 먼저, 그 반대, 그룹 차례 반대)와 집계 칩을
    // 나중에 둘지 먼저 둘지를 바꿔 보고, 자리를 못 찾은 수(misses)가 가장 적고 지시선이 가장 짧은 배치를 고른다.
    // 모두 자리를 찾은 배치가 나오면 거기서 멈춘다(요청 43 1, 3번)
    const multi = new Set(tg.list.map(si => lay.sc.info.get(si).key)).size > 1;
    const variants = [['spread', false, false], ['mrv', false, false]];
    if (tg.kind === 'group') variants.push(['spread', true, false], ['mrv', true, false]);
    if (multi) variants.push(['mrv', false, true], ['spread', false, true]);
    const preps = new Map();
    let p = null;
    for (const [order, chipsFirst, grpRev] of variants) {
      const pre = chipsFirst ? placeDomChips(g, lay, tg.key, null, false) : null;
      const pk = chipsFirst ? 'c' : 'n';
      if (!preps.has(pk)) preps.set(pk, prepCallouts(g, lay, tg.list, pre ? pre.items.map(z => z.box) : []));
      const q = placeCallouts(preps.get(pk), order, grpRev);
      q.dom = tg.kind === 'group' ? (pre || placeDomChips(g, lay, tg.key, q, false)) : null;
      q.domKey = q.dom ? tg.key : null;
      q.total = q.misses + (q.dom ? q.dom.misses : 0);
      if (!p || q.total < p.total || (q.total === p.total && q.leadLen < p.leadLen - 0.5)) p = q;
      if (!p.total) break;
    }
    p.ms = performance.now() - t0;
    p.k = ck;
    net.call = { lay, k: ck, p };
    return p;
  }
  // 이름표와 번호 상자가 피할 것(요청 43 1번): 앵커 라벨, 그룹 라벨(버튼 테두리까지), 보장 대분류 집계 칩, 그룹 원, 앵커 원,
  // 모든 담보 노드 원(자기 노드 포함, 표시 기호 자리까지), 번들 엣지와 그룹 라벨 지시선
  function callObstacles(lay, extra, avoidStd) {
    const grow = (b, d) => [b[0] - d, b[1] - d, b[2] + d, b[3] + d];
    const boxes = lay.anc.map(a => grow(a.box, 1.5)).concat(Array.from(lay.glabels.values()).map(gl => grow(gl.box, 3.5)), (extra || []).map(b => grow(b, 1.5)),
      avoidStd ? Array.from(lay.slabels.values()) : []);
    const groups = Array.from(lay.gpos.entries()).map(([key, v]) => [v.x, v.y, v.R + 2, key]);
    const anchors = lay.anc.map(a => [a.x, a.y, a.r + 5]);
    const nodes = Array.from(lay.npos.values()).map(p => [p.x, p.y, p.r + 1.5]);
    const segs = lay.bundles.map(b => [b.x1, b.y1, b.x2, b.y2, b.w / 2 + 1]);
    lay.glabels.forEach(gl => { if (gl.lead) segs.push([gl.lead[0], gl.lead[1], gl.lead[2], gl.lead[3], 1]); });
    return { boxes, groups, anchors, nodes, segs };
  }
  const CALL_EDGE = 2, CALL_EXT_MAX = 216;
  const ovBox = (b, q) => b[0] < q[2] && q[0] < b[2] && b[1] < q[3] && q[1] < b[3];
  const hitCirc = (b, x, y, r) => { const cx = Math.min(Math.max(x, b[0]), b[2]), cy = Math.min(Math.max(y, b[1]), b[3]); return (cx - x) * (cx - x) + (cy - y) * (cy - y) < r * r; };
  // 상자 자리: 노드, 앵커, 라벨, 칩, 앞서 둔 상자와 지시선은 늘 피한다. tier 0 은 모든 그룹 원과 번들 엣지 밖,
  // tier 1 은 다른 그룹 원 안의 빈자리와 번들 엣지 위도 허용, tier 2 는 자기 그룹 원 안의 빈자리도 허용
  function callBoxFree(b, ownKey, ob, placed, leads, tier, W, H) {
    if (b[0] < CALL_EDGE || b[1] < CALL_EDGE || b[2] > W - CALL_EDGE || b[3] > H - CALL_EDGE) return false;
    for (const q of ob.boxes) if (ovBox(b, q)) return false;
    for (const q of placed) if (ovBox(b, q)) return false;
    for (const [x, y, r] of ob.nodes) if (hitCirc(b, x, y, r)) return false;
    for (const [x, y, r] of ob.anchors) if (hitCirc(b, x, y, r)) return false;
    for (const l of leads) if (segHitsBox(l[0], l[1], l[2], l[3], b, 1)) return false;
    if (tier < 2) for (const [x, y, r, key] of ob.groups) if ((tier === 0 || key === ownKey) && hitCirc(b, x, y, r)) return false;
    if (tier === 0) for (const s of ob.segs) if (segHitsBox(s[0], s[1], s[2], s[3], b, s[4])) return false;
    return true;
  }
  // 지시선: 라벨, 칩, 다른 상자는 늘 지나지 않는다. tier 0 은 자기 그룹이 아닌 그룹 원, 앵커, 앞서 둔 지시선과도 엇갈리지 않는다
  function callLeadFree(ln, ownKey, ob, placed, leads, tier) {
    for (const q of ob.boxes) if (segHitsBox(ln[0], ln[1], ln[2], ln[3], q, 0)) return false;
    for (const q of placed) if (segHitsBox(ln[0], ln[1], ln[2], ln[3], q, 0)) return false;
    if (tier > 0) return true;
    const a = [ln[0], ln[1]], b = [ln[2], ln[3]];
    if (ob.groups.some(([x, y, r, key]) => key !== ownKey && segCircleDist(a, b, [x, y]) < r - 2)) return false;
    if (ob.anchors.some(([x, y, r]) => segCircleDist(a, b, [x, y]) < r)) return false;
    return !leads.some(q => segX(a, b, [q[0], q[1]], [q[2], q[3]]));
  }
  // 둘 자리가 없을 때의 겹침 수(가장 적은 후보에 두고 misses 로 센다)
  function callBoxCost(b, ob, placed, leads, W, H) {
    let n = 0;
    if (b[0] < CALL_EDGE || b[1] < CALL_EDGE || b[2] > W - CALL_EDGE || b[3] > H - CALL_EDGE) n += 100;
    ob.boxes.concat(placed).forEach(q => { if (ovBox(b, q)) n += 1; });
    ob.nodes.concat(ob.anchors).forEach(([x, y, r]) => { if (hitCirc(b, x, y, r)) n += 1; });
    leads.forEach(l => { if (segHitsBox(l[0], l[1], l[2], l[3], b, 1)) n += 1; });
    return n;
  }
  // 원(중심 cx, cy, 반지름 R) 바깥에서 각도 th0 쪽부터 둘레 전체와 더 먼 자리까지의 상자 후보(가까운 차례). 상자의 원 쪽 변이 그 점에 닿는다
  function ringCands(cx, cy, R, th0, w, h, extMax, extStep, angStep) {
    const out = [];
    const nk = Math.ceil(Math.PI / angStep);
    for (let ext = 0; ext <= extMax; ext += extStep) {
      for (let k = 0; k <= 2 * nk; k++) {
        const da = (k % 2 ? 1 : -1) * Math.ceil(k / 2) * angStep;
        const th = th0 + da, ux = Math.cos(th), uy = Math.sin(th);
        const px = cx + ux * (R + ext), py = cy + uy * (R + ext);
        const bx = px - w / 2 + ux * w / 2, by = py - h / 2 + uy * h / 2;
        out.push([ext + Math.abs(da) * (R + ext) * 0.6, [bx, by, bx + w, by + h]]);
      }
    }
    return out.sort((a, b) => a[0] - b[0]).map(c => c[1]);
  }
  function groupedTargets(lay, list) {
    const by = new Map();
    list.forEach((si, i) => {
      const key = lay.sc.info.get(si).key;
      if (!by.has(key)) by.set(key, []);
      by.get(key).push({ si, num: i + 1 });
    });
    return by;
  }
  // 번호 상자 후보와 고정 장애물(라벨, 칩, 노드, 앵커, 그룹 원, 번들 엣지)에 대한 판정은 한 번만 계산해 두고,
  // 배치 차례를 바꿔 볼 때는 앞서 둔 상자와 지시선만 다시 본다(요청 43 1번)
  function prepCallouts(g, lay, list, extra) {
    const ob = callObstacles(lay, extra, false);
    const W = lay.W, H = lay.H, h = textLineH() + 4;
    ob.h = h;
    const staticTier = (b, key) => {
      if (b[0] < CALL_EDGE || b[1] < CALL_EDGE || b[2] > W - CALL_EDGE || b[3] > H - CALL_EDGE) return 3;
      for (const q of ob.boxes) if (ovBox(b, q)) return 3;
      for (const [x, y, r] of ob.nodes) if (hitCirc(b, x, y, r)) return 3;
      for (const [x, y, r] of ob.anchors) if (hitCirc(b, x, y, r)) return 3;
      let own = false, other = false;
      for (const [x, y, r, k] of ob.groups) if (hitCirc(b, x, y, r)) { if (k === key) own = true; else other = true; }
      if (own) return 2;
      if (other || ob.segs.some(sg => segHitsBox(sg[0], sg[1], sg[2], sg[3], b, sg[4]))) return 1;
      return 0;
    };
    const groups = [];
    for (const [key, its0] of groupedTargets(lay, list)) {
      const gg = lay.gpos.get(key);
      const its = its0.map(it => {
        const p = lay.npos.get(it.si);
        const ang = Math.hypot(p.x - gg.x, p.y - gg.y) < 1 ? -Math.PI / 2 : Math.atan2(p.y - gg.y, p.x - gg.x);
        return Object.assign({}, it, { p, ang, key, w: Math.max(h, textW(String(it.num), 700) + 10), dist: Math.hypot(p.x - gg.x, p.y - gg.y) });
      });
      const rr = gg.R + 4;
      const wMax = Math.max(...its.map(it => it.w));
      const spread = circSpread(its.map(it => [it.si, ang2t(it.ang)]), 2 * Math.PI * (rr + h / 2), wMax + 3);
      its.sort((a, b) => spread.get(a.si)[0] - spread.get(b.si)[0]);
      its.forEach(it => {
        const leadOf = b => {
          const e = clipToBox((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, (b[2] - b[0]) / 2 + 1, (b[3] - b[1]) / 2 + 1, it.p.x, it.p.y);
          const dx = e[0] - it.p.x, dy = e[1] - it.p.y, d = Math.hypot(dx, dy) || 1;
          return [it.p.x + dx / d * (it.p.r + 1), it.p.y + dy / d * (it.p.r + 1), e[0], e[1]];
        };
        const extMax = list.length > 24 ? 340 : CALL_EXT_MAX;
        const extStep = list.length > 24 ? 7 : 8;
        it.all = ringCands(gg.x, gg.y, rr, 2 * Math.PI * spread.get(it.si)[0], it.w, h, extMax, extStep, 0.06)
          .concat(ringCands(it.p.x, it.p.y, (it.p.cr || it.p.r) + 3, it.ang, it.w, h, 36, 6, 0.25));
        it.leadOf = leadOf;
        it.cands = [];
        for (const b of it.all) {
          const tb = staticTier(b, key);
          if (tb > 2) continue;
          const ln = leadOf(b);
          if (ob.boxes.some(q => segHitsBox(ln[0], ln[1], ln[2], ln[3], q, 0))) continue;
          const a = [ln[0], ln[1]], c = [ln[2], ln[3]];
          const l0 = !ob.groups.some(([x, y, r, k]) => k !== key && segCircleDist(a, c, [x, y]) < r - 2) && !ob.anchors.some(([x, y, r]) => segCircleDist(a, c, [x, y]) < r);
          it.cands.push({ b, ln, tb, l0 });
        }
      });
      groups.push({ key, its });
    }
    return { ob, W, H, groups };
  }
  // 번호 상자 자리 찾기(요청 43 1번). order: spread(원 둘레 차례), mrv(남은 후보가 가장 적은 항목을 매 단계 먼저), cons(초기 후보 적은 순),
  // inner, outer, rev. grpRev 는 그룹 차례를 거꾸로(필터처럼 여러 그룹일 때). 상자는 tier 0(그룹 원과 번들 엣지 밖)부터, 지시선은
  // tier 0(다른 그룹 원, 앵커, 다른 지시선과 엇갈리지 않음)부터 찾고, 라벨, 칩, 노드, 앵커, 다른 상자와 지시선은 어느 tier 에서도 피한다
  function placeCallouts(prep, order, grpRev) {
    const { ob, W, H } = prep;
    const items = [], placed = [], leads = [], missed = [];
    const tiers = [[0, 0], [0, 1], [1, 1], [2, 1]];
    const conflict = (b1, l1, b2, l2) => ovBox(b1, b2) || segHitsBox(l1[0], l1[1], l1[2], l1[3], b2, 1) || segHitsBox(l2[0], l2[1], l2[2], l2[3], b1, 0);
    const fineCands = it => {
      const out = [], maxR = Math.hypot(W, H), nk = Math.ceil(Math.PI / 0.02), hh = ob.h || 20;
      for (let rad = 6; rad <= maxR; rad += 6) {
        for (let k = 0; k <= 2 * nk; k++) {
          const da = (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 0.02;
          const th = it.ang + da, ux = Math.cos(th), uy = Math.sin(th);
          const px = it.p.x + ux * (it.p.r + rad), py = it.p.y + uy * (it.p.r + rad);
          const bx = px - it.w / 2 + ux * it.w / 2, by = py - hh / 2 + uy * hh / 2;
          const b = [bx, by, bx + it.w, by + hh];
          if (!callBoxFree(b, it.key, ob, [], [], 2, W, H)) continue;
          const ln = it.leadOf(b);
          if (!ob.boxes.some(q => segHitsBox(ln[0], ln[1], ln[2], ln[3], q, 0))) out.push({ b, ln });
        }
      }
      return out;
    };
    const gs = grpRev ? prep.groups.slice().reverse() : prep.groups;
    let pool = [];
    if (order === 'cons' || order === 'mrv') pool = gs.flatMap(gr => gr.its).sort((a, b) => a.cands.length - b.cands.length || a.num - b.num);
    else gs.forEach(gr => {
      const its = gr.its.slice();
      if (order === 'rev') its.reverse();
      else if (order === 'inner') its.sort((a, b) => a.dist - b.dist || a.si - b.si);
      else if (order === 'outer') its.sort((a, b) => b.dist - a.dist || a.si - b.si);
      pool.push(...its);
    });
    const work = pool.map((it, idx) => ({ it, idx, rem: it.cands.slice(), cross: new Uint8Array(it.cands.length) }));
    const strangles = (B, L) => {
      for (let i = 0; i < work.length; i++) {
        const w = work[i];
        if (!w.rem.length) continue;
        let ok = false;
        for (let j = 0; j < w.rem.length; j++) {
          const wc = w.rem[j];
          if (!conflict(wc.b, wc.ln, B, L)) { ok = true; break; }
        }
        if (!ok) return true;
      }
      return false;
    };
    while (work.length) {
      let wi = 0;
      if (order === 'mrv' && work.length > 1) {
        let bRem = Infinity, bT0 = Infinity;
        for (let i = 0; i < work.length; i++) {
          const w = work[i], nRem = w.rem.length;
          if (nRem > bRem) continue;
          let nT0 = 0;
          for (let j = 0; j < nRem; j++) if (w.rem[j].tb === 0 && w.rem[j].l0 && !w.cross[j]) nT0++;
          if (nRem < bRem || nT0 < bT0) { bRem = nRem; bT0 = nT0; wi = i; if (bRem === 0) break; }
        }
      }
      const cur = work.splice(wi, 1)[0];
      const it = cur.it;
      let hit = null;
      for (const safe of [true, false]) {
        for (const [tb, tl] of tiers) {
          for (let j = 0; j < cur.rem.length; j++) {
            const c = cur.rem[j];
            if (c.tb > tb || (tl === 0 && (!c.l0 || cur.cross[j]))) continue;
            if (safe && strangles(c.b, c.ln)) continue;
            hit = { box: c.b, lead: c.ln };
            break;
          }
          if (hit) break;
        }
        if (hit) break;
      }
      if (!hit) { missed.push(it); continue; }
      const B = hit.box, L = hit.lead, la = [L[0], L[1]], lc = [L[2], L[3]];
      placed.push(B); leads.push(L);
      items.push({ si: it.si, num: it.num, box: B, lead: L, ref: it });
      for (let i = 0; i < work.length; i++) {
        const w = work[i], nr = [], nc = [];
        for (let j = 0; j < w.rem.length; j++) {
          const c = w.rem[j];
          if (conflict(c.b, c.ln, B, L)) continue;
          let cr = w.cross[j];
          if (!cr && c.l0 && segX([c.ln[0], c.ln[1]], [c.ln[2], c.ln[3]], la, lc)) cr = 1;
          nr.push(c); nc.push(cr);
        }
        w.rem = nr; w.cross = Uint8Array.from(nc);
      }
    }
    // 기본 루프에서 빠진 항목은 세밀한 각도 후보와 1단계 자리 양보(이미 둔 상자 하나를 다른 빈자리로 옮김)로 채운다
    let misses = 0;
    for (const it of missed) {
      let hit = null;
      const fc = fineCands(it);
      for (const c of fc) {
        let bad = false;
        for (let q = 0; q < placed.length; q++) if (conflict(c.b, c.ln, placed[q], leads[q])) { bad = true; break; }
        if (!bad) { hit = { box: c.b, lead: c.ln }; break; }
      }
      if (!hit) {
        const poolC = it.cands.concat(fc);
        for (let ci = 0; ci < poolC.length && !hit; ci++) {
          const c = poolC[ci];
          let blk = -1, cnt = 0;
          for (let q = 0; q < placed.length; q++) if (conflict(c.b, c.ln, placed[q], leads[q])) { blk = q; if (++cnt > 1) break; }
          if (cnt !== 1) continue;
          const victim = items[blk].ref;
          const vPool = victim.cands.length ? victim.cands : fineCands(victim);
          for (const vc of vPool) {
            if (conflict(vc.b, vc.ln, c.b, c.ln)) continue;
            let ok = true;
            for (let q = 0; q < placed.length; q++) if (q !== blk && conflict(vc.b, vc.ln, placed[q], leads[q])) { ok = false; break; }
            if (ok) {
              placed[blk] = vc.b; leads[blk] = vc.ln; items[blk].box = vc.b; items[blk].lead = vc.ln;
              hit = { box: c.b, lead: c.ln };
              break;
            }
          }
        }
      }
      if (!hit) {
        misses += 1;
        let bv = Infinity;
        for (const b of it.all) {
          const ln = it.leadOf(b);
          const v = callBoxCost(b, ob, placed, leads, W, H) + ob.boxes.concat(placed).reduce((n, q) => n + (segHitsBox(ln[0], ln[1], ln[2], ln[3], q, 0) ? 1 : 0), 0);
          if (v < bv) { bv = v; hit = { box: b, lead: ln }; if (!v) break; }
        }
      }
      placed.push(hit.box); leads.push(hit.lead);
      items.push({ si: it.si, num: it.num, box: hit.box, lead: hit.lead, ref: it });
    }
    items.sort((a, b) => a.num - b.num);
    const leadLen = items.reduce((s, it) => s + Math.hypot(it.lead[2] - it.lead[0], it.lead[3] - it.lead[1]), 0);
    return { mode: 'num', items, misses, leadLen };
  }
  const ang2t = a => ((a / (2 * Math.PI)) % 1 + 1) % 1;
  // 그룹의 보장 대분류 집계 칩(요청 43 3번): 대분류마다 하나. 그 구역 쪽 원 바깥에서 시작해 원 둘레 전체와 더 먼 자리까지 찾고,
  // 그래도 자리가 없으면 겹침이 가장 적은 곳에 두고 misses 로 센다(칩이 빠지지 않게)
  function placeDomChips(g, lay, key, plan, avoidStd) {
    const grp = lay.sc.groupMap.get(key), gg = lay.gpos.get(key);
    if (!grp || !gg) return { items: [], misses: 0 };
    const by = new Map();
    grp.members.forEach(si => { const d = domOf(g, si); if (!by.has(d)) by.set(d, []); by.get(d).push(si); });
    const doms = domOrder(g);
    const zs = Array.from(by.entries()).map(([d, mem]) => {
      let x = 0, y = 0;
      mem.forEach(si => { const p = lay.npos.get(si); x += p.x; y += p.y; });
      x = x / mem.length - gg.x; y = y / mem.length - gg.y;
      const ang = Math.hypot(x, y) < 1 ? -Math.PI / 2 : Math.atan2(y, x);
      return { d, n: mem.length, ang, o: doms.indexOf(d) };
    }).sort((a, b) => a.ang - b.ang);
    const ob = callObstacles(lay, plan ? plan.items.map(it => it.box) : [], avoidStd);
    const leads = plan ? plan.items.map(it => it.lead) : [];
    const px = 5, py = 2, hh = textLineH() + 2 * py;
    const placed = [], items = [];
    let misses = 0;
    zs.forEach(z => {
      const tx = `${z.d} ${fmt(z.n)}`, w = textW(tx, 700) + 2 * px;
      const cands = ringCands(gg.x, gg.y, gg.R + 4, z.ang, w, hh, CALL_EXT_MAX, 6, 0.08);
      let box = null;
      for (const tier of [0, 1, 2]) {
        box = cands.find(b => callBoxFree(b, key, ob, placed, leads, tier, lay.W, lay.H)) || null;
        if (box) break;
      }
      if (!box) {
        misses += 1;
        let bv = Infinity;
        for (const b of cands) { const v = callBoxCost(b, ob, placed, leads, lay.W, lay.H); if (v < bv) { bv = v; box = b; if (!v) break; } }
      }
      placed.push(box);
      items.push({ d: z.d, n: z.n, tx, box, px, py });
    });
    return { items, misses };
  }
  function calloutSVG(g, plan) {
    const leads = plan.items.map(it => `<line class="gr-cl-lead" x1="${f1(it.lead[0])}" y1="${f1(it.lead[1])}" x2="${f1(it.lead[2])}" y2="${f1(it.lead[3])}"/>`).join('');
    const labs = plan.items.map(it => {
      const b = it.box, id = esc(g.N[it.si].id), lbox = b.map(f1).join(',');
      return `<g class="gr-cl-num" data-gr-lb="num" data-gr-for="${id}" data-gr-lbox="${lbox}"><rect rx="3" x="${f1(b[0])}" y="${f1(b[1])}" width="${f1(b[2] - b[0])}" height="${f1(b[3] - b[1])}"/><text class="gr-tx" x="${f1((b[0] + b[2]) / 2)}" y="${f1(b[1] + 2 + textAsc())}" text-anchor="middle">${it.num}</text></g>`;
    }).join('');
    return [leads, labs];
  }
  const numTagHTML = n => `<span class="gr-num">${n}</span>`;
  // 필터를 켠 상태의 상세 패널: 켠 필터 이름과 건수, 그룹마다 대상 담보 목록(번호를 붙였으면 같은 번호)
  function fltPanelHTML() {
    const lay = net.lay;
    if (state.preset !== 'cover' || !lay || !state.filter) return '';
    const g = ensureGraph();
    const tg = calloutTarget(g, lay);
    if (!tg || tg.kind !== 'flt') return '';
    const plan = calloutPlan(g, lay, tg);
    const f = state.filter, sc = lay.sc;
    const name = f.startsWith('f:') ? App.label((FILTERS.find(x => x.id === f.slice(2)) || {}).cause || '')
      : f.startsWith('cls:') ? t(CLS_KEY[f.slice(4)] || 'grClsShared') : f.slice(4);
    let n = 0;
    const secs = sc.groups.map(grp => {
      const sis = tg.list.filter(si => sc.info.get(si).key === grp.key);
      if (!sis.length) return '';
      const rows = sis.map(si => `<li>${plan.mode === 'num' ? numTagHTML(++n) : ''}<button type="button" class="cv-lk" data-gr-pick-std="${si}">${esc(g.N[si].l)}</button>${f.startsWith('dom:') ? '' : ' ' + ui.tag(domOf(g, si))}</li>`).join('');
      return `<h4 class="gr-fl-gh">${esc(groupLines(sc, grp)[0])} ${esc(fmt(sis.length))}</h4><ul class="evl gr-glist">${rows}</ul>`;
    }).join('');
    const note = plan.mode === 'num' ? `<p class="gr-fl-note">${esc(t('grCallNumNote'))}</p>` : '';
    return `<div class="ev-sec gr-fl"><p class="gr-fl-k">${esc(t('grFltListKicker'))}</p><h3>${esc(t('grFltListTpl', { name, n: fmt(tg.list.length) }))}</h3>${note}${secs}</div>`;
  }
  // 선택이 없을 때의 상세 패널. 필터를 켜지 않았으면 기본 안내문(앱의 기본 표시와 같은 문장)
  function renderDefaultRight(unsel) {
    if (!unsel) return;
    const html = fltPanelHTML();
    const zr = document.getElementById('z-right');
    if (html) {
      if (zr) zr.classList.add('has-default-panel');
      unsel.classList.add('is-custom-panel');
      unsel.innerHTML = html;
      return;
    }
    if (zr) zr.classList.remove('has-default-panel');
    unsel.classList.remove('is-custom-panel');
    const tmp = document.createElement('div');
    tmp.innerHTML = defaultEv().body || '';
    const tx = ui.firstSentence(tmp.textContent);
    unsel.innerHTML = tx ? `<p class="read-concl">${esc(tx)}</p>` : '';
  }

  // 선택, 필터, 호버 상태를 클래스와 강조 엣지로 반영한다(배치는 다시 계산하지 않는다)
  function applyNetState() {
    // 펼친 노드를 지우면 포커스가 빠지며(focusout) 다시 들어오므로 겹쳐 실행하지 않는다
    if (net.applying) return;
    net.applying = true;
    try { applyNetStateInner(); } finally { net.applying = false; }
  }

  function applyNetStateInner() {
    const svg = lastCenterEl && lastCenterEl.querySelector('#gr-net-svg');
    const lay = net.lay;
    if (!svg || !lay) return;
    const g = ensureGraph();
    const sc = lay.sc;
    const selStd = state.selStd != null && sc.info.has(state.selStd) ? state.selStd : null;
    const selFocus = selStd != null ? { t: 'std', si: selStd }
      : state.selGroup && sc.groupMap.has(state.selGroup) ? { t: 'group', key: state.selGroup } : null;
    const hov = net.hover && net.hover.t !== 'edge' && net.hover.t !== 'x' ? net.hover : null;
    const focus = hov || selFocus;
    const fs = focus ? focusSets(g, lay, focus) : null;
    const flt = filterSet(g, lay);
    // 담보를 선택하면 보유 회사마다 요약 노드를 펼친다(위치 트랜지션 중에는 접어 두고 도착한 뒤 펼친다)
    const ex = selStd != null && !net.moving ? expandLayout(g, lay, selStd) : null;
    const big = ex ? focusSets(g, lay, { t: 'std', si: selStd }).nodes : null;
    const expLayer = svg.querySelector('.gr-l-exp');
    const prevEx = net.exShown;
    if (ex !== prevEx) {
      if (expLayer) {
        if (prevEx && expLayer.firstChild && moveDur()) {
          // 접을 때는 펼칠 때의 60% 시간으로 빠진다
          const ghost = svg.querySelector('.gr-l-ghost');
          const old = document.createElementNS('http://www.w3.org/2000/svg', 'g');
          old.setAttribute('class', 'gr-x-out');
          while (expLayer.firstChild) old.appendChild(expLayer.firstChild);
          const xe = svg.querySelector('.gr-l-xe');
          while (xe && xe.lastChild) old.insertBefore(xe.lastChild, old.firstChild);
          ghost.appendChild(old);
          setTimeout(() => old.remove(), Math.round(320 * 0.6 * (App.motionScale ? App.motionScale() : 1)) + 40);
        }
        expLayer.innerHTML = ex ? expNodesHTML(g, lay, ex) : '';
        const xe = svg.querySelector('.gr-l-xe');
        if (xe) xe.innerHTML = ex ? expEdgesHTML(g, lay, ex) : '';
      }
      net.exShown = ex;
    }
    net.ex = ex;
    svg.classList.toggle('is-exp', !!ex);
    svg.classList.toggle('is-hl', !!(hov && fs));
    svg.classList.toggle('is-selm', !hov && !!(selFocus && fs));
    svg.classList.toggle('is-flt', !!flt && !(focus && fs));
    // 그룹 선택이나 필터의 대상 담보 이름표 또는 번호(위치 트랜지션 중에는 지운다)
    const tg = !ex && !net.moving ? calloutTarget(g, lay) : null;
    const plan = tg ? calloutPlan(g, lay, tg) : null;
    net.callShown = plan;
    svg.classList.toggle('is-call', !!plan);
    const cl = svg.querySelector('.gr-l-cl'), cb = svg.querySelector('.gr-l-cb');
    if (cl && cb && cb.dataset.k !== (plan ? plan.k : '')) {
      const [lh, bh] = plan ? calloutSVG(g, plan) : ['', ''];
      cl.innerHTML = lh;
      cb.innerHTML = bh;
      cb.dataset.k = plan ? plan.k : '';
      // 번호 상자와 지시선이 그려지거나 빠지면 범례도 맞춘다(요청 43 5번)
      syncLegend();
    }
    // 필터 상태의 상세 패널(선택이 없을 때)을 켠 필터의 대상 목록으로 맞춘다
    const fpk = tg && tg.kind === 'flt' ? plan.k : '';
    if (net.fltPanelK !== fpk) {
      net.fltPanelK = fpk;
      const unsel = document.getElementById('ev-unselected');
      if (unsel && !unsel.hidden && App.state.tab === 'graph' && App.state.sel.graph == null) renderDefaultRight(unsel);
    }
    const sel = App.state.sel.graph;
    svg.querySelectorAll('.gr-l-nodes > .gr-n').forEach(el => {
      const si = +el.dataset.grIdx;
      el.classList.toggle('is-keep', !!(fs && fs.nodes.has(si)));
      el.classList.toggle('is-big', !!(big && big.has(si)));
      el.classList.toggle('is-on', !!(flt && flt.has(si)));
      const on = selStd === si;
      el.classList.toggle('is-sel', on);
      if (on) el.setAttribute('data-sel-anchor', '1'); else el.removeAttribute('data-sel-anchor');
    });
    svg.querySelectorAll(':scope > .gr-l-labels .gr-lb-s').forEach(el => {
      const si = g.byId.get(el.dataset.grFor);
      el.classList.toggle('is-keep', !!(fs && fs.nodes.has(si)));
      el.classList.toggle('is-big', !!(big && big.has(si)));
      el.classList.toggle('is-on', !!(flt && flt.has(si)));
    });
    svg.querySelectorAll('.gr-l-anchors > .gr-a').forEach((el, slot) => el.classList.toggle('is-keep', !!(fs && fs.anchors.has(slot))));
    svg.querySelectorAll('.gr-l-groups > .gr-g').forEach(el => {
      const key = el.dataset.grGroup;
      el.classList.toggle('is-keep', !!(fs && fs.groups.has(key)));
      const on = !!(selFocus && selFocus.t === 'group' && selFocus.key === key);
      el.classList.toggle('is-gsel', on);
      if (on) el.setAttribute('data-sel-anchor', '1'); else el.removeAttribute('data-sel-anchor');
    });
    svg.querySelectorAll(':scope > .gr-l-labels :is(.gr-lb-g, .gr-lb-badge)').forEach(el => el.classList.toggle('is-keep', !!(fs && fs.groups.has(el.dataset.grGlabel))));
    svg.querySelectorAll(':scope > .gr-l-edges .gr-e-bundle').forEach(el => {
      const keep = fs && ((focus.t === 'group' && el.dataset.grT === focus.key) || (focus.t === 'anchor' && +el.dataset.grSlot === focus.slot));
      el.classList.toggle('is-keep', !!keep);
      // 선택한 그룹과 회사 앵커를 잇는 번들 엣지는 빨강으로 강조한다(호버 중에는 호버 강조만)
      el.classList.toggle('is-ssel', !!(keep && !hov && focus.t === 'group'));
    });
    const dz = svg.querySelector('.gr-l-dom');
    if (dz) {
      const gk = focus && fs && focus.t === 'group' && !ex ? focus.key : '';
      const dk = gk ? gk + '|' + (plan ? plan.k : '') : '';
      if (dz.dataset.k !== dk) { dz.innerHTML = gk ? domZoneHTML(g, lay, gk, plan) : ''; dz.dataset.k = dk; }
    }
    const hot = svg.querySelector('.gr-l-hot');
    if (hot) {
      // 호버한 담보가 있으면 그 담보의 엣지를, 없으면 선택한 담보의 엣지를 그린다. 펼친 엣지는 선택한 담보에만
      const hf = focus && focus.t !== 'group' ? focus : null;
      hot.innerHTML = net.moving ? '' : hotEdgesHTML(g, lay, hf);
    }
    if (expLayer) {
      expLayer.querySelectorAll('.gr-x').forEach(el => {
        const ni = el.dataset.grIdx != null ? +el.dataset.grIdx : null;
        const on = ni != null && sel === 'n:' + el.dataset.grId;
        el.classList.toggle('is-sel', on);
        if (on) el.setAttribute('data-sel-anchor', '1'); else el.removeAttribute('data-sel-anchor');
      });
    }
    // 선택한 엣지와 호버한 엣지
    svg.querySelectorAll('.is-esel, .is-ehov').forEach(el => el.classList.remove('is-esel', 'is-ehov'));
    const es = state.selEdge && edgeElOf(svg, state.selEdge);
    if (es) es.classList.add('is-esel');
    const eh = net.hover && net.hover.t === 'edge' && edgeElOf(svg, net.hover.key);
    if (eh) eh.classList.add('is-ehov');
    syncRoving(svg);
  }

  // 지금 그린 대상 담보 번호 상자(또는 이름표) 배치. graph_check.py 가 자리를 못 찾은 수(misses)를 읽는다(요청 43 1번)
  App.graphCallPlan = () => net.callShown;
  function netHit(svg, clientX, clientY) {
    const lay = net.lay;
    if (!lay) return null;
    const r = svg.getBoundingClientRect();
    const x = clientX - r.left, y = clientY - r.top;
    // 대상 담보 번호 상자와 이름표는 노드보다 먼저 본다. 상자 안을 누르면 그 번호의 담보를 고른다(요청 43 1번)
    if (net.callShown) for (const it of net.callShown.items) { const b = it.box; if (x >= b[0] - 1 && x <= b[2] + 1 && y >= b[1] - 1 && y <= b[3] + 1) return { t: 'std', si: it.si }; }
    let best = null, bd = Infinity;
    const big = net.ex ? focusSets(ensureGraph(), lay, { t: 'std', si: net.ex.si }).nodes : null;
    lay.npos.forEach((p, si) => {
      const rr = big && !big.has(si) ? 3 : p.r;
      const d = Math.hypot(p.x - x, p.y - y);
      if (d <= Math.max(rr + 4, 12) && d < bd) { bd = d; best = { t: 'std', si }; }
    });
    lay.anc.forEach(a => {
      const d = Math.hypot(a.x - x, a.y - y);
      if (d <= Math.max(a.r + 4, 12) && d < bd) { bd = d; best = { t: 'anchor', slot: a.slot }; }
    });
    if (net.ex) net.ex.nodes.forEach((nd, i) => {
      const d = Math.hypot(nd.x - x, nd.y - y);
      if (d <= Math.max(nd.r + 4, 12) && d < bd) { bd = d; best = { t: 'x', i }; }
    });
    if (best) return best;
    for (const [key, gl] of lay.glabels) {
      const b = gl.box;
      if (x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3]) return { t: 'group', key };
    }
    const eh = edgeHit(svg, x, y);
    if (eh) return eh;
    for (const [key, gg] of lay.gpos) if (Math.hypot(gg.x - x, gg.y - y) <= gg.R) return { t: 'group', key };
    return null;
  }

  function hitEl(svg, h) {
    if (!h) return null;
    const g = ensureGraph();
    if (h.t === 'std') return svg.querySelector(`.gr-l-nodes > .gr-n[data-gr-id="${CSS.escape(g.N[h.si].id)}"]`);
    if (h.t === 'anchor') return svg.querySelectorAll('.gr-l-anchors > .gr-a')[h.slot] || null;
    if (h.t === 'x') return svg.querySelector(`.gr-x[data-gr-x="${h.i}"]`);
    if (h.t === 'edge') return edgeElOf(svg, h.key);
    return svg.querySelector(`[data-gr-glabel="${CSS.escape(h.key)}"]`) || svg.querySelector(`.gr-g[data-gr-group="${CSS.escape(h.key)}"]`);
  }

  const sameHit = (a, b) => (!a && !b) || (a && b && a.t === b.t && a.si === b.si && a.slot === b.slot && a.key === b.key && a.i === b.i);

  function netHover(h) {
    const svg = lastCenterEl && lastCenterEl.querySelector('#gr-net-svg');
    if (!svg) return;
    const show = () => {
      const el = hitEl(svg, h);
      if (!el) { App.aim.hide(); App.aim.hideTip(); return; }
      // 엣지는 가운데 종류 이름만 보인다(조준 표시 없이)
      if (h.t === 'edge') { App.aim.hide(); App.aim.showTip(el); return; }
      App.aim.set(el); App.aim.showTip(el);
    };
    if (sameHit(h, net.hover)) { if (h) show(); return; }
    net.hover = h;
    applyNetState();
    show();
  }

  function clearSel() {
    state.selStd = null;
    state.selGroup = null;
    state.selNode = null;
    state.selEdge = null;
    state.selCat = null;
    state.expSlot = null;
  }

  function netSelectStd(si, opts = {}) {
    const g = ensureGraph();
    if (state.preset !== 'cover') initPresetState('cover', App.ctx(), true);
    pushUndo();
    clearSel();
    state.selStd = si;
    net.focusKey = net.selFk = 'n:' + g.N[si].id;
    recordTrail(g.N[si].l, true);
    if (opts.rerender) rerenderGraph(false); else { applyNetState(); refreshTrail(); }
    if (!opts.noPanel) App.select('n:' + g.N[si].id, { animate: true, focus: false });
  }

  function netSelectGroup(key) {
    const lay = net.lay;
    if (!lay || !lay.sc.groupMap.has(key)) return;
    pushUndo();
    clearSel();
    state.selGroup = key;
    net.focusKey = net.selFk = 'g:' + key;
    recordTrail(groupLines(lay.sc, lay.sc.groupMap.get(key))[0], true);
    applyNetState();
    refreshTrail();
    App.select('grp:' + key, { animate: true, focus: false });
  }

  function netOpenVariant(vi) {
    openAlt('variant', vi, null);
  }


  function netClickHit(h, svg) {
    const g = ensureGraph();
    if (!h) {
      if (App.state.sel.graph != null || state.selStd != null || state.selGroup || state.selEdge) App.unselect({ restoreFocus: false });
      return;
    }
    if (h.t === 'std') {
      if (state.selStd === h.si && App.state.sel.graph === 'n:' + g.N[h.si].id) {
        App.unselect({ restoreFocus: false });
        return;
      }
      netSelectStd(h.si);
    } else if (h.t === 'group') {
      if (state.selGroup === h.key && App.state.sel.graph === 'grp:' + h.key) {
        App.unselect({ restoreFocus: false });
        return;
      }
      netSelectGroup(h.key);
    } else if (h.t === 'anchor') netOpenVariant(net.lay.anc[h.slot].vi);
    else if (h.t === 'edge') {
      if (state.selEdge === h.key && App.state.sel.graph === 'edge:' + h.key) {
        App.unselect({ restoreFocus: false });
        return;
      }
      state.selEdge = h.key;
      applyNetState();
      App.select('edge:' + h.key, { animate: true, focus: false });
    } else if (h.t === 'x' && net.ex) {
      const nd = net.ex.nodes[h.i];
      if (!nd) return;
      // 요약 노드는 그 회사 종형의 종형 구성 보기를 열고, 선택한 담보가 그 보기에 있으면 선택해 둔다(앵커 클릭과 같은 이동)
      const a = net.lay.anc[nd.slot];
      openAlt('variant', a.vi, varHasStd(g, a.vi, net.ex.si) ? net.ex.si : null);
    }
  }

  function netClick(e, svg) {
    // 클릭하면 이전 호버나 키보드 포커스 강조 대신 선택 상태를 보인다(다음 포인터 이동에서 호버를 다시 잰다)
    net.hover = null;
    netClickHit(netHit(svg, e.clientX, e.clientY), svg);
  }

  function refreshTrail() {
    const nav = lastCenterEl && lastCenterEl.querySelector('#gr-stage-root > .gr-trail');
    if (nav) nav.outerHTML = trailNavHTML();
    // 제목 위 경로(#lpath)도 탐색 경로와 같은 상태로 맞춘다(선택을 풀면 담보 이름이 남지 않게)
    if (App.state.tab === 'graph' && App.syncPath) App.syncPath();
  }

  function renderNetInto(host, lay) {
    const g = ensureGraph();
    const c = App.ctx();
    net.lay = lay;
    net.ex = null;
    net.exShown = null;
    host.innerHTML = netSVG(g, c, lay);
    host.style.height = lay.H + 'px';
    applyNetState();
  }

  // 1,000px 미만(8.3): 그룹 카드를 우체국만 보유, 우체국과 타사 보유, 타사만 보유 차례로 쌓는다.
  // 카드마다 그룹 라벨 두 행, 보장 대분류 누적 막대, 표시가 붙은 담보 이름 칩. 칩을 탭하면 회사별 종형, 특약, 급부를 세로로 펼친다
  const NL_CLS = ['only', 'shared', 'peer'];
  function nlDomBarHTML(g, members) {
    const doms = domOrder(g);
    const cnt = doms.map(() => 0);
    members.forEach(si => { const i = doms.indexOf(domOf(g, si)); cnt[i < 0 ? 4 : Math.min(i, 4)] += 1; });
    const tx = domCountText(g, members);
    return `<div class="gr-nl-bar" role="img" aria-label="${esc(tx)}">${cnt.map((n, i) => n ? `<span style="flex-grow:${n};background:var(--gr-dom-${i})"></span>` : '').join('')}</div><div class="gr-nl-dc">${esc(tx)}</div>`;
  }
  function nlChipHTML(g, si, marks, dom, on) {
    const glyphs = marks.filter(m => m !== 'wait');
    const wait = marks.includes('wait');
    const sw = `<svg class="gr-nl-sw" width="24" height="22" viewBox="-11 -11 24 22" aria-hidden="true"><g class="gr-n${wait ? ' is-wait' : ''}"><circle class="gr-n-c" r="5" style="fill:var(--gr-dom-${dom})"/>${glyphs.map(m => markGlyph(m, 5)).join('')}</g></svg>`;
    const mk = marks.map(m => t(MARK_KEY[m])).join(', ');
    return `<button type="button" class="gr-nl-chip${on ? ' is-sel' : ''}" data-gr-node="${esc(g.N[si].id)}" data-gr-idx="${si}" aria-expanded="${on}"${mk ? ` data-tip-title="${esc(g.N[si].l)}" data-tip-sub="${esc(mk)}"` : ''}>${sw}<span>${esc(g.N[si].l)}</span>${mk ? `<span class="gr-nl-mk">${esc(mk)}</span>` : ''}</button>`;
  }
  // 한 종형에서 그 담보로 가는 특약과 급부(그래프 펼침과 같은 차례)
  function nlChainHTML(g, vi, si) {
    const chain = chainOf(g, vi, si);
    if (!chain.length) return '';
    return chain.map(rc => `<li class="gr-nl-r"><span class="gr-nl-rn">${esc(riderBody(g.N[rc.ri].l))}${renewText(rc.ri) ? ` (${esc(renewText(rc.ri))})` : ''}</span>
      <ul class="gr-nl-bens">${rc.bens.map(x => `<li class="${x.rec ? 'is-rec' : ''}">${esc(g.N[x.b].l)}${x.rec ? ` <span class="gr-nl-mk">${esc(t('grLgRec'))}</span>` : ''}</li>`).join('')}</ul></li>`).join('');
  }
  function nlExpandHTML(g, sc, si) {
    const it = sc.info.get(si);
    return `<div class="gr-nl-exp"><button type="button" class="gr-nl-more" data-gr-detail="n:${esc(g.N[si].id)}">${esc(t('grNlDetail'))}</button>${it.per.map(x => `<div class="gr-nl-org"><div class="gr-nl-oh"><span>${esc(orgOf(x.code))}</span><span>${esc(fullVarName(g, x.vi))}</span></div>
      <ul class="gr-nl-rs">${nlChainHTML(g, x.vi, si)}</ul></div>`).join('')}</div>`;
  }
  function netNarrowHTML(g, c) {
    const sc = sceneOf(g, c);
    const jd = judgeOf(g, c, sc);
    const doms = domOrder(g);
    const domIdx = si => { const i = doms.indexOf(sc.info.get(si).dom); return i < 0 ? 4 : Math.min(i, 4); };
    const groups = sc.groups.slice().sort((a, b) => NL_CLS.indexOf(a.cls) - NL_CLS.indexOf(b.cls));
    return groups.map(grp => {
      const lines = groupLines(sc, grp);
      const chips = grp.members.map(si => nlChipHTML(g, si, jd.per.get(si).marks, domIdx(si), state.selStd === si)
        + (state.selStd === si ? nlExpandHTML(g, sc, si) : '')).join('');
      return `<section class="gr-nl-card gr-nl-${grp.cls}" data-gr-group="${esc(grp.key)}"><div class="gr-nl-hd"><span class="gl-1">${esc(lines[0])}</span><span>${esc(lines[1])}</span></div>
        ${nlDomBarHTML(g, grp.members)}<div class="gr-nl-chips">${chips}</div></section>`;
    }).join('');
  }

  // ---------- 담보 선택: 회사별 특약과 급부 펼치기(4.3) ----------
  // 요약 노드: 앵커에서 담보까지의 거리 가운데(EXP_F_SUM), 반지름 EXP_RS
  const EXP_F_SUM = 0.50, EXP_RS = 9, EXP_GAP = 4, EXP_ITERS = 160;
  let recIdx = null;
  const expCache = new Map();

  // 매핑 검수 대기 급부: 추천표준담보ID 로 찾는다(매핑 엣지가 아니라 추천)
  function recBensOf(g, sid) {
    if (!recIdx) {
      recIdx = new Map();
      g.N.forEach(n => {
        const r = n.k === NK['급부'] && n.p ? n.p['추천표준담보ID'] : null;
        if (!r) return;
        if (!recIdx.has(r)) recIdx.set(r, []);
        recIdx.get(r).push(n.i);
      });
    }
    return recIdx.get(sid) || [];
  }

  function edgeIdx(g, s, t2, ekName) {
    const ek = EK[ekName];
    const a = (g.adj[s] || []).find(x => x.isOut && x.j === t2 && x.ek === ek);
    return a ? a.e : null;
  }

  // 종형 vi 에서 표준담보 si 에 이르는 특약과 급부(graph.json 노드 차례, 급부는 특약 차례대로)
  function chainOf(g, vi, si) {
    const byR = new Map();
    const add = (ben, rec) => (g.benRiders.get(ben) || []).forEach(ri => {
      if (!(g.riderVars.get(ri) || []).includes(vi)) return;
      let a = byR.get(ri);
      if (!a) { a = []; byR.set(ri, a); }
      if (!a.some(x => x.b === ben)) a.push({ b: ben, rec });
    });
    (g.stdBens.get(si) || []).forEach(({ ben }) => add(ben, false));
    recBensOf(g, g.N[si].id).forEach(ben => { if (!(g.benStds.get(ben) || []).some(x => x.std === si)) add(ben, true); });
    return Array.from(byR.keys()).sort((a, b) => a - b).map(ri => ({ ri, bens: byR.get(ri).sort((x, y) => x.b - y.b) }));
  }

  // 종형 구성 보기에 그 담보가 나오는지(매핑된 급부가 그 종형의 특약에 있는지)
  function varHasStd(g, vi, si) {
    return chainOf(g, vi, si).some(rc => rc.bens.some(b => !b.rec));
  }

  // 선분이 사각 상자(여백 pad)를 지나는지(Liang-Barsky)
  function segHitsBox(x1, y1, x2, y2, b, pad) {
    const bx0 = b[0] - pad, by0 = b[1] - pad, bx1 = b[2] + pad, by1 = b[3] + pad;
    let t0 = 0, t1 = 1;
    const dx = x2 - x1, dy = y2 - y1;
    const ps = [-dx, dx, -dy, dy], qs = [x1 - bx0, bx1 - x1, y1 - by0, by1 - y1];
    for (let i = 0; i < 4; i++) {
      if (Math.abs(ps[i]) < 1e-9) { if (qs[i] < 0) return false; continue; }
      const r = qs[i] / ps[i];
      if (ps[i] < 0) { if (r > t1) return false; if (r > t0) t0 = r; } else { if (r < t0) return false; if (r < t1) t1 = r; }
    }
    return t0 <= t1;
  }

  // 담보 선택: 그 담보를 보유한 회사(종형)마다 "특약 N, 급부 M" 요약 노드 하나를 담보와 앵커 사이에 두고 굵은 선 둘로 잇는다.
  // 낱낱의 특약과 급부는 그래프에 그리지 않고 오른쪽 상세 패널의 회사별 목록에 둔다(2차 개선, 비평 3번)
  function expandLayout(g, lay, si) {
    const ck = `${layoutKeyOf(lay)}|${si}`;
    if (expCache.has(ck)) return expCache.get(ck);
    const t0 = performance.now();
    const sc = lay.sc, it = sc.info.get(si);
    if (!it) return null;
    const big = focusSets(g, lay, { t: 'std', si }).nodes;
    const fixed = [];
    const circles = [];
    sc.stds.forEach(sj => {
      const p = lay.npos.get(sj);
      const r = big.has(sj) ? p.r : 3;
      fixed.push({ x: p.x, y: p.y, r });
      circles.push([p.x, p.y, r]);
    });
    lay.anc.forEach(a => { fixed.push({ x: a.x, y: a.y, r: a.r }); circles.push([a.x, a.y, a.r]); });
    // 고정 장애물: 줄인 기존 노드, 앵커, 앵커 라벨, 그룹 라벨(요약 노드가 라벨을 덮지 않게)
    const boxes = lay.anc.map(a => a.box).concat(Array.from(lay.glabels.values()).map(gl => gl.box));
    const sp = lay.npos.get(si);
    const nodes = [], edges = [];
    it.per.forEach(per => {
      const slot = per.slot;
      const a = lay.anc[slot];
      const p = per.e ? per.e.p : {};
      const rN = +(p['특약수'] || 0), bN = +(p['급부수'] || 0);
      const lines = [t('grHeldLineTpl', { r: fmt(rN), b: fmt(bN) })];
      const wait = [];
      if (p['매핑검수대기급부수']) wait.push(t('grWaitMapTpl', { n: fmt(p['매핑검수대기급부수']) }));
      if (p['추출검수대기급부수']) wait.push(t('grWaitExtTpl', { n: fmt(p['추출검수대기급부수']) }));
      if (wait.length) lines.push(wait.join(', '));
      const x = a.x + (sp.x - a.x) * EXP_F_SUM, y = a.y + (sp.y - a.y) * EXP_F_SUM;
      nodes.push({ kind: 'summary', id: 'SUM:' + a.id, slot, x, y, tx: x, ty: y, r: EXP_RS, g: null, rN, bN, wait: wait.length > 0,
        lines, title: t('grExpColTpl', { org: orgOf(a.code), r: fmt(rN), b: fmt(bN) }) });
      const key = per.e ? 'e:' + per.e.i : '';
      edges.push({ ek: '보유', key, s: { anc: slot }, t: nodes.length - 1 });
      edges.push({ ek: '보유', key, s: nodes.length - 1, t: { std: si } });
    });
    if (nodes.length) runSync(simulate(nodes, fixed, boxes, [], { W: lay.W, H: lay.H, gap: EXP_GAP, qSame: -4, qDiff: -4, qdmax: 30, kg: 0, kt: 0.15, iters: EXP_ITERS }));
    // 라벨 장애물과 노드 간격이 맞서 겹침이 남으면 노드 간격을 우선해 한 번 더 정리한다(요약 노드 겹침 0)
    if (nodes.length) {
      const X = Float64Array.from(nodes, nd => nd.x), Y = Float64Array.from(nodes, nd => nd.y), R = Float64Array.from(nodes, nd => nd.r);
      const cx = (x, r) => Math.min(Math.max(x, NET_MARGIN + r), lay.W - NET_MARGIN - r), cy = (y, r) => Math.min(Math.max(y, NET_MARGIN + r), lay.H - NET_MARGIN - r);
      const bad = () => { for (let i = 0; i < X.length; i++) { for (const f of fixed) if (Math.hypot(X[i] - f.x, Y[i] - f.y) < R[i] + f.r + EXP_GAP) return true; for (let j = i + 1; j < X.length; j++) if (Math.hypot(X[i] - X[j], Y[i] - Y[j]) < R[i] + R[j] + EXP_GAP) return true; } return false; };
      for (let k = 0; k < 2 && bad(); k++) runSync(relax(X, Y, R, fixed, [], EXP_GAP + 0.05, nodes, cx, cy, false));
      // 정리로 풀리지 않으면 가까운 빈 자리를 나선으로 찾아 옮긴다
      if (bad()) {
        const free = (i, x, y) => {
          if (x - R[i] < NET_MARGIN || y - R[i] < NET_MARGIN || x + R[i] > lay.W - NET_MARGIN || y + R[i] > lay.H - NET_MARGIN) return false;
          for (const f of fixed) if (Math.hypot(x - f.x, y - f.y) < R[i] + f.r + EXP_GAP + 0.05) return false;
          for (let j = 0; j < X.length; j++) if (j !== i && Math.hypot(x - X[j], y - Y[j]) < R[i] + R[j] + EXP_GAP + 0.05) return false;
          return true;
        };
        for (let i = 0; i < X.length; i++) {
          if (free(i, X[i], Y[i])) continue;
          let done = false;
          for (let rad = 1; rad <= 120 && !done; rad += 1) {
            for (let k = 0; k < 24 && !done; k++) {
              const ang = k * Math.PI / 12;
              const x = X[i] + Math.cos(ang) * rad, y = Y[i] + Math.sin(ang) * rad;
              if (free(i, x, y)) { X[i] = x; Y[i] = y; done = true; }
            }
          }
        }
      }
      nodes.forEach((nd, i) => { nd.x = X[i]; nd.y = Y[i]; });
    }
    // 요약 라벨: 모든 회사에 같은 형식으로 붙인다. 선과 겹치지 않게 선에 수직인 쪽부터 찾고, 자리가 없으면 거리를 늘린다
    const placed = lay.anc.map(a => a.box);
    lay.glabels.forEach(gl => placed.push(gl.box));
    lay.slabels.forEach((b, sj) => { if (big.has(sj)) placed.push(b); });
    // 줄여 흐리게 둔 담보(반지름 3)는 라벨 장애물에서 뺀다(라벨이 요약 노드 가까이 오게). 원래 크기 담보, 앵커, 요약 노드는 피한다
    const allC = sc.stds.filter(sj => big.has(sj)).map(sj => { const p = lay.npos.get(sj); return [p.x, p.y, p.r]; })
      .concat(lay.anc.map(a => [a.x, a.y, a.r]), nodes.map(nd => [nd.x, nd.y, nd.r]));
    const endOf = e => (typeof e === 'number' ? nodes[e] : e.anc != null ? lay.anc[e.anc] : lay.npos.get(e.std));
    const segs = edges.map(ed => { const p = endOf(ed.s), q = endOf(ed.t); return [p.x, p.y, q.x, q.y]; });
    const lh = textLineH();
    const labels = [];
    nodes.forEach((nd, i) => {
      const w = Math.max(...nd.lines.map((s, k) => textW(s, k ? 400 : 600))), h = lh * nd.lines.length;
      const a = lay.anc[nd.slot];
      const perp = Math.atan2(sp.y - a.y, sp.x - a.x) + Math.PI / 2;
      const angs = [0, Math.PI, Math.PI / 4, -Math.PI / 4, Math.PI * 3 / 4, -Math.PI * 3 / 4, Math.PI / 2, -Math.PI / 2].map(d => perp + d);
      const cands = [];
      [3, 10, 20, 34, 52, 76].forEach(d => angs.forEach(ang => {
        const ux = Math.cos(ang), uy = Math.sin(ang);
        // 노드에서 그 방향으로 떨어진 점에 상자의 가까운 변이 오게 둔다
        const bx = nd.x + ux * (nd.r + d) - w / 2 + ux * w / 2, by = nd.y + uy * (nd.r + d) - h / 2 + uy * h / 2;
        cands.push([bx, by, bx + w, by + h]);
      }));
      const ok = b => !boxHit(b, placed, allC, lay.W, lay.H) && !segs.some(s => segHitsBox(s[0], s[1], s[2], s[3], b, 1));
      const box = cands.find(ok) || cands.find(b => !boxHit(b, placed, allC, lay.W, lay.H)) || cands[0];
      placed.push(box);
      labels.push({ box, lines: nd.lines, owner: i });
    });
    const out = { si, nodes, edges, labels, ms: performance.now() - t0 };
    if (lay.fontsOk) expCache.set(ck, out);
    return out;
  }

  function layoutKeyOf(lay) { return `${lay.sc.sig}|${lay.W}|${lay.H}`; }

  // 요약 노드, 굵은 선, 라벨(SVG 조각). 선은 노드 아래 그룹(.gr-l-xe)에, 노드와 라벨은 노드 위 그룹(.gr-l-exp)에 둔다
  function expEdgesHTML(g, lay, ex) {
    const end = e => (typeof e === 'number' ? ex.nodes[e] : e.anc != null ? lay.anc[e.anc] : lay.npos.get(e.std));
    const idOf = e => (typeof e === 'number' ? ex.nodes[e].id : e.anc != null ? lay.anc[e.anc].id : g.N[e.std].id);
    return ex.edges.map((ed, k) => {
      const p = end(ed.s), q = end(ed.t);
      if (!p || !q) return '';
      const [x1, y1, x2, y2] = lineBetween(p, q, p.r, q.r);
      const delay = Math.min(160, k * 40);
      return `<line class="gr-e gr-e-x gr-e-sum" pathLength="1" style="--d:${f1(delay)}" x1="${f1(x1)}" y1="${f1(y1)}" x2="${f1(x2)}" y2="${f1(y2)}" data-gr-ekind="${esc(ed.ek)}" data-gr-s="${esc(idOf(ed.s))}" data-gr-t="${esc(idOf(ed.t))}" data-gr-key="${esc(ed.key)}" data-tip-title="${esc(g.ekindLabels[EK[ed.ek]] || ed.ek)}"/>`;
    }).join('');
  }

  function expNodesHTML(g, lay, ex) {
    const parts = [];
    const lh = textLineH();
    ex.nodes.forEach((nd, i) => {
      const a = lay.anc[nd.slot];
      const sub = [nd.lines.slice(1).join(', '), t('grExpSumTip')].filter(Boolean).join(' / ');
      parts.push(`<g class="gr-x gr-x-sum${nd.wait ? ' is-wait' : ''}" style="--d:${i * 40}" transform="translate(${f1(nd.x)} ${f1(nd.y)})" tabindex="-1" role="button" aria-label="${esc(nd.title)}" data-gr-fk="x:${i}" data-gr-x="${i}" data-gr-id="${esc(nd.id)}" data-gr-kind="summary" data-gr-r="${f1(nd.r)}" data-gr-slot="${nd.slot}" data-gr-org="${esc(a.code || '')}" data-gr-vid="${esc(a.id)}" data-gr-sum-r="${nd.rN}" data-gr-sum-b="${nd.bN}" data-aim="circle" data-tip-title="${esc(nd.title)}" data-tip-sub="${esc(sub)}"><circle class="gr-x-c" r="${f1(nd.r)}"/></g>`);
    });
    ex.labels.forEach(lb => {
      const b = lb.box;
      const nd = ex.nodes[lb.owner];
      const spans = lb.lines.map((s, k) => `<tspan class="${k ? 'gr-x-lb2' : 'gl-1'}" x="${f1(b[0])}" y="${f1(b[1] + textAsc() + k * lh)}">${esc(s)}</tspan>`).join('');
      parts.push(`<text class="gr-tx gr-x-lb" data-gr-lb="exp" data-gr-for="${esc(nd.id)}" data-gr-lbox="${b.map(f1).join(',')}">${spans}</text>`);
    });
    return parts.join('');
  }

  // ---------- 엣지 판정과 선택(4.1, 4.5) ----------
  function segDist(px, py, x1, y1, x2, y2) {
    const dx = x2 - x1, dy = y2 - y1, l2 = dx * dx + dy * dy;
    const u = l2 ? Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / l2)) : 0;
    return Math.hypot(px - x1 - u * dx, py - y1 - u * dy);
  }

  function edgeHit(svg, x, y) {
    let best = null, bd = Infinity;
    svg.querySelectorAll('.gr-l-hot line[data-gr-key], .gr-l-xe line[data-gr-key], :scope > .gr-l-edges line').forEach(el => {
      const d = segDist(x, y, +el.getAttribute('x1'), +el.getAttribute('y1'), +el.getAttribute('x2'), +el.getAttribute('y2'));
      const lim = Math.max(4, (+el.getAttribute('stroke-width') || 1) / 2 + 3);
      if (d <= lim && d < bd) { bd = d; best = el; }
    });
    if (!best) return null;
    const key = best.dataset.grKey || (best.dataset.grBundle === '1' ? `bd:${best.dataset.grSlot}:${best.dataset.grT}` : '');
    return key ? { t: 'edge', key } : null;
  }

  function edgeElOf(svg, key) {
    if (!svg || !key) return null;
    if (key.startsWith('bd:')) {
      const [, slot, ...rest] = key.split(':');
      return svg.querySelector(`:scope > .gr-l-edges .gr-e-bundle[data-gr-slot="${slot}"][data-gr-t="${CSS.escape(rest.join(':'))}"]`);
    }
    return svg.querySelector(`line[data-gr-key="${CSS.escape(key)}"]`);
  }

  function lineStyleNet(ekName, props) {
    if (ekName === '보유') return t('grLineHeld');
    if (ekName === '담보 관계') return t('grLineRel');
    if (ekName === '포함') return t('grLineInc');
    if (ekName === '판매') return t('grLineSell');
    if (ekName === '매핑') {
      const st = props && props['검토상태'];
      return st === '승인' || st === '수정' ? t('grLineMapStrongTpl', { st: App.label(st) }) : t('grLineMap');
    }
    if (ekName === '발표') return t('grLineDashNews');
    if (ekName === '분류') return t('grLineThinDom');
    return '';
  }

  const ID_KEYS = new Set(['특약계보키', '종형계보키', '개정판ID', '모상품ID']);
  function idsHTML(pairs) {
    const rows = pairs.filter(x => x[1] != null && x[1] !== '');
    if (!rows.length) return '';
    return `<details class="ev-sec lo gr-ids"><summary>${esc(t('grIdHead'))}</summary><dl class="kv">${rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd class="num">${esc(String(v))}</dd>`).join('')}</dl></details>`;
  }
  const nameOfId = (g, id) => { const ni = g.byId.get(id); return ni != null ? g.N[ni].l : ''; };

  // 엣지 상세 패널(4.5): 속성 이름과 값은 App.label(), ID 속성은 이름으로, 내부 키와 노드 ID 는 접힌 ID 영역에만(5.6)
  function buildNetEdgeEv(g, key) {
    const lay = net.lay;
    const kv = rows => `<dl class="kv">${rows.filter(r => r[1] != null && r[1] !== '').map(([k, v]) => `<dt>${esc(App.label(k))}</dt><dd${/^[\d.]/.test(String(v)) ? ' class="num"' : ''}>${esc(App.label(String(v)))}</dd>`).join('')}</dl>`;
    if (key.startsWith('bd:') && lay) {
      const [, slotS, ...rest] = key.split(':');
      const slot = +slotS, gk = rest.join(':');
      const a = lay.anc[slot], grp = lay.sc.groupMap.get(gk);
      if (!a || !grp) return null;
      const list = grp.members.filter(si => lay.sc.info.get(si).slots.includes(slot));
      const gname = groupLines(lay.sc, grp)[0];
      return {
        kicker: t('grEdgeKickerTpl', { kind: t('grLgBundle') }),
        title: `${fullVarName(g, a.vi)} -> ${gname}`,
        badges: [ui.tag(t('grLgBundle'))],
        body: `<div class="ev-sec"><h3>${esc(t('grEdgePropHead'))}</h3>${kv([[t('grEdgeVarRow'), `${orgOf(a.code)}, ${fullVarName(g, a.vi)}`], [t('grEdgeGroupRow'), gname], [t('grEdgeLineRow'), t('grLineBundle')]])}</div>
          <div class="ev-sec"><h3>${esc(t('grEdgeHeldListTpl', { n: fmt(list.length) }))}</h3><ul class="evl gr-glist">${list.map(si => `<li><button type="button" class="cv-lk" data-gr-pick-std="${si}">${esc(g.N[si].l)}</button></li>`).join('')}</ul></div>
          ${idsHTML([[t('grEdgeVarRow'), a.id]])}`,
      };
    }
    if (key.startsWith('rec:')) {
      const [, b, s] = key.split(':').map(Number);
      const nb = g.N[b], ns = g.N[s];
      if (!nb || !ns) return null;
      return {
        kicker: t('grEdgeKickerTpl', { kind: t('grLgRec') }),
        title: `${nb.l} -> ${ns.l}`,
        badges: [ui.tag(t('grWaitMapTag'))],
        body: `<div class="ev-sec"><h3>${esc(t('grEdgePropHead'))}</h3>${kv([[t('grEdgeStateRow'), t('grWaitMapTag')], [t('grEdgeRecRow'), ns.l], [t('grEdgeLineRow'), t('grLineRec')]])}</div>${idsHTML([[t('grEdgeFromId'), nb.id], [t('grEdgeToId'), ns.id]])}`,
      };
    }
    if (!key.startsWith('e:')) return null;
    const e = g.E[+key.slice(2)];
    if (!e) return null;
    const ekName = g.ekinds[e.k];
    const p = e.p || {};
    const nS = g.N[e.s], nT = g.N[e.t];
    let rows = [];
    if (ekName === '보유') {
      const has = k => p[k] != null && p[k] !== '';
      rows = [['급부수', has('급부수') ? fmt(+p['급부수']) : ''], ['특약수', has('특약수') ? fmt(+p['특약수']) : ''],
        [t('grEdgeRepBenRow'), p['대표급부ID'] ? nameOfId(g, p['대표급부ID']) : ''],
        ['매핑검수대기급부수', has('매핑검수대기급부수') ? fmt(+p['매핑검수대기급부수']) : ''],
        ['추출검수대기급부수', has('추출검수대기급부수') ? fmt(+p['추출검수대기급부수']) : '']];
    } else if (ekName === '담보 관계') {
      const wide = REL_TARGET_IS_WIDE ? nT : nS, part = REL_TARGET_IS_WIDE ? nS : nT;
      rows = [['관계', p['관계'] || ''], [t('grRelWide'), wide.l], [t('grRelPart'), part.l],
        [t('grConfGemini'), p['확신_gemini'] != null ? String(p['확신_gemini']) : ''], [t('grConfClaude'), p['확신_claude'] != null ? String(p['확신_claude']) : '']];
    } else if (ekName === '매핑') {
      rows = [['검토상태', p['검토상태'] || ''], ['매핑확률', p['매핑확률'] != null ? String(p['매핑확률']) : ''], ['확정방식', p['확정방식'] || '']];
    } else if (ekName === '포함') {
      rows = nS.k === NK['특약'] ? [['급부역할', p['급부역할'] || '']] : [['담보구분', p['담보구분'] || ''], ['갱신', p['갱신'] || '']];
    } else if (ekName === '결합제약') {
      rows = [['제약유형', p['제약유형'] || ''], ['근거문구', p['근거문구'] || '']];
    } else {
      rows = Object.entries(p).filter(([k, v]) => !ID_KEYS.has(k) && !/ID$/.test(k) && v != null && v !== '').map(([k, v]) => [k, String(v)]);
    }
    rows.push([t('grEdgeLineRow'), lineStyleNet(ekName, p)]);
    const idRows = [[t('grEdgeFromId'), nS.id], [t('grEdgeToId'), nT.id]].concat(Object.entries(p).filter(([k]) => ID_KEYS.has(k) || /ID$/.test(k)).map(([k, v]) => [App.label(k), v]));
    return {
      kicker: t('grEdgeKickerTpl', { kind: g.ekindLabels[e.k] }),
      title: `${nS.l} -> ${nT.l}`,
      badges: [ui.tag(g.ekindLabels[e.k])],
      body: `<div class="ev-sec"><h3>${esc(t('grEdgePropHead'))}</h3>${kv(rows)}</div>
        <div class="ev-sec lo"><h3>${esc(t('grEdgeEndsHead'))}</h3><div style="display:flex;flex-wrap:wrap;gap:6px">${[nS, nT].map(n => (n.k === NK['표준담보'] && lay && lay.sc.info.has(n.i) ? `<button type="button" class="btn sm ghost" data-gr-pick-std="${n.i}">${esc(n.l)}</button>` : `<span class="tag">${esc(n.l)}</span>`)).join('')}</div></div>
        ${idsHTML(idRows)}`,
    };
  }

  // ---------- 조건을 바꿀 때 위치 트랜지션(4.9) ----------
  function moveDur() {
    const v = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--dur-graph-move')) || 480;
    return Math.round(v * (App.motionScale ? App.motionScale() : 1));
  }

  // 지금 화면에 보이는 위치(애니메이션 도중이면 그 순간의 값)를 읽는다
  function capturePos(svg) {
    const sr = svg.getBoundingClientRect();
    const c = el => { const r = el.getBoundingClientRect(); return { x: r.left - sr.left + r.width / 2, y: r.top - sr.top + r.height / 2, R: r.width / 2 }; };
    const pos = { n: new Map(), g: new Map(), a: new Map() };
    svg.querySelectorAll('.gr-l-nodes > .gr-n').forEach(el => pos.n.set(el.dataset.grId, Object.assign(c(el.querySelector('.gr-n-c')), { el })));
    svg.querySelectorAll('.gr-l-groups > .gr-g').forEach(el => pos.g.set(el.dataset.grGroup, Object.assign(c(el), { el })));
    svg.querySelectorAll('.gr-l-anchors > .gr-a').forEach(el => pos.a.set(el.dataset.grAkey, Object.assign(c(el.querySelector('.gr-a-c')), { el })));
    pos.layers = Array.from(svg.querySelectorAll(':scope > .gr-l-edges, :scope > .gr-l-labels'));
    pos.opacity = new Map(pos.layers.map(l => [l, getComputedStyle(l).opacity]));
    return pos;
  }

  function endMove() {
    if (net.moveT) { clearTimeout(net.moveT); net.moveT = 0; }
    (net.moveTs || []).forEach(clearTimeout);
    net.moveTs = [];
    net.moving = false;
  }

  function startMove(svg, prev, lay) {
    const dur = moveDur();
    if (!dur) return false;
    const ms = App.motionScale ? App.motionScale() : 1;
    const ghost = svg.querySelector('.gr-l-ghost');
    const moves = [];
    let changed = false;
    const prep = (el, from, to, enter) => {
      el.style.transition = 'none';
      el.style.transform = from;
      if (enter) el.style.opacity = '0';
      moves.push([el, to, enter]);
    };
    svg.querySelectorAll('.gr-n').forEach(el => {
      const p = lay.npos.get(+el.dataset.grIdx), q = prev.n.get(el.dataset.grId);
      const to = `translate(${f1(p.x)}px, ${f1(p.y)}px)`;
      if (q) { if (Math.hypot(q.x - p.x, q.y - p.y) > 0.01) changed = true; prep(el, `translate(${f1(q.x)}px, ${f1(q.y)}px)`, to, false); }
      else { changed = true; prep(el, `${to} scale(0.6)`, to, true); }
    });
    svg.querySelectorAll('.gr-g').forEach(el => {
      const gg = lay.gpos.get(el.dataset.grGroup), q = prev.g.get(el.dataset.grGroup);
      el.style.transformOrigin = `${f1(gg.x)}px ${f1(gg.y)}px`;
      if (q) { if (Math.hypot(q.x - gg.x, q.y - gg.y) > 0.01 || Math.abs(q.R - gg.R) > 0.01) changed = true; prep(el, `translate(${f1(q.x - gg.x)}px, ${f1(q.y - gg.y)}px) scale(${(q.R / gg.R).toFixed(4)})`, 'translate(0px, 0px) scale(1)', false); }
      else { changed = true; prep(el, 'scale(0.6)', 'scale(1)', true); }
    });
    svg.querySelectorAll('.gr-a').forEach((el, slot) => {
      const a = lay.anc[slot], q = prev.a.get(el.dataset.grAkey);
      const to = `translate(${f1(a.x)}px, ${f1(a.y)}px)`;
      if (q) { if (Math.hypot(q.x - a.x, q.y - a.y) > 0.01) changed = true; prep(el, `translate(${f1(q.x)}px, ${f1(q.y)}px)`, to, false); }
      else { changed = true; prep(el, `${to} scale(0.6)`, to, true); }
    });
    // 사라지는 노드, 그룹 원, 앵커는 처음 40% 동안 제자리에서 흐려지며 빠진다
    const gone = [];
    prev.n.forEach((q, id) => { if (!svg.querySelector(`.gr-n[data-gr-id="${CSS.escape(id)}"]`)) gone.push([q, `translate(${f1(q.x)}px, ${f1(q.y)}px)`]); });
    prev.a.forEach((q, k) => { if (!svg.querySelector(`.gr-a[data-gr-akey="${CSS.escape(k)}"]`)) gone.push([q, `translate(${f1(q.x)}px, ${f1(q.y)}px)`]); });
    prev.g.forEach((q, k) => {
      if (svg.querySelector(`.gr-g[data-gr-group="${CSS.escape(k)}"]`)) return;
      const cx = +q.el.getAttribute('cx'), cy = +q.el.getAttribute('cy'), r = +q.el.getAttribute('r') || 1;
      q.el.style.transformOrigin = `${cx}px ${cy}px`;
      gone.push([q, `translate(${f1(q.x - cx)}px, ${f1(q.y - cy)}px) scale(${(q.R / r).toFixed(4)})`]);
    });
    if (gone.length) changed = true;
    if (!changed) { moves.forEach(([el]) => { el.style.transition = ''; el.style.transform = ''; el.style.opacity = ''; el.style.transformOrigin = ''; }); return false; }
    gone.forEach(([q, tf]) => {
      const el = q.el;
      el.classList.remove('is-keep', 'is-sel', 'is-big', 'is-on');
      el.style.transition = 'none';
      el.style.transform = tf;
      el.style.opacity = '1';
      ghost.appendChild(el);
    });
    // 번들 엣지와 라벨: 옛 것은 처음 25% 동안 빠지고, 새 것은 노드가 도착한 뒤 그어지고(320ms) 나타난다(120ms).
    // 새 층은 옛 층을 잔상 층에 넣기 전에 잡는다(잔상 층이 문서 차례로 앞이다)
    const newEdges = Array.from(svg.querySelectorAll(':scope > .gr-l-edges .gr-e-bundle'));
    const newLabels = svg.querySelector(':scope > .gr-l-labels');
    prev.layers.forEach(l => { l.style.transition = 'none'; l.style.opacity = prev.opacity.get(l); ghost.appendChild(l); });
    newEdges.forEach(el => { el.setAttribute('pathLength', '1'); el.style.strokeDasharray = '1'; el.style.strokeDashoffset = '1'; });
    // 잔상은 포커스 대상과 측정 대상이 아니다
    ghost.querySelectorAll('[data-gr-fk]').forEach(x => { x.removeAttribute('data-gr-fk'); x.removeAttribute('tabindex'); });
    if (newLabels) newLabels.style.opacity = '0';
    net.moving = true;
    svg.getBoundingClientRect();
    void getComputedStyle(svg.querySelector('.gr-n') || svg).transform;
    const ease = 'var(--ease-graph-move)';
    moves.forEach(([el, to, enter]) => {
      if (enter) {
        el.style.transition = `opacity ${dur * 0.5}ms var(--ease-in) ${dur * 0.5}ms, transform ${dur * 0.5}ms var(--ease-in) ${dur * 0.5}ms`;
        el.style.opacity = '1';
      } else el.style.transition = `transform ${dur}ms ${ease}`;
      el.style.transform = to;
    });
    gone.forEach(([q]) => { q.el.style.transition = `opacity ${Math.round(dur * 0.4)}ms var(--ease-out)`; q.el.style.opacity = '0'; });
    prev.layers.forEach(l => { l.style.transition = `opacity ${Math.round(dur * 0.25)}ms var(--ease-out)`; l.style.opacity = '0'; });
    net.moveT = setTimeout(() => {
      net.moveT = 0;
      if (!svg.isConnected) { net.moving = false; return; }
      moves.forEach(([el]) => { el.style.transition = ''; el.style.transform = ''; el.style.opacity = ''; el.style.transformOrigin = ''; });
      ghost.textContent = '';
      const drawMs = Math.round(320 * ms), lbMs = Math.round(120 * ms);
      newEdges.forEach(el => { el.style.transition = `stroke-dashoffset ${drawMs}ms var(--ease-in)`; el.style.strokeDashoffset = '0'; });
      if (newLabels) { newLabels.style.transition = `opacity ${lbMs}ms var(--ease-in)`; newLabels.style.opacity = '1'; }
      net.moving = false;
      applyNetState();
      net.moveTs.push(setTimeout(() => {
        newEdges.forEach(el => { el.style.transition = ''; el.style.strokeDasharray = ''; el.style.strokeDashoffset = ''; el.removeAttribute('pathLength'); });
        if (newLabels) { newLabels.style.transition = ''; newLabels.style.opacity = ''; }
      }, Math.max(drawMs, lbMs) + 40));
    }, dur + 20);
    return true;
  }

  // ---------- 키보드: roving tabindex(4.7) ----------
  function fkOf(el) { return el && el.dataset ? el.dataset.grFk || '' : ''; }
  function focusables(svg) { return Array.from(svg.querySelectorAll('[data-gr-fk]')); }
  function hitOfEl(el) {
    if (!el) return null;
    const fk = fkOf(el);
    if (el.classList.contains('gr-n')) return { t: 'std', si: +el.dataset.grIdx };
    if (el.classList.contains('gr-a')) return { t: 'anchor', slot: +el.dataset.grSlot };
    if (el.dataset.grGlabel) return { t: 'group', key: el.dataset.grGlabel };
    if (fk.startsWith('x:')) return { t: 'x', i: +el.dataset.grX };
    return null;
  }
  function setRoving(svg, el) {
    if (!svg || !el) return;
    svg.querySelectorAll('[data-gr-fk][tabindex="0"]').forEach(x => { if (x !== el) x.setAttribute('tabindex', '-1'); });
    el.setAttribute('tabindex', '0');
    net.focusKey = fkOf(el);
  }
  function syncRoving(svg) {
    if (!svg) return;
    const cur = net.focusKey && svg.querySelector(`[data-gr-fk="${CSS.escape(net.focusKey)}"]`);
    setRoving(svg, cur || svg.querySelector('.gr-a.is-base') || svg.querySelector('[data-gr-fk]'));
  }
  function elCenter(svg, el) {
    const sr = svg.getBoundingClientRect(), r = el.getBoundingClientRect();
    return [r.left - sr.left + r.width / 2, r.top - sr.top + r.height / 2];
  }
  function netArrow(svg, el, key) {
    const list = focusables(svg).filter(x => x.getClientRects().length && getComputedStyle(x).opacity !== '0');
    let target = null;
    if (key === 'Home') target = svg.querySelector('.gr-a.is-base');
    else if (key === 'End') { const gl = svg.querySelectorAll('[data-gr-glabel]'); target = gl[gl.length - 1] || null; }
    else {
      const [x0, y0] = elCenter(svg, el);
      const dir = { ArrowRight: 0, ArrowDown: 90, ArrowLeft: 180, ArrowUp: 270 }[key];
      let bd = Infinity;
      list.forEach(x => {
        if (x === el) return;
        const [x1, y1] = elCenter(svg, x);
        const d = Math.hypot(x1 - x0, y1 - y0);
        if (d < 0.5) return;
        let ang = Math.atan2(y1 - y0, x1 - x0) * 180 / Math.PI;
        let diff = Math.abs(((ang - dir) % 360 + 540) % 360 - 180);
        if (diff <= 45 && d < bd) { bd = d; target = x; }
      });
    }
    if (!target) return;
    setRoving(svg, target);
    try { target.focus({ preventScroll: true }); } catch (e) { /* */ }
  }
  function netActivate(h) {
    const svg = lastCenterEl && lastCenterEl.querySelector('#gr-net-svg');
    if (!h || !svg) return;
    netClickHit(h, svg);
  }

  // ---------- 상세 패널: 담보와 그룹 ----------
  function buildStdEv(g, si) {
    const c = App.ctx();
    const lay = net.lay && net.lay.sc.info.has(si) ? net.lay : null;
    const sc = lay ? lay.sc : sceneOf(g, c);
    const it = sc.info.get(si);
    if (!it) return null;
    const jdAll = lay ? lay.jd : judgeOf(g, c, sc);
    const fakeLay = { sc, jd: jdAll };
    const n = g.N[si];
    const jd = jdAll.per.get(si);
    const grpName = groupLines(sc, sc.groupMap.get(it.key))[0];
    const marks = markLines(g, c, fakeLay, si);
    const verdRows = jd.cov ? jd.cov.pv.map(x => {
      const code = (txt.vinfo(x.peer) || {})['기관코드'];
      return `<li><b>${esc(orgOf(code))}</b> ${relChip(x.v)}${x.v && x.v.why ? `<p class="note">${esc(x.v.why)}</p>` : ''}</li>`;
    }).join('') : '';
    const heldRows = it.per.map(x => {
      const p = x.e.p;
      const items = [t('grHeldLineTpl', { r: fmt(+(p['특약수'] || 0)), b: fmt(+(p['급부수'] || 0)) })];
      if (p['대표급부ID'] && g.byId.has(p['대표급부ID'])) items.push(t('grRepBenTpl', { nm: g.N[g.byId.get(p['대표급부ID'])].l }));
      if (p['매핑검수대기급부수']) items.push(t('grWaitMapTpl', { n: fmt(p['매핑검수대기급부수']) }));
      if (p['추출검수대기급부수']) items.push(t('grWaitExtTpl', { n: fmt(p['추출검수대기급부수']) }));
      return `<dt>${esc(orgOf(x.code))}</dt><dd>${esc(items.join(', '))}</dd>`;
    }).join('');
    // 특약과 급부 목록(그래프 열 차례, 급부역할, 검수 상태)과 담보 관계로 연결된 담보(4.3의 8번)
    const chainRows = it.per.map(x => {
      const ch = chainOf(g, x.vi, si);
      if (!ch.length) return '';
      const items = ch.map(rc => {
        const bens = rc.bens.map(b => {
          const ie = edgeIdx(g, rc.ri, b.b, '포함');
          const role = ie != null ? (g.E[ie].p || {})['급부역할'] : '';
          const m = (g.benStds.get(b.b) || []).find(y => y.std === si);
          const st = b.rec ? t('grWaitMapTag') : m ? App.label((g.E[m.e].p || {})['검토상태'] || '') : '';
          const ext = (g.N[b.b].p || {})['추출검수대기항목'] ? t('grWaitExtTag') : '';
          return `<li>${esc(g.N[b.b].l)}<span class="note"> ${esc([role ? App.label(role) : '', st, ext].filter(Boolean).join(', '))}</span></li>`;
        }).join('');
        return `<li><b>${esc(g.N[rc.ri].l)}</b><ul class="evl gr-bl">${bens}</ul></li>`;
      }).join('');
      return `<h4 class="gr-ch-h">${esc(orgOf(x.code))}</h4><ul class="evl gr-ch">${items}</ul>`;
    }).join('');
    const relRows = netRelEdges(g, sc, si).map(({ e, other }) => {
      const otherIsWide = REL_TARGET_IS_WIDE ? e.t === other : e.s === other;
      return `<li><button type="button" class="cv-lk" data-gr-pick-std="${other}">${esc(g.N[other].l)}</button> ${ui.tag(otherIsWide ? t('grRelWide') : t('grRelPart'))}</li>`;
    }).join('');
    const body = `${marks.length ? `<div class="ev-sec"><h3>${esc(t('grMarkHead'))}</h3><ul class="evl">${marks.map(m => `<li>${esc(m)}</li>`).join('')}</ul></div>` : ''}
      ${verdRows ? `<div class="ev-sec"><h3>${esc(t('grVerdictHead'))}</h3><ul class="evl gr-verd">${verdRows}</ul></div>` : ''}
      <div class="ev-sec"><h3>${esc(t('grHeldHead'))}</h3><dl class="kv gr-held">${heldRows}</dl>${crossTabButtonsHTML(g, n)}</div>
      ${relRows ? `<div class="ev-sec"><h3>${esc(t('grRelStdHead'))}</h3><ul class="evl gr-glist">${relRows}</ul></div>` : ''}
      ${chainRows ? `<div class="ev-sec"><h3>${esc(t('grExpListHead'))}</h3>${chainRows}</div>` : ''}
      <details class="ev-sec lo gr-ids"><summary>${esc(t('grIdHead'))}</summary><p class="note num">${esc(n.id)}</p></details>`;
    return {
      kicker: t('grNodeKickerTpl', { kind: g.kindLabels[n.k] }),
      title: n.l,
      badges: [ui.tag(it.dom), ui.tag(grpName)],
      body,
    };
  }

  // 관계 담보로 덮음(우체국만 보유한 담보를 타사가 관련 담보로 보장)의 비교 결과는 담보 비교 탭에서 "단순 비교 불가" 칩이지만,
  // 같은 담보끼리가 아니라 관련 담보와 비교한 결과이므로 관계 그래프에서는 그 뜻이 드러나는 문구로 보인다(3차 개선)
  function relChipText(v) { return v && v.cause === CAUSE_REL ? t('grRelDiffChip') : App.cover.chipText(v); }
  function relChip(v) { return v && v.cause === CAUSE_REL ? ui.verdict(v.kind, t('grRelDiffChip'), v.why) : App.cover.chip(v); }

  function buildGroupEv(g, key) {
    const c = App.ctx();
    const sc = net.lay ? net.lay.sc : sceneOf(g, c);
    const grp = sc.groupMap.get(key);
    if (!grp) return null;
    const jdAll = net.lay ? net.lay.jd : judgeOf(g, c, sc);
    const lines = groupLines(sc, grp);
    const doms = domOrder(g);
    const list = grp.members.slice().sort((a, b) => {
      const da = doms.indexOf(domOf(g, a)), db = doms.indexOf(domOf(g, b));
      return (da < 0 ? 99 : da) - (db < 0 ? 99 : db) || a - b;
    });
    const rows = list.map(si => {
      const jd = jdAll.per.get(si);
      const mk = jd.marks.map(m => ui.tag(t(MARK_KEY[m]))).join('');
      // 비교 결과는 타사마다 하나씩 나온다. 모든 타사가 같으면 하나로 합치고, 다르면 회사 이름을 붙인다
      const pv = jd.cov ? jd.cov.pv.filter(x => x.v) : [];
      const same = pv.length && pv.length === jd.cov.pv.length && pv.every(x => x.v.kind === pv[0].v.kind && relChipText(x.v) === relChipText(pv[0].v));
      const chips = same ? (jd.marks.some(m => t(MARK_KEY[m]) === relChipText(pv[0].v)) ? '' : relChip(pv[0].v))
        : pv.map(x => ui.verdict(x.v.kind, `${orgOf((txt.vinfo(x.peer) || {})['기관코드'])}: ${relChipText(x.v)}`, x.v.why)).join('');
      return `<li><button type="button" class="cv-lk" data-gr-pick-std="${si}">${esc(g.N[si].l)}</button> ${mk}${chips}</li>`;
    }).join('');
    // 그래프에서 대상 담보에 번호를 붙였으면 목록 행 앞에 같은 번호를 둔다(행 차례와 번호 차례가 같다, 3차 개선 3번)
    const plan = net.lay && net.lay.sc === sc ? calloutPlan(g, net.lay, { kind: 'group', key, list }) : null;
    let ri = 0;
    const rowsN = plan && plan.mode === 'num' ? rows.replace(/<li\b[^>]*>/g, m => m + numTagHTML(++ri)) : rows;
    const numNote = plan && plan.mode === 'num' ? `<p class="gr-fl-note">${esc(t('grCallNumNote'))}</p>` : '';
    return {
      kicker: t('grGroupKicker'),
      title: lines[0],
      badges: [ui.tag(lines[1])],
      body: `<div class="ev-sec"><h3>${esc(t('grDomCntHead'))}</h3><p>${esc(domCountText(g, grp.members))}</p></div>
        <div class="ev-sec"><h3>${esc(t('grGroupListHeadTpl', { n: fmt(grp.members.length) }))}</h3>${numNote}<ul class="evl gr-glist">${rowsN}</ul></div>`,
    };
  }

  // ---------- 왼쪽 영역: 판정 필터와 범례 ----------
  function swatchSVG(inner) {
    return `<svg class="gr-sw" width="22" height="18" viewBox="0 0 22 18" aria-hidden="true">${inner}</svg>`;
  }
  // drawn 을 주면 지금 그려진 것만(legendDrawn), 없으면 전체(1,000px 미만의 범례 창)
  function legendItemsHTML(g, clickable, ring, drawn) {
    const doms = domOrder(g).slice(0, 5);
    const on = (set, k) => !drawn || (drawn[set] && drawn[set].has(k));
    const btn = (f, sw, label) => (clickable
      ? `<button type="button" class="gr-lg-it${state.filter === f ? ' is-on' : ''}" data-gr-filter="${esc(f)}" aria-pressed="${state.filter === f}">${sw}<span>${esc(label)}</span></button>`
      : `<span class="gr-lg-it">${sw}<span>${esc(label)}</span></span>`);
    const row = (sw, label) => `<span class="gr-lg-it">${sw}<span>${esc(label)}</span></span>`;
    const cls = [
      ['only', t('grClsOnly')], ['shared', t('grClsShared')], ['peer', t('grClsPeer')],
    ].filter(([k]) => on('cls', k)).map(([k, nm]) => btn('cls:' + k, swatchSVG(`<circle class="gr-g gr-g-${k}" cx="11" cy="9" r="7"/>`), nm)).join('');
    const dom = doms.map((d, i) => [d, i]).filter(([, i]) => on('dom', i)).map(([d, i]) => btn('dom:' + d, swatchSVG(`<circle class="gr-n-c" cx="11" cy="9" r="6" style="fill:var(--gr-dom-${i})"/>`), d)).join('');
    const mk = [
      ['sole', `<g transform="translate(8 11)"><circle class="gr-n-c" r="5" style="fill:var(--gr-dom-4)"/>${markGlyph('sole', 5)}</g>`],
      ['peer-rel', `<g transform="translate(8 11)"><circle class="gr-n-c" r="5" style="fill:var(--gr-dom-4)"/>${markGlyph('peer-rel', 5)}</g>`],
      ['ours-wide', `<g transform="translate(8 7)"><circle class="gr-n-c" r="5" style="fill:var(--gr-dom-4)"/>${markGlyph('ours-wide', 5)}</g>`],
      ['ours-part', `<g transform="translate(8 7)"><circle class="gr-n-c" r="5" style="fill:var(--gr-dom-4)"/>${markGlyph('ours-part', 5)}</g>`],
      ['wait', '<g class="gr-n is-wait" transform="translate(11 9)"><circle class="gr-n-c" r="6" style="fill:var(--gr-dom-4)"/></g>'],
    ].filter(([m]) => on('marks', m)).map(([m, sw]) => row(swatchSVG(sw), t(MARK_KEY[m]))).join('')
      + (ring && (!drawn || drawn.ring) ? row(swatchSVG(`<g transform="translate(11 9)"><circle class="gr-n-c" r="5" style="fill:var(--gr-dom-4)"/>${ringSVG(7, 0.7)}</g>`), t('grLgRing')) : '')
      // 요청 43 5번: 필터 대상의 굵은 테두리(.is-flt .gr-n.is-on)와 번호 상자와 지시선(.gr-cl-num, .gr-cl-lead)은 그려졌을 때만
      + (!drawn || drawn.fltOn ? row(swatchSVG('<g class="gr-lg-flt" transform="translate(11 9)"><circle class="gr-n-c" r="6" style="fill:var(--gr-dom-4)"/></g>'), t('grLgFltOn')) : '')
      + (!drawn || drawn.call ? row(swatchSVG('<line class="gr-cl-lead" x1="1" y1="9" x2="8" y2="9"/><g class="gr-cl-num"><rect x="8" y="3" width="13" height="12" rx="2"/><path d="M13 7.4L14.8 6V12" fill="none" stroke="var(--ink-0)" stroke-width="1.25"/></g>'), t('grLgCallNum')) : '');
    const edges = [
      ['bundle', `<line class="gr-e gr-e-bundle" x1="2" y1="9" x2="20" y2="9" stroke-width="3"/>`, t('grLgBundle')],
      ['held', `<line class="gr-e gr-e-held" x1="2" y1="9" x2="20" y2="9"/>`, t('grLgHeldOne')],
      ['rel-inc', `<line class="gr-e gr-e-rel gr-e-rel-inc" x1="2" y1="9" x2="20" y2="9"/>`, t('grLgRelInc')],
      ['rel-uni', `<line class="gr-e gr-e-rel gr-e-rel-uni" x1="2" y1="9" x2="20" y2="9"/>`, t('grLgRelUni')],
      ['incmap', `<line class="gr-e gr-e-inc" x1="2" y1="9" x2="20" y2="9"/>`, t('grLgIncMap')],
      ['rec', `<line class="gr-e gr-e-rec" x1="2" y1="9" x2="20" y2="9"/>`, t('grLgRec')],
      ['sel', `<line class="gr-e gr-lg-sel" x1="2" y1="9" x2="20" y2="9"/>`, t('grLgSelEdge')],
    ].filter(([k]) => on('edges', k)).map(([, sw, nm]) => row(swatchSVG(sw), nm)).join('');
    const nodes = [
      ['anchor', `<g class="gr-a" transform="translate(11 9)"><circle class="gr-a-o" r="7.5"/><circle class="gr-a-c" r="4.5"/></g>`, t('grLgAnchor')],
      ['sum', `<g class="gr-x gr-x-sum" transform="translate(11 9)"><circle class="gr-x-c" r="6"/></g>`, t('grLgSum')],
    ].filter(([k]) => on('nodes', k)).map(([, sw, nm]) => row(swatchSVG(sw), nm)).join('');
    const sec = (cls2, head, items) => (items ? `<div class="gr-lg-sec${cls2}"><span class="gr-lg-h">${esc(head)}</span>${items}</div>` : '');
    return sec('', t('grLgCls'), cls) + sec(' is-2col', t('grLgNodeHead'), nodes) + sec(' is-2col', t('grPropDomain'), dom) + sec('', t('grLgMark'), mk) + sec(' is-2col', t('grLgEdgeHead'), edges);
  }

  // 그룹 기준(타사 3개사 이하는 보유 조합, 4개사 이상은 보유 타사 수 구간)이 바뀐 조건을 기억한다(8.1의 6번)
  const basis = { last: null, noteSig: null };
  function netLeftHTML(g, c) {
    const sc = sceneOf(g, c);
    const jd = judgeOf(g, c, sc);
    const now = sc.nPeer > 3 ? 'bin' : 'combo';
    const sig = sceneTypes(g, c).join(',');
    if (basis.last && basis.last !== now) basis.noteSig = sig;
    basis.last = now;
    // 0건인 비교 결과는 비활성으로 보이고 클릭해도 반응하지 않는다(켜져 있는 필터는 끌 수 있게 둔다)
    const fl = grp => FILTERS.filter(f => f.grp === grp).map(f => {
      const n = jd.counts[f.id] || 0, on = state.filter === 'f:' + f.id, off = !n && !on;
      return `<button type="button" class="gr-flt${on ? ' is-on' : ''}${off ? ' is-off' : ''}" data-gr-filter="f:${f.id}" aria-pressed="${on}"${off ? ` aria-disabled="true" title="${esc(t('grFilterZeroTip'))}"` : ''}><span>${esc(App.label(f.cause))}</span><span class="num">${fmt(n)}</span></button>`;
    }).join('');
    // 설명은 넓은 패널에서 전체 문장, 좁은 패널(1280x800)에서 짧은 문장(tab6.css 의 컨테이너 쿼리)
    const blk = (head, sub, grp) => `<div class="gr-flt-blk"><span class="gr-sec-k">${esc(t(head))}</span><p class="gr-flt-sub" title="${esc(t(sub))}"><span class="gr-fs-l">${esc(t(sub))}</span><span class="gr-fs-s">${esc(t(sub + 'S'))}</span></p><div class="gr-flts">${fl(grp)}</div></div>`;
    return `<div class="gr-flt-wrap">${blk('grFilterHead', 'grFilterSub', 'cmp')}${blk('grFilterStHead', 'grFilterStSub', 'st')}</div>
      ${legendBlockHTML(legendBodyHTML(g, c))}`;
  }

  function netCopyRows(g, c) {
    const sc = sceneOf(g, c);
    const jd = judgeOf(g, c, sc);
    const rows = [];
    sc.groups.forEach(grp => {
      const nm = groupLines(sc, grp)[0];
      grp.members.forEach(si => {
        const p = jd.per.get(si);
        const verd = p.cov ? p.cov.pv.filter(x => x.v).map(x => `${orgOf((txt.vinfo(x.peer) || {})['기관코드'])} ${App.cover.chipText(x.v)}`).join(', ') : '';
        rows.push([nm, g.N[si].l, domOf(g, si), p.marks.map(m => t(MARK_KEY[m])).join(', '), verd]);
      });
    });
    return rows;
  }

  // ---------- 오른쪽 읽기 영역(#z-right): 노드 상세, 엣지 속성, 다른 화면 이동 ----------
  function propTableHTML(props, extraRows = []) {
    const rows = extraRows.slice();
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === '') continue;
      const valStr = typeof v === 'boolean' ? (v ? '예' : '아니오') : String(v);
      rows.push([k, valStr]);
    }
    if (!rows.length) return '<p class="note">추가 속성이 없습니다.</p>';
    return `<dl class="kv">${rows.map(([k, v]) => `<dt>${esc(App.label(k))}</dt><dd${/^\d/.test(v) ? ' class="num"' : ''}>${esc(App.label(v))}</dd>`).join('')}</dl>`;
  }

  function crossTabButtonsHTML(g, n) {
    let stdId = '';
    if (n.k === NK['표준담보']) stdId = n.id;
    else if (n.k === NK['급부']) {
      const links = g.benStds.get(n.i) || [];
      if (links.length) stdId = g.N[links[0].std].id;
    }

    // 가입 관문에서 보기: 전체 표 창(tree)을 띄우지 않고 해당 종형을 고른 상태로 바로 연다(1-13)
    let gateVid = '';
    if (n.k === NK['종형']) gateVid = n.id;
    else if (n.k === NK['특약']) {
      const vList = g.riderVars.get(n.i) || [];
      if (vList.length) gateVid = g.N[vList[0]].id;
    } else if (n.k === NK['급부']) {
      const rList = g.benRiders.get(n.i) || [];
      if (rList.length) {
        const vList = g.riderVars.get(rList[0]) || [];
        if (vList.length) gateVid = g.N[vList[0]].id;
      }
    } else if (n.k === NK['회사'] && n.o) {
      const mVars = sceneTypes(g, App.ctx());
      const hitV = mVars.find(vi => g.N[vi] && g.N[vi].o === n.o);
      if (hitV != null) gateVid = g.N[hitV].id;
    }

    const coverFocus = stdId ? ` data-focus="s:${esc(stdId)}"` : '';
    const gateFocus = gateVid ? ` data-focus="g:${esc(gateVid)}"` : '';
    return `<div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:8px">
      ${ui.btn('담보 비교에서 보기', { sm: true, ghost: true, chev: true, attrs: `data-go="cover"${coverFocus}` })}
      ${ui.btn(t('grGoGateBtn'), { sm: true, ghost: true, chev: true, attrs: `data-go="gate"${gateFocus}` })}
    </div>`;
  }

  // 시장 동향 상세: 제목(핵심요약), 회사, 분류, 발표일자, 매체, 출처, 확률(확률 산정 모델이 낸 값)
  function buildNewsEv(g, ni) {
    const n = g.N[ni], p = n.p, pb = newsPub(g, ni);
    const org = pb ? orgLabel(g.N[pb.org].o) : '';
    const prob = p['판정확률'] != null && p['판정확률'] !== '' ? (+p['판정확률']).toFixed(2) : '';
    const rows = [[t('mkEvNewsOrg'), org], [t('mkEvNewsCat'), p['분류유형'] ? App.label(p['분류유형']) : ''], [t('mkEvNewsDate'), p['발표일자'] || ''],
      [t('mkEvNewsMedia'), p['매체명'] || ''], [t('grNewsWeekRow'), p['수집주차'] || ''], [t('grNewsStateRow'), p['선별상태'] ? App.label(p['선별상태']) : ''], [t('grNewsProbRow'), prob]]
      .filter(r => r[1] !== '');
    const q = App.S && App.S['시장소식'] ? App.S['시장소식']['인용안내'] : '';
    const url = p['출처URL'] ? `<p class="note mk-url" style="margin-top:6px">${esc(p['출처URL'])}</p><p class="note">${esc(t('mkEvNewsUrlNote'))}</p>` : '';
    const badges = [ui.tag(g.kindLabels[n.k])];
    if (org) badges.push(ui.tag(org));
    if (p['선별상태'] === 'below') badges.push(ui.tag(App.label('below')));
    return {
      kicker: t('grNodeKickerTpl', { kind: g.kindLabels[n.k] }),
      title: String(p['핵심요약'] || n.l),
      badges,
      body: `${q ? `<div class="ev-sec"><p class="note">${esc(q)}</p></div>` : ''}<div class="ev-sec"><h3>${esc(t('mkEvNewsSrcHead'))}</h3><dl class="kv">${rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd${/^\d/.test(v) ? ' class="num"' : ''}>${esc(v)}</dd>`).join('')}</dl>${url}
        ${prob ? `<p class="note">${esc(t('grNewsProbNote'))}</p>` : ''}</div>${idsHTML([[t('grPropId'), n.id]])}`,
    };
  }

  function buildNodeEv(g, ni) {
    const n = g.N[ni];
    if (!n) return null;
    if (n.k === NK['시장 동향']) return buildNewsEv(g, ni);
    const badges = [ui.tag(g.kindLabels[n.k])];
    if (n.o && n.k !== NK['회사']) badges.push(ui.tag(orgLabel(n.o)));
    // 해시와 내부 키, ...ID 는 접힌 ID 영역에만 두고, ID 를 가리키는 값은 이름으로 바꿔 보인다(5.6)
    const props = {};
    const idRows = [[t('grPropId'), n.id]];
    const extra = [];
    Object.entries(n.p || {}).forEach(([k, v]) => {
      if (v == null || v === '') return;
      if (ID_KEYS.has(k) || /ID$/.test(k) || k === '기관코드') { idRows.push([App.label(k), Array.isArray(v) ? v.join(', ') : v]); return; }
      props[k] = Array.isArray(v) ? v.map(x => App.label(String(x))).join(', ') : v;
    });
    if (n.p['추천표준담보ID']) extra.push([t('grRecStdRow'), nameOfId(g, n.p['추천표준담보ID'])]);
    if (n.k === NK['특약'] && n.p['갱신여부']) { props['갱신여부'] = renewText(ni) || n.p['갱신여부']; }
    const secs = [];
    const lk = (idx, label) => `<li><button type="button" class="cv-lk" data-gr-sel-idx="${idx}">${esc(label)}</button></li>`;
    if (n.k === NK['종형']) {
      const vs = g.summary && g.summary['종형'] && g.summary['종형'][n.id];
      if (vs) {
        if (vs['비교역할'] && props['비교역할'] == null) extra.push(['비교역할', App.label(vs['비교역할'])]);
        if (vs['판매종료일'] && props['판매종료일'] == null) extra.push(['판매종료일', vs['판매종료일']]);
        if (vs['특약수'] != null) extra.push([t('grRiderCntRow'), `${fmt(vs['특약수'])}개`]);
        if (vs['급부수'] != null) extra.push([t('grBenCntRow'), `${fmt(vs['급부수'])}개`]);
        if (vs['미연결급부'] != null) extra.push([t('grPropUnmappedBen'), `${fmt(vs['미연결급부'])}개`]);
        const bd = vs['보장분야별'] || {};
        const dc = domOrder(g).filter(d => bd['CAT:' + d] != null).map(d => `${d} ${fmt(bd['CAT:' + d])}`).join(', ');
        if (dc) extra.push([t('grDomCntRow'), dc]);
        if (App.isGateOnlyRole(vs['비교역할']) || vs['비교역할'] === '직전개정시연' || vs['판매종료일']) {
          secs.push(`<div class="ev-sec"><p class="note">${esc(vs['판매종료일'] ? t('grVarEndNoteTpl', { dt: vs['판매종료일'] }) : t('grVarGateOnlyNote'))}</p></div>`);
        }
      }
      const rv = revOf(g, ni);
      if (rv) extra.push([t('grRevPrevRow'), `${fullVarName(g, rv.prev)} (${t('grRevLineTpl', { a: fmt(+(rv.p['신설'] || 0)), b: fmt(+(rv.p['변경'] || 0)), c: fmt(+(rv.p['종료'] || 0)), del: App.label('종료') })})`]);
      const cons = (g.varRiders.get(ni) || []).reduce((a, ri) => a.concat(g.adj[ri].filter(x => x.isOut && x.ek === EK['결합제약'])), []);
      if (cons.length) extra.push([g.ekindLabels[EK['결합제약']], `${fmt(cons.length)}건`]);
      if (rv && state.preset === 'variant' && state.vf.rev && state.varIdx === ni) {
        const po = prevOnlyRiders(g, ni);
        secs.push(`<div class="ev-sec"><h3>${esc(t('grRevOnlyHeadTpl', { n: fmt(po.length) }))}</h3>${po.length ? `<ul class="evl gr-glist">${po.map(ri => `<li>${esc(g.N[ri].l)}</li>`).join('')}</ul>` : ''}</div>`);
      }
    } else if (n.k === NK['특약']) {
      if (state.preset === 'variant' && state.vf.rev) { const rv = revOf(g, state.varIdx); if (rv && !lineageHas(g, ni, rv.prev)) extra.push([t('grRevToggle'), t('grRevNew')]); }
      const bs = g.riderBens.get(ni) || [];
      if (bs.length) secs.push(`<div class="ev-sec"><h3>${esc(g.kindLabels[NK['급부']])}</h3><ul class="evl gr-glist">${bs.map(b => lk(b, g.N[b].l)).join('')}</ul></div>`);
    } else if (n.k === NK['급부']) {
      const ss = (g.benStds.get(ni) || []).map(x => x.std);
      if (ss.length) secs.push(`<div class="ev-sec"><h3>${esc(g.kindLabels[NK['표준담보']])}</h3><ul class="evl gr-glist">${ss.map(s => `<li><button type="button" class="cv-lk" data-gr-go-std="${s}">${esc(g.N[s].l)}</button></li>`).join('')}</ul></div>`);
    } else if (n.k === NK['표준담보'] && state.preset !== 'cover') {
      secs.push(`<div class="ev-sec">${ui.btn(t('grGoCoverStdBtn'), { sm: true, main: true, chev: true, attrs: `data-gr-go-std="${ni}"` })}</div>`);
    } else if (n.k === NK['회사']) {
      const news = g.adj[ni].filter(x => x.ek === EK['발표'] && g.N[x.j].k === NK['시장 동향']).map(x => x.j)
        .sort((a, b) => String(g.N[b].p['발표일자'] || '').localeCompare(String(g.N[a].p['발표일자'] || '')) || a - b);
      secs.push(`<div class="ev-sec"><h3>${esc(t('grOrgNewsHeadTpl', { n: fmt(news.length) }))}</h3>${news.length ? `<ul class="evl gr-glist">${news.map(x => lk(x, `${g.N[x].p['발표일자'] || ''} ${g.N[x].l}`)).join('')}</ul>` : ''}</div>`);
    } else if (n.k === NK['시장 동향']) {
      const q = App.S && App.S['시장소식'] ? App.S['시장소식']['인용안내'] : '';
      if (q) secs.push(`<div class="ev-sec"><p class="note">${esc(q)}</p></div>`);
    }
    const body = `<div class="ev-sec"><h3>${esc(t('grNodePropHead'))}</h3>${propTableHTML(props, extra)}${crossTabButtonsHTML(g, n)}</div>${secs.join('')}${idsHTML(idRows)}`;
    return {
      kicker: t('grNodeKickerTpl', { kind: g.kindLabels[n.k] }),
      title: n.k === NK['회사'] ? orgLabel(n.o) : n.l,
      badges,
      body,
    };
  }




  function buildMkCatEv(g, cat) {
    const c = App.ctx();
    const d = mkData(g, c);
    const items = d.news.filter(ni => d.catOf(ni) === cat)
      .sort((a, b) => String(g.N[b].p['발표일자'] || '').localeCompare(String(g.N[a].p['발표일자'] || '')) || a - b);
    const byOrg = new Map();
    items.forEach(ni => {
      const pb = newsPub(g, ni);
      if (!pb) return;
      const code = g.N[pb.org].o;
      if (!byOrg.has(pb.org)) byOrg.set(pb.org, { oi: pb.org, code, name: orgLabel(code), cnt: 0 });
      byOrg.get(pb.org).cnt += 1;
    });
    const orgList = Array.from(byOrg.values()).sort((a, b) => b.cnt - a.cnt || a.name.localeCompare(b.name));
    const orgRows = orgList.map(o => `<dt><button type="button" class="cv-lk" data-gr-sel-idx="${o.oi}">${esc(o.name)}</button></dt><dd class="num">${esc(t('grNewsCntTpl', { n: fmt(o.cnt) }))}</dd>`).join('');
    const itemRows = items.map(ni => {
      const n = g.N[ni], p = n.p, pb = newsPub(g, ni);
      const org = pb ? orgLabel(g.N[pb.org].o) : '';
      const dt = p['발표일자'] || '';
      const title = String(p['핵심요약'] || n.l);
      const meta = [dt, org, p['매체명'] || ''].filter(Boolean).join(', ');
      const below = p['선별상태'] === 'below' ? ' ' + ui.tag(App.label('below')) : '';
      return `<li><button type="button" class="cv-lk" data-gr-sel-idx="${ni}">${esc(title)}</button>${below}${meta ? `<p class="note">${esc(meta)}</p>` : ''}</li>`;
    }).join('');
    const badges = [
      ui.tag(t('grMkCatNode')),
      ui.tag(t('grNewsCntTpl', { n: fmt(items.length) })),
      ui.tag(t('grMkCatOrgCntTpl', { n: fmt(orgList.length) })),
    ];
    const body = items.length
      ? `<div class="ev-sec"><h3>${esc(t('grMkCatByOrgHead'))}</h3><dl class="kv">${orgRows}</dl></div>
        <div class="ev-sec"><h3>${esc(t('grMkCatListHeadTpl', { n: fmt(items.length) }))}</h3><ul class="evl gr-glist">${itemRows}</ul></div>`
      : `<div class="ev-sec"><p class="note">${esc(t('grMkCatEmpty'))}</p></div>`;
    return {
      kicker: t('grNodeKickerTpl', { kind: t('grMkCatNode') }),
      title: App.label(cat),
      badges,
      body,
    };
  }

  function pick(key) {
    syncLegend();
    const g = ensureGraph();
    if (key.startsWith('mkc:')) {
      const cat = key.slice(4);
      state.selCat = 'MKC:' + cat;
      state.selStd = null;
      state.selGroup = null;
      state.selNode = null;
      state.selEdge = null;
      return buildMkCatEv(g, cat);
    }
    if (key.startsWith('n:')) {
      const id = key.slice(2);
      const ni = g.byId.get(id);
      if (ni == null) return null;
      state.selCat = null;
      if (state.preset === 'cover' && g.N[ni].k === NK['표준담보'] && sceneOf(g, App.ctx()).info.has(ni)) {
        state.selStd = ni;
        state.selGroup = null;
        state.selNode = null;
        state.selEdge = null;
        return buildStdEv(g, ni);
      }
      state.selNode = ni;
      state.focusNode = ni;
      state.selEdge = null;
      const ev = buildNodeEv(g, ni);
      // 펼친 특약과 급부에서 그 종형의 종형 구성으로 넘어간다(4.11)
      if (ev && state.preset === 'cover' && (g.N[ni].k === NK['특약'] || g.N[ni].k === NK['급부'])) {
        const vi = net.ex && net.ex.nodes.find(nd => nd.ni === ni) ? net.lay.anc[net.ex.nodes.find(nd => nd.ni === ni).slot].vi : varOfNode(g, ni);
        if (vi != null) ev.body = `<div class="ev-sec">${ui.btn(t('grOpenVarBtn'), { sm: true, main: true, chev: true, attrs: `data-gr-open-var="${vi}"` })}</div>` + ev.body;
      }
      return ev;
    }
    if (key.startsWith('grp:')) {
      state.selGroup = key.slice(4);
      state.selStd = null;
      state.selNode = null;
      state.selEdge = null;
      state.selCat = null;
      return buildGroupEv(g, key.slice(4));
    }
    if (key.startsWith('edge:')) {
      const ek = key.slice(5);
      state.selEdge = ek;
      state.selCat = null;
      return buildNetEdgeEv(g, ek);
    }
    return null;
  }

  function defaultEv() {
    syncLegend();
    const g = ensureGraph();
    const isNet = state.preset === 'cover';
    const sc = isNet ? sceneOf(g, App.ctx()) : null;
    const al = alt.lay;
    const visTotal = isNet ? sc.stds.length + sc.types.length : al ? al.nodes.length + (al.kind === 'vt' ? 1 : 0) : 0;
    const edgeTotal = isNet ? (net.lay ? net.lay.bundles.length : 0) : al ? al.edges.length : 0;
    return {
      kicker: t('evKickerDefault'),
      title: t('grEvTitle'),
      badges: [ui.tag(`노드 ${fmt(visTotal)}`), ui.tag(`엣지 ${fmt(edgeTotal)}`)],
      body: `<div class="ev-sec"><p>${esc(isNet ? t('grNetEvBody') : state.preset === 'variant' ? t('grVtEvBody') : t('grMkEvBody'))}</p>
        <dl class="kv" style="margin-top:8px">
          <dt>전체 노드</dt><dd class="num">${fmt(g.N.length)}개</dd>
          <dt>전체 엣지</dt><dd class="num">${fmt(g.E.length)}개</dd>
          <dt>자료 기준</dt><dd class="num">${esc(String(g.snapshotAt || '').replace('T', ' ').slice(0, 16))}</dd>
        </dl>
      </div>`,
    };
  }

  function renderZones({ left, center, ctx: c }) {
    ensureGraph();
    lastLeftEl = left;
    lastCenterEl = center;
    const sig = scopeSig(c);
    if (!trail.length || sig !== lastScopeSig) {
      const keepSel = state.preset === 'cover' && lastScopeSig ? state.selStd : null;
      const hadSel = App.state.sel.graph != null;
      lastScopeSig = sig;
      const keepFilter = state.filter;
      initPresetState(state.preset || 'cover', c, false);
      state.filter = keepFilter;
      // 선택한 담보가 새 조건에서도 화면에 있으면 선택을 유지하고(새 위치에서 다시 펼침), 없으면 푼다(4.9의 4번)
      const g = ensureGraph();
      if (keepSel != null && sceneOf(g, c).info.has(keepSel)) {
        state.selStd = keepSel;
        recordTrail(g.N[keepSel].l, true);
        requestAnimationFrame(() => { if (state.selStd === keepSel) App.select('n:' + g.N[keepSel].id, { animate: false, push: false, focus: false }); });
      } else if (hadSel && state.preset === 'cover') {
        requestAnimationFrame(() => { if (App.state.sel.graph != null && state.selStd == null) App.unselect({ push: false, restoreFocus: false }); });
      }
    }
    renderLeftZone(left);
    if (left && !left.dataset.grMoreWatch) {
      left.dataset.grMoreWatch = '1';
      left.addEventListener('scroll', () => { if (App.state.tab === 'graph') syncLeftMore(); }, { passive: true });
    }
    watchLegBtn();
    syncLegBtn();
    rerenderGraph(false);
    syncLegend();
  }


  // 종형 구성 보기에 쓸 종형: 종형은 그 자신, 특약과 급부는 그 노드가 속한 첫 종형
  function varOfNode(g, ni) {
    const n = g.N[ni];
    if (n.k === NK['종형']) return ni;
    let ri = n.k === NK['특약'] ? ni : null;
    if (n.k === NK['급부']) ri = (g.benRiders.get(ni) || [])[0];
    const vl = ri != null ? (g.riderVars.get(ri) || []) : [];
    return vl.length ? vl[0] : null;
  }

  function jumpToAnyNode(ni, c) {
    const g = ensureGraph();
    const n = g.N[ni];
    if (!n) return;
    if (n.k === NK['표준담보']) {
      if (!sceneOf(g, c).info.has(ni)) { App.toast(t('grNotInScene')); return; }
      netSelectStd(ni, { rerender: true });
      return;
    }
    if (n.k === NK['보장 대분류']) {
      pushUndo();
      if (state.preset !== 'cover') initPresetState('cover', c, true);
      state.filter = 'dom:' + n.l;
      if (lastLeftEl) renderLeftZone(lastLeftEl);
      rerenderGraph(false);
      return;
    }
    if (n.k === NK['종형'] && state.preset === 'cover' && sceneOf(g, c).types.includes(ni)) {
      pushUndo();
      state.selStd = null;
      state.selGroup = null;
      state.selNode = ni;
      recordTrail(n.l, true);
      rerenderGraph(false);
      App.select('n:' + n.id, { animate: true, focus: false });
      // 검색한 종형이 지금 앵커에 있으면 그 앵커로 포커스를 옮긴다(4.6)
      const a = net.lay && net.lay.anc.find(x => x.vi === ni);
      const svg = lastCenterEl && lastCenterEl.querySelector('#gr-net-svg');
      const el = a && svg && svg.querySelector(`[data-gr-fk="${CSS.escape('a:' + a.key)}"]`);
      if (el) { net.selFk = 'a:' + a.key; setRoving(svg, el); try { el.focus({ preventScroll: true }); } catch (e) { /* */ } }
      return;
    }
    // 종형은 그 종형의 종형 구성, 특약과 급부는 그 종형의 종형 구성에서 그 노드, 회사와 시장 동향은 시장 동향 보기(4.6)
    if (n.k === NK['종형']) { openAlt('variant', ni, null); return; }
    if (n.k === NK['특약'] || n.k === NK['급부']) {
      const vi = varOfNode(g, ni);
      if (vi == null) return;
      openAlt('variant', vi, ni);
      return;
    }
    if (n.k === NK['시장 동향'] || n.k === NK['회사']) openAlt('news', null, ni);
  }


  function focus(target, _body, c) {
    if (!target) return;
    const g = ensureGraph();
    const curC = c || App.ctx();
    const s = String(target);
    let ni = null;
    if (s.startsWith('std:')) {
      ni = g.byId.get(s.slice(4));
    } else if (s.startsWith('var:')) {
      const vid = s.slice(4);
      ni = g.byId.get(vid);
      if (ni == null) {
        const vInfo = txt.vinfo(vid);
        if (vInfo && vInfo['기관코드']) ni = g.byId.get('ORG:' + vInfo['기관코드']);
      }
    } else if (s.startsWith('org:')) {
      ni = g.byId.get('ORG:' + s.slice(4));
    } else if (s.startsWith('news:')) {
      const q = s.slice(5);
      ni = g.byId.get(q) ?? (g.N.find(n => n.k === NK['시장 동향'] && (n.o === q || n.l.includes(q))) || {}).i;
    } else {
      ni = g.byId.get(s);
    }
    if (ni != null) jumpToAnyNode(ni, curC);
  }

  function updateSearchSugg(qVal) {
    const g = ensureGraph();
    const sugg = lastLeftEl && lastLeftEl.querySelector('#gr-sugg');
    if (!sugg) return;
    state.query = qVal;
    const q = qVal.trim().toLowerCase();
    if (!q) { sugg.hidden = true; sugg.innerHTML = ''; return; }
    const pri = { [NK['표준담보']]: 0, [NK['종형']]: 1, [NK['특약']]: 2, [NK['회사']]: 3, [NK['보장 대분류']]: 4, [NK['시장 동향']]: 5, [NK['급부']]: 6 };
    const hits = g.N.filter(n => n.l.toLowerCase().includes(q) || n.id.toLowerCase().includes(q))
      .sort((a, b) => (pri[a.k] ?? 9) - (pri[b.k] ?? 9) || a.l.length - b.l.length)
      .slice(0, 12);
    if (!hits.length) {
      sugg.innerHTML = '<div class="gr-sugg-empty">일치하는 검색 결과가 없습니다.</div>';
      sugg.hidden = false;
      return;
    }
    sugg.innerHTML = hits.map(n => `<button type="button" class="gr-sugg-it" data-gr-sugg="${n.i}">
      <span class="gr-sugg-k">${esc(g.kindLabels[n.k])}</span>
      <span class="gr-sugg-n">${esc(n.l)}</span>
      ${n.o ? `<span class="gr-sugg-o">${esc(orgLabel(n.o))}</span>` : ''}
    </button>`).join('');
    sugg.hidden = false;
  }

  // ---------- 엣지 가리킴 칩과 조준 표식 반응(1-2) ----------
  function showEdgeHoverChip(eg) {
    if (!lastCenterEl || !eg) return;
    const chip = lastCenterEl.querySelector('#gr-edge-chip');
    if (!chip) return;
    if (hoveredEdgeEl && hoveredEdgeEl !== eg) hoveredEdgeEl.classList.remove('is-hot');
    hoveredEdgeEl = eg;
    eg.classList.add('is-hot');
    chip.textContent = eg.dataset.chip || '';
    chip.style.setProperty('--ec-x', (eg.dataset.cx || 0) + 'px');
    chip.style.setProperty('--ec-y', (eg.dataset.cy || 0) + 'px');
    chip.classList.remove('is-press');
    chip.hidden = false;
    App.aim.set(chip);
  }

  function clearEdgeHoverChip() {
    if (hoveredEdgeEl) {
      hoveredEdgeEl.classList.remove('is-hot');
      hoveredEdgeEl = null;
    }
    if (!lastCenterEl) return;
    const chip = lastCenterEl.querySelector('#gr-edge-chip');
    if (chip && !chip.hidden) {
      chip.classList.remove('is-press');
      chip.hidden = true;
    }
  }

  function reselectFromState() {
    const g = ensureGraph();
    const o = { animate: false, push: false, focus: false };
    if (state.selEdge) App.select('edge:' + state.selEdge, o);
    else if (state.selCat) App.select('mkc:' + state.selCat.slice(4), o);
    else if (state.selStd != null) App.select('n:' + g.N[state.selStd].id, o);
    else if (state.selGroup) App.select('grp:' + state.selGroup, o);
    else if (state.selNode != null) App.select('n:' + g.N[state.selNode].id, o);
    else App.unselect({ push: false, restoreFocus: false });
  }

  // 담보별 연결의 호버: 포인터에서 가장 가까운 노드 중심까지 max(r + 4, 12)px 이하면 그 노드(3.7)
  document.addEventListener('pointermove', e => {
    if (App.state.tab !== 'graph' || e.pointerType === 'touch' || !net.lay) return;
    const svg = e.target.closest && e.target.closest('#gr-net-svg');
    if (!svg) { if (net.hover) netHover(null); return; }
    netHover(netHit(svg, e.clientX, e.clientY));
  }, { passive: true });

  // 포커스는 호버와 같은 포커스 표시로 보인다(4.7)
  document.addEventListener('focusin', e => {
    if (App.state.tab !== 'graph' || !net.lay) return;
    const el = e.target.closest && e.target.closest('#gr-net-svg [data-gr-fk]');
    if (!el) return;
    setRoving(el.closest('#gr-net-svg'), el);
    // 키보드 포커스일 때만 호버와 같은 강조를 보인다(마우스 클릭으로 생긴 포커스는 포인터 위치가 정한다)
    let vis = true;
    try { vis = el.matches(':focus-visible'); } catch (err) { /* */ }
    if (vis) netHover(hitOfEl(el));
  });
  document.addEventListener('focusout', e => {
    if (App.state.tab !== 'graph' || !net.lay) return;
    const to = e.relatedTarget;
    if (e.target.closest && e.target.closest('#gr-net-svg') && !(to && to.closest && to.closest('#gr-net-svg'))) netHover(null);
  });

  // ---------- 종형 구성 보기(6절)와 시장 동향 보기(7절) ----------
  // 두 보기는 담보별 연결과 같은 그래프 영역(#gr-net)에 SVG 하나로 그린다. 수는 summary, 엣지 속성, 집합의 크기에서만 읽는다
  const VT_MARGIN = 14, VT_RHO = { r: 0.42, b: 0.67, s: 0.90 }, VT_R = { r: 5, b: 4.5, s: 6 };
  // VT_BOX: 가운데 종형 상자(오른쪽 VT_GO 폭은 클릭 표시 칸), VT_LB_PAD: 이름표 뒤에서 선을 끊는 여백
  const VT_GAP = 14, VT_STD_GAP = 16, VT_STD_PAD = 12, VT_BOX = [188, 46], VT_GO = 22, VT_LB_PAD = 2, VT_LBL_MAX = 16, VT_LBL_H = 16;
  const VT_SECTOR_MIN = 10, VT_SECTOR_PAD = 1;
  const MK_RO = 14, MK_RN = 7, MK_RC = 11, MK_MX = 96, MK_MY = 24, MK_CAT_RHO = 0.36, MK_CAT_GAP = 96, MK_U = 0.5;
  // 보이는 동향이 MK_TITLE_N 건 이하면 날짜 옆에 제목 앞부분(MK_TITLE_LEN 글자, 자리가 없으면 더 짧게)을 붙인다
  const MK_TITLE_N = 12, MK_TITLE_LEN = [16, 10];
  const MK_NONE = { week: 'grNewsNoneWeek', allweek: 'grNewsNoneAllWeek', all: 'grNewsNoneAll' };
  const alt = { lay: null };
  const vtCache = new Map();

  // 기준 타원: 둘레를 720등분한 누적 길이 표로 둘레 비율 t(0 이 12시, 시계 방향)를 각도로 바꾼다(6절 2, 3번)
  function ringOf(W, H) {
    const cx = W / 2, cy = H / 2, rx = W / 2 - VT_MARGIN, ry = H / 2 - VT_MARGIN, m = 720;
    const th = [], cum = [0];
    for (let k = 0; k <= m; k++) th.push(-Math.PI / 2 + 2 * Math.PI * k / m);
    for (let k = 0; k < m; k++) cum.push(cum[k] + Math.hypot(rx * (Math.cos(th[k + 1]) - Math.cos(th[k])), ry * (Math.sin(th[k + 1]) - Math.sin(th[k]))));
    const P = cum[m];
    const theta = tt => {
      const s = (((tt % 1) + 1) % 1) * P;
      let lo = 0, hi = m;
      while (hi - lo > 1) { const md = (lo + hi) >> 1; if (cum[md] <= s) lo = md; else hi = md; }
      const f = (s - cum[lo]) / ((cum[lo + 1] - cum[lo]) || 1);
      return th[lo] + f * (th[lo + 1] - th[lo]);
    };
    const normal = a => { const nx = Math.cos(a) / rx, ny = Math.sin(a) / ry, n = Math.hypot(nx, ny) || 1; return [nx / n, ny / n]; };
    const pt = (tt, rho, off) => {
      const a = theta(tt);
      let x = cx + rho * rx * Math.cos(a), y = cy + rho * ry * Math.sin(a);
      if (off) { const [nx, ny] = normal(a); x += off * nx; y += off * ny; }
      return [x, y];
    };
    return { cx, cy, rx, ry, P, theta, normal, pt };
  }
  function circMean(ts) {
    let sx = 0, sy = 0;
    ts.forEach(v => { sx += Math.cos(2 * Math.PI * v); sy += Math.sin(2 * Math.PI * v); });
    return ((Math.atan2(sy, sx) / (2 * Math.PI)) % 1 + 1) % 1;
  }
  // 차례를 지키는 1차원 최소제곱 배치(PAVA). 다 들어가지 않으면 간격을 줄여 돌려준다
  function pavaSpread(targets, lo, hi, gap) {
    const n = targets.length;
    if (!n) return [[], gap];
    if (hi < lo) lo = hi = (lo + hi) / 2;
    if (n > 1 && hi - lo < gap * (n - 1)) gap = (hi - lo) / (n - 1);
    const blocks = [];
    targets.forEach((v, i) => {
      blocks.push([v - i * gap, 1]);
      while (blocks.length > 1 && blocks[blocks.length - 2][0] / blocks[blocks.length - 2][1] > blocks[blocks.length - 1][0] / blocks[blocks.length - 1][1]) {
        const [s2, c2] = blocks.pop();
        blocks[blocks.length - 1][0] += s2;
        blocks[blocks.length - 1][1] += c2;
      }
    });
    const out = [];
    blocks.forEach(([s, c]) => { for (let k = 0; k < c; k++) out.push(s / c); });
    const umax = hi - (n - 1) * gap;
    return [out.map((v, i) => Math.min(Math.max(v, lo), umax) + i * gap), gap];
  }
  // 간격이 모자랄 때 안팎으로 엇갈리는 폭(이웃 두 노드의 실제 거리가 gap 이 되게)
  function zigzag(gEff, gap) {
    if (gEff >= gap - 1e-9) return 0;
    const g2 = gap * 1.06;
    return Math.sqrt(Math.max(0, g2 * g2 - gEff * gEff)) / 2;
  }
  // 원 하나에서 목표 t 의 차례를 지키며 간격을 둔다. 가장 큰 빈 구간에서 끊어 직선으로 편 뒤 PAVA
  function circSpread(items, P, gap) {
    const out = new Map();
    if (!items.length) return out;
    const its = items.map(([k, v]) => [k, ((v % 1) + 1) % 1]).sort((a, b) => a[1] - b[1] || String(a[0]).localeCompare(String(b[0])));
    const n = its.length;
    const gaps = its.map((x, i) => (((its[(i + 1) % n][1] - x[1]) % 1 + 1) % 1) || (n === 1 ? 1 : 0));
    let cut = 0;
    gaps.forEach((v, i) => { if (v > gaps[cut]) cut = i; });
    const order = its.map((_, i) => its[(cut + 1 + i) % n]);
    const base = order[0][1];
    const lin = order.map(x => (((x[1] - base) % 1 + 1) % 1) * P);
    const slack = Math.max(0, (gaps[cut] * P - gap) / 2);
    let [pos, gEff] = pavaSpread(lin, lin[0] - slack, lin[n - 1] + slack, gap);
    if (n * gap > P) { gEff = P / n; pos = lin.map((_, i) => lin[0] + i * gEff); }
    const off = zigzag(gEff, gap);
    order.forEach(([k], i) => out.set(k, [((base + pos[i] / P) % 1 + 1) % 1, off ? (i % 2 ? off : -off) : 0]));
    return out;
  }
  // 보장 대분류 부채꼴: 크기는 (사전 담보 수와 10 가운데 큰 값) + 1 에 비례, 담보의 목표 t 는 사전 차례로 고정(6절 4번)
  function sectorTable(g) {
    if (g.vtSectors) return g.vtSectors;
    const doms = domOrder(g);
    const lists = new Map(doms.map(d => [d, []]));
    g.N.forEach(n => { if (n.k === NK['표준담보']) { const d = domOf(g, n.i); if (lists.has(d)) lists.get(d).push(n.i); } });
    const w = doms.map(d => Math.max(lists.get(d).length, VT_SECTOR_MIN) + VT_SECTOR_PAD);
    const tot = w.reduce((a, b) => a + b, 0) || 1;
    const sectors = [], target = new Map();
    let a = 0;
    doms.forEach((d, i) => {
      const b = a + w[i] / tot;
      sectors.push({ dom: d, a, b });
      const ss = lists.get(d);
      ss.forEach((si, k) => target.set(si, a + (b - a) * (k + 1) / (ss.length + 1)));
      a = b;
    });
    g.vtSectors = { sectors, target };
    return g.vtSectors;
  }
  const eOf = (g, s, tIdx, ek) => { const x = g.adj[s].find(y => y.isOut && y.j === tIdx && y.ek === ek); return x ? x.e : -1; };
  function revOf(g, vi) {
    if (vi == null) return null;
    const x = g.adj[vi].find(y => !y.isOut && y.ek === EK['개정']);
    return x ? { prev: x.j, e: x.e, p: g.E[x.e].p || {} } : null;
  }
  // 특약계보에 직전 종형이 없으면 "직전 개정에 없음"(6절 10번)
  function lineageHas(g, ri, vi) {
    const tab = g.summary && g.summary['특약계보'] && g.summary['특약계보'][g.N[ri].o];
    const key = g.N[ri].p['특약계보키'];
    const list = tab && key ? tab[key] : null;
    return Array.isArray(list) && list.includes(vi);
  }
  function prevOnlyRiders(g, vi) {
    const rv = revOf(g, vi);
    if (!rv) return [];
    return (g.varRiders.get(rv.prev) || []).filter(ri => !lineageHas(g, ri, vi));
  }
  const RENEW_KEY = { 갱신: 'grRenewY', 비갱신: 'grRenewN' };
  const renewText = ri => { const v = ensureGraph().N[ri].p['갱신여부']; return RENEW_KEY[v] ? t(RENEW_KEY[v]) : ''; };
  const riderBody = l => String(l || '').replace(/^무배당 /, '');
  const clipName = s => (s.length > VT_LBL_MAX ? s.slice(0, VT_LBL_MAX) + '…' : s);
  // 요청 43 4번: 이름을 자르지 않고 두 줄 이상으로 나눈다. 끊는 자리는 띄어쓰기, 괄호 앞뒤, 그 밖의 글자 사이 순으로 고르고,
  // 괄호 안은 되도록 피한다. maxW 는 줄 너비 상한(0이면 글자 수 VT_LBL_MAX 로 어림). 줄이 maxW 를 넘으면 줄 수를 늘린다
  const VT_NAME_LH = 16, VT_BOX_XW = 28;
  function wrapName(s, maxW, weight) {
    const w = x => textW(x, weight);
    const fits = x => (maxW ? w(x) <= maxW : x.length <= VT_LBL_MAX);
    if (fits(s)) return [s];
    const breaks = [];
    let depth = 0;
    for (let i = 1; i < s.length; i++) {
      const prev = s[i - 1], ch = s[i];
      if (prev === '(') depth += 1;
      else if (prev === ')') depth = Math.max(0, depth - 1);
      const cost = ch === ' ' ? 0 : (prev === ')' || ch === '(' ? 1 : 3) + (depth > 0 ? 6 : 0) + (ch === ')' ? 3 : 0);
      if (ch === ' ' || prev !== ' ') breaks.push([i, cost + (ch === ' ' && depth > 0 ? 4 : 0)]);
    }
    const cut = (a, b) => [s.slice(0, a).trim(), s.slice(b).trim()];
    let best = null;
    breaks.forEach(([i, cost]) => {
      const [p, q] = cut(i, s[i] === ' ' ? i + 1 : i);
      if (!p || !q || !fits(p) || !fits(q)) return;
      const sc = Math.max(w(p), w(q)) * 0.08 + cost * 4;
      if (!best || sc < best[0]) best = [sc, [p, q]];
    });
    if (best) return best[1];
    // 두 줄로 안 맞으면 글자 단위로 채워 가며 줄을 늘린다(띄어쓰기 자리를 우선)
    const out = [];
    let cur = '';
    Array.from(s).forEach(ch => {
      if (cur && !fits(cur + ch)) {
        const sp = cur.lastIndexOf(' ');
        if (sp > 0 && ch !== ' ') { out.push(cur.slice(0, sp)); cur = cur.slice(sp + 1) + ch; } else { out.push(cur); cur = ch === ' ' ? '' : ch; }
      } else cur += ch;
    });
    if (cur) out.push(cur);
    return out;
  }
  // 종형 구성 보기의 특약 라벨: 특약마다 반복되는 꼬리(갱신형 표기, 고지통합, 약관 버전 TA1.1, 상품 코드, 무배당)를 떼어
  // 핵심 이름이 말줄임에 가려지지 않게 한다. 갱신 여부는 라벨 끝에 따로 붙고, 전체 이름은 툴팁과 상세 패널에 남는다(비평 5번)
  const riderCore = l => {
    const s = riderBody(l).replace(/\s*\((?:\d+년)?(?:비)?갱신형\)|\s*\(고지통합\)|\s*\(K?TA\d+(?:\.\d+)?\)|\s*무배당|^\[(?:비)?갱신형\]|\s+\d{4}$/g, '').trim();
    return s || riderBody(l);
  };
  const boxOv = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
  const cbox = (x, y, r) => [x - r, y - r, x + r, y + r];
  function segBox(p, q, b) {
    let t0 = 0, t1 = 1;
    const dx = q[0] - p[0], dy = q[1] - p[1];
    const cl = (pp, qq) => { if (pp === 0) return qq >= 0; const r = qq / pp; if (pp < 0) { if (r > t1) return false; if (r > t0) t0 = r; } else { if (r < t0) return false; if (r < t1) t1 = r; } return true; };
    return cl(-dx, p[0] - b[0]) && cl(dx, b[2] - p[0]) && cl(-dy, p[1] - b[1]) && cl(dy, b[3] - p[1]);
  }
  function segX(a, b, c, d) {
    const o = (p, q, r) => (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]);
    const d1 = o(a, b, c), d2 = o(a, b, d), d3 = o(c, d, a), d4 = o(c, d, b);
    return ((d1 > 0 && d2 < 0) || (d1 < 0 && d2 > 0)) && ((d3 > 0 && d4 < 0) || (d3 < 0 && d4 > 0));
  }
  function polyCross(p, q) {
    let n = 0;
    for (let i = 0; i < p.length - 1; i++) for (let j = 0; j < q.length - 1; j++) if (segX(p[i], p[i + 1], q[j], q[j + 1])) n++;
    return n;
  }
  const segCircleDist = (a, b, c) => {
    const dx = b[0] - a[0], dy = b[1] - a[1], L2 = dx * dx + dy * dy || 1;
    const u = Math.max(0, Math.min(1, ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / L2));
    return Math.hypot(a[0] + u * dx - c[0], a[1] + u * dy - c[1]);
  };
  const quadPts = (p0, c, p1, k) => Array.from({ length: k + 1 }, (_, i) => { const u = i / k; return [(1 - u) * (1 - u) * p0[0] + 2 * (1 - u) * u * c[0] + u * u * p1[0], (1 - u) * (1 - u) * p0[1] + 2 * (1 - u) * u * c[1] + u * u * p1[1]]; });
  const ptsBox = pts => { let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity; pts.forEach(([x, y]) => { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }); return [x0, y0, x1, y1]; };
  // 직선을 상자 가장자리에서 자른다(가운데 상자에서 특약으로 가는 포함 엣지)
  function clipToBox(cx, cy, hw, hh, x, y) {
    const dx = x - cx, dy = y - cy;
    const s = Math.min(dx ? hw / Math.abs(dx) : Infinity, dy ? hh / Math.abs(dy) : Infinity);
    return [cx + dx * Math.min(1, s), cy + dy * Math.min(1, s)];
  }
  // 라벨 27곳: 바깥 방향, 오른쪽, 왼쪽, 위, 아래, 대각 넷, 같은 아홉 방향으로 8px, 18px 더(6절 11번)
  function labelCands(x, y, r, w, h, nx, ny) {
    const out = [];
    [0, 8, 18].forEach(ex => {
      const d = r + 3 + ex;
      let ob;
      if (Math.abs(nx) >= 0.35) { const lx = nx > 0 ? x + d : x - d - w; ob = [lx, y - h / 2]; }
      else { const ly = ny > 0 ? y + d : y - d - h; ob = [x - w / 2, ly]; }
      const k = 0.7 * d;
      [ob, [x + d, y - h / 2], [x - d - w, y - h / 2], [x - w / 2, y - d - h], [x - w / 2, y + d],
        [x + k, y - k - h], [x - k - w, y - k - h], [x + k, y + k], [x - k - w, y + k]].forEach(([lx, ly]) => out.push([lx, ly, lx + w, ly + h]));
    });
    return out;
  }
  // 이름표 자리 b 를 지나는 선의 수(그 노드에 이어진 선은 뺀다). eb 는 [엣지, 엣지 상자]
  function lineHits(b, eb, own) {
    let n = 0;
    eb.forEach(([e, bb]) => { if ((own == null || (e.s !== own && e.t !== own)) && boxOv(b, bb) && e.pts.some((p, i) => i > 0 && segBox(e.pts[i - 1], p, b))) n++; });
    return n;
  }
  // 후보 가운데 지나는 선이 가장 적은 자리(같으면 앞 후보, 즉 노드에 가깝고 바깥 방향인 자리)
  function bestCand(cands, free, eb, own) {
    let best = null, bv = Infinity;
    cands.forEach((b, k) => { if (!free(b)) return; const v = lineHits(b, eb, own) * 10 + k * 0.05; if (v < bv) { bv = v; best = b; } });
    return best;
  }
  // 요청 43 4번: 빠지면 안 되는 이름표용 먼 자리. 노드에서 24~96px 떨어진 곳을 16방향으로 본다(가까운 거리 먼저)
  function farCands(x, y, r, w, h) {
    const out = [];
    [24, 38, 52, 68, 84, 100].forEach(ex => {
      for (let k = 0; k < 16; k++) {
        const a = (k * Math.PI) / 8, c = Math.cos(a), s = Math.sin(a);
        const d = r + 3 + ex + Math.abs(c) * w / 2 + Math.abs(s) * h / 2;
        const cx = x + c * d, cy = y + s * d;
        out.push([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]);
      }
    });
    return out;
  }
  // 그리디 라벨 배치: 다른 라벨, 노드, 상자와 겹치지 않는 자리 가운데 선이 가장 적게 지나는 자리
  function placeLabels(items, obstacles, W, H, edges) {
    const placed = [], out = new Map();
    const eb = edges.map(e => [e, ptsBox(e.pts)]);
    items.forEach(it => {
      const free = b => b[0] >= 1 && b[1] >= 1 && b[2] <= W - 1 && b[3] <= H - 1 && !placed.some(q => boxOv(b, q)) && !obstacles.some(([k, q]) => k !== it.key && boxOv(b, q));
      const base = labelCands(it.x, it.y, it.r, it.w, it.h || VT_LBL_H, it.nx, it.ny);
      // 빠지면 안 되는 이름표는 가까운 자리가 모두 막힌 경우에 더 먼 자리까지 본다
      const cands = it.must ? base.concat(farCands(it.x, it.y, it.r, it.w, it.h)) : base;
      const best = bestCand(cands, free, eb, it.ni);
      if (best) { placed.push(best); out.set(it.key, best); }
    });
    return out;
  }
  // 이름표 뒤를 지나는 선을 이름표 앞에서 끊는 마스크(흰 바탕에 이름표 자리만 검게). 선 좌표는 그대로 둔다
  function lbMask(id, W, H, boxes) {
    const P = VT_LB_PAD;
    return `<mask id="${id}" maskUnits="userSpaceOnUse" x="0" y="0" width="${W}" height="${H}"><rect width="${W}" height="${H}" fill="#fff"/>${boxes.map(b => `<rect x="${f1(b[0] - P)}" y="${f1(b[1] - 1)}" width="${f1(b[2] - b[0] + 2 * P)}" height="${f1(b[3] - b[1] + 2)}" fill="#000"/>`).join('')}</mask>`;
  }
  function vtRiders(g, vi) {
    const vf = state.vf;
    let rs = (g.varRiders.get(vi) || []).slice();
    if (vf.renew) rs = rs.filter(ri => g.N[ri].p['갱신여부'] === vf.renew);
    if (vf.dom) rs = rs.filter(ri => (g.N[ri].p['보장대분류'] || []).includes(vf.dom));
    return rs;
  }
  function benRole(g, ri, bi) {
    const e = eOf(g, ri, bi, EK['포함']);
    return e >= 0 ? (g.E[e].p || {})['급부역할'] || '' : '';
  }

  function vtLayout(g, vi, W, H) {
    const vf = state.vf;
    const key = ['vt', vi, W, H, vf.renew || '', vf.main ? 1 : 0, vf.dom || '', vf.rev ? 1 : 0].join('|');
    if (vtCache.has(key)) return vtCache.get(key);
    const t0 = performance.now();
    const ring = ringOf(W, H);
    const { sectors, target } = sectorTable(g);
    let riders = vtRiders(g, vi);
    const rIdx = new Map(riders.map((r, i) => [r, i]));
    const benRider = new Map();
    let bens = [];
    riders.forEach(r => (g.riderBens.get(r) || []).forEach(b => { if (!benRider.has(b)) { benRider.set(b, r); bens.push(b); } }));
    const stdsOf = b => (g.benStds.get(b) || []).map(x => x.std).filter(s => target.has(s));
    let stds = Array.from(new Set(bens.flatMap(stdsOf))).sort((a, b) => target.get(a) - target.get(b) || a - b);
    // 표시 수용량은 링을 키우기 전 반지름(0.36, 0.63)으로 정해 보이는 특약과 급부 수를 그대로 둔다
    const capR = Math.floor(ring.P * 0.36 / VT_GAP), capB = Math.floor(ring.P * 0.63 / VT_GAP);
    let kLim = null;
    const more = new Map();
    // 표시 한도: 두 타원 수용량을 넘으면 표준담보마다 급부 k 개까지(특약 차례, 주급부 먼저면 주급부 먼저), 나머지는 "+N"(6절 6번)
    if (riders.length > capR || bens.length > capB) {
      const ordered = vf.main ? bens.slice().sort((a, b) => ((benRole(g, benRider.get(a), a) === '주급부' ? 0 : 1) - (benRole(g, benRider.get(b), b) === '주급부' ? 0 : 1)) || (rIdx.get(benRider.get(a)) - rIdx.get(benRider.get(b)))) : bens;
      const perStd = new Map();
      ordered.forEach(b => stdsOf(b).forEach(s => { if (!perStd.has(s)) perStd.set(s, []); perStd.get(s).push(b); }));
      kLim = 1;
      perStd.forEach(v => { kLim = Math.max(kLim, v.length); });
      let shown, rs;
      for (;;) {
        shown = new Set();
        perStd.forEach(v => v.slice(0, kLim).forEach(b => shown.add(b)));
        rs = new Set(Array.from(shown).map(b => benRider.get(b)));
        if ((shown.size <= capB && rs.size <= capR) || kLim <= 1) break;
        kLim--;
      }
      perStd.forEach((v, s) => { const n = v.filter(b => !shown.has(b)).length; if (n) more.set(s, n); });
      bens = bens.filter(b => shown.has(b));
      riders = riders.filter(r => rs.has(r));
    }
    // 표준담보: 부채꼴마다 PAVA(간격 16px, 양끝 12px 안쪽)
    const PS = ring.P * VT_RHO.s;
    const st = new Map();
    sectors.forEach(({ dom, a, b }) => {
      const mem = stds.filter(s => domOf(g, s) === dom);
      const [px, gp] = pavaSpread(mem.map(s => target.get(s) * PS), a * PS + VT_STD_PAD, b * PS - VT_STD_PAD, VT_STD_GAP);
      const off = zigzag(gp, VT_STD_GAP);
      mem.forEach((s, i) => st.set(s, [px[i] / PS, off ? (i % 2 ? off : -off) : 0]));
    });
    stds = stds.filter(s => st.has(s));
    // 급부는 매핑된 표준담보 방향의 원형 평균, 특약은 매핑된 급부 방향의 원형 평균(6절 5번)
    const btg = new Map(), rtg = new Map();
    bens.forEach(b => { const ss = stdsOf(b).filter(s => st.has(s)); if (ss.length) btg.set(b, circMean(ss.map(s => st.get(s)[0]))); });
    riders.forEach(r => { const ts = (g.riderBens.get(r) || []).filter(b => btg.has(b) && benRider.get(b) === r).map(b => btg.get(b)); if (ts.length) rtg.set(r, circMean(ts)); });
    const lonely = riders.filter(r => !rtg.has(r));
    let outT = null;
    if (lonely.length) {
      const ts = Array.from(rtg.values()).sort((a, b) => a - b);
      if (!ts.length) ts.push(0);
      const n = ts.length;
      let gi = 0, gl = -1;
      ts.forEach((v, i) => { const d = (((ts[(i + 1) % n] - v) % 1 + 1) % 1) || 1; if (d > gl) { gl = d; gi = i; } });
      lonely.forEach((r, k) => rtg.set(r, (ts[gi] + gl * (k + 1) / (lonely.length + 1)) % 1));
      outT = (ts[gi] + gl / 2) % 1;
    }
    bens.forEach(b => { if (!btg.has(b)) btg.set(b, rtg.get(benRider.get(b))); });
    const spR = circSpread(riders.map((r, k) => [r, rtg.get(r) + 1e-6 * k]), ring.P * VT_RHO.r, VT_GAP);
    const spB = circSpread(bens.map((b, k) => [b, btg.get(b) + 1e-6 * k]), ring.P * VT_RHO.b, VT_GAP);
    const nodes = [], nmap = new Map(), edges = [];
    const add = (ni, kind, tt, off, rho, r) => {
      const [x, y] = ring.pt(tt, rho, off);
      const [nx, ny] = ring.normal(ring.theta(tt));
      const nd = { ni, kind, x, y, r, t: tt, nx, ny };
      nodes.push(nd); nmap.set(ni, nd);
      return nd;
    };
    riders.forEach(r => { const [tt, off] = spR.get(r); add(r, 'r', tt, off, VT_RHO.r, VT_R.r); });
    bens.forEach(b => { const [tt, off] = spB.get(b); add(b, 'b', tt, off, VT_RHO.b, VT_R.b); });
    stds.forEach(s => { const [tt, off] = st.get(s); add(s, 's', tt, off, VT_RHO.s, VT_R.s); });
    // 요청 43 4번: 종형명은 자르지 않고 상자 안에서 두 줄 이상으로 나눈다(상자 높이가 줄 수만큼 늘어난다)
    const fullNm = fullVarName(g, vi);
    // 이름이 한 줄에 들어가도록 상자 폭을 VT_BOX_XW 까지 넓히고, 그래도 안 들어가면 두 줄 이상으로 나눈다(상자 높이를 줄 수만큼 키운다)
    const boxW = Math.min(Math.max(VT_BOX[0], Math.ceil(textW(fullNm, 600)) + 14 + VT_GO + 2), VT_BOX[0] + VT_BOX_XW);
    const nameLines = wrapName(fullNm, boxW - 14 - VT_GO, 600);
    const cx = ring.cx, cy = ring.cy, hw = boxW / 2, hh = (VT_BOX[1] + (nameLines.length - 1) * VT_NAME_LH) / 2;
    const box = [cx - hw, cy - hh, cx + hw, cy + hh];
    // 엣지: 종형->특약, 특약->급부(포함), 급부->표준담보(매핑), 담보 관계, 특약 부가 조건
    riders.forEach(r => { const n = nmap.get(r); edges.push({ k: '포함', s: vi, t: r, e: eOf(g, vi, r, EK['포함']), pts: [clipToBox(cx, cy, hw, hh, n.x, n.y), [n.x, n.y]] }); });
    bens.forEach(b => { const r = benRider.get(b), p = nmap.get(r), q = nmap.get(b); edges.push({ k: '포함', s: r, t: b, e: eOf(g, r, b, EK['포함']), pts: [[p.x, p.y], [q.x, q.y]] }); });
    bens.forEach(b => (g.benStds.get(b) || []).forEach(x => { const q = nmap.get(x.std); if (!q) return; const p = nmap.get(b); edges.push({ k: '매핑', s: b, t: x.std, e: x.e, pts: [[p.x, p.y], [q.x, q.y]] }); }));
    const rSet = new Set(riders);
    riders.forEach(r => g.adj[r].forEach(x => {
      if (!x.isOut || x.ek !== EK['결합제약'] || !rSet.has(x.j)) return;
      const p = nmap.get(r), q = nmap.get(x.j);
      const L = Math.hypot(q.x - p.x, q.y - p.y) || 1, ux = (q.x - p.x) / L, uy = (q.y - p.y) / L;
      edges.push({ k: '결합제약', s: r, t: x.j, e: x.e, pts: [[p.x + ux * (VT_R.r + 1), p.y + uy * (VT_R.r + 1)], [q.x - ux * (VT_R.r + 3), q.y - uy * (VT_R.r + 3)]] });
    }));
    // 담보 관계: 2차 베지어 후보 여섯 가운데 (지나는 노드 x 100 + 교차 + 길이 x 0.01)이 가장 낮은 것(6절 7번)
    const rels = [];
    stds.forEach(s => (g.stdRels.get(s) || []).forEach(x => {
      if (x.dir !== 'out' || !nmap.has(x.other)) return;
      const p = nmap.get(s), q = nmap.get(x.other);
      const p0 = [p.x, p.y], p1 = [q.x, q.y];
      const L = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]) || 1;
      const mx = (p0[0] + p1[0]) / 2, my = (p0[1] + p1[1]) / 2, nxp = -(p1[1] - p0[1]) / L, nyp = (p1[0] - p0[0]) / L;
      const cands = [[null, [p0, p1]]];
      [0.2, 0.45].forEach(k => [1, -1].forEach(sg => { const c = [mx + sg * k * L * nxp, my + sg * k * L * nyp]; cands.push([c, quadPts(p0, c, p1, 12)]); }));
      const A = ring.pt(circMean([p.t, q.t]), Math.max(0.2, VT_RHO.s - 0.12));
      const ci = [2 * A[0] - mx, 2 * A[1] - my];
      cands.push([ci, quadPts(p0, ci, p1, 12)]);
      const ok = cands.filter(c => c[1].every(([x0, y0]) => x0 >= -1 && x0 <= W + 1 && y0 >= -1 && y0 <= H + 1));
      rels.push({ s, t2: x.other, e: x.e, rel: (g.E[x.e].p || {})['관계'] || '', cands: ok.length ? ok : cands.slice(0, 1), len: L });
    }));
    const fixed = edges.map(e => [e, ptsBox(e.pts)]);
    const nodeBoxes = nodes.map(n => [n, cbox(n.x, n.y, n.r)]);
    rels.forEach(rl => {
      rl.stat = rl.cands.map(([, pts]) => {
        const bb = ptsBox(pts);
        let thr = 0, cr = 0, ln = 0;
        nodeBoxes.forEach(([n, b]) => { if (n.ni !== rl.s && n.ni !== rl.t2 && boxOv(bb, b) && pts.some((p, i) => i > 0 && segCircleDist(pts[i - 1], p, [n.x, n.y]) < n.r - 1)) thr++; });
        if (boxOv(bb, box) && pts.some((p, i) => i > 0 && segBox(pts[i - 1], p, box))) thr++;
        fixed.forEach(([e, b]) => { if (e.s !== rl.s && e.t !== rl.s && e.s !== rl.t2 && e.t !== rl.t2 && boxOv(bb, b)) cr += polyCross(pts, e.pts); });
        for (let i = 1; i < pts.length; i++) ln += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
        return thr * 100 + cr + ln * 0.01;
      });
      rl.bbs = rl.cands.map(([, pts]) => ptsBox(pts));
      rl.pick = 0;
    });
    const relOrder = rels.map((_, i) => i).sort((a, b) => rels[a].len - rels[b].len || a - b);
    const done = new Set();
    for (let pass = 0; pass < 2; pass++) {
      relOrder.forEach(i => {
        const rl = rels[i];
        let best = 0, bv = Infinity;
        rl.cands.forEach((cd, k) => {
          let v = rl.stat[k];
          done.forEach(j => {
            if (j === i) return;
            const o = rels[j];
            if (o.s === rl.s || o.s === rl.t2 || o.t2 === rl.s || o.t2 === rl.t2) return;
            if (boxOv(rl.bbs[k], o.bbs[o.pick])) v += polyCross(cd[1], o.cands[o.pick][1]);
          });
          if (v < bv - 1e-9) { bv = v; best = k; }
        });
        rl.pick = best;
        done.add(i);
      });
    }
    rels.forEach(rl => { const [c, pts] = rl.cands[rl.pick]; edges.push({ k: '담보 관계', s: rl.s, t: rl.t2, e: rl.e, rel: rl.rel, ctrl: c, pts }); });
    // 부채꼴 경계(급부 타원 바깥에서 기준 타원까지)
    const secLines = sectors.map(sc => [ring.pt(sc.a, VT_RHO.b + 0.08), ring.pt(sc.a, 1.0)]);
    // "+N" 배지는 표준담보의 안쪽(가운데 쪽)에 붙인다
    const badges = [];
    more.forEach((n, s) => {
      const nd = nmap.get(s);
      if (!nd) return;
      const tx = '+' + fmt(n), w = textW(tx, 600) + 8, h = 16;
      // 이웃 배지와 겹치면 가운데 쪽으로 한 칸씩 더 옮긴다
      let bb = null;
      for (let k = 0; k < 6 && !bb; k++) {
        const d = nd.r + 2 + k * 17;
        const bx = nd.x - nd.nx * (d + w / 2), by = nd.y - nd.ny * (d + h / 2);
        const b = [bx - w / 2, by - h / 2, bx + w / 2, by + h / 2];
        if (!badges.some(o => boxOv(b, o.box)) && !nodes.some(o => o.ni !== s && boxOv(b, cbox(o.x, o.y, o.r + 1)))) bb = b;
      }
      if (!bb) { const bx = nd.x - nd.nx * (nd.r + 2 + w / 2), by = nd.y - nd.ny * (nd.r + 2 + h / 2); bb = [bx - w / 2, by - h / 2, bx + w / 2, by + h / 2]; }
      badges.push({ s, n, tx, box: bb });
    });
    const obstacles = nodes.map(n => ['n' + n.ni, cbox(n.x, n.y, n.r + 2)]).concat([['box', box]], badges.map(b => ['b' + b.s, b.box]));
    const rv = vf.rev ? revOf(g, vi) : null;
    let revLine = null;
    if (rv) {
      const tx = t('grRevLineTpl', { a: fmt(+(rv.p['신설'] || 0)), b: fmt(+(rv.p['변경'] || 0)), c: fmt(+(rv.p['종료'] || 0)), del: App.label('종료') });
      const w = textW(tx);
      revLine = { tx, box: [cx - w / 2, box[3] + 6, cx + w / 2, box[3] + 6 + VT_LBL_H] };
      obstacles.push(['rev', revLine.box]);
    }
    // 부채꼴 라벨: 부채꼴 가운데 방향의 기준 타원 위에서 시작해 안쪽으로 옮기며 빈 자리
    const vs = g.summary && g.summary['종형'] && g.summary['종형'][g.N[vi].id];
    const secLabels = [];
    sectors.forEach(sc => {
      // 요약의 보장분야별은 담보가 있는 대분류만 적으므로, 요약이 있는데 키가 없으면 그 종형의 담보는 0건이다
      const cnt = vs && vs['보장분야별'] ? (vs['보장분야별']['CAT:' + sc.dom] || 0) : null;
      const tx = cnt != null ? `${sc.dom} ${fmt(cnt)}` : sc.dom;
      const w = textW(tx, 600), h = VT_LBL_H;
      let best = null;
      for (const rr of [1.0, 0.97]) {
        for (let k = 0; k < 19 && !best; k++) {
          const f = k === 0 ? 0 : (k % 2 ? 1 : -1) * Math.ceil(k / 2) / 20;
          const [px, py] = ring.pt((sc.a + sc.b) / 2 + f * (sc.b - sc.a), rr);
          const cand = [Math.min(Math.max(px - w / 2, 2), W - 2 - w), Math.min(Math.max(py - h / 2, 2), H - 2 - h)];
          const b = [cand[0], cand[1], cand[0] + w, cand[1] + h];
          if (!obstacles.some(([, q]) => boxOv(b, q)) && !secLabels.some(q => boxOv(b, q.box))) best = b;
        }
        if (best) break;
      }
      if (best) { secLabels.push({ dom: sc.dom, tx, box: best, zero: cnt === 0 }); obstacles.push(['sec:' + sc.dom, best]); }
    });
    // "표준담보 매핑 대상 외" 구간 제목: 매핑된 급부가 없는 특약이 놓인 구간
    let outLabel = null;
    if (lonely.length && outT != null) {
      const tx = t('grOutOfMap'), w = textW(tx, 600), h = VT_LBL_H;
      for (const rr of [VT_RHO.r - 0.09, VT_RHO.r + 0.09, VT_RHO.r - 0.14, VT_RHO.r + 0.14]) {
        const [px, py] = ring.pt(outT, rr);
        const b = [px - w / 2, py - h / 2, px + w / 2, py + h / 2];
        if (b[0] >= 1 && b[2] <= W - 1 && !obstacles.some(([, q]) => boxOv(b, q))) { outLabel = { tx, box: b }; obstacles.push(['out', b]); break; }
      }
    }
    // 표준담보와 특약 라벨
    const items = [];
    const labelText = new Map();
    stds.forEach(s => { const nd = nmap.get(s); const tx = g.N[s].l; labelText.set(s, { body: tx, suffix: '' }); items.push({ key: 'n' + s, ni: s, x: nd.x, y: nd.y, r: nd.r, nx: nd.nx, ny: nd.ny, w: textW(tx) }); });
    // "표준담보 매핑 대상 외" 특약의 급부: 이어지는 표준담보가 없어 이름이 보이지 않으므로 급부 이름표를 붙인다.
    // 요청 43 4번: 이름은 자르지 않고 두 줄로 나누며, 빠지지 않도록 특약 이름표보다 먼저 자리를 잡는다(must)
    const lonelySet = new Set(lonely);
    bens.filter(b => lonelySet.has(benRider.get(b))).forEach(b => {
      const nd = nmap.get(b), lines = wrapName(riderBody(g.N[b].l), 0);
      labelText.set(b, { body: lines[0], lines, suffix: '' });
      items.push({ key: 'n' + b, ni: b, x: nd.x, y: nd.y, r: nd.r, nx: nd.nx, ny: nd.ny, w: Math.max(...lines.map(s => textW(s))), h: lines.length * VT_NAME_LH, must: true });
    });
    riders.forEach(r => {
      const nd = nmap.get(r);
      const body = clipName(riderCore(g.N[r].l)), rn = renewText(r);
      labelText.set(r, { body, suffix: rn ? `(${rn})` : '' });
      items.push({ key: 'n' + r, ni: r, x: nd.x, y: nd.y, r: nd.r, nx: nd.nx, ny: nd.ny, w: textW(rn ? `${body} (${rn})` : body) });
    });
    const allLines = edges.concat(secLines.map(p => ({ s: -1, t: -1, pts: p })));
    const lab = placeLabels(items, obstacles, W, H, allLines);
    const labels = new Map();
    const itemOf = new Map(items.map(it => [it.key, it]));
    lab.forEach((b, k) => {
      const ni = +k.slice(1), nd = nmap.get(ni), it = itemOf.get(k);
      const lb = Object.assign({ box: b }, labelText.get(ni));
      // 요청 43 4번: 노드에서 떨어져 놓인 급부 이름표는 노드와 이름표 사이에 가는 지시선을 긋는다
      if (it && it.must) {
        const qx = Math.min(Math.max(nd.x, b[0]), b[2]), qy = Math.min(Math.max(nd.y, b[1]), b[3]);
        const dd = Math.hypot(qx - nd.x, qy - nd.y);
        if (dd > nd.r + 9) { const ux = (qx - nd.x) / dd, uy = (qy - nd.y) / dd; lb.lead = [nd.x + ux * (nd.r + 1), nd.y + uy * (nd.r + 1), qx - ux * 1, qy - uy * 1]; }
      }
      labels.set(ni, lb);
    });
    const lay = {
      kind: 'vt', key, W, H, vi, ring, box, nameLines, nodes, nmap, edges, secLines, secLabels, outLabel, labels, badges, revLine,
      riders, bens, stds, benRider, kLim, limited: kLim != null, ms: performance.now() - t0,
    };
    if (vtCache.size > 40) vtCache.clear();
    vtCache.set(key, lay);
    return lay;
  }

  const KIND_NM = { r: '특약', b: '급부', s: '표준담보' };
  function vtSVG(g, c, lay) {
    const W = lay.W, H = lay.H, vi = lay.vi, vn = g.N[vi];
    const doms = domOrder(g);
    const rv = state.vf.rev ? revOf(g, vi) : null;
    const parts = [];
    const lbBoxes = Array.from(lay.labels.values()).map(x => x.box).concat(lay.secLabels.map(x => x.box), [lay.outLabel, lay.revLine].filter(Boolean).map(x => x.box));
    parts.push(`<defs><marker id="gr-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path class="gr-arrow-h" d="M0,0 L8,4 L0,8 z"/></marker>${lbMask('gr-vt-lbm', W, H, lbBoxes)}</defs>`);
    parts.push(`<g class="gr-l-sec" mask="url(#gr-vt-lbm)">${lay.secLines.map(([p, q]) => `<line class="gr-vsec-l" x1="${f1(p[0])}" y1="${f1(p[1])}" x2="${f1(q[0])}" y2="${f1(q[1])}"/>`).join('')}</g>`);
    parts.push('<g class="gr-l-edges" mask="url(#gr-vt-lbm)">');
    lay.edges.forEach(e => {
      const ek = e.e >= 0 ? g.E[e.e] : null;
      const sId = g.N[e.s] ? g.N[e.s].id : '', tId = g.N[e.t] ? g.N[e.t].id : '';
      let cls = 'gr-ve';
      if (e.k === '포함') cls += ' gr-ve-inc';
      else if (e.k === '매핑') { const st2 = ek && ek.p ? ek.p['검토상태'] : ''; cls += ' gr-ve-map' + (st2 === '승인' || st2 === '수정' ? ' is-human' : ''); }
      else if (e.k === '담보 관계') cls += ' gr-e-rel gr-ve-rel ' + (e.rel === '통합' ? 'gr-e-rel-uni' : 'gr-e-rel-inc');
      else if (e.k === '결합제약') cls += ' gr-ve-cons';
      const nm = g.ekindLabels[EK[e.k]] || e.k;
      const attrs = `class="gr-e ${cls}" data-gr-ekind="${esc(e.k)}" data-gr-s="${esc(sId)}" data-gr-t="${esc(tId)}"${e.e >= 0 ? ` data-gr-e="${e.e}"` : ''} data-tip-title="${esc(nm)}" data-tip-sub="${esc(`${g.N[e.s].l} -> ${g.N[e.t].l}`)}"`;
      const p = e.pts;
      if (e.ctrl) parts.push(`<path ${attrs} d="M${f1(p[0][0])},${f1(p[0][1])} Q${f1(e.ctrl[0])},${f1(e.ctrl[1])} ${f1(p[p.length - 1][0])},${f1(p[p.length - 1][1])}"/>`);
      else parts.push(`<line ${attrs} x1="${f1(p[0][0])}" y1="${f1(p[0][1])}" x2="${f1(p[1][0])}" y2="${f1(p[1][1])}"${e.k === '결합제약' ? ' marker-end="url(#gr-arrow)"' : ''}/>`);
    });
    parts.push('</g><g class="gr-l-ghost" aria-hidden="true"></g><g class="gr-l-nodes">');
    lay.nodes.forEach(nd => {
      const n = g.N[nd.ni];
      let cls = 'gr-v gr-v-' + nd.kind;
      const sub = [];
      let glyph = '';
      let fill = '';
      if (nd.kind === 'r') {
        const rn = renewText(nd.ni);
        if (rn) sub.push(rn);
        if (n.p['담보구분']) sub.push(App.label(n.p['담보구분']));
        if (n.p['가입금액연동']) { sub.push(`${App.label('가입금액연동')}: ${n.p['가입금액연동']}`); glyph += `<rect class="gr-v-link" x="${f1(nd.r - 1)}" y="${f1(-nd.r - 3)}" width="5" height="5"/>`; }
        if (rv && !lineageHas(g, nd.ni, rv.prev)) { cls += ' is-newrev'; sub.push(t('grRevNew')); glyph += `<circle class="gr-v-newrev" r="${f1(nd.r + 3)}"/>`; }
        if (n.o === 'EPOST') cls += ' is-ours';
      } else if (nd.kind === 'b') {
        if (n.p['매핑상태'] === '대기') { cls += ' is-mwait'; sub.push(App.label('대기')); }
        const xw = n.p['추출검수대기항목'];
        if (Array.isArray(xw) && xw.length) { cls += ' is-wait'; sub.push(`${App.label('추출검수대기항목')}: ${xw.map(v => App.label(v)).join(', ')}`); }
        const ss = (g.benStds.get(nd.ni) || []).map(x => g.N[x.std].l);
        if (ss.length) sub.push(ss.join(', '));
        else if (n.p['매핑상태']) sub.push(App.label(n.p['매핑상태']));
        if (n.o === 'EPOST') cls += ' is-ours';
      } else {
        const d = domOf(g, nd.ni), di = doms.indexOf(d);
        fill = ` style="fill:var(--gr-dom-${di < 0 ? 4 : Math.min(di, 4)})"`;
        sub.push(d);
        const bd = lay.badges.find(b => b.s === nd.ni);
        if (bd) sub.push(t('grMoreBenTpl', { n: fmt(bd.n) }));
      }
      parts.push(`<g class="${cls}" transform="translate(${f1(nd.x)} ${f1(nd.y)})" tabindex="-1" role="button" aria-label="${esc(n.l)}" data-gr-fk="v:${esc(n.id)}" data-gr-id="${esc(n.id)}" data-gr-mid="${esc(n.id)}" data-gr-idx="${nd.ni}" data-gr-kind="${KIND_NM[nd.kind]}" data-gr-r="${f1(nd.r)}"${nd.kind === 'r' && n.p['갱신여부'] ? ` data-gr-renew="${esc(n.p['갱신여부'])}"` : ''} data-aim="circle" data-tip-title="${esc(n.l)}" data-tip-sub="${esc(sub.join(' / '))}"><circle class="gr-v-c" r="${f1(nd.r)}"${fill}/>${glyph}</g>`);
    });
    parts.push('</g>');
    // 가운데 종형 상자: 1행 회사 이름과 미매핑 급부 수, 2행 종형명
    const vs = g.summary && g.summary['종형'] && g.summary['종형'][vn.id];
    const um = vs && vs['미연결급부'] != null ? +vs['미연결급부'] : null;
    const [bx0, by0, bx1, by1] = lay.box;
    const bw = bx1 - bx0, bh = by1 - by0;
    const umTx = um != null ? t('grUnmappedTpl', { n: fmt(um) }) : '';
    // 요청 43 4번: 종형명은 vtLayout 이 나눈 줄(nameLines)을 그대로 그린다(자르지 않는다)
    const maxW = bw - 14 - VT_GO;
    let org = orgLabel(vn.o);
    const orgMax = maxW - (umTx ? textW(umTx) + 8 : 0);
    if (textW(org) > orgMax) { while (org.length > 1 && textW(org + '…') > orgMax) org = org.slice(0, -1); org += '…'; }
    const asc = textAsc();
    parts.push(`<g class="gr-l-box"><g class="gr-vbox" transform="translate(${f1(lay.ring.cx)} ${f1(lay.ring.cy)})" tabindex="0" role="button" aria-label="${esc(fullVarName(g, vi))}" data-gr-fk="v:${esc(vn.id)}" data-gr-id="${esc(vn.id)}" data-gr-mid="${esc(vn.id)}" data-gr-idx="${vi}" data-gr-kind="종형"${um != null ? ` data-gr-unmapped="${um}"` : ''} data-aim="rect" data-tip-title="${esc(fullVarName(g, vi))}" data-tip-sub="${esc([orgLabel(vn.o), umTx].filter(Boolean).join(' / '))}">`
      + `<rect class="gr-vbox-r" x="${f1(-bw / 2)}" y="${f1(-bh / 2)}" width="${f1(bw)}" height="${f1(bh)}"/>`
      + `<text class="gr-tx" x="${f1(-bw / 2 + 7)}" y="${f1(-bh / 2 + 4 + asc)}">${esc(org)}</text>`
      + (umTx ? `<text class="gr-tx gr-vbox-um" x="${f1(bw / 2 - 7 - VT_GO)}" y="${f1(-bh / 2 + 4 + asc)}" text-anchor="end">${esc(umTx)}</text>` : '')
      + `<text class="gr-tx gr-vbox-nm" x="${f1(-bw / 2 + 7)}" y="${f1(-bh / 2 + 4 + asc + NET_FS + 5)}">${lay.nameLines.map((ln, k) => `<tspan x="${f1(-bw / 2 + 7)}"${k ? ` dy="${VT_NAME_LH}"` : ''}>${esc(ln)}</tspan>`).join('')}</text>`
      // 클릭할 수 있음을 알리는 셰브런: 오른쪽 칸의 세로 가운데, 높이 14px(글자 › 는 16px 로 써도 작게 보였다)
      + `<line class="gr-vbox-div" x1="${f1(bw / 2 - VT_GO)}" y1="${f1(-bh / 2 + 6)}" x2="${f1(bw / 2 - VT_GO)}" y2="${f1(bh / 2 - 6)}"/>`
      + `<path class="gr-vbox-go" d="M${f1(bw / 2 - VT_GO / 2 - 3)},-7 L${f1(bw / 2 - VT_GO / 2 + 4)},0 L${f1(bw / 2 - VT_GO / 2 - 3)},7"/></g></g>`);
    // 라벨
    parts.push('<g class="gr-l-lead" aria-hidden="true">');
    lay.labels.forEach(lb => { if (lb.lead) parts.push(`<line class="gr-vlead" x1="${f1(lb.lead[0])}" y1="${f1(lb.lead[1])}" x2="${f1(lb.lead[2])}" y2="${f1(lb.lead[3])}"/>`); });
    parts.push('</g>');
    parts.push('<g class="gr-l-labels">');
    lay.secLabels.forEach(sl => parts.push(`<text class="gr-tx gr-vsec${sl.zero ? ' is-zero' : ''}" data-gr-lb="sector" data-gr-lbox="${sl.box.map(f1).join(',')}" x="${f1(sl.box[0])}" y="${f1(sl.box[1] + 1 + asc)}">${esc(sl.tx)}</text>`));
    if (lay.outLabel) { const b = lay.outLabel.box; parts.push(`<text class="gr-tx gr-vsec" data-gr-lb="out" data-gr-lbox="${b.map(f1).join(',')}" x="${f1(b[0])}" y="${f1(b[1] + 1 + asc)}">${esc(lay.outLabel.tx)}</text>`); }
    if (lay.revLine) { const b = lay.revLine.box; parts.push(`<text class="gr-tx gr-vrev" data-gr-lb="rev" data-gr-lbox="${b.map(f1).join(',')}" x="${f1(b[0])}" y="${f1(b[1] + 1 + asc)}">${esc(lay.revLine.tx)}</text>`); }
    lay.badges.forEach(bd => {
      const b = bd.box;
      parts.push(`<g class="gr-vmore" data-gr-more="${bd.n}" data-gr-for="${esc(g.N[bd.s].id)}" data-gr-for-idx="${bd.s}" data-gr-lb="badge" data-gr-lbox="${b.map(f1).join(',')}" data-tip-title="${esc(g.N[bd.s].l)}" data-tip-sub="${esc(t('grMoreBenTpl', { n: fmt(bd.n) }))}"><rect x="${f1(b[0])}" y="${f1(b[1])}" width="${f1(b[2] - b[0])}" height="${f1(b[3] - b[1])}"/><text class="gr-tx" x="${f1((b[0] + b[2]) / 2)}" y="${f1(b[1] + 1 + asc)}" text-anchor="middle">${esc(bd.tx)}</text></g>`);
    });
    lay.labels.forEach((lb, ni) => {
      const b = lb.box;
      parts.push(`<text class="gr-tx gr-vlb" data-gr-lb="${({ r: 'rider', b: 'ben', s: 'std' })[lay.nmap.get(ni).kind]}" data-gr-for="${esc(g.N[ni].id)}" data-gr-lbox="${b.map(f1).join(',')}" x="${f1(b[0])}" y="${f1(b[1] + 1 + asc)}"><tspan class="gr-vlb-b">${lb.lines && lb.lines.length > 1 ? lb.lines.map((ln, k) => `<tspan x="${f1(b[0])}"${k ? ` dy="${VT_NAME_LH}"` : ''}>${esc(ln)}</tspan>`).join('') : esc(lb.body)}</tspan>${lb.suffix ? `<tspan class="gr-vlb-rn">&#160;${esc(lb.suffix)}</tspan>` : ''}</text>`);
    });
    parts.push('</g>');
    return `<svg class="gr-net-svg gr-alt-svg gr-vt-svg" id="gr-vt-svg" xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc(t('grPresetVariant'))}" data-gr-w="${W}" data-gr-h="${H}" data-gr-k-lim="${lay.kLim == null ? '' : lay.kLim}" data-gr-ms="${f1(lay.ms)}">${parts.join('')}</svg>`;
  }

  // ---------- 시장 동향 보기(7절) ----------
  function mkNewsSet(g, f) {
    const wk = App.S && App.S['시장소식'] ? App.S['시장소식']['주차'] : '';
    return g.N.filter(n => n.k === NK['시장 동향'] && (f === 'all' || (n.p['선별상태'] === 'passed' && (f === 'allweek' || n.p['수집주차'] === wk)))).map(n => n.i);
  }
  function newsPub(g, ni) {
    const x = g.adj[ni].find(y => y.ek === EK['발표'] && g.N[y.j].k === NK['회사']);
    return x ? { org: x.j, e: x.e } : null;
  }
  function mkCmpOrgs(g, c) {
    const codes = ['EPOST'];
    (c.peerIds || []).forEach(id => { const vi = g.byId.get(id); const o = vi != null ? g.N[vi].o : null; if (o && !codes.includes(o)) codes.push(o); });
    return codes.map(cd => g.byId.get('ORG:' + cd)).filter(x => x != null);
  }
  // 시장 동향 자료: 보이는 소식, 회사(지금 비교 대상 먼저), 동향 분류(자료의 분류유형 값)
  function mkData(g, c) {
    const news = mkNewsSet(g, state.nf).filter(ni => newsPub(g, ni));
    const byOrg = new Map();
    news.forEach(ni => { const pb = newsPub(g, ni); if (!byOrg.has(pb.org)) byOrg.set(pb.org, []); byOrg.get(pb.org).push([ni, pb.e]); });
    const newest = (a, b) => String(g.N[b[0]].p['발표일자'] || '').localeCompare(String(g.N[a[0]].p['발표일자'] || '')) || a[0] - b[0];
    byOrg.forEach(list => list.sort(newest));
    const cmp = mkCmpOrgs(g, c);
    const rank = n => { const k = n.p['기관구분']; if (k === '보험회사') return n.p['업권'] === '생명보험' ? 0 : n.p['업권'] === '손해보험' ? 1 : 2; return k === '감독기관' ? 3 : k === '협회' ? 4 : k === '업계 공통' ? 5 : 6; };
    const rest = g.N.filter(n => n.k === NK['회사'] && !cmp.includes(n.i) && byOrg.has(n.i)).sort((a, b) => rank(a) - rank(b) || String(a.o).localeCompare(String(b.o)));
    const orgs = cmp.concat(rest.map(n => n.i));
    const catOf = ni => String(g.N[ni].p['분류유형'] || '');
    const catCnt = new Map();
    news.forEach(ni => catCnt.set(catOf(ni), (catCnt.get(catOf(ni)) || 0) + 1));
    const cats = Array.from(catCnt.keys()).sort((a, b) => catCnt.get(b) - catCnt.get(a) || a.localeCompare(b));
    return { news, byOrg, cmp, orgs, cats, catCnt, catOf };
  }
  // 시장 동향 네트워크: 동향 분류를 가운데 타원에, 회사를 바깥 타원에 두고, 동향 한 건을 그 회사와 그 분류 사이의 점으로 그린다.
  // 동향은 종형이나 표준담보와 잇지 않는다(원천에 그 연결 값이 비어 있다)
  function mkLayout(g, c, W, H) {
    const t0 = performance.now();
    const d = mkData(g, c);
    const LH = VT_LBL_H;
    const cx = W / 2, cy = (MK_MY + (H - MK_MY - LH)) / 2;
    const rx = Math.max(80, W / 2 - MK_MX), ry = Math.max(80, (H - 2 * MK_MY - LH) / 2);
    const crx = rx * MK_CAT_RHO, cry = ry * MK_CAT_RHO;
    const at = (tt, a, b) => { const th = 2 * Math.PI * tt - Math.PI / 2; return [cx + a * Math.cos(th), cy + b * Math.sin(th)]; };
    const perim = (a, b) => 2 * Math.PI * Math.sqrt((a * a + b * b) / 2);
    const nO = d.orgs.length;
    const tO = new Map(d.orgs.map((oi, k) => [oi, k / Math.max(1, nO)]));
    const tC = new Map();
    const pairs = [];
    d.orgs.forEach(oi => (d.byOrg.get(oi) || []).forEach(([ni]) => pairs.push([oi, d.catOf(ni)])));
    const placeCats = () => {
      const items = d.cats.map(k => [k, circMean(pairs.filter(p => p[1] === k).map(p => tO.get(p[0])))]);
      circSpread(items, perim(crx, cry), MK_CAT_GAP).forEach(([tt], k) => tC.set(k, tt));
    };
    placeCats();
    // 회사 차례를 그 회사 소식의 분류 쪽으로 다시 맞춰 선이 덜 엇갈리게 한 뒤 분류 자리를 한 번 더 계산한다
    const Po = perim(rx, ry);
    for (let round = 0; round < 4; round++) {
      const tgt = d.orgs.map(oi => { const ks = (d.byOrg.get(oi) || []).map(([ni]) => tC.get(d.catOf(ni))); return [oi, ks.length ? circMean(ks) : tO.get(oi)]; });
      circSpread(tgt, Po, Po / Math.max(1, nO) * 0.9).forEach(([tt], oi) => tO.set(oi, tt));
      placeCats();
    }
    // 정한 차례대로 둘레에 같은 간격으로 둔다(시작 위치는 원래 자리에서 가장 덜 움직이게)
    const ord = d.orgs.slice().sort((a, b) => tO.get(a) - tO.get(b) || a - b);
    const base = circMean(ord.map((oi, k) => tO.get(oi) - k / Math.max(1, nO)));
    ord.forEach((oi, k) => tO.set(oi, (base + k / Math.max(1, nO)) % 1));
    placeCats();
    const nodes = [], edges = [], cedges = [], labels = [];
    const pos = new Map();
    d.orgs.forEach(oi => {
      const [x, y] = at(tO.get(oi), rx, ry);
      const th = 2 * Math.PI * tO.get(oi) - Math.PI / 2;
      const nd = { ni: oi, kind: 'o', x, y, r: MK_RO, cnt: (d.byOrg.get(oi) || []).length, cmp: d.cmp.includes(oi), nx: Math.cos(th), ny: Math.sin(th) };
      nodes.push(nd);
      pos.set('o' + oi, nd);
    });
    d.cats.forEach(k => {
      const [x, y] = at(tC.get(k), crx, cry);
      const th = 2 * Math.PI * tC.get(k) - Math.PI / 2;
      const nd = { key: 'MKC:' + k, cat: k, kind: 'c', x, y, r: MK_RC, cnt: d.catCnt.get(k), nx: Math.cos(th), ny: Math.sin(th) };
      nodes.push(nd);
      pos.set('c' + k, nd);
    });
    // 소식 점: 회사에서 분류 쪽으로 MK_U 만큼 간 자리, 같은 회사와 분류의 소식이 여럿이면 선의 수직 방향으로 편다
    const dots = [];
    d.orgs.forEach(oi => {
      const o = pos.get('o' + oi);
      const byCat = new Map();
      (d.byOrg.get(oi) || []).forEach(x => { const k = d.catOf(x[0]); if (!byCat.has(k)) byCat.set(k, []); byCat.get(k).push(x); });
      byCat.forEach((list, k) => {
        const q = pos.get('c' + k);
        const dx = q.x - o.x, dy = q.y - o.y, L = Math.hypot(dx, dy) || 1, ux = dx / L, uy = dy / L;
        list.forEach(([ni, e], j) => {
          const off = (j - (list.length - 1) / 2) * (2 * MK_RN + 8);
          dots.push({ ni, kind: 'n', x: o.x + dx * MK_U - uy * off, y: o.y + dy * MK_U + ux * off, r: MK_RN, org: oi, cat: k, e, nx: -uy, ny: ux });
        });
      });
    });
    // 점끼리, 점과 회사와 분류가 겹치지 않게 민다(점만 움직인다)
    const fixed = nodes.slice();
    for (let it = 0; it < 80; it++) {
      let moved = false;
      dots.forEach((a, i) => {
        const push = (b, both) => {
          const dx = a.x - b.x, dy = a.y - b.y, dist = Math.hypot(dx, dy), need = a.r + b.r + 4;
          if (dist >= need) return;
          const ux = dist ? dx / dist : Math.cos(i), uy = dist ? dy / dist : Math.sin(i), m = (need - dist) / (both ? 2 : 1);
          a.x += ux * m; a.y += uy * m;
          if (both) { b.x -= ux * m; b.y -= uy * m; }
          moved = true;
        };
        for (let j = i + 1; j < dots.length; j++) push(dots[j], true);
        fixed.forEach(b => push(b, false));
      });
      dots.forEach(a => { a.x = Math.min(Math.max(a.x, a.r + 1), W - a.r - 1); a.y = Math.min(Math.max(a.y, a.r + 1), H - a.r - 1); });
      if (!moved) break;
    }
    const clip = (p, q) => { const dx = q.x - p.x, dy = q.y - p.y, L = Math.hypot(dx, dy) || 1; return [[p.x + dx / L * p.r, p.y + dy / L * p.r], [q.x - dx / L * q.r, q.y - dy / L * q.r]]; };
    dots.forEach(nd => {
      nodes.push(nd);
      edges.push({ s: nd.org, t: nd.ni, e: nd.e, pts: clip(pos.get('o' + nd.org), nd) });
      cedges.push({ s: nd.ni, t: 'MKC:' + nd.cat, pts: clip(nd, pos.get('c' + nd.cat)) });
    });
    // 이름표: 회사(이름과 업권, 건수 두 줄)와 분류를 먼저, 소식 날짜는 남는 자리에. 겹치는 자리는 쓰지 않는다
    const nodeBox = nodes.map(n => [n.kind === 'c' ? n.key : n.ni, cbox(n.x, n.y, n.r + 1)]);
    const placed = [];
    const free = (b, own) => b[0] >= 1 && b[1] >= 1 && b[2] <= W - 1 && b[3] <= H - 1 && !placed.some(q => boxOv(b, q)) && !nodeBox.some(([k, q]) => k !== own && boxOv(b, q));
    // 선이 가장 적게 지나는 빈 자리(그 노드에 이어진 선은 세지 않는다)
    const eb = edges.concat(cedges).map(e => [e, ptsBox(e.pts)]);
    const block = (nd, own, w, h) => {
      const cands = labelCands(nd.x, nd.y, nd.r, w, h, nd.nx, nd.ny).concat(labelCands(nd.x, nd.y, nd.r + 18, w, h, nd.nx, nd.ny));
      return bestCand(cands, b => free(b, own), eb, own);
    };
    d.orgs.forEach(oi => {
      const nd = pos.get('o' + oi), n = g.N[oi];
      const nm = orgLabel(n.o), w1 = textW(nm, 600);
      const sub = [];
      if (n.p['기관구분'] && n.p['기관구분'] !== '보험회사') sub.push(App.label(n.p['기관구분']));
      if (n.p['업권'] === '생명보험' || n.p['업권'] === '손해보험') sub.push(App.label(n.p['업권']));
      if (nd.cmp && n.o !== 'EPOST') sub.push(t('grCmpPeer'));
      // 동향이 없는 회사(비교 대상이라 늘 그린다)는 건수 대신 지금 필터에 동향이 없다는 안내
      sub.push(nd.cnt ? t('grNewsCntTpl', { n: fmt(nd.cnt) }) : t(MK_NONE[state.nf] || MK_NONE.week));
      const tx2 = sub.join(', '), w2 = textW(tx2), w = Math.max(w1, w2);
      const b = block(nd, oi, w, 2 * LH);
      if (!b) return;
      placed.push(b);
      const al = b[0] >= nd.x ? 0 : b[2] <= nd.x ? 1 : 0.5;
      const lx = wi => b[0] + (w - wi) * al;
      labels.push({ kind: 'org', ni: oi, tx: nm, box: [lx(w1), b[1], lx(w1) + w1, b[1] + LH], strong: true },
        { kind: 'orgb', ni: oi, tx: tx2, box: [lx(w2), b[1] + LH, lx(w2) + w2, b[3]] });
    });
    d.cats.forEach(k => {
      const nd = pos.get('c' + k);
      const tx = `${App.label(k)} ${t('grNewsCntTpl', { n: fmt(nd.cnt) })}`, w = textW(tx, 600);
      const b = block(nd, nd.key, w, LH);
      if (!b) return;
      placed.push(b);
      labels.push({ kind: 'cat', id: nd.key, tx, box: b, strong: true });
    });
    // 동향 이름표: 날짜(점이 적으면 날짜와 제목 앞부분). 제목은 자료 값 그대로 말줄임만 하고, 선이 지나는 자리밖에 없으면 더 짧게 쓴다
    const withTitle = dots.length <= MK_TITLE_N;
    dots.forEach(nd => {
      const p = g.N[nd.ni].p, date = String(p['발표일자'] || ''), title = String(p['핵심요약'] || g.N[nd.ni].l).trim();
      const vars = (withTitle && title ? MK_TITLE_LEN.map(k => `${date} ${title.length > k ? title.slice(0, k).trim() + '…' : title}`) : []).concat([date]);
      for (let i = 0; i < vars.length; i++) {
        if (i && vars[i] === vars[i - 1]) continue;
        const tx = vars[i], w = textW(tx);
        const b = bestCand(labelCands(nd.x, nd.y, nd.r, w, LH, nd.nx, nd.ny), x => free(x, nd.ni), eb, nd.ni);
        if (!b || (i < vars.length - 1 && lineHits(b, eb, nd.ni))) continue;
        placed.push(b);
        labels.push({ kind: 'news', ni: nd.ni, tx, box: b });
        break;
      }
    });
    return { kind: 'mk', W, H, Hs: H, scroll: false, nodes, edges, cedges, labels, orgs: d.orgs, news: dots.map(x => x.ni), cats: d.cats, ms: performance.now() - t0 };
  }
  function mkNewsTip(g, ni) {
    const p = g.N[ni].p;
    const below = p['선별상태'] === 'below';
    const prob = p['판정확률'] != null && p['판정확률'] !== '' ? `${t('grNewsProbRow')} ${(+p['판정확률']).toFixed(2)}` : '';
    return [p['발표일자'], p['분류유형'] ? App.label(p['분류유형']) : '', p['매체명'], below ? `${App.label('below')}, ${prob}` : ''].filter(Boolean).join(' / ');
  }
  function mkSVG(g, c, lay) {
    const W = lay.W, H = lay.Hs, asc = textAsc();
    const parts = [`<defs>${lbMask('gr-mk-lbm', W, H, lay.labels.map(lb => lb.box))}</defs>`, '<g class="gr-l-edges" mask="url(#gr-mk-lbm)">'];
    lay.cedges.forEach(e => parts.push(`<line class="gr-e gr-mc" data-gr-ekind="${esc(t('grMkCatEdge'))}" data-gr-s="${esc(g.N[e.s].id)}" data-gr-t="${esc(e.t)}" x1="${f1(e.pts[0][0])}" y1="${f1(e.pts[0][1])}" x2="${f1(e.pts[1][0])}" y2="${f1(e.pts[1][1])}"/>`));
    lay.edges.forEach(e => parts.push(`<line class="gr-e gr-me" data-gr-ekind="발표" data-gr-s="${esc(g.N[e.s].id)}" data-gr-t="${esc(g.N[e.t].id)}" data-gr-e="${e.e}" x1="${f1(e.pts[0][0])}" y1="${f1(e.pts[0][1])}" x2="${f1(e.pts[1][0])}" y2="${f1(e.pts[1][1])}" data-tip-title="${esc(g.ekindLabels[EK['발표']])}"/>`));
    parts.push('</g><g class="gr-l-nodes">');
    lay.nodes.forEach(nd => {
      if (nd.kind === 'c') {
        const s2 = MK_RC * 0.7071;
        parts.push(`<g class="gr-v gr-mk-c" transform="translate(${f1(nd.x)} ${f1(nd.y)})" tabindex="-1" role="button" aria-label="${esc(App.label(nd.cat))}" data-gr-fk="mkc:${esc(nd.cat)}" data-gr-mkc="${esc(nd.cat)}" data-gr-id="${esc(nd.key)}" data-gr-kind="동향 분류" data-gr-r="${nd.r}" data-gr-count="${nd.cnt}" data-aim="circle" data-tip-title="${esc(t('grMkCatTipTpl', { cat: App.label(nd.cat), n: fmt(nd.cnt) }))}" data-tip-sub="${esc(t('grMkCatNode'))}"><rect class="gr-v-c" x="${f1(-s2)}" y="${f1(-s2)}" width="${f1(2 * s2)}" height="${f1(2 * s2)}" transform="rotate(45)"/></g>`);
        return;
      }
      const n = g.N[nd.ni];
      if (nd.kind === 'o') {
        const sub = [n.p['기관구분'] ? App.label(n.p['기관구분']) : '', n.p['업권'] ? App.label(n.p['업권']) : '', nd.cmp && n.o !== 'EPOST' ? t('grCmpPeer') : '', t('grNewsCntTpl', { n: fmt(nd.cnt) })].filter(Boolean).join(' / ');
        parts.push(`<g class="gr-v gr-mk-o${n.o === 'EPOST' ? ' is-ours' : ''}${nd.cmp ? ' is-cmp' : ''}" transform="translate(${f1(nd.x)} ${f1(nd.y)})" tabindex="-1" role="button" aria-label="${esc(orgLabel(n.o))}" data-gr-fk="v:${esc(n.id)}" data-gr-id="${esc(n.id)}" data-gr-idx="${nd.ni}" data-gr-kind="회사" data-gr-r="${nd.r}" data-gr-count="${nd.cnt}" data-gr-cmp="${nd.cmp ? 1 : 0}" data-aim="circle" data-tip-title="${esc(orgLabel(n.o))}" data-tip-sub="${esc(sub)}"><circle class="gr-v-c" r="${nd.r}"/></g>`);
      } else {
        const p = n.p;
        const below = p['선별상태'] === 'below';
        const title = String(p['핵심요약'] || n.l);
        parts.push(`<g class="gr-v gr-mk-n${below ? ' is-below' : ''}" transform="translate(${f1(nd.x)} ${f1(nd.y)})" tabindex="-1" role="button" aria-label="${esc(title)}" data-gr-fk="v:${esc(n.id)}" data-gr-id="${esc(n.id)}" data-gr-idx="${nd.ni}" data-gr-kind="시장 동향" data-gr-r="${nd.r}" data-gr-org="${esc(g.N[nd.org].id)}" data-gr-cat="${esc(nd.cat)}" data-gr-state="${esc(p['선별상태'] || '')}" data-aim="circle" data-tip-title="${esc(title)}" data-tip-sub="${esc(mkNewsTip(g, nd.ni))}"><circle class="gr-v-c" r="${nd.r}"/></g>`);
      }
    });
    parts.push('</g><g class="gr-l-labels">');
    lay.labels.forEach(lb => {
      const b = lb.box;
      const forId = lb.kind === 'cat' ? lb.id : g.N[lb.ni].id;
      const mkcAttr = lb.kind === 'cat' ? ` data-gr-mkc="${esc(lb.id.slice(4))}"` : '';
      parts.push(`<text class="gr-tx gr-mlb${lb.strong ? ' gl-1' : ''}" data-gr-lb="${lb.kind}" data-gr-for="${esc(forId)}"${mkcAttr} data-gr-lbox="${b.map(f1).join(',')}" x="${f1(b[0])}" y="${f1(b[1] + 1 + asc)}">${esc(lb.tx)}</text>`);
    });
    parts.push('</g>');
    return `<svg class="gr-net-svg gr-alt-svg gr-mk-svg" id="gr-mk-svg" xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc(t('grPresetNews'))}" data-gr-w="${W}" data-gr-h="${H}" data-gr-ms="${f1(lay.ms)}">${parts.join('')}</svg>`;
  }

  // ---------- 두 보기의 그리기, 선택, 위치 트랜지션 ----------
  function renderAltView(g, c, animate) {
    renderedEdges = new Map();
    if (innerWidth < 1000) {
      lastCenterEl.innerHTML = `<div class="gr-wrap" id="gr-stage-root">${trailNavHTML()}<div class="gr-nl">${state.preset === 'variant' ? vtNarrowHTML(g) : mkNarrowHTML(g, c)}</div></div>`;
      net.lay = null;
      alt.lay = null;
      syncLeftActive();
      return;
    }
    const nav = lastCenterEl.querySelector('#gr-stage-root > .gr-trail');
    let host = lastCenterEl.querySelector('#gr-net');
    if (host && nav) nav.outerHTML = trailNavHTML();
    else {
      lastCenterEl.innerHTML = `<div class="gr-wrap" id="gr-stage-root">${trailNavHTML()}<div class="gr-net" id="gr-net"></div></div>`;
      host = lastCenterEl.querySelector('#gr-net');
    }
    host.classList.remove('is-scroll');
    host.style.height = '';
    const [W, H] = netArea(host);
    if (W < 200 || H < 200) {
      if ((net.retry = (net.retry || 0) + 1) < 30) requestAnimationFrame(() => { if (App.state.tab === 'graph' && state.preset !== 'cover') rerenderGraph(false); });
      return;
    }
    net.retry = 0;
    const prevNet = host.querySelector('#gr-net-svg');
    const prev = animate && prevNet && net.lay && state.preset === 'variant' && moveDur() ? capturePos(prevNet) : null;
    endMove();
    net.lay = null;
    net.ex = null;
    net.hover = null;
    const lay = state.preset === 'variant' ? vtLayout(g, state.varIdx, W, H) : mkLayout(g, c, W, H);
    alt.lay = lay;
    host.classList.toggle('is-scroll', !!lay.scroll);
    host.style.height = H + 'px';
    host.innerHTML = state.preset === 'variant' ? vtSVG(g, c, lay) : mkSVG(g, c, lay);
    syncLeftActive();
    const svg = host.querySelector('svg');
    if (prev) morphIn(svg, prev);
    applyAltState();
    const first = (state.selNode != null && svg.querySelector(`[data-gr-idx="${state.selNode}"]`)) || (state.selCat && svg.querySelector(`[data-gr-id="${CSS.escape(state.selCat)}"]`)) || svg.querySelector('.gr-vbox') || svg.querySelector('[data-gr-fk]');
    if (first) setRoving(svg, first);
    requestAnimationFrame(() => App.updateSelLink(false));
    syncLegend();
  }

  function altSvg() { return lastCenterEl && lastCenterEl.querySelector('#gr-vt-svg, #gr-mk-svg'); }

  // 선택: 선택한 노드와 연결한 엣지와 노드만 원래대로, 나머지는 흐리게(종형 상자 선택은 흐리지 않음)
  function applyAltState() {
    const svg = altSvg();
    if (!svg) return;
    const g = ensureGraph();
    svg.querySelectorAll('.is-sel, .is-keep, .is-esel').forEach(x => x.classList.remove('is-sel', 'is-keep', 'is-esel'));
    let dim = false;
    if (state.selCat) {
      const catEl = svg.querySelector(`[data-gr-id="${CSS.escape(state.selCat)}"]`);
      if (catEl) {
        catEl.classList.add('is-sel', 'is-keep');
        dim = true;
        const keep = new Set([state.selCat]);
        svg.querySelectorAll('.gr-mc').forEach(e => {
          if (e.dataset.grT === state.selCat) {
            e.classList.add('is-keep', 'is-esel');
            keep.add(e.dataset.grS);
          }
        });
        svg.querySelectorAll('.gr-me').forEach(e => {
          if (keep.has(e.dataset.grT)) {
            e.classList.add('is-keep');
            keep.add(e.dataset.grS);
          }
        });
        svg.querySelectorAll('[data-gr-id]').forEach(x => { if (keep.has(x.dataset.grId)) x.classList.add('is-keep'); });
        svg.querySelectorAll('[data-gr-for]').forEach(x => { if (keep.has(x.dataset.grFor)) x.classList.add('is-keep'); });
      }
    }
    const selId = state.selNode != null && g.N[state.selNode] ? g.N[state.selNode].id : null;
    const el = selId ? svg.querySelector(`[data-gr-id="${CSS.escape(selId)}"]`) : null;
    if (el) {
      el.classList.add('is-sel', 'is-keep');
      if (!el.classList.contains('gr-vbox')) {
        dim = true;
        const keep = new Set([selId]);
        svg.querySelectorAll('.gr-e').forEach(e => { if (e.dataset.grS === selId || e.dataset.grT === selId) { e.classList.add('is-keep'); keep.add(e.dataset.grS); keep.add(e.dataset.grT); } });
        // 시장 동향: 회사를 선택하면 그 회사 동향의 분류까지 남긴다
        svg.querySelectorAll('.gr-mc').forEach(e => { if (keep.has(e.dataset.grS) && !e.classList.contains('is-keep')) { e.classList.add('is-keep'); keep.add(e.dataset.grT); } });
        svg.querySelectorAll('[data-gr-id]').forEach(x => { if (keep.has(x.dataset.grId)) x.classList.add('is-keep'); });
        svg.querySelectorAll('[data-gr-for]').forEach(x => { if (keep.has(x.dataset.grFor)) x.classList.add('is-keep'); });
      }
    }
    if (state.selEdge && state.selEdge.startsWith('e:')) {
      const ee = svg.querySelector(`.gr-e[data-gr-e="${CSS.escape(state.selEdge.slice(2))}"]`);
      if (ee) {
        dim = true;
        ee.classList.add('is-esel', 'is-keep');
        svg.querySelectorAll('[data-gr-id], [data-gr-for]').forEach(x => { const id = x.dataset.grId || x.dataset.grFor; if (id === ee.dataset.grS || id === ee.dataset.grT) x.classList.add('is-keep'); });
      }
    }
    svg.classList.toggle('is-selm', dim);
  }

  function altActivate(el) {
    const g = ensureGraph();
    if (!el) {
      if (App.state.sel.graph != null || state.selNode != null || state.selEdge != null || state.selCat) App.unselect({ restoreFocus: false });
      return;
    }
    if (el.dataset.grMore != null) el = altSvg().querySelector(`[data-gr-idx="${el.dataset.grForIdx}"]`) || el;
    if (el.dataset.grMkc != null) {
      const cat = el.dataset.grMkc;
      const catId = 'MKC:' + cat;
      if (state.selCat === catId && App.state.sel.graph === 'mkc:' + cat) {
        App.unselect({ restoreFocus: false });
        return;
      }
      state.selCat = catId;
      state.selNode = null;
      state.selEdge = null;
      net.focusKey = net.selFk = fkOf(el);
      App.select('mkc:' + cat, { animate: true, focus: false });
      applyAltState();
      return;
    }
    if (el.dataset.grIdx != null) {
      const ni = +el.dataset.grIdx;
      const key = 'n:' + g.N[ni].id;
      if (state.selNode === ni && App.state.sel.graph === key) {
        App.unselect({ restoreFocus: false });
        return;
      }
      state.selNode = ni;
      state.selCat = null;
      state.selEdge = null;
      net.focusKey = net.selFk = fkOf(el);
      App.select(key, { animate: true, focus: false });
      applyAltState();
    } else if (el.dataset.grE != null) {
      const ek = 'e:' + el.dataset.grE;
      const key = 'edge:' + ek;
      if (state.selEdge === ek && App.state.sel.graph === key) {
        App.unselect({ restoreFocus: false });
        return;
      }
      state.selEdge = ek;
      state.selNode = null;
      state.selCat = null;
      App.select(key, { animate: true, focus: false });
      applyAltState();
    }
  }
  function altClick(e) {
    let el = e.target.closest && e.target.closest('[data-gr-idx], [data-gr-mkc], [data-gr-more], .gr-e[data-gr-e]');
    if (el && el.tagName && el.tagName.toLowerCase() === 'text' && el.dataset.grMkc != null) {
      const svg = altSvg();
      const node = svg && svg.querySelector(`.gr-mk-c[data-gr-mkc="${CSS.escape(el.dataset.grMkc)}"]`);
      if (node) el = node;
    }
    altActivate(el || null);
  }

  // 담보별 연결에서 종형 구성으로: 앵커는 가운데 상자로, 보유 표준담보는 바깥 타원으로 옮기고 나머지는 흐려지며 빠진다(4.4)
  function morphIn(svg, prev) {
    const dur = moveDur();
    if (!dur || !svg) return;
    const ms = App.motionScale ? App.motionScale() : 1;
    const ghost = svg.querySelector('.gr-l-ghost');
    const used = new Set();
    const moves = [];
    const anchorOf = id => { let hit = null; prev.a.forEach(q => { if (!hit && q.el.dataset.grId === id) hit = q; }); return hit; };
    svg.querySelectorAll('[data-gr-mid]').forEach(el => {
      const m = /translate\(([-\d.]+)[ ,]+([-\d.]+)\)/.exec(el.getAttribute('transform') || '');
      if (!m) return;
      const to = `translate(${m[1]}px, ${m[2]}px)`;
      const isBox = el.classList.contains('gr-vbox');
      const q = isBox ? anchorOf(el.dataset.grMid) : prev.n.get(el.dataset.grMid);
      el.style.transition = 'none';
      if (q) {
        used.add(q.el);
        el.style.transform = `translate(${f1(q.x)}px, ${f1(q.y)}px)` + (isBox ? ` scale(${Math.max(0.05, (2 * q.R) / (isBox ? (+el.querySelector('.gr-vbox-r').getAttribute('width') || VT_BOX[0]) : VT_BOX[0])).toFixed(3)})` : '');
        moves.push([el, to, false]);
      } else {
        el.style.transform = `${to} scale(0.6)`;
        el.style.opacity = '0';
        moves.push([el, to, true]);
      }
    });
    const gone = [];
    prev.n.forEach(q => { if (!used.has(q.el)) gone.push(q); });
    prev.a.forEach(q => { if (!used.has(q.el)) gone.push(q); });
    gone.forEach(q => { q.el.classList.remove('is-keep', 'is-sel', 'is-big', 'is-on'); q.el.style.transition = 'none'; q.el.style.transform = `translate(${f1(q.x)}px, ${f1(q.y)}px)`; q.el.style.opacity = '1'; ghost.appendChild(q.el); });
    prev.g.forEach(q => { q.el.style.transition = 'none'; q.el.style.opacity = '1'; ghost.appendChild(q.el); gone.push(q); });
    prev.layers.forEach(l => { l.style.transition = 'none'; l.style.opacity = prev.opacity.get(l); ghost.appendChild(l); });
    ghost.querySelectorAll('[data-gr-fk]').forEach(x => { x.removeAttribute('data-gr-fk'); x.removeAttribute('tabindex'); });
    const newEdges = Array.from(svg.querySelectorAll(':scope > .gr-l-edges .gr-e'));
    const layers = Array.from(svg.querySelectorAll(':scope > .gr-l-labels, :scope > .gr-l-sec'));
    newEdges.forEach(el => { el.setAttribute('pathLength', '1'); el.style.strokeDasharray = '1'; el.style.strokeDashoffset = '1'; });
    layers.forEach(l => { l.style.opacity = '0'; });
    net.moving = true;
    svg.getBoundingClientRect();
    moves.forEach(([el, to, enter]) => {
      if (enter) { el.style.transition = `opacity ${dur * 0.5}ms var(--ease-in) ${dur * 0.5}ms, transform ${dur * 0.5}ms var(--ease-in) ${dur * 0.5}ms`; el.style.opacity = '1'; }
      else el.style.transition = `transform ${dur}ms var(--ease-graph-move)`;
      el.style.transform = to;
    });
    gone.forEach(q => { q.el.style.transition = `opacity ${Math.round(dur * 0.4)}ms var(--ease-out)`; q.el.style.opacity = '0'; });
    prev.layers.forEach(l => { l.style.transition = `opacity ${Math.round(dur * 0.25)}ms var(--ease-out)`; l.style.opacity = '0'; });
    net.moveT = setTimeout(() => {
      net.moveT = 0;
      net.moving = false;
      if (!svg.isConnected) return;
      moves.forEach(([el]) => { el.style.transition = ''; el.style.transform = ''; el.style.opacity = ''; });
      ghost.textContent = '';
      const drawMs = Math.round(320 * ms), lbMs = Math.round(120 * ms);
      newEdges.forEach(el => { el.style.transition = `stroke-dashoffset ${drawMs}ms var(--ease-in)`; el.style.strokeDashoffset = '0'; });
      layers.forEach(l => { l.style.transition = `opacity ${lbMs}ms var(--ease-in)`; l.style.opacity = '1'; });
      net.moveTs.push(setTimeout(() => {
        newEdges.forEach(el => { el.style.transition = ''; el.style.strokeDasharray = ''; el.style.strokeDashoffset = ''; el.removeAttribute('pathLength'); });
        layers.forEach(l => { l.style.transition = ''; l.style.opacity = ''; });
      }, Math.max(drawMs, lbMs) + 40));
    }, dur + 20);
  }

  // 종형 구성에서 담보별 연결로: 지금 보이는 위치를 담보별 연결의 위치 트랜지션(startMove) 입력으로 바꾼다
  function capturePosVt(svg, lay) {
    const sr = svg.getBoundingClientRect();
    const c = el => { const r = el.getBoundingClientRect(); return { x: r.left - sr.left + r.width / 2, y: r.top - sr.top + r.height / 2, R: r.width / 2 }; };
    const pos = { n: new Map(), g: new Map(), a: new Map() };
    svg.querySelectorAll('.gr-l-nodes > .gr-v').forEach(el => pos.n.set(el.dataset.grId, Object.assign(c(el.querySelector('.gr-v-c')), { el })));
    const box = svg.querySelector('.gr-vbox');
    const a = box && lay.anc.find(x => x.id === box.dataset.grId);
    if (a) pos.a.set(a.key, Object.assign(c(box), { R: a.r, el: box }));
    pos.layers = Array.from(svg.querySelectorAll(':scope > .gr-l-edges, :scope > .gr-l-labels, :scope > .gr-l-sec, :scope > .gr-l-box'));
    pos.opacity = new Map(pos.layers.map(l => [l, getComputedStyle(l).opacity]));
    return pos;
  }

  // 다른 보기로 넘어간다(앵커 클릭, 검색, 상세 패널의 "종형 구성에서 보기", 다른 탭에서 들어올 때)
  function openAlt(preset, vi, selNi) {
    const g = ensureGraph();
    const c = App.ctx();
    pushUndo();
    const fromNet = state.preset === 'cover';
    initPresetState(preset, c, true, vi);
    if (preset === 'news' && selNi != null && g.N[selNi].k === NK['시장 동향']) {
      ['week', 'allweek', 'all'].some(f => { if (mkNewsSet(g, f).includes(selNi)) { state.nf = f; return true; } return false; });
    }
    const target = selNi != null ? selNi : (preset === 'variant' ? state.varIdx : null);
    state.selNode = target;
    state.focusNode = target;
    state.selEdge = null;
    state.selCat = null;
    if (lastLeftEl) renderLeftZone(lastLeftEl);
    rerenderGraph(fromNet);
    if (App.state.sel.graph != null) App.unselect({ push: false, restoreFocus: false, animate: false });
    if (target != null) App.select('n:' + g.N[target].id, { animate: true, focus: false });
    else App.unselect({ push: false, restoreFocus: false });
    const svg = altSvg();
    const el = svg && target != null && svg.querySelector(`[data-gr-idx="${target}"]`);
    if (el) { setRoving(svg, el); try { el.focus({ preventScroll: true }); } catch (e) { /* */ } }
  }

  function vtLeftHTML(g) {
    const vf = state.vf;
    const b = (k, nm, on) => `<button type="button" class="gr-flt${on ? ' is-on' : ''}" data-gr-vf="${esc(k)}" aria-pressed="${on}"><span>${esc(nm)}</span></button>`;
    const rv = revOf(g, state.varIdx);
    return `<div><span class="gr-sec-k">${esc(t('grVtFilterHead'))}</span><div class="gr-flts gr-flts-2">
        ${b('renew:갱신', t('grRenewY'), vf.renew === '갱신')}${b('renew:비갱신', t('grRenewN'), vf.renew === '비갱신')}${b('main', t('grMainFirst'), vf.main)}
        ${rv ? b('rev', t('grRevToggle'), vf.rev) : ''}
      </div></div>
      <div><span class="gr-sec-k">${esc(t('grPropDomain'))}</span><div class="gr-flts gr-flts-2">${domOrder(g).map(d => b('dom:' + d, d, vf.dom === d)).join('')}</div></div>
      ${legendBlockHTML(legendBodyHTML(g, App.ctx()))}`;
  }
  function mkLeftHTML(g, c) {
    const fl = [['week', t('grNfWeek')], ['allweek', t('grNfAllWeek')], ['all', t('grNfAll')]];
    return `<div><span class="gr-sec-k">${esc(t('grVtFilterHead'))}</span><div class="gr-flts">${fl.map(([k, nm]) => `<button type="button" class="gr-flt${state.nf === k ? ' is-on' : ''}" data-gr-nf="${k}" aria-pressed="${state.nf === k}"><span>${esc(nm)}</span><span class="num">${fmt(mkNewsSet(g, k).length)}</span></button>`).join('')}</div></div>
      <p class="gr-mk-note">${esc(t('grMkCmpNote'))}</p>
      ${legendBlockHTML(legendBodyHTML(g, c))}`;
  }
  // drawn 을 주면 지금 그려진 것만(legendDrawn), 없으면 전체(1,000px 미만의 범례 창)
  function altLegendHTML(g, drawn) {
    const row = (sw, label) => `<span class="gr-lg-it">${swatchSVG(sw)}<span>${esc(label)}</span></span>`;
    const on = k => !drawn || drawn[k];
    const sec = (cls2, head, items) => (items.some(Boolean) ? `<div class="gr-lg-sec${cls2}"><span class="gr-lg-h">${esc(head)}</span>${items.filter(Boolean).join('')}</div>` : '');
    if (state.preset === 'news') {
      // 당사(우체국, 금색 테두리): 지금 그린 회사 노드에 우체국이 있을 때만
      const ours = !drawn || !!(alt.lay && alt.lay.kind === 'mk' && alt.lay.nodes.some(n => n.kind === 'o' && g.N[n.ni].o === 'EPOST'));
      return sec('', t('grLgNodeHead'), [
        ours && row('<g class="gr-mk-o is-ours is-cmp" transform="translate(11 9)"><circle class="gr-v-c" r="6.5"/></g>', t('grLgOursOrg')),
        on('cmp') && row('<g class="gr-mk-o is-cmp" transform="translate(11 9)"><circle class="gr-v-c" r="6.5"/></g>', t('grLgCmpOrg')),
        on('other') && row('<g class="gr-mk-o" transform="translate(11 9)"><circle class="gr-v-c" r="6.5"/></g>', t('grLgOtherOrg')),
        on('cat') && row('<g class="gr-mk-c" transform="translate(11 9)"><rect class="gr-v-c" x="-5" y="-5" width="10" height="10" transform="rotate(45)"/></g>', t('grMkCatNode')),
        on('passed') && row('<g class="gr-mk-n" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', g.kindLabels[NK['시장 동향']]),
        on('below') && row('<g class="gr-mk-n is-below" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', App.label('below')),
      ]) + sec('', t('grLgEdgeHead'), [
        on('pub') && row('<line class="gr-e gr-me" x1="2" y1="9" x2="20" y2="9"/>', g.ekindLabels[EK['발표']]),
        on('catEdge') && row('<line class="gr-e gr-mc" x1="2" y1="9" x2="20" y2="9"/>', t('grMkCatEdge')),
      ]);
    }
    const doms = domOrder(g).slice(0, 5);
    return sec(' is-2col', t('grLgNodeHead'), [
      on('rider') && row('<g class="gr-v gr-v-r" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', g.kindLabels[NK['특약']]),
      on('ben') && row('<g class="gr-v gr-v-b" transform="translate(11 9)"><circle class="gr-v-c" r="4.5"/></g>', g.kindLabels[NK['급부']]),
    ]) + sec(' is-2col', t('grPropDomain'), doms.map((d, i) => row(`<circle class="gr-v-c" cx="11" cy="9" r="6" style="fill:var(--gr-dom-${i})"/>`, d)))
      + sec(' is-2col', t('grLgMark'), [
        on('mwait') && row('<g class="gr-v gr-v-b is-mwait" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', App.label('대기')),
        on('wait') && row('<g class="gr-v gr-v-b is-wait" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', t('grMkWait')),
        on('newrev') && row('<g class="gr-v gr-v-r" transform="translate(11 9)"><circle class="gr-v-c" r="5"/><circle class="gr-v-newrev" r="8"/></g>', t('grRevNew')),
        on('link') && row('<g class="gr-v gr-v-r" transform="translate(9 10)"><circle class="gr-v-c" r="5"/><rect class="gr-v-link" x="4" y="-8" width="5" height="5"/></g>', App.label('가입금액연동')),
        on('more') && row('<g class="gr-vmore"><rect x="1" y="2" width="20" height="14"/></g>', t('grLgMore')),
      ]) + sec(' is-2col', t('grLgEdgeHead'), [
        on('inc') && row('<line class="gr-e gr-ve gr-ve-inc" x1="2" y1="9" x2="20" y2="9"/>', g.ekindLabels[EK['포함']]),
        on('map') && row('<line class="gr-e gr-ve gr-ve-map" x1="2" y1="9" x2="20" y2="9"/>', g.ekindLabels[EK['매핑']]),
        on('relInc') && row('<line class="gr-e gr-e-rel gr-ve-rel gr-e-rel-inc" x1="2" y1="9" x2="20" y2="9"/>', t('grLgRelInc')),
        on('relUni') && row('<line class="gr-e gr-e-rel gr-ve-rel gr-e-rel-uni" x1="2" y1="9" x2="20" y2="9"/>', t('grLgRelUni')),
        on('cons') && row('<line class="gr-e gr-ve gr-ve-cons" x1="2" y1="9" x2="20" y2="9"/>', g.ekindLabels[EK['결합제약']]),
      ]);
  }

  // 1,000px 미만(8.3): 종형 구성은 보장 대분류별 구역에 표준담보 목록, 탭하면 그 담보로 가는 특약과 급부
  function vtNarrowHTML(g) {
    const vi = state.varIdx;
    if (vi == null) return '';
    const held = g.heldBy.get(vi);
    const doms = domOrder(g);
    const stds = held ? Array.from(held.keys()).sort((a, b) => a - b) : [];
    const secs = doms.map((d, i) => [d, i, stds.filter(si => { const k = doms.indexOf(domOf(g, si)); return (k < 0 ? 4 : Math.min(k, 4)) === i; })]).filter(x => x[2].length);
    const head = `<div class="gr-nl-hd"><span class="gl-1">${esc(fullVarName(g, vi))}</span><span>${esc(orgLabel(g.N[vi].o))}</span></div>`;
    return `<section class="gr-nl-card">${head}${nlDomBarHTML(g, stds)}</section>` + secs.map(([d, i, list]) => `<section class="gr-nl-card"><div class="gr-nl-hd"><span class="gl-1">${esc(d)}</span><span>${esc(t('grGrpCntTpl', { n: fmt(list.length) }))}</span></div>
      <div class="gr-nl-chips">${list.map(si => nlChipHTML(g, si, [], i, state.selNode === si)
        + (state.selNode === si ? `<div class="gr-nl-exp"><button type="button" class="gr-nl-more" data-gr-detail="n:${esc(g.N[si].id)}">${esc(t('grNlDetail'))}</button><ul class="gr-nl-rs">${nlChainHTML(g, vi, si)}</ul></div>` : '')).join('')}</div></section>`).join('');
  }
  function mkNarrowHTML(g, c) {
    const d = mkData(g, c);
    return d.orgs.map(oi => { const list = d.byOrg.get(oi) || []; return `<div class="gr-nl-step"><div class="gr-nl-hd"><span>${esc(orgLabel(g.N[oi].o))}</span><span>${esc(t('grNewsCntTpl', { n: fmt(list.length) }))}</span></div>
      <div class="gr-nl-items">${list.map(([ni]) => { const p = g.N[ni].p; return `<button type="button" class="gr-nl-it${state.selNode === ni ? ' is-sel' : ''}" data-gr-node="${esc(g.N[ni].id)}" data-gr-idx="${ni}">${esc([p['발표일자'], p['분류유형'] ? App.label(p['분류유형']) : ''].filter(Boolean).join(', '))} ${esc(String(p['핵심요약'] || g.N[ni].l))}</button>`; }).join('')}</div></div>`; }).join('');
  }

  function altCopy(g) {
    const lay = alt.lay;
    if (state.preset === 'variant' && lay && lay.kind === 'vt') {
      const rows = [];
      lay.riders.forEach(r => {
        const bs = lay.bens.filter(b => lay.benRider.get(b) === r);
        if (!bs.length) rows.push([g.N[r].l, '', '']);
        bs.forEach(b => rows.push([g.N[r].l, g.N[b].l, (g.benStds.get(b) || []).map(x => g.N[x.std].l).join(', ')]));
      });
      App.copyRows(t('grCopyVtCols').split(','), rows, { title: `${t('grPresetVariant')} ${fullVarName(g, lay.vi)}` });
      return;
    }
    const news = lay && lay.kind === 'mk' ? lay.news : mkNewsSet(g, state.nf);
    const rows = news.map(ni => { const p = g.N[ni].p, pb = newsPub(g, ni); return [pb ? orgLabel(g.N[pb.org].o) : '', p['발표일자'] || '', p['분류유형'] ? App.label(p['분류유형']) : '', p['핵심요약'] || g.N[ni].l, p['선별상태'] ? App.label(p['선별상태']) : '']; });
    App.copyRows(t('grCopyMkCols').split(','), rows, { title: t('grPresetNews') });
  }

  // ---------- 위임 이벤트(클릭, 검색, 엣지 가리킴 칩, 키보드 화살표 및 되돌리기) ----------
  document.addEventListener('input', e => {
    if (App.state.tab !== 'graph') return;
    if (e.target && e.target.id === 'gr-search') {
      updateSearchSugg(e.target.value);
    }
  });

  document.addEventListener('pointerover', e => {
    if (App.state.tab !== 'graph' || !lastCenterEl || e.pointerType === 'touch') return;
    const eg = e.target.closest && e.target.closest('[data-gr-edge]');
    if (eg) showEdgeHoverChip(eg);
    else if (hoveredEdgeEl) clearEdgeHoverChip();
  });

  document.addEventListener('pointerout', e => {
    if (App.state.tab !== 'graph' || !hoveredEdgeEl) return;
    const rel = e.relatedTarget;
    if (!rel || !(rel.closest && rel.closest('[data-gr-edge]') === hoveredEdgeEl)) {
      clearEdgeHoverChip();
    }
  });

  document.addEventListener('pointerdown', e => {
    if (App.state.tab !== 'graph' || !lastCenterEl) return;
    const eg = e.target.closest && e.target.closest('[data-gr-edge]');
    if (eg) {
      const chip = lastCenterEl.querySelector('#gr-edge-chip');
      if (chip && !chip.hidden) chip.classList.add('is-press');
    }
  }, { passive: true });

  document.addEventListener('pointerup', () => {
    if (!lastCenterEl) return;
    const chip = lastCenterEl.querySelector('#gr-edge-chip');
    if (chip) chip.classList.remove('is-press');
  }, { passive: true });

  document.addEventListener('click', e => {
    if (App.state.tab !== 'graph') return;
    const c = App.ctx();

    const altS = e.target.closest && e.target.closest('#gr-vt-svg, #gr-mk-svg');
    if (altS) {
      e.stopPropagation();
      altClick(e);
      return;
    }

    // 종형 구성과 시장 동향의 필터(6절 9, 10번, 7절 2번)
    const vfb = e.target.closest && e.target.closest('[data-gr-vf]');
    if (vfb) {
      e.stopPropagation();
      pushUndo();
      const [k, v] = vfb.dataset.grVf.split(':');
      const vf = Object.assign({}, state.vf);
      if (k === 'renew') vf.renew = vf.renew === v ? null : v;
      else if (k === 'dom') vf.dom = vf.dom === v ? null : v;
      else if (k === 'main') vf.main = !vf.main;
      else if (k === 'rev') vf.rev = !vf.rev;
      state.vf = vf;
      syncLeftActive();
      rerenderGraph(false);
      if (state.selNode != null) App.select('n:' + ensureGraph().N[state.selNode].id, { animate: false, push: false, focus: false });
      return;
    }
    const ltg = e.target.closest && e.target.closest('[data-gr-legtg]');
    if (ltg) {
      e.stopPropagation();
      setLegOpen(!legOpen, false);
      return;
    }
    const nfb = e.target.closest && e.target.closest('[data-gr-nf]');
    if (nfb) {
      e.stopPropagation();
      pushUndo();
      state.nf = nfb.dataset.grNf;
      syncLeftActive();
      rerenderGraph(false);
      if (state.selCat) App.select('mkc:' + state.selCat.slice(4), { animate: false, push: false, focus: false });
      return;
    }
    const gst = e.target.closest && e.target.closest('[data-gr-go-std]');
    if (gst) {
      e.stopPropagation();
      const si = +gst.dataset.grGoStd;
      if (!sceneOf(ensureGraph(), c).info.has(si)) { App.toast(t('grNotInScene')); return; }
      if (state.preset !== 'cover') { pushUndo(); initPresetState('cover', c, true); if (lastLeftEl) renderLeftZone(lastLeftEl); }
      netSelectStd(si, { rerender: true });
      return;
    }
    const sidx = e.target.closest && e.target.closest('[data-gr-sel-idx]');
    if (sidx) {
      e.stopPropagation();
      const ni = +sidx.dataset.grSelIdx;
      const svg = altSvg();
      const el = svg && svg.querySelector(`[data-gr-idx="${ni}"]`);
      if (el) altActivate(el);
      else jumpToAnyNode(ni, c);
      return;
    }

    const netSvg = e.target.closest && e.target.closest('#gr-net-svg');
    if (netSvg) {
      e.stopPropagation();
      netClick(e, netSvg);
      return;
    }

    const flt = e.target.closest && e.target.closest('[data-gr-filter]');
    if (flt) {
      e.stopPropagation();
      if (flt.getAttribute('aria-disabled') === 'true') return;
      pushUndo();
      state.filter = state.filter === flt.dataset.grFilter ? null : flt.dataset.grFilter;
      syncLeftActive();
      applyNetState();
      return;
    }

    const ov = e.target.closest && e.target.closest('[data-gr-open-var]');
    if (ov) {
      e.stopPropagation();
      netOpenVariant(+ov.dataset.grOpenVar);
      return;
    }

    const pst = e.target.closest && e.target.closest('[data-gr-pick-std]');
    if (pst) {
      e.stopPropagation();
      netSelectStd(+pst.dataset.grPickStd);
      return;
    }

    const pr = e.target.closest && e.target.closest('[data-gr-preset]');
    if (pr) {
      e.stopPropagation();
      if (pr.dataset.grPreset !== state.preset) {
        const savedUndo = undoStack.slice();
        const curSnap = cloneStateSnap();
        if (!savedUndo.length || savedUndo[savedUndo.length - 1] !== curSnap) savedUndo.push(curSnap);
        if (savedUndo.length > 40) savedUndo.shift();
        initPresetState(pr.dataset.grPreset, c, false);
        undoStack = savedUndo;
      } else {
        initPresetState(pr.dataset.grPreset, c, false);
      }
      App.unselect({ push: false, restoreFocus: false });
      if (lastLeftEl) renderLeftZone(lastLeftEl);
      rerenderGraph(true);
      return;
    }

    const act = e.target.closest && e.target.closest('[data-gr-act]');
    if (act) {
      e.stopPropagation();
      if (act.dataset.grAct === 'undo') {
        stepBack('any');
      } else if (act.dataset.grAct === 'reset') {
        // 초기화는 선택과 탐색 경로와 함께 켜 둔 필터도 푼다(시장 동향 보기가 필터를 이번 주차로 되돌리는 것과 같게)
        state.filter = null;
        state.expSlot = null;
        if (state.preset === 'variant') state.vf = { renew: null, main: false, dom: null, rev: false };
        initPresetState(state.preset, c, false);
        App.unselect({ push: false, restoreFocus: false });
        if (lastLeftEl) renderLeftZone(lastLeftEl);
        rerenderGraph(true);
      }
      return;
    }

    const tr = e.target.closest && e.target.closest('[data-gr-trail]');
    if (tr) {
      e.stopPropagation();
      const idx = +tr.dataset.grTrail;
      const item = trail[idx];
      if (!item) return;
      pushUndo();
      restoreStateSnap(item.snap);
      trail = trail.slice(0, idx + 1);
      rerenderGraph(true);
      reselectFromState();
      return;
    }

    const sg = e.target.closest && e.target.closest('[data-gr-sugg]');
    if (sg) {
      e.stopPropagation();
      const ni = +sg.dataset.grSugg;
      state.query = '';
      jumpToAnyNode(ni, c);
      return;
    }

    // 1,000px 미만 목록: 상세와 근거 버튼은 상세 시트를 연다
    const dt = e.target.closest && e.target.closest('[data-gr-detail]');
    if (dt) {
      e.stopPropagation();
      App.select(dt.dataset.grDetail, { animate: true, focus: false });
      return;
    }
    // 1,000px 미만 목록의 노드. 담보 칩은 상세 시트를 열지 않고 그 아래에 펼치며, 다시 탭하면 접는다(8.3)
    const nd = e.target.closest && e.target.closest('[data-gr-node]');
    if (nd) {
      e.stopPropagation();
      const ni = +nd.dataset.grIdx;
      if (nd.classList.contains('gr-nl-chip')) {
        if (state.preset === 'cover') {
          if (state.selStd === ni) { state.selStd = null; rerenderGraph(false); } else netSelectStd(ni, { rerender: true, noPanel: true });
        } else {
          state.selNode = state.selNode === ni ? null : ni;
          state.selEdge = null;
          rerenderGraph(false);
        }
        const again = lastCenterEl && lastCenterEl.querySelector(`.gr-nl-chip[data-gr-idx="${ni}"]`);
        if (again) again.focus({ preventScroll: true });
        return;
      }
      if (state.preset === 'cover') { netSelectStd(ni, { rerender: true }); return; }
      state.selNode = ni;
      state.selEdge = null;
      App.select('n:' + ensureGraph().N[ni].id, { animate: true, focus: false });
      rerenderGraph(false);
      restoreGraphNodeFocus(ni);
    }
  });


  document.addEventListener('keydown', e => {
    if (App.state.tab !== 'graph') return;
    if (e.target && e.target.id === 'gr-search') {
      if (e.key === 'Enter') {
        const first = lastLeftEl && lastLeftEl.querySelector('[data-gr-sugg]');
        if (first) { e.preventDefault(); first.click(); }
      } else if (e.key === 'Escape') {
        const sugg = lastLeftEl && lastLeftEl.querySelector('#gr-sugg');
        if (sugg && !sugg.hidden) { e.stopPropagation(); sugg.hidden = true; }
      }
      return;
    }

    // 담보별 연결: 화살표는 그 방향 ±45도 안의 가장 가까운 대상, Home 은 기준 앵커, End 는 마지막 그룹 라벨, Enter 와 Space 는 선택(4.7)
    const fkEl = e.target.closest && e.target.closest('#gr-net-svg [data-gr-fk]');
    if (fkEl && !e.ctrlKey && !e.metaKey && !e.altKey) {
      const svg = fkEl.closest('#gr-net-svg');
      if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) {
        e.preventDefault();
        netArrow(svg, fkEl, e.key);
        return;
      }
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        net.focusKey = fkOf(fkEl);
        netActivate(hitOfEl(fkEl));
        // 선택 뒤 포커스가 body 로 빠지지 않게 같은 대상(다시 그렸으면 새 요소)에 둔다
        requestAnimationFrame(() => {
          const sv = lastCenterEl && lastCenterEl.querySelector('#gr-net-svg');
          const el = sv && net.focusKey && sv.querySelector(`[data-gr-fk="${CSS.escape(net.focusKey)}"]`);
          if (el && (document.activeElement === document.body || !document.activeElement || !document.activeElement.isConnected)) { setRoving(sv, el); try { el.focus({ preventScroll: true }); } catch (err) { /* */ } }
        });
        return;
      }
    }

    // 종형 구성과 시장 동향: 화살표는 그 방향 ±45도 안의 가장 가까운 노드, Enter 와 Space 는 선택
    const avEl = e.target.closest && e.target.closest('#gr-vt-svg [data-gr-fk], #gr-mk-svg [data-gr-fk]');
    if (avEl && !e.ctrlKey && !e.metaKey && !e.altKey) {
      if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.key)) { e.preventDefault(); netArrow(avEl.closest('svg'), avEl, e.key); return; }
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); altActivate(avEl); return; }
    }

    const typing = e.target.closest && e.target.closest('input,select,textarea');
    if (typing) return;
    if ((e.key === 'z' || e.key === 'Z') && !e.ctrlKey && !e.metaKey && !e.altKey) {
      const undoBtn = lastLeftEl && lastLeftEl.querySelector('#gr-btn-undo');
      if (undoBtn && !undoBtn.disabled) undoBtn.click();
    }
  });

  function peekUndoObj() {
    if (!undoStack.length) return null;
    try { return JSON.parse(undoStack[undoStack.length - 1]); } catch (e) { return null; }
  }
  function canStepBack(scope) {
    const prev = peekUndoObj();
    if (!prev) return false;
    const isViewChange = prev.preset !== state.preset || prev.varIdx !== state.varIdx;
    if (scope === 'viewChange') return isViewChange;
    if (scope === 'sel') {
      if (isViewChange) return false;
      return prev.selStd != null || prev.selGroup != null || prev.selNode != null || prev.selEdge != null || prev.selCat != null;
    }
    return true;
  }
  function stepBack(scope) {
    if (!canStepBack(scope)) return false;
    const prev = undoStack.pop();
    if (!prev) return false;
    const prevPreset = state.preset;
    restoreStateSnap(prev);
    if (state.preset === 'cover') {
      if (state.preset !== prevPreset) {
        trail = [];
        recordTrail(t('grPresetCover'));
      }
      syncCoverTrail();
    } else if (state.preset !== prevPreset) {
      trail = [];
      if (state.preset === 'variant') {
        recordTrail(t('grPresetVariant'));
        if (state.varIdx != null) recordTrail(fullVarName(ensureGraph(), state.varIdx));
      } else if (state.preset === 'news') {
        recordTrail(t('grPresetNews'));
      }
    } else if (trail.length > 1) trail.pop();
    if (lastLeftEl && state.preset !== prevPreset) renderLeftZone(lastLeftEl);
    else syncLeftActive();
    rerenderGraph(true);
    reselectFromState();
    return true;
  }
  function syncUndoOnNavBack(restoredKey) {
    const prev = peekUndoObj();
    if (!prev || prev.preset !== state.preset || prev.varIdx !== state.varIdx) return;
    const g = ensureGraph();
    const matchKey = prev.selEdge ? ('edge:' + prev.selEdge)
      : prev.selCat ? ('mkc:' + prev.selCat.slice(4))
      : prev.selStd != null && g.N[prev.selStd] ? ('n:' + g.N[prev.selStd].id)
      : prev.selGroup ? ('grp:' + prev.selGroup)
      : prev.selNode != null && g.N[prev.selNode] ? ('n:' + g.N[prev.selNode].id)
      : null;
    if (matchKey === restoredKey) {
      undoStack.pop();
      syncLeftActive();
    }
  }

  App.on('select', (tabId, key) => {
    if (tabId !== 'graph') return;
    if (key == null) {
      if (state.preset === 'cover' && (state.selNode != null || state.selEdge != null || state.selStd != null || state.selGroup)) {
        const svg = lastCenterEl && lastCenterEl.querySelector('#gr-net-svg');
        const fk = net.selFk || net.focusKey;
        net.selFk = null;
        const ae = document.activeElement;
        const hadFocus = !ae || ae === document.body || (svg && svg.contains(ae));
        clearSel();
        dropSelTrail();
        applyNetState();
        refreshTrail();
        // Esc 로 풀면 포커스는 선택했던 노드로 돌아간다(4.7)
        const el = svg && fk && svg.querySelector(`[data-gr-fk="${CSS.escape(fk)}"]`);
        if (el && hadFocus) { setRoving(svg, el); try { el.focus({ preventScroll: true }); } catch (e) { /* */ } }
        return;
      }
      if (state.selNode != null || state.selEdge != null || state.selCat) {
        const prevIdx = state.selNode;
        const prevCat = state.selCat;
        state.selNode = null;
        state.selEdge = null;
        state.selCat = null;
        applyAltState();
        if (prevIdx != null && altSvg()) restoreGraphNodeFocus(prevIdx);
        else if (prevCat && altSvg()) {
          const el = altSvg().querySelector(`[data-gr-id="${CSS.escape(prevCat)}"]`);
          if (el) { setRoving(altSvg(), el); try { el.focus({ preventScroll: true }); } catch (e) { /* */ } }
        }
      }
      return;
    }
    if (state.preset === 'cover') {
      applyNetState();
      if (state.selStd != null || state.selGroup) syncCoverTrail();
      refreshTrail();
    } else {
      applyAltState();
    }
  });
  App.on('resize', () => {
    if (App.state.tab !== 'graph' || !lastCenterEl) return;
    if (state.preset !== 'cover') { rerenderGraph(false); return; }
    // 브라우저 리사이즈는 150ms 뒤 한 번 다시 계산하고 트랜지션 없이 변경한다(3.1)
    clearTimeout(net.resizeT);
    net.resizeT = setTimeout(() => { if (App.state.tab === 'graph') rerenderGraph(false); }, 150);
  });

  ui.registerLegend('graph', 'grLegendTitle', () => `<div class="gr-legend is-pop">${state.preset === 'cover' ? legendItemsHTML(ensureGraph(), false, !!(net.lay && net.lay.sc && net.lay.sc.nPeer > 3)) : altLegendHTML(ensureGraph())}</div>`);

  function path() {
    const base = [App.TAB_NAME.graph];
    if (trail.length > 1) base.push(trail[trail.length - 1].label);
    else if (state.preset === 'news' && state.selCat) base.push(App.label(state.selCat.slice(4)));
    return base;
  }

  function copySummary() {
    const g = ensureGraph();
    if (state.preset === 'cover') {
      App.copyRows(t('grCopyNetCols').split(','), netCopyRows(g, App.ctx()), { title: t('grCopyNetTitle') });
      return;
    }
    altCopy(g);
  }


  App.registerTab({
    id: 'graph',
    layout: 'three',
    renderZones,
    pick,
    defaultEv,
    renderDefaultRight,
    focus,
    path,
    copySummary,
    canStepBack,
    stepBack,
    syncUndoOnNavBack,
    noSelLink: true,
  });
})();
