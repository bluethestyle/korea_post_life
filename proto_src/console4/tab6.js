/* 탭 6 관계 그래프(tab6.js):
   - proto_src/graph/graph.json(#graph-data)을 유휴 시간이나 처음 진입할 때 읽고, 수치는 summary, 엣지 속성, 집합 크기에서만 읽는다.
   - 보기 방식 셋: 담보별 연결(3D 곡면 궤도 및 교집합 성좌), 종형 구성(방사형 계층 곡선 번들), 시장 동향(오비탈 아크 및 중력장 스파인 곡선 번들).
*/
(function () {
  const { ui, txt, t } = App;
  const { esc, fmt } = ui;

  // 노드와 엣지 종류는 번호가 아니라 graph.json 의 자료 이름으로 찾는다
  let NK = {};
  let EK = {};

  let G = null;
  let lastLeftEl = null;
  let lastCenterEl = null;
  let lastScopeSig = '';

  const state = {
    preset: 'cover',     // 'cover' | 'variant' | 'news'
    varIdx: null,        // 종형 구성 보기의 종형 노드 번호
    vf: { renew: null, main: false, dom: null, rev: false },
    nf: 'week',          // 'week' | 'allweek' | 'all'
    selNode: null,       // node index (L1 종형, L3 특약/급부, 종형 구성/시장 동향 노드)
    selEdge: null,       // edge key ('e:12')
    selCat: null,        // 시장 동향에서 선택한 동향 분류 키('MKC:' + cat)
    focusNode: null,     // roving tabindex node index
    selStd: null,        // 담보별 연결에서 선택한 L2 표준담보 노드 번호
    selGroup: null,      // 호환용 보유 그룹 키
    expSlot: null,
    expSec: null,        // 다기관 L3 업권 허브 펼침 키('life' | 'nonlife' | null)
    filter: null,        // 'f:<비교결과>' | 'cls:<보유구분>' | 'dom:<보장대분류>'
    query: '',
    mobGapOnly: false,   // 세로 모바일에서 격차 핵심 담보만 강조
    mobExpand: false,    // 세로 모바일에서 그래프 캔버스 확장 보기
  };

  let undoStack = [];
  let trail = [];

  // 3D 카메라, 성좌 배치 방식 및 광섬유 번들 상태
  const CAM_PRESETS = {
    iso: { yaw: -0.36, pitch: 0.24 },
    front: { yaw: 0, pitch: 0 },
    side: { yaw: -1.42, pitch: 0.08 },
  };
  const cam = {
    yaw: CAM_PRESETS.iso.yaw,
    pitch: CAM_PRESETS.iso.pitch,
    zoom: 1,
    panX: 0,
    panY: 0,
    targetYaw: CAM_PRESETS.iso.yaw,
    targetPitch: CAM_PRESETS.iso.pitch,
    targetZoom: 1,
    targetPanX: 0,
    targetPanY: 0,
    mode: 'iso',          // 'iso' | 'front' | 'side' | 'free'
    layoutPref: 'auto',   // 'auto' | 'venn' | 'constellation' | 'spectrum'
    bundleMode: 'bundle', // 'bundle' | 'curve'
    beta: 0.82,
    targetBeta: 0.82,
  };

  function ensureGraph() {
    if (G) return G;
    const scriptEl = document.getElementById('graph-data');
    let raw = { snapshot_at: '', kinds: [], ekinds: [], nodes: [], edges: [], keys: [] };
    if (scriptEl && scriptEl.textContent.trim()) {
      try { raw = JSON.parse(scriptEl.textContent); } catch (e) { console.error(e); }
    }
    App.addLabels(raw['표시명']);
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
    const heldBy = new Map();
    const heldOf = new Map();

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

  setTimeout(() => {
    const warm = () => {
      if (!G && document.getElementById('graph-data')) {
        try { ensureGraph(); } catch (e) { /* */ }
      }
    };
    if (typeof requestIdleCallback === 'function') requestIdleCallback(warm, { timeout: 1500 });
    else setTimeout(warm, 120);
  }, 320);

  function orgLabel(code) {
    if (!code) return '';
    const nm = G && G.orgNames && G.orgNames[code];
    if (nm && nm !== code) return nm;
    return txt.orgShort(code) || code;
  }

  // ---------- 담보별 연결 자료 계층 및 연속 계산 상수 묶음 ----------
  const LAYOUT_CFG = {
    vennComboPeerMax: 3,
    l1Ours: { xLo: -236, xHi: -222, yPair: 36, yHi: -12, zLo: -334, zHi: -274, fxHi: -212, fzHi: -326, sideLo: -24, sideHi: -28 },
    l1Peer: { zSingle: 138, zLo: -212, zHi: 184, zExtraLo: 84, zExtraHi: 216, fzLo: -256, fzHi: 228, fzExtraLo: 84, fzExtraHi: 204, archAmp: 18, stagAmp: 26, stagExtra: -8, lifeH3D: 278, lifeH3DSingle: 280, nonlifeH3D: 214, lifeH2D: 286, nonlifeH2D: 260, nonlifeH2DSingle: 224, sideSpan: 68, sideExtra: 58, sideStag: 22 },
    l1Radius: { oursMob: 8.8, oursDesk: 11.6, peerMobBase: 7.5, peerMobSlope: 0.13, peerMobMin: 5.8, peerMobMax: 7.2, peerDeskBase: 10.7, peerDeskSlope: 0.24, peerDeskMin: 7.2, peerDeskMax: 9.8 },
    fountain: { stageSpan: 17, domSpan: 9.2, pinDrop: 26, prismFloor: 250 },
    growth: { constBase: 85, constSpan: 90, specBase: 80, specSpan: 95, extraRef: 155, extraCap: 1.15 },
    hub: { baseHalfY: 170, extraPerDom: 12, maxHalfY: 282, baseZ: 336, zOutGap: 58 },
    label: { maxL1Gap: 23.6, nearMargin: 0.62, l1H1: 19, l1H2: 35, denseCrown: 5, crownGap: 10, crownEdge: 18, crownR: 7.2, freeSlack: 12, crownPull: 26, hudReserveShort: 30, hudReserveTall: 10 },
  };
  const usePrevalenceBins = nPeer => nPeer > LAYOUT_CFG.vennComboPeerMax;
  const REL_TARGET_IS_WIDE = true;
  const CAUSE_REL = '관계 담보로 덮음';
  const FILTERS = [
    { id: 'win', cause: '나음', grp: 'cmp' },
    { id: 'lose', cause: '못함', grp: 'cmp' },
    { id: 'diff', cause: '단정 주의', grp: 'cmp' },
    { id: 'rel', cause: CAUSE_REL, grp: 'st' },
    { id: 'wait', cause: '검토 대기', grp: 'st' },
  ];

  function domOrder(g) {
    if (g.domOrder) return g.domOrder;
    const out = [];
    g.N.forEach(n => { if (n.k === NK['보장 대분류'] && !out.includes(n.l)) out.push(n.l); });
    if (!out.length && App.D && Array.isArray(App.D.groups)) {
      App.D.groups.forEach(d => { if (d && !out.includes(d)) out.push(d); });
    }
    g.domOrder = out;
    return out;
  }

  function domOf(g, si) {
    const dm = g.stdDom.get(si);
    if (dm && g.N[dm.dom]) return g.N[dm.dom].l;
    return String((g.N[si] && g.N[si].p['보장대분류']) || '');
  }

  function domIdxOf(g, domName) {
    const doms = domOrder(g);
    const i = doms.indexOf(domName);
    return i >= 0 ? i : Math.max(0, doms.length - 1);
  }

  function btypeOrder(g) {
    if (App.D && Array.isArray(App.D.types) && App.D.types.length) return App.D.types;
    if (g && g.btypeOrder) return g.btypeOrder;
    const out = [];
    if (g) {
      g.N.forEach(n => {
        if (n.k === NK['표준담보']) {
          const bt = String((n.p && n.p['급부유형']) || '').trim();
          if (bt && !out.includes(bt)) out.push(bt);
        }
      });
      g.btypeOrder = out;
    }
    return out;
  }

  function btypeOf(g, si) {
    return String((g.N[si] && g.N[si].p && g.N[si].p['급부유형']) || '').trim();
  }

  function btypeColOf(g, si) {
    const types = btypeOrder(g);
    const raw = btypeOf(g, si);
    const idx = types.indexOf(raw);
    return idx >= 0 ? idx : Math.max(0, types.length - 1);
  }

  function domSwatchMarkKind(idx) {
    if (idx < 5) return '';
    if (idx <= 6) return 'h';
    if (idx <= 8) return 'v';
    if (idx <= 10) return 'x';
    if (idx <= 12) return 'd';
    return 'm';
  }

  function domSwatchInnerSVG(idx, r, cx = 0, cy = 0) {
    const mk = domSwatchMarkKind(idx);
    if (!mk) return '';
    const slot = Math.min(13, idx);
    const fg = `var(--gr-dom-fg-${slot})`;
    if (mk === 'h') return `<line class="gr-dom-mk" x1="${f1(cx - r * 0.56)}" y1="${f1(cy)}" x2="${f1(cx + r * 0.56)}" y2="${f1(cy)}" style="stroke:${fg}"/>`;
    if (mk === 'v') return `<line class="gr-dom-mk" x1="${f1(cx)}" y1="${f1(cy - r * 0.56)}" x2="${f1(cx)}" y2="${f1(cy + r * 0.56)}" style="stroke:${fg}"/>`;
    if (mk === 'x') return `<path class="gr-dom-mk" d="M${f1(cx - r * 0.50)},${f1(cy)}H${f1(cx + r * 0.50)}M${f1(cx)},${f1(cy - r * 0.50)}V${f1(cy + r * 0.50)}" style="stroke:${fg}"/>`;
    if (mk === 'd') return `<line class="gr-dom-mk" x1="${f1(cx - r * 0.46)}" y1="${f1(cy + r * 0.46)}" x2="${f1(cx + r * 0.46)}" y2="${f1(cy - r * 0.46)}" style="stroke:${fg}"/>`;
    return `<polygon class="gr-dom-mk-fill" points="${f1(cx)},${f1(cy - r * 0.48)} ${f1(cx + r * 0.48)},${f1(cy)} ${f1(cx)},${f1(cy + r * 0.48)} ${f1(cx - r * 0.48)},${f1(cy)}" style="fill:${fg}"/>`;
  }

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

  function binOf(ours, k, n) {
    const h = Math.ceil(n / 2);
    if (ours) return k === 0 ? 'only' : k === n ? 'all' : k >= h ? 'many' : 'few';
    return k === n ? 'p-all' : k >= h ? 'p-many' : k >= 2 ? 'p-few' : 'p-one';
  }
  const BIN_ORDER = ['only', 'few', 'many', 'all', 'p-all', 'p-many', 'p-few', 'p-one'];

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
      const bin = usePrevalenceBins(nPeer) ? binOf(ours, kp, nPeer) : null;
      const key = bin ? 'bin:' + bin : slots.map(s => codes[s]).join(',');
      let bens = 0;
      const per = slots.map(s => {
        const e = g.heldBy.get(types[s]).get(si);
        const p = e ? e.p : {};
        bens += +(p['급부수'] || 0);
        return { slot: s, vi: types[s], code: codes[s], e };
      });
      const it = { si, slots, ours, kp, cls, key, bin, bens, per, dom: domOf(g, si), btype: btypeOf(g, si), col: btypeColOf(g, si) };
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

  function marksOf(g, c, sc, si) {
    const it = sc.info.get(si);
    if (!it) return [];
    const cov = coverOf(c, g.N[si].id);
    if (!cov) return [];
    const out = [];
    // 확정 급부를 가진 타사가 없어도 비교 결과가 검수 대기인 타사가 있으면 단독 보유로 표시하지 않고 검수 대기로 표시한다
    const unsure = it.cls === 'only' && cov.pv.some(x => x.v && x.v.cause === '검토 대기');
    if (it.cls === 'only') {
      if (cov.pv.some(x => x.v && x.v.cause === CAUSE_REL)) out.push('peer-rel');
      else if (!unsure) out.push('sole');
    } else if (it.cls === 'peer' && cov.oursRel) {
      if (cov.oursRel[0] === '넓은 담보') out.push('ours-wide');
      else if (cov.oursRel[0] === '부분 담보') out.push('ours-part');
    }
    if (unsure || it.per.some(x => x.e && ((+x.e.p['매핑검수대기급부수'] || 0) > 0 || (+x.e.p['추출검수대기급부수'] || 0) > 0))) out.push('wait');
    return out;
  }

  function filterHit(fid, cov, marks) {
    if (fid === 'wait' && marks.includes('wait')) return true;
    if (!cov) return false;
    if (fid === 'rel' && cov.oursRel) return true;
    const table = (App.cover && App.cover.rawMeta().table) || {};
    return cov.pv.some(({ v }) => {
      if (!v) return false;
      if (fid === 'win') return v.cause === '나음';
      if (fid === 'lose') return v.cause === '못함';
      if (fid === 'diff') return v.cause !== CAUSE_REL && !!(table[v.cause] && table[v.cause]['칩'] === 'diff');
      if (fid === 'wait') return v.cause === '검토 대기';
      if (fid === 'rel') return v.cause === CAUSE_REL;
      return false;
    });
  }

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
      expSec: state.expSec,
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
    state.expSec = o.expSec ?? null;
    state.filter = o.filter ?? null;
  }

  function pushUndo() {
    const s = cloneStateSnap();
    if (undoStack.length && undoStack[undoStack.length - 1] === s) return;
    undoStack.push(s);
    if (undoStack.length > 40) undoStack.shift();
    syncLeftActive();
  }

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

  function syncCoverTrail() {
    let i = trail.length - 1;
    while (i > 0 && !(trail[i].label === t('grPresetCover') && !trail[i].sel)) i--;
    trail = trail.slice(0, i + 1);
    if (!trail.length) trail.push({ label: t('grPresetCover'), snap: cloneStateSnap(), sel: false });
    const g = ensureGraph();
    if (state.selNode != null && state.selStd != null && g.N[state.selNode]) {
      trail.push({ label: g.N[state.selStd].l, snap: JSON.stringify(Object.assign(JSON.parse(cloneStateSnap()), { selNode: null })), sel: true });
      trail.push({ label: g.N[state.selNode].l, snap: cloneStateSnap(), sel: true });
    } else if (state.selStd != null && g.N[state.selStd]) {
      recordTrail(g.N[state.selStd].l, true);
    } else if (state.selNode != null && g.N[state.selNode]) {
      const nm = g.N[state.selNode].k === NK['종형'] ? fullVarName(g, state.selNode) : g.N[state.selNode].l;
      recordTrail(nm, true);
    } else if (state.selGroup) {
      const sc = sceneOf(g, App.ctx());
      if (sc.groupMap.has(state.selGroup)) recordTrail(groupLines(sc, sc.groupMap.get(state.selGroup))[0], true);
    }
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
    state.expSec = null;
    if (presetName === 'variant') {
      const vi = varIdx ?? g.byId.get(c.baseId) ?? (g.N.find(n => n.k === NK['종형'] && n.o === 'EPOST') || {}).i;
      if (state.varIdx !== vi) state.vf = { renew: null, main: false, dom: null, rev: false };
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
    state.preset = 'cover';
    recordTrail(t('grPresetCover'));
  }

  // ---------- 텍스트 측정 도구 ----------
  const NET_FS = 13;
  let measureCtx = null;
  let measureFamily = '';
  function textW(s, weight, fs) {
    if (!measureCtx) {
      measureCtx = document.createElement('canvas').getContext('2d');
      measureFamily = getComputedStyle(document.body).fontFamily || 'sans-serif';
    }
    measureCtx.font = `${weight || 400} ${fs || NET_FS}px ${measureFamily}`;
    return measureCtx.measureText(String(s)).width;
  }
  let lineMetrics = null;
  function textAsc() { if (!lineMetrics) lineMetricsCalc(); return lineMetrics[0]; }
  function textLineH() { if (!lineMetrics) lineMetricsCalc(); return lineMetrics[0] + lineMetrics[1]; }
  function lineMetricsCalc() {
    textW('가');
    const m = measureCtx.measureText('가Ag');
    const asc = m.fontBoundingBoxAscent || NET_FS * 0.9, desc = m.fontBoundingBoxDescent || NET_FS * 0.3;
    lineMetrics = [asc, desc];
  }

  function fullVarName(g, vi) {
    const n = g.N[vi];
    return String((n.p && n.p['종형명']) || n.l || '');
  }
  const orgOf = code => (code === 'EPOST' ? t('grOurs') : orgLabel(code));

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
      else if (grp.cls === 'peer') line1 = t('grGrpPeerManyTpl', { orgs: slots.map(s => orgOf(sc.codes[s])).join(', ') });
      else line1 = t('grGrpManyTpl', { orgs: slots.map(s => orgOf(sc.codes[s])).join(', ') });
    }
    return [line1, line2];
  }

  const f1 = v => Math.round(v * 100) / 100;
  const MARK_KEY = { sole: 'grMkSole', 'peer-rel': 'grMkPeerRel', 'ours-wide': 'grMkOursWide', 'ours-part': 'grMkOursPart', wait: 'grMkWait' };
  const CLS_KEY = { only: 'grClsOnly', shared: 'grClsShared', peer: 'grClsPeer' };
  const stdNames = ids => ids.map(id => { const ni = ensureGraph().byId.get(id); return ni != null ? ensureGraph().N[ni].l : id; }).join(', ');

  function markLines(g, c, sc, jdMap, si) {
    const jd = jdMap.get(si), it = sc.info.get(si);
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
        const unsure = it.cls === 'only' ? jd.cov.pv.filter(x => x.v && x.v.cause === '검토 대기') : [];
        if (unsure.length) out.push(t('grWaitUnsureTpl', { orgs: unsure.map(x => orgOf((txt.vinfo(x.peer) || {})['기관코드'])).join(', ') }));
      } else out.push(t(MARK_KEY[m]));
    });
    return out;
  }

  function peerVerdictPhrase(org, v, vdText) {
    if (!v) return '';
    const baseVd = vdText || App.cover.chipText(v);
    if (v.kind === 'none') return t('grPeerVdNoneTpl', { org, miss: App.label('우체국에 없음') });
    if (v.kind === 'only') return t('grPeerVdOnlyTpl', { org });
    if (v.kind === 'same') return t('grPeerVdSameTpl', { orgJosa: txt.josa(org, '과') });
    return t('grPeerVdVsTpl', { org, vd: baseVd });
  }

  function verdictChips(jdMap, si) {
    const jd = jdMap.get(si);
    if (!jd || !jd.cov) return [];
    return jd.cov.pv.filter(x => x.v).map(x => {
      const org = orgOf((txt.vinfo(x.peer) || {})['기관코드']);
      return [x.v.kind, peerVerdictPhrase(org, x.v)];
    });
  }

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

  function domCountText(g, members) {
    const cnt = new Map();
    members.forEach(si => { const d = domOf(g, si); cnt.set(d, (cnt.get(d) || 0) + 1); });
    return domOrder(g).filter(d => cnt.get(d)).map(d => `${d} ${fmt(cnt.get(d))}`).join(', ');
  }

  function netRelEdges(g, sc, si) {
    const out = [];
    (g.stdRels.get(si) || []).forEach(rl => { if (sc.info.has(rl.other)) out.push({ e: g.E[rl.e], other: rl.other }); });
    return out;
  }

  function evidenceEdges(g, sc, jdAll, si) {
    const jd = jdAll.per.get(si);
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

  let recIdx = null;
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

  function varHasStd(g, vi, si) {
    return chainOf(g, vi, si).some(rc => rc.bens.some(b => !b.rec));
  }

  function filterSetOf(sc, jd) {
    const f = state.filter;
    if (!f) return null;
    const out = new Set();
    sc.stds.forEach(si => {
      const it = sc.info.get(si);
      if (f.startsWith('f:') && jd.per.get(si).hits.has(f.slice(2))) out.add(si);
      else if (f.startsWith('cls:') && it.cls === f.slice(4)) out.add(si);
      else if (f.startsWith('dom:') && it.dom === f.slice(4)) out.add(si);
    });
    return out;
  }

  function domSorted(g, sis) {
    const doms = domOrder(g);
    return sis.slice().sort((a, b) => {
      const da = doms.indexOf(domOf(g, a)), db = doms.indexOf(domOf(g, b));
      return (da < 0 ? 99 : da) - (db < 0 ? 99 : db) || a - b;
    });
  }

  const isPortraitGraph = () => (App.isSheetMode ? App.isSheetMode() : (innerWidth < 1000 || innerHeight > innerWidth));
  let mobToolsOpen = false;

  // ---------- 왼쪽 영역 및 범례 ----------
  function renderLeftZone(leftEl) {
    if (!leftEl) return;
    const g = ensureGraph();
    const c = App.ctx();
    const presets = [
      { id: 'cover', nm: t('grPresetCover'), sub: t('grPresetCoverSub') },
      { id: 'variant', nm: t('grPresetVariant'), sub: t('grPresetVariantSub') },
      { id: 'news', nm: t('grPresetNews'), sub: t('grPresetNewsSub') },
    ];
    const presetRow = `<div>
        <span class="gr-sec-k">${esc(t('grLeftHead'))}</span>
        <div class="gr-presets" role="listbox" aria-label="${esc(t('grPresetsAria'))}">
          ${presets.map(p => `<button type="button" class="gr-preset${state.preset === p.id ? ' is-on' : ''}" role="option" aria-selected="${state.preset === p.id}" data-gr-preset="${p.id}" data-aim="rect" data-tip-title="${esc(p.nm)}" data-tip-sub="${esc(p.sub)}">
            <span class="gp-t">${esc(p.nm)}</span>
            <span class="gp-s">${esc(p.sub)}</span>
          </button>`).join('')}
        </div>
      </div>`;
    const toolsRow = `<div class="gr-tools">
        <div class="gr-search-box">
          <label class="gr-sec-k" for="gr-search">${esc(t('grSearchLabel'))}</label>
          <input id="gr-search" class="gr-search-in" type="search" autocomplete="off" placeholder="${esc(t('grSearchPh'))}" value="${esc(state.query)}">
          <div id="gr-sugg" class="gr-sugg" hidden></div>
        </div>
        <div class="gr-ctrl-row" role="group" aria-label="${esc(t('grNavAria'))}">
          <button type="button" class="btn sm ghost" id="gr-btn-undo" data-gr-act="undo"${undoStack.length ? '' : ' disabled'}>${esc(t('grUndoBtn'))}</button>
          <button type="button" class="btn sm ghost" id="gr-btn-reset" data-gr-act="reset">${esc(t('grResetBtn'))}</button>
        </div>
      </div>`;

    if (isPortraitGraph()) {
      const bodyHTML = state.preset === 'cover' ? netLeftHTML(g, c) : state.preset === 'variant' ? vtLeftFiltersHTML(g) : mkLeftHTML(g, c);
      leftEl.innerHTML = `<div class="gr-left-wrap is-portrait-left">
        ${presetRow}
        ${state.preset === 'variant' ? vtPickerHTML(g) : ''}
        <details class="gr-mob-fold" id="gr-mob-fold"${mobToolsOpen ? ' open' : ''}>
          <summary class="gr-mob-sum"><span>${esc(t('grMobToolsSum'))}</span><svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="M1.5 3.5L5 7l3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.5"/></svg></summary>
          <div class="gr-mob-fold-b">${toolsRow}${bodyHTML}</div>
        </details>
        <div class="gr-left-more" aria-hidden="true" hidden>${esc(t('grLeftMore'))}</div>
      </div>`;
      const foldEl = leftEl.querySelector('#gr-mob-fold');
      if (foldEl) foldEl.addEventListener('toggle', () => { mobToolsOpen = foldEl.open; });
      syncLeftMore();
      return;
    }

    leftEl.innerHTML = `<div class="gr-left-wrap">
      ${presetRow}
      ${toolsRow}
      ${state.preset === 'cover' ? netLeftHTML(g, c) : state.preset === 'variant' ? vtLeftHTML(g) : mkLeftHTML(g, c)}
      <div class="gr-left-more" aria-hidden="true" hidden>${esc(t('grLeftMore'))}</div>
    </div>`;
    syncLeftMore();
  }

  let legOpen = true;
  function legendBlockHTML(body) {
    return `<div class="gr-legend${legOpen ? '' : ' is-closed'}" id="gr-legend">
      <button type="button" class="gr-lg-tg" data-gr-legtg="1" aria-expanded="${legOpen}" aria-controls="gr-legend-body" title="${esc(t('grLgTgTip'))}"><span class="gr-lg-ic" aria-hidden="true">${App.legendIcon || ''}</span><span class="gr-sec-k">${esc(t('grLegendHead'))}</span><span class="gr-lg-tg-s">${esc(t(legOpen ? 'grLegendHide' : 'grLegendShow'))}</span><svg class="gr-lg-chev" width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="M1.5 3.5L5 7l3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.5"/></svg></button>
      <div class="gr-lg-body" id="gr-legend-body"${legOpen ? '' : ' hidden'}>${body}</div>
    </div>`;
  }

  function swatchSVG(inner) {
    return `<svg class="gr-sw" width="22" height="18" viewBox="0 0 22 18" aria-hidden="true">${inner}</svg>`;
  }

  function prismSwatchSVG(role) {
    if (role === 'gold') {
      return swatchSVG('<circle cx="11" cy="9" r="6.8" fill="var(--gold-soft)" stroke="var(--gold-line)" stroke-width="1.2"/><polygon points="11,4.4 15.6,9 11,13.6 6.4,9" fill="var(--gold)" stroke="var(--gold-line)" stroke-width="1"/>');
    }
    if (role === 'red') {
      return swatchSVG('<circle cx="11" cy="9" r="6.8" fill="var(--panel-t)" stroke="var(--red)" stroke-width="1.2" stroke-dasharray="2.5 2"/><polygon points="11,4.6 15.4,9 11,13.4 6.6,9" fill="var(--red)" stroke="#fff" stroke-width=".8"/>');
    }
    return swatchSVG('<circle cx="11" cy="9" r="6.8" fill="var(--panel-t)" stroke="var(--ink-0)" stroke-width="1.3"/><circle cx="11" cy="9" r="2.6" fill="var(--ink-0)"/>');
  }

  function legendDrawn(g, c) {
    if (state.preset === 'cover') {
      const sc = sceneOf(g, c);
      const jd = judgeOf(g, c, sc);
      const doms = domOrder(g);
      const dIdx = si => domIdxOf(g, sc.info.get(si).dom);
      const si = state.selStd != null && sc.info.has(state.selStd) ? state.selStd : null;
      const fset = filterSetOf(sc, jd);
      const marks = new Set();
      sc.stds.forEach(s => jd.per.get(s).marks.forEach(m => {
        if (m === 'wait' || si === s || (fset && fset.has(s))) marks.add(m);
      }));
      const edges = new Set([cam.bundleMode === 'bundle' ? 'bundle' : 'held']);
      sc.stds.forEach(s => {
        (g.stdRels.get(s) || []).forEach(rl => {
          if (sc.info.has(rl.other)) edges.add(g.E[rl.e].p['관계'] === '통합' ? 'rel-uni' : 'rel-inc');
        });
      });
      if (si != null || state.selNode != null || state.selGroup) {
        edges.add('sel');
      }
      const clsSet = new Set();
      sc.stds.forEach(s => clsSet.add(sc.info.get(s).cls));
      return {
        cls: clsSet,
        dom: new Set(sc.stds.map(dIdx)),
        marks,
        edges,
        fltOn: !!(fset && fset.size && si == null),
      };
    }
    if (state.preset === 'news') {
      const lay = alt.lay && alt.lay.kind === 'mk' ? alt.lay : null;
      const out = { cmp: false, other: false, pack: false, cat: false, passed: false, below: false, pub: false, catEdge: false };
      if (!lay) return Object.assign(out, { cmp: true, other: true, pack: true, cat: true, passed: true, below: true, pub: true, catEdge: true });
      lay.nodes.forEach(nd => {
        if (nd.kind === 'o') out[nd.cmp ? 'cmp' : 'other'] = true;
        else if (nd.kind === 'p') out.pack = true;
        else if (nd.kind === 'c') out.cat = true;
        else out[g.N[nd.ni].p['선별상태'] === 'below' ? 'below' : 'passed'] = true;
      });
      out.pub = lay.edges.length > 0;
      out.catEdge = lay.cedges.length > 0;
      return out;
    }
    const svg = lastCenterEl && lastCenterEl.querySelector('#gr-vt-svg');
    const has = sel => (svg ? !!svg.querySelector(sel) : true);
    return {
      rider: has('.gr-v-r'), ben: has('.gr-v-b'), mwait: has('.gr-v.is-mwait'), wait: has('.gr-v.is-wait'),
      newrev: has('.gr-v-newrev'), link: has('.gr-v-link'), more: has('.gr-vmore'),
      inc: has('.gr-ve-inc'), map: has('.gr-ve-map'), relInc: has('.gr-e-rel-inc'), relUni: has('.gr-e-rel-uni'), cons: has('.gr-ve-cons'),
    };
  }

  function resolveLayoutMode(sc) {
    const nP = sc ? sc.nPeer : 0;
    if (cam.layoutPref === 'spectrum') return 'spectrum';
    if (cam.layoutPref === 'constellation') return 'constellation';
    if (cam.layoutPref === 'venn') return 'venn';
    return usePrevalenceBins(nP) ? 'constellation' : 'venn';
  }

  function legendItemsHTML(g, clickable, _ring, drawn) {
    const doms = domOrder(g);
    const on = (set, k) => !drawn || (drawn[set] && drawn[set].has(k));
    const btn = (f, sw, label, wide) => (clickable
      ? `<button type="button" class="gr-lg-it is-filter${wide ? ' is-wide' : ''}${state.filter === f ? ' is-on' : ''}" data-gr-filter="${esc(f)}" aria-pressed="${state.filter === f}">${sw}<span>${esc(label)}</span></button>`
      : `<span class="gr-lg-it${wide ? ' is-wide' : ''}">${sw}<span>${esc(label)}</span></span>`);
    const row = (sw, label, wide) => `<span class="gr-lg-it is-ref${wide ? ' is-wide' : ''}">${sw}<span>${esc(label)}</span></span>`;

    const cls = [
      ['only', t('grClsOnly'), 'gold', false],
      ['shared', t('grClsShared'), 'slate', false],
      ['peer', t('grClsPeer'), 'red', true],
    ].filter(([k]) => on('cls', k)).map(([k, nm, role, wide]) => btn('cls:' + k, prismSwatchSVG(role), nm, wide)).join('');

    const showCorona = _ring || resolveLayoutMode(sceneOf(g, App.ctx())) !== 'venn';
    const nodes = [
      row(swatchSVG('<polygon points="11,2.2 16.8,5.6 16.8,12.4 11,15.8 5.2,12.4 5.2,5.6" fill="var(--panel-t)" stroke="var(--gold-line)" stroke-width="1.6"/><polygon points="11,5.6 14.4,9 11,12.4 7.6,9" fill="var(--red)"/>'), t('grLgL1Node'), true),
      row(swatchSVG('<polygon points="11,2.2 18.2,9 11,15.8 3.8,9" fill="var(--panel-t)" stroke="var(--ink-0)" stroke-width="1.4"/><circle cx="11" cy="9" r="2" fill="var(--ink-0)"/>'), t('grLgL3Node'), true),
      showCorona ? row(swatchSVG('<path d="M5.2,6.8 A6.4,6.4 0 0,1 16.8,6.8" fill="none" stroke="var(--ink-0)" stroke-width="1.8" stroke-linecap="round"/><path d="M5.2,11.2 A6.4,6.4 0 0,0 16.8,11.2" fill="none" stroke="var(--red)" stroke-width="1.8" stroke-linecap="round"/><circle cx="11" cy="9" r="2.2" fill="var(--ink-0)"/>'), t('grLgCorona'), true) : '',
    ].join('');

    const dom = doms.map((d, i) => [d, i]).filter(([, i]) => on('dom', i))
      .map(([d, i]) => {
        const slot = Math.min(13, i);
        return btn('dom:' + d, swatchSVG(`<circle class="gr-n-c" cx="11" cy="9" r="5.5" style="fill:var(--gr-dom-${slot})"/>${domSwatchInnerSVG(i, 5.5, 11, 9)}`), d, false);
      }).join('');

    const mk = [
      ['wait', swatchSVG('<circle cx="11" cy="9" r="6.4" fill="none" stroke="var(--ink-0)" stroke-width="1.5" stroke-dasharray="2.5 2"/>'), t('grMkWait')],
    ].filter(([m]) => on('marks', m)).map(([, sw, nm]) => row(sw, nm, false)).join('')
      + (!drawn || drawn.fltOn ? row(swatchSVG('<circle cx="11" cy="9" r="6.8" fill="var(--gold-soft)" stroke="var(--ink-0)" stroke-width="2.2"/>'), t('grLgFltOn'), false) : '');

    const edges = [
      ['bundle', '<path class="gr-e gr-e-bundle" d="M2,14 C9,14 9,4 20,4" stroke-width="2.2"/>', t('grLgBundle')],
      ['held', '<path class="gr-e gr-e-held" d="M2,13 C8,13 14,5 20,5"/>', t('grLgHeldOne')],
      ['rel-inc', '<path class="gr-e gr-e-rel gr-e-rel-inc" d="M2,13 Q11,3 20,13"/>', t('grLgRelInc')],
      ['rel-uni', '<path class="gr-e gr-e-rel gr-e-rel-uni" d="M2,13 Q11,3 20,13"/>', t('grLgRelUni')],
      ['sel', '<path class="gr-e gr-lg-sel" d="M2,13 C9,13 13,5 20,5"/>', t('grLgSelEdge')],
    ].filter(([k]) => on('edges', k)).map(([, sw, nm]) => row(swatchSVG(sw), nm, false)).join('');

    const sec = (cls2, head, items, badge) => (items
      ? `<div class="gr-lg-sec${cls2}"><span class="gr-lg-h">${esc(badge ? `${head} (${badge})` : head)}</span>${items}</div>`
      : '');
    const filterBadge = clickable ? t('grLgFilterBadge') : '';
    const filterZone = (cls || dom)
      ? `<div class="gr-lg-zone is-filters">${sec(' is-2col', t('grLgCls'), cls, filterBadge)}${sec(' is-2col', t('grPropDomain'), dom, filterBadge)}</div>`
      : '';
    const refZone = `<div class="gr-lg-zone is-refs">${sec(' is-1col', t('grPrismHead'), nodes)}${sec(' is-2col', t('grLgMark'), mk)}${sec(' is-2col', t('grLgEdgeHead'), edges)}</div>`;
    return filterZone + refZone;
  }

  function legendBodyHTML(g, c) {
    const drawn = legendDrawn(g, c);
    if (state.preset === 'cover') {
      const sc = sceneOf(g, c);
      return legendItemsHTML(g, true, usePrevalenceBins(sc.nPeer), drawn) + `<p class="gr-lg-foot">${esc(t('grLegendDrawnNote'))}</p>`;
    }
    return altLegendHTML(g, drawn) + `<p class="gr-lg-foot">${esc(t('grLegendDrawnNote'))}</p>`;
  }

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

  function syncLeftMore() {
    const zl = lastLeftEl;
    const more = zl && zl.querySelector('.gr-left-more');
    if (!more) return;
    const rest = zl.scrollHeight - zl.clientHeight - zl.scrollTop;
    more.hidden = !(!isPortraitGraph() && rest > 4);
  }

  function syncLegBtn() {
    document.querySelectorAll('[data-legend="graph"]').forEach(b => {
      if (App.state.tab === 'graph' && !isPortraitGraph()) {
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

  window.addEventListener('click', e => {
    if (App.state.tab !== 'graph' || isPortraitGraph()) return;
    const b = e.target.closest && e.target.closest('[data-legend="graph"]');
    if (!b) return;
    e.stopPropagation();
    e.preventDefault();
    setLegOpen(!legOpen, true);
  }, true);
  window.addEventListener('resize', () => { if (App.state.tab === 'graph') { syncLegBtn(); syncLeftMore(); } });

  let fullOn = false;
  let fullLeftOpen = false;
  let fullRightOpen = false;
  let lastFsExitAt = 0;

  function fullIconSVG(on) {
    if (on) {
      return '<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false"><path d="M6 2.5v3.5H2.5M10 2.5v3.5h3.5M6 13.5V10H2.5M10 13.5V10h3.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="square"/></svg>';
    }
    return '<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false"><path d="M2.5 6V2.5H6M13.5 6V2.5H10M2.5 10v3.5H6M13.5 10v3.5H10" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="square"/></svg>';
  }

  function fullBtnHTML() {
    if (isPortraitGraph()) return '';
    const lbl = t(fullOn ? 'grFullOff' : 'grFullOn');
    return `<button type="button" class="gr-full-btn${fullOn ? ' is-on' : ''}" data-gr-full aria-pressed="${fullOn}" aria-label="${esc(lbl)}" title="${esc(lbl)}">${fullIconSVG(fullOn)}</button>`;
  }

  function fullLeftBtnHTML() {
    if (!fullOn || isPortraitGraph()) return '';
    const lbl = t(fullLeftOpen ? 'grFullLeftClose' : 'grFullLeftOpen');
    return `<button type="button" class="gr-full-lbtn${fullLeftOpen ? ' is-on' : ''}" data-gr-full-left aria-expanded="${fullLeftOpen}" aria-controls="z-left" aria-label="${esc(lbl)}" title="${esc(lbl)}">${esc(lbl)}</button>`;
  }

  function syncFullBtnEl(btn) {
    if (!btn) return;
    const lbl = t(fullOn ? 'grFullOff' : 'grFullOn');
    btn.classList.toggle('is-on', fullOn);
    btn.setAttribute('aria-pressed', String(fullOn));
    btn.setAttribute('aria-label', lbl);
    btn.title = lbl;
    btn.innerHTML = fullIconSVG(fullOn);
  }

  function ensureFullRightCloseBtn() {
    const evTop = document.querySelector('#zr-in .ev-top');
    if (!evTop) return null;
    let btn = evTop.querySelector('[data-gr-full-right-close]');
    if (!btn) {
      btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'ev-x gr-full-rc';
      btn.setAttribute('data-gr-full-right-close', '');
      btn.innerHTML = '<span aria-hidden="true">&times;</span>';
      const evX = evTop.querySelector('#ev-x');
      if (evX && evX.nextSibling) evTop.insertBefore(btn, evX.nextSibling);
      else evTop.appendChild(btn);
    }
    const lbl = t('grFullRightClose');
    btn.setAttribute('aria-label', lbl);
    btn.title = lbl;
    btn.hidden = !fullOn;
    return btn;
  }

  function syncFullPanels() {
    const zl = document.getElementById('z-left');
    const zr = document.getElementById('z-right');
    if (zl) zl.classList.toggle('is-full-open', fullOn && fullLeftOpen);
    if (zr) zr.classList.toggle('is-full-open', fullOn && fullRightOpen);
    ensureFullRightCloseBtn();
    const lbtn = lastCenterEl && lastCenterEl.querySelector('[data-gr-full-left]');
    if (lbtn) {
      const lbl = t(fullLeftOpen ? 'grFullLeftClose' : 'grFullLeftOpen');
      lbtn.classList.toggle('is-on', fullLeftOpen);
      lbtn.setAttribute('aria-expanded', String(fullLeftOpen));
      lbtn.setAttribute('aria-label', lbl);
      lbtn.title = lbl;
      lbtn.textContent = lbl;
    }
  }

  function focusVisibleInFull(prefer) {
    const pick = prefer
      || (lastCenterEl && lastCenterEl.querySelector('button[data-gr-full]'))
      || (lastCenterEl && lastCenterEl.querySelector('#gr-tensor-canvas'))
      || (altSvg() && altSvg().querySelector('[data-gr-fk][tabindex="0"]'));
    if (pick && typeof pick.focus === 'function') {
      try { pick.focus({ preventScroll: true }); } catch (e) { /* */ }
    }
  }

  function enterFull(fromUserGesture) {
    if (fullOn || App.state.tab !== 'graph' || isPortraitGraph()) return false;
    fullOn = true;
    fullLeftOpen = false;
    fullRightOpen = false;
    document.documentElement.dataset.grFull = 'on';
    try { window.scrollTo(0, 0); } catch (e) { /* */ }
    refreshTrail();
    syncCamBar();
    syncFullPanels();
    if (fromUserGesture && document.fullscreenEnabled && document.documentElement && typeof document.documentElement.requestFullscreen === 'function' && !document.fullscreenElement) {
      try {
        const pr = document.documentElement.requestFullscreen();
        if (pr && typeof pr.catch === 'function') pr.catch(() => {});
      } catch (e) { /* */ }
    }
    const act = document.activeElement;
    const needFocus = !act || act === document.body || (act.closest && act.closest('#head,#top-head,#cond,#scope,#rtabs-wrap,#foot,#z-left,#z-right'));
    if (needFocus) focusVisibleInFull();
    requestAnimationFrame(() => {
      if (App.state.tab === 'graph' && fullOn) {
        rerenderGraph(false);
        const cur = document.activeElement;
        if (!cur || cur === document.body || !cur.isConnected || (cur.closest && cur.closest('#head,#top-head,#cond,#scope,#rtabs-wrap,#foot,#z-left:not(.is-full-open),#z-right:not(.is-full-open)'))) {
          focusVisibleInFull();
        }
      }
    });
    return true;
  }

  function exitFull(opts = {}) {
    if (!fullOn) return false;
    fullOn = false;
    fullLeftOpen = false;
    fullRightOpen = false;
    delete document.documentElement.dataset.grFull;
    if (opts.fromFsChange) lastFsExitAt = performance.now();
    syncFullPanels();
    if (!opts.skipRender && App.state.tab === 'graph') {
      refreshTrail();
      syncCamBar();
    }
    if (!opts.fromFsChange && document.fullscreenElement === document.documentElement && typeof document.exitFullscreen === 'function') {
      try {
        const pr = document.exitFullscreen();
        if (pr && typeof pr.catch === 'function') pr.catch(() => {});
      } catch (e) { /* */ }
    }
    if (!opts.skipRender && App.state.tab === 'graph') {
      if (opts.syncNow) {
        rerenderGraph(false);
        if (opts.restoreFocus) focusVisibleInFull();
      } else {
        requestAnimationFrame(() => {
          if (App.state.tab === 'graph' && !fullOn) {
            rerenderGraph(false);
            if (opts.restoreFocus) focusVisibleInFull();
          }
        });
      }
    }
    return true;
  }

  function toggleFull(fromUserGesture) {
    if (fullOn) return exitFull({ restoreFocus: true });
    return enterFull(fromUserGesture);
  }

  function toggleFullLeft() {
    if (!fullOn) return;
    const prevOpen = fullLeftOpen;
    fullLeftOpen = !fullLeftOpen;
    syncFullPanels();
    const lbtn = lastCenterEl && lastCenterEl.querySelector('[data-gr-full-left]');
    if (prevOpen) {
      const zl = document.getElementById('z-left');
      if (zl && zl.contains(document.activeElement) && lbtn) {
        try { lbtn.focus({ preventScroll: true }); } catch (e) { /* */ }
      }
    } else {
      syncLeftMore();
    }
  }

  function closeFullRight() {
    if (!fullOn || !fullRightOpen) return;
    const zr = document.getElementById('z-right');
    const hadFocus = !!(zr && zr.contains(document.activeElement));
    fullRightOpen = false;
    syncFullPanels();
    if (hadFocus) {
      const target = (state.preset === 'cover' && lastCenterEl && lastCenterEl.querySelector('#gr-tensor-canvas'))
        || (altSvg() && altSvg().querySelector('[data-gr-fk][tabindex="0"]'))
        || (lastCenterEl && lastCenterEl.querySelector('button[data-gr-full]'));
      focusVisibleInFull(target);
    }
  }

  document.addEventListener('fullscreenchange', () => {
    if (fullOn && !document.fullscreenElement) {
      exitFull({ fromFsChange: true, restoreFocus: true });
    }
  });
  window.addEventListener('beforeprint', () => {
    if (fullOn) exitFull({ skipRender: false, syncNow: true });
  });

  function trailNavHTML() {
    const trailHTML = trail.map((tr, idx) => {
      const isLast = idx === trail.length - 1;
      return `${idx > 0 ? '<span class="gr-tr-sep" aria-hidden="true">&gt;</span>' : ''}<button type="button" class="gr-tr-btn${isLast ? ' is-cur' : ''}" data-gr-trail="${idx}">${esc(tr.label)}</button>`;
    }).join('');
    const leftBtn = fullLeftBtnHTML();
    const rightBtn = state.preset !== 'cover' ? fullBtnHTML() : '';
    return `<nav class="gr-trail" aria-label="${esc(t('grTrailLabel'))}">${leftBtn}<span class="gr-trail-k">${esc(t('grTrailLabel'))}</span>${trailHTML}${rightBtn}</nav>`;
  }

  function camBarHTML() {
    const sc = sceneOf(ensureGraph(), App.ctx());
    const lm = resolveLayoutMode(sc);
    const cm = cam.mode;
    const bm = cam.bundleMode;
    const dm = tensor.dragMode || 'orbit';
    return `<div class="gr-cam-bar" id="gr-cam-bar" role="toolbar" aria-label="${esc(t('grCamBarAria'))}">
      <div class="gr-cam-pod" role="group" aria-label="${esc(t('grBarCatLay'))}">
        <span class="gr-cam-cat">${esc(t('grBarCatLay'))}</span>
        <div class="gr-cam-grp">
          <button type="button" class="gr-cam-btn${lm === 'venn' ? ' is-on' : ''}" data-gr-lay="venn" aria-pressed="${lm === 'venn'}">${esc(t('grLayVenn'))}</button>
          <button type="button" class="gr-cam-btn${lm === 'constellation' ? ' is-on' : ''}" data-gr-lay="constellation" aria-pressed="${lm === 'constellation'}">${esc(t('grLayConst'))}</button>
          <button type="button" class="gr-cam-btn${lm === 'spectrum' ? ' is-on' : ''}" data-gr-lay="spectrum" aria-pressed="${lm === 'spectrum'}">${esc(t('grLaySpec'))}</button>
        </div>
      </div>
      <div class="gr-cam-pod" role="group" aria-label="${esc(t('grBarCatCam'))}">
        <span class="gr-cam-cat">${esc(t('grBarCatCam'))}</span>
        <div class="gr-cam-grp">
          <button type="button" class="gr-cam-btn${cm === 'iso' ? ' is-on' : ''}" data-gr-cam="iso" aria-pressed="${cm === 'iso'}">${esc(t('grCamIso'))}</button>
          <button type="button" class="gr-cam-btn${cm === 'front' ? ' is-on' : ''}" data-gr-cam="front" aria-pressed="${cm === 'front'}">${esc(t('grCamFront'))}</button>
          <button type="button" class="gr-cam-btn${cm === 'side' ? ' is-on' : ''}" data-gr-cam="side" aria-pressed="${cm === 'side'}">${esc(t('grCamSide'))}</button>
          <button type="button" class="gr-cam-btn" data-gr-cam="reset">${esc(t('grCamReset'))}</button>
        </div>
      </div>
      <div class="gr-cam-pod" role="group" aria-label="${esc(t('grBarCatLine'))}">
        <span class="gr-cam-cat">${esc(t('grBarCatLine'))}</span>
        <div class="gr-cam-grp">
          <button type="button" class="gr-cam-btn${bm === 'bundle' ? ' is-on' : ''}" data-gr-bundle-mode="bundle" aria-pressed="${bm === 'bundle'}">${esc(t('grBundleOn'))}</button>
          <button type="button" class="gr-cam-btn${bm === 'curve' ? ' is-on' : ''}" data-gr-bundle-mode="curve" aria-pressed="${bm === 'curve'}">${esc(t('grBundleOff'))}</button>
        </div>
      </div>
      <div class="gr-cam-pod" role="group" aria-label="${esc(t('grBarCatDrag'))}">
        <span class="gr-cam-cat">${esc(t('grBarCatDrag'))}</span>
        <div class="gr-cam-grp">
          <button type="button" class="gr-cam-btn${dm === 'orbit' ? ' is-on' : ''}" data-gr-drag-mode="orbit" aria-pressed="${dm === 'orbit'}">${esc(t('grDragOrbit'))}</button>
          <button type="button" class="gr-cam-btn${dm === 'pan' ? ' is-on' : ''}" data-gr-drag-mode="pan" aria-pressed="${dm === 'pan'}">${esc(t('grDragPan'))}</button>
        </div>
      </div>
      <span class="gr-cam-hint">${esc(t('grCamHint'))}</span>
      ${fullBtnHTML()}
    </div>`;
  }

  function syncCamBar() {
    const bar = lastCenterEl && lastCenterEl.querySelector('#gr-cam-bar');
    if (!bar) return;
    const sc = sceneOf(ensureGraph(), App.ctx());
    if (!bar.querySelector('[data-gr-lay="venn"]')) {
      bar.outerHTML = camBarHTML();
      return;
    }
    const lm = resolveLayoutMode(sc);
    bar.querySelectorAll('[data-gr-lay]').forEach(btn => {
      const on = btn.dataset.grLay === lm;
      btn.classList.toggle('is-on', on);
      btn.setAttribute('aria-pressed', String(on));
    });
    bar.querySelectorAll('[data-gr-cam]').forEach(btn => {
      const m = btn.dataset.grCam;
      if (m === 'reset') return;
      const on = cam.mode === m;
      btn.classList.toggle('is-on', on);
      btn.setAttribute('aria-pressed', String(on));
    });
    bar.querySelectorAll('[data-gr-bundle-mode]').forEach(btn => {
      const on = cam.bundleMode === btn.dataset.grBundleMode;
      btn.classList.toggle('is-on', on);
      btn.setAttribute('aria-pressed', String(on));
    });
    const dm = tensor.dragMode || 'orbit';
    bar.querySelectorAll('[data-gr-drag-mode]').forEach(btn => {
      const on = dm === btn.dataset.grDragMode;
      btn.classList.toggle('is-on', on);
      btn.setAttribute('aria-pressed', String(on));
    });
    const fBtn = bar.querySelector('button[data-gr-full]');
    if (isPortraitGraph()) {
      if (fBtn) fBtn.remove();
    } else if (!fBtn) {
      bar.insertAdjacentHTML('beforeend', fullBtnHTML());
    } else {
      syncFullBtnEl(fBtn);
    }
  }

  function mobDensityBarHTML(preset) {
    if (!isPortraitGraph()) return '';
    const isCover = (preset || state.preset) === 'cover';
    const expOn = !!state.mobExpand;
    const gapOn = !!state.mobGapOnly;
    return `<div class="gr-mob-dbar" id="gr-mob-dbar">
      ${isCover ? `<div class="gr-mob-dseg" role="group">
        <button type="button" class="gr-mob-dbtn${!gapOn ? ' is-on' : ''}" data-gr-mob-gap="0" aria-pressed="${!gapOn}">${esc(t('grMobFocusAll'))}</button>
        <button type="button" class="gr-mob-dbtn${gapOn ? ' is-on' : ''}" data-gr-mob-gap="1" aria-pressed="${gapOn}">${esc(t('grMobFocusGap'))}</button>
      </div>` : `<span class="gr-mob-dhint">${esc(t('grAltTouchHint'))}</span>`}
      ${isCover ? `<span class="gr-mob-dhint">${esc(t('grTouchHint'))}</span>` : ''}
      <button type="button" class="gr-mob-dbtn gr-mob-exp${expOn ? ' is-on' : ''}" data-gr-mob-exp="1" aria-pressed="${expOn}">${esc(t(expOn ? 'grMobShrink' : 'grMobExpand'))}</button>
    </div>`;
  }

  function syncMobDensityBar() {
    if (!lastCenterEl) return;
    const cur = lastCenterEl.querySelector('#gr-mob-dbar');
    if (!isPortraitGraph()) {
      if (cur) cur.remove();
      return;
    }
    const html = mobDensityBarHTML(state.preset);
    if (cur) {
      cur.outerHTML = html;
    } else {
      const host = lastCenterEl.querySelector('#gr-net');
      if (host) host.insertAdjacentHTML('beforebegin', html);
    }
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
      syncLegend();
    }
  }

  // =========================================================================
  // 1. 주력 보기: 담보별 연결 (다중 스케일 3D 별자리 돔, 업권 스펙트럼, 교집합 성좌 엔진)
  // =========================================================================
  const FOV_DIST = 1680;

  const tensor = {
    canvas: null,
    ctx2d: null,
    proxy: null,
    W: 0,
    H: 0,
    dpr: 1,
    lay: null,
    prevPos: null,
    morphStart: 0,
    morphDur: 0,
    raf: 0,
    hover: null,      // { kind: 'std'|'grp'|'l1'|'l3Hub'|'secHub'|'l3Node'|'l3More'|'domHead'|'edge', ... }
    kbCursor: null,   // { kind, id }
    drag: null,
    suppressClick: false,
    pulseUntil: 0,
    themeCache: null,
    themeSig: '',
    lastDrawnLabels: [],
    lastDrawnHeaders: [],
    lastWaypoints: [],
    lastRelArcs: [],
    ambientRelArcs: [],
    lastScale: 1,
    lastProjMeta: null,
    dragMode: 'orbit',
    focusZone: null,
    autoSpin: false,
    autoSpinDir: 1,
    lastSpinAt: 0,
    ms: 0,
    resizeT: 0,
    retry: 0,
  };

  function cancelTensorRaf() {
    if (tensor.raf) {
      cancelAnimationFrame(tensor.raf);
      tensor.raf = 0;
    }
  }

  function fnvHash(str) {
    let h = 2166136261 >>> 0;
    const s = String(str);
    for (let i = 0; i < s.length; i++) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 16777619) >>> 0;
    }
    return h >>> 0;
  }

  function readThemeTokens() {
    const root = document.documentElement;
    const dark = root.dataset.theme === 'dark';
    const sig = (dark ? 'dark|' : 'light|') + (root.dataset.motion || 'on');
    if (tensor.themeCache && tensor.themeSig === sig) return tensor.themeCache;
    const cs = getComputedStyle(root);
    const val = (k, fb) => (cs.getPropertyValue(k) || '').trim() || fb;
    tensor.themeSig = sig;
    tensor.themeCache = {
      dark,
      fog0: val('--fog-0', dark ? '#0B1016' : '#B7BFC8'),
      fog1: val('--fog-1', dark ? '#18212B' : '#DBE0E5'),
      panelT: val('--panel-t', dark ? 'rgba(20,27,35,0.96)' : 'rgba(234,238,242,0.95)'),
      panelHi: val('--panel-hi', dark ? 'rgba(28,37,46,0.92)' : 'rgba(237,240,243,0.90)'),
      ink0: val('--ink-0', dark ? '#E8EAEB' : '#151D24'),
      ink1: val('--ink-1', dark ? '#C3C8CD' : '#2A3138'),
      ink2: val('--ink-2', dark ? '#9AA2AA' : '#3E4751'),
      line: val('--line', dark ? 'rgba(255,255,255,0.11)' : 'rgba(21,29,36,0.12)'),
      line2: val('--line-2', dark ? 'rgba(255,255,255,0.22)' : 'rgba(21,29,36,0.22)'),
      gold: val('--gold', dark ? '#CDC081' : '#CDBE7E'),
      goldLine: val('--gold-line', dark ? '#9D905A' : '#8A7D45'),
      goldSoft: dark ? 'rgba(205,192,129,0.16)' : 'rgba(205,190,126,0.22)',
      red: val('--red', dark ? '#CC2222' : '#A30D0D'),
      redHi: val('--red-hi', dark ? '#E03B3B' : '#B01212'),
      redText: dark ? '#FF7474' : val('--red', '#A30D0D'),
      redDeep: val('--red-deep', dark ? '#A31616' : '#860000'),
      redSoft: dark ? 'rgba(204,34,34,0.14)' : 'rgba(163,13,13,0.085)',
      worse: val('--worse', dark ? '#38434E' : '#1E242B'),
      slate: val('--neutral-pil', dark ? '#6F7C89' : '#4A535D'),
      slateSolid: val('--slate-solid', dark ? '#424C56' : '#424A52'),
      lifeArc: dark ? '#58B4FF' : '#1B5E9E',
      nonlifeArc: dark ? '#F0944D' : '#B85A14',
      constLine: dark ? 'rgba(195,222,250,0.44)' : 'rgba(32,52,74,0.34)',
      constGold: dark ? 'rgba(225,206,134,0.62)' : 'rgba(138,125,69,0.56)',
      sectorRay: dark ? 'rgba(185,212,240,0.13)' : 'rgba(21,29,36,0.10)',
      fontKo: val('--f-ko', 'sans-serif'),
      fontBody: val('--f-body', 'sans-serif'),
      fontNum: val('--f-num', 'sans-serif'),
      specRim: dark ? 'rgba(195,220,245,0.24)' : 'rgba(255,255,255,0.78)',
      specSilk: dark ? 'rgba(255,255,255,0.42)' : 'rgba(255,255,255,0.82)',
      silkUnder: dark ? 'rgba(8,13,19,0.56)' : 'rgba(255,255,255,0.52)',
      haloStroke: dark ? 'rgba(14,20,27,0.94)' : 'rgba(224,229,234,0.95)',
      glassReadout: dark ? 'rgba(18,26,36,0.90)' : 'rgba(246,248,250,0.88)',
      grpChipFill: dark ? 'rgba(16,23,31,0.78)' : 'rgba(240,244,248,0.80)',
      sharedDish: dark ? 'rgba(160,190,220,0.065)' : 'rgba(255,255,255,0.32)',
      domeGlow: dark ? 'rgba(180,210,240,0.055)' : 'rgba(255,255,255,0.26)',
    };
    return tensor.themeCache;
  }

  let themeObsBound = false;
  function ensureThemeObserver() {
    if (themeObsBound || typeof MutationObserver === 'undefined') return;
    themeObsBound = true;
    const obs = new MutationObserver(() => {
      tensor.themeCache = null;
      tensor.themeSig = '';
      if (App.state && App.state.tab === 'graph' && state.preset === 'cover' && tensor.canvas && tensor.lay) {
        drawTensorFrame(performance.now());
      }
    });
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'data-motion'] });
  }

  function moveDur() {
    const v = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--dur-graph-move')) || 480;
    return Math.round(v * (App.motionScale ? App.motionScale() : 1));
  }

  // 중앙 담보 계층의 다단 초콜릿 분수 캐스케이드 곡면(정점 스파우트에서 하단 수조까지 4단 벨 곡률로 하강)
  const FOUNTAIN_RINGS = [
    { tier: 0, xRim: -168, rz: 242, ry: 212 },
    { tier: 1, xRim: -38, rz: 194, ry: 170 },
    { tier: 2, xRim: 86, rz: 144, ry: 126 },
    { tier: 3, xRim: 214, rz: 88, ry: 78 },
  ];
  function domeSurfX(y, z) {
    const nz = (z + 16) / 256;
    const ny = y / 228;
    const r2 = Math.min(1.32, nz * nz + ny * ny);
    return -156 + 368 * Math.pow(Math.max(0, 1 - r2 * 0.78), 1.15);
  }

  function evalFrontness(yaw, pitch) {
    return Math.pow(Math.max(0, 1 - Math.hypot(yaw / 0.28, pitch / 0.24)), 2);
  }

  // 시점 각도 연속형 입체 두께 리그(평면 0 -> 등각 및 초점 시점 0.09 -> 사선/측면 1.00으로 네 단 깊이 확장 및 계층 간격 확보)
  function evalDepthRig(yaw, pitch) {
    const frontness = evalFrontness(yaw, pitch);
    const uSide = Math.max(0, Math.min(1, (Math.abs(yaw) - 0.95) / 0.42));
    const sideBloom = uSide * uSide * (3 - 2 * uSide);
    const l2Mul = (1 - frontness) * (0.09 + 0.91 * sideBloom);
    const l1Shift = -186 * sideBloom * (1 - frontness);
    const l3Shift = 126 * sideBloom * (1 - frontness);
    return { frontness, sideBloom, l2Mul, l1Shift, l3Shift };
  }

  function l1WorldAt(nd, rigOrFrontness) {
    const isObj = !!(rigOrFrontness && typeof rigOrFrontness === 'object');
    const frontness = isObj ? rigOrFrontness.frontness : (rigOrFrontness || 0);
    const l1Shift = isObj ? rigOrFrontness.l1Shift : 0;
    const sideBloom = isObj ? (rigOrFrontness.sideBloom || 0) : 0;
    const bx = nd.x3 + l1Shift + (nd.sideDx || 0) * sideBloom * (1 - frontness);
    const [mx, my, mz] = (isObj && rigOrFrontness.l1Shifts && rigOrFrontness.l1Shifts.get(nd.slot)) || [0, 0, 0];
    if (!frontness || frontness <= 0.0005 || nd.fx3 == null) return [bx + mx, nd.y3 + my, nd.z3 + mz];
    return [
      lerp(bx, nd.fx3, frontness) + mx,
      lerp(nd.y3, nd.fy3, frontness) + my,
      lerp(nd.z3, nd.fz3, frontness) + mz,
    ];
  }

  // 회사 궤도(북측, 남측) 하나에 회사가 많으면 아이콘 간격을 이름표 폭에 맞춰 화면 가로 방향으로 넓히고,
  // 담보 영역과 조작 바가 이름표를 가리지 않게 궤도 전체를 위아래로 옮긴다. 이름표를 위아래로 번갈아 배치하므로
  // 하나 건너 이웃한 두 이름표가 겹치지 않는 간격이면 된다. 회사가 적은 궤도는 바꾸지 않는다
  const crownSideOf = nd => (nd.y3 < 0 ? 'n' : 's');
  const isDenseCrown = (lay, nd) => nd.slot > 0 && ((lay.crownCnt || {})[crownSideOf(nd)] || 0) >= LAYOUT_CFG.label.denseCrown - (lay.l1.length > 8 ? 1 : 0);
  function crownShiftOf(lay, W, H, at, hubLeft, stdPts, hud, view) {
    const LB = LAYOUT_CFG.label, out = new Map(), slack = {};
    ['n', 's'].forEach(side => {
      const arr = lay.l1.filter(n => isDenseCrown(lay, n) && crownSideOf(n) === side).sort((a, b) => a.z3 - b.z3);
      if (!arr.length) return;
      const ws = arr.map(n => textW(n.org, 600) + 8);
      let gap = 0;
      ws.forEach((w, i) => { if (i + 2 < ws.length) gap = Math.max(gap, ((w + ws[i + 2]) * 0.5 + LB.crownGap) * 0.5); });
      const pts = arr.map(at);
      const lo = LB.crownEdge, hiW = W - LB.crownEdge;
      // 궤도 오른쪽 끝이 L3 허브와 겹치지 않게 한다. 그러면 간격이 너무 좁아지는 폭에서는 화면 오른쪽 끝까지 쓴다
      const hi = hubLeft - lo >= gap * (arr.length - 1) * 0.8 ? Math.min(hiW, hubLeft) : hiW;
      const [xs] = pavaSpread(pts.map(q => q[0]), lo, hi, gap);
      const sg = side === 'n' ? -1 : 1, reach = LB.crownR + LB.l1H1 + 2;
      // 원근 투영으로 기울어진 궤도를 바깥쪽 끝 높이에 맞춰 수평으로 배치한다(담보 영역과 L3 허브에서 멀어지는 방향)
      const e = arr.length - 1 - ((arr.length - 1) % 2), slope = (pts[e][1] - pts[0][1]) / Math.max(1, xs[e] - xs[0]);
      const lineY = xs.map(x => pts[0][1] + slope * (x - xs[0]));
      const outerY = sg < 0 ? Math.min(...lineY) : Math.max(...lineY);
      const lv = lineY.map(y => outerY - y);
      // 담보 영역 쪽에는 이름표 한 행, 생손보 비교 배치에서는 보장 대분류 머리 두 행의 높이까지 비운다
      const inner = reach + 5 + (lay.layoutMode === 'spectrum' ? 2 * (LB.l1H1 + 4) : 0);
      // 이름표와 조작 바는 확대해도 크기가 그대로라, 빈 공간은 확대와 이동을 적용한 화면 좌표로 계산한다
      let need = 0, room = Infinity;
      arr.forEach((n, i) => {
        const [x, y] = view([xs[i], pts[i][1] + lv[i]]), x0 = x - ws[i] * 0.5, x1 = x + ws[i] * 0.5;
        if (n.trackIdx === 0) {
          stdPts.forEach(q => { const [qx, qy] = view(q); if (qx > x0 - 5 && qx < x1 + 5) need = Math.max(need, sg * (qy - y) + inner); });
        } else {
          const lim = sg < 0 ? 4 : (hud && x1 > hud[0] && x0 < hud[2] ? hud[1] : H - 4);
          room = Math.min(room, sg * (lim - y) - reach);
        }
      });
      slack[side] = room - need;
      const dy = sg * Math.max(-LB.crownPull, Math.min(need, room)) / view.z;
      arr.forEach((n, i) => out.set(n.slot, [xs[i] - pts[i][0], lv[i] + dy]));
    });
    return { shifts: out, slack };
  }

  // 3계층 비평면 곡면 궤도 및 다중 스케일 성좌 월드 좌표 계산(완전 결정론)
  function buildTensorLayout(g, c) {
    const t0 = performance.now();
    const sc = sceneOf(g, c);
    const jd = judgeOf(g, c, sc);
    const doms = domOrder(g);
    const colNames = btypeOrder(g);
    const mDoms = Math.max(1, doms.length);
    const kTypes = Math.max(1, colNames.length);
    const midDom = (mDoms - 1) * 0.5;
    const midCol = (kTypes - 1) * 0.5;
    const layoutMode = resolveLayoutMode(sc);

    // 1. 상시 가시화용 표준담보 간 온톨로지 관계(포함과 통합) 및 연결 성좌 컴포넌트 산출
    const allRelEdges = [];
    const seenAllRel = new Set();
    const relAdj = new Map();
    sc.stds.forEach(si => {
      (g.stdRels.get(si) || []).forEach(rl => {
        if (!sc.info.has(rl.other) || seenAllRel.has(rl.e)) return;
        seenAllRel.add(rl.e);
        const edgeObj = g.E[rl.e];
        allRelEdges.push(edgeObj);
        if (!relAdj.has(edgeObj.s)) relAdj.set(edgeObj.s, []);
        if (!relAdj.has(edgeObj.t)) relAdj.set(edgeObj.t, []);
        relAdj.get(edgeObj.s).push(edgeObj.t);
        relAdj.get(edgeObj.t).push(edgeObj.s);
      });
    });
    const compOfSi = new Map();
    let compSeq = 0;
    sc.stds.slice().sort((a, b) => a - b).forEach(si => {
      if (compOfSi.has(si) || !relAdj.has(si)) return;
      const cid = compSeq++;
      const q = [si];
      compOfSi.set(si, cid);
      while (q.length) {
        const cur = q.shift();
        (relAdj.get(cur) || []).slice().sort((a, b) => a - b).forEach(nx => {
          if (!compOfSi.has(nx)) {
            compOfSi.set(nx, cid);
            q.push(nx);
          }
        });
      }
    });

    // 2. L1 기관 및 종형 이중 복선 자오선 궤도(회사 수 연속 계산식: 서측 당사 기준극 + 북측 생명보험 + 남측 손해보험)
    const l1 = [];
    const l1BySlot = new Map();
    const peerSlots = [];
    for (let s = 1; s < sc.types.length; s++) {
      const code = sc.codes[s];
      const sec = App.orgSector(code) === 'nonlife' ? 'nonlife' : 'life';
      peerSlots.push({ slot: s, vi: sc.types[s], code, sec });
    }
    const lifePeers = peerSlots.filter(p => p.sec === 'life');
    const nonlifePeers = peerSlots.filter(p => p.sec === 'nonlife');
    const orderedPeers = lifePeers.concat(nonlifePeers);
    const nP = orderedPeers.length;
    const nLifePeers = lifePeers.length;
    const nNonlifePeers = nonlifePeers.length;

    const addL1 = (slot, vi, code, sec, x3, y3, z3, fx3, fy3, fz3, trackIdx = 0, sideDx = 0) => {
      const heldMap = g.heldBy.get(vi);
      const heldCount = heldMap ? Array.from(heldMap.keys()).filter(si => sc.info.has(si)).length : 0;
      const nd = {
        slot,
        vi,
        id: g.N[vi].id,
        code,
        sec,
        org: orgOf(code),
        varName: fullVarName(g, vi),
        shortVar: clipShortVar(fullVarName(g, vi)),
        heldCount,
        trackIdx,
        sideDx,
        x3,
        y3,
        z3,
        fx3: fx3 != null ? fx3 : x3,
        fy3: fy3 != null ? fy3 : y3,
        fz3: fz3 != null ? fz3 : z3,
      };
      l1.push(nd);
      l1BySlot.set(slot, nd);
    };

    const uOurs = Math.max(0, Math.min(1, (nP - 2) / 2));
    const uPair = Math.max(0, Math.min(1, 2 - nP));
    if (sc.types.length > 0) {
      const oc = LAYOUT_CFG.l1Ours;
      addL1(
        0, sc.types[0], sc.codes[0], 'ours',
        lerp(oc.xLo, oc.xHi, uOurs),
        lerp(oc.yPair * uPair, oc.yHi, uOurs),
        lerp(oc.zLo, oc.zHi, uOurs),
        lerp(oc.xLo, oc.fxHi, uOurs),
        lerp(oc.yPair * uPair, 0, uOurs),
        lerp(oc.zLo, oc.fzHi, uOurs),
        0,
        lerp(oc.sideLo, oc.sideHi, uOurs),
      );
    }

    if (nP > 0) {
      let northList = lifePeers.slice();
      let southList = nonlifePeers.slice();
      if ((!northList.length || !southList.length) && orderedPeers.length > 1) {
        const half = Math.ceil(orderedPeers.length / 2);
        northList = orderedPeers.slice(0, half);
        southList = orderedPeers.slice(half);
      }
      const pc = LAYOUT_CFG.l1Peer;
      const uStdLift = Math.max(0, Math.min(1, (sc.stds.length - 185) / 140)) * 56;
      const placeCrownArc = (arr, signY) => {
        const k = arr.length;
        if (!k) return;
        const uSpread = Math.max(0, Math.min(1, (k - 1) / 2));
        const uWide = Math.max(0, Math.min(1, (k - 4) / 1.5));
        const uStag = Math.max(0, Math.min(1, (k - 2.5) / 1.5));
        const zLo = lerp(pc.zSingle, pc.zLo - pc.zExtraLo * uWide, uSpread);
        const zHi = lerp(pc.zSingle, pc.zHi + pc.zExtraHi * uWide, uSpread);
        const fzLo = lerp(pc.zSingle, pc.fzLo - pc.fzExtraLo * uWide, uSpread);
        const fzHi = lerp(pc.zSingle, pc.fzHi + pc.fzExtraHi * uWide, uSpread);
        arr.forEach((p, idx) => {
          const u = k > 1 ? idx / (k - 1) : 0.5;
          const z3 = lerp(zLo, zHi, u);
          const fz3 = lerp(fzLo, fzHi, u);
          const arch = Math.max(0, 1 - Math.pow((u - 0.5) * 1.45, 2)) * pc.archAmp * uSpread;
          const stagger = (idx % 2) * (pc.stagAmp + pc.stagExtra * uWide) * uStag;
          const liftWide = (signY < 0 ? 64 : 100) * uWide;
          const baseH3D = (signY < 0 ? lerp(pc.lifeH3DSingle, pc.lifeH3D, uSpread) : pc.nonlifeH3D) + liftWide + uStdLift;
          const baseH2D = (signY < 0 ? pc.lifeH2D : lerp(pc.nonlifeH2DSingle, pc.nonlifeH2D, uSpread)) + liftWide + uStdLift;
          const y3 = signY * (baseH3D + arch + stagger);
          const fy3 = signY * (baseH2D + arch * 1.15 + stagger * 1.12);
          const x3 = lerp(-218, -212 - 14 * (1 - u), uSpread) - (idx % 2) * 14 * uStag;
          const fx3 = lerp(-218, -208 - 12 * (1 - u), uSpread) - (idx % 2) * 12 * uStag;
          const sideDx = ((u - 0.5) * (pc.sideSpan + pc.sideExtra * uWide) + (idx % 2) * pc.sideStag * uStag) * uSpread;
          addL1(p.slot, p.vi, p.code, p.sec, x3, y3, z3, fx3, fy3, fz3, idx % 2, sideDx);
        });
      };
      placeCrownArc(northList, -1);
      placeCrownArc(southList, 1);
    }

    // 표준담보 4단 초콜릿 분수 캐스케이드 깊이 산출(당사 보유 위상과 시장 보급률 연속 계산)
    const syncNodePrism = (nd, dropOverride) => {
      const drop = dropOverride != null ? dropOverride : LAYOUT_CFG.fountain.pinDrop;
      nd.xBase = Math.max(nd.tierBase, nd.x3 - drop);
      nd.pinH = nd.x3 - nd.xBase;
      nd.prismH = Math.max(12, nd.x3 + LAYOUT_CFG.fountain.prismFloor);
    };
    const fountainMetaOf = (si, yHint = 0, zHint = -14) => {
      const it = sc.info.get(si);
      const j = jd.per.get(si);
      const pr = sc.nPeer > 0 ? it.kp / sc.nPeer : (it.ours ? 1 : 0);
      const prEff = sc.nPeer > 0 ? it.kp / Math.max(2.5, sc.nPeer) : 0;
      const domIdx = doms.indexOf(it.dom) >= 0 ? doms.indexOf(it.dom) : Math.max(0, mDoms - 1);
      const stageShift = (midCol > 0 ? (midCol - it.col) / midCol : 0) * LAYOUT_CFG.fountain.stageSpan;
      const domShift = (midDom > 0 ? (midDom - domIdx) / midDom : 0) * LAYOUT_CFG.fountain.domSpan;
      const harm = ((fnvHash(g.N[si].id + '|vx') % 100) / 100 - 0.5) * 42;
      const rNorm = Math.min(1.15, Math.hypot((yHint || 0) / 220, ((zHint || 0) + 14) / 242));
      const lipDroop = 18 * rNorm * rNorm;
      let tier = 1, tierMin = -86, tierMax = 12, tierBase = -98, rawX = -36;
      if (it.cls === 'only') {
        tier = 3; tierMin = 216; tierMax = 254; tierBase = 194;
        rawX = 238 + stageShift * 0.55 + domShift * 0.45 - lipDroop * 0.30 + harm * 0.40;
      } else if (j.hits.has('win')) {
        tier = 3; tierMin = 184; tierMax = 236; tierBase = 166;
        rawX = 208 + 16 * pr + stageShift * 0.65 + domShift * 0.50 - lipDroop * 0.38 + harm * 0.52;
      } else if (it.ours && pr >= 0.55 && !j.hits.has('lose')) {
        tier = 3; tierMin = 158; tierMax = 212; tierBase = 140;
        const uCore = (pr - 0.55) / 0.45;
        rawX = 174 + 28 * uCore + stageShift * 0.65 + domShift * 0.50 - lipDroop * 0.42 + harm * 0.62;
      } else if (it.ours) {
        tier = 2; tierMin = 62; tierMax = 134; tierBase = 46;
        const loseOff = j.hits.has('lose') ? -16 : 10;
        rawX = 92 + 30 * pr + loseOff + stageShift * 0.65 + domShift * 0.50 - lipDroop * 0.48 + harm * 0.72;
      } else if (prEff >= 0.50) {
        tier = 2; tierMin = 36; tierMax = 114; tierBase = 20;
        const uGapHi = Math.max(0, Math.min(1, (pr - 0.50) / 0.50));
        rawX = 56 + 48 * uGapHi + stageShift * 0.65 + domShift * 0.50 - lipDroop * 0.52 + harm * 0.78;
      } else if (prEff >= 0.25) {
        tier = 1; tierMin = -86; tierMax = 12; tierBase = -100;
        const uGapMid = Math.max(0, Math.min(1, (prEff - 0.25) / 0.25));
        rawX = -62 + 62 * uGapMid + stageShift * 0.75 + domShift * 0.58 - lipDroop * 0.56 + harm * 0.88;
      } else {
        tier = 0; tierMin = -206; tierMax = -110; tierBase = -220;
        const uGapLo = Math.max(0, Math.min(1, prEff / 0.25));
        rawX = -182 + 58 * uGapLo + stageShift * 0.75 + domShift * 0.58 - lipDroop * 0.56 + harm * 0.92;
      }
      const xTip = Math.max(tierMin, Math.min(tierMax, rawX));
      const xBase = Math.max(tierBase, xTip - LAYOUT_CFG.fountain.pinDrop);
      return { tier, tierMin, tierMax, tierBase, xTip, xBase };
    };
    const volDepthX = (si, yHint, zHint) => fountainMetaOf(si, yHint, zHint).xTip;
    const ISO_RIG = evalDepthRig(CAM_PRESETS.iso.yaw, CAM_PRESETS.iso.pitch);

    const isoRawScreenXY = (x, y, z) => {
      const cy0 = Math.cos(CAM_PRESETS.iso.yaw), sy0 = Math.sin(CAM_PRESETS.iso.yaw);
      const cp0 = Math.cos(CAM_PRESETS.iso.pitch), sp0 = Math.sin(CAM_PRESETS.iso.pitch);
      const rx = z * cy0 - x * sy0;
      const d0 = -z * sy0 - x * cy0;
      const ry = y * cp0 + d0 * sp0;
      const rz = -y * sp0 + d0 * cp0;
      const k = FOV_DIST / Math.max(380, FOV_DIST + rz);
      return [rx * k, ry * k];
    };
    const isoScreenXY = (xL2, y, z) => isoRawScreenXY(xL2 * ISO_RIG.l2Mul, y, z);
    const l1IsoPts = l1.map(p1 => {
      const [ix, iy] = isoRawScreenXY(p1.x3, p1.y3, p1.z3);
      return { slot: p1.slot, ix, iy, x3: p1.x3, y3: p1.y3, z3: p1.z3, fy3: p1.fy3, fz3: p1.fz3 };
    });

    // 표준담보 공통 메타데이터 생성 헬퍼
    const makeStdNode = (si, y, z, pinHOverride, x3Direct) => {
      const it = sc.info.get(si);
      const j = jd.per.get(si);
      const ri = doms.indexOf(it.dom);
      const r = ri < 0 ? Math.max(0, mDoms - 1) : ri;
      const col = it.col;
      let kpLife = 0, kpNonlife = 0;
      it.slots.forEach(s => {
        if (s === 0) return;
        const p1 = l1BySlot.get(s);
        if (!p1) return;
        if (p1.sec === 'nonlife') kpNonlife += 1;
        else kpLife += 1;
      });
      const lifeRatio = nLifePeers > 0 ? kpLife / nLifePeers : 0;
      const nonlifeRatio = nNonlifePeers > 0 ? kpNonlife / nNonlifePeers : 0;
      const peerRatio = sc.nPeer > 0 ? it.kp / sc.nPeer : (it.ours ? 1 : 0);
      let role = 'slate';
      if (it.cls === 'only' || j.hits.has('win')) role = 'gold';
      else if (it.cls === 'peer') role = 'red';
      else if (j.hits.has('lose')) role = 'worse';
      const fm = fountainMetaOf(si, y, z);
      const xTip = x3Direct != null ? x3Direct : fm.xTip;
      const drop = pinHOverride != null ? pinHOverride : LAYOUT_CFG.fountain.pinDrop;
      const xBase = Math.max(fm.tierBase, xTip - drop);
      const pinH = xTip - xBase;
      const wait = j.marks.includes('wait') || j.hits.has('wait');
      const baseR = 4.6 + Math.min(2.5, Math.sqrt(Math.max(1, it.bens)) * 0.54);
      return {
        si,
        id: g.N[si].id,
        name: g.N[si].l,
        dom: it.dom,
        btype: it.btype || colNames[col] || '',
        row: r,
        col,
        cls: it.cls,
        group: it.key,
        mark: j.marks.join(' '),
        marks: j.marks,
        hits: Array.from(j.hits),
        kp: it.kp,
        nPeer: sc.nPeer,
        kpLife,
        nLifePeers,
        kpNonlife,
        nNonlifePeers,
        lifeRatio,
        nonlifeRatio,
        peerRatio,
        ours: it.ours,
        bens: it.bens,
        slots: it.slots,
        compId: compOfSi.has(si) ? compOfSi.get(si) : -1,
        role,
        wait,
        fTier: fm.tier,
        tierMin: fm.tierMin,
        tierMax: fm.tierMax,
        tierBase: fm.tierBase,
        xBase,
        pinH,
        prismH: Math.max(12, xTip + LAYOUT_CFG.fountain.prismFloor),
        baseR,
        x3: xTip,
        y3: y,
        z3: z,
      };
    };

    const l2 = [];
    const l2BySi = new Map();
    let clusters = [];
    let clusterByKey = new Map();
    const domRimHeaders = [];
    const specAxisHeaders = [];
    const sectorWedges = [];
    let specBandY = [-124, 0, 124];
    let specColZ = doms.map((_, r) => lerp(-136, 178, mDoms > 1 ? r / (mDoms - 1) : 0.5));
    let specZRange = [-184, 206];
    const repelFromL1 = s => {
      l1.forEach(p1 => {
        let dz = s.z - p1.z3, dy = s.y - p1.y3;
        let d = Math.hypot(dz, dy);
        if (d < 46) {
          if (d < 0.01) { dz = 1; dy = 0; d = 1; }
          const push = (46 - d) * 0.65;
          s.z += (dz / d) * push; s.y += (dy / d) * push;
        }
        let fdz = s.z - p1.fz3, fdy = s.y - p1.fy3;
        let fd = Math.hypot(fdz, fdy);
        if (fd < 42) {
          if (fd < 0.01) { fdz = 1; fdy = 0; fd = 1; }
          const fpush = (42 - fd) * 0.55;
          s.z += (fdz / fd) * fpush; s.y += (fdy / fd) * fpush;
        }
      });
      const [sxIso, syIso] = isoScreenXY(s.vx, s.y, s.z);
      l1IsoPts.forEach(p1 => {
        let dx = sxIso - p1.ix, dy = syIso - p1.iy;
        let d = Math.hypot(dx, dy);
        if (d < 48) {
          if (d < 0.01) { dx = 1; dy = 0; d = 1; }
          const push = (48 - d) * 0.72;
          s.z += (dx / d) * push; s.y += (dy / d) * push;
        }
      });
    };

    if (layoutMode === 'venn') {
      // 보유 그룹별 클러스터 배치(조합 그룹 및 보유 구간 그룹 공통 연속 배치)
      const uVennExtra = sc.stds.length > 175 ? Math.min(LAYOUT_CFG.growth.extraCap, Math.sqrt((sc.stds.length - 175) / LAYOUT_CFG.growth.extraRef)) : 0;
      const rawClusters = sc.groups.map(grp => {
        const m = grp.members.length;
        const rawR = m === 1 ? 19 : m === 2 ? 28 : 20 + Math.sqrt(m) * 16.4;
        let tz = 0, ty = 0;
        if (grp.cls === 'only') {
          tz = -212;
          ty = 24 * uPair;
        } else if (grp.bin) {
          if (grp.bin === 'all') { tz = -18; ty = -72; }
          else if (grp.bin === 'many') { tz = -26; ty = 74; }
          else if (grp.bin === 'few') { tz = -118; ty = -92; }
          else if (grp.bin === 'p-all' || grp.bin === 'p-many') { tz = 118; ty = -76; }
          else { tz = 128; ty = 82; }
        } else if (grp.slots && grp.slots.length === 1) {
          const p = l1BySlot.get(grp.slots[0]);
          tz = p ? Math.max(72, Math.min(152, p.fz3 * 0.66)) : 98;
          ty = p ? (p.fy3 < 0 ? -142 : 142) : 0;
        } else if (grp.slots && grp.slots.length === sc.types.length) {
          tz = lerp(-36, -54, uPair);
          ty = lerp(0, -18, uPair);
        } else if (grp.slots && grp.slots.length >= 2) {
          const hasOurs = grp.slots[0] === 0;
          const peers = hasOurs ? grp.slots.slice(1) : grp.slots.slice();
          if (hasOurs) {
            const pOurs = l1BySlot.get(0);
            let pz = 0, py = 0;
            peers.forEach(s => {
              const pn = l1BySlot.get(s);
              if (pn) { pz += pn.fz3; py += (pn.fy3 < 0 ? -214 : 214); }
            });
            pz /= Math.max(1, peers.length);
            py /= Math.max(1, peers.length);
            tz = (pOurs ? pOurs.fz3 : -310) * 0.44 + pz * 0.42;
            ty = (pOurs ? pOurs.fy3 : 0) * 0.34 + py * 0.47;
          } else {
            let pz = 0, py = 0;
            peers.forEach(s => {
              const pn = l1BySlot.get(s);
              if (pn) { pz += pn.fz3; py += (pn.fy3 < 0 ? -214 : 214); }
            });
            tz = Math.max(86, (pz / Math.max(1, peers.length)) * 0.66);
            ty = (py / Math.max(1, peers.length)) * 0.46;
          }
        }
        const titles = groupLines(sc, grp);
        return {
          key: grp.key,
          cls: grp.cls,
          bin: grp.bin,
          slots: grp.slots || null,
          members: grp.members.slice(),
          title: titles[0],
          sub: titles[1],
          rawR,
          R: rawR,
          tz,
          ty,
          z: tz,
          y: ty,
        };
      });

      const sumArea = rawClusters.reduce((s, cl) => s + Math.PI * (cl.rawR + 16) * (cl.rawR + 16), 0);
      const arenaW = 468 + 64 * uVennExtra, arenaH = 412 + 52 * uVennExtra;
      const maxArenaArea = arenaW * arenaH * 0.64;
      const kFloor = lerp(0.83, 0.76, Math.min(1, uVennExtra));
      const kCluster = sumArea > maxArenaArea ? Math.max(kFloor, Math.sqrt(maxArenaArea / sumArea)) : 1;
      rawClusters.forEach(cl => { cl.R = Math.max(18, cl.rawR * kCluster); });

      for (let iter = 0; iter < 150; iter++) {
        const pull = iter < 85 ? 0.09 : 0.04;
        rawClusters.forEach(cl => {
          cl.z += (cl.tz - cl.z) * pull;
          cl.y += (cl.ty - cl.y) * pull;
        });
        for (let i = 0; i < rawClusters.length; i++) {
          for (let j = i + 1; j < rawClusters.length; j++) {
            const a = rawClusters[i], b = rawClusters[j];
            let dz = b.z - a.z, dy = b.y - a.y;
            let d = Math.hypot(dz, dy);
            const minD = a.R + b.R + 26 * kCluster;
            if (d < minD) {
              if (d < 0.01) {
                const ang = ((fnvHash(a.key + '|' + b.key) % 360) * Math.PI) / 180;
                dz = Math.cos(ang); dy = Math.sin(ang); d = 1;
              }
              const push = (minD - d) * 0.52;
              const ux = dz / d, uy = dy / d;
              a.z -= ux * push; a.y -= uy * push;
              b.z += ux * push; b.y += uy * push;
            }
          }
        }
        rawClusters.forEach(cl => {
          l1.forEach(p1 => {
            let dz = cl.z - p1.z3, dy = cl.y - p1.y3;
            let d = Math.hypot(dz, dy);
            const minP = cl.R + 44;
            if (d < minP) {
              if (d < 0.01) { dz = 1; dy = 0; d = 1; }
              const push = (minP - d) * 0.65;
              cl.z += (dz / d) * push;
              cl.y += (dy / d) * push;
            }
          });
          const zMin = -(250 + 28 * uVennExtra) + cl.R * 0.46;
          const zMax = (192 + 32 * uVennExtra) - cl.R * 0.46;
          const yLim = (192 + 26 * uVennExtra) - cl.R * 0.42;
          cl.z = Math.max(zMin, Math.min(zMax, cl.z));
          cl.y = Math.max(-yLim, Math.min(yLim, cl.y));
        });
      }

      clusters = rawClusters.map(cl => Object.assign(cl, { x3: domeSurfX(cl.y, cl.z) }));
      clusterByKey = new Map(clusters.map(cl => [cl.key, cl]));

      clusters.forEach(cl => {
        const mem = cl.members.slice().sort((a, b) => {
          const ia = sc.info.get(a), ib = sc.info.get(b);
          const da = doms.indexOf(ia.dom), db = doms.indexOf(ib.dom);
          return (da - db) || (ia.col - ib.col) || (ib.bens - ia.bens) || (a - b);
        });
        const m = mem.length;
        const pts = [];
        if (m === 1) {
          pts.push({ z: cl.z, y: cl.y });
        } else if (m === 2) {
          const ang = Math.atan2(cl.y, cl.z + 18) + Math.PI * 0.5;
          const sp = Math.min(13, cl.R * 0.44);
          pts.push({ z: cl.z - Math.cos(ang) * sp, y: cl.y - Math.sin(ang) * sp });
          pts.push({ z: cl.z + Math.cos(ang) * sp, y: cl.y + Math.sin(ang) * sp });
        } else {
          const usableR = Math.max(12, cl.R - 6.5);
          mem.forEach((si, idx) => {
            const it = sc.info.get(si);
            const di = Math.max(0, doms.indexOf(it.dom));
            const secAng = -Math.PI * 0.5 + di * ((Math.PI * 2) / mDoms);
            const goldAng = idx * 2.39996323 + (fnvHash(g.N[si].id) % 100) * 0.004;
            const rr = usableR * Math.sqrt((idx + 0.55) / m);
            const z0 = cl.z + Math.cos(goldAng) * rr * 0.76 + Math.cos(secAng) * usableR * 0.20;
            const y0 = cl.y + Math.sin(goldAng) * rr * 0.76 + Math.sin(secAng) * usableR * 0.20;
            pts.push({ z: z0, y: y0 });
          });
          const minNodeFloor = lerp(17.8, 15.8, Math.min(1, uVennExtra));
          const minNodeD = Math.max(minNodeFloor, Math.min(27, (usableR * 1.76) / Math.sqrt(m)));
          for (let itStep = 0; itStep < 100; itStep++) {
            for (let i = 0; i < m; i++) {
              for (let j = i + 1; j < m; j++) {
                let dz = pts[j].z - pts[i].z, dy = pts[j].y - pts[i].y;
                let d = Math.hypot(dz, dy);
                if (d < minNodeD) {
                  if (d < 0.01) { dz = 1; dy = 0; d = 1; }
                  const push = (minNodeD - d) * 0.5;
                  pts[i].z -= (dz / d) * push; pts[i].y -= (dy / d) * push;
                  pts[j].z += (dz / d) * push; pts[j].y += (dy / d) * push;
                }
              }
            }
            for (let i = 0; i < m; i++) {
              const dz = pts[i].z - cl.z, dy = pts[i].y - cl.y;
              const d = Math.hypot(dz, dy);
              if (d > usableR) {
                pts[i].z = cl.z + (dz / d) * usableR;
                pts[i].y = cl.y + (dy / d) * usableR;
              }
            }
          }
        }
        mem.forEach((si, idx) => {
          const nd = makeStdNode(si, pts[idx].y, pts[idx].z, null, volDepthX(si, pts[idx].y, pts[idx].z));
          l2.push(nd);
          l2BySi.set(si, nd);
        });
      });

      for (let gStep = 0; gStep < 42; gStep++) {
        for (let i = 0; i < l2.length; i++) {
          for (let j = i + 1; j < l2.length; j++) {
            const a = l2[i], b = l2[j];
            let dz = b.z3 - a.z3, dy = b.y3 - a.y3;
            let d = Math.hypot(dz, dy);
            if (d < 15.8) {
              if (d < 0.01) { dz = 1; dy = 0; d = 1; }
              const push = (15.8 - d) * 0.52;
              a.z3 -= (dz / d) * push; a.y3 -= (dy / d) * push;
              b.z3 += (dz / d) * push; b.y3 += (dy / d) * push;
              a.x3 = volDepthX(a.si, a.y3, a.z3); syncNodePrism(a, 18);
              b.x3 = volDepthX(b.si, b.y3, b.z3); syncNodePrism(b, 18);
            }
          }
        }
      }
      clusters.forEach(cl => {
        const mNodes = cl.members.map(si => l2BySi.get(si)).filter(Boolean);
        cl.x3 = mNodes.length ? (mNodes.reduce((s, n) => s + n.xBase, 0) / mNodes.length) : domeSurfX(cl.y, cl.z);
      });
    } else if (layoutMode === 'constellation') {
      // 안 B+: 3D 보급률 별자리 타원 포물 돔(전체 대분류 부채꼴 + 비포화 담보 수 반응 반경 확장)
      const centerZ = -12, centerY = 0;
      const scaleZ = 1.15, scaleY = 0.98;
      const uConstBase = Math.max(0, Math.min(1, (sc.stds.length - LAYOUT_CFG.growth.constBase) / LAYOUT_CFG.growth.constSpan));
      const uConstExtra = sc.stds.length > 175 ? Math.min(LAYOUT_CFG.growth.extraCap, Math.sqrt((sc.stds.length - 175) / LAYOUT_CFG.growth.extraRef)) : 0;
      const uConstGrow = uConstBase + uConstExtra;
      const rimR = 214 + 26 * uConstGrow;
      const rimRY = 208 + 22 * uConstGrow;
      const onlyStds = sc.stds.filter(si => sc.info.get(si).cls === 'only').sort((a, b) => {
        const ia = sc.info.get(a), ib = sc.info.get(b);
        return (doms.indexOf(ia.dom) - doms.indexOf(ib.dom)) || (ia.col - ib.col) || (a - b);
      });
      const mainStds = sc.stds.filter(si => sc.info.get(si).cls !== 'only');

      const seeds = [];
      if (onlyStds.length) {
        const k = onlyStds.length;
        onlyStds.forEach((si, idx) => {
          const u = k === 1 ? 0.5 : idx / (k - 1);
          const ang = Math.PI + (u - 0.5) * Math.min(0.86, 0.28 * k);
          const r = (178 + 14 * uConstGrow) + (idx % 2 === 1 ? 18 : -8);
          const tz = centerZ + Math.cos(ang) * r * scaleZ;
          const ty = centerY + Math.sin(ang) * r * scaleY;
          seeds.push({ si, secIdx: -1, vx: volDepthX(si, ty, tz), tz, ty, z: tz, y: ty });
        });
      }

      const orderedDoms = doms.map((d, r) => ({ d, r }));
      const activeDoms = orderedDoms.filter(o => mainStds.some(si => sc.info.get(si).dom === o.d));
      const startSpan = onlyStds.length ? -2.48 : -Math.PI + 0.08;
      const endSpan = onlyStds.length ? 2.48 : Math.PI - 0.08;
      const gapRad = Math.min(0.145, 0.72 / Math.max(1, activeDoms.length));
      const totalAvail = Math.max(0.5, (endSpan - startSpan) - gapRad * Math.max(0, activeDoms.length - 1));
      const weights = activeDoms.map(o => {
        const cnt = mainStds.filter(si => sc.info.get(si).dom === o.d).length;
        return Math.pow(Math.max(2.5, cnt), 0.78);
      });
      const wSum = weights.reduce((a, b) => a + b, 0) || 1;

      let curAng = startSpan;
      activeDoms.forEach((o, idx) => {
        const span = totalAvail * (weights[idx] / wSum);
        const a0 = curAng;
        const a1 = curAng + span;
        curAng = a1 + gapRad;

        const secMem = mainStds.filter(si => sc.info.get(si).dom === o.d);
        const allDomCnt = sc.stds.filter(si => sc.info.get(si).dom === o.d).length;
        sectorWedges.push({ dom: o.d, row: o.r, a0, a1, count: allDomCnt });

        const midA = (a0 + a1) * 0.5;
        const hz = centerZ + Math.cos(midA) * rimR * scaleZ;
        const hy = centerY + Math.sin(midA) * rimR * scaleY;
        domRimHeaders.push({
          dom: o.d,
          row: o.r,
          secIdx: idx,
          a0,
          a1,
          count: allDomCnt,
          text: t('grDomStarCntTpl', { dom: o.d, n: fmt(allDomCnt) }),
          shortText: o.d,
          ang: midA,
          x3: 32,
          y3: hy,
          z3: hz,
        });

        // 보급률 순위 기반 면적 균등 반경 산출(중심 과밀 원천 차단 + 보급률 위계 보존)
        const byPrev = secMem.slice().sort((a, b) => (sc.info.get(b).kp - sc.info.get(a).kp) || (a - b));
        const rankMap = new Map();
        byPrev.forEach((si, rIdx) => rankMap.set(si, rIdx));

        // 각도 순서는 온톨로지 연결 컴포넌트를 이웃 슬롯에 묶어 별자리 선 꼬임 방지
        const compBuckets = new Map();
        const singles = [];
        secMem.forEach(si => {
          const cid = compOfSi.has(si) ? compOfSi.get(si) : -1;
          if (cid >= 0) {
            if (!compBuckets.has(cid)) compBuckets.set(cid, []);
            compBuckets.get(cid).push(si);
          } else {
            singles.push(si);
          }
        });
        const orderedUnits = [];
        Array.from(compBuckets.entries()).sort((a, b) => b[1].length - a[1].length || a[0] - b[0]).forEach(([, arr]) => {
          arr.sort((a, b) => (sc.info.get(b).kp - sc.info.get(a).kp) || (a - b));
          arr.forEach(si => orderedUnits.push(si));
        });
        singles.sort((a, b) => {
          const ia = sc.info.get(a), ib = sc.info.get(b);
          return (ia.col - ib.col) || (ib.kp - ia.kp) || (a - b);
        }).forEach(si => orderedUnits.push(si));

        const m = orderedUnits.length;
        const innerPad = Math.min(0.08, span * 0.12);
        orderedUnits.forEach((si, kIdx) => {
          const it = sc.info.get(si);
          const pr = sc.nPeer > 0 ? it.kp / sc.nPeer : (it.ours ? 1 : 0);
          const uAng = m === 1 ? 0.5 : (kIdx + 0.5) / m;
          const jitterA = ((fnvHash(g.N[si].id) % 100) / 100 - 0.5) * Math.min(0.07, span * 0.09);
          const ang = lerp(a0 + innerPad, a1 - innerPad, uAng) + jitterA;
          const rIdx = rankMap.get(si) || 0;
          const uQuant = Math.sqrt((rIdx + 0.45) / Math.max(1, m));
          const uBlend = 0.72 * uQuant + 0.28 * (1 - pr);
          const rInner = Math.max(16, 38 - 16 * Math.min(1.35, uConstGrow));
          const rTarget = rInner + (160 + 40 * uConstGrow) * uBlend;
          const tz = centerZ + Math.cos(ang) * rTarget * scaleZ;
          const ty = centerY + Math.sin(ang) * rTarget * scaleY;
          seeds.push({ si, secIdx: idx, compId: compOfSi.get(si) ?? -1, vx: volDepthX(si, ty, tz), tz, ty, z: tz, y: ty });
        });
      });

      const minStarDist = uConstExtra > 0 ? Math.max(29.0, 35.4 - 4.2 * uConstExtra) : 36.2;
      const minStarWorld = uConstExtra > 0 ? Math.max(19.5, 24.0 - 2.6 * uConstExtra) : lerp(21.5, 26.4, uConstBase);
      for (let iter = 0; iter < 185; iter++) {
        const pull = iter < 90 ? 0.072 : 0.030;
        seeds.forEach(s => {
          s.z += (s.tz - s.z) * pull;
          s.y += (s.ty - s.y) * pull;
        });
        if (iter < 95) {
          allRelEdges.forEach(e => {
            const sa = seeds.find(x => x.si === e.s), sb = seeds.find(x => x.si === e.t);
            if (!sa || !sb || sa.secIdx !== sb.secIdx) return;
            const dz = sb.z - sa.z, dy = sb.y - sa.y;
            const d = Math.hypot(dz, dy);
            if (d > 68) {
              const kPull = (d - 68) * 0.024;
              sa.z += (dz / d) * kPull; sa.y += (dy / d) * kPull;
              sb.z -= (dz / d) * kPull; sb.y -= (dy / d) * kPull;
            }
          });
        }
        for (let i = 0; i < seeds.length; i++) {
          for (let j = i + 1; j < seeds.length; j++) {
            const a = seeds[i], b = seeds[j];
            let wz = b.z - a.z, wy = b.y - a.y;
            let wd = Math.hypot(wz, wy);
            if (wd < minStarWorld) {
              if (wd < 0.01) {
                const ang0 = ((fnvHash(a.si + ':w:' + b.si) % 360) * Math.PI) / 180;
                wz = Math.cos(ang0); wy = Math.sin(ang0); wd = 1;
              }
              const wp = (minStarWorld - wd) * 0.52;
              a.z -= (wz / wd) * wp; a.y -= (wy / wd) * wp;
              b.z += (wz / wd) * wp; b.y += (wy / wd) * wp;
            }
            const [ax, ay] = isoScreenXY(a.vx, a.y, a.z);
            const [bx, by] = isoScreenXY(b.vx, b.y, b.z);
            let dz = bx - ax, dy = by - ay;
            let d = Math.hypot(dz, dy);
            const need = a.secIdx === b.secIdx ? minStarDist : minStarDist + 4.8;
            if (d < need) {
              if (d < 0.01) {
                const ang = ((fnvHash(a.si + ':' + b.si) % 360) * Math.PI) / 180;
                dz = Math.cos(ang); dy = Math.sin(ang); d = 1;
              }
              const push = (need - d) * 0.53;
              const ux = dz / d, uy = dy / d;
              a.z -= ux * push; a.y -= uy * push;
              b.z += ux * push; b.y += uy * push;
            }
          }
        }
        seeds.forEach(s => {
          if (s.secIdx === -1) {
            const onlyOuterZ = 246 + 16 * uConstGrow;
            const onlyOuterY = 124 + 18 * uConstGrow;
            s.z = Math.max(-onlyOuterZ, Math.min(-138, s.z));
            s.y = Math.max(-onlyOuterY, Math.min(onlyOuterY, s.y));
          } else {
            const nz = (s.z - centerZ) / (rimR * scaleZ);
            const ny = (s.y - centerY) / (rimRY * scaleY);
            const er = Math.hypot(nz, ny);
            if (er > 1) {
              s.z = centerZ + (nz / er) * (rimR * scaleZ);
              s.y = centerY + (ny / er) * (rimRY * scaleY);
            }
            if (onlyStds.length && s.z < -122 && Math.abs(s.y) < 88) {
              s.y = s.y >= 0 ? 88 : -88;
            }
          }
          repelFromL1(s);
        });
      }

      seeds.forEach(s => {
        const nd = makeStdNode(s.si, s.y, s.z, null, volDepthX(s.si, s.y, s.z));
        l2.push(nd);
        l2BySi.set(s.si, nd);
      });
    } else {
      // 안 D+: L1과 상하 축을 일치시킨 생손보 비교 매트릭스(그려진 대분류 열 + 담보 수 비포화 폭/간격 계산)
      const mainStdsSpec = sc.stds.filter(si => sc.info.get(si).cls !== 'only');
      const onlyStdsSpec = sc.stds.filter(si => sc.info.get(si).cls === 'only').sort((a, b) => {
        const ia = sc.info.get(a), ib = sc.info.get(b);
        return (doms.indexOf(ia.dom) - doms.indexOf(ib.dom)) || (ia.col - ib.col) || (a - b);
      });
      const nTotalSpec = sc.stds.length;
      const nOnlySpec = onlyStdsSpec.length;
      const nMainSpec = mainStdsSpec.length;
      const uSpecBase = Math.max(0, Math.min(1, (nTotalSpec - LAYOUT_CFG.growth.specBase) / LAYOUT_CFG.growth.specSpan));
      const uSpecExtra = nTotalSpec > 175 ? Math.min(LAYOUT_CFG.growth.extraCap, Math.sqrt((nTotalSpec - 175) / LAYOUT_CFG.growth.extraRef)) : 0;
      const uGrow = uSpecBase + uSpecExtra;

      const domCntsAll = doms.map(d => sc.stds.filter(si => sc.info.get(si).dom === d).length);
      const domCntsMain = doms.map(d => mainStdsSpec.filter(si => sc.info.get(si).dom === d).length);
      let activeSpecRows = doms.map((d, r) => ({ d, r, cntAll: domCntsAll[r], cntMain: domCntsMain[r] })).filter(o => o.cntAll > 0);
      if (!activeSpecRows.length) activeSpecRows = doms.slice(0, 1).map((d, r) => ({ d, r, cntAll: 0, cntMain: 0 }));

      const extraDomSpan = Math.max(0, activeSpecRows.length - 5) * 32;
      const onlyCols = Math.max(1, Math.min(3, Math.ceil(nOnlySpec / 7)));
      const onlyLeftZ = -(248 + 18 * uGrow);
      const onlyRightZ = onlyLeftZ + (onlyCols > 1 ? 38 + 14 * (onlyCols - 1) : 38);
      const leftLimZ = nOnlySpec > 0 ? (onlyRightZ + 14) : -(208 + 36 * uGrow);
      const rightLimZ = 196 + 52 * uGrow + extraDomSpan;
      const topLimY = -(138 + 24 * uGrow);
      const botLimY = 150 + 38 * uGrow;
      const availY = botLimY - topLimY;
      specZRange = [leftLimZ - 14, rightLimZ + 12];

      const minColFloor = activeSpecRows.length > 5 ? 7.5 : 3.5;
      const colWeights = activeSpecRows.map(o => Math.pow(Math.max(o.cntMain > 0 ? minColFloor : 2.6, o.cntMain), 0.78));
      const wTotal = colWeights.reduce((a, b) => a + b, 0) || Math.max(1, activeSpecRows.length);
      const colGapZ = activeSpecRows.length > 6 ? Math.max(4.5, 35 / activeSpecRows.length) : 7;
      const availZ = Math.max(80, (rightLimZ - leftLimZ) - colGapZ * Math.max(0, activeSpecRows.length - 1));
      let accZ = leftLimZ;
      const colBoundByRow = new Map();
      activeSpecRows.forEach((o, cIdx) => {
        const w = availZ * (colWeights[cIdx] / wTotal);
        const z0 = accZ, z1 = accZ + w, cz = accZ + w * 0.5;
        accZ += w + colGapZ;
        colBoundByRow.set(o.r, { z0, z1, cz, w, colIdx: cIdx });
      });
      specColZ = activeSpecRows.map(o => colBoundByRow.get(o.r).cz);
      specBandY = [Math.round(topLimY * 0.78), 0, Math.round(botLimY * 0.72)];

      const seeds = [];
      onlyStdsSpec.forEach((si, idx) => {
        const cIdx = idx % onlyCols;
        const rIdx = Math.floor(idx / onlyCols);
        const nRowsO = Math.max(1, Math.ceil(nOnlySpec / onlyCols));
        const uY = nRowsO === 1 ? 0.5 : rIdx / (nRowsO - 1);
        const uZ = onlyCols === 1 ? 0.5 : cIdx / (onlyCols - 1);
        const tz = lerp(onlyLeftZ + 10, onlyRightZ - 10, uZ) + (onlyCols === 1 ? ((idx % 2 === 0 ? -1 : 1) * 7) : 0);
        const ty = nRowsO === 1 ? 0 : lerp(topLimY + 18, botLimY - 18, uY);
        const ri = doms.indexOf(sc.info.get(si).dom);
        const rDom = ri < 0 ? Math.max(0, mDoms - 1) : ri;
        seeds.push({ si, row: rDom, only: true, pr: 1, vx: volDepthX(si, ty, tz), tz, ty, z: tz, y: ty });
      });

      const byCol = doms.map(() => []);
      mainStdsSpec.forEach(si => {
        const it = sc.info.get(si);
        const ri = doms.indexOf(it.dom);
        const row = ri < 0 ? Math.max(0, mDoms - 1) : ri;
        let kpL = 0, kpN = 0;
        it.slots.forEach(s => {
          if (s === 0) return;
          const p1 = l1BySlot.get(s);
          if (!p1) return;
          if (p1.sec === 'nonlife') kpN += 1;
          else kpL += 1;
        });
        const rL = nLifePeers > 0 ? kpL / nLifePeers : 0;
        const rN = nNonlifePeers > 0 ? kpN / nNonlifePeers : 0;
        const pr = sc.nPeer > 0 ? it.kp / sc.nPeer : (it.ours ? 1 : 0);
        const colBias = midCol > 0 ? ((it.col - midCol) / midCol) * 0.5 : 0;
        const bias = (nLifePeers > 0 && nNonlifePeers > 0) ? (rN - rL) : colBias;
        byCol[row].push({ si, row, cls: it.cls, col: it.col, pr, bias });
      });

      const fallbackBound = colBoundByRow.get(activeSpecRows[activeSpecRows.length - 1].r);
      byCol.forEach((colItems, row) => {
        if (!colItems.length) return;
        colItems.sort((a, b) => (a.bias - b.bias) || (a.col - b.col) || (b.pr - a.pr) || (a.si - b.si));
        const mCol = colItems.length;
        const cb = colBoundByRow.get(row) || fallbackBound;
        const usableW = Math.max(10, cb.w - 10);
        const nLanes = Math.max(1, Math.min(7, Math.round(usableW / 21)));
        const nRowsInCol = Math.max(1, Math.ceil(mCol / nLanes));
        const blend = Math.max(0.28, Math.min(0.68, 0.24 + (mCol / 48) * 0.42));
        colItems.forEach((item, idx) => {
          const laneIdx = idx % nLanes;
          const rowIdx = Math.floor(idx / nLanes);
          const laneU = nLanes === 1 ? 0 : (laneIdx / (nLanes - 1) - 0.5) * 2;
          const rankU = nRowsInCol === 1 ? 0 : rowIdx / (nRowsInCol - 1);
          const biasY = item.bias * (availY * 0.36);
          const rankY = lerp(topLimY + 12, botLimY - 12, rankU);
          const jitY = ((fnvHash(g.N[item.si].id + '|sy') % 100) / 100 - 0.5) * 8;
          const clsOff = item.cls === 'peer' ? Math.min(5, usableW * 0.06) : -Math.min(4, usableW * 0.05);
          const padCol = Math.min(5.5, cb.w * 0.16);
          const tz = Math.max(cb.z0 + padCol, Math.min(cb.z1 - padCol, cb.cz + laneU * (usableW * 0.44) + clsOff));
          const ty = Math.max(topLimY + 8, Math.min(botLimY - 8, lerp(biasY, rankY, blend) + jitY));
          seeds.push({ si: item.si, row, only: false, pr: item.pr, vx: volDepthX(item.si, ty, tz), tz, ty, z: tz, y: ty });
        });
      });

      const minSpecFloor = lerp(21.0, 19.5, Math.min(1, uSpecExtra));
      const minSpecDist = Math.max(minSpecFloor, Math.min(35.0, Math.sqrt((availZ * availY) / Math.max(1, nMainSpec)) * 0.86));
      const minSpecWorld = Math.max(lerp(16.8, 15.6, Math.min(1, uSpecExtra)), minSpecDist * 0.85);
      for (let iter = 0; iter < 210; iter++) {
        const pullZ = iter < 90 ? 0.088 : 0.036;
        const pullY = iter < 90 ? 0.074 : 0.032;
        seeds.forEach(s => {
          s.z += (s.tz - s.z) * pullZ;
          s.y += (s.ty - s.y) * pullY;
        });
        for (let i = 0; i < seeds.length; i++) {
          for (let j = i + 1; j < seeds.length; j++) {
            const a = seeds[i], b = seeds[j];
            let wz = b.z - a.z, wy = b.y - a.y;
            let wd = Math.hypot(wz, wy);
            if (wd < minSpecWorld) {
              if (wd < 0.01) {
                const ang0 = ((fnvHash(a.si + '#w#' + b.si) % 360) * Math.PI) / 180;
                wz = Math.cos(ang0); wy = Math.sin(ang0); wd = 1;
              }
              const wp = (minSpecWorld - wd) * 0.52;
              a.z -= (wz / wd) * wp; a.y -= (wy / wd) * wp;
              b.z += (wz / wd) * wp; b.y += (wy / wd) * wp;
            }
            const [ax, ay] = isoScreenXY(a.vx, a.y, a.z);
            const [bx, by] = isoScreenXY(b.vx, b.y, b.z);
            let dz = bx - ax, dy = by - ay;
            let d = Math.hypot(dz, dy);
            const need = a.row === b.row ? minSpecDist : minSpecDist + 2.8;
            if (d < need) {
              if (d < 0.01) {
                const ang = ((fnvHash(a.si + '#' + b.si) % 360) * Math.PI) / 180;
                dz = Math.cos(ang); dy = Math.sin(ang); d = 1;
              }
              const push = (need - d) * 0.52;
              a.z -= (dz / d) * push; a.y -= (dy / d) * push;
              b.z += (dz / d) * push; b.y += (dy / d) * push;
            }
          }
        }
        seeds.forEach(s => {
          if (s.only) {
            s.z = Math.max(onlyLeftZ, Math.min(onlyRightZ, s.z));
            s.y = Math.max(topLimY + 6, Math.min(botLimY - 6, s.y));
          } else {
            const cb = colBoundByRow.get(s.row) || fallbackBound;
            const padCol = Math.min(3.5, cb.w * 0.14);
            s.z = Math.max(cb.z0 + padCol, Math.min(cb.z1 - padCol, s.z));
            s.y = Math.max(topLimY, Math.min(botLimY, s.y));
          }
          repelFromL1(s);
        });
      }

      seeds.forEach(s => {
        const nd = makeStdNode(s.si, s.y, s.z, null, volDepthX(s.si, s.y, s.z));
        l2.push(nd);
        l2BySi.set(s.si, nd);
      });

      const nActSpec = activeSpecRows.length;
      activeSpecRows.forEach((o, cIdx) => {
        const cb = colBoundByRow.get(o.r);
        const hy = cIdx % 2 === 0 ? (topLimY - 26) : (topLimY - 10);
        const botHy = cIdx % 2 === 0 ? (botLimY + 18) : (botLimY + 34);
        domRimHeaders.push({
          dom: o.d,
          row: o.r,
          colIdx: cIdx,
          nCols: nActSpec,
          count: o.cntAll,
          text: t('grDomStarCntTpl', { dom: o.d, n: fmt(o.cntAll) }),
          shortText: o.d,
          ang: -Math.PI * 0.5,
          x3: 32,
          y3: hy,
          botY3: botHy,
          z3: cb.cz,
        });
      });
      const axisZ = rightLimZ + 14;
      [
        ['SPEC:life', t('grSpecAxisLife'), 36, specBandY[0], axisZ],
        ['SPEC:mid', t('grSpecAxisMid'), 42, specBandY[1], axisZ],
        ['SPEC:nonlife', t('grSpecAxisNonlife'), 32, specBandY[2], axisZ],
      ].forEach(([id, tx, ax, ay, az]) => {
        specAxisHeaders.push({ id, text: tx, x3: ax, y3: ay, z3: az });
      });
    }

    // 측면 계층(yaw=-1.42) 시점 전용 4단 분수 두께 내 충돌 완화(Y/Z 평면 좌표는 고정하고 각 단의 두터운 X 폭 안에서 분산)
    if (l2.length > 1) {
      const cyS = Math.cos(CAM_PRESETS.side.yaw), syS = Math.sin(CAM_PRESETS.side.yaw);
      const cpS = Math.cos(CAM_PRESETS.side.pitch), spS = Math.sin(CAM_PRESETS.side.pitch);
      const minSideDist = Math.max(19.5, Math.min(25.0, 26.8 - Math.sqrt(l2.length) * 0.25));
      for (let sIter = 0; sIter < 48; sIter++) {
        let anyPush = false;
        for (let i = 0; i < l2.length; i++) {
          const a = l2[i];
          const rxA = a.z3 * cyS - a.x3 * syS;
          const ryA = a.y3 * cpS + (-a.z3 * syS - a.x3 * cyS) * spS;
          for (let j = i + 1; j < l2.length; j++) {
            const b = l2[j];
            if (Math.abs(b.y3 - a.y3) > 28) continue;
            const rxB = b.z3 * cyS - b.x3 * syS;
            const ryB = b.y3 * cpS + (-b.z3 * syS - b.x3 * cyS) * spS;
            const dx = rxB - rxA, dy = ryB - ryA;
            const d = Math.hypot(dx, dy);
            if (d < minSideDist) {
              const dir = Math.abs(dx) > 0.25 ? Math.sign(dx) : (((fnvHash(a.id + '~' + b.id) % 2) === 0) ? 1 : -1);
              const pushX = (minSideDist - d) * 0.58;
              a.x3 = Math.max(a.tierMin, Math.min(a.tierMax, a.x3 - dir * pushX));
              b.x3 = Math.max(b.tierMin, Math.min(b.tierMax, b.x3 + dir * pushX));
              anyPush = true;
            }
          }
        }
        if (!anyPush) break;
      }
      for (let i = 0; i < l2.length; i++) syncNodePrism(l2[i]);
    }

    // 모든 회사 수와 배치 방식에서 L1-L2 투영 원 무겹침 최종 보장
    if (l1.length && l2.length) {
      for (let cStep = 0; cStep < 28; cStep++) {
        let moved = false;
        for (let i = 0; i < l2.length; i++) {
          const nd = l2[i];
          const [sxIso, syIso] = isoScreenXY(nd.x3, nd.y3, nd.z3);
          for (let k = 0; k < l1IsoPts.length; k++) {
            const p1 = l1IsoPts[k];
            let dx = sxIso - p1.ix, dy = syIso - p1.iy;
            let d = Math.hypot(dx, dy);
            if (d < 46) {
              if (d < 0.01) { dx = 1; dy = 0; d = 1; }
              const push = (46 - d) * 0.78;
              nd.z3 += (dx / d) * push;
              nd.y3 += (dy / d) * push;
              moved = true;
            }
          }
        }
        if (!moved) break;
        for (let i = 0; i < l2.length; i++) {
          for (let j = i + 1; j < l2.length; j++) {
            const a = l2[i], b = l2[j];
            let dz = b.z3 - a.z3, dy = b.y3 - a.y3;
            let wd = Math.hypot(dz, dy);
            if (wd < 15.8) {
              if (wd < 0.01) { dz = 1; dy = 0; wd = 1; }
              const wp = (15.8 - wd) * 0.54;
              a.z3 -= (dz / wd) * wp; a.y3 -= (dy / wd) * wp;
              b.z3 += (dz / wd) * wp; b.y3 += (dy / wd) * wp;
            }
          }
        }
        for (let i = 0; i < l2.length; i++) syncNodePrism(l2[i]);
      }
    }

    // 생손보 비교 배치에서 월드 평면(Y, Z) 최소 간격을 최종 보장해 world_overlap 0 유지
    if (layoutMode === 'spectrum' && l2.length > 1) {
      const minFinalWorld = 15.2;
      for (let wIter = 0; wIter < 36; wIter++) {
        let wMoved = false;
        for (let i = 0; i < l2.length; i++) {
          for (let j = i + 1; j < l2.length; j++) {
            const a = l2[i], b = l2[j];
            let dz = b.z3 - a.z3, dy = b.y3 - a.y3;
            let wd = Math.hypot(dz, dy);
            if (wd < minFinalWorld) {
              if (wd < 0.01) {
                const ang = ((fnvHash(a.id + ':fw:' + b.id) % 360) * Math.PI) / 180;
                dz = Math.cos(ang); dy = Math.sin(ang); wd = 1;
              }
              const wp = (minFinalWorld - wd) * 0.54;
              a.z3 -= (dz / wd) * wp; a.y3 -= (dy / wd) * wp;
              b.z3 += (dz / wd) * wp; b.y3 += (dy / wd) * wp;
              wMoved = true;
            }
          }
        }
        if (!wMoved) break;
      }
    }

    if (clusters.length) {
      clusters.forEach(cl => {
        const mNodes = cl.members.map(si => l2BySi.get(si)).filter(Boolean);
        cl.x3 = mNodes.length ? (mNodes.reduce((s, n) => s + n.xBase, 0) / mNodes.length) : domeSurfX(cl.y, cl.z);
      });
    }

    // 별자리/스펙트럼 모드에서도 그룹 메타 참조 호환성 유지
    if (!clusters.length) {
      clusters = sc.groups.map(grp => {
        const memNodes = grp.members.map(si => l2BySi.get(si)).filter(Boolean);
        const mz = memNodes.length ? memNodes.reduce((s, n) => s + n.z3, 0) / memNodes.length : 0;
        const my = memNodes.length ? memNodes.reduce((s, n) => s + n.y3, 0) / memNodes.length : 0;
        const titles = groupLines(sc, grp);
        return {
          key: grp.key,
          cls: grp.cls,
          bin: grp.bin,
          slots: grp.slots || null,
          members: grp.members.slice(),
          title: titles[0],
          sub: titles[1],
          R: 28,
          z: mz,
          y: my,
          x3: domeSurfX(my, mz),
          sx: 0,
          sy: 0,
          sr: 24,
        };
      });
      clusterByKey = new Map(clusters.map(cl => [cl.key, cl]));
    }

    // 4. L1 -> L2 실크 트렁크 및 개별 광섬유 경로 생성
    const trunkMap = new Map();
    const fibersL12 = [];
    const hubHalfSpan = Math.min(LAYOUT_CFG.hub.maxHalfY, LAYOUT_CFG.hub.baseHalfY + Math.max(0, mDoms - 5) * LAYOUT_CFG.hub.extraPerDom);
    const domHubAnchors = doms.map((d, r) => {
      const domNodes = l2.filter(n => n.row === r && n.cls !== 'only');
      const fallbackY = mDoms > 1 ? lerp(-hubHalfSpan * 0.82, hubHalfSpan * 0.82, r / (mDoms - 1)) : 0;
      if (!domNodes.length) return { y: fallbackY, z: -18, x: 40 };
      const my = domNodes.reduce((s, n) => s + n.y3, 0) / domNodes.length;
      const mz = domNodes.reduce((s, n) => s + n.z3, 0) / domNodes.length;
      const mx = domNodes.reduce((s, n) => s + n.x3, 0) / domNodes.length;
      return { y: my, z: mz, x: mx + 10 };
    });

    l2.forEach(nd2 => {
      const cl = clusterByKey.get(nd2.group);
      const domAnc = domHubAnchors[nd2.row] || { y: 0, z: -18, x: 48 };
      nd2.slots.forEach(slot => {
        const nd1 = l1BySlot.get(slot);
        if (!nd1) return;
        const groupKey = layoutMode === 'venn' ? (cl ? cl.key : nd2.group) : (nd2.cls === 'only' ? 'ONLY' : 'DOM:' + nd2.row);
        const tKey = `${slot}|${groupKey}`;
        let trk = trunkMap.get(tKey);
        if (!trk) {
          const targetZ = layoutMode === 'venn' && cl ? cl.z : (nd2.cls === 'only' ? nd2.z3 : domAnc.z);
          const targetY = layoutMode === 'venn' && cl ? cl.y : (nd2.cls === 'only' ? nd2.y3 : domAnc.y);
          const dz = targetZ - nd1.z3, dy = targetY - nd1.y3;
          const dist = Math.hypot(dz, dy) || 1;
          const gateDist = layoutMode === 'venn' && cl ? Math.min(cl.R * 0.58, dist * 0.32) : Math.min(36, dist * 0.25);
          const gz = targetZ - (dz / dist) * gateDist;
          const gy = targetY - (dy / dist) * gateDist;
          const gx = layoutMode === 'venn' && cl ? (cl.x3 + 8) : (nd2.cls === 'only' ? (nd2.x3 - 8) : domAnc.x);
          const c1 = [
            lerp(nd1.x3, gx, 0.42) + 18,
            lerp(nd1.y3, gy, 0.34),
            lerp(nd1.z3, gz, 0.36),
          ];
          const c2 = [
            gx + 10,
            lerp(nd1.y3, gy, 0.80),
            lerp(nd1.z3, gz, 0.78),
          ];
          trk = {
            key: tKey,
            slot,
            vi: nd1.vi,
            sec: nd1.sec,
            group: cl ? cl.key : nd2.group,
            cls: nd2.cls === 'only' ? 'only' : (cl ? cl.cls : 'shared'),
            count: 0,
            sis: [],
            p0: [nd1.x3, nd1.y3, nd1.z3],
            c1,
            c2,
            p3: [gx, gy, gz],
          };
          trunkMap.set(tKey, trk);
        }
        trk.count += 1;
        trk.sis.push(nd2.si);

        const he = g.heldBy.get(nd1.vi) && g.heldBy.get(nd1.vi).get(nd2.si);
        const s1 = trk.c1.slice();
        const s2 = [
          lerp(trk.p3[0], nd2.x3, 0.35) + 8,
          lerp(trk.p3[1], nd2.y3, 0.38),
          lerp(trk.p3[2], nd2.z3, 0.38),
        ];
        const i1 = [
          lerp(nd1.x3, nd2.x3, 0.38) + 14,
          lerp(nd1.y3, nd2.y3, 0.26),
          lerp(nd1.z3, nd2.z3, 0.32),
        ];
        const i2 = [
          nd2.x3 + 12,
          lerp(nd1.y3, nd2.y3, 0.74),
          lerp(nd1.z3, nd2.z3, 0.72),
        ];
        fibersL12.push({
          slot,
          vi: nd1.vi,
          si: nd2.si,
          group: nd2.group,
          sec: nd1.sec,
          row: nd2.row,
          cls: nd2.cls,
          role: nd2.role,
          eIdx: he ? he.i : -1,
          p0: [nd1.x3, nd1.y3, nd1.z3],
          s1, s2, i1, i2,
          p3: [nd2.x3, nd2.y3, nd2.z3],
        });
      });
    });
    const trunksL12 = Array.from(trunkMap.values());

    // 5. L3 동측 곡면 계보 아크(미선택 시 대분류별 m개 허브 / 담보 선택 시 계층형 업권 허브 및 특약 계보)
    const activeStd = state.selStd != null && sc.info.has(state.selStd) ? state.selStd : null;
    const l3 = [];
    const fibersL23 = [];
    const l3Intra = [];
    let l3Mode = 'hubs';

    if (activeStd == null) {
      const maxL2Z = l2.length ? Math.max(...l2.map(n => n.z3)) : 248;
      const hubOutGap = LAYOUT_CFG.hub.zOutGap + Math.max(0, mDoms - 5) * 12;
      const hubBaseZ = Math.max(LAYOUT_CFG.hub.baseZ, maxL2Z + hubOutGap);
      doms.forEach((d, r) => {
        const rSet = new Set(), bSet = new Set();
        const domStdsInScene = l2.filter(nd => nd.row === r);
        domStdsInScene.forEach(nd => {
          sc.types.forEach(vi => {
            const ch = chainOf(g, vi, nd.si);
            ch.forEach(rc => {
              rSet.add(rc.ri);
              rc.bens.forEach(b => bSet.add(b.b));
            });
          });
        });
        const hubY = mDoms > 1 ? lerp(-hubHalfSpan, hubHalfSpan, r / (mDoms - 1)) : 0;
        const arcNorm = hubHalfSpan > 0 ? hubY / hubHalfSpan : 0;
        const hubZ = hubBaseZ - 24 * arcNorm * arcNorm;
        const hubX = 250 - 14 * arcNorm * arcNorm;
        const hub = {
          kind: 'hub',
          id: 'HUB:' + d,
          dom: d,
          row: r,
          name: t('grHubTitleTpl', { dom: d }),
          sub: t('grHubSubTpl', { r: fmt(rSet.size), b: fmt(bSet.size) }),
          rCount: rSet.size,
          bCount: bSet.size,
          stdCount: domStdsInScene.length,
          x3: hubX,
          y3: hubY,
          z3: hubZ,
        };
        l3.push(hub);
        domStdsInScene.forEach(nd => {
          const p0 = [nd.x3, nd.y3, nd.z3];
          const s1 = [lerp(nd.x3, hubX, 0.42) + 12, lerp(nd.y3, hubY, 0.56), lerp(nd.z3, hubZ, 0.46)];
          const s2 = [lerp(nd.x3, hubX, 0.78), lerp(nd.y3, hubY, 0.90), lerp(nd.z3, hubZ, 0.80)];
          const i1 = [lerp(nd.x3, hubX, 0.36), lerp(nd.y3, hubY, 0.28), lerp(nd.z3, hubZ, 0.36)];
          const i2 = [lerp(nd.x3, hubX, 0.72), lerp(nd.y3, hubY, 0.76), lerp(nd.z3, hubZ, 0.74)];
          fibersL23.push({
            si: nd.si,
            group: nd.group,
            hubDom: d,
            row: r,
            role: nd.role,
            p0, s1, s2, i1, i2,
            p3: [hub.x3, hub.y3, hub.z3],
          });
        });
      });
    } else {
      l3Mode = 'chain';
      const stdNd = l2BySi.get(activeStd);
      const it = sc.info.get(activeStd);
      const groups = [];
      it.per.forEach(per => {
        const ch = chainOf(g, per.vi, activeStd);
        const flat = [];
        ch.forEach(rc => {
          const bens = rc.bens;
          if (bens.length) flat.push({ ri: rc.ri, bi: bens[0].b, rec: bens[0].rec, extraBens: bens.length - 1 });
        });
        groups.push({
          slot: per.slot,
          vi: per.vi,
          code: per.code,
          sec: per.slot === 0 ? 'ours' : (App.orgSector(per.code) === 'nonlife' ? 'nonlife' : 'life'),
          org: orgOf(per.code),
          flat,
          rawChain: ch,
        });
      });

      const rows = [];
      const pushOrgRows = (grp, perOrgCap, allowMore) => {
        const take = grp.flat.slice(0, perOrgCap);
        const omittedRiders = Math.max(0, grp.flat.length - take.length);
        const extraBens = grp.rawChain.reduce((s, rc) => s + Math.max(0, rc.bens.length - 1), 0);
        take.forEach((pair, idx) => {
          rows.push({
            type: 'pair',
            slot: grp.slot,
            vi: grp.vi,
            code: grp.code,
            org: grp.org,
            firstInOrg: idx === 0,
            ri: pair.ri,
            bi: pair.bi,
            rec: pair.rec,
          });
        });
        const moreCnt = omittedRiders + (take.length ? extraBens : 0);
        if (!take.length) {
          const hp = grp.slot != null && g.heldBy.get(grp.vi) && g.heldBy.get(grp.vi).get(activeStd);
          const waitCnt = hp ? (+(hp.p['매핑검수대기급부수'] || 0) + +(hp.p['추출검수대기급부수'] || 0)) : 0;
          rows.push({
            type: 'more',
            slot: grp.slot,
            vi: grp.vi,
            code: grp.code,
            org: grp.org,
            moreCount: Math.max(1, waitCnt),
          });
        } else if (allowMore && moreCnt > 0 && rows.length < 13) {
          rows.push({
            type: 'more',
            slot: grp.slot,
            vi: grp.vi,
            code: grp.code,
            org: grp.org,
            moreCount: moreCnt,
          });
        }
      };

      if (groups.length <= 4) {
        const maxRows = Math.min(11, Math.max(6, groups.length * 2));
        const perOrgCap = groups.length > 3 ? 2 : Math.max(2, Math.floor(maxRows / Math.max(1, groups.length)));
        groups.forEach(grp => pushOrgRows(grp, perOrgCap, true));
      } else {
        // 5개사 이상 다기관 모드: 우체국 직접 표시 + 생명보험/손해보험 업권 요약 허브(클릭 시 대표 특약 아코디언 펼침)
        const oursGrp = groups.find(x => x.slot === 0);
        if (oursGrp) pushOrgRows(oursGrp, state.expSec ? 1 : 2, !state.expSec);

        const appendSectorHub = (secKey, tplKey, secLabel, arr) => {
          if (!arr.length) return;
          const rSet = new Set(), bSet = new Set();
          arr.forEach(grp => {
            grp.rawChain.forEach(rc => {
              rSet.add(rc.ri);
              rc.bens.forEach(b => bSet.add(b.b));
            });
          });
          const expanded = state.expSec === secKey;
          rows.push({
            type: 'secHub',
            sec: secKey,
            id: 'SEC:' + secKey,
            slots: arr.map(x => x.slot),
            orgCount: arr.length,
            rCount: rSet.size,
            bCount: bSet.size,
            expanded,
            name: t(tplKey, { n: fmt(arr.length) }),
            sub: t('grHubSubTpl', { r: fmt(rSet.size), b: fmt(bSet.size) }),
          });
          if (expanded) {
            const sample = arr.slice(0, 2);
            sample.forEach(grp => pushOrgRows(grp, 1, false));
            if (arr.length > sample.length) {
              rows.push({
                type: 'secMore',
                sec: secKey,
                id: 'SECMORE:' + secKey,
                slots: arr.slice(sample.length).map(x => x.slot),
                moreCount: arr.length - sample.length,
                name: t('grSecMoreTpl', { sec: secLabel, n: fmt(arr.length - sample.length) }),
              });
            }
          }
        };
        appendSectorHub('life', 'grSecLifeHubTpl', t('peerLifeGroup'), groups.filter(x => x.sec === 'life'));
        appendSectorHub('nonlife', 'grSecNonlifeHubTpl', t('peerNonLifeGroup'), groups.filter(x => x.sec === 'nonlife'));
      }

      const nRows = rows.length || 1;
      const rowHalf = rows.map(rw => (rw.type === 'secHub' ? 1.68 : 1.0));
      const rowOffs = [0];
      for (let i = 1; i < nRows; i++) {
        rowOffs.push(rowOffs[i - 1] + (rowHalf[i - 1] + rowHalf[i]) * 0.5);
      }
      const totalUnits = rowOffs[nRows - 1] || 0;
      const stepBase = nRows <= 4 ? 46 : nRows <= 7 ? 42 : 28;
      const ySpan = Math.min(state.expSec ? 194 : 184, Math.max(54, totalUnits * stepBase * 0.5));
      const yTop = nRows === 1 ? 0 : (-ySpan + (state.expSec ? 12 : 0));
      const unitY = totalUnits > 0 ? (2 * ySpan) / totalUnits : 0;
      const p0 = [stdNd.x3, stdNd.y3, stdNd.z3];

      rows.forEach((rw, idx) => {
        const ry = nRows === 1 ? 0 : yTop + rowOffs[idx] * unitY;
        const arcN = ry / 192;
        const arcDrop = 16 * arcN * arcN;
        if (rw.type === 'secHub') {
          const hx = 248 - arcDrop * 0.5;
          const hz = 330 - arcDrop;
          const sNode = {
            kind: 'secHub',
            id: rw.id,
            sec: rw.sec,
            slots: rw.slots,
            orgCount: rw.orgCount,
            rCount: rw.rCount,
            bCount: rw.bCount,
            expanded: rw.expanded,
            name: rw.name,
            sub: rw.sub,
            x3: hx,
            y3: ry,
            z3: hz,
          };
          l3.push(sNode);
          const s1 = [lerp(p0[0], hx, 0.40) + 14, lerp(p0[1], ry, 0.44), lerp(p0[2], hz, 0.40)];
          const s2 = [lerp(p0[0], hx, 0.76), ry, lerp(p0[2], hz, 0.78)];
          fibersL23.push({
            si: activeStd,
            sec: rw.sec,
            slots: rw.slots,
            targetId: sNode.id,
            role: stdNd.role,
            active: true,
            dashed: false,
            p0, s1, s2, i1: s1, i2: s2,
            p3: [sNode.x3, sNode.y3, sNode.z3],
          });
          return;
        }
        if (rw.type === 'secMore' || rw.type === 'more') {
          const mx = 250 - arcDrop * 0.5;
          const mz = 336 - arcDrop;
          const mNode = {
            kind: rw.type === 'secMore' ? 'secMore' : 'more',
            id: rw.type === 'secMore' ? rw.id : `MORE:${rw.vi}:${idx}`,
            vi: rw.vi ?? null,
            slot: rw.slot ?? null,
            slots: rw.slots || null,
            sec: rw.sec || '',
            code: rw.code || '',
            org: rw.org || '',
            name: rw.type === 'secMore' ? rw.name : `${rw.org} +${fmt(rw.moreCount)}`,
            moreCount: rw.moreCount,
            x3: mx,
            y3: ry,
            z3: mz,
          };
          l3.push(mNode);
          const s1 = [lerp(p0[0], mx, 0.40) + 12, lerp(p0[1], ry, 0.46), lerp(p0[2], mz, 0.40)];
          const s2 = [lerp(p0[0], mx, 0.76), ry, lerp(p0[2], mz, 0.78)];
          fibersL23.push({
            si: activeStd,
            slot: rw.slot ?? null,
            slots: rw.slots || null,
            vi: rw.vi ?? null,
            targetId: mNode.id,
            role: rw.slot === 0 ? 'gold' : stdNd.role,
            active: true,
            dashed: true,
            p0, s1, s2, i1: s1, i2: s2,
            p3: [mNode.x3, mNode.y3, mNode.z3],
          });
          return;
        }
        const rN = g.N[rw.ri];
        const bN = g.N[rw.bi];
        const rx3 = 244 - arcDrop * 0.5, rz3 = 318 - arcDrop;
        const bx3 = 264 - arcDrop * 0.5, bz3 = 358 - arcDrop;
        const rNode = {
          kind: 'rider',
          ni: rw.ri,
          id: rN.id,
          vi: rw.vi,
          slot: rw.slot,
          code: rw.code,
          org: rw.org,
          firstInOrg: rw.firstInOrg,
          name: clipShortRider(rN.l),
          fullName: rN.l,
          x3: rx3,
          y3: ry,
          z3: rz3,
        };
        const bNode = {
          kind: 'ben',
          ni: rw.bi,
          id: bN.id,
          vi: rw.vi,
          slot: rw.slot,
          code: rw.code,
          org: rw.org,
          rec: rw.rec,
          name: clipShortBen(bN.l),
          fullName: bN.l,
          x3: bx3,
          y3: ry,
          z3: bz3,
        };
        l3.push(rNode, bNode);
        const s1 = [lerp(p0[0], rx3, 0.38) + 14, lerp(p0[1], ry, 0.42), lerp(p0[2], rz3, 0.38)];
        const s2 = [lerp(p0[0], rx3, 0.74), ry, lerp(p0[2], rz3, 0.76)];
        const i1 = [lerp(p0[0], rx3, 0.34), p0[1], lerp(p0[2], rz3, 0.34)];
        const i2 = [lerp(p0[0], rx3, 0.72), ry, lerp(p0[2], rz3, 0.74)];
        const mapEdge = (g.benStds.get(rw.bi) || []).find(x => x.std === activeStd);
        fibersL23.push({
          si: activeStd,
          slot: rw.slot,
          vi: rw.vi,
          ri: rw.ri,
          bi: rw.bi,
          eIdx: mapEdge ? mapEdge.e : -1,
          targetId: rNode.id,
          benId: bNode.id,
          role: rw.slot === 0 ? 'gold' : stdNd.role,
          active: true,
          dashed: rw.rec,
          p0, s1, s2, i1, i2,
          p3: [rNode.x3, rNode.y3, rNode.z3],
        });
        const incE = edgeIdx(g, rw.ri, rw.bi, '포함');
        l3Intra.push({
          ri: rw.ri,
          bi: rw.bi,
          slot: rw.slot,
          eIdx: incE != null ? incE : -1,
          rec: rw.rec,
          p0: [rNode.x3, rNode.y3, rNode.z3],
          p3: [bNode.x3, bNode.y3, bNode.z3],
        });
      });
    }

    const ms = performance.now() - t0;
    tensor.ms = ms;
    return {
      sc, jd, doms, colNames, layoutMode, specBandY, specColZ, specZRange,
      clusters, clusterByKey, domRimHeaders, specAxisHeaders, sectorWedges,
      l1, l1BySlot, l2, l2BySi, l3, l3Mode, activeStd,
      crownCnt: { n: l1.filter(n => n.slot > 0 && n.y3 < 0).length, s: l1.filter(n => n.slot > 0 && n.y3 >= 0).length },
      trunksL12, fibersL12, fibersL23, l3Intra, allRelEdges, ms,
    };
  }

  function clipShortVar(nm) {
    const s = String(nm || '').replace(/^무배당\s*/, '').trim();
    return s.length > 14 ? s.slice(0, 13) + '…' : s;
  }
  function clipShortRider(nm) {
    let s = String(riderCore(nm) || '').replace(/^무배당\s*/, '').trim();
    const stripped = s.replace(/^비급여\([^)]*\)\s*/, '').trim();
    if (stripped) s = stripped;
    return s.length > 10 ? s.slice(0, 9) + '…' : s;
  }
  function clipShortBen(nm) {
    const s = String(nm || '').replace(/^무배당\s*/, '').trim();
    return s.length > 11 ? s.slice(0, 10) + '…' : s;
  }

  function isNodeOnScreen(sx, sy, W, H) {
    return sx >= 0 && sx <= W && sy >= 0 && sy <= H;
  }

  function measureHudCanvasBox(W, H) {
    const canvasEl = tensor.canvas || (lastCenterEl && lastCenterEl.querySelector('#gr-tensor-canvas')) || document.getElementById('gr-tensor-canvas');
    const hudEl = (lastCenterEl && lastCenterEl.querySelector('#gr-nav-hud')) || document.getElementById('gr-nav-hud');
    if (!canvasEl || !hudEl) return null;
    const cr = canvasEl.getBoundingClientRect();
    const hr = hudEl.getBoundingClientRect();
    if (!(cr.width > 0 && cr.height > 0 && hr.width > 0 && hr.height > 0)) return null;
    const sx = W / cr.width, sy = H / cr.height;
    const pad = 1.5;
    const bx0 = Math.max(0, (hr.left - cr.left) * sx - pad);
    const by0 = Math.max(0, (hr.top - cr.top) * sy - pad);
    const bx1 = Math.min(W, (hr.right - cr.left) * sx + pad);
    const by1 = Math.min(H, (hr.bottom - cr.top) * sy + pad);
    if (bx1 <= bx0 || by1 <= by0) return null;
    return [bx0, by0, bx1, by1];
  }

  // 원근 투영(전 회전 각도와 해상도에서 이름표와 조작 바 여백, 전체 수용을 계산하는 정규화 투영기)
  function makeProjector(W, H, lay) {
    const cy = Math.cos(cam.yaw), sy = Math.sin(cam.yaw);
    const cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
    const rig = evalDepthRig(cam.yaw, cam.pitch);
    const frontness = rig.frontness;
    const persp = 1 - frontness;

    const rawUnit = (x, y, z) => {
      const rx = z * cy - x * sy;
      const d0 = -z * sy - x * cy;
      const ry = y * cp + d0 * sp;
      const rz = -y * sp + d0 * cp;
      const k = FOV_DIST / Math.max(380, FOV_DIST + rz * persp);
      return [rx * k, ry * k, rz, k];
    };

    let minX = -380, maxX = 390, minY = -260, maxY = 260, hubMinX = Infinity;
    if (lay) {
      minX = Infinity; maxX = -Infinity; minY = Infinity; maxY = -Infinity;
      const acc = (x, y, z, pad) => {
        const [ux, uy] = rawUnit(x, y, z);
        if (ux - pad < minX) minX = ux - pad;
        if (ux + pad > maxX) maxX = ux + pad;
        if (uy - pad < minY) minY = uy - pad;
        if (uy + pad > maxY) maxY = uy + pad;
      };
      lay.l1.forEach(n => {
        const [wx, wy, wz] = l1WorldAt(n, rig);
        const l1Pad = (lay.l1.length > 9 && wy > 100) ? 46 : (((lay.l2.length > 200 || lay.l1.length > 9) && Math.abs(wy) > 100) ? 40 : 27);
        acc(wx, wy, wz, l1Pad);
      });
      lay.l2.forEach(n => acc(n.x3 * rig.l2Mul, n.y3, n.z3, 22));
      if (lay.domRimHeaders) {
        const extraSpecPad = (lay.layoutMode === 'spectrum' && lay.domRimHeaders.length > 7) ? 20 : 0;
        lay.domRimHeaders.forEach(h => {
          acc(h.x3 * rig.l2Mul, h.y3, h.z3, 22 + extraSpecPad);
          if (extraSpecPad > 0 && h.botY3 != null) acc(h.x3 * rig.l2Mul, h.botY3, h.z3, 18 + extraSpecPad);
        });
      }
      if (lay.specAxisHeaders) lay.specAxisHeaders.forEach(h => acc(h.x3 * rig.l2Mul, h.y3, h.z3, 22));
      const mDomsProj = (lay.doms && lay.doms.length) ? lay.doms.length : 5;
      const hubSpanProj = Math.min(
        LAYOUT_CFG.hub.maxHalfY,
        LAYOUT_CFG.hub.baseHalfY + Math.max(0, mDomsProj - 5) * LAYOUT_CFG.hub.extraPerDom,
      );
      const maxL2ZProj = lay.l2.length ? Math.max(...lay.l2.map(n => n.z3)) : 248;
      const hubOutGapProj = LAYOUT_CFG.hub.zOutGap + Math.max(0, mDomsProj - 5) * 12;
      const hubBaseZProj = Math.max(LAYOUT_CFG.hub.baseZ, maxL2ZProj + hubOutGapProj);
      [-1, -0.5, 0, 0.5, 1].forEach(u => {
        const hy = u * (hubSpanProj + 22);
        const drop = 16 * u * u;
        const hx = (244 - drop * 0.5) + rig.l3Shift;
        const hz = (hubBaseZProj - 18) - drop;
        acc(hx, hy, hz, 22);
        hubMinX = Math.min(hubMinX, rawUnit(hx, hy, hz)[0] - 22);
        if (W >= 560) acc((266 - drop * 0.5) + rig.l3Shift, hy, (hubBaseZProj + 28) - drop, 26);
      });
      acc(36 * rig.l2Mul, -244, -20, 16);
      acc(36 * rig.l2Mul, 244, -20, 16);
    }

    const hudBox = measureHudCanvasBox(W, H);
    const hudH = hudBox ? Math.max(0, H - hudBox[1]) : 0;
    const oursW = (lay && lay.l1.length) ? Math.max(104, textW(`${lay.l1[0].org}(기준)`, 600) + 20) : 104;
    const hubW = (lay && lay.doms && lay.doms.length)
      ? Math.min(180, Math.max(176, ...lay.doms.slice(0, 8).map(d => textW(d || '', 600) + 56)))
      : 176;
    const padL = W >= 920 ? oursW : (W >= 560 ? Math.max(74, Math.round(oursW * 0.71)) : 16);
    const padR = W >= 860 ? hubW : (W >= 620 ? 148 : (W >= 560 ? 112 : 20));
    const padT = W < 560 ? 20 : 36;
    const padB = W < 560
      ? Math.max(30, hudH > 0 ? Math.min(50, Math.round(hudH + 4)) : 34)
      : (hudH > 0 ? Math.max(44, Math.min(52, Math.round(hudH + (H < 460 ? 9 : 2)))) : (H < 460 ? 52 : 44));
    const availW = Math.max(160, W - padL - padR);
    const availH = Math.max(160, H - padT - padB);
    const spanX = Math.max(360, maxX - minX);
    const spanY = Math.max(280, maxY - minY);
    let fitScale = Math.min(availW / spanX, availH / spanY);
    const midUnitX = (minX + maxX) * 0.5;
    const midUnitY = (minY + maxY) * 0.5;
    const cx0 = padL + availW * 0.5;
    let cy0 = padT + availH * 0.5;
    if (lay && lay.l1.some(n => isDenseCrown(lay, n))) {
      const toPx = u => [cx0 + (u[0] - midUnitX) * fitScale, cy0 + (u[1] - midUnitY) * fitScale];
      const unitOf = n => { const w = l1WorldAt(n, rig); return rawUnit(w[0], w[1], w[2]); };
      const shiftsAt = view => crownShiftOf(lay, W, H, n => toPx(unitOf(n)), toPx([hubMinX, 0])[0] - 12, lay.l2.map(n => toPx(rawUnit(n.x3 * rig.l2Mul, n.y3, n.z3))), hudBox, view);
      const fitView = Object.assign(q => q, { z: 1 });
      // 이름표 공간이 부족하면 그림 전체를 여유가 있는 쪽으로 옮기고, 그래도 부족하면 배율을 조금 줄인다
      for (let pass = 0; pass < 3; pass++) {
        const { slack } = shiftsAt(fitView);
        const sN = slack.n ?? LAYOUT_CFG.label.freeSlack, sS = slack.s ?? LAYOUT_CFG.label.freeSlack;
        if (Math.min(sN, sS) >= 0) break;
        cy0 += (sS - sN) * 0.5;
        if (sN + sS < 0) fitScale *= Math.max(0.94, 1 + (sN + sS) / (H * 0.3));
      }
      const { shifts } = shiftsAt(Object.assign(q => [cx0 + (q[0] - cx0) * cam.zoom + cam.panX, cy0 + (q[1] - cy0) * cam.zoom + cam.panY], { z: cam.zoom }));
      // 화면 가로 방향의 월드 벡터는 (-sin yaw, 0, cos yaw)라 깊이와 높이가 바뀌지 않고, 세로는 y 만 옮긴다
      rig.l1Shifts = new Map();
      shifts.forEach(([dx, dy], slot) => {
        const k = fitScale * unitOf(lay.l1BySlot.get(slot))[3];
        rig.l1Shifts.set(slot, [-sy * dx / k, dy / (k * Math.max(0.5, cp)), cy * dx / k]);
      });
    }
    const baseScale = fitScale * cam.zoom;
    const cx = cx0 - midUnitX * baseScale + cam.panX;
    const cyScreen = cy0 - midUnitY * baseScale + cam.panY;
    tensor.lastScale = baseScale;
    tensor.lastProjMeta = { cx0, cy0, availW, availH, fitScale, midUnitX, midUnitY, padL, padR, padT, padB };

    return {
      frontness,
      rig,
      baseScale,
      cx,
      cyScreen,
      rawUnit,
      proj(x, y, z) {
        const [ux, uy, rz, k] = rawUnit(x, y, z);
        return {
          sx: cx + ux * baseScale,
          sy: cyScreen + uy * baseScale,
          rz,
          k: baseScale * k,
        };
      },
    };
  }

  function lerp(a, b, u) { return a + (b - a) * u; }
  function lerp3(a, b, u) { return [lerp(a[0], b[0], u), lerp(a[1], b[1], u), lerp(a[2], b[2], u)]; }

  function cubicAt2D(s0, s1, s2, s3, u) {
    const v = 1 - u;
    const b0 = v * v * v, b1 = 3 * v * v * u, b2 = 3 * v * u * u, b3 = u * u * u;
    return [
      b0 * s0.sx + b1 * s1.sx + b2 * s2.sx + b3 * s3.sx,
      b0 * s0.sy + b1 * s1.sy + b2 * s2.sy + b3 * s3.sy,
    ];
  }

  function cubicTan2D(s0, s1, s2, s3, u) {
    const v = 1 - u;
    const tx = 3 * v * v * (s1.sx - s0.sx) + 6 * v * u * (s2.sx - s1.sx) + 3 * u * u * (s3.sx - s2.sx);
    const ty = 3 * v * v * (s1.sy - s0.sy) + 6 * v * u * (s2.sy - s1.sy) + 3 * u * u * (s3.sy - s2.sy);
    const len = Math.hypot(tx, ty) || 1;
    return [tx / len, ty / len];
  }

  function drawSilkRibbon(ctx, s0, s1, s2, s3, wMid, colorStart, colorEnd, alpha, th, withSheen) {
    const N = 20;
    const leftPts = [];
    const rightPts = [];
    for (let i = 0; i <= N; i++) {
      const u = i / N;
      const [px, py] = cubicAt2D(s0, s1, s2, s3, u);
      const [tx, ty] = cubicTan2D(s0, s1, s2, s3, u);
      const nx = -ty, ny = tx;
      const hw = (0.35 + (wMid - 0.35) * Math.pow(Math.sin(Math.PI * u), 0.82)) * 0.5;
      leftPts.push([px + nx * hw, py + ny * hw]);
      rightPts.push([px - nx * hw, py - ny * hw]);
    }
    ctx.save();
    if (withSheen) {
      ctx.beginPath();
      ctx.moveTo(s0.sx, s0.sy);
      ctx.bezierCurveTo(s1.sx, s1.sy, s2.sx, s2.sy, s3.sx, s3.sy);
      ctx.strokeStyle = th.silkUnder;
      ctx.lineWidth = wMid + 1.8;
      ctx.lineCap = 'round';
      ctx.globalAlpha = alpha * 0.72;
      ctx.stroke();
    }

    ctx.beginPath();
    ctx.moveTo(leftPts[0][0], leftPts[0][1]);
    for (let i = 1; i <= N; i++) ctx.lineTo(leftPts[i][0], leftPts[i][1]);
    for (let i = N; i >= 0; i--) ctx.lineTo(rightPts[i][0], rightPts[i][1]);
    ctx.closePath();
    const grad = ctx.createLinearGradient(s0.sx, s0.sy, s3.sx, s3.sy);
    grad.addColorStop(0, colorStart);
    grad.addColorStop(1, colorEnd);
    ctx.fillStyle = grad;
    ctx.globalAlpha = alpha;
    ctx.fill();

    if (withSheen) {
      ctx.beginPath();
      ctx.moveTo(s0.sx, s0.sy);
      ctx.bezierCurveTo(s1.sx, s1.sy, s2.sx, s2.sy, s3.sx, s3.sy);
      ctx.strokeStyle = th.specSilk;
      ctx.lineWidth = Math.max(0.55, wMid * 0.24);
      ctx.globalAlpha = alpha * 0.65;
      ctx.stroke();
    }
    ctx.restore();
  }

  // 애니머스 4단 초콜릿 분수 캐스케이드 및 별자리 천체구 프레임
  function drawAstrolabeFramework(ctx, prj, lay, th) {
    ctx.save();
    const rig = prj.rig || evalDepthRig(cam.yaw, cam.pitch);
    const l2Mul = rig.l2Mul;
    const centerZ = lay.layoutMode === 'constellation' ? -12 : -20;
    const l2MaxAbsZ = lay.l2.length ? Math.max(220, ...lay.l2.map(n => Math.abs(n.z3 - centerZ))) : 244;
    const l2MaxAbsY = lay.l2.length ? Math.max(198, ...lay.l2.map(n => Math.abs(n.y3))) : 214;
    const outerRZ = lay.layoutMode === 'spectrum' ? Math.max(236, l2MaxAbsZ) : Math.max(248, l2MaxAbsZ + 8);
    const outerRY = Math.max(214, l2MaxAbsY + 8);
    const segs = 72;

    const cMid = prj.proj(32 * l2Mul, 0, centerZ);
    const domeGrad = ctx.createRadialGradient(cMid.sx, cMid.sy, 8, cMid.sx, cMid.sy, 210);
    domeGrad.addColorStop(0, th.domeGlow);
    domeGrad.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = domeGrad;
    ctx.beginPath();
    ctx.arc(cMid.sx, cMid.sy, 210, 0, Math.PI * 2);
    ctx.fill();

    if (lay.layoutMode === 'spectrum') {
      // 생손보 비교 모드: 보장 대분류 세로 열 레일 + 상(생보)/중(균형)/하(손보) 수평 편향 기준선
      ctx.save();
      const colZs = lay.specColZ || [-136, -54, 28, 110, 178];
      const zRng = lay.specZRange || [-184, 206];
      const bY = lay.specBandY || [-124, 0, 124];
      const railTopY = Math.min(-172, bY[0] - 42);
      const railBotY = Math.max(168, bY[2] + 42);
      colZs.forEach(cz => {
        ctx.beginPath();
        for (let i = 0; i <= 24; i++) {
          const y = lerp(railTopY, railBotY, i / 24);
          const p = prj.proj(18 * l2Mul, y, cz);
          if (i) ctx.lineTo(p.sx, p.sy); else ctx.moveTo(p.sx, p.sy);
        }
        ctx.strokeStyle = th.line;
        ctx.lineWidth = 0.95;
        ctx.stroke();
      });
      [
        [bY[0], th.lifeArc, [3, 4], 1.05],
        [bY[1], th.goldLine, [5, 3], 1.25],
        [bY[2], th.nonlifeArc, [3, 4], 1.05],
      ].forEach(([ay, strokeC, dashArr, lw]) => {
        ctx.beginPath();
        ctx.setLineDash(dashArr);
        for (let i = 0; i <= 28; i++) {
          const z = lerp(zRng[0], zRng[1], i / 28);
          const p = prj.proj(24 * l2Mul, ay, z);
          if (i) ctx.lineTo(p.sx, p.sy); else ctx.moveTo(p.sx, p.sy);
        }
        ctx.strokeStyle = strokeC;
        ctx.globalAlpha = ay === 0 ? 0.86 : 0.68;
        ctx.lineWidth = lw;
        ctx.stroke();
      });
      const onlyNodes = lay.l2.filter(n => n.cls === 'only');
      if (onlyNodes.length) {
        const oz = onlyNodes.reduce((s, n) => s + n.z3, 0) / onlyNodes.length;
        ctx.setLineDash([]);
        ctx.beginPath();
        for (let i = 0; i <= 20; i++) {
          const y = lerp(railTopY + 24, railBotY - 24, i / 20);
          const p = prj.proj(190 * l2Mul, y, oz);
          if (i) ctx.lineTo(p.sx, p.sy); else ctx.moveTo(p.sx, p.sy);
        }
        ctx.strokeStyle = th.goldLine;
        ctx.globalAlpha = 0.62;
        ctx.lineWidth = 1.4;
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
      ctx.setLineDash([]);
      ctx.restore();
    } else {
      // 천체구 외곽 버니어 눈금 링(하단 수조 외곽 기준 링)
      const rimBaseX = -146 * l2Mul;
      const outerPts = [];
      for (let i = 0; i <= segs; i++) {
        const a = (i / segs) * Math.PI * 2;
        const z = centerZ + Math.cos(a) * outerRZ;
        const y = Math.sin(a) * outerRY;
        outerPts.push(prj.proj(rimBaseX, y, z));
      }
      ctx.beginPath();
      outerPts.forEach((p, i) => (i ? ctx.lineTo(p.sx, p.sy) : ctx.moveTo(p.sx, p.sy)));
      ctx.strokeStyle = th.specRim;
      ctx.lineWidth = 1.7;
      ctx.stroke();
      ctx.strokeStyle = th.line2;
      ctx.lineWidth = 0.95;
      ctx.stroke();

      ctx.beginPath();
      for (let i = 0; i < segs; i++) {
        const a = (i / segs) * Math.PI * 2;
        const major = i % 6 === 0;
        const len = major ? 7.5 : 3.2;
        const z0 = centerZ + Math.cos(a) * outerRZ;
        const y0 = Math.sin(a) * outerRY;
        const z1 = centerZ + Math.cos(a) * (outerRZ + len);
        const y1 = Math.sin(a) * (outerRY + len);
        const p0 = prj.proj(rimBaseX, y0, z0);
        const p1 = prj.proj(rimBaseX, y1, z1);
        ctx.moveTo(p0.sx, p0.sy);
        ctx.lineTo(p1.sx, p1.sy);
      }
      ctx.strokeStyle = th.line2;
      ctx.lineWidth = 0.8;
      ctx.stroke();

      // 별자리 모드 전용: 대분류별 성좌 경계 채널 광선 + 서측 단독 보유 골드 포켓 아크
      if (lay.layoutMode === 'constellation' && lay.sectorWedges.length) {
        ctx.save();
        ctx.setLineDash([3, 5]);
        ctx.strokeStyle = th.sectorRay;
        ctx.lineWidth = 1.0;
        lay.sectorWedges.forEach(w => {
          [w.a0 - 0.065, w.a1 + 0.065].forEach(ang => {
            ctx.beginPath();
            for (let s = 0; s <= 12; s++) {
              const rr = lerp(38, outerRZ - 6, s / 12);
              const z = centerZ + Math.cos(ang) * rr;
              const y = Math.sin(ang) * (rr * 0.94);
              const p = prj.proj(domeSurfX(y, z) * l2Mul, y, z);
              if (s) ctx.lineTo(p.sx, p.sy); else ctx.moveTo(p.sx, p.sy);
            }
            ctx.stroke();
          });
        });
        if (lay.l2.some(n => n.cls === 'only')) {
          ctx.setLineDash([]);
          ctx.beginPath();
          for (let s = 0; s <= 24; s++) {
            const ang = lerp(Math.PI - 0.56, Math.PI + 0.56, s / 24);
            const z = centerZ + Math.cos(ang) * 196;
            const y = Math.sin(ang) * 184;
            const p = prj.proj(192 * l2Mul, y, z);
            if (s) ctx.lineTo(p.sx, p.sy); else ctx.moveTo(p.sx, p.sy);
          }
          ctx.strokeStyle = th.goldLine;
          ctx.globalAlpha = 0.65;
          ctx.lineWidth = 1.6;
          ctx.stroke();
          ctx.globalAlpha = 1;
        }
        ctx.restore();
      }
    }

    // 4단 깊이 단차 림 및 곡선 장식선(입체 및 측면 시점에서 단면 구조 가시화)
    if (l2Mul > 0.06) {
      ctx.save();
      const ringAlpha = 0.24 + 0.44 * rig.sideBloom;
      FOUNTAIN_RINGS.forEach(rg => {
        if (lay.layoutMode !== 'spectrum' && rg.tier === 0) return;
        ctx.beginPath();
        for (let i = 0; i <= 56; i++) {
          const a = (i / 56) * Math.PI * 2;
          const z = centerZ + Math.cos(a) * rg.rz;
          const y = Math.sin(a) * rg.ry;
          const p = prj.proj(rg.xRim * l2Mul, y, z);
          if (i) ctx.lineTo(p.sx, p.sy); else ctx.moveTo(p.sx, p.sy);
        }
        ctx.setLineDash(rg.tier === 3 ? [] : [3, 4]);
        ctx.strokeStyle = rg.tier === 3 ? th.goldLine : (rg.tier === 2 ? th.ink2 : th.line2);
        ctx.lineWidth = rg.tier === 3 ? 1.35 : 0.95;
        ctx.globalAlpha = rg.tier === 3 ? Math.min(0.82, ringAlpha + 0.14) : ringAlpha;
        ctx.stroke();
      });

      // 정점 스파우트에서 하단 수조까지 이어지는 8가닥 초콜릿 분수 캐스케이드 곡선 리브
      const ribAlpha = 0.16 + 0.42 * rig.sideBloom;
      ctx.setLineDash([2.5, 4]);
      ctx.lineWidth = 0.95;
      for (let k = 0; k < 8; k++) {
        const a = (k / 8) * Math.PI * 2;
        const ca = Math.cos(a), sa = Math.sin(a);
        ctx.beginPath();
        for (let s = 0; s <= 30; s++) {
          const u = s / 30;
          // u=0(정점 스파우트 x=+238, r=42) -> u=1(하단 수조 x=-186, r=242), 각 단마다 벨 곡선 굴곡 형성
          const stepWave = Math.sin(u * Math.PI * 3) * 11.5;
          const xRaw = lerp(238, -186, u) + stepWave * 0.55;
          const rZ = lerp(42, 242, Math.pow(u, 0.86)) + stepWave * 0.45;
          const rY = lerp(38, 212, Math.pow(u, 0.86)) + stepWave * 0.40;
          const p = prj.proj(xRaw * l2Mul, sa * rY, centerZ + ca * rZ);
          if (s) ctx.lineTo(p.sx, p.sy); else ctx.moveTo(p.sx, p.sy);
        }
        ctx.strokeStyle = k % 2 === 0 ? th.goldLine : th.line2;
        ctx.globalAlpha = k % 2 === 0 ? ribAlpha * 0.95 : ribAlpha * 0.78;
        ctx.stroke();
      }

      // 사선 및 측면 시점 전용 중앙 분수 스파인 축과 4단 눈금 마커
      if (rig.sideBloom > 0.12) {
        const spA = prj.proj(-204 * l2Mul, 0, centerZ);
        const spB = prj.proj(248 * l2Mul, 0, centerZ);
        ctx.setLineDash([4, 3]);
        ctx.beginPath();
        ctx.moveTo(spA.sx, spA.sy);
        ctx.lineTo(spB.sx, spB.sy);
        ctx.strokeStyle = th.goldLine;
        ctx.globalAlpha = 0.46 * rig.sideBloom;
        ctx.lineWidth = 1.15;
        ctx.stroke();
      }
      ctx.setLineDash([]);
      ctx.globalAlpha = 1;
      ctx.restore();
    }

    ctx.beginPath();
    ctx.moveTo(cMid.sx - 5, cMid.sy); ctx.lineTo(cMid.sx + 5, cMid.sy);
    ctx.moveTo(cMid.sx, cMid.sy - 5); ctx.lineTo(cMid.sx, cMid.sy + 5);
    ctx.strokeStyle = th.line2;
    ctx.lineWidth = 1;
    ctx.stroke();

    // L1 기관 자오선 곡면 궤도 가이드(실제 배치된 회사 좌표에서 연속 계산)
    if (lay.l1.length > 1) {
      ctx.save();
      const drawPeerTrack = peers => {
        if (peers.length < 2) return;
        const sorted = peers.slice().sort((a, b) => a.z3 - b.z3);
        ctx.beginPath();
        sorted.forEach((pNode, idx) => {
          const [wx, wy, wz] = l1WorldAt(pNode, rig);
          const p = prj.proj(wx, wy, wz);
          if (idx) ctx.lineTo(p.sx, p.sy); else ctx.moveTo(p.sx, p.sy);
        });
        ctx.strokeStyle = th.line2;
        ctx.lineWidth = 0.95;
        ctx.setLineDash([4, 4]);
        ctx.stroke();
        ctx.setLineDash([]);
      };
      const oursNd = lay.l1[0];
      const peersAll = lay.l1.slice(1);
      const north0 = peersAll.filter(n => n.y3 < 0 && n.trackIdx === 0);
      const north1 = peersAll.filter(n => n.y3 < 0 && n.trackIdx === 1);
      const south0 = peersAll.filter(n => n.y3 >= 0 && n.trackIdx === 0);
      const south1 = peersAll.filter(n => n.y3 >= 0 && n.trackIdx === 1);
      [north0, north1, south0, south1].forEach(arr => {
        if (arr.length >= 2) {
          drawPeerTrack(arr);
        } else if (arr.length === 1 && oursNd) {
          const [ox, oy, oz] = l1WorldAt(oursNd, rig);
          const [px, py, pz] = l1WorldAt(arr[0], rig);
          ctx.beginPath();
          for (let i = 0; i <= 28; i++) {
            const u = i / 28;
            const mx = lerp(ox, px, u);
            const mz = lerp(oz, pz, u);
            const my = lerp(oy, py, Math.sin(u * Math.PI * 0.5)) + Math.sin(u * Math.PI) * (py < 0 ? -24 : 24);
            const pt = prj.proj(mx, my, mz);
            if (i) ctx.lineTo(pt.sx, pt.sy); else ctx.moveTo(pt.sx, pt.sy);
          }
          ctx.strokeStyle = th.line2;
          ctx.lineWidth = 0.95;
          ctx.setLineDash([4, 4]);
          ctx.stroke();
          ctx.setLineDash([]);
        }
      });
      ctx.restore();
    }

    // L3 계보 자오선 곡면 아크(실제 L3 허브와 계보 좌표 범위에서 계산)
    const l3Ys = lay.l3.length ? lay.l3.map(n => n.y3) : [-170, 170];
    const arcMinY = Math.min(-170, ...l3Ys) - 16;
    const arcMaxY = Math.max(170, ...l3Ys) + 16;
    const arcHalfY = Math.max(170, Math.max(Math.abs(arcMinY), Math.abs(arcMaxY)) - 16);
    const arcBaseZ = lay.l3.length ? Math.max(...lay.l3.map(n => n.z3)) : LAYOUT_CFG.hub.baseZ;
    ctx.beginPath();
    for (let i = 0; i <= 32; i++) {
      const ry = lerp(arcMinY, arcMaxY, i / 32);
      const u = ry / arcHalfY;
      const hz = arcBaseZ - 24 * u * u;
      const hx = (250 - 14 * u * u) + rig.l3Shift;
      const p = prj.proj(hx, ry, hz);
      if (i) ctx.lineTo(p.sx, p.sy); else ctx.moveTo(p.sx, p.sy);
    }
    ctx.strokeStyle = th.specRim;
    ctx.lineWidth = 2.0;
    ctx.stroke();
    ctx.strokeStyle = th.line2;
    ctx.lineWidth = 1.0;
    ctx.stroke();
    ctx.restore();

    const pL1Head = lay.l1.length
      ? (() => {
        const p0w = l1WorldAt(lay.l1[0], rig);
        return prj.proj(p0w[0], lerp(-204, -238, prj.frontness), p0w[2] + 36);
      })()
      : prj.proj(-236 + rig.l1Shift, -196, -296);
    const pL2Head = prj.proj(32 * l2Mul, -outerRY - 22, centerZ);
    const pL3Head = prj.proj(250 + rig.l3Shift, arcMinY - 26, arcBaseZ - 14);
    return { L1: pL1Head, L2: pL2Head, L3: pL3Head };
  }

  function drawVennClusterHalos(ctx, prj, lay, fc, th) {
    if (lay.layoutMode !== 'venn') return [];
    const rig = prj.rig || evalDepthRig(cam.yaw, cam.pitch);
    const l2Mul = rig.l2Mul;
    const clusterAnchors = [];
    lay.clusters.forEach(cl => {
      const isGrpSel = state.selGroup === cl.key;
      const isGrpHov = tensor.hover && tensor.hover.kind === 'grp' && tensor.hover.key === cl.key;
      const hasKeep = fc.mode === 'none' || cl.members.some(si => fc.keepL2.has(si));
      const alpha = isGrpSel || isGrpHov ? 1 : hasKeep ? 0.92 : 0.22;

      const ringPts = [];
      const N = 36;
      let topPt = null;
      const dishX = cl.x3 * l2Mul;
      for (let i = 0; i <= N; i++) {
        const a = (i / N) * Math.PI * 2;
        const z = cl.z + Math.cos(a) * cl.R;
        const y = cl.y + Math.sin(a) * cl.R;
        const p = prj.proj(dishX, y, z);
        ringPts.push(p);
        if (!topPt || p.sy < topPt.sy) topPt = p;
      }
      const cPt = prj.proj(dishX, cl.y, cl.z);

      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      ringPts.forEach((p, i) => (i ? ctx.lineTo(p.sx, p.sy) : ctx.moveTo(p.sx, p.sy)));
      ctx.closePath();

      if (cl.cls === 'only') {
        ctx.fillStyle = th.goldSoft;
        ctx.fill();
        ctx.strokeStyle = isGrpSel || isGrpHov ? th.red : th.goldLine;
        ctx.lineWidth = isGrpSel || isGrpHov ? 2.0 : 1.35;
        ctx.stroke();
      } else if (cl.cls === 'peer') {
        ctx.fillStyle = th.redSoft;
        ctx.fill();
        ctx.setLineDash(isGrpSel ? [] : [6, 3.8]);
        ctx.strokeStyle = isGrpSel || isGrpHov ? th.redHi : th.red;
        ctx.lineWidth = isGrpSel || isGrpHov ? 2.1 : 1.4;
        ctx.stroke();
        ctx.setLineDash([]);
      } else {
        ctx.fillStyle = th.sharedDish;
        ctx.fill();
        ctx.strokeStyle = th.specRim;
        ctx.lineWidth = 2.0;
        ctx.stroke();
        ctx.strokeStyle = isGrpSel || isGrpHov ? th.red : th.ink2;
        ctx.lineWidth = isGrpSel || isGrpHov ? 2.0 : 1.1;
        ctx.stroke();
      }

      for (let k = 0; k < 4; k++) {
        const a = (k * Math.PI) * 0.5 + (cl.cls === 'peer' ? Math.PI * 0.25 : 0);
        const z0 = cl.z + Math.cos(a) * (cl.R - 2.5), y0 = cl.y + Math.sin(a) * (cl.R - 2.5);
        const z1 = cl.z + Math.cos(a) * (cl.R + 3.2), y1 = cl.y + Math.sin(a) * (cl.R + 3.2);
        const q0 = prj.proj(dishX, y0, z0);
        const q1 = prj.proj(dishX, y1, z1);
        ctx.beginPath();
        ctx.moveTo(q0.sx, q0.sy);
        ctx.lineTo(q1.sx, q1.sy);
        ctx.strokeStyle = cl.cls === 'only' ? th.goldLine : cl.cls === 'peer' ? th.red : th.ink1;
        ctx.lineWidth = 1.1;
        ctx.stroke();
      }
      ctx.restore();

      cl.sx = cPt.sx;
      cl.sy = cPt.sy;
      cl.topX = topPt ? topPt.sx : cPt.sx;
      cl.topY = topPt ? topPt.sy : cPt.sy - 20;
      cl.sr = Math.max(14, Math.hypot(ringPts[0].sx - cPt.sx, ringPts[0].sy - cPt.sy));
      clusterAnchors.push(cl);
    });
    return clusterAnchors;
  }

  // 주얼리 성좌 표준담보 노드 렌더링(생손보 양반구 코로나 링 게이지 + 광학 스템 + 패싯 보석 기호)
  function drawStarJewel(ctx, prj, nd, th, alpha, isSel, isHov, isFltOn, showCorona) {
    const x0 = nd._xBase;
    const x1 = nd._xTip;
    const base = prj.proj(x0, nd._y3, nd._z3);
    const tip = prj.proj(x1, nd._y3, nd._z3);
    const kScale = Math.max(0.80, Math.min(1.16, tip.k));
    const narrowOverview = tensor.W < 580 && cam.zoom < 1.35 && !isSel && !isHov && !isFltOn;
    const compactCanvas = tensor.W < 780 && cam.zoom <= 1.15;
    const nL2Cur = (tensor.lay && tensor.lay.l2) ? tensor.lay.l2.length : 0;
    const nOrgsCur = (tensor.lay && tensor.lay.l1) ? tensor.lay.l1.length : 0;
    const uScaleFit = Math.min(1, (tensor.lastScale || 1.1) / 1.15, (tensor.H || 600) / 520);
    const stdDensMul = ((nL2Cur > 185 || nOrgsCur > 8) && !isSel && !isHov)
      ? Math.max(0.64, Math.min(1, Math.sqrt(185 / Math.max(185, nL2Cur)) * Math.sqrt(8 / Math.max(8, nOrgsCur)) * Math.pow(uScaleFit, 0.45)))
      : 1;
    const rawSr = narrowOverview
      ? Math.max(2.4, Math.min(3.6, nd.baseR * 0.56 * kScale * Math.max(0.92, cam.zoom)))
      : showCorona
        ? (compactCanvas ? Math.max(3.3, Math.min(4.8, nd.baseR * 0.70 * kScale)) : Math.max(4.0, Math.min(6.4, nd.baseR * 0.84 * kScale)))
        : Math.max(4.6, Math.min(8.2, nd.baseR * kScale));
    const sr = rawSr * stdDensMul;

    ctx.save();
    ctx.globalAlpha = alpha;

    const stemDist = Math.hypot(tip.sx - base.sx, tip.sy - base.sy);
    if (stemDist > 2.0 && !narrowOverview) {
      ctx.beginPath();
      ctx.arc(base.sx, base.sy, 1.25, 0, Math.PI * 2);
      ctx.fillStyle = th.line2;
      ctx.fill();

      ctx.beginPath();
      ctx.moveTo(base.sx, base.sy);
      ctx.lineTo(tip.sx, tip.sy);
      ctx.strokeStyle = nd.role === 'gold' ? th.goldLine : nd.role === 'red' ? th.red : th.line2;
      ctx.globalAlpha = alpha * (isSel || isHov ? 0.90 : 0.42);
      ctx.lineWidth = isSel || isHov ? 1.4 : 0.8;
      ctx.stroke();
      ctx.globalAlpha = alpha;
    }

    if (nd.wait && !narrowOverview) {
      ctx.save();
      ctx.beginPath();
      ctx.arc(tip.sx, tip.sy, sr + 3.6, 0, Math.PI * 2);
      ctx.setLineDash([2.2, 2.2]);
      ctx.strokeStyle = th.ink1;
      ctx.globalAlpha = alpha * 0.68;
      ctx.lineWidth = 1.0;
      ctx.stroke();
      ctx.restore();
    }

    // 생손보 양반구 코로나 보유율 호(미선택 시 섬세한 세선 광륜, 확대 및 포커스 시 선명 게이지)
    if (showCorona && !narrowOverview && nd.nPeer >= 2 && (nd.nLifePeers > 0 || nd.nNonlifePeers > 0)) {
      const hi = isSel || isHov || isFltOn || cam.zoom > 1.28;
      const cr = sr + (compactCanvas ? 1.55 : 1.9);
      const topA0 = -Math.PI * 0.88, topSpan = Math.PI * 0.76;
      const botA0 = Math.PI * 0.88, botSpan = Math.PI * 0.76;

      ctx.save();
      ctx.lineCap = 'round';
      ctx.lineWidth = hi ? 1.25 : 0.95;
      ctx.strokeStyle = th.line2;
      ctx.globalAlpha = alpha * (hi ? 0.30 : 0.16);
      if (nd.nLifePeers > 0) {
        ctx.beginPath();
        ctx.arc(tip.sx, tip.sy, cr, topA0, topA0 + topSpan);
        ctx.stroke();
      }
      if (nd.nNonlifePeers > 0) {
        ctx.beginPath();
        ctx.arc(tip.sx, tip.sy, cr, Math.PI * 0.12, Math.PI * 0.88);
        ctx.stroke();
      }

      ctx.globalAlpha = alpha * (hi ? 0.94 : 0.56);
      ctx.lineWidth = hi ? 1.6 : 1.15;
      if (nd.lifeRatio > 0) {
        ctx.beginPath();
        ctx.arc(tip.sx, tip.sy, cr, topA0, topA0 + topSpan * Math.min(1, nd.lifeRatio));
        ctx.strokeStyle = th.lifeArc;
        ctx.stroke();
      }
      if (nd.nonlifeRatio > 0) {
        ctx.beginPath();
        ctx.arc(tip.sx, tip.sy, cr, botA0 - botSpan * Math.min(1, nd.nonlifeRatio), botA0);
        ctx.strokeStyle = nd.cls === 'peer' ? th.redHi : th.nonlifeArc;
        ctx.stroke();
      }
      ctx.restore();
    }

    if (nd.role === 'gold') {
      ctx.beginPath();
      ctx.arc(tip.sx, tip.sy, sr + 0.9, 0, Math.PI * 2);
      ctx.fillStyle = isSel ? th.red : th.panelT;
      ctx.fill();
      ctx.strokeStyle = isSel ? '#FFFFFF' : th.goldLine;
      ctx.lineWidth = isSel || isHov || isFltOn ? 2.0 : 1.25;
      ctx.stroke();

      const dr = sr * 0.78;
      ctx.beginPath();
      ctx.moveTo(tip.sx, tip.sy - dr);
      ctx.lineTo(tip.sx + dr * 0.34, tip.sy - dr * 0.34);
      ctx.lineTo(tip.sx + dr, tip.sy);
      ctx.lineTo(tip.sx + dr * 0.34, tip.sy + dr * 0.34);
      ctx.lineTo(tip.sx, tip.sy + dr);
      ctx.lineTo(tip.sx - dr * 0.34, tip.sy + dr * 0.34);
      ctx.lineTo(tip.sx - dr, tip.sy);
      ctx.lineTo(tip.sx - dr * 0.34, tip.sy - dr * 0.34);
      ctx.closePath();
      ctx.fillStyle = isSel ? '#FFFFFF' : th.gold;
      ctx.fill();
      ctx.strokeStyle = isSel ? th.red : th.goldLine;
      ctx.lineWidth = 0.85;
      ctx.stroke();
    } else if (nd.role === 'red') {
      ctx.beginPath();
      ctx.arc(tip.sx, tip.sy, sr, 0, Math.PI * 2);
      ctx.fillStyle = isSel ? th.red : th.panelT;
      ctx.fill();
      ctx.strokeStyle = isSel ? '#FFFFFF' : th.red;
      ctx.globalAlpha = alpha * (isSel || isHov || isFltOn ? 1 : 0.76);
      ctx.lineWidth = isSel || isHov || isFltOn ? 1.9 : 1.1;
      ctx.stroke();
      ctx.globalAlpha = alpha;

      const dr = sr * 0.62;
      ctx.beginPath();
      ctx.moveTo(tip.sx, tip.sy - dr);
      ctx.lineTo(tip.sx + dr, tip.sy);
      ctx.lineTo(tip.sx, tip.sy + dr);
      ctx.lineTo(tip.sx - dr, tip.sy);
      ctx.closePath();
      ctx.fillStyle = isSel ? '#FFFFFF' : th.redHi;
      ctx.fill();

      if (nd.marks.includes('ours-wide') || nd.marks.includes('ours-part')) {
        const px = tip.sx + sr * 0.74, py = tip.sy - sr * 0.74;
        ctx.beginPath();
        ctx.arc(px, py, 2.3, 0, Math.PI * 2);
        ctx.fillStyle = th.gold;
        ctx.fill();
        ctx.strokeStyle = th.ink0;
        ctx.lineWidth = 0.85;
        ctx.stroke();
      }
    } else if (nd.role === 'worse') {
      ctx.beginPath();
      ctx.arc(tip.sx, tip.sy, sr, 0, Math.PI * 2);
      ctx.fillStyle = isSel ? th.red : th.worse;
      ctx.fill();
      ctx.strokeStyle = isSel ? '#FFFFFF' : th.ink0;
      ctx.lineWidth = isSel || isHov || isFltOn ? 1.9 : 1.15;
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(tip.sx, tip.sy, sr * 0.34, 0, Math.PI * 2);
      ctx.fillStyle = '#FFFFFF';
      ctx.fill();
    } else {
      ctx.beginPath();
      ctx.arc(tip.sx, tip.sy, sr, 0, Math.PI * 2);
      ctx.fillStyle = isSel ? th.red : th.panelT;
      ctx.fill();
      ctx.strokeStyle = isSel ? '#FFFFFF' : th.ink1;
      ctx.globalAlpha = alpha * (isSel || isHov || isFltOn ? 1 : 0.78);
      ctx.lineWidth = isSel || isHov || isFltOn ? 1.9 : 1.08;
      ctx.stroke();
      ctx.globalAlpha = alpha;

      ctx.beginPath();
      ctx.arc(tip.sx, tip.sy, sr * 0.36, 0, Math.PI * 2);
      ctx.fillStyle = isSel ? '#FFFFFF' : th.ink0;
      ctx.fill();
    }

    if (isSel || isHov || isFltOn) {
      const rr = sr + (isSel ? 5.6 : 4.2);
      ctx.strokeStyle = isSel ? th.red : th.ink0;
      ctx.lineWidth = isSel ? 1.9 : 1.5;
      for (let k = 0; k < 4; k++) {
        const a = Math.PI * 0.25 + k * Math.PI * 0.5;
        const xA = tip.sx + Math.cos(a) * (rr - 1.5), yA = tip.sy + Math.sin(a) * (rr - 1.5);
        const xB = tip.sx + Math.cos(a) * (rr + 2.8), yB = tip.sy + Math.sin(a) * (rr + 2.8);
        ctx.beginPath();
        ctx.moveTo(xA, yA);
        ctx.lineTo(xB, yB);
        ctx.stroke();
      }
    }
    ctx.restore();

    return {
      sx: tip.sx,
      sy: tip.sy,
      tipX: tip.sx,
      tipY: tip.sy,
      sr: Math.max(5.2 * stdDensMul, sr + (showCorona ? (compactCanvas ? 1.65 : 2.1) : 1.5) * stdDensMul),
      rz: tip.rz,
    };
  }

  // L1 기관 종형 육각 스테이션 크레스트(L2 원형 별과 즉각 구분되는 입체 배지 기호)
  function drawHexPath(ctx, cx, cy, rad, rot = -Math.PI * 0.5) {
    ctx.beginPath();
    for (let i = 0; i < 6; i++) {
      const a = rot + (i * Math.PI) / 3;
      const px = cx + Math.cos(a) * rad;
      const py = cy + Math.sin(a) * rad;
      if (i) ctx.lineTo(px, py); else ctx.moveTo(px, py);
    }
    ctx.closePath();
  }

  function drawL1Emblem(ctx, nd, th, alpha, isSel, isHov) {
    const r = nd.sr;
    ctx.save();
    ctx.globalAlpha = alpha;
    if (nd.slot === 0) {
      // 우체국 기준극: 이중 육각 골드 크레스트 + 나침반 눈금 + 적색 코어
      ctx.beginPath();
      ctx.arc(nd.sx, nd.sy, r + 5.5, 0, Math.PI * 2);
      ctx.fillStyle = th.goldSoft;
      ctx.fill();

      drawHexPath(ctx, nd.sx, nd.sy, r + 3.2, 0);
      ctx.strokeStyle = isSel || isHov ? th.red : th.goldLine;
      ctx.lineWidth = isSel || isHov ? 2.4 : 1.7;
      ctx.stroke();

      drawHexPath(ctx, nd.sx, nd.sy, r, 0);
      ctx.fillStyle = isSel ? th.red : th.panelT;
      ctx.fill();
      ctx.strokeStyle = isSel ? '#FFFFFF' : th.goldLine;
      ctx.lineWidth = 1.5;
      ctx.stroke();

      for (let i = 0; i < 4; i++) {
        const a = (i * Math.PI) * 0.5;
        ctx.beginPath();
        ctx.moveTo(nd.sx + Math.cos(a) * (r + 3.2), nd.sy + Math.sin(a) * (r + 3.2));
        ctx.lineTo(nd.sx + Math.cos(a) * (r + 6.4), nd.sy + Math.sin(a) * (r + 6.4));
        ctx.strokeStyle = isSel || isHov ? th.red : th.goldLine;
        ctx.lineWidth = 1.3;
        ctx.stroke();
      }

      const cr = 5.0;
      ctx.beginPath();
      ctx.moveTo(nd.sx, nd.sy - cr);
      ctx.lineTo(nd.sx + cr, nd.sy);
      ctx.lineTo(nd.sx, nd.sy + cr);
      ctx.lineTo(nd.sx - cr, nd.sy);
      ctx.closePath();
      ctx.fillStyle = isSel ? '#FFFFFF' : th.red;
      ctx.fill();
    } else {
      // 비교 타사: 업권 컬러 이중 베벨 육각 스테이션 배지
      const secCol = nd.sec === 'life' ? th.lifeArc : th.nonlifeArc;
      if (isSel || isHov) {
        ctx.beginPath();
        ctx.arc(nd.sx, nd.sy, r + 4.5, 0, Math.PI * 2);
        ctx.fillStyle = th.redSoft;
        ctx.fill();
      }

      drawHexPath(ctx, nd.sx, nd.sy, r + 2.0, -Math.PI / 6);
      ctx.fillStyle = isSel ? th.red : th.panelT;
      ctx.fill();
      ctx.strokeStyle = isSel || isHov ? th.red : secCol;
      ctx.lineWidth = isSel || isHov ? 2.4 : 1.95;
      ctx.stroke();

      drawHexPath(ctx, nd.sx, nd.sy, r * 0.62, -Math.PI / 6);
      ctx.fillStyle = isSel ? '#FFFFFF' : secCol;
      ctx.globalAlpha = alpha * (isSel ? 0.95 : 0.24);
      ctx.fill();
      ctx.globalAlpha = alpha;
      ctx.strokeStyle = isSel ? '#FFFFFF' : secCol;
      ctx.lineWidth = 1.05;
      ctx.stroke();

      // 내부 방향성 셰브론 코어(클릭 가능한 기관 노드임을 암시)
      const cw = Math.max(2.3, r * 0.30);
      ctx.beginPath();
      ctx.moveTo(nd.sx - cw * 0.55, nd.sy - cw);
      ctx.lineTo(nd.sx + cw * 0.65, nd.sy);
      ctx.lineTo(nd.sx - cw * 0.55, nd.sy + cw);
      ctx.strokeStyle = isSel ? th.red : (isHov ? th.red : th.ink0);
      ctx.lineWidth = 1.45;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.stroke();
    }
    ctx.restore();
  }

  function computeTensorFocus(g, lay) {
    const hov = tensor.hover;
    const selStd = lay.activeStd;
    const selNode = state.selNode;
    const selGroup = state.selGroup;
    const flt = filterSetOf(lay.sc, lay.jd);

    const keepL1 = new Set();
    const keepL2 = new Set();
    const keepL3 = new Set();
    let mode = 'none';

    const focusStd = hov && hov.kind === 'std' ? hov.si : selStd;
    const focusGrp = hov && hov.kind === 'grp' ? hov.key : selGroup;
    const focusL1Slot = hov && hov.kind === 'l1' ? hov.slot
      : (selNode != null && g.N[selNode] && g.N[selNode].k === NK['종형'] ? (lay.l1.find(x => x.vi === selNode) || {}).slot : null);
    const focusHubDom = hov && (hov.kind === 'l3Hub' || hov.kind === 'domHead') ? hov.dom : null;
    const focusSecHub = hov && hov.kind === 'secHub' ? hov.sec : null;
    const focusL3Ni = hov && hov.kind === 'l3Node' ? hov.ni
      : (selNode != null && g.N[selNode] && (g.N[selNode].k === NK['특약'] || g.N[selNode].k === NK['급부']) ? selNode : null);

    if (focusSecHub != null && selStd != null) {
      mode = 'secHub';
      keepL2.add(selStd);
      lay.l3.forEach(n => {
        if (n.sec === focusSecHub) {
          keepL3.add(n.id);
          (n.slots || []).forEach(s => keepL1.add(s));
        }
      });
    } else if (focusL3Ni != null && selStd != null) {
      mode = 'l3child';
      keepL2.add(selStd);
      lay.l3.forEach(n => {
        if (n.ni === focusL3Ni) {
          keepL3.add(n.id);
          keepL1.add(n.slot);
          lay.l3Intra.forEach(ed => {
            if (ed.ri === focusL3Ni || ed.bi === focusL3Ni) {
              keepL3.add(g.N[ed.ri].id);
              keepL3.add(g.N[ed.bi].id);
            }
          });
        }
      });
    } else if (focusStd != null) {
      mode = 'std';
      keepL2.add(focusStd);
      const it = lay.sc.info.get(focusStd);
      if (it) it.slots.forEach(s => keepL1.add(s));
      netRelEdges(g, lay.sc, focusStd).forEach(({ other }) => keepL2.add(other));
      evidenceEdges(g, lay.sc, lay.jd, focusStd).forEach(e => { keepL2.add(e.s); keepL2.add(e.t); });
      if (lay.l3Mode === 'chain' && lay.activeStd === focusStd) {
        lay.l3.forEach(n => keepL3.add(n.id));
      } else {
        const d = domOf(g, focusStd);
        keepL3.add('HUB:' + d);
      }
    } else if (focusGrp) {
      mode = 'grp';
      const cl = lay.clusterByKey.get(focusGrp);
      if (cl) {
        cl.members.forEach(si => {
          keepL2.add(si);
          const it = lay.sc.info.get(si);
          if (it) {
            it.slots.forEach(s => keepL1.add(s));
            keepL3.add('HUB:' + it.dom);
          }
        });
      }
    } else if (focusL1Slot != null) {
      mode = 'l1';
      keepL1.add(focusL1Slot);
      const domHit = new Set();
      lay.l2.forEach(nd => {
        if (nd.slots.includes(focusL1Slot)) {
          keepL2.add(nd.si);
          domHit.add(nd.dom);
        }
      });
      domHit.forEach(d => keepL3.add('HUB:' + d));
    } else if (focusHubDom != null) {
      mode = 'dom';
      keepL3.add('HUB:' + focusHubDom);
      lay.l2.forEach(nd => {
        if (nd.dom === focusHubDom) {
          keepL2.add(nd.si);
          nd.slots.forEach(s => keepL1.add(s));
        }
      });
    } else if (flt && flt.size) {
      mode = 'flt';
      flt.forEach(si => {
        keepL2.add(si);
        const it = lay.sc.info.get(si);
        if (it) {
          it.slots.forEach(s => keepL1.add(s));
          keepL3.add('HUB:' + it.dom);
        }
      });
    } else if (state.mobGapOnly && isPortraitGraph()) {
      const gapSet = new Set();
      lay.l2.forEach(nd => {
        const jp = lay.jd && lay.jd.per ? lay.jd.per.get(nd.si) : null;
        const hasWorse = !!(jp && jp.cov && jp.cov.pv && jp.cov.pv.some(x => x.v && x.v.kind === 'worse'));
        const multiPeerMiss = nd.cls === 'peer' && (nd.nPeer <= 1 || nd.kp >= Math.max(2, Math.ceil(nd.nPeer * 0.5)));
        if (nd.cls === 'only' || multiPeerMiss || hasWorse) {
          gapSet.add(nd.si);
          keepL2.add(nd.si);
          const it = lay.sc.info.get(nd.si);
          if (it) {
            it.slots.forEach(s => keepL1.add(s));
            keepL3.add('HUB:' + it.dom);
          }
        }
      });
      if (gapSet.size) {
        mode = 'flt';
        return { mode, keepL1, keepL2, keepL3, flt: gapSet, focusStd, focusGrp, focusL1Slot, focusHubDom, focusSecHub, focusL3Ni };
      }
    }

    return { mode, keepL1, keepL2, keepL3, flt, focusStd, focusGrp, focusL1Slot, focusHubDom, focusSecHub, focusL3Ni };
  }

  // 라벨 충돌 검사(겹침 0건 및 여유 여백 보장)
  const boxOv = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
  const boxCircleOv = (b, c) => {
    const cx = Math.max(b[0], Math.min(c[0], b[2]));
    const cy = Math.max(b[1], Math.min(c[1], b[3]));
    const dx = c[0] - cx, dy = c[1] - cy;
    return dx * dx + dy * dy < c[2] * c[2];
  };
  const obsHit = (b, o) => (o.circle ? boxCircleOv(b, o.circle) : boxOv(b, o.box));

  function tryPlaceCanvasLabel(placed, nodeObstacles, W, H, cands, ownKey, marginX = 6, marginY = 4, leaderSegs = null) {
    for (let i = 0; i < cands.length; i++) {
      const b = cands[i];
      if (b[0] < 3 || b[1] < 3 || b[2] > W - 3 || b[3] > H - 3) continue;
      if (placed.some(q => (b[0] - marginX) < q[2] && (q[0] - marginX) < b[2] && (b[1] - marginY) < q[3] && (q[1] - marginY) < b[3])) continue;
      if (nodeObstacles.some(o => o.key !== ownKey && obsHit(b, o))) continue;
      if (leaderSegs && leaderSegs.length && leaderSegs.some(s => segBox([s[0], s[1]], [s[2], s[3]], b))) continue;
      placed.push(b);
      return b;
    }
    return null;
  }

  function candsAroundPoint(sx, sy, sr, w, h, preferSide) {
    const pad = sr + 5;
    const right = [sx + pad, sy - h / 2, sx + pad + w, sy + h / 2];
    const left = [sx - pad - w, sy - h / 2, sx - pad, sy + h / 2];
    const top = [sx - w / 2, sy - pad - h, sx + w / 2, sy - pad];
    const bot = [sx - w / 2, sy + pad, sx + w / 2, sy + pad + h];
    const tr = [sx + pad * 0.72, sy - pad * 0.72 - h, sx + pad * 0.72 + w, sy - pad * 0.72];
    const tl = [sx - pad * 0.72 - w, sy - pad * 0.72 - h, sx - pad * 0.72, sy - pad * 0.72];
    const br = [sx + pad * 0.72, sy + pad * 0.72, sx + pad * 0.72 + w, sy + pad * 0.72 + h];
    const bl = [sx - pad * 0.72 - w, sy + pad * 0.72, sx - pad * 0.72, sy + pad * 0.72 + h];
    if (preferSide === 'left') return [left, tl, bl, top, bot, right];
    if (preferSide === 'right') return [right, tr, br, top, bot, left];
    if (preferSide === 'top') return [top, tr, tl, right, left, bot];
    if (preferSide === 'bot') return [bot, br, bl, right, left, top];
    return [right, left, top, bot, tr, tl, br, bl];
  }

  function drawAnimusLabel(ctx, box, lines, th, opts = {}) {
    const [x0, y0, x1, y1] = box;
    const w = x1 - x0, h = y1 - y0;
    ctx.save();

    if (opts.sel || opts.chip) {
      ctx.fillStyle = th.glassReadout;
      ctx.fillRect(x0, y0, w, h);
      ctx.fillStyle = 'rgba(255,255,255,0.85)';
      ctx.fillRect(x0, y0, w, 1.5);
      const accentColor = opts.sel ? th.red : opts.gold ? th.goldLine : opts.red ? th.red : th.ink0;
      ctx.fillStyle = accentColor;
      ctx.fillRect(x0, y0, 2.6, h);
      ctx.strokeStyle = th.line2;
      ctx.lineWidth = 0.8;
      if (opts.dashed) ctx.setLineDash([4, 2.5]);
      ctx.strokeRect(x0, y0, w, h);
      ctx.setLineDash([]);
    } else if (opts.grpPill) {
      ctx.fillStyle = th.grpChipFill;
      ctx.fillRect(x0, y0, w, h);
      ctx.fillStyle = opts.gold ? th.goldLine : opts.red ? th.red : th.ink1;
      ctx.fillRect(x0, y0, w, 1.6);
      ctx.strokeStyle = th.line;
      ctx.lineWidth = 0.75;
      if (opts.dashed) ctx.setLineDash([4, 2.5]);
      ctx.strokeRect(x0, y0, w, h);
      ctx.setLineDash([]);
    } else if (opts.underbar) {
      ctx.beginPath();
      ctx.moveTo(x0 + 2, y1 - 1);
      ctx.lineTo(x1 - 2, y1 - 1);
      ctx.strokeStyle = opts.gold ? th.goldLine : opts.red ? th.red : th.line2;
      if (opts.dashed) ctx.setLineDash([4, 2.5]);
      ctx.lineWidth = 1.1;
      ctx.stroke();
      ctx.setLineDash([]);
    }

    const padX = (opts.sel || opts.chip) ? 7 : 4;
    const lh = 15.5;
    ctx.textBaseline = 'middle';
    ctx.lineJoin = 'round';
    ctx.miterLimit = 2;

    lines.forEach((ln, idx) => {
      const weight = idx === 0 && (opts.bold !== false) ? 600 : 400;
      ctx.font = `${weight} ${NET_FS}px ${th.fontKo}`;
      const ty = y0 + 9.5 + idx * lh;
      const tx = opts.align === 'center' ? (x0 + x1) * 0.5 : x0 + padX;
      ctx.textAlign = opts.align === 'center' ? 'center' : 'left';

      if (!opts.sel && !opts.chip && !opts.grpPill) {
        ctx.strokeStyle = th.haloStroke;
        ctx.lineWidth = 3.8;
        ctx.strokeText(ln, tx, ty);
      }
      ctx.fillStyle = idx === 0
        ? (opts.red ? th.redText : th.ink0)
        : th.ink1;
      ctx.fillText(ln, tx, ty);
    });
    ctx.restore();
  }

  // 메인 3D 다중 스케일 별자리 및 아스트롤라베 프레임 렌더링
  function drawTensorFrame(now) {
    const canvas = tensor.canvas;
    const ctx = tensor.ctx2d;
    const lay = tensor.lay;
    if (!canvas || !ctx || !lay) return;
    const g = ensureGraph();
    const W = tensor.W, H = tensor.H;
    const th = readThemeTokens();
    const prj = makeProjector(W, H, lay);
    const beta = cam.beta;
    const isConstOrSpec = lay.layoutMode !== 'venn';
    const showCorona = usePrevalenceBins(lay.sc.nPeer) || isConstOrSpec;

    let morphU = 1;
    if (tensor.prevPos && tensor.morphDur > 0) {
      const el = (now || performance.now()) - tensor.morphStart;
      if (el < tensor.morphDur) {
        const u = Math.max(0, Math.min(1, el / tensor.morphDur));
        morphU = u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
      } else {
        tensor.prevPos = null;
        tensor.morphDur = 0;
      }
    }

    ctx.clearRect(0, 0, W, H);

    const fc = computeTensorFocus(g, lay);
    const fzSpot = fc.mode === 'none' ? tensor.focusZone : null;
    const zoneMul = (zk) => {
      if (!fzSpot || fzSpot === zk) return 1;
      if (fzSpot === 'l1') return zk === 'l2' ? 0.38 : 0.26;
      if (fzSpot === 'l2') return zk === 'l1' ? 0.34 : 0.28;
      return zk === 'l2' ? 0.38 : 0.26;
    };

    // 1. 아스트롤라베 궤도 눈금 링 및 교집합 성좌 디쉬
    const layerHeads = drawAstrolabeFramework(ctx, prj, lay, th);
    const clusterHalos = drawVennClusterHalos(ctx, prj, lay, fc, th);

    // 2. 광섬유 경로 투영 및 실크 트렁크 번들(별자리/스펙트럼 미선택 시 헤어볼을 완전 억제하고 기준극 황금 가이드만 유지)
    const rig = prj.rig || evalDepthRig(cam.yaw, cam.pitch);
    const l2Mul = rig.l2Mul;
    const activeL12 = [];
    const activeL23 = [];

    if (beta > 0.15) {
      lay.trunksL12.forEach(trk => {
        if (isConstOrSpec && fc.mode === 'none' && trk.slot !== 0 && fzSpot !== 'l1') return;
        const isTrkAct = fc.mode === 'none'
          || (fc.mode === 'grp' && fc.focusGrp === trk.group)
          || (fc.mode === 'l1' && fc.focusL1Slot === trk.slot)
          || (fc.mode === 'std' && trk.sis.includes(fc.focusStd) && fc.keepL1.has(trk.slot))
          || (fc.mode === 'secHub' && trk.sis.includes(lay.activeStd) && fc.keepL1.has(trk.slot))
          || ((fc.mode === 'dom' || fc.mode === 'flt') && trk.sis.some(si => fc.keepL2.has(si)) && fc.keepL1.has(trk.slot));
        if (isConstOrSpec && !isTrkAct) return;
        const nd1 = lay.l1BySlot.get(trk.slot);
        const p0w = nd1 ? l1WorldAt(nd1, rig) : [trk.p0[0] + rig.l1Shift, trk.p0[1], trk.p0[2]];
        const p3x = trk.p3[0] * l2Mul;
        const dy1 = (p0w[1] - trk.p0[1]) * 0.65, dz1 = (p0w[2] - trk.p0[2]) * 0.65;
        const s0 = prj.proj(p0w[0], p0w[1], p0w[2]);
        const sc1 = prj.proj(lerp(p0w[0], p3x, 0.42) + 14 * l2Mul, trk.c1[1] + dy1, trk.c1[2] + dz1);
        const sc2 = prj.proj(p3x + 8 * l2Mul, trk.c2[1], trk.c2[2]);
        const s3 = prj.proj(p3x, trk.p3[1], trk.p3[2]);
        const wMid = (1.6 + Math.min(3.0, Math.sqrt(trk.count) * 0.72)) * beta;
        const cStart = trk.slot === 0 ? th.goldLine : (trk.cls === 'peer' ? th.red : th.ink1);
        const cEnd = trk.cls === 'only' ? th.gold : (trk.cls === 'peer' ? th.redHi : th.slate);
        const alphaBase = fc.mode === 'none'
          ? (isConstOrSpec ? (trk.cls === 'only' ? 0.44 : (fzSpot === 'l1' ? 0.34 : 0.22)) : 0.54) * beta
          : isTrkAct ? 0.84 * beta : 0.04 * beta;
        const alpha = alphaBase * (fzSpot ? (fzSpot === 'l1' ? 1 : 0.35) : 1);
        drawSilkRibbon(ctx, s0, sc1, sc2, s3, wMid, cStart, cEnd, alpha, th, (isTrkAct && fc.mode !== 'none') || !isConstOrSpec || fzSpot === 'l1');
      });
    }

    const narrowMob = W < 680;
    const narrowOverview = narrowMob && cam.zoom < 1.35;
    tensor.lastNarrowOverview = narrowOverview;

    const drawBgFilaments = !isConstOrSpec && !usePrevalenceBins(lay.sc.nPeer) && !narrowOverview;
    const bgFilamentAlpha = fc.mode === 'none'
      ? (beta > 0.5 ? 0.10 : 0.22)
      : 0.03;

    ctx.save();
    ctx.lineWidth = beta > 0.5 ? 0.8 : 1.05;
    ctx.strokeStyle = th.ink2;
    ctx.globalAlpha = bgFilamentAlpha;
    ctx.beginPath();
    lay.fibersL12.forEach(fb => {
      const isAct = fc.mode !== 'none' && fc.keepL1.has(fb.slot) && fc.keepL2.has(fb.si)
        && (fc.mode !== 'std' || fb.si === fc.focusStd)
        && (fc.mode !== 'secHub' || fb.si === lay.activeStd)
        && (fc.mode !== 'l3child' || fb.si === lay.activeStd);
      const nd1 = lay.l1BySlot.get(fb.slot);
      const p0w = nd1 ? l1WorldAt(nd1, rig) : [fb.p0[0] + rig.l1Shift, fb.p0[1], fb.p0[2]];
      const p3x = fb.p3[0] * l2Mul;
      const dy1 = (p0w[1] - fb.p0[1]) * 0.65, dz1 = (p0w[2] - fb.p0[2]) * 0.65;
      const c1 = lerp3(fb.i1, fb.s1, beta);
      const c2 = lerp3(fb.i2, fb.s2, beta);
      fb.s0 = prj.proj(p0w[0], p0w[1], p0w[2]);
      fb.sc1 = prj.proj(lerp(p0w[0], p3x, 0.40) + 12 * l2Mul, c1[1] + dy1, c1[2] + dz1);
      fb.sc2 = prj.proj(lerp(p0w[0], p3x, 0.80) + 8 * l2Mul, c2[1], c2[2]);
      fb.s3 = prj.proj(p3x, fb.p3[1], fb.p3[2]);
      if (isAct) { activeL12.push(fb); return; }
      if (drawBgFilaments) {
        ctx.moveTo(fb.s0.sx, fb.s0.sy);
        ctx.bezierCurveTo(fb.sc1.sx, fb.sc1.sy, fb.sc2.sx, fb.sc2.sy, fb.s3.sx, fb.s3.sy);
      }
    });
    lay.fibersL23.forEach(fb => {
      const isAct = fb.active
        ? (fc.mode === 'secHub' ? fb.sec === fc.focusSecHub : (fc.mode !== 'l3child' || (fb.ri === fc.focusL3Ni || fb.bi === fc.focusL3Ni)))
        : (fc.mode !== 'none' && fc.keepL2.has(fb.si) && fc.keepL3.has('HUB:' + fb.hubDom));
      const p0x = fb.p0[0] * l2Mul;
      const p3x = fb.p3[0] + rig.l3Shift;
      const c1 = lerp3(fb.i1, fb.s1, beta);
      const c2 = lerp3(fb.i2, fb.s2, beta);
      fb.s0 = prj.proj(p0x, fb.p0[1], fb.p0[2]);
      fb.sc1 = prj.proj(lerp(p0x, p3x, 0.40) + 10 * l2Mul, c1[1], c1[2]);
      fb.sc2 = prj.proj(lerp(p0x, p3x, 0.76), c2[1], c2[2]);
      fb.s3 = prj.proj(p3x, fb.p3[1], fb.p3[2]);
      if (isAct) { activeL23.push(fb); return; }
      if (drawBgFilaments) {
        ctx.moveTo(fb.s0.sx, fb.s0.sy);
        ctx.bezierCurveTo(fb.sc1.sx, fb.sc1.sy, fb.sc2.sx, fb.sc2.sy, fb.s3.sx, fb.s3.sy);
      }
    });
    if (drawBgFilaments) ctx.stroke();
    ctx.restore();

    // 별자리/스펙트럼 미선택 시 동측 대분류 허브로 이어지는 은은한 성좌 가이드선 표시
    if (isConstOrSpec && fc.mode === 'none' && lay.l3Mode === 'hubs') {
      ctx.save();
      lay.l3.forEach(hub => {
        const rimH = lay.domRimHeaders.find(h => h.dom === hub.dom);
        if (!rimH) return;
        const rx = rimH.x3 * l2Mul;
        const hx = hub.x3 + rig.l3Shift;
        const pA = prj.proj(rx, rimH.y3, rimH.z3);
        const pB = prj.proj(hx, hub.y3, hub.z3);
        const pM = prj.proj(lerp(rx, hx, 0.5) + 10 * l2Mul, lerp(rimH.y3, hub.y3, 0.5), lerp(rimH.z3, hub.z3, 0.5));
        ctx.beginPath();
        ctx.moveTo(pA.sx, pA.sy);
        ctx.quadraticCurveTo(pM.sx, pM.sy, pB.sx, pB.sy);
        ctx.setLineDash([3, 4]);
        ctx.strokeStyle = th.line2;
        ctx.globalAlpha = 0.55;
        ctx.lineWidth = 0.95;
        ctx.stroke();
      });
      ctx.restore();
    }

    // 3. 상시 가시화 천문 별자리 온톨로지 선(포함과 통합 32개 관계를 또렷한 성좌 라인으로 표현)
    const focusRelSet = new Set();
    const activeRelEdges = [];
    if (fc.focusStd != null) {
      netRelEdges(g, lay.sc, fc.focusStd).forEach(({ e }) => { if (!focusRelSet.has(e.i)) { focusRelSet.add(e.i); activeRelEdges.push(e); } });
      evidenceEdges(g, lay.sc, lay.jd, fc.focusStd).forEach(e => { if (!focusRelSet.has(e.i)) { focusRelSet.add(e.i); activeRelEdges.push(e); } });
    }
    tensor.lastRelArcs = [];
    const ambientRelArcs = [];

    ctx.save();
    lay.allRelEdges.forEach(e => {
      if (focusRelSet.has(e.i)) return;
      const a = lay.l2BySi.get(e.s), b = lay.l2BySi.get(e.t);
      if (!a || !b) return;
      const dist = Math.hypot(a.y3 - b.y3, a.z3 - b.z3);
      const lift = isConstOrSpec ? (18 + dist * 0.11) : (34 + dist * 0.16);
      const ax = a.x3 * l2Mul, bx = b.x3 * l2Mul;
      const archX = Math.max(ax, bx) + lift * Math.max(0.18, l2Mul);
      const s0 = prj.proj(ax, a.y3, a.z3);
      const s3 = prj.proj(bx, b.y3, b.z3);
      const sc1 = prj.proj(archX, lerp(a.y3, b.y3, 0.32), lerp(a.z3, b.z3, 0.32));
      const sc2 = prj.proj(archX, lerp(a.y3, b.y3, 0.68), lerp(a.z3, b.z3, 0.68));
      const isRelHighlight = (fc.mode === 'flt' && state.filter === 'f:rel' && (fc.keepL2.has(e.s) || fc.keepL2.has(e.t)))
        || state.selEdge === 'e:' + e.i;
      const crossOursPeer = (a.ours && !b.ours) || (!a.ours && b.ours);
      const isUni = e.p['관계'] === '통합';

      if ((fc.mode === 'none' && !narrowOverview) || isRelHighlight) {
        ctx.beginPath();
        ctx.moveTo(s0.sx, s0.sy);
        ctx.bezierCurveTo(sc1.sx, sc1.sy, sc2.sx, sc2.sy, s3.sx, s3.sy);
        ctx.strokeStyle = th.silkUnder;
        ctx.lineWidth = isRelHighlight ? 3.4 : 2.4;
        ctx.globalAlpha = isRelHighlight ? 0.65 : 0.42;
        ctx.stroke();
      }

      ctx.beginPath();
      ctx.moveTo(s0.sx, s0.sy);
      ctx.bezierCurveTo(sc1.sx, sc1.sy, sc2.sx, sc2.sy, s3.sx, s3.sy);
      ctx.setLineDash(isUni ? [2, 3.4] : (isConstOrSpec ? [] : [5.5, 3.2]));
      ctx.lineCap = 'round';
      ctx.lineWidth = isRelHighlight ? 2.1 : narrowOverview ? 0.85 : (isConstOrSpec ? 1.35 : 1.25);
      ctx.strokeStyle = state.selEdge === 'e:' + e.i
        ? th.red
        : isRelHighlight
          ? th.goldLine
          : crossOursPeer ? (isConstOrSpec ? th.constGold : th.goldLine) : (isConstOrSpec ? th.constLine : th.ink1);
      ctx.globalAlpha = state.selEdge === 'e:' + e.i ? 0.96 : isRelHighlight ? 0.90 : (fc.mode === 'none' ? (narrowOverview ? 0.16 : (isConstOrSpec ? 0.82 : 0.48)) : 0.10);
      ctx.stroke();
      ctx.setLineDash([]);

      if ((fc.mode === 'none' && !narrowOverview) || isRelHighlight) {
        const [mx, my] = cubicAt2D(s0, sc1, sc2, s3, 0.5);
        ctx.beginPath();
        ctx.moveTo(mx, my - 2.2); ctx.lineTo(mx + 2.2, my); ctx.lineTo(mx, my + 2.2); ctx.lineTo(mx - 2.2, my);
        ctx.closePath();
        ctx.fillStyle = crossOursPeer || isRelHighlight ? th.gold : th.ink1;
        ctx.globalAlpha = isRelHighlight ? 0.92 : 0.55;
        ctx.fill();
      }

      ambientRelArcs.push({ eIdx: e.i, s0, sc1, sc2, s3 });
    });
    ctx.restore();

    // 4. L1, L2, L3 모든 노드를 깊이(rz) 순으로 정렬해 그리기
    const drawables = [];
    const rc = LAYOUT_CFG.l1Radius;
    const peerSrMob = Math.max(rc.peerMobMin, Math.min(rc.peerMobMax, rc.peerMobBase - lay.l1.length * rc.peerMobSlope));
    const peerSrDesk = Math.max(rc.peerDeskMin, Math.min(rc.peerDeskMax, rc.peerDeskBase - lay.l1.length * rc.peerDeskSlope));
    lay.l1.forEach(nd => {
      const [wx, wy, wz] = l1WorldAt(nd, rig);
      const p = prj.proj(wx, wy, wz);
      nd._wx = wx; nd._wy = wy; nd._wz = wz;
      nd.sx = p.sx; nd.sy = p.sy; nd.rz = p.rz;
      nd.sr = W < 580
        ? (nd.slot === 0 ? rc.oursMob : peerSrMob)
        : (nd.slot === 0 ? rc.oursDesk : peerSrDesk);
      drawables.push({ kind: 'l1', nd, rz: p.rz });
    });
    lay.l2.forEach(nd => {
      let y3 = nd.y3, z3 = nd.z3, xBase = nd.xBase, xTip = nd.x3;
      if (morphU < 1 && tensor.prevPos && tensor.prevPos.has(nd.id)) {
        const pv = tensor.prevPos.get(nd.id);
        y3 = lerp(pv.y3, nd.y3, morphU);
        z3 = lerp(pv.z3, nd.z3, morphU);
        xBase = lerp(pv.xBase ?? pv.xTip, nd.xBase, morphU);
        xTip = lerp(pv.xTip, nd.x3, morphU);
      }
      nd._y3 = y3; nd._z3 = z3;
      nd._xTip = xTip * l2Mul;
      nd._xBase = xBase * l2Mul;
      const p = prj.proj(nd._xTip, y3, z3);
      nd.rz = p.rz;
      drawables.push({ kind: 'l2', nd, rz: p.rz });
    });
    let hubMaxSr = Infinity;
    if (lay.l3Mode === 'hubs' && lay.l3.length > 5) {
      let minHubGap = Infinity;
      const hubPts = lay.l3.map(h => prj.proj(h.x3 + rig.l3Shift, h.y3, h.z3));
      for (let i = 0; i < hubPts.length; i++) {
        for (let j = i + 1; j < hubPts.length; j++) {
          const hd = Math.hypot(hubPts[i].sx - hubPts[j].sx, hubPts[i].sy - hubPts[j].sy);
          if (hd < minHubGap) minHubGap = hd;
        }
      }
      if (Number.isFinite(minHubGap)) hubMaxSr = Math.max(4.8, minHubGap * 0.44);
    }
    lay.l3.forEach(nd => {
      const wx = nd.x3 + rig.l3Shift;
      const p = prj.proj(wx, nd.y3, nd.z3);
      nd._wx = wx;
      nd.sx = p.sx; nd.sy = p.sy; nd.rz = p.rz;
      const baseHubSr = W < 580
        ? (nd.kind === 'hub' || nd.kind === 'secHub' ? 7.2 : nd.kind === 'rider' ? 5.8 : 5.0)
        : (nd.kind === 'hub' || nd.kind === 'secHub' ? 9.6 : nd.kind === 'rider' ? 7.2 : 6.2);
      nd.sr = (nd.kind === 'hub') ? Math.min(hubMaxSr, baseHubSr) : baseHubSr;
      drawables.push({ kind: 'l3', nd, rz: p.rz });
    });
    drawables.sort((a, b) => b.rz - a.rz);

    drawables.forEach(item => {
      const nd = item.nd;
      if (item.kind === 'l2') {
        const isSel = lay.activeStd === nd.si && state.selNode == null;
        const isHov = tensor.hover && tensor.hover.kind === 'std' && tensor.hover.si === nd.si;
        const isKeep = fc.mode === 'none' || fc.keepL2.has(nd.si);
        const isFltOn = !!(fc.flt && fc.flt.has(nd.si));
        const baseAlpha = isSel || isHov ? 1 : isKeep ? 0.96 : (narrowMob && state.mobGapOnly ? 0.08 : 0.18);
        const alpha = isSel || isHov ? 1 : baseAlpha * zoneMul('l2');
        const res = drawStarJewel(ctx, prj, nd, th, alpha, isSel, isHov, isFltOn || (lay.activeStd === nd.si), showCorona);
        nd.sx = res.sx; nd.sy = res.sy; nd.tipX = res.tipX; nd.tipY = res.tipY; nd.sr = res.sr;
      } else if (item.kind === 'l1') {
        const isSel = state.selNode === nd.vi;
        const isHov = tensor.hover && tensor.hover.kind === 'l1' && tensor.hover.slot === nd.slot;
        const isKeep = fc.mode === 'none' || fc.keepL1.has(nd.slot);
        const baseAlpha = isSel || isHov ? 1 : isKeep ? 0.96 : 0.22;
        const alpha = isSel || isHov ? 1 : baseAlpha * zoneMul('l1');
        drawL1Emblem(ctx, nd, th, alpha, isSel, isHov);
      } else {
        const isSel = (nd.ni != null && state.selNode === nd.ni)
          || (nd.kind === 'hub' && state.filter === 'dom:' + nd.dom)
          || (nd.kind === 'secHub' && nd.expanded);
        const isHov = tensor.hover && ((nd.kind === 'hub' && tensor.hover.kind === 'l3Hub' && tensor.hover.dom === nd.dom)
          || (nd.kind === 'secHub' && tensor.hover.kind === 'secHub' && tensor.hover.sec === nd.sec)
          || (nd.ni != null && tensor.hover.kind === 'l3Node' && tensor.hover.ni === nd.ni)
          || ((nd.kind === 'more' || nd.kind === 'secMore') && tensor.hover.kind === 'l3More' && tensor.hover.id === nd.id));
        const isKeep = fc.mode === 'none' || fc.keepL3.has(nd.id);
        const emptyHubMul = (nd.kind === 'hub' && nd.stdCount === 0) ? 0.44 : 1;
        ctx.save();
        const baseAlpha = (isSel || isHov ? 1 : isKeep ? 0.96 : 0.24) * emptyHubMul;
        ctx.globalAlpha = isSel || isHov ? 1 : baseAlpha * zoneMul('l3');
        const r = nd.sr;
        if (nd.kind === 'hub' || nd.kind === 'secHub') {
          ctx.beginPath();
          ctx.moveTo(nd.sx, nd.sy - r);
          ctx.lineTo(nd.sx + r, nd.sy);
          ctx.lineTo(nd.sx, nd.sy + r);
          ctx.lineTo(nd.sx - r, nd.sy);
          ctx.closePath();
          ctx.fillStyle = isSel ? th.red : th.panelT;
          ctx.fill();
          const strokeC = isSel || isHov
            ? th.red
            : (nd.kind === 'secHub' ? (nd.sec === 'life' ? th.lifeArc : th.nonlifeArc) : th.ink0);
          ctx.lineWidth = isSel || isHov ? 2.1 : 1.65;
          ctx.strokeStyle = strokeC;
          ctx.stroke();

          ctx.beginPath();
          ctx.arc(nd.sx, nd.sy, 2.3, 0, Math.PI * 2);
          ctx.fillStyle = isSel ? '#FFFFFF' : strokeC;
          ctx.fill();
        } else if (nd.kind === 'rider') {
          ctx.beginPath();
          ctx.moveTo(nd.sx, nd.sy - r);
          ctx.lineTo(nd.sx + r, nd.sy);
          ctx.lineTo(nd.sx, nd.sy + r);
          ctx.lineTo(nd.sx - r, nd.sy);
          ctx.closePath();
          ctx.fillStyle = isSel ? th.red : th.panelT;
          ctx.fill();
          ctx.lineWidth = isSel || isHov ? 2.1 : (nd.slot === 0 ? 1.9 : 1.3);
          ctx.strokeStyle = isSel || isHov ? th.red : (nd.slot === 0 ? th.goldLine : th.ink0);
          ctx.stroke();
        } else if (nd.kind === 'ben') {
          ctx.beginPath();
          ctx.arc(nd.sx, nd.sy, r, 0, Math.PI * 2);
          ctx.fillStyle = isSel ? th.red : th.fog1;
          ctx.fill();
          if (nd.rec) ctx.setLineDash([2.5, 2]);
          ctx.lineWidth = isSel || isHov ? 2.0 : 1.3;
          ctx.strokeStyle = isSel || isHov ? th.red : th.ink0;
          ctx.stroke();
        } else {
          ctx.fillStyle = th.panelT;
          ctx.fillRect(nd.sx - 16, nd.sy - 8, 32, 16);
          ctx.setLineDash([2.5, 2]);
          ctx.strokeStyle = isHov ? th.red : th.ink1;
          ctx.strokeRect(nd.sx - 16, nd.sy - 8, 32, 16);
        }
        ctx.restore();
      }
    });

    // 5. 점등 실크 스트랜드(활성 L1->L2->L3) 및 선택 담보 온톨로지 아치 + 혜성 광자 펄스
    ctx.save();
    activeL12.forEach(fb => {
      const isEdgeSel = state.selEdge === 'e:' + fb.eIdx;
      const isOurs = fb.slot === 0;
      const colA = isEdgeSel ? th.redHi : isOurs ? th.goldLine : (fb.sec === 'life' ? th.lifeArc : (fb.role === 'red' ? th.red : th.nonlifeArc));
      const colB = isEdgeSel ? th.redHi : isOurs ? th.gold : (fb.role === 'red' ? th.redHi : th.slate);
      drawSilkRibbon(ctx, fb.s0, fb.sc1, fb.sc2, fb.s3, isEdgeSel ? 3.2 : isOurs ? 2.3 : 1.65, colA, colB, 0.88, th, true);
    });

    activeL23.forEach(fb => {
      const isEdgeSel = fb.eIdx >= 0 && state.selEdge === 'e:' + fb.eIdx;
      if (fb.dashed) {
        ctx.beginPath();
        ctx.moveTo(fb.s0.sx, fb.s0.sy);
        ctx.bezierCurveTo(fb.sc1.sx, fb.sc1.sy, fb.sc2.sx, fb.sc2.sy, fb.s3.sx, fb.s3.sy);
        ctx.setLineDash([4, 3]);
        ctx.lineWidth = isEdgeSel ? 2.8 : 1.7;
        ctx.strokeStyle = isEdgeSel ? th.redHi : (fb.slot === 0 ? th.goldLine : th.ink0);
        ctx.globalAlpha = 0.88;
        ctx.stroke();
        ctx.setLineDash([]);
      } else {
        const colA = isEdgeSel ? th.redHi : (fb.slot === 0 ? th.goldLine : (fb.sec === 'life' ? th.lifeArc : (fb.sec === 'nonlife' ? th.nonlifeArc : th.ink0)));
        const colB = isEdgeSel ? th.redHi : (fb.slot === 0 ? th.gold : (fb.role === 'red' ? th.redHi : th.slate));
        drawSilkRibbon(ctx, fb.s0, fb.sc1, fb.sc2, fb.s3, isEdgeSel ? 3.0 : (fb.slot === 0 ? 2.2 : 1.75), colA, colB, 0.88, th, true);
      }
    });

    lay.l3Intra.forEach(ed => {
      const p0x = ed.p0[0] + rig.l3Shift;
      const p3x = ed.p3[0] + rig.l3Shift;
      const s0 = prj.proj(p0x, ed.p0[1], ed.p0[2]);
      const s3 = prj.proj(p3x, ed.p3[1], ed.p3[2]);
      const mid = prj.proj(p0x + 10, (ed.p0[1] + ed.p3[1]) * 0.5, (ed.p0[2] + ed.p3[2]) * 0.5);
      ed.s0 = s0; ed.sm = mid; ed.s3 = s3;
      const isAct = fc.mode !== 'l3child' || ed.ri === fc.focusL3Ni || ed.bi === fc.focusL3Ni;
      ctx.beginPath();
      ctx.moveTo(s0.sx, s0.sy);
      ctx.quadraticCurveTo(mid.sx, mid.sy, s3.sx, s3.sy);
      ctx.setLineDash(ed.rec ? [3, 2.5] : []);
      ctx.lineWidth = isAct ? 1.65 : 1.0;
      ctx.strokeStyle = ed.slot === 0 ? th.goldLine : th.ink1;
      ctx.globalAlpha = isAct ? 0.90 : 0.22;
      ctx.stroke();
      ctx.setLineDash([]);
    });

    activeRelEdges.forEach(e => {
      const a = lay.l2BySi.get(e.s), b = lay.l2BySi.get(e.t);
      if (!a || !b) return;
      const dist = Math.hypot(a._y3 - b._y3, a._z3 - b._z3);
      const archX = Math.max(a._xTip, b._xTip) + (24 + dist * 0.12) * Math.max(0.20, l2Mul);
      const s0 = prj.proj(a._xTip, a._y3, a._z3);
      const s3 = prj.proj(b._xTip, b._y3, b._z3);
      const sc1 = prj.proj(archX, lerp(a._y3, b._y3, 0.33), lerp(a._z3, b._z3, 0.33));
      const sc2 = prj.proj(archX, lerp(a._y3, b._y3, 0.67), lerp(a._z3, b._z3, 0.67));
      const isUni = e.p['관계'] === '통합';
      ctx.beginPath();
      ctx.moveTo(s0.sx, s0.sy);
      ctx.bezierCurveTo(sc1.sx, sc1.sy, sc2.sx, sc2.sy, s3.sx, s3.sy);
      ctx.strokeStyle = th.silkUnder;
      ctx.lineWidth = 4.2;
      ctx.globalAlpha = 0.78;
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(s0.sx, s0.sy);
      ctx.bezierCurveTo(sc1.sx, sc1.sy, sc2.sx, sc2.sy, s3.sx, s3.sy);
      ctx.setLineDash(isUni ? [2, 3.5] : [6, 3.5]);
      ctx.lineCap = 'round';
      ctx.lineWidth = state.selEdge === 'e:' + e.i ? 2.9 : 2.1;
      ctx.strokeStyle = state.selEdge === 'e:' + e.i ? th.red : th.redHi;
      ctx.globalAlpha = 0.96;
      ctx.stroke();
      ctx.setLineDash([]);

      const [mx, my] = cubicAt2D(s0, sc1, sc2, s3, 0.5);
      ctx.beginPath();
      ctx.moveTo(mx, my - 3.4); ctx.lineTo(mx + 3.4, my); ctx.lineTo(mx, my + 3.4); ctx.lineTo(mx - 3.4, my);
      ctx.closePath();
      ctx.fillStyle = th.gold;
      ctx.fill();
      ctx.strokeStyle = th.ink0;
      ctx.lineWidth = 0.9;
      ctx.stroke();

      tensor.lastRelArcs.push({ eIdx: e.i, s0, sc1, sc2, s3 });
    });
    tensor.ambientRelArcs = ambientRelArcs;

    const motionMode = document.documentElement.dataset.motion || 'on';
    if (motionMode === 'on' && (activeL12.length || activeL23.length) && (lay.activeStd != null || state.selNode != null || state.selGroup || tensor.hover)) {
      const tNow = now || performance.now();
      const drawComet = (fb, u, isGold) => {
        const u0 = Math.max(0, u - 0.065);
        const [x0, y0] = cubicAt2D(fb.s0, fb.sc1, fb.sc2, fb.s3, u0);
        const [x1, y1] = cubicAt2D(fb.s0, fb.sc1, fb.sc2, fb.s3, u);
        const cg = ctx.createLinearGradient(x0, y0, x1, y1);
        cg.addColorStop(0, 'rgba(255,255,255,0)');
        cg.addColorStop(1, isGold ? th.gold : th.redHi);
        ctx.beginPath();
        ctx.moveTo(x0, y0);
        ctx.lineTo(x1, y1);
        ctx.strokeStyle = cg;
        ctx.lineWidth = 2.4;
        ctx.lineCap = 'round';
        ctx.globalAlpha = 0.92;
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(x1, y1, 2.2, 0, Math.PI * 2);
        ctx.fillStyle = '#FFFFFF';
        ctx.fill();
      };
      activeL12.slice(0, 22).forEach((fb, idx) => {
        drawComet(fb, ((tNow * 0.00048) + idx * 0.13) % 1, fb.slot === 0);
      });
      activeL23.slice(0, 22).forEach((fb, idx) => {
        drawComet(fb, ((tNow * 0.00048) + 0.45 + idx * 0.11) % 1, fb.slot === 0);
      });
    }
    ctx.restore();

    if (tensor.kbCursor) {
      const kn = findNodeByCursor(lay, tensor.kbCursor);
      if (kn) {
        ctx.save();
        ctx.strokeStyle = th.ink0;
        ctx.lineWidth = 1.8;
        ctx.setLineDash([3, 2]);
        ctx.beginPath();
        ctx.arc(kn.sx, kn.sy, kn.sr + 5, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      }
    }

    // 6. 절제형 고가독성 타이포그래피 예산 및 무겹침 우선순위 배치
    const placed = [];
    const drawnLabels = [];
    const drawnHeaders = [];
    const leaderSegs = [];
    const nodeObs = [];
    const allCircleObs = [];
    lay.l1.forEach(n => {
      nodeObs.push({ key: 'l1:' + n.id, box: [n.sx - n.sr - 1.2, n.sy - n.sr - 1.2, n.sx + n.sr + 1.2, n.sy + n.sr + 1.2], circle: [n.sx, n.sy, n.sr + 0.4] });
      allCircleObs.push({ key: 'l1:' + n.id, sx: n.sx, sy: n.sy, sr: n.sr + 0.4 });
    });
    lay.l2.forEach(n => {
      if (lay.l3Mode === 'chain' && fc.mode !== 'none' && !fc.keepL2.has(n.si)) return;
      nodeObs.push({ key: 'l2:' + n.id, box: [n.sx - n.sr - 0.6, n.sy - n.sr - 0.6, n.sx + n.sr + 0.6, n.sy + n.sr + 0.6], circle: [n.sx, n.sy, Math.max(0.5, n.sr - 0.4)] });
      allCircleObs.push({ key: 'l2:' + n.id, sx: n.sx, sy: n.sy, sr: n.sr + 0.2 });
    });
    lay.l3.forEach(n => {
      nodeObs.push({ key: 'l3:' + n.id, box: [n.sx - n.sr - 1.2, n.sy - n.sr - 1.2, n.sx + n.sr + 1.2, n.sy + n.sr + 1.2] });
      allCircleObs.push({ key: 'l3:' + n.id, sx: n.sx, sy: n.sy, sr: n.sr + 0.4 });
    });

    const hudGuardBox = measureHudCanvasBox(W, H);
    if (hudGuardBox) placed.push([hudGuardBox[0], hudGuardBox[1] + 0.8, hudGuardBox[2], hudGuardBox[3]]);

    // 생손보 비교 열 머리를 다시 배치할 수 있게, 그 구간에서는 그리기를 미뤘다가 배치가 끝난 뒤 한 번에 그린다
    let deferredLabelDraws = null;
    const pushLabel = (type, forId, lines, cands, ownKey, styleOpts = {}, headerMeta = null, marginX = 6, marginY = 4) => {
      const b = tryPlaceCanvasLabel(placed, nodeObs, W, H, cands, ownKey, marginX, marginY, leaderSegs);
      if (!b) return null;
      if (deferredLabelDraws) deferredLabelDraws.push([b, lines, styleOpts]);
      else drawAnimusLabel(ctx, b, lines, th, styleOpts);
      const rec = { type, for: forId, text: lines.join(' | '), box: b.map(f1), fs: NET_FS };
      if (headerMeta) Object.assign(rec, headerMeta);
      drawnLabels.push(rec);
      if (headerMeta) drawnHeaders.push(rec);
      return b;
    };

    const gapToL1Node = (b, n) => {
      const bx0 = f1(b[0]), by0 = f1(b[1]), bx1 = f1(b[2]), by1 = f1(b[3]);
      const nx = f1(n.sx), ny = f1(n.sy), nr = f1(n.sr);
      const dx = Math.max(bx0 - nx, 0, nx - bx1);
      const dy = Math.max(by0 - ny, 0, ny - by1);
      return Math.max(0, Math.hypot(dx, dy) - nr);
    };

    const isNearestOwnL1 = (b, nd) => {
      const own = gapToL1Node(b, nd);
      return lay.l1.every(o => o.id === nd.id || own <= gapToL1Node(b, o) - LAYOUT_CFG.label.nearMargin);
    };

    const northPeersOn = lay.l1.filter(n => n.slot > 0 && n.y3 < 0 && isNodeOnScreen(n.sx, n.sy, W, H)).sort((a, b) => a.sx - b.sx);
    const southPeersOn = lay.l1.filter(n => n.slot > 0 && n.y3 >= 0 && isNodeOnScreen(n.sx, n.sy, W, H)).sort((a, b) => a.sx - b.sx);
    const medSxOf = arr => {
      if (!arr.length) return W * 0.45;
      return (arr[Math.floor((arr.length - 1) * 0.5)].sx + arr[Math.ceil((arr.length - 1) * 0.5)].sx) * 0.5;
    };
    const northMedSx = medSxOf(northPeersOn);
    const southMedSx = medSxOf(southPeersOn);

    const buildNearL1Cands = (nd, w, h) => {
      const out = [];
      const crownArr = nd.y3 < 0 ? northPeersOn : southPeersOn;
      const refMedSx = nd.y3 < 0 ? northMedSx : southMedSx;
      const isRightSide = nd.sx >= refMedSx;
      const isOuterLeftEdge = nd.slot > 0 && crownArr.length >= 3 && crownArr[0].id === nd.id;
      const isOuterRightEdge = nd.slot > 0 && crownArr.length >= 3 && crownArr[crownArr.length - 1].id === nd.id;
      const oursTightLeft = nd.slot === 0 && (W < 580 || nd.sx - nd.sr - w < 6);
      const baseAng = nd.slot === 0
        ? (oursTightLeft ? 0 : Math.PI)
        : (nd.y3 < 0 ? -Math.PI * 0.5 : Math.PI * 0.5);
      const slides = isOuterLeftEdge
        ? [-0.45, -0.34, -0.56, -0.22, -0.10, 0, -0.70, 0.10, -0.84, 0.22, -0.98, 0.36]
        : isOuterRightEdge
          ? [0.45, 0.34, 0.56, 0.22, 0.10, 0, 0.70, -0.10, 0.84, -0.22, 0.98, -0.36]
          : isRightSide
            ? [0, 0.05, -0.05, 0.11, -0.11, 0.18, -0.18, 0.26, -0.26, 0.36, -0.36, 0.48, -0.48, 0.62, -0.62, 0.78, -0.78, 0.96, -0.96]
            : [0, -0.05, 0.05, -0.11, 0.11, -0.18, 0.18, -0.26, 0.26, -0.36, 0.36, -0.48, 0.48, -0.62, 0.62, -0.78, 0.78, -0.96, 0.96];
      const vfs = [-0.5, -0.42, -0.58, -0.34, -0.68, -0.26, -0.80, -0.18, -0.94, -1.08, -1.20, -0.08, 0.04];
      const drs = [0.5, 1.4, 2.6, 4.2, 6.2, 8.6, 11.2, 14.0, 16.8, 19.5, 21.5, 23.0];
      const pushClamped = (bx0, by0) => {
        const cx0 = Math.max(3.2, Math.min(W - 3.2 - w, bx0));
        const cy0 = Math.max(3.2, Math.min(H - 3.2 - h, by0));
        out.push([cx0, cy0, cx0 + w, cy0 + h]);
      };
      if (nd.y3 < 0 && nd.sy - nd.sr - 1.8 - h < 3.2) {
        slides.forEach(sf => {
          const cx = nd.sx + sf * w;
          pushClamped(cx - w * 0.5, 3.2);
        });
      }
      drs.forEach(dr => {
        if (nd.slot === 0 && !oursTightLeft) {
          vfs.forEach(vf => {
            const bx1 = nd.sx - nd.sr - dr;
            const by0 = nd.sy + vf * h;
            pushClamped(bx1 - w, by0);
          });
        } else if (nd.slot === 0 && oursTightLeft) {
          vfs.forEach(vf => {
            const bx0 = nd.sx + nd.sr + dr;
            const by0 = nd.sy + vf * h;
            pushClamped(bx0, by0);
          });
        }
        const yUp = nd.sy - nd.sr - dr - h;
        const yDn = nd.sy + nd.sr + dr;
        // 회사가 많은 궤도는 바깥 아이콘의 이름표를 바깥쪽, 안쪽 아이콘의 이름표를 안쪽에 먼저 배치한다
        const inward = isDenseCrown(lay, nd) && nd.trackIdx === 0;
        const firstY = (nd.y3 < 0) !== inward ? [yUp, yDn] : [yDn, yUp];
        firstY.forEach((by0, yi) => {
          slides.forEach(sf => {
            const cx = nd.sx + sf * w;
            pushClamped(cx - w * 0.5, by0);
          });
          // 외곽 상하 직후 좌우 측면 밀착 후보(조작 바 직상단 및 최상단 인접 타사 노드 수용)
          if (yi === 0) {
            const sideDirs = nd.slot === 0 ? (oursTightLeft ? [1, -1] : [-1, 1]) : (isRightSide ? [1, -1] : [-1, 1]);
            sideDirs.forEach(sd => {
              vfs.forEach(vf => {
                const bx0 = sd > 0 ? (nd.sx + nd.sr + dr) : (nd.sx - nd.sr - dr - w);
                const sby0 = nd.sy + vf * h;
                pushClamped(bx0, sby0);
              });
            });
          }
        });
        for (let ai = 0; ai < 28; ai++) {
          const step = ai === 0 ? 0 : (Math.ceil(ai / 2) * (ai % 2 === 1 ? 1 : -1) * (Math.PI / 14));
          const ang = baseAng + step;
          const ux = Math.cos(ang), uy = Math.sin(ang);
          const cx = nd.sx + ux * (nd.sr + dr + Math.abs(ux) * w * 0.5);
          const cy = nd.sy + uy * (nd.sr + dr + Math.abs(uy) * h * 0.5);
          pushClamped(cx - w * 0.5, cy - h * 0.5);
        }
      });
      return out.filter(b => gapToL1Node(b, nd) <= LAYOUT_CFG.label.maxL1Gap && isNearestOwnL1(b, nd));
    };

    const placeSingleL1Label = (nd, isSelChip, straightOnly) => {
      if (!isNodeOnScreen(nd.sx, nd.sy, W, H)) return null;
      const isL1Hov = tensor.hover && tensor.hover.kind === 'l1' && tensor.hover.slot === nd.slot;
      const useCompactPeer = usePrevalenceBins(lay.sc.nPeer) || lay.l1.length > 3 || narrowOverview;
      const baseName = nd.slot === 0 ? `${nd.org}(기준)` : nd.org;
      const fullLines = (isSelChip || !useCompactPeer)
        ? [nd.slot === 0 && !isSelChip ? `${nd.org}(기준)` : nd.org, `${nd.shortVar} (${fmt(nd.heldCount)})`]
        : [baseName];
      const shortLines = [baseName];
      const styleOpts = isSelChip
        ? { sel: true, chip: true }
        : {
          grpPill: !isL1Hov && (!useCompactPeer || nd.slot === 0),
          chip: isL1Hov,
          underbar: useCompactPeer && nd.slot !== 0 && !isL1Hov,
          gold: nd.slot === 0,
        };
      const ownKey = 'l1:' + nd.id;
      const variants = [fullLines];
      if (fullLines.length > 1) variants.push(shortLines);
      if (nd.slot === 0 && baseName !== nd.org) variants.push([nd.org]);

      const tryNearLines = lns => {
        const padExtra = (isSelChip || lns.length > 1 || nd.slot === 0 || isL1Hov) ? 14 : 8;
        const w = Math.max(...lns.map((s, i) => textW(s, i === 0 ? 600 : 400))) + padExtra;
        const h = lns.length === 1 ? LAYOUT_CFG.label.l1H1 : LAYOUT_CFG.label.l1H2;
        const nearCands = buildNearL1Cands(nd, w, h);
        const hit1 = pushLabel('l1', nd.id, lns, nearCands, ownKey, styleOpts, null, 4.0, 2.0);
        if (hit1) return hit1;
        return pushLabel('l1', nd.id, lns, nearCands, ownKey, styleOpts, null, 0.8, 0.6);
      };

      const tryLeaderLines = (lns, noLeaderOnly = false) => {
        const padExtra = (isSelChip || lns.length > 1 || nd.slot === 0 || isL1Hov) ? 14 : (noLeaderOnly ? 8 : 12);
        const w = Math.max(...lns.map((s, i) => textW(s, i === 0 ? 600 : 400))) + padExtra;
        const h = lns.length === 1 ? LAYOUT_CFG.label.l1H1 : LAYOUT_CFG.label.l1H2;
        const baseAng = nd.slot === 0 ? ((W < 580 || nd.sx - nd.sr - w < 6) ? 0 : Math.PI) : (nd.y3 < 0 ? -Math.PI * 0.5 : Math.PI * 0.5);
        const rimOffsets = [0, 0.34, -0.34, 0.68, -0.68, 1.02, -1.02];
        const leaderCands = [];
        if (!noLeaderOnly) {
          for (const dr of [25, 30, 36, 43, 52, 62, 74, 88, 104, 122, 142, 166, 194]) {
            for (let ai = 0; ai < 72; ai++) {
              const step = ai === 0 ? 0 : (Math.ceil(ai / 2) * (ai % 2 === 1 ? 1 : -1) * (Math.PI / 36));
              const ang = baseAng + step;
              const ux = Math.cos(ang), uy = Math.sin(ang);
              const cx = Math.max(3.2 + w * 0.5, Math.min(W - 3.2 - w * 0.5, nd.sx + ux * (nd.sr + dr + Math.abs(ux) * w * 0.5)));
              const cy = Math.max(3.2 + h * 0.5, Math.min(H - 3.2 - h * 0.5, nd.sy + uy * (nd.sr + dr + Math.abs(uy) * h * 0.5)));
              leaderCands.push([cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5]);
            }
          }
        }
        // 캔버스 경계 및 좁은 틈새 수용을 위한 2D 격자 후보 보강(거리 오름차순 정렬)
        const gLim = noLeaderOnly ? 48 : 128;
        const gStepY = noLeaderOnly ? 2 : 5;
        const gStepX = noLeaderOnly ? 3 : 6;
        for (let dy = -gLim; dy <= gLim; dy += gStepY) {
          const by0 = Math.max(3.2, Math.min(H - 3.2 - h, nd.sy + dy - h * 0.5));
          for (let dx = -gLim; dx <= gLim; dx += gStepX) {
            const bx0 = Math.max(3.2, Math.min(W - 3.2 - w, nd.sx + dx - w * 0.5));
            leaderCands.push([bx0, by0, bx0 + w, by0 + h]);
          }
        }
        leaderCands.sort((a, b) => gapToL1Node(a, nd) - gapToL1Node(b, nd));
        const mX = noLeaderOnly ? 0.6 : 1.0;
        const mY = noLeaderOnly ? 0.6 : 0.8;
        const maxNoLeaderGap = noLeaderOnly ? 23.95 : LAYOUT_CFG.label.maxL1Gap;
        for (let ci = 0; ci < leaderCands.length; ci++) {
          const b = leaderCands[ci];
          if (b[0] < 3 || b[1] < 3 || b[2] > W - 3 || b[3] > H - 3) continue;
          const gDist = gapToL1Node(b, nd);
          if (noLeaderOnly && gDist > maxNoLeaderGap) break;
          if (!isNearestOwnL1(b, nd)) continue;
          if (placed.some(q => (b[0] - mX) < q[2] && (q[0] - mX) < b[2] && (b[1] - mY) < q[3] && (q[1] - mY) < b[3])) continue;
          if (nodeObs.some(o => o.key !== ownKey && obsHit(b, o))) continue;
          if (leaderSegs.some(s => segBox([s[0], s[1]], [s[2], s[3]], b))) continue;
          if (gDist <= maxNoLeaderGap) {
            placed.push(b);
            drawAnimusLabel(ctx, b, lns, th, styleOpts);
            drawnLabels.push({ type: 'l1', for: nd.id, text: lns.join(' | '), box: b.map(f1), fs: NET_FS });
            return b;
          }
          if (noLeaderOnly) continue;
          const qx0 = Math.max(b[0], Math.min(nd.sx, b[2]));
          const qy0 = Math.max(b[1], Math.min(nd.sy, b[3]));
          const attachPts = [
            [qx0, qy0],
            [b[0] + w * 0.25, qy0],
            [b[0] + w * 0.50, qy0],
            [b[0] + w * 0.75, qy0],
            [b[0] + 2, qy0],
            [b[2] - 2, qy0],
            [qx0, b[1] + 2],
            [qx0, (b[1] + b[3]) * 0.5],
            [qx0, b[3] - 2],
          ];
          let chosenSeg = null;
          for (let pi = 0; pi < attachPts.length && !chosenSeg; pi++) {
            const [qx, qy] = attachPts[pi];
            const baseRay = Math.atan2(qy - nd.sy, qx - nd.sx);
            for (let ri = 0; ri < rimOffsets.length; ri++) {
              const rayA = baseRay + rimOffsets[ri];
              const rx1 = nd.sx + Math.cos(rayA) * (nd.sr + 1.0);
              const ry1 = nd.sy + Math.sin(rayA) * (nd.sr + 1.0);
              const pA = [rx1, ry1], pB = [qx, qy];
              if (allCircleObs.some(c => c.key !== ownKey && segCircleDist(pA, pB, [c.sx, c.sy]) < c.sr)) continue;
              if (placed.some(q => segBox(pA, pB, [q[0] + 0.4, q[1] + 0.4, q[2] - 0.4, q[3] - 0.4]))) continue;
              if (leaderSegs.some(s => segX(pA, pB, [s[0], s[1]], [s[2], s[3]]))) continue;
              chosenSeg = [rx1, ry1, qx, qy];
              break;
            }
          }
          if (!chosenSeg) continue;
          const [rx1, ry1, rx2, ry2] = chosenSeg;
          ctx.save();
          ctx.beginPath();
          ctx.moveTo(rx1, ry1);
          ctx.lineTo(rx2, ry2);
          ctx.strokeStyle = nd.slot === 0 ? th.goldLine : th.ink2;
          ctx.lineWidth = 1.05;
          ctx.stroke();
          ctx.restore();
          placed.push(b);
          leaderSegs.push([rx1, ry1, rx2, ry2]);
          drawAnimusLabel(ctx, b, lns, th, styleOpts);
          const rec = {
            type: 'l1',
            for: nd.id,
            text: lns.join(' | '),
            box: b.map(f1),
            fs: NET_FS,
            leader: [f1(rx1), f1(ry1), f1(rx2), f1(ry2)],
          };
          drawnLabels.push(rec);
          return b;
        }
        return null;
      };

      if (straightOnly) {
        const w = textW(baseName, 600) + 8, h = LAYOUT_CFG.label.l1H1;
        const isOuter = nd.trackIdx === 1, up = (nd.y3 < 0) === isOuter;
        const cands = [];
        [0.5, 1.6, 3.2].forEach(dr => [0, 0.08, -0.08, 0.16, -0.16, 0.26, -0.26, 0.38, -0.38, 0.48, -0.48].forEach(sf => {
          const bx0 = Math.max(3.2, Math.min(W - 3.2 - w, nd.sx + (sf - 0.5) * w));
          const by0 = up ? nd.sy - nd.sr - dr - h : nd.sy + nd.sr + dr;
          cands.push([bx0, by0, bx0 + w, by0 + h]);
        }));
        return pushLabel('l1', nd.id, shortLines, cands.filter(b => isNearestOwnL1(b, nd)), ownKey, styleOpts, null, 2.0, 0.8);
      }
      const hitFullNear = tryNearLines(fullLines);
      if (hitFullNear) return hitFullNear;
      if (!narrowOverview && fullLines.length > 1) {
        const hitFullLeader = tryLeaderLines(fullLines);
        if (hitFullLeader) return hitFullLeader;
      }
      for (let vi = 1; vi < variants.length; vi++) {
        const hitShortNear = tryNearLines(variants[vi]);
        if (hitShortNear) return hitShortNear;
      }
      if (narrowOverview) {
        const fallbackNarrow = nd.slot === 0 ? [nd.org] : shortLines;
        return tryLeaderLines(fallbackNarrow, true);
      }
      const fallbackLns = nd.slot === 0 ? [nd.org] : shortLines;
      return tryLeaderLines(fallbackLns);
    };

    // 6.0 회사가 많은 궤도: 이름표를 모두 아이콘 바로 위아래에 번갈아 먼저 배치한다. 배치하지 못한 것만 6.1b 의 일반 규칙으로 다시 찾는다
    const crownDone = new Set();
    const edgeGap = nd => Math.min(nd.sx, W - nd.sx) - textW(nd.org, 600) * 0.5;
    lay.l1.slice().sort((a, b) => Math.min(0, edgeGap(a)) - Math.min(0, edgeGap(b)) || a.slot - b.slot).forEach(nd => {
      const isHov = tensor.hover && tensor.hover.kind === 'l1' && tensor.hover.slot === nd.slot;
      if (isDenseCrown(lay, nd) && !isHov && state.selNode !== nd.vi && placeSingleL1Label(nd, false, true)) crownDone.add(nd.slot);
    });

    // 6.1 선택 항목 글래스 리드아웃 칩 최우선 배치(조작 바와 타 노드 원과 무겹침)
    if (lay.activeStd != null) {
      const nd = lay.l2BySi.get(lay.activeStd);
      if (nd) {
        const lines = [nd.name, `${nd.dom} / ${nd.btype}`];
        const w = Math.max(textW(lines[0], 600), textW(lines[1], 400)) + 15, h = 35;
        const cands = candsAroundPoint(nd.tipX, nd.tipY, nd.sr, w, h, 'top')
          .concat(candsAroundPoint(nd.tipX, nd.tipY, nd.sr + 18, w, h, 'top'))
          .concat(candsAroundPoint(nd.tipX, nd.tipY, nd.sr + 34, w, h, 'top'));
        pushLabel('std', nd.id, lines, cands, 'l2:' + nd.id, { sel: state.selNode == null, chip: true }, null, 6, 4);
      }
    }
    if (state.selNode != null) {
      const l1Hit = lay.l1.find(n => n.vi === state.selNode);
      if (l1Hit) placeSingleL1Label(l1Hit, true);
      const l3Hit = lay.l3.find(n => n.ni === state.selNode);
      if (l3Hit) {
        const lines = [l3Hit.name, l3Hit.org];
        const w = Math.max(textW(lines[0], 600), textW(lines[1], 400)) + 15, h = 35;
        pushLabel('l3', l3Hit.id, lines, candsAroundPoint(l3Hit.sx, l3Hit.sy, l3Hit.sr, w, h, 'right'), 'l3:' + l3Hit.id, { sel: true, chip: true }, null, 6, 4);
      }
    }

    // 6.1b 화면 안 회사(L1) 이름표 배치: 조작 바 인접 및 안쪽 궤도 제약 회사를 먼저 배치한 뒤 외곽 회사 배치
    const l1ConstraintPrio = nd => {
      const nearHud = !!(hudGuardBox && nd.sx > hudGuardBox[0] - 64 && nd.sx < hudGuardBox[2] + 40 && nd.sy > hudGuardBox[1] - 46);
      if (nearHud) return 0;
      if (nd.slot > 0 && (nd.sy < 38 || H - nd.sy < 38)) return 0.5;
      if (nd.slot > 0 && lay.l1.length >= 6 && nd.trackIdx === 0) return 1;
      if (nd.slot > 0 && textW(nd.org || '', 600) > 60) return 1.5;
      return 2;
    };
    lay.l1
      .filter(nd => state.selNode !== nd.vi && isNodeOnScreen(nd.sx, nd.sy, W, H))
      .slice()
      .sort((a, b) => {
        const pa = l1ConstraintPrio(a), pb = l1ConstraintPrio(b);
        if (pa !== pb) return pa - pb;
        const edgeA = Math.min(a.sx, W - a.sx, a.sy, (hudGuardBox && a.sx > hudGuardBox[0] - 80 ? hudGuardBox[1] : H) - a.sy);
        const edgeB = Math.min(b.sx, W - b.sx, b.sy, (hudGuardBox && b.sx > hudGuardBox[0] - 80 ? hudGuardBox[1] : H) - b.sy);
        return edgeA - edgeB || a.slot - b.slot;
      })
      .filter(nd => !crownDone.has(nd.slot))
      .forEach(nd => placeSingleL1Label(nd, false));

    // 6.2a 생손보 비교 모드: 실제 투영된 열 담보의 가로와 세로 범위 안에서 열 머리 배치(out_x = 0, v_gap <= 50 우선)
    const placeDomHeaderItem = (rh, isSpectrum) => {
      const p = prj.proj(rh.x3 * l2Mul, rh.y3, rh.z3);
      const isDomOn = state.filter === 'dom:' + rh.dom;
      const isDomHov = tensor.hover && tensor.hover.kind === 'domHead' && tensor.hover.dom === rh.dom;
      const styleOpts = {
        align: 'center',
        sel: isDomOn,
        grpPill: !isDomOn && !isDomHov,
        chip: isDomHov && !isDomOn,
      };
      const nsKeep = lay.l2.filter(n => n.dom === rh.dom && (fc.mode === 'none' || fc.keepL2.has(n.si)));
      const ns = nsKeep.length ? nsKeep : lay.l2.filter(n => n.dom === rh.dom);

      const buildConstCandsFor = (w, h) => {
        const out = [
          [p.sx - w / 2, p.sy - h / 2, p.sx + w / 2, p.sy + h / 2],
          [p.sx - w / 2, p.sy - h - 6, p.sx + w / 2, p.sy - 6],
          [p.sx - w / 2, p.sy + 6, p.sx + w / 2, p.sy + h + 6],
          [p.sx - w - 6, p.sy - h / 2, p.sx - 6, p.sy + h / 2],
          [p.sx + 6, p.sy - h / 2, p.sx + w + 6, p.sy + h / 2],
        ];
        const cxMid = prj.proj(32 * l2Mul, 0, -12);
        const dxM = p.sx - cxMid.sx, dyM = p.sy - cxMid.sy;
        const baseA = Math.atan2(dyM, dxM);
        const rBase = Math.max(40, Math.hypot(dxM, dyM));
        if (ns.length) {
          let maxEnv = 0;
          ns.forEach(n => {
            const projD = (n.sx - cxMid.sx) * Math.cos(baseA) + (n.sy - cxMid.sy) * Math.sin(baseA) + n.sr;
            if (projD > maxEnv) maxEnv = projD;
          });
          const envR = Math.max(rBase * 0.92, maxEnv + 12);
          [-0.24, -0.12, 0, 0.12, 0.24, -0.36, 0.36].forEach(da => {
            [0, 14, -14, 28, -26, 42].forEach(dr => {
              const a = baseA + da;
              const rr = Math.max(28, envR + dr);
              const cx = Math.max(4 + w * 0.5, Math.min(W - 4 - w * 0.5, cxMid.sx + Math.cos(a) * rr));
              const cy = Math.max(4 + h * 0.5, Math.min(H - 4 - h * 0.5, cxMid.sy + Math.sin(a) * rr));
              out.push([cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5]);
            });
          });
        }
        return out;
      };

      const buildSpecBands = (w, h) => {
        if (!ns.length) return { primary: [], secondary: [] };
        const sxs = ns.map(n => f1(n.sx)).sort((a, b) => a - b);
        const minSx = sxs[0];
        const maxSx = sxs[sxs.length - 1];
        const medSx = sxs[Math.floor(sxs.length * 0.5)];
        const topEdge = Math.min(...ns.map(n => f1(n.sy) - f1(n.sr)));
        const botEdge = Math.max(...ns.map(n => f1(n.sy) + f1(n.sr)));

        const xSamples = [];
        const spanX = maxSx - minSx;
        const epsIn = spanX > 0.04 ? 0.02 : 0;
        const loCx = minSx + epsIn;
        const hiCx = maxSx - epsIn;
        if (spanX < 0.2) {
          xSamples.push(f1((loCx + hiCx) * 0.5));
        } else {
          xSamples.push(medSx, (minSx + maxSx) * 0.5);
          for (let dx = 2; dx <= spanX + 2; dx += 2.2) {
            if (medSx - dx >= loCx) xSamples.push(medSx - dx);
            if (medSx + dx <= hiCx) xSamples.push(medSx + dx);
          }
          xSamples.push(loCx, hiCx);
        }
        const validCx = [];
        xSamples.forEach(rawCx => {
          const cx = f1(Math.max(loCx, Math.min(hiCx, rawCx)));
          const rMid = (f1(cx - w * 0.5) + f1(cx + w * 0.5)) * 0.5;
          if (rMid < minSx || rMid > maxSx) return;
          if (!validCx.some(v => Math.abs(v - cx) < 0.2)) validCx.push(cx);
        });
        if (!validCx.length) validCx.push(f1((minSx + maxSx) * 0.5));

        const buildBand = vgs => {
          const topG = [], botG = [];
          vgs.forEach(vg => {
            validCx.forEach(cx => {
              const ty1 = topEdge - vg;
              topG.push([cx - w * 0.5, ty1 - h, cx + w * 0.5, ty1]);
              const by0 = botEdge + vg;
              botG.push([cx - w * 0.5, by0, cx + w * 0.5, by0 + h]);
            });
          });
          return ((rh.colIdx ?? rh.row) % 2 === 1) ? botG.concat(topG) : topG.concat(botG);
        };

        const nearVgs = [];
        for (let vg = 1.5; vg <= 49.6; vg += 1.5) nearVgs.push(Number(vg.toFixed(1)));
        const midVgs = [];
        for (let vg = 51.0; vg <= 99.6; vg += 1.5) midVgs.push(Number(vg.toFixed(1)));
        const nearBand = buildBand(nearVgs);
        const midBand = buildBand(midVgs);
        const buildFineBand = (lo, hi) => {
          const fv = [];
          for (let vg = lo; vg <= hi; vg += 0.5) fv.push(Number(vg.toFixed(1)));
          return buildBand(fv);
        };
        const insideBand = [];
        const yLo = topEdge + h * 0.5 + 1, yHi = botEdge - h * 0.5 - 1;
        if (yHi >= yLo) {
          const yCands = [];
          for (let cy = yLo; cy <= yHi + 0.1; cy += 3) yCands.push(cy);
          yCands.sort((a, b) => Math.min(a - yLo, yHi - a) - Math.min(b - yLo, yHi - b));
          yCands.forEach(cy => {
            validCx.forEach(cx => insideBand.push([cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5]));
          });
        }
        return { primary: nearBand.concat(insideBand), secondary: midBand, buildFineBand };
      };

      const wFull = Math.ceil((textW(rh.text, 600) + 14) / 2) * 2;
      const h = 20;
      if (!isSpectrum) {
        const hitFullC = pushLabel('rowHead', 'DOMHEAD:' + rh.dom, [rh.text], buildConstCandsFor(wFull, h), 'domHead:' + rh.dom, styleOpts, { headerKind: 'domRim', dom: rh.dom }, 6, 4);
        if (hitFullC) return hitFullC;
        if (rh.shortText) {
          const wShortC = Math.ceil((textW(rh.shortText, 600) + 12) / 2) * 2;
          return pushLabel('rowHead', 'DOMHEAD:' + rh.dom, [rh.shortText], buildConstCandsFor(wShortC, h), 'domHead:' + rh.dom, styleOpts, { headerKind: 'domRim', dom: rh.dom }, 4, 1.5);
        }
        return null;
      }

      const denseSpecCols = (rh.nCols || lay.domRimHeaders.length) > 7 && (W < 860 || H < 520);
      const fullBands = denseSpecCols ? null : buildSpecBands(wFull, h);
      if (fullBands) {
        const hitFull1 = pushLabel('rowHead', 'DOMHEAD:' + rh.dom, [rh.text], fullBands.primary, 'domHead:' + rh.dom, styleOpts, { headerKind: 'domRim', dom: rh.dom }, 2, 1.5);
        if (hitFull1) return hitFull1;
      }

      if (rh.shortText) {
        const wShort = Math.ceil((textW(rh.shortText, 600) + 12) / 2) * 2;
        const shortBands = (denseSpecCols && H < 420) ? null : buildSpecBands(wShort, h);
        if (shortBands) {
          const hitShort1 = pushLabel('rowHead', 'DOMHEAD:' + rh.dom, [rh.shortText], shortBands.primary, 'domHead:' + rh.dom, styleOpts, { headerKind: 'domRim', dom: rh.dom }, 1.5, 1.2);
          if (hitShort1) return hitShort1;
        }

        const wCompact = Math.ceil((textW(rh.shortText, 600) + 4) / 2) * 2;
        const compactBands = buildSpecBands(wCompact, 18);
        const hitCompact1 = pushLabel('rowHead', 'DOMHEAD:' + rh.dom, [rh.shortText], compactBands.primary, 'domHead:' + rh.dom, styleOpts, { headerKind: 'domRim', dom: rh.dom }, 0.6, 0.5);
        if (hitCompact1) return hitCompact1;

        if (fullBands) {
          const hitFull2 = pushLabel('rowHead', 'DOMHEAD:' + rh.dom, [rh.text], fullBands.secondary, 'domHead:' + rh.dom, styleOpts, { headerKind: 'domRim', dom: rh.dom }, 1.6, 1.2);
          if (hitFull2) return hitFull2;
        }
        if (shortBands) {
          const hitShort2 = pushLabel('rowHead', 'DOMHEAD:' + rh.dom, [rh.shortText], shortBands.secondary, 'domHead:' + rh.dom, styleOpts, { headerKind: 'domRim', dom: rh.dom }, 1.0, 0.8);
          if (hitShort2) return hitShort2;
        }
        const hitCompact2 = pushLabel('rowHead', 'DOMHEAD:' + rh.dom, [rh.shortText], compactBands.secondary, 'domHead:' + rh.dom, styleOpts, { headerKind: 'domRim', dom: rh.dom }, 0.6, 0.5);
        if (hitCompact2) return hitCompact2;
        if (compactBands.buildFineBand) {
          const hitTight1 = pushLabel('rowHead', 'DOMHEAD:' + rh.dom, [rh.shortText], compactBands.buildFineBand(1.5, 49.5), 'domHead:' + rh.dom, styleOpts, { headerKind: 'domRim', dom: rh.dom }, 0.15, 0.1);
          if (hitTight1) return hitTight1;
          const hitTight2 = pushLabel('rowHead', 'DOMHEAD:' + rh.dom, [rh.shortText], compactBands.buildFineBand(50.0, 99.5), 'domHead:' + rh.dom, styleOpts, { headerKind: 'domRim', dom: rh.dom }, 0.15, 0.1);
          if (hitTight2) return hitTight2;
          const tightBands = buildSpecBands(wCompact, 16);
          const hitTight3 = pushLabel('rowHead', 'DOMHEAD:' + rh.dom, [rh.shortText], tightBands.buildFineBand(1.5, 49.5), 'domHead:' + rh.dom, styleOpts, { headerKind: 'domRim', dom: rh.dom }, 0.15, 0.1);
          if (hitTight3) return hitTight3;
          return pushLabel('rowHead', 'DOMHEAD:' + rh.dom, [rh.shortText], tightBands.buildFineBand(50.0, 99.5), 'domHead:' + rh.dom, styleOpts, { headerKind: 'domRim', dom: rh.dom }, 0.15, 0.1);
        }
        return null;
      }
      return fullBands ? pushLabel('rowHead', 'DOMHEAD:' + rh.dom, [rh.text], fullBands.secondary, 'domHead:' + rh.dom, styleOpts, { headerKind: 'domRim', dom: rh.dom }, 2, 1.5) : null;
    };

    const isSpecHubMode = Math.abs(cam.yaw) < 1.08 && lay.layoutMode === 'spectrum' && lay.l3Mode === 'hubs';
    if (isSpecHubMode) {
      const spanOfSpecHead = rh => {
        const nsKeep = lay.l2.filter(n => n.dom === rh.dom && (fc.mode === 'none' || fc.keepL2.has(n.si)));
        const ns = nsKeep.length ? nsKeep : lay.l2.filter(n => n.dom === rh.dom);
        if (!ns.length) return 1e6;
        const sxs = ns.map(n => n.sx);
        return (nsKeep.length ? 0 : 1e5) + (Math.max(...sxs) - Math.min(...sxs));
      };
      const specOrder = lay.domRimHeaders.slice().sort((a, b) => {
        const sa = spanOfSpecHead(a), sb = spanOfSpecHead(b);
        if (Math.abs(sa - sb) > 4) return sa - sb;
        const midC = ((a.nCols || lay.domRimHeaders.length) - 1) * 0.5;
        return Math.abs((a.colIdx ?? a.row) - midC) - Math.abs((b.colIdx ?? b.row) - midC) || a.row - b.row;
      });
      // 표시 중인 L2 담보가 있는 대분류의 열 머리만 누락으로 센다
      const hasKeepL2 = rh => lay.l2.some(n => n.dom === rh.dom && (fc.mode === 'none' || fc.keepL2.has(n.si)));
      const p0 = placed.length, d0 = drawnLabels.length, h0 = drawnHeaders.length;
      deferredLabelDraws = [];
      const runSpecOrder = ord => ord.filter(rh => !placeDomHeaderItem(rh, true) && hasKeepL2(rh));
      const missed1 = runSpecOrder(specOrder);
      if (missed1.length) {
        // 이웃 열 머리가 먼저 배치되어 빠진 열 머리가 있으면, 빠진 열 머리를 앞에 두고 한 번 더 배치해 누락이 줄 때만 쓴다
        const first = { placed: placed.splice(p0), drawn: drawnLabels.splice(d0), heads: drawnHeaders.splice(h0), draws: deferredLabelDraws };
        deferredLabelDraws = [];
        const missed2 = runSpecOrder(missed1.concat(specOrder.filter(rh => !missed1.includes(rh))));
        if (missed2.length >= missed1.length) {
          placed.splice(p0); drawnLabels.splice(d0); drawnHeaders.splice(h0);
          placed.push(...first.placed); drawnLabels.push(...first.drawn); drawnHeaders.push(...first.heads);
          deferredLabelDraws = first.draws;
        }
      }
      const specDraws = deferredLabelDraws;
      deferredLabelDraws = null;
      specDraws.forEach(([b, lines, opts]) => drawAnimusLabel(ctx, b, lines, th, opts));
    }

    // 6.2b L3 허브 및 계보 노드 라벨(축 보조 표기보다 먼저 배치해 허브 누락 방지 + 좁은 공간 1줄 대분류명 축약)
    lay.l3.forEach(nd => {
      if (nd.ni != null && state.selNode === nd.ni) return;
      if (nd.kind === 'hub' || nd.kind === 'secHub') {
        const isOn = nd.kind === 'hub' ? state.filter === 'dom:' + nd.dom : !!nd.expanded;
        const preferShort = narrowOverview || (nd.kind === 'hub' && (lay.l3.length > 9 || H < 430 || nd.stdCount === 0) && !isOn);
        const fullLines = [nd.name, nd.sub];
        const shortLines = [nd.dom || nd.name];
        const variants = preferShort ? [shortLines] : [fullLines, shortLines];
        const prefDir = (W < 580 || nd.sx + 90 > W) ? 'left' : 'right';
        const denseHubArc = lay.l3.length > 8 && H < 480;
        for (let vi = 0; vi < variants.length; vi++) {
          const lines = variants[vi];
          const w = Math.max(...lines.map((s, i) => textW(s, i === 0 ? 600 : 400))) + (isOn ? 14 : 10);
          const h = lines.length === 1 ? 18 : 34;
          const slideHubCands = [];
          const dirOrder = prefDir === 'left' ? [-1, 1] : [1, -1];
          const col2Base = w + 7;
          const drList = (denseHubArc && (nd.row % 2 === 1))
            ? [col2Base, col2Base + 10, col2Base + 22, 2.5, 8, 16, 28, 44, col2Base + 36]
            : [2.5, 8, 16, 26, 40, col2Base, col2Base + 12, col2Base + 26];
          const vfList = [-0.5, -0.66, -0.34, -0.84, -0.16, -1.04, 0.04, -1.24, 0.24];
          dirOrder.forEach(sd => {
            drList.forEach(dr => {
              vfList.forEach(vf => {
                const bx0 = sd > 0 ? (nd.sx + nd.sr + dr) : (nd.sx - nd.sr - dr - w);
                const by0 = nd.sy + vf * h;
                slideHubCands.push([bx0, by0, bx0 + w, by0 + h]);
              });
            });
          });
          const cands = slideHubCands
            .concat(candsAroundPoint(nd.sx, nd.sy, nd.sr + 2, w, h, prefDir))
            .concat(candsAroundPoint(nd.sx, nd.sy, nd.sr + 10, w, h, prefDir))
            .concat(candsAroundPoint(nd.sx, nd.sy, nd.sr + 20, w, h, null))
            .concat(candsAroundPoint(nd.sx, nd.sy, nd.sr + 32, w, h, null));
          const hit = pushLabel(nd.kind === 'secHub' ? 'secHub' : 'l3Hub', nd.id, lines, cands, 'l3:' + nd.id, { sel: isOn }, { short: lines.length === 1 && !preferShort }, 2.5, 1.5)
            || pushLabel(nd.kind === 'secHub' ? 'secHub' : 'l3Hub', nd.id, lines, cands, 'l3:' + nd.id, { sel: isOn }, { short: lines.length === 1 && !preferShort }, 0.7, 0.5);
          if (hit) break;
        }
      } else if (nd.kind === 'rider') {
        const tx = nd.firstInOrg ? `${nd.org}: ${nd.name}` : nd.name;
        const w = textW(tx, 600) + 10, h = 19;
        const cands = [
          [nd.sx - nd.sr - 6 - w, nd.sy - h / 2, nd.sx - nd.sr - 6, nd.sy + h / 2],
          [nd.sx - nd.sr - 18 - w, nd.sy - h / 2, nd.sx - nd.sr - 18, nd.sy + h / 2],
          [nd.sx - nd.sr - 6 - w, nd.sy - h * 0.72, nd.sx - nd.sr - 6, nd.sy + h * 0.28],
          [nd.sx - nd.sr - 6 - w, nd.sy - h * 0.28, nd.sx - nd.sr - 6, nd.sy + h * 0.72],
        ].concat(candsAroundPoint(nd.sx, nd.sy, nd.sr + 10, w, h, 'left'));
        pushLabel('l3Rider', nd.id, [tx], cands, 'l3:' + nd.id, { gold: nd.slot === 0 }, null, 3, 2);
      } else if (nd.kind === 'ben') {
        const w = textW(nd.name, 400) + 10, h = 19;
        const cands = [
          [nd.sx + nd.sr + 5, nd.sy - h / 2, nd.sx + nd.sr + 5 + w, nd.sy + h / 2],
          [nd.sx + nd.sr + 5, nd.sy - h * 0.68, nd.sx + nd.sr + 5 + w, nd.sy + h * 0.32],
          [nd.sx + nd.sr + 5, nd.sy - h * 0.32, nd.sx + nd.sr + 5 + w, nd.sy + h * 0.68],
        ].concat(candsAroundPoint(nd.sx, nd.sy, nd.sr + 6, w, h, 'right'));
        pushLabel('l3Ben', nd.id, [nd.name], cands, 'l3:' + nd.id, { bold: false }, null, 3, 2);
      } else {
        const w = textW(nd.name, 600) + 10, h = 19;
        pushLabel('l3More', nd.id, [nd.name], candsAroundPoint(nd.sx, nd.sy, 16, w, h, 'right'), 'l3:' + nd.id, { underbar: true, dashed: true }, null, 3, 2);
      }
    });

    // 6.3 3계층 최상단 섹션 타이틀(전체 표기 81후보 탐색 뒤 실패 시 짧은 계층 표기 대체로 누락 0건 보장)
    const l2TitleKey = lay.layoutMode === 'constellation' ? 'grLayerL2Const' : lay.layoutMode === 'spectrum' ? 'grLayerL2Spec' : 'grLayerL2';
    if (!narrowOverview) {
      [
        ['L1', layerHeads.L1, t('grLayerL1'), t('grNavFocusL1')],
        ['L2', layerHeads.L2, t(l2TitleKey), t('grNavFocusL2')],
        ['L3', layerHeads.L3, lay.l3Mode === 'chain' ? t('grLayerL3Chain') : t('grLayerL3Hub'), t('grNavFocusL3')],
      ].forEach(([sid, pt, tx, shortTx]) => {
        if (!pt) return;
        const buildLayerCands = (w, h) => {
          const clampX = x => Math.max(6, Math.min(W - 6 - w, x));
          const clampY = y => Math.max(4, Math.min(H - 24, y));
          const ax = clampX(pt.sx - w / 2);
          const ay = clampY(pt.sy - h - 4);
          const lCands = [];
          [0, -16, 18, -32, 34, 50].forEach(dy => {
            [0, 52, -52, 104, -104, 156, -156, 208, -208].forEach(dx => {
              const cx0 = clampX(ax + dx), cy0 = clampY(ay + dy);
              lCands.push([cx0, cy0, cx0 + w, cy0 + h]);
            });
          });
          [4, 24, 45, 66].forEach(topY => {
            [0, 56, -56, 112, -112, 168, -168, 224, -224, 280, -280].forEach(dx => {
              const cx0 = clampX(ax + dx), cy0 = clampY(topY);
              lCands.push([cx0, cy0, cx0 + w, cy0 + h]);
            });
          });
          return lCands;
        };
        const wFull = textW(tx, 600) + 10, h = 19;
        const hitFull = pushLabel('layer', sid, [tx], buildLayerCands(wFull, h), 'slab:' + sid, { align: 'center', underbar: true }, { headerKind: 'layer', short: false }, 4, 3);
        if (!hitFull && shortTx && shortTx !== tx) {
          const wShort = textW(shortTx, 600) + 10;
          pushLabel('layer', sid, [shortTx], buildLayerCands(wShort, h), 'slab:' + sid, { align: 'center', underbar: true }, { headerKind: 'layer', short: true }, 3, 2);
        }
      });
    }

    if (isSpecHubMode) {
      lay.specAxisHeaders.forEach(ah => {
        const p = prj.proj(ah.x3 * l2Mul, ah.y3, ah.z3);
        const w = textW(ah.text, 600) + 10, h = 19;
        const axisCands = [
          [p.sx - w * 0.5, p.sy - h * 0.5, p.sx + w * 0.5, p.sy + h * 0.5],
          [p.sx - w - 4, p.sy - h * 0.5, p.sx - 4, p.sy + h * 0.5],
          [p.sx - 2, p.sy - h * 0.5, p.sx + w - 2, p.sy + h * 0.5],
          [p.sx - w * 0.5, p.sy - h - 5, p.sx + w * 0.5, p.sy - 5],
          [p.sx - w * 0.5, p.sy + 5, p.sx + w * 0.5, p.sy + h + 5],
          [p.sx - w + 4, p.sy - h - 6, p.sx + 4, p.sy - 6],
          [p.sx - w + 4, p.sy + 6, p.sx + 4, p.sy + h + 6],
        ].concat(candsAroundPoint(p.sx, p.sy, 8, w, h, 'left'))
          .concat(candsAroundPoint(p.sx, p.sy, 16, w, h, 'right'));
        pushLabel('axis', ah.id, [ah.text], axisCands, 'axis:' + ah.id, { align: 'center', underbar: true, gold: ah.id === 'SPEC:mid' }, { headerKind: 'specAxis' }, 4, 2);
      });
    }

    // 6.4 L2 구역 헤더(보유 그룹별 모드 = 그룹 배지 / 대분류 분포 미선택 시 = 외곽 대분류 림 타이틀)
    if (Math.abs(cam.yaw) < 1.08) {
      if (lay.layoutMode === 'venn') {
        const grpRank = cl => {
          if (cl.cls === 'shared' && (!cl.slots || cl.slots.length === lay.sc.types.length)) return 0;
          if (cl.cls === 'only') return 1;
          return 2;
        };
        clusterHalos.slice().sort((a, b) => grpRank(a) - grpRank(b) || b.members.length - a.members.length).forEach(cl => {
          const isGrpSel = state.selGroup === cl.key;
          const isGrpHov = tensor.hover && tensor.hover.kind === 'grp' && tensor.hover.key === cl.key;
          const tx = `${cl.title} (${fmt(cl.members.length)})`;
          const w = textW(tx, 600) + 14;
          const h = 20;
          const cands = [
            [cl.topX - w / 2, cl.topY - h - 5, cl.topX + w / 2, cl.topY - 5],
            [cl.topX - w * 0.25, cl.topY - h - 6, cl.topX + w * 0.75, cl.topY - 6],
            [cl.topX - w * 0.75, cl.topY - h - 6, cl.topX + w * 0.25, cl.topY - 6],
            [cl.sx - cl.sr - 4 - w * 0.68, cl.sy + cl.sr * 0.34, cl.sx - cl.sr - 4 + w * 0.32, cl.sy + cl.sr * 0.34 + h],
            [cl.sx - cl.sr - 4 - w * 0.68, cl.topY - h + 2, cl.sx - cl.sr - 4 + w * 0.32, cl.topY + 2],
            [cl.sx + cl.sr + 6, cl.sy - h / 2, cl.sx + cl.sr + 6 + w, cl.sy + h / 2],
            [cl.sx - cl.sr - 6 - w, cl.sy - h / 2, cl.sx - cl.sr - 6, cl.sy + h / 2],
            [cl.sx - w / 2, cl.sy + cl.sr + 4, cl.sx + w / 2, cl.sy + cl.sr + 4 + h],
            [cl.topX - w / 2, cl.topY - h - 18, cl.topX + w / 2, cl.topY - 18],
          ];
          const visMem = cl.members.map(si => lay.l2BySi.get(si)).filter(n => n && isNodeOnScreen(n.sx, n.sy, W, H));
          if (visMem.length) {
            const vx0 = Math.min(...visMem.map(n => n.sx - n.sr));
            const vx1 = Math.max(...visMem.map(n => n.sx + n.sr));
            const vy0 = Math.min(...visMem.map(n => n.sy - n.sr));
            const vy1 = Math.max(...visMem.map(n => n.sy + n.sr));
            const vmx = (vx0 + vx1) * 0.5, vmy = (vy0 + vy1) * 0.5;
            [6, 16, 28].forEach(pad => {
              cands.push(
                [vmx - w * 0.5, vy0 - pad - h, vmx + w * 0.5, vy0 - pad],
                [vmx - w * 0.5, vy1 + pad, vmx + w * 0.5, vy1 + pad + h],
                [vx1 + pad, vmy - h * 0.5, vx1 + pad + w, vmy + h * 0.5],
                [vx0 - pad - w, vmy - h * 0.5, vx0 - pad, vmy + h * 0.5],
              );
            });
          }
          for (let ai = 0; ai < 12; ai++) {
            const ang = -Math.PI * 0.5 + (ai * Math.PI) / 6;
            const cx = cl.sx + Math.cos(ang) * (cl.sr + 10 + Math.abs(Math.cos(ang)) * w * 0.5);
            const cy = cl.sy + Math.sin(ang) * (cl.sr + 8 + Math.abs(Math.sin(ang)) * h * 0.5);
            cands.push([cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5]);
          }
          pushLabel('grp', cl.key, [tx], cands, 'grp:' + cl.key, {
            align: 'center',
            sel: isGrpSel,
            grpPill: !isGrpSel && !isGrpHov,
            chip: isGrpHov && !isGrpSel,
            gold: cl.cls === 'only',
            red: cl.cls === 'peer',
            dashed: cl.cls === 'peer',
          }, { headerKind: 'cluster', groupKey: cl.key }, 4, 3);
        });
      } else if (lay.layoutMode === 'constellation' && lay.l3Mode === 'hubs') {
        lay.domRimHeaders.forEach(rh => placeDomHeaderItem(rh, false));
      }
    }

    // 6.7 L2 표준담보 자동 라벨(호버 시 중복 캔버스 이름표를 배제하고 단일 HUD 툴팁과 조화, 줌 비례 점진 노출)
    const stdLabelPool = lay.l2.filter(nd => nd.si !== lay.activeStd && !(tensor.hover && tensor.hover.kind === 'std' && tensor.hover.si === nd.si));
    const labeledStdCenters = [];
    const canPlaceStdAt = (nd, minDistPx) => labeledStdCenters.every(p => Math.hypot(nd.tipX - p[0], nd.tipY - p[1]) >= minDistPx);

    if (fc.mode === 'flt' && fc.flt) {
      let cnt = 0;
      const cap = narrowMob ? (cam.zoom > 1.55 ? 14 : 6) : (cam.zoom > 1.4 ? 18 : 10);
      stdLabelPool.filter(nd => fc.flt.has(nd.si)).sort((a, b) => b.peerRatio - a.peerRatio || b.bens - a.bens || a.si - b.si).forEach(nd => {
        if (cnt >= cap || !canPlaceStdAt(nd, narrowMob ? 84 : 76)) return;
        const w = textW(nd.name, 600) + 10, h = 19;
        const hit = pushLabel('std', nd.id, [nd.name], candsAroundPoint(nd.tipX, nd.tipY, nd.sr, w, h, 'top'), 'l2:' + nd.id, { gold: nd.role === 'gold', red: nd.cls === 'peer' }, null, 10, 5);
        if (hit) { labeledStdCenters.push([nd.tipX, nd.tipY]); cnt++; }
      });
    } else if (fc.mode === 'std' || fc.mode === 'grp' || fc.mode === 'l1' || fc.mode === 'dom') {
      let cnt = 0;
      const cap = fc.mode === 'std' ? (narrowMob ? 7 : 12) : (cam.zoom > 1.4 ? 16 : (narrowMob ? 5 : 9));
      const minD = fc.mode === 'std' ? 68 : 86;
      stdLabelPool.filter(nd => fc.keepL2.has(nd.si)).sort((a, b) => b.peerRatio - a.peerRatio || b.bens - a.bens || a.si - b.si).forEach(nd => {
        if (cnt >= cap || !canPlaceStdAt(nd, minD)) return;
        const w = textW(nd.name, 600) + 10, h = 19;
        const hit = pushLabel('std', nd.id, [nd.name], candsAroundPoint(nd.tipX, nd.tipY, nd.sr, w, h, 'top'), 'l2:' + nd.id, { gold: nd.role === 'gold', red: nd.cls === 'peer' }, null, 10, 5);
        if (hit) { labeledStdCenters.push([nd.tipX, nd.tipY]); cnt++; }
      });
    } else {
      const rankStd = nd => {
        if (nd.cls === 'only') return 0;
        if (nd.cls === 'peer' && nd.peerRatio >= 0.65) return 1;
        if (nd.cls === 'peer') return 2;
        if (nd.role === 'gold') return 3;
        return 4;
      };
      const maxAutoLabels = narrowMob
        ? (cam.zoom > 2.1 ? 22 : cam.zoom > 1.65 ? 12 : cam.zoom > 1.32 ? 6 : 2)
        : (cam.zoom > 1.75 ? 26 : cam.zoom > 1.42 ? 15 : cam.zoom > 1.18 ? 9 : (W >= 1320 ? 5 : 4));
      const minAutoDist = narrowMob
        ? (cam.zoom > 2.1 ? 52 : cam.zoom > 1.65 ? 72 : cam.zoom > 1.32 ? 96 : 142)
        : (cam.zoom > 1.75 ? 56 : cam.zoom > 1.42 ? 78 : cam.zoom > 1.18 ? 102 : 134);
      const domQuota = new Map();
      const perDomCap = cam.zoom > 1.3 ? 6 : 2;
      let autoCnt = 0;
      stdLabelPool.slice().sort((a, b) => rankStd(a) - rankStd(b) || b.peerRatio - a.peerRatio || b.bens - a.bens || a.si - b.si).forEach(nd => {
        if (autoCnt >= maxAutoLabels) return;
        const dUsed = domQuota.get(nd.row) || 0;
        if (dUsed >= perDomCap && nd.cls !== 'only') return;
        if (!canPlaceStdAt(nd, minAutoDist)) return;
        const w = textW(nd.name, nd.cls !== 'shared' ? 600 : 400) + 10, h = 19;
        const hit = pushLabel('std', nd.id, [nd.name], candsAroundPoint(nd.tipX, nd.tipY, nd.sr, w, h, 'top'), 'l2:' + nd.id, {
          bold: nd.cls !== 'shared',
          gold: nd.role === 'gold',
          red: nd.cls === 'peer',
        }, null, 12, 6);
        if (hit) {
          labeledStdCenters.push([nd.tipX, nd.tipY]);
          domQuota.set(nd.row, dUsed + 1);
          autoCnt++;
        }
      });
    }

    tensor.lastDrawnLabels = drawnLabels;
    tensor.lastDrawnHeaders = drawnHeaders;
    tensor.lastWaypoints = drawOffscreenWaypoints(ctx, lay, fc, th, W, H, drawnLabels);
    syncNavHud();
  }

  // 확대 및 이동 시 화면 밖 주요 궤도/선택 노드를 테두리에 절제된 애니머스 전술 비콘으로 표시(클릭 시 해당 지점으로 시점 이동)
  function drawOffscreenWaypoints(ctx, lay, fc, th, W, H, drawnLabels) {
    const inView = (sx, sy) => isNodeOnScreen(sx, sy, W, H);
    const anyOffL1 = lay.l1.some(n => !inView(n.sx, n.sy));
    if (!anyOffL1 && cam.zoom <= 1.06 && Math.hypot(cam.panX, cam.panY) <= 18) return [];
    const raw = [];

    if (lay.activeStd != null) {
      const sn = lay.l2BySi.get(lay.activeStd);
      if (sn && !inView(sn.tipX, sn.tipY)) {
        raw.push({ id: 'WP:STD:' + sn.id, forId: sn.id, label: sn.name, sx: sn.tipX, sy: sn.tipY, x3: sn._xTip ?? sn.x3, y3: sn._y3 ?? sn.y3, z3: sn._z3 ?? sn.z3, tone: 'red', prio: 0, showTag: true, mustL1: false });
      }
    }

    if (lay.l1.length) {
      lay.l1.forEach(p => {
        if (!inView(p.sx, p.sy)) {
          const isKeep = fc.mode === 'none' || fc.keepL1.has(p.slot);
          raw.push({
            id: p.slot === 0 ? 'WP:OURS' : ('WP:L1:' + p.id),
            forId: p.id,
            label: p.slot === 0 ? `${p.org}(기준)` : p.org,
            sx: p.sx,
            sy: p.sy,
            x3: p._wx ?? p.x3,
            y3: p._wy ?? p.y3,
            z3: p._wz ?? p.z3,
            tone: p.slot === 0 ? 'gold' : (p.sec === 'life' ? 'life' : 'nonlife'),
            prio: p.slot === 0 ? 0.5 : (isKeep ? 1 : 2),
            showTag: isKeep,
            mustL1: isKeep,
          });
        }
      });
    }

    const offL3 = lay.l3.filter(n => !inView(n.sx, n.sy));
    if (offL3.length) {
      if (lay.l3Mode === 'chain' || offL3.length >= 3) {
        const mx = offL3.reduce((s, n) => s + n.sx, 0) / offL3.length;
        const my = offL3.reduce((s, n) => s + n.sy, 0) / offL3.length;
        const x3 = offL3.reduce((s, n) => s + (n._wx ?? n.x3), 0) / offL3.length;
        const y3 = offL3.reduce((s, n) => s + n.y3, 0) / offL3.length;
        const z3 = offL3.reduce((s, n) => s + n.z3, 0) / offL3.length;
        raw.push({
          id: 'WP:L3GRP',
          forId: '',
          label: lay.l3Mode === 'chain' ? t('grLayerL3Chain') : t('grWpL3Arc'),
          sx: mx,
          sy: my,
          x3,
          y3,
          z3,
          tone: lay.l3Mode === 'chain' ? 'red' : 'slate',
          prio: lay.l3Mode === 'chain' ? 1.5 : 3,
          showTag: true,
          mustL1: false,
        });
      } else {
        offL3.slice(0, 2).forEach(n => {
          raw.push({ id: 'WP:L3:' + n.id, forId: n.id, label: n.dom || n.name, sx: n.sx, sy: n.sy, x3: n._wx ?? n.x3, y3: n.y3, z3: n.z3, tone: 'slate', prio: 3, showTag: false, mustL1: false });
        });
      }
    }

    const keyOffStds = lay.l2
      .filter(n => n.si !== lay.activeStd && !inView(n.tipX, n.tipY) && (n.cls === 'only' || (fc.flt && fc.flt.has(n.si))))
      .sort((a, b) => (a.cls === 'only' ? -1 : 1) - (b.cls === 'only' ? -1 : 1) || b.peerRatio - a.peerRatio)
      .slice(0, 2);
    keyOffStds.forEach((sn, idx) => {
      raw.push({
        id: 'WP:KEY:' + sn.id,
        forId: sn.id,
        label: sn.name,
        sx: sn.tipX,
        sy: sn.tipY,
        x3: sn._xTip ?? sn.x3,
        y3: sn._y3 ?? sn.y3,
        z3: sn._z3 ?? sn.z3,
        tone: sn.role === 'gold' ? 'gold' : 'red',
        prio: 2.5 + idx,
        showTag: idx === 0,
        mustL1: false,
      });
    });

    if (!raw.length) return [];

    const cx = W * 0.5, cy = H * 0.5;
    const minBx = 16, maxBx = W - 16, minBy = 16, maxBy = H - 16;
    const hudBox = measureHudCanvasBox(W, H);
    const hudLeft = hudBox ? hudBox[0] - 8 : W + 100;
    const hudTop = hudBox ? hudBox[1] - 8 : H + 100;
    const placedWps = [];
    let tagCount = 0;
    let optCount = 0;

    raw.sort((a, b) => a.prio - b.prio).forEach(cand => {
      if (!cand.mustL1 && optCount >= 4 && placedWps.length >= 6) return;
      let dx = cand.sx - cx, dy = cand.sy - cy;
      if (Math.hypot(dx, dy) < 1) { dx = -1; dy = 0; }
      let tx = Infinity, ty = Infinity;
      if (dx > 0.001) tx = (maxBx - cx) / dx;
      else if (dx < -0.001) tx = (minBx - cx) / dx;
      if (dy > 0.001) ty = (maxBy - cy) / dy;
      else if (dy < -0.001) ty = (minBy - cy) / dy;
      const tHit = Math.min(tx, ty);
      if (!Number.isFinite(tHit) || tHit <= 0) return;
      let ex0 = cx + dx * tHit;
      let ey0 = cy + dy * tHit;
      if (ex0 > hudLeft && ey0 > hudTop) ey0 = Math.max(minBy, hudTop - 6);
      ex0 = Math.max(minBx, Math.min(maxBx, ex0));
      ey0 = Math.max(minBy, Math.min(maxBy, ey0));

      const minSep = cand.mustL1 ? 24 : 50;
      let ex = ex0, ey = ey0, okPos = !placedWps.some(p => Math.hypot(p.ex - ex, p.ey - ey) < minSep);
      if (!okPos && cand.mustL1) {
        const alongX = Math.abs(ey0 - minBy) < 2 || Math.abs(ey0 - maxBy) < 2;
        for (let step = 1; step <= 14 && !okPos; step++) {
          for (const sg of [1, -1]) {
            const delta = step * 26 * sg;
            let nx = alongX ? ex0 + delta : ex0;
            let ny = alongX ? ey0 : ey0 + delta;
            if (nx > hudLeft && ny > hudTop) ny = Math.max(minBy, hudTop - 6);
            nx = Math.max(minBx, Math.min(maxBx, nx));
            ny = Math.max(minBy, Math.min(maxBy, ny));
            if (!placedWps.some(p => Math.hypot(p.ex - nx, p.ey - ny) < 22)) {
              ex = nx; ey = ny; okPos = true; break;
            }
          }
        }
      }
      if (!okPos && !cand.mustL1) return;
      const ang = Math.atan2(dy, dx);
      const withTag = cand.showTag && tagCount < 5;
      if (withTag) tagCount++;
      if (!cand.mustL1) optCount++;
      placedWps.push(Object.assign({}, cand, { ex, ey, ang, withTag }));
    });

    ctx.save();
    placedWps.forEach(wp => {
      const isHov = tensor.hover && tensor.hover.kind === 'waypoint' && tensor.hover.id === wp.id;
      const col = wp.tone === 'gold'
        ? th.goldLine
        : wp.tone === 'red'
          ? th.red
          : wp.tone === 'life'
            ? th.lifeArc
            : wp.tone === 'nonlife'
              ? th.nonlifeArc
              : th.ink1;

      ctx.save();
      ctx.translate(wp.ex, wp.ey);
      ctx.rotate(wp.ang);
      ctx.globalAlpha = isHov ? 1 : 0.88;

      // 외향 전술 셰브론 화살촉 + 미니 다이아몬드 비콘
      ctx.beginPath();
      ctx.moveTo(-4, -5.5);
      ctx.lineTo(4.5, 0);
      ctx.lineTo(-4, 5.5);
      ctx.strokeStyle = isHov ? th.red : col;
      ctx.lineWidth = isHov ? 2.3 : 1.85;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(-5.5, 0);
      ctx.lineTo(-8.5, -3);
      ctx.lineTo(-11.5, 0);
      ctx.lineTo(-8.5, 3);
      ctx.closePath();
      ctx.fillStyle = isHov ? th.red : (wp.tone === 'gold' ? th.gold : col);
      ctx.fill();
      ctx.restore();

      let hitBox = [wp.ex - 12, wp.ey - 12, wp.ex + 12, wp.ey + 12];
      if (wp.withTag) {
        const shortLb = wp.label.length > 10 ? wp.label.slice(0, 9) + '…' : wp.label;
        ctx.font = `600 11.5px ${th.fontKo}`;
        const tw = ctx.measureText(shortLb).width + 12;
        const thBox = 19;
        const inX = wp.ex - Math.cos(wp.ang) * (tw * 0.5 + 14);
        const inY = wp.ey - Math.sin(wp.ang) * (thBox * 0.5 + 12);
        const bx0 = Math.max(6, Math.min(W - tw - 6, inX - tw * 0.5));
        const by0 = Math.max(6, Math.min((bx0 + tw > hudLeft ? hudTop - thBox - 4 : H - thBox - 6), inY - thBox * 0.5));
        const tagBox = [bx0 - 4, by0 - 3, bx0 + tw + 4, by0 + thBox + 3];
        const hitsLabel = (drawnLabels || []).some(lb => boxOv(tagBox, lb.box));

        if (!hitsLabel) {
          ctx.save();
          ctx.globalAlpha = isHov ? 0.98 : 0.86;
          ctx.fillStyle = th.glassReadout;
          ctx.fillRect(bx0, by0, tw, thBox);
          ctx.fillStyle = isHov ? th.red : col;
          ctx.fillRect(bx0, by0, 2.4, thBox);
          ctx.strokeStyle = isHov ? th.red : th.line2;
          ctx.lineWidth = 0.8;
          ctx.strokeRect(bx0, by0, tw, thBox);
          ctx.fillStyle = th.ink0;
          ctx.textBaseline = 'middle';
          ctx.textAlign = 'left';
          ctx.fillText(shortLb, bx0 + 6.5, by0 + thBox * 0.5 + 0.5);
          ctx.restore();

          hitBox = [
            Math.min(hitBox[0], bx0),
            Math.min(hitBox[1], by0),
            Math.max(hitBox[2], bx0 + tw),
            Math.max(hitBox[3], by0 + thBox),
          ];
        }
      }
      wp.box = hitBox;
    });
    ctx.restore();
    return placedWps;
  }

  function clampPanBounds(px, py, zVal) {
    const z = Math.max(0.58, zVal || 1);
    const maxPX = Math.max(260, (tensor.W || 860) * Math.max(0.32, (z - 0.42) * 0.78));
    const maxPY = Math.max(210, (tensor.H || 620) * Math.max(0.32, (z - 0.42) * 0.78));
    return [
      Math.max(-maxPX, Math.min(maxPX, px)),
      Math.max(-maxPY, Math.min(maxPY, py)),
    ];
  }

  function zoomAroundPoint(nextZoomRaw, mx, my, immediate) {
    const z0 = immediate ? (cam.zoom || cam.targetZoom || 1) : (cam.targetZoom || cam.zoom || 1);
    const z1 = Math.max(0.58, Math.min(3.5, nextZoomRaw));
    if (Math.abs(z1 - z0) < 0.0005 && !immediate) return;
    const meta = tensor.lastProjMeta;
    const cx0 = meta ? meta.cx0 : (tensor.W || 800) * 0.5;
    const cy0 = meta ? meta.cy0 : (tensor.H || 600) * 0.5;
    const basePX = immediate ? cam.panX : cam.targetPanX;
    const basePY = immediate ? cam.panY : cam.targetPanY;
    const r = z1 / z0;
    const rawPX = (mx - cx0) - (mx - cx0 - basePX) * r;
    const rawPY = (my - cy0) - (my - cy0 - basePY) * r;
    const [clampedPX, clampedPY] = z1 < 1.02
      ? clampPanBounds(rawPX * Math.max(0, (z1 - 0.58) / 0.44), rawPY * Math.max(0, (z1 - 0.58) / 0.44), z1)
      : clampPanBounds(rawPX, rawPY, z1);
    tensor.focusZone = null;
    cam.targetZoom = z1;
    cam.targetPanX = clampedPX;
    cam.targetPanY = clampedPY;
    if (immediate || (document.documentElement.dataset.motion || 'on') === 'off') {
      cam.zoom = z1;
      cam.panX = clampedPX;
      cam.panY = clampedPY;
      drawTensorFrame(performance.now());
      if (tensor.hover) updateCanvasHudProxy(tensor.hover);
    } else {
      scheduleTensorTick(false);
    }
  }

  function pinchZoomAndPan(scaleRatio, mx, my, dPanX, dPanY) {
    const z0 = cam.zoom || cam.targetZoom || 1;
    const z1 = Math.max(0.58, Math.min(3.5, z0 * scaleRatio));
    const meta = tensor.lastProjMeta;
    const cx0 = meta ? meta.cx0 : (tensor.W || 800) * 0.5;
    const cy0 = meta ? meta.cy0 : (tensor.H || 600) * 0.5;
    const r = z1 / z0;
    const rawPX = (mx - cx0) - (mx - cx0 - cam.panX) * r + dPanX;
    const rawPY = (my - cy0) - (my - cy0 - cam.panY) * r + dPanY;
    const [clampedPX, clampedPY] = clampPanBounds(rawPX, rawPY, z1);
    tensor.focusZone = null;
    cam.zoom = cam.targetZoom = z1;
    cam.panX = cam.targetPanX = clampedPX;
    cam.panY = cam.targetPanY = clampedPY;
    drawTensorFrame(performance.now());
  }

  function flyToWorldPoint(x3, y3, z3, targetZOverride) {
    if (!tensor.lay) return;
    tensor.autoSpin = false;
    tensor.focusZone = null;
    const z1 = targetZOverride != null ? targetZOverride : Math.max(1.22, cam.targetZoom);
    const cy = Math.cos(cam.targetYaw), sy = Math.sin(cam.targetYaw);
    const cp = Math.cos(cam.targetPitch), sp = Math.sin(cam.targetPitch);
    const frontness = Math.pow(Math.max(0, 1 - Math.hypot(cam.targetYaw / 0.28, cam.targetPitch / 0.24)), 2);
    const persp = 1 - frontness;
    const rx = z3 * cy - x3 * sy;
    const d0 = -z3 * sy - x3 * cy;
    const ry = y3 * cp + d0 * sp;
    const rz = -y3 * sp + d0 * cp;
    const k = FOV_DIST / Math.max(380, FOV_DIST + rz * persp);
    const ux = rx * k, uy = ry * k;
    const meta = tensor.lastProjMeta;
    const fitS = meta ? meta.fitScale : 1;
    const midX = meta ? meta.midUnitX : 0;
    const midY = meta ? meta.midUnitY : 0;
    const s1 = fitS * z1;
    const rawPX = -(ux - midX) * s1;
    const rawPY = -(uy - midY) * s1;
    const [px, py] = clampPanBounds(rawPX, rawPY, z1);
    cam.targetZoom = z1;
    cam.targetPanX = px;
    cam.targetPanY = py;
    if ((document.documentElement.dataset.motion || 'on') === 'off') {
      cam.zoom = z1; cam.panX = px; cam.panY = py;
      syncCamBar();
      drawTensorFrame(performance.now());
    } else {
      syncCamBar();
      scheduleTensorTick(true);
    }
  }

  function stepOrbit(dYaw, dPitch) {
    tensor.autoSpin = false;
    tensor.focusZone = null;
    cam.mode = 'free';
    cam.targetYaw = Math.max(-1.46, Math.min(1.46, cam.targetYaw + dYaw));
    cam.targetPitch = Math.max(-0.62, Math.min(0.76, cam.targetPitch + dPitch));
    if ((document.documentElement.dataset.motion || 'on') === 'off') {
      cam.yaw = cam.targetYaw;
      cam.pitch = cam.targetPitch;
      syncCamBar();
      drawTensorFrame(performance.now());
    } else {
      syncCamBar();
      scheduleTensorTick(true);
    }
  }

  function setFocusZone(zone) {
    tensor.autoSpin = false;
    if (!zone || tensor.focusZone === zone) {
      tensor.focusZone = null;
      setCamPreset('reset');
      return;
    }
    tensor.focusZone = zone;
    cam.mode = 'free';
    const W = tensor.W || 900;
    const H = tensor.H || 600;
    const lay = tensor.lay;
    const nOrgs = lay ? lay.l1.length : (sceneOf(ensureGraph(), App.ctx()).types.length || 2);
    const uDensity = Math.max(0, Math.min(1, (nOrgs - 2.5) / 1.5));
    const uMany = Math.max(0, Math.min(1, (nOrgs - 8) / 4));

    const hudBoxFocus = measureHudCanvasBox(W, H);
    const hudLiftL2 = hudBoxFocus ? -Math.round(Math.max(0, Math.min(6, (410 - H) * 0.10))) : 0;

    const uShortL1 = Math.max(0, Math.min(1, (410 - H) / 70));
    const zShortL1 = 1 - 0.11 * uShortL1;
    const vennZoomBoost = (lay && lay.layoutMode === 'venn' && uMany === 0) ? 0.04 * uDensity : 0;
    const vennZoomBoostL1 = vennZoomBoost * (1 - uShortL1);
    if (zone === 'l1') {
      cam.targetYaw = lerp(-0.22, -0.58, uDensity);
      cam.targetPitch = lerp(0.22, 0.18, uDensity);
      cam.targetZoom = lerp((lerp(1.28, 1.18, uDensity) + vennZoomBoostL1) * zShortL1, 1.05, uMany);
      cam.targetPanX = Math.round(W * lerp(lerp(0.16, 0.12, uDensity), 0.08, uMany));
      cam.targetPanY = 0;
    } else if (zone === 'l2') {
      const isSpec = !!(lay && lay.layoutMode === 'spectrum');
      const uShortH = Math.max(0, Math.min(1, (430 - H) / 80));
      const zShort = lerp(1 - 0.07 * uShortH, 1, uDensity);
      cam.targetYaw = isSpec ? lerp(-0.34, -0.54, uDensity) : lerp(-0.34, -0.92, uDensity);
      cam.targetPitch = lerp(0.25, 0.16, uDensity);
      cam.targetZoom = lerp(lerp(1.38, 1.14, uDensity) * zShort, 1.05, uMany);
      cam.targetPanX = Math.round(W * lerp(0.02, 0, uDensity));
      cam.targetPanY = hudLiftL2;
    } else if (zone === 'l3') {
      cam.targetYaw = lerp(-0.46, -0.56, uDensity);
      cam.targetPitch = lerp(0.16, 0.14, uDensity);
      cam.targetZoom = lerp(lerp(1.30, 1.18, uDensity) + vennZoomBoost, 1.10, uMany);
      cam.targetPanX = -Math.round(W * lerp(0.17, 0.13, uDensity));
      cam.targetPanY = 0;
    }
    if ((document.documentElement.dataset.motion || 'on') === 'off') {
      cam.yaw = cam.targetYaw; cam.pitch = cam.targetPitch;
      cam.zoom = cam.targetZoom; cam.panX = cam.targetPanX; cam.panY = cam.targetPanY;
      syncCamBar();
      drawTensorFrame(performance.now());
    } else {
      syncCamBar();
      scheduleTensorTick(true);
    }
  }

  function toggleAutoSpin() {
    tensor.autoSpin = !tensor.autoSpin;
    tensor.lastSpinAt = performance.now();
    if (tensor.autoSpin) {
      cam.mode = 'free';
      if ((document.documentElement.dataset.motion || 'on') === 'off') {
        // 애니메이션 끔 상태에서는 1회 부드러운 각도 스텝으로 대체
        tensor.autoSpin = false;
        stepOrbit(0.24, 0);
        return;
      }
      syncCamBar();
      scheduleTensorTick(true);
    } else {
      syncCamBar();
      syncNavHud();
    }
  }

  function setDragMode(dm) {
    tensor.dragMode = dm === 'pan' ? 'pan' : 'orbit';
    syncCamBar();
  }

  function navHudHTML() {
    const zp = Math.round((cam.zoom || 1) * 100) + '%';
    const fz = tensor.focusZone;
    const ic = d => `<svg width="11" height="11" viewBox="0 0 12 12" aria-hidden="true"><path d="${d}" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
    return `<div class="gr-nav-hud" id="gr-nav-hud" role="toolbar" aria-label="${esc(t('grNavHudAria'))}">
      <div class="gr-nh-zones" role="group">
        <button type="button" class="gr-nh-z${fz === 'l1' ? ' is-on' : ''}" data-gr-focus-zone="l1" aria-pressed="${fz === 'l1'}">${esc(t('grNavFocusL1'))}</button>
        <button type="button" class="gr-nh-z${fz === 'l2' ? ' is-on' : ''}" data-gr-focus-zone="l2" aria-pressed="${fz === 'l2'}">${esc(t('grNavFocusL2'))}</button>
        <button type="button" class="gr-nh-z${fz === 'l3' ? ' is-on' : ''}" data-gr-focus-zone="l3" aria-pressed="${fz === 'l3'}">${esc(t('grNavFocusL3'))}</button>
      </div>
      <span class="gr-nh-sep" aria-hidden="true"></span>
      <div class="gr-nh-pad" role="group">
        <button type="button" class="gr-nh-b" data-gr-orbit="left" aria-label="${esc(t('grNavYawL'))}" title="${esc(t('grNavYawL'))}">${ic('M7.8 2.5L4.2 6l3.6 3.5')}</button>
        <button type="button" class="gr-nh-b" data-gr-orbit="up" aria-label="${esc(t('grNavPitchU'))}" title="${esc(t('grNavPitchU'))}">${ic('M2.5 7.8L6 4.2l3.5 3.6')}</button>
        <button type="button" class="gr-nh-b" data-gr-cam="reset" aria-label="${esc(t('grNavCenter'))}" title="${esc(t('grNavCenter'))}">${ic('M6 2.2v1.6M6 8.2v1.6M2.2 6h1.6M8.2 6h1.6M6 4.6a1.4 1.4 0 1 0 0 2.8 1.4 1.4 0 0 0 0-2.8z')}</button>
        <button type="button" class="gr-nh-b" data-gr-orbit="down" aria-label="${esc(t('grNavPitchD'))}" title="${esc(t('grNavPitchD'))}">${ic('M2.5 4.2L6 7.8l3.5-3.6')}</button>
        <button type="button" class="gr-nh-b" data-gr-orbit="right" aria-label="${esc(t('grNavYawR'))}" title="${esc(t('grNavYawR'))}">${ic('M4.2 2.5L7.8 6l-3.6 3.5')}</button>
        <button type="button" class="gr-nh-b gr-nh-spin${tensor.autoSpin ? ' is-on' : ''}" data-gr-orbit="spin" aria-pressed="${tensor.autoSpin}" title="${esc(t('grNavSpin'))}">${esc(t('grNavSpin'))}</button>
      </div>
      <span class="gr-nh-sep" aria-hidden="true"></span>
      <div class="gr-nh-zoom" role="group">
        <button type="button" class="gr-nh-b" data-gr-zoom-step="-1" aria-label="${esc(t('grNavZoomOut'))}" title="${esc(t('grNavZoomOut'))}">${ic('M2.8 6h6.4')}</button>
        <button type="button" class="gr-nh-pct" data-gr-cam="reset" id="gr-nh-pct" title="${esc(t('grNavCenter'))}">${zp}</button>
        <button type="button" class="gr-nh-b" data-gr-zoom-step="1" aria-label="${esc(t('grNavZoomIn'))}" title="${esc(t('grNavZoomIn'))}">${ic('M6 2.8v6.4M2.8 6h6.4')}</button>
      </div>
    </div>`;
  }

  function syncNavHud() {
    const hud = lastCenterEl && lastCenterEl.querySelector('#gr-nav-hud');
    if (!hud) return;
    const pctEl = hud.querySelector('#gr-nh-pct');
    if (pctEl) pctEl.textContent = Math.round((cam.zoom || 1) * 100) + '%';
    const spinBtn = hud.querySelector('[data-gr-orbit="spin"]');
    if (spinBtn) {
      spinBtn.classList.toggle('is-on', !!tensor.autoSpin);
      spinBtn.setAttribute('aria-pressed', String(!!tensor.autoSpin));
    }
    hud.querySelectorAll('[data-gr-focus-zone]').forEach(b => {
      const on = b.dataset.grFocusZone === tensor.focusZone;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-pressed', String(on));
    });
  }

  function scheduleTensorTick(kickPulse) {
    if (kickPulse) tensor.pulseUntil = performance.now() + 8000;
    if (tensor.raf) return;
    const step = now => {
      tensor.raf = 0;
      if (App.state.tab !== 'graph' || state.preset !== 'cover' || !tensor.canvas || !tensor.canvas.isConnected) return;
      const motion = document.documentElement.dataset.motion || 'on';
      const k = motion === 'off' ? 1 : (motion === 'calm' ? 0.34 : 0.22);

      let moving = false;
      if (tensor.autoSpin && motion !== 'off') {
        const dt = Math.min(48, Math.max(8, now - (tensor.lastSpinAt || now)));
        tensor.lastSpinAt = now;
        let nextY = cam.targetYaw + tensor.autoSpinDir * dt * 0.00028;
        if (nextY > 0.24) { nextY = 0.24; tensor.autoSpinDir = -1; }
        else if (nextY < -0.92) { nextY = -0.92; tensor.autoSpinDir = 1; }
        cam.targetYaw = nextY;
        moving = true;
      }
      const stepParam = (cur, tgt, eps) => {
        if (Math.abs(tgt - cur) <= eps) return tgt;
        moving = true;
        return cur + (tgt - cur) * k;
      };
      cam.yaw = stepParam(cam.yaw, cam.targetYaw, 0.0006);
      cam.pitch = stepParam(cam.pitch, cam.targetPitch, 0.0006);
      cam.zoom = stepParam(cam.zoom, cam.targetZoom, 0.0006);
      cam.panX = stepParam(cam.panX, cam.targetPanX, 0.08);
      cam.panY = stepParam(cam.panY, cam.targetPanY, 0.08);
      cam.beta = stepParam(cam.beta, cam.targetBeta, 0.004);

      if (tensor.prevPos && tensor.morphDur > 0 && now - tensor.morphStart < tensor.morphDur) moving = true;
      const pulsing = motion === 'on' && now < tensor.pulseUntil && (state.selStd != null || state.selNode != null || state.selGroup != null || tensor.hover != null);

      drawTensorFrame(now);
      if (moving && tensor.hover) updateCanvasHudProxy(tensor.hover);
      if (moving || pulsing || tensor.autoSpin) tensor.raf = requestAnimationFrame(step);
    };
    tensor.raf = requestAnimationFrame(step);
  }

  function setLayoutPref(pref) {
    const sc = sceneOf(ensureGraph(), App.ctx());
    const valid = pref === 'venn' || pref === 'constellation' || pref === 'spectrum' ? pref : 'auto';
    const prevResolved = resolveLayoutMode(sc);
    cam.layoutPref = valid;
    const nextResolved = resolveLayoutMode(sc);
    if (nextResolved !== 'venn' && state.selGroup) {
      state.selGroup = null;
      if (App.state.sel.graph && String(App.state.sel.graph).startsWith('grp:')) {
        App.unselect({ restoreFocus: false });
      }
    }
    syncCamBar();
    syncLegend();
    if (prevResolved !== nextResolved) {
      rebuildTensor(true);
    } else {
      drawTensorFrame(performance.now());
    }
  }

  function setCamPreset(modeName) {
    tensor.autoSpin = false;
    tensor.focusZone = null;
    if (modeName === 'reset') {
      cam.mode = 'iso';
      cam.targetYaw = CAM_PRESETS.iso.yaw;
      cam.targetPitch = CAM_PRESETS.iso.pitch;
      cam.targetZoom = 1;
      cam.targetPanX = 0;
      cam.targetPanY = 0;
    } else if (CAM_PRESETS[modeName]) {
      cam.mode = modeName;
      cam.targetYaw = CAM_PRESETS[modeName].yaw;
      cam.targetPitch = CAM_PRESETS[modeName].pitch;
      if (modeName === 'front') { cam.targetPanX = 0; cam.targetPanY = 0; }
    }
    if ((document.documentElement.dataset.motion || 'on') === 'off') {
      cam.yaw = cam.targetYaw; cam.pitch = cam.targetPitch;
      cam.zoom = cam.targetZoom; cam.panX = cam.targetPanX; cam.panY = cam.targetPanY;
      syncCamBar();
      syncNavHud();
      drawTensorFrame(performance.now());
      return;
    }
    syncCamBar();
    syncNavHud();
    scheduleTensorTick(true);
  }

  function setBundleMode(bm) {
    cam.bundleMode = bm === 'curve' ? 'curve' : 'bundle';
    cam.targetBeta = cam.bundleMode === 'bundle' ? 0.82 : 0.0;
    if ((document.documentElement.dataset.motion || 'on') === 'off') {
      cam.beta = cam.targetBeta;
      syncCamBar();
      syncLegend();
      drawTensorFrame(performance.now());
      return;
    }
    syncCamBar();
    syncLegend();
    scheduleTensorTick(true);
  }

  function tensorHitAt(x, y) {
    const lay = tensor.lay;
    if (!lay) return null;

    if (tensor.lastWaypoints && tensor.lastWaypoints.length) {
      for (let i = 0; i < tensor.lastWaypoints.length; i++) {
        const wp = tensor.lastWaypoints[i];
        if (wp.box && x >= wp.box[0] && x <= wp.box[2] && y >= wp.box[1] && y <= wp.box[3]) {
          return { kind: 'waypoint', id: wp.id, wp };
        }
      }
    }

    let direct = null, directScore = Infinity;
    lay.l2.forEach(nd => {
      const d = Math.hypot(x - (nd.tipX ?? nd.sx), y - (nd.tipY ?? nd.sy));
      if (d <= Math.max(nd.sr + 1.5, 8.2)) {
        const sc2 = d + (nd.rz || 0) * 0.002;
        if (sc2 < directScore) { directScore = sc2; direct = { kind: 'std', si: nd.si, id: nd.id }; }
      }
    });
    lay.l1.forEach(nd => {
      const d = Math.hypot(x - nd.sx, y - nd.sy);
      if (d <= nd.sr + 3 && d < directScore) {
        directScore = d;
        direct = { kind: 'l1', slot: nd.slot, vi: nd.vi, id: nd.id };
      }
    });
    lay.l3.forEach(nd => {
      const d = Math.hypot(x - nd.sx, y - nd.sy);
      const hitR = (nd.kind === 'more' || nd.kind === 'secMore') ? 14 : nd.sr + 2.5;
      if (d <= hitR && d < directScore) {
        directScore = d;
        if (nd.kind === 'hub') direct = { kind: 'l3Hub', dom: nd.dom, id: nd.id };
        else if (nd.kind === 'secHub') direct = { kind: 'secHub', sec: nd.sec, id: nd.id };
        else if (nd.kind === 'secMore') direct = { kind: 'secHub', sec: nd.sec, id: nd.id };
        else if (nd.kind === 'more') direct = { kind: 'l3More', id: nd.id, vi: nd.vi };
        else direct = { kind: 'l3Node', ni: nd.ni, id: nd.id };
      }
    });
    if (direct) return direct;

    for (let i = tensor.lastDrawnLabels.length - 1; i >= 0; i--) {
      const lb = tensor.lastDrawnLabels[i];
      if (lb.hoverOnly) continue;
      const b = lb.box;
      if (x < b[0] || x > b[2] || y < b[1] || y > b[3]) continue;
      if (lb.type === 'std') {
        const si = ensureGraph().byId.get(lb.for);
        if (si != null) return { kind: 'std', si, id: lb.for };
      } else if (lb.type === 'grp') {
        return { kind: 'grp', key: lb.for, id: lb.for };
      } else if (lb.type === 'l1') {
        const hit = lay.l1.find(n => n.id === lb.for);
        if (hit) return { kind: 'l1', slot: hit.slot, vi: hit.vi, id: hit.id };
      } else if (lb.type === 'l3Hub') {
        return { kind: 'l3Hub', dom: lb.for.slice(4), id: lb.for };
      } else if (lb.type === 'secHub') {
        const hit = lay.l3.find(n => n.id === lb.for && n.kind === 'secHub');
        if (hit) return { kind: 'secHub', sec: hit.sec, id: hit.id };
      } else if (lb.type === 'rowHead' && lb.dom) {
        return { kind: 'domHead', dom: lb.dom, id: lb.for };
      } else if (lb.type === 'l3Rider' || lb.type === 'l3Ben' || lb.type === 'l3') {
        const hit = lay.l3.find(n => n.id === lb.for && n.ni != null);
        if (hit) return { kind: 'l3Node', ni: hit.ni, id: hit.id };
      } else if (lb.type === 'l3More') {
        const hit = lay.l3.find(n => n.id === lb.for);
        if (hit && hit.kind === 'secMore') return { kind: 'secHub', sec: hit.sec, id: hit.id };
        if (hit) return { kind: 'l3More', id: hit.id, vi: hit.vi };
      }
    }

    let best = null, bestScore = Infinity;
    lay.l2.forEach(nd => {
      const d = Math.hypot(x - (nd.tipX ?? nd.sx), y - (nd.tipY ?? nd.sy));
      const lim = Math.max(nd.sr + 4.5, 11.5);
      if (d <= lim) {
        const sc2 = d + (nd.rz || 0) * 0.002;
        if (sc2 < bestScore) { bestScore = sc2; best = { kind: 'std', si: nd.si, id: nd.id }; }
      }
    });
    lay.l1.forEach(nd => {
      const d = Math.hypot(x - nd.sx, y - nd.sy);
      if (d <= Math.max(nd.sr + 5, 13) && d < bestScore) {
        bestScore = d;
        best = { kind: 'l1', slot: nd.slot, vi: nd.vi, id: nd.id };
      }
    });
    lay.l3.forEach(nd => {
      const lim = (nd.kind === 'more' || nd.kind === 'secMore') ? 18 : Math.max(nd.sr + 5, 12);
      const d = Math.hypot(x - nd.sx, y - nd.sy);
      if (d <= lim && d < bestScore) {
        bestScore = d;
        if (nd.kind === 'hub') best = { kind: 'l3Hub', dom: nd.dom, id: nd.id };
        else if (nd.kind === 'secHub' || nd.kind === 'secMore') best = { kind: 'secHub', sec: nd.sec, id: nd.id };
        else if (nd.kind === 'more') best = { kind: 'l3More', id: nd.id, vi: nd.vi };
        else best = { kind: 'l3Node', ni: nd.ni, id: nd.id };
      }
    });
    if (best) return best;

    const arcs = (tensor.lastRelArcs || []).concat(tensor.ambientRelArcs || []);
    for (const arc of arcs) {
      if (arc.eIdx < 0) continue;
      for (let k = 1; k <= 12; k++) {
        const [px, py] = cubicAt2D(arc.s0, arc.sc1, arc.sc2, arc.s3, k / 12);
        if (Math.hypot(x - px, y - py) <= 6) return { kind: 'edge', key: 'e:' + arc.eIdx };
      }
    }
    return null;
  }

  function sameTensorHover(a, b) {
    if (!a && !b) return true;
    if (!a || !b) return false;
    return a.kind === b.kind && a.id === b.id && a.key === b.key;
  }

  function updateCanvasHudProxy(h) {
    const proxy = tensor.proxy;
    const lay = tensor.lay;
    if (!proxy || !lay || !h) {
      App.aim.hide();
      App.aim.hideTip();
      return;
    }
    const g = ensureGraph();
    const c = App.ctx();
    let sx = 0, sy = 0, sr = 10, shape = 'circle', title = '', sub = '', chips = null;
    if (h.kind === 'std') {
      const nd = lay.l2BySi.get(h.si);
      if (!nd) return;
      sx = nd.tipX ?? nd.sx; sy = nd.tipY ?? nd.sy; sr = nd.sr;
      title = nd.name;
      const grpName = groupLines(lay.sc, lay.sc.groupMap.get(nd.group))[0];
      const coronaTx = (usePrevalenceBins(nd.nPeer) || lay.layoutMode !== 'venn') && (nd.nLifePeers > 0 || nd.nNonlifePeers > 0)
        ? t('grCoronaRingTpl', { lk: fmt(nd.kpLife), ln: fmt(nd.nLifePeers), nk: fmt(nd.kpNonlife), nn: fmt(nd.nNonlifePeers) })
        : '';
      sub = [nd.dom, nd.btype, grpName, coronaTx].concat(markLines(g, c, lay.sc, lay.jd.per, nd.si)).filter(Boolean).join(' / ');
      const vc = verdictChips(lay.jd.per, nd.si);
      if (vc.length) chips = vc.slice(0, 3);
    } else if (h.kind === 'grp') {
      const cl = lay.clusterByKey.get(h.key);
      if (!cl) return;
      sx = cl.sx; sy = cl.sy; sr = Math.min(28, cl.sr * 0.45);
      title = cl.title;
      sub = [cl.sub, domCountText(g, cl.members)].filter(Boolean).join(' / ');
    } else if (h.kind === 'l1') {
      const nd = lay.l1BySlot.get(h.slot);
      if (!nd) return;
      sx = nd.sx; sy = nd.sy; sr = nd.sr + 3;
      title = `${nd.org} / ${nd.varName}`;
      sub = [t('grAnchorHeldTpl', { n: fmt(nd.heldCount) }), t('grL1ClickTip')].filter(Boolean).join(' / ');
    } else if (h.kind === 'waypoint' && h.wp) {
      sx = h.wp.ex; sy = h.wp.ey; sr = 10; shape = 'rect';
      title = h.wp.label;
      sub = t('grWpFlyTip');
    } else if (h.kind === 'l3Hub' || h.kind === 'domHead') {
      const hub = lay.l3.find(n => n.kind === 'hub' && n.dom === h.dom);
      const lb = tensor.lastDrawnHeaders.find(x => x.dom === h.dom);
      shape = 'rect';
      if (h.kind === 'domHead' && lb) {
        sx = (lb.box[0] + lb.box[2]) * 0.5; sy = (lb.box[1] + lb.box[3]) * 0.5; sr = 12;
      } else if (hub) {
        sx = hub.sx; sy = hub.sy; sr = hub.sr + 2;
      } else return;
      title = h.dom;
      sub = [hub ? hub.sub : '', t('grHubTip')].filter(Boolean).join(' / ');
    } else if (h.kind === 'secHub') {
      const sh = lay.l3.find(n => n.kind === 'secHub' && n.sec === h.sec);
      if (!sh) return;
      sx = sh.sx; sy = sh.sy; sr = sh.sr + 2; shape = 'rect';
      title = sh.name;
      sub = [sh.sub, t('grSecHubOpenTip')].filter(Boolean).join(' / ');
    } else if (h.kind === 'l3Node') {
      const nd = lay.l3.find(n => n.ni === h.ni);
      if (!nd) return;
      sx = nd.sx; sy = nd.sy; sr = nd.sr + 2;
      shape = nd.kind === 'ben' ? 'circle' : 'rect';
      title = nd.fullName || nd.name;
      sub = [nd.org, g.kindLabels[g.N[nd.ni].k], t('grExpSumTip')].filter(Boolean).join(' / ');
    } else if (h.kind === 'l3More') {
      const nd = lay.l3.find(n => n.id === h.id);
      if (!nd) return;
      sx = nd.sx; sy = nd.sy; sr = 14; shape = 'rect';
      title = nd.name;
      sub = t('grExpSumTip');
    } else if (h.kind === 'edge' && h.key && h.key.startsWith('e:')) {
      const e = g.E[+h.key.slice(2)];
      if (!e) return;
      const arc = (tensor.lastRelArcs || []).concat(tensor.ambientRelArcs || []).find(a => a.eIdx === e.i);
      if (!arc) return;
      const [mx, my] = cubicAt2D(arc.s0, arc.sc1, arc.sc2, arc.s3, 0.5);
      sx = mx; sy = my; sr = 6;
      title = e.p['관계'] === '통합' ? t('grLgRelUni') : t('grLgRelInc');
      sub = `${g.N[e.s].l} -> ${g.N[e.t].l}`;
    } else return;

    proxy.style.transform = `translate3d(${(sx - sr).toFixed(1)}px, ${(sy - sr).toFixed(1)}px, 0)`;
    proxy.style.width = `${(sr * 2).toFixed(1)}px`;
    proxy.style.height = `${(sr * 2).toFixed(1)}px`;
    proxy.dataset.aim = shape;
    proxy.dataset.tipTitle = title;
    proxy.dataset.tipSub = sub;
    if (chips) proxy.dataset.tipChips = JSON.stringify(chips);
    else delete proxy.dataset.tipChips;

    if (h.kind === 'edge') App.aim.hide();
    else App.aim.set(proxy);
    App.aim.showTip(proxy);
  }

  function activateTensorHit(h, tapClientY) {
    const g = ensureGraph();
    const selOpts = { animate: true, focus: false, tapClientY };
    if (!h) {
      if (App.state.sel.graph != null || state.selStd != null || state.selNode != null || state.selEdge != null || state.selGroup != null) {
        App.unselect({ restoreFocus: false });
      }
      return;
    }
    if (h.kind === 'waypoint' && h.wp) {
      flyToWorldPoint(h.wp.x3, h.wp.y3, h.wp.z3);
      return;
    }
    if (h.kind === 'std') {
      if (state.selStd === h.si && state.selNode == null && App.state.sel.graph === 'n:' + g.N[h.si].id) {
        App.unselect({ restoreFocus: false });
        return;
      }
      netSelectStd(h.si, { tapClientY });
      return;
    }
    if (h.kind === 'grp') {
      if (state.selGroup === h.key && App.state.sel.graph === 'grp:' + h.key) {
        App.unselect({ restoreFocus: false });
        return;
      }
      pushUndo();
      clearSel();
      state.selGroup = h.key;
      syncCoverTrail();
      rebuildTensor(false);
      refreshTrail();
      App.select('grp:' + h.key, selOpts);
      return;
    }
    if (h.kind === 'l1') {
      if (state.selNode === h.vi && state.selStd == null && App.state.sel.graph === 'n:' + g.N[h.vi].id) {
        App.unselect({ restoreFocus: false });
        return;
      }
      pushUndo();
      clearSel();
      state.selNode = h.vi;
      tensor.kbCursor = { kind: 'l1', id: h.id };
      recordTrail(fullVarName(g, h.vi), true);
      rebuildTensor(false);
      refreshTrail();
      App.select('n:' + g.N[h.vi].id, selOpts);
      return;
    }
    if (h.kind === 'secHub') {
      pushUndo();
      state.expSec = state.expSec === h.sec ? null : h.sec;
      tensor.kbCursor = { kind: 'secHub', id: 'SEC:' + h.sec };
      rebuildTensor(false);
      if (state.selStd != null && g.N[state.selStd]) {
        App.select('n:' + g.N[state.selStd].id, { animate: false, push: false, focus: false, tapClientY });
      }
      return;
    }
    if (h.kind === 'l3Hub' || h.kind === 'domHead') {
      const fKey = 'dom:' + h.dom;
      pushUndo();
      state.filter = state.filter === fKey ? null : fKey;
      syncLeftActive();
      syncFilterDefaultPanel();
      scheduleTensorTick(false);
      return;
    }
    if (h.kind === 'l3Node') {
      const keepStd = state.selStd;
      const keepExpSec = state.expSec;
      if (state.selNode === h.ni && App.state.sel.graph === 'n:' + g.N[h.ni].id) {
        if (keepStd != null) {
          netSelectStd(keepStd, { tapClientY });
          state.expSec = keepExpSec;
          rebuildTensor(false);
        } else {
          App.unselect({ restoreFocus: false });
        }
        return;
      }
      pushUndo();
      state.selNode = h.ni;
      state.selEdge = null;
      state.selStd = keepStd;
      tensor.kbCursor = { kind: 'l3Node', id: h.id };
      syncCoverTrail();
      refreshTrail();
      scheduleTensorTick(true);
      App.select('n:' + g.N[h.ni].id, selOpts);
      return;
    }
    if (h.kind === 'l3More') {
      if (h.vi != null) netOpenVariant(h.vi);
      return;
    }
    if (h.kind === 'edge') {
      if (state.selEdge === h.key && App.state.sel.graph === 'edge:' + h.key) {
        App.unselect({ restoreFocus: false });
        return;
      }
      pushUndo();
      state.selEdge = h.key;
      scheduleTensorTick(false);
      App.select('edge:' + h.key, selOpts);
    }
  }

  function bindTensorCanvasEvents(canvas) {
    if (!canvas || canvas.dataset.grBound) return;
    canvas.dataset.grBound = '1';

    const activePts = new Map();
    let pinchState = null;
    let lastTouchTap = null;

    canvas.addEventListener('contextmenu', e => {
      e.preventDefault();
    });

    canvas.addEventListener('touchstart', e => {
      if (e.touches && e.touches.length >= 2) e.preventDefault();
    }, { passive: false });

    canvas.addEventListener('touchmove', e => {
      if (e.touches && e.touches.length >= 2) e.preventDefault();
    }, { passive: false });

    const measurePinch = () => {
      const it = activePts.values();
      const a = it.next().value, b = it.next().value;
      if (!a || !b) return null;
      const r = canvas.getBoundingClientRect();
      const dist = Math.max(12, Math.hypot(b.x - a.x, b.y - a.y));
      const mx = (a.x + b.x) * 0.5 - r.left;
      const my = (a.y + b.y) * 0.5 - r.top;
      return { dist, mx, my };
    };

    canvas.addEventListener('pointerdown', e => {
      if (e.pointerType !== 'touch' && e.button !== 0 && e.button !== 1 && e.button !== 2) return;
      tensor.autoSpin = false;
      syncNavHud();
      activePts.set(e.pointerId, { x: e.clientX, y: e.clientY, type: e.pointerType });
      try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* */ }

      if (activePts.size >= 2) {
        tensor.drag = null;
        tensor.hover = null;
        App.aim.hide();
        App.aim.hideTip();
        pinchState = measurePinch();
        tensor.suppressClick = true;
        return;
      }

      tensor.drag = {
        id: e.pointerId,
        startX: e.clientX,
        startY: e.clientY,
        yaw0: cam.targetYaw,
        pitch0: cam.targetPitch,
        panX0: cam.targetPanX,
        panY0: cam.targetPanY,
        panMode: tensor.dragMode === 'pan' || e.shiftKey || e.button === 1 || e.button === 2,
        moved: false,
      };
    });

    canvas.addEventListener('pointermove', e => {
      if (activePts.has(e.pointerId)) {
        activePts.set(e.pointerId, { x: e.clientX, y: e.clientY, type: e.pointerType });
      }
      if (activePts.size >= 2) {
        const cur = measurePinch();
        if (cur && pinchState) {
          const scale = cur.dist / pinchState.dist;
          const dmx = cur.mx - pinchState.mx;
          const dmy = cur.my - pinchState.my;
          pinchZoomAndPan(scale, cur.mx, cur.my, dmx, dmy);
          pinchState = cur;
        } else {
          pinchState = cur;
        }
        return;
      }

      const r = canvas.getBoundingClientRect();
      const x = e.clientX - r.left, y = e.clientY - r.top;
      if (tensor.drag && tensor.drag.id === e.pointerId) {
        const dx = e.clientX - tensor.drag.startX;
        const dy = e.clientY - tensor.drag.startY;
        if (!tensor.drag.moved && Math.hypot(dx, dy) >= 4) {
          tensor.drag.moved = true;
          tensor.hover = null;
          App.aim.hide();
          App.aim.hideTip();
        }
        if (tensor.drag.moved) {
          canvas.style.cursor = 'grabbing';
          tensor.focusZone = null;
          if (tensor.drag.panMode) {
            const [px, py] = clampPanBounds(tensor.drag.panX0 + dx, tensor.drag.panY0 + dy, cam.targetZoom);
            cam.targetPanX = px;
            cam.targetPanY = py;
          } else {
            cam.mode = 'free';
            cam.targetYaw = Math.max(-1.46, Math.min(1.46, tensor.drag.yaw0 + dx * 0.0058));
            cam.targetPitch = Math.max(-0.62, Math.min(0.76, tensor.drag.pitch0 + dy * 0.0046));
            syncCamBar();
          }
          scheduleTensorTick(false);
          return;
        }
      }
      if (e.pointerType === 'touch') return;
      const h = tensorHitAt(x, y);
      canvas.style.cursor = h ? 'pointer' : 'grab';
      if (!sameTensorHover(h, tensor.hover)) {
        tensor.hover = h;
        drawTensorFrame(performance.now());
        if (h) scheduleTensorTick(true);
      }
      updateCanvasHudProxy(h);
    });

    const endDrag = e => {
      const wasPinching = !!pinchState || activePts.size >= 2;
      activePts.delete(e.pointerId);
      if (activePts.size >= 2) {
        pinchState = measurePinch();
        return;
      }
      pinchState = null;
      if (wasPinching) {
        if (activePts.size === 1) {
          const [remId, remPt] = activePts.entries().next().value;
          tensor.drag = {
            id: remId,
            startX: remPt.x,
            startY: remPt.y,
            yaw0: cam.targetYaw,
            pitch0: cam.targetPitch,
            panX0: cam.targetPanX,
            panY0: cam.targetPanY,
            panMode: tensor.dragMode === 'pan',
            moved: true,
          };
        } else {
          tensor.drag = null;
        }
        tensor.suppressClick = true;
        setTimeout(() => { if (activePts.size === 0) tensor.suppressClick = false; }, 140);
        return;
      }

      if (!tensor.drag || tensor.drag.id !== e.pointerId) return;
      const wasMoved = tensor.drag.moved;
      tensor.drag = null;
      canvas.style.cursor = tensor.hover ? 'pointer' : 'grab';
      if (wasMoved) {
        tensor.suppressClick = true;
        setTimeout(() => { tensor.suppressClick = false; }, 80);
      } else if (e.pointerType === 'touch' && e.type === 'pointerup') {
        const nowT = performance.now();
        if (lastTouchTap && (nowT - lastTouchTap.t) < 290 && Math.hypot(e.clientX - lastTouchTap.x, e.clientY - lastTouchTap.y) < 26) {
          lastTouchTap = null;
          tensor.suppressClick = true;
          setTimeout(() => { tensor.suppressClick = false; }, 120);
          const r = canvas.getBoundingClientRect();
          const mx = e.clientX - r.left, my = e.clientY - r.top;
          const h = tensorHitAt(mx, my);
          if (h && h.kind === 'l1' && h.vi != null) {
            netOpenVariant(h.vi);
          } else if (cam.zoom > 1.25 || Math.hypot(cam.panX, cam.panY) > 24) {
            setCamPreset('reset');
          } else {
            zoomAroundPoint(1.85, mx, my);
          }
        } else {
          lastTouchTap = { t: nowT, x: e.clientX, y: e.clientY };
        }
      }
    };
    canvas.addEventListener('pointerup', endDrag);
    canvas.addEventListener('pointercancel', endDrag);
    canvas.addEventListener('pointerleave', () => {
      if (!tensor.drag && tensor.hover) {
        tensor.hover = null;
        App.aim.hide();
        App.aim.hideTip();
        drawTensorFrame(performance.now());
      }
    });

    canvas.addEventListener('click', e => {
      e.stopPropagation();
      if (tensor.suppressClick) {
        tensor.suppressClick = false;
        return;
      }
      const r = canvas.getBoundingClientRect();
      const h = tensorHitAt(e.clientX - r.left, e.clientY - r.top);
      tensor.hover = null;
      App.aim.hide();
      App.aim.hideTip();
      activateTensorHit(h, e.clientY);
    });

    canvas.addEventListener('dblclick', e => {
      e.stopPropagation();
      e.preventDefault();
      const r = canvas.getBoundingClientRect();
      const h = tensorHitAt(e.clientX - r.left, e.clientY - r.top);
      if (h && h.kind === 'l1' && h.vi != null) {
        tensor.hover = null;
        App.aim.hide();
        App.aim.hideTip();
        netOpenVariant(h.vi);
        return;
      }
      setCamPreset(cam.mode === 'front' ? 'iso' : 'front');
    });

    canvas.addEventListener('wheel', e => {
      e.preventDefault();
      tensor.autoSpin = false;
      const r = canvas.getBoundingClientRect();
      const mx = e.clientX - r.left;
      const my = e.clientY - r.top;
      const factor = Math.exp(-e.deltaY * 0.00115);
      zoomAroundPoint((cam.targetZoom || cam.zoom || 1) * factor, mx, my);
    }, { passive: false });

    canvas.addEventListener('keydown', e => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === '1') { e.preventDefault(); setCamPreset('iso'); return; }
      if (e.key === '2') { e.preventDefault(); setCamPreset('front'); return; }
      if (e.key === '3') { e.preventDefault(); setCamPreset('side'); return; }
      if (e.key === '0') { e.preventDefault(); setCamPreset('reset'); return; }
      if (e.key === '+' || e.key === '=') {
        e.preventDefault();
        zoomAroundPoint((cam.targetZoom || 1) * 1.15, (tensor.W || 800) * 0.5, (tensor.H || 600) * 0.5);
        return;
      }
      if (e.key === '-' || e.key === '_') {
        e.preventDefault();
        zoomAroundPoint((cam.targetZoom || 1) / 1.15, (tensor.W || 800) * 0.5, (tensor.H || 600) * 0.5);
        return;
      }
      if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) {
        e.preventDefault();
        moveTensorKbCursor(e.key);
        return;
      }
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        const cur = findNodeByCursor(tensor.lay, tensor.kbCursor);
        if (cur) activateTensorHit(cur.hit);
      }
    });
  }

  function allCursorTargets(lay) {
    if (!lay) return [];
    const out = [];
    lay.l1.forEach(n => out.push({ kind: 'l1', id: n.id, sx: n.sx, sy: n.sy, sr: n.sr, hit: { kind: 'l1', slot: n.slot, vi: n.vi, id: n.id } }));
    lay.l2.forEach(n => out.push({ kind: 'std', id: n.id, sx: n.tipX ?? n.sx, sy: n.tipY ?? n.sy, sr: n.sr, hit: { kind: 'std', si: n.si, id: n.id } }));
    lay.l3.forEach(n => {
      if (n.kind === 'hub') out.push({ kind: 'l3Hub', id: n.id, sx: n.sx, sy: n.sy, sr: n.sr, hit: { kind: 'l3Hub', dom: n.dom, id: n.id } });
      else if (n.kind === 'secHub') out.push({ kind: 'secHub', id: n.id, sx: n.sx, sy: n.sy, sr: n.sr, hit: { kind: 'secHub', sec: n.sec, id: n.id } });
      else if (n.ni != null) out.push({ kind: 'l3Node', id: n.id, sx: n.sx, sy: n.sy, sr: n.sr, hit: { kind: 'l3Node', ni: n.ni, id: n.id } });
    });
    return out;
  }

  function findNodeByCursor(lay, cur) {
    const list = allCursorTargets(lay);
    if (!list.length) return null;
    if (!cur) return list[0];
    return list.find(x => x.id === cur.id) || list[0];
  }

  function moveTensorKbCursor(key) {
    const lay = tensor.lay;
    if (!lay) return;
    const list = allCursorTargets(lay);
    if (!list.length) return;
    if (key === 'Home') {
      tensor.kbCursor = { kind: list[0].kind, id: list[0].id };
    } else if (key === 'End') {
      const last = list[list.length - 1];
      tensor.kbCursor = { kind: last.kind, id: last.id };
    } else {
      const cur = findNodeByCursor(lay, tensor.kbCursor);
      const dir = { ArrowRight: 0, ArrowDown: 90, ArrowLeft: 180, ArrowUp: 270 }[key];
      let best = null, bd = Infinity;
      list.forEach(cand => {
        if (cand.id === cur.id) return;
        const d = Math.hypot(cand.sx - cur.sx, cand.sy - cur.sy);
        if (d < 1) return;
        const ang = Math.atan2(cand.sy - cur.sy, cand.sx - cur.sx) * 180 / Math.PI;
        const diff = Math.abs(((ang - dir) % 360 + 540) % 360 - 180);
        if (diff <= 58 && d < bd) { bd = d; best = cand; }
      });
      if (!best) {
        list.forEach(cand => {
          if (cand.id === cur.id) return;
          const d = Math.hypot(cand.sx - cur.sx, cand.sy - cur.sy);
          const ang = Math.atan2(cand.sy - cur.sy, cand.sx - cur.sx) * 180 / Math.PI;
          const diff = Math.abs(((ang - dir) % 360 + 540) % 360 - 180);
          if (diff < 90 && d < bd) { bd = d; best = cand; }
        });
      }
      if (best) tensor.kbCursor = { kind: best.kind, id: best.id };
    }
    const nxt = findNodeByCursor(lay, tensor.kbCursor);
    drawTensorFrame(performance.now());
    if (nxt) updateCanvasHudProxy(nxt.hit);
  }

  function netArea(host) {
    const zc = document.getElementById('z-center');
    if (!zc || !host) return [0, 0];
    const W = Math.floor(host.clientWidth);
    if (isPortraitGraph()) {
      const vh = (window.visualViewport && window.visualViewport.height) || window.innerHeight || 800;
      if (state.mobExpand) {
        return [W, Math.round(Math.max(520, Math.min(780, vh * 0.76)))];
      }
      const H = state.preset === 'cover'
        ? Math.round(Math.max(380, Math.min(540, vh * 0.48)))
        : Math.round(Math.max(410, Math.min(600, vh * 0.52)));
      return [W, H];
    }
    const cs = getComputedStyle(zc);
    let H = Math.floor(zc.getBoundingClientRect().bottom - parseFloat(cs.paddingBottom) - host.getBoundingClientRect().top);
    if (H < 360 && zc.clientHeight < 380) {
      const vh = (window.visualViewport && window.visualViewport.height) || window.innerHeight || 720;
      H = Math.max(420, Math.min(640, Math.floor(vh - 210)));
    }
    return [W, H];
  }

  function syncPortraitUnderList() {
    if (!lastCenterEl) return;
    const under = lastCenterEl.querySelector('#gr-nl-under');
    if (!isPortraitGraph()) {
      if (under) under.remove();
      return;
    }
    const g = ensureGraph();
    const c = App.ctx();
    const headKey = state.preset === 'variant' ? 'grMobVtListHead' : state.preset === 'news' ? 'grMobMkListHead' : 'grMobListHead';
    const bodyHTML = state.preset === 'variant' ? vtNarrowHTML(g) : state.preset === 'news' ? mkNarrowHTML(g, c) : netNarrowHTML(g, c);
    const html = `<div class="gr-nl-uhead">${esc(t(headKey))}</div>${bodyHTML}`;
    if (under) {
      under.innerHTML = html;
    } else {
      const stage = lastCenterEl.querySelector('#gr-stage-root');
      if (stage) stage.insertAdjacentHTML('beforeend', `<div class="gr-nl gr-nl-under" id="gr-nl-under">${html}</div>`);
    }
  }

  function rebuildTensor(withMorph) {
    if (!tensor.canvas || !tensor.ctx2d) return;
    const prevMap = new Map();
    if (withMorph && tensor.lay && moveDur() > 0) {
      tensor.lay.l2.forEach(nd => prevMap.set(nd.id, {
        y3: nd._y3 ?? nd.y3,
        z3: nd._z3 ?? nd.z3,
        xBase: nd.xBase,
        xTip: nd.x3,
      }));
    }
    tensor.lay = buildTensorLayout(ensureGraph(), App.ctx());
    if (prevMap.size) {
      tensor.prevPos = prevMap;
      tensor.morphStart = performance.now();
      tensor.morphDur = moveDur();
    } else {
      tensor.prevPos = null;
      tensor.morphDur = 0;
    }
    syncCamBar();
    syncMobDensityBar();
    drawTensorFrame(performance.now());
    if (tensor.morphDur > 0 || state.selStd != null || state.selNode != null || state.selGroup != null) {
      scheduleTensorTick(state.selStd != null || state.selNode != null || state.selGroup != null);
    }
    syncLegend();
    syncFilterDefaultPanel();
    syncPortraitUnderList();
  }

  function rerenderNet(g, c) {
    let stage = lastCenterEl.querySelector('#gr-stage-root');
    let host = lastCenterEl.querySelector('#gr-net');
    let canvas = lastCenterEl.querySelector('#gr-tensor-canvas');
    if (!stage || !host || !canvas || !lastCenterEl.querySelector('#gr-cam-bar')) {
      const underHTML = isPortraitGraph() ? `<div class="gr-nl gr-nl-under" id="gr-nl-under"><div class="gr-nl-uhead">${esc(t('grMobListHead'))}</div>${netNarrowHTML(g, c)}</div>` : '';
      lastCenterEl.innerHTML = `<div class="gr-wrap" id="gr-stage-root">${trailNavHTML()}${camBarHTML()}${mobDensityBarHTML('cover')}<div class="gr-net live" id="gr-net"><canvas class="gr-tensor-canvas" id="gr-tensor-canvas" tabindex="0" aria-label="${esc(t('grNetAria'))}"></canvas><div class="gr-canvas-proxy" id="gr-canvas-proxy" aria-hidden="true"></div>${navHudHTML()}</div>${underHTML}</div>`;
      host = lastCenterEl.querySelector('#gr-net');
      canvas = lastCenterEl.querySelector('#gr-tensor-canvas');
    } else {
      const nav = stage.querySelector(':scope > .gr-trail');
      if (nav) nav.outerHTML = trailNavHTML();
      if (!host.querySelector('#gr-nav-hud')) host.insertAdjacentHTML('beforeend', navHudHTML());
      host.classList.add('live');
      host.classList.remove('is-scroll');
      syncCamBar();
      syncMobDensityBar();
      syncNavHud();
      syncPortraitUnderList();
    }
    alt.lay = null;
    const [W, H] = netArea(host);
    if (W < 200 || H < 200) {
      if ((tensor.retry = (tensor.retry || 0) + 1) < 30) {
        requestAnimationFrame(() => { if (App.state.tab === 'graph' && state.preset === 'cover') rerenderGraph(false); });
      }
      return;
    }
    tensor.retry = 0;
    host.style.height = H + 'px';
    const dpr = Math.min(window.devicePixelRatio || 1, 2.5);
    if (canvas.width !== Math.round(W * dpr) || canvas.height !== Math.round(H * dpr)) {
      canvas.width = Math.round(W * dpr);
      canvas.height = Math.round(H * dpr);
    }
    canvas.style.width = W + 'px';
    canvas.style.height = H + 'px';
    const ctx2d = canvas.getContext('2d');
    ctx2d.setTransform(dpr, 0, 0, dpr, 0, 0);

    tensor.canvas = canvas;
    tensor.ctx2d = ctx2d;
    tensor.proxy = host.querySelector('#gr-canvas-proxy');
    tensor.W = W;
    tensor.H = H;
    tensor.dpr = dpr;
    tensor.themeCache = null;

    ensureThemeObserver();
    bindTensorCanvasEvents(canvas);
    syncLeftActive();
    const hadPrevScene = !!(tensor.lay && tensor.lay.sc.sig !== sceneOf(g, c).sig);
    rebuildTensor(hadPrevScene);
    if (document.fonts && document.fonts.status !== 'loaded' && !tensor.fontWait) {
      tensor.fontWait = true;
      document.fonts.ready.then(() => {
        tensor.fontWait = false;
        if (App.state.tab === 'graph' && state.preset === 'cover') {
          lineMetrics = null;
          // 웹폰트가 도착하면 조작 바의 행 수가 바뀔 수 있어 캔버스 크기부터 다시 계산한다.
          rerenderGraph(false);
        }
      });
    }
  }

  // 측정 및 검증 훅(graph_check.py 동기화)
  App.graphDebugState = () => {
    const g = ensureGraph();
    if (state.preset !== 'cover' || !tensor.lay || !tensor.canvas) {
      return { preset: state.preset, ready: false };
    }
    drawTensorFrame(performance.now());
    const lay = tensor.lay;
    const fc = computeTensorFocus(g, lay);
    const fltBtns = Array.from(document.querySelectorAll('[data-gr-filter^="f:"]')).map(b => ({
      id: b.dataset.grFilter.slice(2),
      label: (b.querySelector('span') || {}).textContent || '',
      n: +((b.querySelector('.num') || {}).textContent || '0').replace(/,/g, ''),
      disabled: b.getAttribute('aria-disabled') === 'true',
      pressed: b.getAttribute('aria-pressed') === 'true',
    }));
    return {
      preset: state.preset,
      ready: true,
      layoutMode: lay.layoutMode,
      W: tensor.W,
      H: tensor.H,
      dpr: tensor.dpr,
      ms: f1(lay.ms),
      cam: {
        yaw: +cam.yaw.toFixed(4),
        pitch: +cam.pitch.toFixed(4),
        zoom: +cam.zoom.toFixed(4),
        panX: +cam.panX.toFixed(2),
        panY: +cam.panY.toFixed(2),
        mode: cam.mode,
        layoutPref: cam.layoutPref,
        bundleMode: cam.bundleMode,
        beta: +cam.beta.toFixed(3),
      },
      clusters: lay.clusters.map(cl => ({
        key: cl.key, cls: cl.cls, title: cl.title, count: cl.members.length,
        sx: f1(cl.sx || 0), sy: f1(cl.sy || 0), sr: f1(cl.sr || 24),
      })),
      l1: lay.l1.map(n => ({
        id: n.id, vi: n.vi, slot: n.slot, code: n.code, sec: n.sec, org: n.org, name: n.varName,
        heldCount: n.heldCount, x3: f1(n.x3), y3: f1(n.y3), z3: f1(n.z3),
        sx: f1(n.sx), sy: f1(n.sy), sr: f1(n.sr),
        keep: fc.mode === 'none' || fc.keepL1.has(n.slot),
      })),
      l2: lay.l2.map(n => ({
        id: n.id, si: n.si, name: n.name, dom: n.dom, btype: n.btype, row: n.row, col: n.col,
        cls: n.cls, group: n.group, mark: n.mark, role: n.role, wait: n.wait,
        prismH: f1(n.prismH), kp: n.kp, nPeer: n.nPeer,
        kpLife: n.kpLife, nLifePeers: n.nLifePeers, kpNonlife: n.kpNonlife, nNonlifePeers: n.nNonlifePeers,
        hits: n.hits,
        x3: f1(n.x3), y3: f1(n.y3), z3: f1(n.z3),
        sx: f1(n.sx), sy: f1(n.sy), tipX: f1(n.tipX), tipY: f1(n.tipY), sr: f1(n.sr),
        on: !!(fc.flt && fc.flt.has(n.si)),
        keep: fc.mode === 'none' || fc.keepL2.has(n.si),
      })),
      l3Mode: lay.l3Mode,
      l3: lay.l3.map(n => ({
        id: n.id, kind: n.kind, ni: n.ni ?? null, vi: n.vi ?? null, slot: n.slot ?? null, slots: n.slots || null,
        sec: n.sec || '', expanded: !!n.expanded,
        org: n.org || '', dom: n.dom || '', name: n.name, fullName: n.fullName || n.name,
        rCount: n.rCount ?? null, bCount: n.bCount ?? null, moreCount: n.moreCount ?? null,
        x3: f1(n.x3), y3: f1(n.y3), z3: f1(n.z3), sx: f1(n.sx), sy: f1(n.sy), sr: f1(n.sr),
      })),
      fibers: {
        trunks: lay.trunksL12.length,
        l12: lay.fibersL12.length,
        l23: lay.fibersL23.length,
        l3Intra: lay.l3Intra.length,
        relArcs: (tensor.lastRelArcs || []).length,
        ambientRelArcs: (tensor.ambientRelArcs || []).length,
      },
      relArcPairs: (tensor.lastRelArcs || []).map(a => [g.N[g.E[a.eIdx].s].id, g.N[g.E[a.eIdx].t].id]),
      morphing: !!(tensor.morphDur > 0 && (performance.now() - tensor.morphStart) < tensor.morphDur),
      camTweening: !!tensor.camTween,
      narrowOverview: !!tensor.lastNarrowOverview,
      waypoints: (tensor.lastWaypoints || []).map(w => ({
        id: w.id,
        for: w.forId || '',
        label: w.label,
        sx: f1(w.sx),
        sy: f1(w.sy),
        ex: f1(w.ex),
        ey: f1(w.ey),
        withTag: !!w.withTag,
      })),
      labels: tensor.lastDrawnLabels,
      headers: tensor.lastDrawnHeaders,
      flt: fltBtns,
      sel: {
        selStd: state.selStd,
        selGroup: state.selGroup,
        selNode: state.selNode,
        selEdge: state.selEdge,
        expSec: state.expSec,
        filter: state.filter,
      },
    };
  };

  // ---------- 선택 및 상세 패널 ----------
  function clearSel() {
    state.selStd = null;
    state.selGroup = null;
    state.selNode = null;
    state.selEdge = null;
    state.selCat = null;
    state.expSlot = null;
    state.expSec = null;
  }

  function netSelectStd(si, opts = {}) {
    const g = ensureGraph();
    if (state.preset !== 'cover') initPresetState('cover', App.ctx(), true);
    pushUndo();
    clearSel();
    state.selStd = si;
    tensor.kbCursor = { kind: 'std', id: g.N[si].id };
    recordTrail(g.N[si].l, true);
    if (opts.rerender || !tensor.lay) rerenderGraph(false);
    else { rebuildTensor(false); refreshTrail(); }
    if (!opts.noPanel) {
      App.select('n:' + g.N[si].id, {
        animate: true,
        focus: false,
        tapClientY: opts.tapClientY,
        fromUnderList: !!opts.fromUnderList,
      });
    }
  }

  function netOpenVariant(vi) {
    openAlt('variant', vi, null);
  }

  function refreshTrail() {
    const nav = lastCenterEl && lastCenterEl.querySelector('#gr-stage-root > .gr-trail');
    if (nav) nav.outerHTML = trailNavHTML();
    if (App.state.tab === 'graph' && App.syncPath) App.syncPath();
  }

  // 1,000px 미만 모바일 카드 목록(대분류 m개 구간 막대 + 대분류별 접기로 문서 높이 유지)
  const NL_CLS = ['only', 'shared', 'peer'];
  function nlDomBarHTML(g, members) {
    const doms = domOrder(g);
    const cnt = doms.map(() => 0);
    members.forEach(si => { cnt[domIdxOf(g, domOf(g, si))] += 1; });
    const tx = domCountText(g, members);
    return `<div class="gr-nl-bar" role="img" aria-label="${esc(tx)}">${cnt.map((n, i) => {
      if (!n) return '';
      const slot = Math.min(13, i);
      const pat = domSwatchMarkKind(i);
      const fgStyle = pat ? `;--dom-fg:var(--gr-dom-fg-${slot})` : '';
      return `<span${pat ? ` data-dom-pat="${pat}"` : ''} style="flex-grow:${n};background:var(--gr-dom-${slot})${fgStyle}"></span>`;
    }).join('')}</div><div class="gr-nl-dc">${esc(tx)}</div>`;
  }
  function nlChipHTML(g, si, marks, dom, on) {
    const glyphs = marks.filter(m => m !== 'wait');
    const wait = marks.includes('wait');
    const slot = Math.min(13, dom);
    const sw = `<svg class="gr-nl-sw" width="24" height="22" viewBox="-11 -11 24 22" aria-hidden="true"><g class="gr-n${wait ? ' is-wait' : ''}"><circle class="gr-n-c" r="5" style="fill:var(--gr-dom-${slot})"/>${domSwatchInnerSVG(dom, 5, 0, 0)}${glyphs.map(m => markGlyph(m, 5)).join('')}</g></svg>`;
    const mk = marks.map(m => t(MARK_KEY[m])).join(', ');
    return `<button type="button" class="gr-nl-chip${on ? ' is-sel' : ''}" data-gr-node="${esc(g.N[si].id)}" data-gr-idx="${si}" aria-expanded="${on}"${mk ? ` data-tip-title="${esc(g.N[si].l)}" data-tip-sub="${esc(mk)}"` : ''}>${sw}<span>${esc(g.N[si].l)}</span>${mk ? `<span class="gr-nl-mk">${esc(mk)}</span>` : ''}</button>`;
  }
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
    const domIdx = si => domIdxOf(g, sc.info.get(si).dom);
    const groups = sc.groups.slice().sort((a, b) => NL_CLS.indexOf(a.cls) - NL_CLS.indexOf(b.cls));
    return groups.map(grp => {
      const lines = groupLines(sc, grp);
      let bodyHTML;
      if (grp.members.length <= 4) {
        const chips = grp.members.map(si => nlChipHTML(g, si, jd.per.get(si).marks, domIdx(si), state.selStd === si)
          + (state.selStd === si ? nlExpandHTML(g, sc, si) : '')).join('');
        bodyHTML = `<div class="gr-nl-chips">${chips}</div>`;
      } else {
        const byDom = doms.map((d, di) => [d, di, grp.members.filter(si => domIdx(si) === di)]).filter(x => x[2].length);
        bodyHTML = `<div class="gr-nl-doms">${byDom.map(([d, di, list]) => {
          const hasSel = state.selStd != null && list.includes(state.selStd);
          const chips = list.map(si => nlChipHTML(g, si, jd.per.get(si).marks, di, state.selStd === si)
            + (state.selStd === si ? nlExpandHTML(g, sc, si) : '')).join('');
          return `<details class="gr-nl-dom"${hasSel ? ' open' : ''}><summary class="gr-nl-dom-sum"><span>${esc(d)}</span><span class="num">${esc(t('grGrpCntTpl', { n: fmt(list.length) }))}</span></summary><div class="gr-nl-chips">${chips}</div></details>`;
        }).join('')}</div>`;
      }
      return `<section class="gr-nl-card gr-nl-${grp.cls}" data-gr-group="${esc(grp.key)}"><div class="gr-nl-hd"><span class="gl-1">${esc(lines[0])}</span><span>${esc(lines[1])}</span></div>
        ${nlDomBarHTML(g, grp.members)}${bodyHTML}</section>`;
    }).join('');
  }

  // 엣지 및 노드 상세 패널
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

  function buildNetEdgeEv(g, key) {
    const sc = sceneOf(g, App.ctx());
    const kv = rows => `<dl class="kv">${rows.filter(r => r[1] != null && r[1] !== '').map(([k, v]) => `<dt>${esc(App.label(k))}</dt><dd${/^[\d.]/.test(String(v)) ? ' class="num"' : ''}>${esc(App.label(String(v)))}</dd>`).join('')}</dl>`;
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
        <div class="ev-sec lo"><h3>${esc(t('grEdgeEndsHead'))}</h3><div style="display:flex;flex-wrap:wrap;gap:6px">${[nS, nT].map(n => (n.k === NK['표준담보'] && sc.info.has(n.i) ? `<button type="button" class="btn sm ghost" data-gr-pick-std="${n.i}">${esc(n.l)}</button>` : `<span class="tag">${esc(n.l)}</span>`)).join('')}</div></div>
        ${idsHTML(idRows)}`,
    };
  }

  function relChipText(v) { return v && v.cause === CAUSE_REL ? t('grRelDiffChip') : App.cover.chipText(v); }
  function relChip(v) { return v && v.cause === CAUSE_REL ? ui.verdict(v.kind, t('grRelDiffChip'), v.why) : App.cover.chip(v); }

  function buildStdEv(g, si) {
    const c = App.ctx();
    const sc = sceneOf(g, c);
    const it = sc.info.get(si);
    if (!it) return null;
    const jdAll = judgeOf(g, c, sc);
    const n = g.N[si];
    const jd = jdAll.per.get(si);
    const grpName = groupLines(sc, sc.groupMap.get(it.key))[0];
    const btype = it.btype || btypeOf(g, si);
    const marks = markLines(g, c, sc, jdAll.per, si);
    const renderVerdItem = x => {
      const org = orgOf((txt.vinfo(x.peer) || {})['기관코드']);
      if (!x.v) return '';
      const head = (x.v.kind === 'none' || x.v.kind === 'only') ? org : t('grEvPeerVsTpl', { org });
      const chipEl = x.v.kind === 'none'
        ? ui.verdict('none', t('grEvHeldOurMissTpl', { miss: App.label('우체국에 없음') }), x.v.why)
        : x.v.kind === 'only'
          ? ui.verdict('only', t('grEvMissOurOnly'), x.v.why)
          : relChip(x.v);
      return `<li><b>${esc(head)}</b> ${chipEl}${x.v.why ? `<p class="note">${esc(x.v.why)}</p>` : ''}</li>`;
    };
    let verdBlock = '';
    if (jd.cov && jd.cov.pv.length) {
      if (jd.cov.pv.length <= 5) {
        verdBlock = `<ul class="evl gr-verd">${jd.cov.pv.map(renderVerdItem).join('')}</ul>`;
      } else {
        const lifePv = jd.cov.pv.filter(x => App.orgSector((txt.vinfo(x.peer) || {})['기관코드']) !== 'nonlife');
        const nonPv = jd.cov.pv.filter(x => App.orgSector((txt.vinfo(x.peer) || {})['기관코드']) === 'nonlife');
        const foldVerd = (secKey, secName, arr, openDef) => (arr.length
          ? `<details class="gr-sec-fold"${openDef ? ' open' : ''}><summary>${esc(t('grEvSecSummaryTpl', { sec: secName, n: fmt(arr.length) }))}</summary><ul class="evl gr-verd">${arr.map(renderVerdItem).join('')}</ul></details>`
          : '');
        verdBlock = foldVerd('life', t('peerLifeGroup'), lifePv, state.expSec === 'life' || (!state.expSec && lifePv.length > 0))
          + foldVerd('nonlife', t('peerNonLifeGroup'), nonPv, state.expSec === 'nonlife');
      }
    }
    const heldRows = it.per.map(x => {
      const p = x.e.p;
      const items = [t('grHeldLineTpl', { r: fmt(+(p['특약수'] || 0)), b: fmt(+(p['급부수'] || 0)) })];
      if (p['대표급부ID'] && g.byId.has(p['대표급부ID'])) items.push(t('grRepBenTpl', { nm: g.N[g.byId.get(p['대표급부ID'])].l }));
      if (p['매핑검수대기급부수']) items.push(t('grWaitMapTpl', { n: fmt(p['매핑검수대기급부수']) }));
      if (p['추출검수대기급부수']) items.push(t('grWaitExtTpl', { n: fmt(p['추출검수대기급부수']) }));
      return `<dt>${esc(orgOf(x.code))}</dt><dd>${esc(items.join(', '))}</dd>`;
    }).join('');
    const renderChainOrg = x => {
      const ch = chainOf(g, x.vi, si);
      if (!ch.length) return '';
      const items = ch.map(rc => {
        const bens = rc.bens.map(b => {
          const ie = edgeIdx(g, rc.ri, b.b, '포함');
          const role = ie != null ? (g.E[ie].p || {})['급부역할'] : '';
          const m = (g.benStds.get(b.b) || []).find(y => y.std === si);
          const st = b.rec ? t('grWaitMapTag') : m ? App.label((g.E[m.e].p || {})['검토상태'] || '') : '';
          const ext = (g.N[b.b].p || {})['추출검수대기항목'] ? t('grWaitExtTag') : '';
          return `<li><button type="button" class="cv-lk" data-gr-l3-pick="${b.b}">${esc(g.N[b.b].l)}</button><span class="note"> ${esc([role ? App.label(role) : '', st, ext].filter(Boolean).join(', '))}</span></li>`;
        }).join('');
        return `<li><button type="button" class="cv-lk" data-gr-l3-pick="${rc.ri}"><b>${esc(g.N[rc.ri].l)}</b></button><ul class="evl gr-bl">${bens}</ul></li>`;
      }).join('');
      return `<h4 class="gr-ch-h">${esc(orgOf(x.code))}</h4><ul class="evl gr-ch">${items}</ul>`;
    };
    let chainRows = '';
    if (it.per.length <= 5) {
      chainRows = it.per.map(renderChainOrg).join('');
    } else {
      const oursPer = it.per.filter(x => x.slot === 0);
      const lifePer = it.per.filter(x => x.slot !== 0 && App.orgSector(x.code) !== 'nonlife');
      const nonPer = it.per.filter(x => x.slot !== 0 && App.orgSector(x.code) === 'nonlife');
      const foldChain = (secName, arr, openDef) => {
        const html = arr.map(renderChainOrg).filter(Boolean);
        if (!html.length) return '';
        return `<details class="gr-sec-fold"${openDef ? ' open' : ''}><summary>${esc(t('grEvSecSummaryTpl', { sec: secName, n: fmt(html.length) }))}</summary>${html.join('')}</details>`;
      };
      chainRows = oursPer.map(renderChainOrg).join('')
        + foldChain(t('peerLifeGroup'), lifePer, state.expSec === 'life')
        + foldChain(t('peerNonLifeGroup'), nonPer, state.expSec === 'nonlife');
    }
    const relRows = netRelEdges(g, sc, si).map(({ e, other }) => {
      const otherIsWide = REL_TARGET_IS_WIDE ? e.t === other : e.s === other;
      return `<li><button type="button" class="cv-lk" data-gr-pick-std="${other}">${esc(g.N[other].l)}</button> ${ui.tag(otherIsWide ? t('grRelWide') : t('grRelPart'))}</li>`;
    }).join('');
    const body = `${marks.length ? `<div class="ev-sec"><h3>${esc(t('grMarkHead'))}</h3><ul class="evl">${marks.map(m => `<li>${esc(m)}</li>`).join('')}</ul></div>` : ''}
      ${verdBlock ? `<div class="ev-sec"><h3>${esc(t('grVerdictHead'))}</h3>${verdBlock}</div>` : ''}
      <div class="ev-sec"><h3>${esc(t('grHeldHead'))}</h3><dl class="kv gr-held">${heldRows}</dl>${crossTabButtonsHTML(g, n)}</div>
      ${relRows ? `<div class="ev-sec"><h3>${esc(t('grRelStdHead'))}</h3><ul class="evl gr-glist">${relRows}</ul></div>` : ''}
      ${chainRows ? `<div class="ev-sec"><h3>${esc(t('grExpListHead'))}</h3>${chainRows}</div>` : ''}
      <details class="ev-sec lo gr-ids"><summary>${esc(t('grIdHead'))}</summary><p class="note num">${esc(n.id)}</p></details>`;
    return {
      kicker: t('grNodeKickerTpl', { kind: g.kindLabels[n.k] }),
      title: n.l,
      badges: [ui.tag(it.dom), ui.tag(btype), ui.tag(grpName)],
      body,
    };
  }

  function buildGroupEv(g, key) {
    const c = App.ctx();
    const sc = sceneOf(g, c);
    const grp = sc.groupMap.get(key);
    if (!grp) return null;
    const jdAll = judgeOf(g, c, sc);
    const lines = groupLines(sc, grp);
    const list = domSorted(g, grp.members);
    const rows = list.map((si, idx) => {
      const jd = jdAll.per.get(si);
      const mk = jd.marks.map(m => ui.tag(t(MARK_KEY[m]))).join('');
      const pv = jd.cov ? jd.cov.pv.filter(x => x.v) : [];
      const same = pv.length && pv.length === jd.cov.pv.length && pv.every(x => x.v.kind === pv[0].v.kind && relChipText(x.v) === relChipText(pv[0].v));
      const chips = same ? (jd.marks.some(m => t(MARK_KEY[m]) === relChipText(pv[0].v)) ? '' : relChip(pv[0].v))
        : pv.map(x => {
          const org = orgOf((txt.vinfo(x.peer) || {})['기관코드']);
          return ui.verdict(x.v.kind, peerVerdictPhrase(org, x.v, relChipText(x.v)), x.v.why);
        }).join('');
      return `<li><span class="gr-num">${idx + 1}</span><button type="button" class="cv-lk" data-gr-pick-std="${si}">${esc(g.N[si].l)}</button> ${mk}${chips}</li>`;
    }).join('');
    return {
      kicker: t('grGroupKicker'),
      title: lines[0],
      badges: [ui.tag(lines[1])],
      body: `<div class="ev-sec"><h3>${esc(t('grDomCntHead'))}</h3><p>${esc(domCountText(g, grp.members))}</p></div>
        <div class="ev-sec"><h3>${esc(t('grGroupListHeadTpl', { n: fmt(grp.members.length) }))}</h3><p class="gr-fl-note">${esc(t('grCallNumNote'))}</p><ul class="evl gr-glist">${rows}</ul></div>`,
    };
  }

  function netLeftHTML(g, c) {
    const sc = sceneOf(g, c);
    const jd = judgeOf(g, c, sc);
    const fl = grp => FILTERS.filter(f => f.grp === grp).map(f => {
      const n = jd.counts[f.id] || 0, on = state.filter === 'f:' + f.id, off = !n && !on;
      return `<button type="button" class="gr-flt${on ? ' is-on' : ''}${off ? ' is-off' : ''}" data-gr-filter="f:${f.id}" aria-pressed="${on}"${off ? ` aria-disabled="true" title="${esc(t('grFilterZeroTip'))}"` : ''}><span>${esc(App.label(f.cause))}</span><span class="num">${fmt(n)}</span></button>`;
    }).join('');
    const blk = (head, sub, grp) => `<div class="gr-flt-blk"><span class="gr-sec-k">${esc(t(head))}</span><p class="gr-flt-sub" title="${esc(t(sub))}"><span class="gr-fs-l">${esc(t(sub))}</span><span class="gr-fs-s">${esc(t(sub + 'S'))}</span></p><div class="gr-flts">${fl(grp)}</div></div>`;
    return `<div class="gr-flt-wrap">${blk('grFilterHead', 'grFilterSub', 'cmp')}${blk('grFilterStHead', 'grFilterStSub', 'st')}</div>
      ${legendBlockHTML(legendBodyHTML(g, c))}`;
  }

  function fltPanelHTML() {
    if (state.preset !== 'cover' || !state.filter) return '';
    const g = ensureGraph();
    const c = App.ctx();
    const sc = sceneOf(g, c);
    const jd = judgeOf(g, c, sc);
    const flt = filterSetOf(sc, jd);
    if (!flt || !flt.size) return '';
    const f = state.filter;
    const name = f.startsWith('f:') ? App.label((FILTERS.find(x => x.id === f.slice(2)) || {}).cause || '')
      : f.startsWith('cls:') ? t(CLS_KEY[f.slice(4)] || 'grClsShared') : f.slice(4);
    let n = 0;
    const secs = sc.groups.map(grp => {
      const sis = domSorted(g, grp.members.filter(si => flt.has(si)));
      if (!sis.length) return '';
      const rows = sis.map(si => `<li><span class="gr-num">${++n}</span><button type="button" class="cv-lk" data-gr-pick-std="${si}">${esc(g.N[si].l)}</button>${f.startsWith('dom:') ? '' : ' ' + ui.tag(domOf(g, si))}</li>`).join('');
      return `<h4 class="gr-fl-gh">${esc(groupLines(sc, grp)[0])} ${esc(fmt(sis.length))}</h4><ul class="evl gr-glist">${rows}</ul>`;
    }).join('');
    return `<div class="ev-sec gr-fl"><p class="gr-fl-k">${esc(t('grFltListKicker'))}</p><h3>${esc(t('grFltListTpl', { name, n: fmt(flt.size) }))}</h3><p class="gr-fl-note">${esc(t('grCallNumNote'))}</p>${secs}</div>`;
  }

  function syncFilterDefaultPanel() {
    const unsel = document.getElementById('ev-unselected');
    if (unsel && !unsel.hidden && App.state.tab === 'graph' && App.state.sel.graph == null) {
      renderDefaultRight(unsel);
    }
  }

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

  function netCopyRows(g, c) {
    const sc = sceneOf(g, c);
    const jd = judgeOf(g, c, sc);
    const rows = [];
    sc.groups.forEach(grp => {
      const nm = groupLines(sc, grp)[0];
      grp.members.forEach(si => {
        const p = jd.per.get(si);
        const verd = p.cov ? p.cov.pv.filter(x => x.v).map(x => peerVerdictPhrase(orgOf((txt.vinfo(x.peer) || {})['기관코드']), x.v)).join(', ') : '';
        rows.push([nm, g.N[si].l, domOf(g, si), p.marks.map(m => t(MARK_KEY[m])).join(', '), verd]);
      });
    });
    return rows;
  }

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

  function buildMkPackEv(g) {
    const pack = mkData(g, App.ctx()).pack;
    const bySec = new Map();
    pack.forEach(oi => { const k = g.N[oi].p['업권'] || ''; if (!bySec.has(k)) bySec.set(k, []); bySec.get(k).push(oi); });
    const secs = Array.from(bySec, ([k, list]) => `<div class="ev-sec"><h3>${esc(k ? App.label(k) : MK_PACK_TX.other)} (${fmt(list.length)})</h3><ul class="evl gr-glist">${list.map(oi => `<li><button type="button" class="cv-lk" data-gr-sel-idx="${oi}">${esc(orgLabel(g.N[oi].o))}</button></li>`).join('')}</ul></div>`).join('');
    return {
      kicker: t('grNodeKickerTpl', { kind: g.kindLabels[NK['회사']] }),
      title: MK_PACK_KEY,
      badges: [ui.tag(`${fmt(pack.length)}개사`), ui.tag(t(MK_NONE[state.nf] || MK_NONE.week))],
      body: `<div class="ev-sec"><p class="note">${esc(pack.length ? MK_PACK_TX.note : MK_PACK_TX.empty)}</p></div>${secs}`,
    };
  }

  function buildMkCatEv(g, cat) {
    if (cat === MK_PACK_KEY) return buildMkPackEv(g);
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
      if (state.preset === 'cover' && g.N[ni].k === NK['종형']) {
        state.selStd = null;
      }
      const ev = buildNodeEv(g, ni);
      if (ev && state.preset === 'cover' && (g.N[ni].k === NK['종형'] || g.N[ni].k === NK['특약'] || g.N[ni].k === NK['급부'])) {
        let vi = nViForCover(g, ni);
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

  function nViForCover(g, ni) {
    if (g.N[ni].k === NK['종형']) return ni;
    if (tensor.lay && tensor.lay.l3Mode === 'chain') {
      const hit = tensor.lay.l3.find(x => x.ni === ni && x.vi != null);
      if (hit) return hit.vi;
    }
    return varOfNode(g, ni);
  }

  function defaultEv() {
    syncLegend();
    const g = ensureGraph();
    const isNet = state.preset === 'cover';
    const sc = isNet ? sceneOf(g, App.ctx()) : null;
    const al = alt.lay;
    const l3Cnt = isNet ? (tensor.lay ? tensor.lay.l3.length : 5) : 0;
    const visTotal = isNet ? sc.stds.length + sc.types.length + l3Cnt : al ? al.nodes.length + (al.kind === 'vt' ? 1 : 0) : 0;
    const edgeTotal = isNet
      ? (tensor.lay ? tensor.lay.fibersL12.length + tensor.lay.fibersL23.length : 0)
      : al ? al.edges.length + (al.cedges ? al.cedges.length : 0) : 0;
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

  function rerenderGraph(animate) {
    const g = ensureGraph();
    if (!lastCenterEl) return;
    const curC = App.ctx();
    if (state.preset === 'cover') { rerenderNet(g, curC); return; }
    cancelTensorRaf();
    renderAltView(g, curC, animate);
  }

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
      syncFilterDefaultPanel();
      return;
    }
    if (n.k === NK['종형'] && state.preset === 'cover' && sceneOf(g, c).types.includes(ni)) {
      pushUndo();
      clearSel();
      state.selNode = ni;
      tensor.kbCursor = { kind: 'l1', id: n.id };
      recordTrail(fullVarName(g, ni), true);
      rerenderGraph(false);
      App.select('n:' + n.id, { animate: true, focus: false });
      return;
    }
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

  function reselectFromState() {
    const g = ensureGraph();
    const o = { animate: false, push: false, focus: false };
    if (state.selEdge) App.select('edge:' + state.selEdge, o);
    else if (state.selCat) App.select('mkc:' + state.selCat.slice(4), o);
    else if (state.selNode != null) App.select('n:' + g.N[state.selNode].id, o);
    else if (state.selStd != null) App.select('n:' + g.N[state.selStd].id, o);
    else if (state.selGroup) App.select('grp:' + state.selGroup, o);
    else App.unselect({ push: false, restoreFocus: false });
  }

  // =========================================================================
  // 2 & 3. 종형 구성 보기(방사형 계층 곡선 번들) & 시장 동향 보기(중력장 곡선 번들)
  // =========================================================================
  const VT_MARGIN = 14, VT_RHO = { r: 0.42, b: 0.67, s: 0.90 }, VT_R = { r: 5, b: 4.5, s: 6 };
  const VT_GAP = 14, VT_STD_GAP = 16, VT_STD_PAD = 12, VT_BOX = [188, 46], VT_GO = 22, VT_LB_PAD = 2, VT_LBL_MAX = 16, VT_LBL_H = 16;
  const VT_SECTOR_MIN = 10, VT_SECTOR_PAD = 1;
  const MK_RO = 14, MK_RN = 7, MK_RC = 11, MK_MX = 96, MK_MY = 24, MK_CAT_RHO = 0.36, MK_CAT_GAP = 96, MK_U = 0.5, MK_FAR = 44;
  const MK_TITLE_N = 12, MK_TITLE_LEN = [16, 10];
  const MK_NONE = { week: 'grNewsNoneWeek', allweek: 'grNewsNoneAllWeek', all: 'grNewsNoneAll' };
  // 표시할 동향이 없는 비교 타사를 모은 회사 그룹 노드. 동향 분류와 같은 선택 경로(state.selCat, 'mkc:')를 쓰고 자료에는 없는 키다
  const MK_PACK_KEY = '동향 없는 비교 타사', MK_PACK_I = -1;
  const MK_PACK_TX = {
    name: n => `${MK_PACK_KEY} ${fmt(n)}개사`,
    note: '비교 타사로 선택했지만 현재 필터 조건에 해당하는 시장 동향이 없는 회사입니다.',
    empty: '현재 필터 조건에서는 해당하는 회사가 없습니다.',
    other: '그 밖의 회사',
  };
  const alt = {
    lay: null,
    bloomT: 0,
    suppressClick: false,
    cam: { zoom: 1, vx: 0, vy: 0, baseW: 0, baseH: 0, dispW: 0, dispH: 0, key: '' },
  };
  const vtCache = new Map();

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

  function zigzag(gEff, gap) {
    if (gEff >= gap - 1e-9) return 0;
    const g2 = gap * 1.06;
    return Math.sqrt(Math.max(0, g2 * g2 - gEff * gEff)) / 2;
  }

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

  const eOf = (g, s, tIdx, ek) => { const x = g.adj[s].find(y => y.isOut && y.j === tIdx && y.ek === ek); return x ? x.e : -1; };
  function revOf(g, vi) {
    if (vi == null) return null;
    const x = g.adj[vi].find(y => !y.isOut && y.ek === EK['개정']);
    return x ? { prev: x.j, e: x.e, p: g.E[x.e].p || {} } : null;
  }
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

  const riderCore = l => {
    const s = riderBody(l).replace(/\s*\((?:\d+년)?(?:비)?갱신형\)|\s*\(고지통합\)|\s*\(K?TA\d+(?:\.\d+)?\)|\s*무배당|^\[(?:비)?갱신형\]|\s+\d{4}$/g, '').trim();
    return s || riderBody(l);
  };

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
  const quadPts = (p0, c, p1, k) => Array.from({ length: k + 1 }, (_, i) => {
    const u = i / k, v = 1 - u;
    return [v * v * p0[0] + 2 * v * u * c[0] + u * u * p1[0], v * v * p0[1] + 2 * v * u * c[1] + u * u * p1[1]];
  });
  const cubicPts = (p0, c1, c2, p1, k) => Array.from({ length: k + 1 }, (_, i) => {
    const u = i / k, v = 1 - u;
    const b0 = v * v * v, b1 = 3 * v * v * u, b2 = 3 * v * u * u, b3 = u * u * u;
    return [b0 * p0[0] + b1 * c1[0] + b2 * c2[0] + b3 * p1[0], b0 * p0[1] + b1 * c1[1] + b2 * c2[1] + b3 * p1[1]];
  });
  const ptsBox = pts => {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    pts.forEach(([x, y]) => { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); });
    return [x0, y0, x1, y1];
  };
  function clipToBox(cx, cy, hw, hh, x, y) {
    const dx = x - cx, dy = y - cy;
    const s = Math.min(dx ? hw / Math.abs(dx) : Infinity, dy ? hh / Math.abs(dy) : Infinity);
    return [cx + dx * Math.min(1, s), cy + dy * Math.min(1, s)];
  }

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
  function lineHits(b, eb, own) {
    let n = 0;
    eb.forEach(([e, bb]) => { if ((own == null || (e.s !== own && e.t !== own)) && boxOv(b, bb) && e.pts.some((p, i) => i > 0 && segBox(e.pts[i - 1], p, b))) n++; });
    return n;
  }
  function bestCand(cands, free, eb, own) {
    let best = null, bv = Infinity;
    cands.forEach((b, k) => { if (!free(b)) return; const v = lineHits(b, eb, own) * 10 + k * 0.05; if (v < bv) { bv = v; best = b; } });
    return best;
  }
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
  function placeLabels(items, obstacles, W, H, edges) {
    const placed = [], out = new Map();
    const eb = edges.map(e => [e, ptsBox(e.pts)]);
    items.forEach(it => {
      const free = b => b[0] >= 1 && b[1] >= 1 && b[2] <= W - 1 && b[3] <= H - 1 && !placed.some(q => boxOv(b, q)) && !obstacles.some(([k, q]) => k !== it.key && boxOv(b, q));
      const base = labelCands(it.x, it.y, it.r, it.w, it.h || VT_LBL_H, it.nx, it.ny);
      const cands = it.must ? base.concat(farCands(it.x, it.y, it.r, it.w, it.h)) : base;
      const best = bestCand(cands, free, eb, it.ni);
      if (best) { placed.push(best); out.set(it.key, best); }
    });
    return out;
  }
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

  // 종형 구성 보기의 부채꼴 순서 후보. 대분류가 6개 이하(기본 범위)이면 domOrder 하나뿐이라 배치가 바뀌지 않는다.
  // 7개 이상(넓힌 범위)이면 domOrder, 새 대분류를 첫 대분류(암보장) 바로 뒤에 둔 순서(공통보장이 암보장, 뇌심장보장과 이웃),
  // 상해보장을 공통보장 바로 뒤에 둔 순서 셋 가운데 종형마다 vtLayout 이 고른다.
  function vtSectorOrders(g) {
    const d = domOrder(g);
    if (d.length <= 6) return [d];
    if (!g.vtSecOrders) {
      const rest = d.slice(5);
      g.vtSecOrders = [d, [d[0]].concat(rest, d.slice(1, 5)), d.slice(0, 5).concat(rest.filter(x => x === '상해보장'), rest.filter(x => x !== '상해보장'))];
    }
    return g.vtSecOrders;
  }

  // 종형 구성 레이아웃(모든 간선 100% 방사형 계층 곡선 및 대분류 스파인 번들)
  function vtLayout(g, vi, W, H) {
    const vf = state.vf;
    const key = ['vt', vi, W, H, vf.renew || '', vf.main ? 1 : 0, vf.dom || '', vf.rev ? 1 : 0].join('|');
    if (vtCache.has(key)) return vtCache.get(key);
    const t0 = performance.now();
    const ring = ringOf(W, H);
    const secOrders = vtSectorOrders(g);
    let domsAll = secOrders[0];
    let riders = vtRiders(g, vi);
    const rIdx = new Map(riders.map((r, i) => [r, i]));
    const benRider = new Map();
    let bens = [];
    riders.forEach(r => (g.riderBens.get(r) || []).forEach(b => { if (!benRider.has(b)) { benRider.set(b, r); bens.push(b); } }));
    const domSet = new Set(domsAll);
    const stdsOf = b => (g.benStds.get(b) || []).map(x => x.std).filter(s => domSet.has(domOf(g, s)));
    let stds = Array.from(new Set(bens.flatMap(stdsOf)));

    // 종형 내 실제 담보 수에 비례한 대분류 부채꼴 배분(14대분류 확장 시 빈 대분류가 둘레를 잠식하지 않도록 가중치 조정)
    const listsByDom = new Map(domsAll.map(d => [d, []]));
    stds.forEach(s => { const d = domOf(g, s); if (listsByDom.has(d)) listsByDom.get(d).push(s); });
    const nSec = Math.max(1, domsAll.length);
    const emptyW = nSec > 6 ? 0.55 : (VT_SECTOR_MIN + VT_SECTOR_PAD);
    const activePad = nSec > 6 ? 1.1 : VT_SECTOR_PAD;
    const wOf = d => {
      const cnt = listsByDom.get(d).length;
      return cnt > 0 ? (Math.max(cnt, nSec > 6 ? 1.5 : VT_SECTOR_MIN) + activePad) : emptyW;
    };
    const stdSet = new Set(stds);
    if (secOrders.length > 1) {
      // 후보 순서마다 부채꼴 가운데 각도를 구해, 대분류를 넘는 담보 관계의 각도 거리와 특약이 급부를 둔 대분류들의 퍼짐
      // (급부마다 특약 평균 각도에서 떨어진 거리의 제곱)을 더해 가장 작은 순서를 쓴다. 같으면 앞 후보(domOrder)를 쓴다
      const cd = (a, b) => { const x = ((a - b) % 1 + 1) % 1; return x > 0.5 ? 1 - x : x; };
      let best = null;
      secOrders.forEach(ord => {
        const tw = ord.reduce((acc, d) => acc + wOf(d), 0) || 1;
        const mid = new Map();
        let ca = 0;
        ord.forEach(d => { const w = wOf(d) / tw; mid.set(d, ca + w / 2); ca += w; });
        let cost = 0;
        stds.forEach(s => (g.stdRels.get(s) || []).forEach(rl => {
          if (rl.dir !== 'out' || !stdSet.has(rl.other)) return;
          const da = domOf(g, s), db = domOf(g, rl.other);
          if (da !== db) cost += cd(mid.get(da), mid.get(db));
        }));
        riders.forEach(r => {
          const ts = [];
          (g.riderBens.get(r) || []).forEach(b => { if (benRider.get(b) === r) stdsOf(b).forEach(s => ts.push(mid.get(domOf(g, s)))); });
          if (ts.length < 2) return;
          const m = circMean(ts);
          ts.forEach(x => { const v = cd(x, m); cost += v * v * 4; });
        });
        if (!best || cost < best[0] - 1e-9) best = [cost, ord];
      });
      domsAll = best[1];
    }
    const secW = domsAll.map(wOf);
    const totW = secW.reduce((a, b) => a + b, 0) || 1;
    const sectors = [];
    const domMidT = new Map();
    let curA = 0;
    domsAll.forEach((d, i) => {
      const b = curA + secW[i] / totW;
      sectors.push({ dom: d, a: curA, b });
      domMidT.set(d, (curA + b) / 2);
      curA = b;
    });

    const capR = Math.floor(ring.P * 0.36 / VT_GAP), capB = Math.floor(ring.P * 0.63 / VT_GAP);
    let kLim = null;
    const more = new Map();
    if (riders.length > capR || bens.length > capB) {
      const riderDomSpread = new Map();
      riders.forEach(r => {
        const dSet = new Set((g.riderBens.get(r) || []).flatMap(b => stdsOf(b)).map(s => domOf(g, s)).filter(Boolean));
        riderDomSpread.set(r, dSet.size || 99);
      });
      const ordered = bens.slice().sort((a, b) => {
        const ra = benRider.get(a), rb = benRider.get(b);
        const ma = benRole(g, ra, a) === '주급부' ? 0 : 1;
        const mb = benRole(g, rb, b) === '주급부' ? 0 : 1;
        if (vf.main && ma !== mb) return ma - mb;
        const sa = riderDomSpread.get(ra) || 99, sb = riderDomSpread.get(rb) || 99;
        return (sa - sb) || (ma - mb) || ((rIdx.get(ra) || 0) - (rIdx.get(rb) || 0)) || (a - b);
      });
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
      // kLim === 1 일 때도 표준담보마다 대표 급부 1개 이상을 유지하되, 이미 뽑힌 특약(단일과 인접 대분류 우선)을 공유해 특약 수와 교차를 최소화
      if (kLim <= 1 && perStd.size > 0) {
        const stdCands = new Map();
        const rCovers = new Map();
        perStd.forEach((v, s) => {
          const mainPool = vf.main ? v.filter(b => benRole(g, benRider.get(b), b) === '주급부') : v;
          const use = mainPool.length ? mainPool : v;
          const byR = new Map();
          use.forEach(b => {
            const r = benRider.get(b);
            if (!byR.has(r)) byR.set(r, b);
          });
          stdCands.set(s, byR);
          byR.forEach((_, r) => {
            if (!rCovers.has(r)) rCovers.set(r, []);
            rCovers.get(r).push(s);
          });
        });
        const uncov = new Set(perStd.keys());
        const chosenBen = new Map();
        const chosenRs = new Set();
        while (uncov.size > 0) {
          let bestR = null, bestScore = -1, bestSpread = 999, bestIdx = 1e9;
          rCovers.forEach((ss, r) => {
            let cnt = 0;
            const dSet = new Set();
            ss.forEach(s => {
              if (uncov.has(s)) {
                cnt++;
                const dm = domOf(g, s);
                if (dm) dSet.add(dm);
              }
            });
            if (!cnt) return;
            const doms = Math.max(1, dSet.size);
            const score = cnt / (doms * 1.5 - 0.5);
            const sp = riderDomSpread.get(r) || 99;
            const ri = rIdx.get(r) || 0;
            if (score > bestScore + 1e-9 || (Math.abs(score - bestScore) <= 1e-9 && (sp < bestSpread || (sp === bestSpread && ri < bestIdx)))) {
              bestR = r; bestScore = score; bestSpread = sp; bestIdx = ri;
            }
          });
          if (bestR == null) break;
          chosenRs.add(bestR);
          (rCovers.get(bestR) || []).forEach(s => {
            if (uncov.has(s)) {
              chosenBen.set(s, stdCands.get(s).get(bestR));
              uncov.delete(s);
            }
          });
        }
        const circDelta = (a, b) => {
          let d = ((a - b) % 1 + 1) % 1;
          return d > 0.5 ? d - 1 : d;
        };
        for (let pass = 0; pass < 3; pass++) {
          const rMeanT = new Map();
          const rCurStds = new Map();
          chosenBen.forEach((b, s) => {
            const r = benRider.get(b);
            if (!rCurStds.has(r)) rCurStds.set(r, []);
            rCurStds.get(r).push(s);
          });
          rCurStds.forEach((ss, r) => {
            const ts = ss.map(s => domMidT.get(domOf(g, s))).filter(x => x != null);
            if (ts.length) rMeanT.set(r, circMean(ts));
          });
          let changed = false;
          chosenBen.forEach((curB, s) => {
            const sT = domMidT.get(domOf(g, s));
            if (sT == null) return;
            const curR = benRider.get(curB);
            const curD = rMeanT.has(curR) ? Math.abs(circDelta(rMeanT.get(curR), sT)) : 0.5;
            let bestR = curR, bestD = curD;
            stdCands.get(s).forEach((_, r) => {
              if (!rMeanT.has(r) || r === curR) return;
              const d = Math.abs(circDelta(rMeanT.get(r), sT));
              if (d < bestD - 1e-6) { bestD = d; bestR = r; }
            });
            if (bestR !== curR) {
              chosenBen.set(s, stdCands.get(s).get(bestR));
              changed = true;
            }
          });
          if (!changed) break;
        }
        shown = new Set(chosenBen.values());
        rs = new Set(Array.from(shown).map(b => benRider.get(b)));
      }
      perStd.forEach((v, s) => { const n = v.filter(b => !shown.has(b)).length; if (n) more.set(s, n); });
      bens = bens.filter(b => shown.has(b));
      riders = riders.filter(r => rs.has(r));
    }

    const circDiff = (a, b) => {
      let d = ((a - b) % 1 + 1) % 1;
      return d > 0.5 ? d - 1 : d;
    };
    const stdPrimaryR = new Map();
    const riderShownStds = new Map();
    bens.forEach(b => {
      const r = benRider.get(b);
      stdsOf(b).forEach(s => {
        if (!stdPrimaryR.has(s)) stdPrimaryR.set(s, r);
        if (!riderShownStds.has(r)) riderShownStds.set(r, new Set());
        riderShownStds.get(r).add(s);
      });
    });

    const target = new Map();
    sectors.forEach(({ dom, a, b }) => {
      const ss = listsByDom.get(dom).slice();
      const ssSet = new Set(ss);
      const dMid = (a + b) / 2;
      let orderedSs = [];
      if (kLim != null && kLim <= 1 && ss.length > 2) {
        const groups = new Map();
        ss.sort((x, y) => x - y).forEach(s => {
          const gk = stdPrimaryR.has(s) ? stdPrimaryR.get(s) : (-1 - s);
          if (!groups.has(gk)) groups.set(gk, []);
          groups.get(gk).push(s);
        });
        const gKeys = Array.from(groups.keys());
        const gAdj = new Map(gKeys.map(k => [k, new Set()]));
        const gPull = new Map();
        gKeys.forEach(gk => {
          const mem = groups.get(gk);
          let pullSum = 0, pullCnt = 0;
          if (gk >= 0 && riderShownStds.has(gk)) {
            riderShownStds.get(gk).forEach(os => {
              const od = domOf(g, os);
              if (od && od !== dom && domMidT.has(od)) {
                pullSum += circDiff(domMidT.get(od), dMid) * 1.4;
                pullCnt++;
              }
            });
          }
          mem.forEach(s => {
            (g.stdRels.get(s) || []).forEach(rl => {
              if (ssSet.has(rl.other)) {
                const ogk = stdPrimaryR.has(rl.other) ? stdPrimaryR.get(rl.other) : (-1 - rl.other);
                if (ogk !== gk) { gAdj.get(gk).add(ogk); gAdj.get(ogk).add(gk); }
              } else {
                const od = domOf(g, rl.other);
                if (od && od !== dom && domMidT.has(od)) {
                  pullSum += circDiff(domMidT.get(od), dMid);
                  pullCnt++;
                }
              }
            });
          });
          gPull.set(gk, pullCnt ? pullSum / pullCnt : 0);
        });
        const gVis = new Set();
        const comps = [];
        gKeys.sort((x, y) => (gPull.get(x) - gPull.get(y)) || (x - y)).forEach(g0 => {
          if (gVis.has(g0)) return;
          const q = [g0], comp = [];
          gVis.add(g0);
          while (q.length) {
            const cur = q.shift();
            comp.push(cur);
            Array.from(gAdj.get(cur) || []).filter(nx => !gVis.has(nx))
              .sort((x, y) => (gPull.get(x) - gPull.get(y)) || (x - y))
              .forEach(nx => { gVis.add(nx); q.push(nx); });
          }
          const avgP = comp.reduce((acc, k) => acc + gPull.get(k), 0) / comp.length;
          comps.push({ comp, avgP, first: comp[0] });
        });
        comps.sort((x, y) => (x.avgP - y.avgP) || (x.first - y.first));
        // 넓힌 범위(대분류 7개 이상): 같은 특약 그룹 안에서도 다른 대분류와 담보 관계가 있는 표준담보를 그 대분류 쪽 끝에 둔다(sPull).
        // 같은 대분류로 끌리는 것끼리는, 연결된 표준담보의 위치가 이미 정해졌으면(앞서 배치한 대분류) 그 위치가 가까운 것을
        // 경계 쪽에 두어 관계 곡선이 서로 감싸는 모양(교차 없음)이 되게 한다(sNest). 기본 범위는 지금처럼 번호 순서다
        const sPull = new Map(), sNest = new Map();
        if (nSec > 6) {
          ss.forEach(s => {
            let sum = 0, cnt = 0, ps = 0, pc = 0;
            (g.stdRels.get(s) || []).forEach(rl => {
              if (ssSet.has(rl.other) || !stdSet.has(rl.other)) return;
              const od = domOf(g, rl.other);
              if (od && od !== dom && domMidT.has(od)) {
                sum += circDiff(domMidT.get(od), dMid); cnt++;
                if (target.has(rl.other)) { ps += circDiff(target.get(rl.other), dMid); pc++; }
              }
            });
            sPull.set(s, cnt ? sum / cnt : 0);
            if (pc) sNest.set(s, -ps / pc);
          });
        }
        const mCmp = (x, y) => ((sPull.get(x) || 0) - (sPull.get(y) || 0)) || ((sNest.get(x) || 0) - (sNest.get(y) || 0)) || (x - y);
        comps.forEach(({ comp }) => {
          comp.forEach(gk => {
            const mem = groups.get(gk);
            const mSet = new Set(mem);
            const mVis = new Set();
            mem.sort(mCmp).forEach(s0 => {
              if (mVis.has(s0)) return;
              const q = [s0]; mVis.add(s0);
              while (q.length) {
                const cur = q.shift();
                orderedSs.push(cur);
                (g.stdRels.get(cur) || []).map(rl => rl.other).filter(o => mSet.has(o) && !mVis.has(o)).sort(mCmp).forEach(nx => {
                  mVis.add(nx); q.push(nx);
                });
              }
            });
          });
        });
      } else {
        const visited = new Set();
        ss.sort((x, y) => x - y).forEach(s0 => {
          if (visited.has(s0)) return;
          const q = [s0];
          visited.add(s0);
          while (q.length) {
            const cur = q.shift();
            orderedSs.push(cur);
            (g.stdRels.get(cur) || []).map(rl => rl.other).filter(o => ssSet.has(o) && !visited.has(o)).sort((x, y) => x - y).forEach(nx => {
              visited.add(nx);
              q.push(nx);
            });
          }
        });
      }
      orderedSs.forEach((si, k) => target.set(si, a + (b - a) * (k + 1) / (orderedSs.length + 1)));
    });
    stds.sort((a, b) => (target.get(a) ?? 0) - (target.get(b) ?? 0) || a - b);

    const PS = ring.P * VT_RHO.s;
    const stdPad = nSec > 6 ? 2.5 : VT_STD_PAD;
    const st = new Map();
    sectors.forEach(({ dom, a, b }) => {
      const mem = stds.filter(s => domOf(g, s) === dom);
      if (!mem.length) return;
      const [px, gp] = pavaSpread(mem.map(s => target.get(s) * PS), a * PS + stdPad, b * PS - stdPad, VT_STD_GAP);
      if (gp * 2 < VT_STD_GAP - 0.2) {
        const g3 = VT_STD_GAP * 1.08;
        const off3 = Math.min(11.5, Math.sqrt(Math.max(0, g3 * g3 - gp * gp)) * 0.62);
        const lanes = [-off3, 0, off3];
        mem.forEach((s, i) => st.set(s, [px[i] / PS, lanes[i % 3]]));
      } else {
        const off = zigzag(gp, VT_STD_GAP);
        mem.forEach((s, i) => st.set(s, [px[i] / PS, off ? (i % 2 ? off : -off) : 0]));
      }
    });
    stds = stds.filter(s => st.has(s));

    const btg = new Map(), rtg = new Map();
    const bStdT = new Map();
    bens.forEach(b => {
      const ss = stdsOf(b).filter(s => st.has(s));
      if (ss.length) {
        const tm = circMean(ss.map(s => st.get(s)[0]));
        bStdT.set(b, tm);
        btg.set(b, tm);
      }
    });
    riders.forEach(r => { const ts = (g.riderBens.get(r) || []).filter(b => btg.has(b) && benRider.get(b) === r).map(b => btg.get(b)); if (ts.length) rtg.set(r, circMean(ts)); });
    if (kLim != null && kLim <= 1) {
      for (let sw = 0; sw < 4; sw++) {
        bens.forEach(b => {
          const sT = bStdT.get(b);
          const rT = rtg.get(benRider.get(b));
          if (sT != null && rT != null) btg.set(b, circMean([sT, rT]));
        });
        riders.forEach(r => {
          const ts = (g.riderBens.get(r) || []).filter(b => btg.has(b) && benRider.get(b) === r).map(b => btg.get(b));
          if (ts.length) rtg.set(r, circMean(ts));
        });
      }
    }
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
    const spB = circSpread(bens.map((b, k) => {
      const bt = btg.get(b);
      const stT = bStdT.get(b);
      const tie = (kLim != null && kLim <= 1 && stT != null) ? circDiff(stT, bt) * 1e-4 : 0;
      return [b, bt + tie + 1e-6 * k];
    }), ring.P * VT_RHO.b, VT_GAP);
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
    if (nSec > 6 && nodes.length > 1) {
      for (let it = 0; it < 24; it++) {
        let moved = false;
        for (let i = 0; i < nodes.length; i++) {
          for (let j = i + 1; j < nodes.length; j++) {
            const a = nodes[i], b = nodes[j];
            let dx = b.x - a.x, dy = b.y - a.y;
            let d = Math.hypot(dx, dy);
            const need = a.r + b.r + 1.5;
            if (d < need) {
              if (d < 0.01) { dx = 1; dy = 0; d = 1; }
              const push = (need - d) * 0.54;
              a.x -= (dx / d) * push; a.y -= (dy / d) * push;
              b.x += (dx / d) * push; b.y += (dy / d) * push;
              moved = true;
            }
          }
        }
        if (!moved) break;
      }
    }

    const fullNm = fullVarName(g, vi);
    const boxW = Math.min(Math.max(VT_BOX[0], Math.ceil(textW(fullNm, 600)) + 14 + VT_GO + 2), VT_BOX[0] + VT_BOX_XW);
    const nameLines = wrapName(fullNm, boxW - 14 - VT_GO, 600);
    const cx = ring.cx, cy = ring.cy, hw = boxW / 2, hh = (VT_BOX[1] + (nameLines.length - 1) * VT_NAME_LH) / 2;
    const box = [cx - hw, cy - hh, cx + hw, cy + hh];

    // 보장 대분류별 내부 스파인 분기점(rho ≈ 0.21, 중앙 상자 바깥 여유 보장)
    const spineOfSector = midT => {
      let [sx, sy] = ring.pt(midT, 0.21);
      if (sx > box[0] - 12 && sx < box[2] + 12 && sy > box[1] - 12 && sy < box[3] + 12) {
        const bp = clipToBox(cx, cy, hw + 14, hh + 14, sx, sy);
        sx = bp[0]; sy = bp[1];
      }
      return [sx, sy];
    };
    const domMidMap = new Map(sectors.map(sc => [sc.dom, spineOfSector((sc.a + sc.b) / 2)]));
    const lonelySpine = outT != null ? spineOfSector(outT) : [cx, cy - hh - 16];
    const lonelySet = new Set(lonely);
    const shownSet = new Set(bens);

    const riderSpine = r => {
      if (lonelySet.has(r)) return lonelySpine;
      const mappedDoms = Array.from(new Set((g.riderBens.get(r) || []).filter(b => shownSet.has(b)).flatMap(b => stdsOf(b)).map(s => domOf(g, s)).filter(Boolean)));
      if (mappedDoms.length > 1) {
        const ndR = nmap.get(r);
        return ndR ? spineOfSector(ndR.t) : lonelySpine;
      }
      const primaryDom = mappedDoms[0] || ((g.N[r].p['보장대분류'] || [])[0]) || sectors[0].dom;
      return domMidMap.get(primaryDom) || lonelySpine;
    };

    // 1) 종형 상자 -> 특약: 대분류 스파인 수렴(beta = 0.72) 3차 베지어 곡선
    const BETA_VT = 0.72;
    riders.forEach(r => {
      const nd = nmap.get(r);
      const sp = riderSpine(r);
      const indiv = spineOfSector(nd.t);
      const c1 = [indiv[0] * (1 - BETA_VT) + sp[0] * BETA_VT, indiv[1] * (1 - BETA_VT) + sp[1] * BETA_VT];
      const p0 = clipToBox(cx, cy, hw, hh, c1[0], c1[1]);
      const p3 = [nd.x, nd.y];
      const d2 = Math.hypot(p3[0] - c1[0], p3[1] - c1[1]) * 0.38;
      const c2 = [p3[0] - nd.nx * d2, p3[1] - nd.ny * d2];
      edges.push({ k: '포함', s: vi, t: r, e: eOf(g, vi, r, EK['포함']), c1, c2, pts: cubicPts(p0, c1, c2, p3, 14) });
    });

    // 2) 특약 -> 급부(포함) & 3) 급부 -> 표준담보(매핑): 법선 기반 매끄러운 방사 S-커브
    bens.forEach(b => {
      const r = benRider.get(b), p = nmap.get(r), q = nmap.get(b);
      const p0 = [p.x, p.y], p3 = [q.x, q.y];
      const h = Math.hypot(q.x - p.x, q.y - p.y) * 0.36;
      const c1 = [p.x + p.nx * h, p.y + p.ny * h];
      const c2 = [q.x - q.nx * h, q.y - q.ny * h];
      edges.push({ k: '포함', s: r, t: b, e: eOf(g, r, b, EK['포함']), c1, c2, pts: cubicPts(p0, c1, c2, p3, 12) });
    });
    bens.forEach(b => (g.benStds.get(b) || []).forEach(x => {
      const q = nmap.get(x.std);
      if (!q) return;
      const p = nmap.get(b);
      const p0 = [p.x, p.y], p3 = [q.x, q.y];
      const h = Math.hypot(q.x - p.x, q.y - p.y) * 0.36;
      const c1 = [p.x + p.nx * h, p.y + p.ny * h];
      const c2 = [q.x - q.nx * h, q.y - q.ny * h];
      edges.push({ k: '매핑', s: b, t: x.std, e: x.e, c1, c2, pts: cubicPts(p0, c1, c2, p3, 12) });
    }));

    // 4) 결합제약(특약 -> 특약): 중앙 상자를 피하는 완만한 아크 곡선 + 화살표
    const rSet = new Set(riders);
    riders.forEach(r => g.adj[r].forEach(x => {
      if (!x.isOut || x.ek !== EK['결합제약'] || !rSet.has(x.j)) return;
      const p = nmap.get(r), q = nmap.get(x.j);
      const midT = circMean([p.t, q.t]);
      let apex = ring.pt(midT, VT_RHO.r - 0.10);
      const mx = (p.x + q.x) * 0.5, my = (p.y + q.y) * 0.5;
      let ctrl = [2 * apex[0] - mx, 2 * apex[1] - my];
      let sample = quadPts([p.x, p.y], ctrl, [q.x, q.y], 12);
      const growBox = [box[0] - 6, box[1] - 6, box[2] + 6, box[3] + 6];
      if (sample.some((pt, idx) => idx > 0 && segBox(sample[idx - 1], pt, growBox))) {
        apex = ring.pt(midT, VT_RHO.r + 0.10);
        ctrl = [2 * apex[0] - mx, 2 * apex[1] - my];
      }
      const d0 = Math.hypot(ctrl[0] - p.x, ctrl[1] - p.y) || 1;
      const d1 = Math.hypot(q.x - ctrl[0], q.y - ctrl[1]) || 1;
      const p0 = [p.x + (ctrl[0] - p.x) / d0 * (VT_R.r + 1), p.y + (ctrl[1] - p.y) / d0 * (VT_R.r + 1)];
      const p3 = [q.x - (q.x - ctrl[0]) / d1 * (VT_R.r + 3), q.y - (q.y - ctrl[1]) / d1 * (VT_R.r + 3)];
      edges.push({ k: '결합제약', s: r, t: x.j, e: x.e, ctrl, pts: quadPts(p0, ctrl, p3, 12) });
    }));

    // 5) 담보 관계(표준담보 -> 표준담보): 둘레 밀착 안팎 2차 베지어 곡선 다중 후보 탐색
    const rels = [];
    stds.forEach(s => (g.stdRels.get(s) || []).forEach(x => {
      if (x.dir !== 'out' || !nmap.has(x.other)) return;
      const p = nmap.get(s), q = nmap.get(x.other);
      const p0 = [p.x, p.y], p1 = [q.x, q.y];
      const L = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]) || 1;
      const mx = (p0[0] + p1[0]) / 2, my = (p0[1] + p1[1]) / 2, nxp = -(p1[1] - p0[1]) / L, nyp = (p1[0] - p0[0]) / L;
      const cands = [];
      [0.10, 0.18, 0.28, 0.40, 0.52].forEach(k => [1, -1].forEach(sg => {
        const c = [mx + sg * k * L * nxp, my + sg * k * L * nyp];
        cands.push([c, quadPts(p0, c, p1, 12)]);
      }));
      const midT = circMean([p.t, q.t]);
      [VT_RHO.s + 0.03, VT_RHO.s + 0.06, VT_RHO.s + 0.09, VT_RHO.s - 0.04, VT_RHO.s - 0.08, VT_RHO.s - 0.13, VT_RHO.s - 0.20].forEach(rr => {
        const A = ring.pt(midT, Math.min(0.99, Math.max(0.2, rr)));
        const ci = [2 * A[0] - mx, 2 * A[1] - my];
        cands.push([ci, quadPts(p0, ci, p1, 12)]);
      });
      // 넓힌 범위: 표준담보 원 바깥으로 돌아가는 3차 곡선 후보(양 끝에서 바깥 법선 방향으로 나갔다가 들어온다).
      // 원 안쪽 곡선은 두 표준담보 사이에 있는 표준담보의 매핑 간선을 모두 가로지르므로, 노드를 지나지 않는 바깥 곡선이 있으면 교차가 줄어든다
      if (nSec > 6) {
        const dx = p1[0] - p0[0], dy = p1[1] - p0[1];
        const tan = (nd, sg) => { let tx = -nd.ny, ty = nd.nx; if ((tx * dx + ty * dy) * sg < 0) { tx = -tx; ty = -ty; } return [tx, ty]; };
        const [t0x, t0y] = tan(p, 1), [t1x, t1y] = tan(q, -1);
        [26, 36, 50, 0.3 * L, 0.45 * L].forEach(hh => [0, 0.2, 0.35].forEach(kf => {
          const c1 = [p0[0] + p.nx * hh + t0x * kf * L, p0[1] + p.ny * hh + t0y * kf * L];
          const c2 = [p1[0] + q.nx * hh + t1x * kf * L, p1[1] + q.ny * hh + t1y * kf * L];
          cands.push([null, cubicPts(p0, c1, c2, p1, 12), c1, c2]);
        }));
      }
      const ok = cands.filter(c => c[1].every(([x0, y0]) => x0 >= 1 && x0 <= W - 1 && y0 >= 1 && y0 <= H - 1));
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
        return thr * 100 + cr + ln * 0.004;
      });
      rl.bbs = rl.cands.map(([, pts]) => ptsBox(pts));
      rl.pick = 0;
    });
    const relOrder = rels.map((_, i) => i).sort((a, b) => rels[a].len - rels[b].len || a - b);
    const done = new Set();
    for (let pass = 0; pass < 3; pass++) {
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
    rels.forEach(rl => {
      const [c, pts, c1, c2] = rl.cands[rl.pick];
      if (c1) edges.push({ k: '담보 관계', s: rl.s, t: rl.t2, e: rl.e, rel: rl.rel, c1, c2, pts });
      else edges.push({ k: '담보 관계', s: rl.s, t: rl.t2, e: rl.e, rel: rl.rel, ctrl: c, pts });
    });

    const secLines = sectors.map(sc => [ring.pt(sc.a, VT_RHO.b + 0.08), ring.pt(sc.a, 1.0)]);
    const rv = vf.rev ? revOf(g, vi) : null;
    let revLine = null;
    if (rv) {
      const tx = t('grRevLineTpl', { a: fmt(+(rv.p['신설'] || 0)), b: fmt(+(rv.p['변경'] || 0)), c: fmt(+(rv.p['종료'] || 0)), del: App.label('종료') });
      const w = textW(tx);
      revLine = { tx, box: [cx - w / 2, box[3] + 6, cx + w / 2, box[3] + 6 + VT_LBL_H] };
    }
    const badges = [];
    more.forEach((n, s) => {
      const nd = nmap.get(s);
      if (!nd) return;
      const tx = '+' + fmt(n), w = textW(tx, 600) + 8, h = 16;
      const baseA = Math.atan2(-nd.ny, -nd.nx);
      const outA = Math.atan2(nd.ny, nd.nx);
      let bb = null;
      const tryBadgeAt = (ang, d) => {
        const bx = nd.x + Math.cos(ang) * (d + Math.abs(Math.cos(ang)) * w * 0.5);
        const by = nd.y + Math.sin(ang) * (d + Math.abs(Math.sin(ang)) * h * 0.5);
        const b = [bx - w / 2, by - h / 2, bx + w / 2, by + h / 2];
        if (b[0] < 2 || b[1] < 2 || b[2] > W - 2 || b[3] > H - 2) return null;
        if (boxOv(b, box)) return null;
        if (revLine && boxOv(b, revLine.box)) return null;
        if (badges.some(o => boxOv(b, o.box))) return null;
        if (nodes.some(o => o.ni !== s && boxOv(b, cbox(o.x, o.y, o.r + 1.5)))) return null;
        return b;
      };
      for (const dr of [3, 12, 22, 34, 48, 62, 78, 94]) {
        for (const da of [0, 0.18, -0.18, 0.36, -0.36, 0.56, -0.56, 0.78, -0.78, 1.05, -1.05]) {
          bb = tryBadgeAt(baseA + da, nd.r + dr);
          if (bb) break;
        }
        if (bb) break;
        for (const da of [0, 0.22, -0.22, 0.44, -0.44, 0.7, -0.7]) {
          bb = tryBadgeAt(outA + da, nd.r + dr);
          if (bb) break;
        }
        if (bb) break;
      }
      if (!bb) {
        for (let gy = 6; gy <= H - h - 6 && !bb; gy += 9) {
          for (let gx = 6; gx <= W - w - 6 && !bb; gx += 10) {
            const b = [gx, gy, gx + w, gy + h];
            if (!boxOv(b, box) && !(revLine && boxOv(b, revLine.box)) && !badges.some(o => boxOv(b, o.box)) && !nodes.some(o => boxOv(b, cbox(o.x, o.y, o.r + 1.5)))) bb = b;
          }
        }
      }
      if (bb) badges.push({ s, n, tx, box: bb });
    });

    const obstacles = nodes.map(n => ['n' + n.ni, cbox(n.x, n.y, n.r + 2)]).concat([['box', box]], badges.map(b => ['b' + b.s, b.box]));
    if (revLine) obstacles.push(['rev', revLine.box]);
    const vs = g.summary && g.summary['종형'] && g.summary['종형'][g.N[vi].id];
    const secLabels = [];
    sectors.forEach(sc => {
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
    let outLabel = null;
    if (lonely.length && outT != null) {
      const tx = t('grOutOfMap'), w = textW(tx, 600), h = VT_LBL_H;
      for (const rr of [VT_RHO.r - 0.09, VT_RHO.r + 0.09, VT_RHO.r - 0.14, VT_RHO.r + 0.14]) {
        const [px, py] = ring.pt(outT, rr);
        const b = [px - w / 2, py - h / 2, px + w / 2, py + h / 2];
        if (b[0] >= 1 && b[2] <= W - 1 && !obstacles.some(([, q]) => boxOv(b, q))) { outLabel = { tx, box: b }; obstacles.push(['out', b]); break; }
      }
    }

    const items = [];
    const labelText = new Map();
    stds.forEach(s => { const nd = nmap.get(s); const tx = g.N[s].l; labelText.set(s, { body: tx, suffix: '' }); items.push({ key: 'n' + s, ni: s, x: nd.x, y: nd.y, r: nd.r, nx: nd.nx, ny: nd.ny, w: textW(tx) }); });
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
    const waveR = f1(Math.min(lay.ring.rx, lay.ring.ry) * 0.90);
    parts.push(`<defs><marker id="gr-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path class="gr-arrow-h" d="M0,0 L8,4 L0,8 z"/></marker>${lbMask('gr-vt-lbm', W, H, lbBoxes)}</defs>`);
    parts.push(`<g class="gr-l-sec" mask="url(#gr-vt-lbm)"><circle class="gr-vt-wave" cx="${f1(lay.ring.cx)}" cy="${f1(lay.ring.cy)}" r="${waveR}" style="transform-origin:${f1(lay.ring.cx)}px ${f1(lay.ring.cy)}px"/>${lay.secLines.map(([p, q]) => `<line class="gr-vsec-l" x1="${f1(p[0])}" y1="${f1(p[1])}" x2="${f1(q[0])}" y2="${f1(q[1])}"/>`).join('')}</g>`);
    parts.push('<g class="gr-l-edges" mask="url(#gr-vt-lbm)">');
    lay.edges.forEach(e => {
      const ek = e.e >= 0 ? g.E[e.e] : null;
      const sId = g.N[e.s] ? g.N[e.s].id : '', tId = g.N[e.t] ? g.N[e.t].id : '';
      let cls = 'gr-ve';
      if (e.k === '포함') cls += ' gr-ve-inc';
      else if (e.k === '매핑') { const st2 = ek && ek.p ? ek.p['검토상태'] : ''; cls += ' gr-ve-map' + (st2 === '승인' || st2 === '수정' ? ' is-human' : ''); }
      else if (e.k === '담보 관계') cls += ' gr-e-rel gr-ve-rel ' + (e.rel === '통합' ? 'gr-e-rel-uni' : 'gr-e-rel-inc');
      else if (e.k === '결합제약') cls += ' gr-ve-cons';
      const tier = e.k === '포함' ? (e.s === vi ? 1 : 2) : e.k === '매핑' ? 3 : 4;
      const pLen = tier <= 3 ? ' pathLength="1"' : '';
      const nm = g.ekindLabels[EK[e.k]] || e.k;
      const marker = e.k === '결합제약' ? ' marker-end="url(#gr-arrow)"' : '';
      const attrs = `class="gr-e ${cls}" data-gr-tier="${tier}"${pLen} data-gr-ekind="${esc(e.k)}" data-gr-s="${esc(sId)}" data-gr-t="${esc(tId)}"${e.e >= 0 ? ` data-gr-e="${e.e}"` : ''} data-tip-title="${esc(nm)}" data-tip-sub="${esc(`${g.N[e.s].l} -> ${g.N[e.t].l}`)}"${marker}`;
      const p0 = e.pts[0], pEnd = e.pts[e.pts.length - 1];
      if (e.c1 && e.c2) {
        parts.push(`<path ${attrs} d="M${f1(p0[0])},${f1(p0[1])} C${f1(e.c1[0])},${f1(e.c1[1])} ${f1(e.c2[0])},${f1(e.c2[1])} ${f1(pEnd[0])},${f1(pEnd[1])}"/>`);
      } else if (e.ctrl) {
        parts.push(`<path ${attrs} d="M${f1(p0[0])},${f1(p0[1])} Q${f1(e.ctrl[0])},${f1(e.ctrl[1])} ${f1(pEnd[0])},${f1(pEnd[1])}"/>`);
      }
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
        const d = domOf(g, nd.ni), di = domIdxOf(g, d);
        const slot = Math.min(13, di);
        fill = ` style="fill:var(--gr-dom-${slot})"`;
        glyph += domSwatchInnerSVG(di, nd.r, 0, 0);
        sub.push(d);
        const bd = lay.badges.find(b => b.s === nd.ni);
        if (bd) sub.push(t('grMoreBenTpl', { n: fmt(bd.n) }));
      }
      const pull = nd.kind === 'r' ? 0.72 : nd.kind === 'b' ? 0.48 : 0.34;
      const bx = f1((lay.ring.cx - nd.x) * pull), by = f1((lay.ring.cy - nd.y) * pull);
      parts.push(`<g class="${cls}" transform="translate(${f1(nd.x)} ${f1(nd.y)})" tabindex="-1" role="button" aria-label="${esc(n.l)}" data-gr-fk="v:${esc(n.id)}" data-gr-id="${esc(n.id)}" data-gr-mid="${esc(n.id)}" data-gr-idx="${nd.ni}" data-gr-kind="${KIND_NM[nd.kind]}" data-gr-r="${f1(nd.r)}"${nd.kind === 'r' && n.p['갱신여부'] ? ` data-gr-renew="${esc(n.p['갱신여부'])}"` : ''} data-aim="circle" data-tip-title="${esc(n.l)}" data-tip-sub="${esc(sub.join(' / '))}"><g class="gr-v-in" style="--gr-bx:${bx}px;--gr-by:${by}px"><circle class="gr-v-c" r="${f1(nd.r)}"${fill}/>${glyph}</g></g>`);
    });
    parts.push('</g>');

    const vs = g.summary && g.summary['종형'] && g.summary['종형'][vn.id];
    const um = vs && vs['미연결급부'] != null ? +vs['미연결급부'] : null;
    const [bx0, by0, bx1, by1] = lay.box;
    const bw = bx1 - bx0, bh = by1 - by0;
    const umTx = um != null ? t('grUnmappedTpl', { n: fmt(um) }) : '';
    const maxW = bw - 14 - VT_GO;
    let org = orgLabel(vn.o);
    const orgMax = maxW - (umTx ? textW(umTx) + 8 : 0);
    if (textW(org) > orgMax) { while (org.length > 1 && textW(org + '…') > orgMax) org = org.slice(0, -1); org += '…'; }
    const asc = textAsc();
    parts.push(`<g class="gr-l-box"><g class="gr-vbox" transform="translate(${f1(lay.ring.cx)} ${f1(lay.ring.cy)})" tabindex="0" role="button" aria-label="${esc(fullVarName(g, vi))}" data-gr-fk="v:${esc(vn.id)}" data-gr-id="${esc(vn.id)}" data-gr-mid="${esc(vn.id)}" data-gr-idx="${vi}" data-gr-kind="종형"${um != null ? ` data-gr-unmapped="${um}"` : ''} data-aim="rect" data-tip-title="${esc(fullVarName(g, vi))}" data-tip-sub="${esc([orgLabel(vn.o), umTx].filter(Boolean).join(' / '))}"><g class="gr-vbox-in">`
      + `<rect class="gr-vbox-r" x="${f1(-bw / 2)}" y="${f1(-bh / 2)}" width="${f1(bw)}" height="${f1(bh)}"/>`
      + `<text class="gr-tx" x="${f1(-bw / 2 + 7)}" y="${f1(-bh / 2 + 4 + asc)}">${esc(org)}</text>`
      + (umTx ? `<text class="gr-tx gr-vbox-um" x="${f1(bw / 2 - 7 - VT_GO)}" y="${f1(-bh / 2 + 4 + asc)}" text-anchor="end">${esc(umTx)}</text>` : '')
      + `<text class="gr-tx gr-vbox-nm" x="${f1(-bw / 2 + 7)}" y="${f1(-bh / 2 + 4 + asc + NET_FS + 5)}">${lay.nameLines.map((ln, k) => `<tspan x="${f1(-bw / 2 + 7)}"${k ? ` dy="${VT_NAME_LH}"` : ''}>${esc(ln)}</tspan>`).join('')}</text>`
      + `<line class="gr-vbox-div" x1="${f1(bw / 2 - VT_GO)}" y1="${f1(-bh / 2 + 6)}" x2="${f1(bw / 2 - VT_GO)}" y2="${f1(bh / 2 - 6)}"/>`
      + `<path class="gr-vbox-go" d="M${f1(bw / 2 - VT_GO / 2 - 3)},-7 L${f1(bw / 2 - VT_GO / 2 + 4)},0 L${f1(bw / 2 - VT_GO / 2 - 3)},7"/></g></g></g>`);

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

  // ---------- 시장 동향 보기(오비탈 아크 & 중력장 스파인 곡선 번들링) ----------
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
  function mkData(g, c) {
    const news = mkNewsSet(g, state.nf).filter(ni => newsPub(g, ni));
    const byOrg = new Map();
    news.forEach(ni => { const pb = newsPub(g, ni); if (!byOrg.has(pb.org)) byOrg.set(pb.org, []); byOrg.get(pb.org).push([ni, pb.e]); });
    const newest = (a, b) => String(g.N[b[0]].p['발표일자'] || '').localeCompare(String(g.N[a[0]].p['발표일자'] || '')) || a[0] - b[0];
    byOrg.forEach(list => list.sort(newest));
    const cmp = mkCmpOrgs(g, c);
    const rank = n => { const k = n.p['기관구분']; if (k === '보험회사') return n.p['업권'] === '생명보험' ? 0 : n.p['업권'] === '손해보험' ? 1 : 2; return k === '감독기관' ? 3 : k === '협회' ? 4 : k === '업계 공통' ? 5 : 6; };
    const rest = g.N.filter(n => n.k === NK['회사'] && !cmp.includes(n.i) && byOrg.has(n.i)).sort((a, b) => rank(a) - rank(b) || String(a.o).localeCompare(String(b.o)));
    // 표시할 동향이 없는 비교 타사가 둘 이상이면 노드 하나로 모은다(우체국은 동향이 없어도 따로 둔다)
    const none = cmp.filter(oi => g.N[oi].o !== 'EPOST' && !byOrg.has(oi));
    const pack = none.length > 1 ? none : [];
    const orgs = cmp.filter(oi => !pack.includes(oi)).concat(rest.map(n => n.i));
    const catOf = ni => String(g.N[ni].p['분류유형'] || '');
    const catCnt = new Map();
    news.forEach(ni => catCnt.set(catOf(ni), (catCnt.get(catOf(ni)) || 0) + 1));
    const cats = Array.from(catCnt.keys()).sort((a, b) => catCnt.get(b) - catCnt.get(a) || a.localeCompare(b));
    return { news, byOrg, cmp, orgs, pack, cats, catCnt, catOf };
  }

  function norm2(dx, dy) {
    const L = Math.hypot(dx, dy) || 1;
    return [dx / L, dy / L, L];
  }

  function mkLayout(g, c, W, H, shrunk) {
    const t0 = performance.now();
    const d0 = mkData(g, c);
    const d = d0.pack.length ? Object.assign({}, d0, { orgs: d0.orgs.concat(MK_PACK_I) }) : d0;
    const LH = VT_LBL_H;
    // 폭이 좁아 그림을 줄여 그리면 글자가 배율보다 조금 넓게 그려진다(Chromium 측정 최대 6%). Windows 등에서는 SVG getBBox 가 Canvas 측정 폭보다 약 1.7px 넓어 여유 2px 을 더한다
    const tw = (tx, wt) => textW(tx, wt) * (shrunk ? 1.07 : 1) + 2;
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
    const Po = perim(rx, ry);
    for (let round = 0; round < 4; round++) {
      const tgt = d.orgs.map(oi => { const ks = (d.byOrg.get(oi) || []).map(([ni]) => tC.get(d.catOf(ni))); return [oi, ks.length ? circMean(ks) : tO.get(oi)]; });
      circSpread(tgt, Po, Po / Math.max(1, nO) * 0.9).forEach(([tt], oi) => tO.set(oi, tt));
      placeCats();
    }
    const ord = d.orgs.slice().sort((a, b) => tO.get(a) - tO.get(b) || a - b);
    // 둘레를 균등하게 나누되 이름이 긴 회사 그룹에는 두 배의 간격을 준다
    const slots = Math.max(1, nO + (d.pack.length ? 1 : 0)), iPack = ord.indexOf(MK_PACK_I);
    const slotOf = k => (iPack < 0 || k < iPack ? k : k === iPack ? k + 0.5 : k + 1) / slots;
    const base = circMean(ord.map((oi, k) => tO.get(oi) - slotOf(k)));
    ord.forEach((oi, k) => tO.set(oi, (base + slotOf(k)) % 1));
    placeCats();

    const nodes = [], edges = [], cedges = [], labels = [];
    const pos = new Map();
    d.orgs.forEach(oi => {
      const [x, y] = at(tO.get(oi), rx, ry);
      const th = 2 * Math.PI * tO.get(oi) - Math.PI / 2;
      const nd = oi === MK_PACK_I
        ? { ni: oi, key: 'MKC:' + MK_PACK_KEY, kind: 'p', x, y, r: MK_RO, cnt: d.pack.length, cmp: true, nx: Math.cos(th), ny: Math.sin(th) }
        : { ni: oi, kind: 'o', x, y, r: MK_RO, cnt: (d.byOrg.get(oi) || []).length, cmp: d.cmp.includes(oi), nx: Math.cos(th), ny: Math.sin(th) };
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

    const fixed = nodes.slice();
    const placed = [];
    let nodeBox = nodes.map(n => [n.kind === 'c' ? n.key : n.ni, cbox(n.x, n.y, n.r + 1)]), eb = [];
    const free = (b, own) => b[0] >= 1 && b[1] >= 1 && b[2] <= W - 1 && b[3] <= H - 1 && !placed.some(q => boxOv(b, q)) && !nodeBox.some(([k, q]) => k !== own && boxOv(b, q));
    // 이름은 자기 노드 둘레에 배치하고, 공간이 없으면 조금 떨어진 위치까지 본다. 다른 회사나 동향 분류가 더 가까운 위치는 쓰지 않는다
    const gapTo = (b, n) => Math.hypot(Math.max(b[0] - n.x, 0, n.x - b[2]), Math.max(b[1] - n.y, 0, n.y - b[3])) - n.r;
    const isOwn = (b, nd) => { const g0 = gapTo(b, nd); return g0 <= MK_FAR && fixed.every(n => n === nd || gapTo(b, n) > g0 + 1); };
    const block = (nd, own, w, h) => {
      const pick1 = cands => bestCand(cands.filter(b => isOwn(b, nd)), b => free(b, own), eb, own);
      return pick1(labelCands(nd.x, nd.y, nd.r, w, h, nd.nx, nd.ny).concat(labelCands(nd.x, nd.y, nd.r + 18, w, h, nd.nx, nd.ny)))
        || pick1(farCands(nd.x, nd.y, nd.r, w, h));
    };
    // 회사 이름과 동향 분류 이름을 시장 동향 점보다 먼저 배치하고(점은 아래에서 이름을 피해 옮긴다), 업권과 건수를 적는 둘째 행은 공간이 있을 때만 이름 아래에 표시한다(없으면 호버로 본다)
    const orgLbs = d.orgs.map(oi => {
      const nd = pos.get('o' + oi), n = nd.kind === 'p' ? null : g.N[oi];
      const none = t(MK_NONE[state.nf] || MK_NONE.week);
      if (!n) return { oi, nd, nm: MK_PACK_TX.name(nd.cnt), tx2: none };
      const sub = [];
      if (n.p['기관구분'] && n.p['기관구분'] !== '보험회사') sub.push(App.label(n.p['기관구분']));
      if (n.p['업권'] === '생명보험' || n.p['업권'] === '손해보험') sub.push(App.label(n.p['업권']));
      if (nd.cmp && n.o !== 'EPOST') sub.push(t('grCmpPeer'));
      sub.push(nd.cnt ? t('grNewsCntTpl', { n: fmt(nd.cnt) }) : none);
      return { oi, nd, nm: orgLabel(n.o), tx2: sub.join(', ') };
    });
    // 이름이 긴 것부터 배치한다(회사 그룹의 이름이 가장 길다)
    orgLbs.slice().sort((a, b) => tw(b.nm, 600) - tw(a.nm, 600) || a.oi - b.oi).forEach(o => {
      const w = tw(o.nm, 600);
      const b = block(o.nd, o.oi, w, LH);
      if (!b) return;
      placed.push(b);
      o.box = b;
      labels.push({ kind: o.nd.kind === 'p' ? 'cat' : 'org', ni: o.oi, id: o.nd.key, tx: o.nm, box: b, strong: true });
    });
    d.cats.forEach(k => {
      const nd = pos.get('c' + k);
      const tx = `${App.label(k)} ${t('grNewsCntTpl', { n: fmt(nd.cnt) })}`, w = tw(tx, 600);
      const b = block(nd, nd.key, w, LH);
      if (!b) return;
      placed.push(b);
      labels.push({ kind: 'cat', id: nd.key, tx, box: b, strong: true });
    });
    const nameBox = placed.slice();
    for (let it = 0; it < 120; it++) {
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
        nameBox.forEach(b => {
          const need = a.r + 2, px = Math.min(Math.max(a.x, b[0]), b[2]), py = Math.min(Math.max(a.y, b[1]), b[3]);
          const dx = a.x - px, dy = a.y - py, dist = Math.hypot(dx, dy);
          if (dist >= need) return;
          if (dist > 0) { a.x += dx / dist * (need - dist); a.y += dy / dist * (need - dist); }
          else a.y = a.y < (b[1] + b[3]) / 2 ? b[1] - need : b[3] + need;
          moved = true;
        });
      });
      dots.forEach(a => { a.x = Math.min(Math.max(a.x, a.r + 1), W - a.r - 1); a.y = Math.min(Math.max(a.y, a.r + 1), H - a.r - 1); });
      if (!moved) break;
    }
    // 반복 계산으로도 이름이나 다른 노드와 겹치는 점은 가장 가까운 빈 위치로 옮긴다
    const dotFree = (a, x, y) => x > a.r + 1 && y > a.r + 1 && x < W - a.r - 1 && y < H - a.r - 1
      && fixed.every(b => Math.hypot(b.x - x, b.y - y) >= a.r + b.r + 2) && dots.every(b => b === a || Math.hypot(b.x - x, b.y - y) >= a.r + b.r + 1)
      && nameBox.every(b => Math.hypot(Math.max(b[0] - x, 0, x - b[2]), Math.max(b[1] - y, 0, y - b[3])) >= a.r + 1);
    dots.forEach(a => {
      if (dotFree(a, a.x, a.y)) return;
      for (let d = 3; d <= 120; d += 3) {
        for (let k = 0; k < 24; k++) {
          const x = a.x + d * Math.cos(k * Math.PI / 12), y = a.y + d * Math.sin(k * Math.PI / 12);
          if (dotFree(a, x, y)) { a.x = x; a.y = y; return; }
        }
      }
    });

    // 동향 분류 허브별 중력장 수렴 스파인 계산(beta = 0.68)
    const BETA_MK = 0.68;
    const gravMap = new Map();
    d.cats.forEach(k => {
      const q = pos.get('c' + k);
      const mem = dots.filter(nd => nd.cat === k);
      if (!mem.length) {
        gravMap.set(k, [q.x + q.nx * 36, q.y + q.ny * 36]);
        return;
      }
      let sx = 0, sy = 0, sDist = 0;
      mem.forEach(nd => {
        const [ux, uy, L] = norm2(nd.x - q.x, nd.y - q.y);
        sx += ux; sy += uy; sDist += L;
      });
      const [gx, gy, gl] = norm2(sx, sy);
      const distG = Math.max(26, (sDist / mem.length) * 0.44);
      gravMap.set(k, gl > 1e-3 ? [q.x + gx * distG, q.y + gy * distG] : [q.x + q.nx * distG, q.y + q.ny * distG]);
    });

    dots.forEach(nd => {
      nodes.push(nd);
      const o = pos.get('o' + nd.org);
      const q = pos.get('c' + nd.cat);
      const Gp = gravMap.get(nd.cat);

      // 회사(.gr-mk-o) -> 시장 동향(.gr-mk-n): 외곽 회사 링 내측 법선 S-커브
      const [uox, uoy] = norm2(nd.x - o.x, nd.y - o.y);
      const [d1x, d1y] = norm2((-o.nx) * 0.55 + uox * 0.45, (-o.ny) * 0.55 + uoy * 0.45);
      const [fx, fy] = norm2(q.x - o.x, q.y - o.y);
      const p0e = [o.x + d1x * o.r, o.y + d1y * o.r];
      const p3e = [nd.x - fx * nd.r, nd.y - fy * nd.r];
      const spE = Math.hypot(p3e[0] - p0e[0], p3e[1] - p0e[1]);
      const c1e = [p0e[0] + d1x * spE * 0.40, p0e[1] + d1y * spE * 0.40];
      const c2e = [p3e[0] - fx * spE * 0.36, p3e[1] - fy * spE * 0.36];
      edges.push({ s: nd.org, t: nd.ni, e: nd.e, p0: p0e, c1: c1e, c2: c2e, p3: p3e, pts: cubicPts(p0e, c1e, c2e, p3e, 14) });

      // 시장 동향(.gr-mk-n) -> 동향 분류(.gr-mk-c): 중력장 스파인 코드 번들 곡선(beta = 0.68)
      const p0c = [nd.x + fx * nd.r, nd.y + fy * nd.r];
      const c2Indiv = [q.x + (p0c[0] - q.x) * 0.42, q.y + (p0c[1] - q.y) * 0.42];
      const c2c = [c2Indiv[0] * (1 - BETA_MK) + Gp[0] * BETA_MK, c2Indiv[1] * (1 - BETA_MK) + Gp[1] * BETA_MK];
      const [inx, iny] = norm2(c2c[0] - q.x, c2c[1] - q.y);
      const p3c = [q.x + inx * q.r, q.y + iny * q.r];
      const spC = Math.hypot(p3c[0] - p0c[0], p3c[1] - p0c[1]);
      const c1Indiv = [p0c[0] + fx * spC * 0.34, p0c[1] + fy * spC * 0.34];
      const c1c = [c1Indiv[0] * 0.76 + Gp[0] * 0.24, c1Indiv[1] * 0.76 + Gp[1] * 0.24];
      cedges.push({ s: nd.ni, t: 'MKC:' + nd.cat, p0: p0c, c1: c1c, c2: c2c, p3: p3c, pts: cubicPts(p0c, c1c, c2c, p3c, 14) });
    });

    nodeBox = nodes.map(n => [n.kind === 'c' ? n.key : n.ni, cbox(n.x, n.y, n.r + 1)]);
    eb = edges.concat(cedges).map(e => [e, ptsBox(e.pts)]);
    orgLbs.forEach(o => {
      if (!o.box) return;
      const b = o.box, w = tw(o.tx2), mid = (b[0] + b[2]) / 2;
      const lefts = b[0] >= o.nd.x ? [b[0], b[2] - w, mid - w / 2] : b[2] <= o.nd.x ? [b[2] - w, b[0], mid - w / 2] : [mid - w / 2, b[0], b[2] - w];
      const at2 = y => bestCand(lefts.map(x => [x, y, x + w, y + LH]), x => free(x, null), eb, o.oi);
      let hit = at2(b[3]);
      // 이름이 노드 위에 있으면 이름을 한 행 올리고 그 아래에 둘째 행을 표시한다(이름을 늘 첫 행에 둔다)
      if (!hit && b[3] <= o.nd.y) {
        const up = [b[0], b[1] - LH, b[2], b[1]];
        if (free(up, null) && isOwn(up, o.nd)) {
          const old = b.slice();
          b.splice(0, 4, ...up);
          hit = at2(old[1]);
          if (!hit) b.splice(0, 4, ...old);
        }
      }
      if (!hit) return;
      placed.push(hit);
      labels.push({ kind: 'orgb', ni: o.oi, id: o.nd.key, tx: o.tx2, box: hit });
    });
    const withTitle = dots.length <= MK_TITLE_N;
    dots.forEach(nd => {
      const p = g.N[nd.ni].p, date = String(p['발표일자'] || ''), title = String(p['핵심요약'] || g.N[nd.ni].l).trim();
      const vars = (withTitle && title ? MK_TITLE_LEN.map(k => `${date} ${title.length > k ? title.slice(0, k).trim() + '…' : title}`) : []).concat([date]);
      for (let i = 0; i < vars.length; i++) {
        if (i && vars[i] === vars[i - 1]) continue;
        const tx = vars[i], w = tw(tx);
        const b = bestCand(labelCands(nd.x, nd.y, nd.r, w, LH, nd.nx, nd.ny), x => free(x, nd.ni), eb, nd.ni);
        if (!b || (i < vars.length - 1 && lineHits(b, eb, nd.ni))) continue;
        placed.push(b);
        labels.push({ kind: 'news', ni: nd.ni, tx, box: b });
        break;
      }
    });
    return { kind: 'mk', W, H, Hs: H, scroll: false, nodes, edges, cedges, labels, orgs: d0.orgs, pack: d0.pack, news: dots.map(x => x.ni), cats: d.cats, ctr: [cx, cy], rad: [rx, ry], catPos: new Map(d.cats.map(k => [k, [pos.get('c' + k).x, pos.get('c' + k).y]])), ms: performance.now() - t0 };
  }

  function mkNewsTip(g, ni) {
    const p = g.N[ni].p;
    const below = p['선별상태'] === 'below';
    const prob = p['판정확률'] != null && p['판정확률'] !== '' ? `${t('grNewsProbRow')} ${(+p['판정확률']).toFixed(2)}` : '';
    return [p['발표일자'], p['분류유형'] ? App.label(p['분류유형']) : '', p['매체명'], below ? `${App.label('below')}, ${prob}` : ''].filter(Boolean).join(' / ');
  }

  function mkSVG(g, c, lay) {
    const W = lay.W, H = lay.Hs, asc = textAsc();
    const [mcx, mcy] = lay.ctr || [W / 2, H / 2];
    const [mrx, mry] = lay.rad || [W / 3, H / 3];
    // 펼침 모션의 출발점: 동향 분류는 가운데, 시장 동향은 자기 분류 허브, 회사는 가운데 쪽으로 당긴 자리에서 제자리로 나온다
    const pullTo = (nd, tx, ty, k) => `--gr-bx:${f1((tx - nd.x) * k)}px;--gr-by:${f1((ty - nd.y) * k)}px`;
    const parts = [`<defs>${lbMask('gr-mk-lbm', W, H, lay.labels.map(lb => lb.box))}</defs>`, `<g class="gr-mk-fx" aria-hidden="true"><ellipse class="gr-mk-wave" cx="${f1(mcx)}" cy="${f1(mcy)}" rx="${f1(mrx)}" ry="${f1(mry)}" style="transform-origin:${f1(mcx)}px ${f1(mcy)}px"/></g>`, '<g class="gr-l-edges" mask="url(#gr-mk-lbm)">'];
    lay.cedges.forEach(e => parts.push(`<path class="gr-e gr-mc" data-gr-ekind="${esc(t('grMkCatEdge'))}" data-gr-s="${esc(g.N[e.s].id)}" data-gr-t="${esc(e.t)}" d="M${f1(e.p0[0])},${f1(e.p0[1])} C${f1(e.c1[0])},${f1(e.c1[1])} ${f1(e.c2[0])},${f1(e.c2[1])} ${f1(e.p3[0])},${f1(e.p3[1])}"/>`));
    lay.edges.forEach(e => parts.push(`<path class="gr-e gr-me" pathLength="1" data-gr-ekind="발표" data-gr-s="${esc(g.N[e.s].id)}" data-gr-t="${esc(g.N[e.t].id)}" data-gr-e="${e.e}" d="M${f1(e.p0[0])},${f1(e.p0[1])} C${f1(e.c1[0])},${f1(e.c1[1])} ${f1(e.c2[0])},${f1(e.c2[1])} ${f1(e.p3[0])},${f1(e.p3[1])}" data-tip-title="${esc(g.ekindLabels[EK['발표']])}"/>`));
    parts.push('</g><g class="gr-l-ghost" aria-hidden="true"></g><g class="gr-l-nodes">');
    lay.nodes.forEach(nd => {
      if (nd.kind === 'c') {
        const s2 = MK_RC * 0.7071;
        parts.push(`<g class="gr-v gr-mk-c" transform="translate(${f1(nd.x)} ${f1(nd.y)})" tabindex="-1" role="button" aria-label="${esc(App.label(nd.cat))}" data-gr-fk="mkc:${esc(nd.cat)}" data-gr-mkc="${esc(nd.cat)}" data-gr-id="${esc(nd.key)}" data-gr-kind="동향 분류" data-gr-r="${nd.r}" data-gr-count="${nd.cnt}" data-aim="circle" data-tip-title="${esc(t('grMkCatTipTpl', { cat: App.label(nd.cat), n: fmt(nd.cnt) }))}" data-tip-sub="${esc(t('grMkCatNode'))}"><g class="gr-v-in" style="${pullTo(nd, mcx, mcy, 0.62)}"><rect class="gr-v-c" x="${f1(-s2)}" y="${f1(-s2)}" width="${f1(2 * s2)}" height="${f1(2 * s2)}" transform="rotate(45)"/></g></g>`);
        return;
      }
      if (nd.kind === 'p') {
        const names = lay.pack.map(oi => orgLabel(g.N[oi].o)).join(', ');
        parts.push(`<g class="gr-v gr-mk-o gr-mk-p is-cmp" transform="translate(${f1(nd.x)} ${f1(nd.y)})" tabindex="-1" role="button" aria-label="${esc(MK_PACK_TX.name(nd.cnt))}" data-gr-fk="mkc:${esc(MK_PACK_KEY)}" data-gr-mkc="${esc(MK_PACK_KEY)}" data-gr-id="${esc(nd.key)}" data-gr-kind="회사 그룹" data-gr-r="${nd.r}" data-gr-count="${nd.cnt}" data-aim="circle" data-tip-title="${esc(MK_PACK_TX.name(nd.cnt))}" data-tip-sub="${esc(names)}"><g class="gr-v-in" style="${pullTo(nd, mcx, mcy, 0.24)}"><circle class="gr-v-c" r="${nd.r}"/><circle class="gr-mk-p-in" r="${f1(nd.r * 0.46)}"/></g></g>`);
        return;
      }
      const n = g.N[nd.ni];
      if (nd.kind === 'o') {
        const sub = [n.p['기관구분'] ? App.label(n.p['기관구분']) : '', n.p['업권'] ? App.label(n.p['업권']) : '', nd.cmp && n.o !== 'EPOST' ? t('grCmpPeer') : '', t('grNewsCntTpl', { n: fmt(nd.cnt) })].filter(Boolean).join(' / ');
        parts.push(`<g class="gr-v gr-mk-o${n.o === 'EPOST' ? ' is-ours' : ''}${nd.cmp ? ' is-cmp' : ''}" transform="translate(${f1(nd.x)} ${f1(nd.y)})" tabindex="-1" role="button" aria-label="${esc(orgLabel(n.o))}" data-gr-fk="v:${esc(n.id)}" data-gr-id="${esc(n.id)}" data-gr-idx="${nd.ni}" data-gr-kind="회사" data-gr-r="${nd.r}" data-gr-count="${nd.cnt}" data-gr-cmp="${nd.cmp ? 1 : 0}" data-aim="circle" data-tip-title="${esc(orgLabel(n.o))}" data-tip-sub="${esc(sub)}"><g class="gr-v-in" style="${pullTo(nd, mcx, mcy, 0.24)}"><circle class="gr-v-c" r="${nd.r}"/></g></g>`);
      } else {
        const p = n.p;
        const below = p['선별상태'] === 'below';
        const title = String(p['핵심요약'] || n.l);
        const hub = (lay.catPos && lay.catPos.get(nd.cat)) || [mcx, mcy];
        parts.push(`<g class="gr-v gr-mk-n${below ? ' is-below' : ''}" transform="translate(${f1(nd.x)} ${f1(nd.y)})" tabindex="-1" role="button" aria-label="${esc(title)}" data-gr-fk="v:${esc(n.id)}" data-gr-id="${esc(n.id)}" data-gr-idx="${nd.ni}" data-gr-kind="시장 동향" data-gr-r="${nd.r}" data-gr-org="${esc(g.N[nd.org].id)}" data-gr-cat="${esc(nd.cat)}" data-gr-state="${esc(p['선별상태'] || '')}" data-aim="circle" data-tip-title="${esc(title)}" data-tip-sub="${esc(mkNewsTip(g, nd.ni))}"><g class="gr-v-in" style="${pullTo(nd, hub[0], hub[1], 0.72)}"><circle class="gr-v-c" r="${nd.r}"/></g></g>`);
      }
    });
    parts.push('</g><g class="gr-l-labels">');
    lay.labels.forEach(lb => {
      const b = lb.box;
      const forId = lb.id || g.N[lb.ni].id;
      const mkcAttr = lb.kind === 'cat' ? ` data-gr-mkc="${esc(lb.id.slice(4))}"` : '';
      parts.push(`<text class="gr-tx gr-mlb${lb.strong ? ' gl-1' : ''}" data-gr-lb="${lb.kind}" data-gr-for="${esc(forId)}"${mkcAttr} data-gr-lbox="${b.map(f1).join(',')}" x="${f1(b[0])}" y="${f1(b[1] + 1 + asc)}">${esc(lb.tx)}</text>`);
    });
    parts.push('</g>');
    return `<svg class="gr-net-svg gr-alt-svg gr-mk-svg" id="gr-mk-svg" xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc(t('grPresetNews'))}" data-gr-w="${W}" data-gr-h="${H}" data-gr-ms="${f1(lay.ms)}">${parts.join('')}</svg>`;
  }

  // ---------- 종형 구성 & 시장 동향 렌더링 및 상호작용 ----------
  function altHudHTML() {
    const zp = Math.round((alt.cam.zoom || 1) * 100) + '%';
    const ic = d => `<svg width="11" height="11" viewBox="0 0 12 12" aria-hidden="true"><path d="${d}" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
    return `<div class="gr-nav-hud gr-alt-hud" id="gr-alt-hud" role="toolbar" aria-label="${esc(t('grNavHudAria'))}">
      <div class="gr-nh-zoom" role="group">
        <button type="button" class="gr-nh-b" data-gr-alt-zoom="-1" aria-label="${esc(t('grNavZoomOut'))}" title="${esc(t('grNavZoomOut'))}">${ic('M2.8 6h6.4')}</button>
        <button type="button" class="gr-nh-pct" data-gr-alt-zoom="reset" id="gr-alt-pct" title="${esc(t('grNavCenter'))}">${zp}</button>
        <button type="button" class="gr-nh-b" data-gr-alt-zoom="1" aria-label="${esc(t('grNavZoomIn'))}" title="${esc(t('grNavZoomIn'))}">${ic('M6 2.8v6.4M2.8 6h6.4')}</button>
      </div>
    </div>`;
  }

  function clampAltCam() {
    const c = alt.cam;
    const z = Math.max(1, Math.min(3.6, c.zoom || 1));
    c.zoom = z;
    const vw = c.baseW / z;
    const vh = c.baseH / z;
    c.vx = z <= 1.001 ? 0 : Math.max(0, Math.min(c.baseW - vw, c.vx));
    c.vy = z <= 1.001 ? 0 : Math.max(0, Math.min(c.baseH - vh, c.vy));
  }

  function syncAltCam(svg) {
    const targetSvg = svg || altSvg();
    if (!targetSvg || !alt.cam.baseW || !alt.cam.baseH) return;
    clampAltCam();
    const z = alt.cam.zoom;
    const vw = alt.cam.baseW / z;
    const vh = alt.cam.baseH / z;
    targetSvg.setAttribute('viewBox', `${f1(alt.cam.vx)} ${f1(alt.cam.vy)} ${f1(vw)} ${f1(vh)}`);
    targetSvg.classList.toggle('is-mob-lod', alt.cam.dispW > 0 && alt.cam.dispW < 680 && z < 1.35);
    targetSvg.style.touchAction = z > 1.01 ? 'none' : 'pan-y';
    const pctEl = lastCenterEl && lastCenterEl.querySelector('#gr-alt-pct');
    if (pctEl) pctEl.textContent = Math.round(z * 100) + '%';
  }

  function zoomAltAround(nextZoomRaw, mxFrac, myFrac, dSvgX = 0, dSvgY = 0) {
    const c = alt.cam;
    if (!c.baseW || !c.baseH) return;
    const z0 = c.zoom || 1;
    const z1 = Math.max(1, Math.min(3.6, nextZoomRaw));
    const vw0 = c.baseW / z0, vh0 = c.baseH / z0;
    const vw1 = c.baseW / z1, vh1 = c.baseH / z1;
    const anchorX = c.vx + mxFrac * vw0;
    const anchorY = c.vy + myFrac * vh0;
    c.zoom = z1;
    c.vx = anchorX - mxFrac * vw1 - dSvgX;
    c.vy = anchorY - myFrac * vh1 - dSvgY;
    syncAltCam();
  }

  function bindAltSvgEvents(svg) {
    if (!svg || svg.dataset.grAltBound) return;
    svg.dataset.grAltBound = '1';

    const pts = new Map();
    let pinch = null;
    let drag = null;
    let lastTap = null;

    svg.addEventListener('touchstart', e => {
      if (e.touches && e.touches.length >= 2) e.preventDefault();
    }, { passive: false });

    svg.addEventListener('touchmove', e => {
      if (e.touches && (e.touches.length >= 2 || alt.cam.zoom > 1.01)) e.preventDefault();
    }, { passive: false });

    const measure = () => {
      const it = pts.values();
      const a = it.next().value, b = it.next().value;
      if (!a || !b) return null;
      const r = svg.getBoundingClientRect();
      const w = Math.max(1, r.width), h = Math.max(1, r.height);
      return {
        dist: Math.max(12, Math.hypot(b.x - a.x, b.y - a.y)),
        fx: ((a.x + b.x) * 0.5 - r.left) / w,
        fy: ((a.y + b.y) * 0.5 - r.top) / h,
        w,
        h,
      };
    };

    svg.addEventListener('pointerdown', e => {
      if (e.pointerType !== 'touch' && e.button !== 0 && e.button !== 1) return;
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY, type: e.pointerType });
      if (pts.size >= 2) {
        drag = null;
        pinch = measure();
        alt.suppressClick = true;
        try { svg.setPointerCapture(e.pointerId); } catch (err) { /* */ }
        return;
      }
      if (alt.cam.zoom > 1.01 || e.button === 1) {
        drag = {
          id: e.pointerId,
          startX: e.clientX,
          startY: e.clientY,
          vx0: alt.cam.vx,
          vy0: alt.cam.vy,
          moved: false,
        };
        try { svg.setPointerCapture(e.pointerId); } catch (err) { /* */ }
      } else {
        drag = null;
      }
    });

    svg.addEventListener('pointermove', e => {
      if (pts.has(e.pointerId)) pts.set(e.pointerId, { x: e.clientX, y: e.clientY, type: e.pointerType });
      if (pts.size >= 2) {
        const cur = measure();
        if (cur && pinch) {
          const scale = cur.dist / pinch.dist;
          const vw = alt.cam.baseW / (alt.cam.zoom || 1);
          const vh = alt.cam.baseH / (alt.cam.zoom || 1);
          const dSvgX = (cur.fx - pinch.fx) * vw;
          const dSvgY = (cur.fy - pinch.fy) * vh;
          zoomAltAround((alt.cam.zoom || 1) * scale, cur.fx, cur.fy, dSvgX, dSvgY);
          pinch = cur;
        } else {
          pinch = cur;
        }
        return;
      }
      if (drag && drag.id === e.pointerId) {
        const dx = e.clientX - drag.startX;
        const dy = e.clientY - drag.startY;
        if (!drag.moved && Math.hypot(dx, dy) >= 5) drag.moved = true;
        if (drag.moved) {
          const r = svg.getBoundingClientRect();
          const vw = alt.cam.baseW / (alt.cam.zoom || 1);
          const vh = alt.cam.baseH / (alt.cam.zoom || 1);
          alt.cam.vx = drag.vx0 - (dx / Math.max(1, r.width)) * vw;
          alt.cam.vy = drag.vy0 - (dy / Math.max(1, r.height)) * vh;
          syncAltCam(svg);
        }
      }
    });

    const endPt = e => {
      const wasPinch = !!pinch || pts.size >= 2;
      pts.delete(e.pointerId);
      if (pts.size >= 2) {
        pinch = measure();
        return;
      }
      pinch = null;
      if (wasPinch) {
        if (pts.size === 1 && alt.cam.zoom > 1.01) {
          const [remId, remPt] = pts.entries().next().value;
          drag = { id: remId, startX: remPt.x, startY: remPt.y, vx0: alt.cam.vx, vy0: alt.cam.vy, moved: true };
        } else {
          drag = null;
        }
        alt.suppressClick = true;
        setTimeout(() => { if (pts.size === 0) alt.suppressClick = false; }, 140);
        return;
      }
      if (drag && drag.id === e.pointerId) {
        const moved = drag.moved;
        drag = null;
        if (moved) {
          alt.suppressClick = true;
          setTimeout(() => { alt.suppressClick = false; }, 90);
          return;
        }
      }
      if (e.pointerType === 'touch' && e.type === 'pointerup') {
        const nowT = performance.now();
        if (lastTap && (nowT - lastTap.t) < 290 && Math.hypot(e.clientX - lastTap.x, e.clientY - lastTap.y) < 26) {
          lastTap = null;
          alt.suppressClick = true;
          setTimeout(() => { alt.suppressClick = false; }, 120);
          const r = svg.getBoundingClientRect();
          const fx = (e.clientX - r.left) / Math.max(1, r.width);
          const fy = (e.clientY - r.top) / Math.max(1, r.height);
          if (alt.cam.zoom > 1.25) zoomAltAround(1, 0.5, 0.5);
          else zoomAltAround(1.9, fx, fy);
        } else {
          lastTap = { t: nowT, x: e.clientX, y: e.clientY };
        }
      }
    };
    svg.addEventListener('pointerup', endPt);
    svg.addEventListener('pointercancel', endPt);

    svg.addEventListener('wheel', e => {
      if (isPortraitGraph() && !e.ctrlKey && alt.cam.zoom <= 1.01) return;
      e.preventDefault();
      const r = svg.getBoundingClientRect();
      const fx = Math.max(0, Math.min(1, (e.clientX - r.left) / Math.max(1, r.width)));
      const fy = Math.max(0, Math.min(1, (e.clientY - r.top) / Math.max(1, r.height)));
      const factor = Math.exp(-e.deltaY * 0.00115);
      zoomAltAround((alt.cam.zoom || 1) * factor, fx, fy);
    }, { passive: false });
  }

  function renderAltView(g, c, animate) {
    const portrait = isPortraitGraph();
    const headKey = state.preset === 'variant' ? 'grMobVtListHead' : 'grMobMkListHead';
    const underBody = state.preset === 'variant' ? vtNarrowHTML(g) : mkNarrowHTML(g, c);
    const underHTML = portrait ? `<div class="gr-nl gr-nl-under" id="gr-nl-under"><div class="gr-nl-uhead">${esc(t(headKey))}</div>${underBody}</div>` : '';
    lastCenterEl.innerHTML = `<div class="gr-wrap" id="gr-stage-root">${trailNavHTML()}${mobDensityBarHTML(state.preset)}<div class="gr-net" id="gr-net"></div>${underHTML}</div>`;
    const host = lastCenterEl.querySelector('#gr-net');
    const [W, H] = netArea(host);
    if (W < 200 || H < 200) {
      if ((tensor.retry = (tensor.retry || 0) + 1) < 30) requestAnimationFrame(() => { if (App.state.tab === 'graph' && state.preset !== 'cover') rerenderGraph(false); });
      return;
    }
    tensor.retry = 0;
    tensor.lay = null;
    tensor.canvas = null;
    tensor.hover = null;
    const layW = W < 680 ? 780 : W;
    const layH = W < 680 ? 680 : H;
    const lay = state.preset === 'variant' ? vtLayout(g, state.varIdx, layW, layH) : mkLayout(g, c, layW, layH, W < 680);
    alt.lay = lay;
    host.classList.toggle('is-scroll', !!lay.scroll && W >= 680);
    host.style.height = H + 'px';
    const camKey = `${state.preset}|${state.varIdx ?? ''}`;
    if (alt.cam.key !== camKey || animate) {
      alt.cam = { zoom: 1, vx: 0, vy: 0, baseW: lay.W, baseH: lay.Hs || lay.H, dispW: W, dispH: H, key: camKey };
    } else {
      alt.cam.baseW = lay.W;
      alt.cam.baseH = lay.Hs || lay.H;
      alt.cam.dispW = W;
      alt.cam.dispH = H;
    }
    host.innerHTML = (state.preset === 'variant' ? vtSVG(g, c, lay) : mkSVG(g, c, lay)) + altHudHTML();
    syncLeftActive();
    const svg = host.querySelector('svg');
    if (W < 680) {
      svg.setAttribute('width', String(W));
      svg.setAttribute('height', String(H));
    }
    syncAltCam(svg);
    bindAltSvgEvents(svg);
    const motionMode = document.documentElement.dataset.motion || 'on';
    if (animate && motionMode !== 'off') {
      svg.classList.add('is-bloom');
      clearTimeout(alt.bloomT);
      alt.bloomT = setTimeout(() => {
        if (svg.isConnected) svg.classList.remove('is-bloom');
      }, 680);
    }
    applyAltState();
    const first = (state.selNode != null && svg.querySelector(`[data-gr-idx="${state.selNode}"]`)) || (state.selCat && svg.querySelector(`[data-gr-id="${CSS.escape(state.selCat)}"]`)) || svg.querySelector('.gr-vbox') || svg.querySelector('[data-gr-fk]');
    if (first) setRoving(svg, first);
    requestAnimationFrame(() => App.updateSelLink(false));
    syncLegend();
  }

  function altSvg() { return lastCenterEl && lastCenterEl.querySelector('#gr-vt-svg, #gr-mk-svg'); }
  function fkOf(el) { return el && el.dataset ? el.dataset.grFk || '' : ''; }
  function focusables(svg) { return Array.from(svg.querySelectorAll('[data-gr-fk]')); }

  function setRoving(svg, el) {
    if (!svg || !el) return;
    svg.querySelectorAll('[data-gr-fk][tabindex="0"]').forEach(x => { if (x !== el) x.setAttribute('tabindex', '-1'); });
    el.setAttribute('tabindex', '0');
  }

  function elCenter(svg, el) {
    const sr = svg.getBoundingClientRect(), r = el.getBoundingClientRect();
    return [r.left - sr.left + r.width / 2, r.top - sr.top + r.height / 2];
  }

  function svgArrow(svg, el, key) {
    const list = focusables(svg).filter(x => x.getClientRects().length && getComputedStyle(x).opacity !== '0');
    const [x0, y0] = elCenter(svg, el);
    const dir = { ArrowRight: 0, ArrowDown: 90, ArrowLeft: 180, ArrowUp: 270 }[key];
    let target = null, bd = Infinity;
    list.forEach(x => {
      if (x === el) return;
      const [x1, y1] = elCenter(svg, x);
      const d = Math.hypot(x1 - x0, y1 - y0);
      if (d < 0.5) return;
      const ang = Math.atan2(y1 - y0, x1 - x0) * 180 / Math.PI;
      const diff = Math.abs(((ang - dir) % 360 + 540) % 360 - 180);
      if (diff <= 48 && d < bd) { bd = d; target = x; }
    });
    if (!target) return;
    setRoving(svg, target);
    try { target.focus({ preventScroll: true }); } catch (e) { /* */ }
  }

  function restoreGraphNodeFocus(ni) {
    if (ni == null || !lastCenterEl) return;
    state.focusNode = ni;
    const svg = altSvg();
    const target = svg ? svg.querySelector(`[data-gr-idx="${ni}"]`) : lastCenterEl.querySelector(`.gr-nl-it[data-gr-idx="${ni}"]`);
    if (svg && target) setRoving(svg, target);
    if (target) { try { target.focus({ preventScroll: true }); } catch (e) { /* */ } }
  }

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
    const packHas = selId && state.preset === 'news' && alt.lay && (alt.lay.pack || []).includes(state.selNode);
    if (packHas) {
      dim = true;
      svg.querySelectorAll(`[data-gr-id="${CSS.escape('MKC:' + MK_PACK_KEY)}"], [data-gr-for="${CSS.escape('MKC:' + MK_PACK_KEY)}"]`).forEach(x => x.classList.add('is-keep'));
    }
    const el = selId ? svg.querySelector(`[data-gr-id="${CSS.escape(selId)}"]`) : null;
    if (el) {
      el.classList.add('is-sel', 'is-keep');
      if (!el.classList.contains('gr-vbox')) {
        dim = true;
        const keep = new Set([selId]);
        svg.querySelectorAll('.gr-e').forEach(e => { if (e.dataset.grS === selId || e.dataset.grT === selId) { e.classList.add('is-keep'); keep.add(e.dataset.grS); keep.add(e.dataset.grT); } });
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

  function altActivate(el, tapClientY) {
    const g = ensureGraph();
    const selOpts = { animate: true, focus: false, tapClientY };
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
      pushUndo();
      state.selCat = catId;
      state.selNode = null;
      state.selEdge = null;
      App.select('mkc:' + cat, selOpts);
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
      pushUndo();
      state.selNode = ni;
      state.selCat = null;
      state.selEdge = null;
      App.select(key, selOpts);
      applyAltState();
    } else if (el.dataset.grE != null) {
      const ek = 'e:' + el.dataset.grE;
      const key = 'edge:' + ek;
      if (state.selEdge === ek && App.state.sel.graph === key) {
        App.unselect({ restoreFocus: false });
        return;
      }
      pushUndo();
      state.selEdge = ek;
      state.selNode = null;
      state.selCat = null;
      App.select(key, selOpts);
      applyAltState();
    }
  }

  function altClick(e) {
    if (alt.suppressClick) {
      alt.suppressClick = false;
      return;
    }
    let el = e.target.closest && e.target.closest('[data-gr-idx], [data-gr-mkc], [data-gr-more], .gr-e[data-gr-e]');
    if (el && el.tagName && el.tagName.toLowerCase() === 'text' && el.dataset.grMkc != null) {
      const svg = altSvg();
      const node = svg && svg.querySelector(`.gr-mk-c[data-gr-mkc="${CSS.escape(el.dataset.grMkc)}"]`);
      if (node) el = node;
    }
    altActivate(el || null, e.clientY);
  }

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
    rerenderGraph(true);
    if (App.state.sel.graph != null) App.unselect({ push: false, restoreFocus: false, animate: false });
    if (target != null) App.select('n:' + g.N[target].id, { animate: true, focus: false });
    else App.unselect({ push: false, restoreFocus: false });
    const svg = altSvg();
    const el = svg && target != null && svg.querySelector(`[data-gr-idx="${target}"]`);
    if (el) { setRoving(svg, el); try { el.focus({ preventScroll: true }); } catch (e) { /* */ } }
  }

  function vtVariantGroups(g) {
    const byOrg = new Map();
    g.N.forEach(n => {
      if (n.k !== NK['종형'] || !n.o) return;
      if (n.p && n.p['비교역할'] === '직전개정시연' && n.i !== state.varIdx) return;
      if (!byOrg.has(n.o)) byOrg.set(n.o, []);
      byOrg.get(n.o).push(n.i);
    });
    const prefOrgs = ['EPOST'].concat(App.activeOrgs ? App.activeOrgs() : [], App.ORG_ORDER || []);
    const seen = new Set();
    const orgList = [];
    const pushOrg = code => {
      if (!code || seen.has(code) || !byOrg.has(code)) return;
      seen.add(code);
      const sec = code === 'EPOST' ? 'ours' : (App.orgSector && App.orgSector(code) === 'nonlife' ? 'nonlife' : 'life');
      orgList.push({ code, org: orgOf(code), sec, vars: byOrg.get(code) });
    };
    prefOrgs.forEach(pushOrg);
    Array.from(byOrg.keys()).forEach(pushOrg);
    return orgList;
  }

  function switchVariantTarget(nextVi) {
    const g = ensureGraph();
    if (nextVi == null || !g.N[nextVi] || nextVi === state.varIdx) return;
    pushUndo();
    initPresetState('variant', App.ctx(), true, nextVi);
    if (lastLeftEl) renderLeftZone(lastLeftEl);
    rerenderGraph(true);
    if (App.state.sel.graph) {
      App.select('n:' + g.N[nextVi].id, { animate: true, push: false, focus: false });
    }
  }

  function vtPickerHTML(g) {
    const orgList = vtVariantGroups(g);
    if (!orgList.length) return '';
    const curVi = state.varIdx != null && g.N[state.varIdx] ? state.varIdx : orgList[0].vars[0];
    const curOrgCode = g.N[curVi] ? g.N[curVi].o : orgList[0].code;
    const curGrp = orgList.find(x => x.code === curOrgCode) || orgList[0];
    const curVars = curGrp.vars;
    const vPos = Math.max(0, curVars.indexOf(curVi));
    const prevVi = curVars.length > 1 ? curVars[(vPos - 1 + curVars.length) % curVars.length] : null;
    const nextVi = curVars.length > 1 ? curVars[(vPos + 1) % curVars.length] : null;

    let orgCtrl = '';
    if (orgList.length <= 6) {
      orgCtrl = `<div class="gr-vt-orgs" role="group" aria-label="${esc(t('grVtOrgAria'))}">
        ${orgList.map(og => {
          const on = og.code === curGrp.code;
          return `<button type="button" class="gr-vt-org-btn${on ? ' is-on' : ''}${og.sec === 'ours' ? ' is-ours' : ''}" data-gr-vt-org="${esc(og.code)}" aria-pressed="${on}">
            <span class="nm">${esc(og.org)}</span><span class="cnt">${fmt(og.vars.length)}</span>
          </button>`;
        }).join('')}
      </div>`;
    } else {
      const renderOpts = arr => arr.map(og => `<option value="${esc(og.code)}"${og.code === curGrp.code ? ' selected' : ''}>${esc(t('grVtOrgVarCntTpl', { org: og.org, n: fmt(og.vars.length) }))}</option>`).join('');
      const ours = orgList.filter(x => x.sec === 'ours');
      const life = orgList.filter(x => x.sec === 'life');
      const nonlife = orgList.filter(x => x.sec === 'nonlife');
      orgCtrl = `<select class="gr-vt-sel" data-gr-vt-sel="org" aria-label="${esc(t('grVtOrgAria'))}">
        ${ours.length ? renderOpts(ours) : ''}
        ${life.length ? `<optgroup label="${esc(t('peerLifeGroup'))}">${renderOpts(life)}</optgroup>` : ''}
        ${nonlife.length ? `<optgroup label="${esc(t('peerNonLifeGroup'))}">${renderOpts(nonlife)}</optgroup>` : ''}
      </select>`;
    }

    const varCtrl = `<div class="gr-vt-vrow">
      <button type="button" class="gr-vt-step" data-gr-vt-step="${prevVi != null ? prevVi : ''}"${prevVi == null ? ' disabled' : ''} aria-label="${esc(t('grVtPrevVar'))}" title="${esc(t('grVtPrevVar'))}">&#9664;</button>
      <select class="gr-vt-sel" data-gr-vt-sel="var" aria-label="${esc(t('grVtVarAria'))}">
        ${curVars.map(vIdx => `<option value="${vIdx}"${vIdx === curVi ? ' selected' : ''}>${esc(fullVarName(g, vIdx))}</option>`).join('')}
      </select>
      <button type="button" class="gr-vt-step" data-gr-vt-step="${nextVi != null ? nextVi : ''}"${nextVi == null ? ' disabled' : ''} aria-label="${esc(t('grVtNextVar'))}" title="${esc(t('grVtNextVar'))}">&#9654;</button>
    </div>`;

    return `<div class="gr-vt-picker">
      <span class="gr-sec-k">${esc(t('grVtOrgHead'))}</span>
      ${orgCtrl}
      ${varCtrl}
    </div>`;
  }

  function vtLeftFiltersHTML(g) {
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

  function vtLeftHTML(g) {
    return `${vtPickerHTML(g)}${vtLeftFiltersHTML(g)}`;
  }

  function mkLeftHTML(g, c) {
    const fl = [['week', t('grNfWeek')], ['allweek', t('grNfAllWeek')], ['all', t('grNfAll')]];
    return `<div><span class="gr-sec-k">${esc(t('grVtFilterHead'))}</span><div class="gr-flts">${fl.map(([k, nm]) => `<button type="button" class="gr-flt${state.nf === k ? ' is-on' : ''}" data-gr-nf="${k}" aria-pressed="${state.nf === k}"><span>${esc(nm)}</span><span class="num">${fmt(mkNewsSet(g, k).length)}</span></button>`).join('')}</div></div>
      <p class="gr-mk-note">${esc(t('grMkCmpNote'))}</p>
      ${legendBlockHTML(legendBodyHTML(g, c))}`;
  }

  function altLegendHTML(g, drawn) {
    const row = (sw, label) => `<span class="gr-lg-it">${swatchSVG(sw)}<span>${esc(label)}</span></span>`;
    const on = k => !drawn || drawn[k];
    const sec = (cls2, head, items) => (items.some(Boolean) ? `<div class="gr-lg-sec${cls2}"><span class="gr-lg-h">${esc(head)}</span>${items.filter(Boolean).join('')}</div>` : '');
    if (state.preset === 'news') {
      const ours = !drawn || !!(alt.lay && alt.lay.kind === 'mk' && alt.lay.nodes.some(n => n.kind === 'o' && g.N[n.ni].o === 'EPOST'));
      return sec('', t('grLgNodeHead'), [
        ours && row('<g class="gr-mk-o is-ours is-cmp" transform="translate(11 9)"><circle class="gr-v-c" r="6.5"/></g>', t('grLgOursOrg')),
        on('cmp') && row('<g class="gr-mk-o is-cmp" transform="translate(11 9)"><circle class="gr-v-c" r="6.5"/></g>', t('grLgCmpOrg')),
        on('other') && row('<g class="gr-mk-o" transform="translate(11 9)"><circle class="gr-v-c" r="6.5"/></g>', t('grLgOtherOrg')),
        on('pack') && row('<g class="gr-mk-o gr-mk-p is-cmp" transform="translate(11 9)"><circle class="gr-v-c" r="6.5"/><circle class="gr-mk-p-in" r="2.4"/></g>', MK_PACK_KEY),
        on('cat') && row('<g class="gr-mk-c" transform="translate(11 9)"><rect class="gr-v-c" x="-5" y="-5" width="10" height="10" transform="rotate(45)"/></g>', t('grMkCatNode')),
        on('passed') && row('<g class="gr-mk-n" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', g.kindLabels[NK['시장 동향']]),
        on('below') && row('<g class="gr-mk-n is-below" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', App.label('below')),
      ]) + sec('', t('grLgEdgeHead'), [
        on('pub') && row('<path class="gr-e gr-me" d="M2,13 C8,13 14,5 20,5"/>', g.ekindLabels[EK['발표']]),
        on('catEdge') && row('<path class="gr-e gr-mc" d="M2,13 C8,13 14,5 20,5"/>', t('grMkCatEdge')),
      ]);
    }
    const doms = domOrder(g);
    const activeVtDoms = (alt.lay && alt.lay.kind === 'vt')
      ? new Set(alt.lay.stds.map(si => domOf(g, si)))
      : null;
    const domItems = doms.map((d, i) => [d, i]).filter(([d]) => !activeVtDoms || activeVtDoms.has(d));
    return sec(' is-2col', t('grLgNodeHead'), [
      on('rider') && row('<g class="gr-v gr-v-r" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', g.kindLabels[NK['특약']]),
      on('ben') && row('<g class="gr-v gr-v-b" transform="translate(11 9)"><circle class="gr-v-c" r="4.5"/></g>', g.kindLabels[NK['급부']]),
    ]) + sec(' is-2col', t('grPropDomain'), domItems.map(([d, i]) => {
      const slot = Math.min(13, i);
      return row(`<circle class="gr-v-c" cx="11" cy="9" r="6" style="fill:var(--gr-dom-${slot})"/>${domSwatchInnerSVG(i, 6, 11, 9)}`, d);
    }))
      + sec(' is-2col', t('grLgMark'), [
        on('mwait') && row('<g class="gr-v gr-v-b is-mwait" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', App.label('대기')),
        on('wait') && row('<g class="gr-v gr-v-b is-wait" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', t('grMkWait')),
        on('newrev') && row('<g class="gr-v gr-v-r" transform="translate(11 9)"><circle class="gr-v-c" r="5"/><circle class="gr-v-newrev" r="8"/></g>', t('grRevNew')),
        on('link') && row('<g class="gr-v gr-v-r" transform="translate(9 10)"><circle class="gr-v-c" r="5"/><rect class="gr-v-link" x="4" y="-8" width="5" height="5"/></g>', App.label('가입금액연동')),
        on('more') && row('<g class="gr-vmore"><rect x="1" y="2" width="20" height="14"/></g>', t('grLgMore')),
      ]) + sec(' is-2col', t('grLgEdgeHead'), [
        on('inc') && row('<path class="gr-e gr-ve gr-ve-inc" d="M2,13 C8,13 14,5 20,5"/>', g.ekindLabels[EK['포함']]),
        on('map') && row('<path class="gr-e gr-ve gr-ve-map" d="M2,13 C8,13 14,5 20,5"/>', g.ekindLabels[EK['매핑']]),
        on('relInc') && row('<path class="gr-e gr-e-rel gr-ve-rel gr-e-rel-inc" d="M2,13 Q11,3 20,13"/>', t('grLgRelInc')),
        on('relUni') && row('<path class="gr-e gr-e-rel gr-ve-rel gr-e-rel-uni" d="M2,13 Q11,3 20,13"/>', t('grLgRelUni')),
        on('cons') && row('<path class="gr-e gr-ve gr-ve-cons" d="M2,13 Q11,4 20,13"/>', g.ekindLabels[EK['결합제약']]),
      ]);
  }

  function vtNarrowHTML(g) {
    const vi = state.varIdx;
    if (vi == null) return '';
    const held = g.heldBy.get(vi);
    const doms = domOrder(g);
    const stds = held ? Array.from(held.keys()).sort((a, b) => a - b) : [];
    const secs = doms.map((d, i) => [d, i, stds.filter(si => domIdxOf(g, domOf(g, si)) === i)]).filter(x => x[2].length);
    const head = `<div class="gr-nl-hd"><span class="gl-1">${esc(fullVarName(g, vi))}</span><span>${esc(orgLabel(g.N[vi].o))}</span></div>`;
    return `<section class="gr-nl-card">${head}${nlDomBarHTML(g, stds)}</section>` + secs.map(([d, i, list]) => `<section class="gr-nl-card"><div class="gr-nl-hd"><span class="gl-1">${esc(d)}</span><span>${esc(t('grGrpCntTpl', { n: fmt(list.length) }))}</span></div>
      <div class="gr-nl-chips">${list.map(si => nlChipHTML(g, si, [], i, state.selNode === si)
        + (state.selNode === si ? `<div class="gr-nl-exp"><button type="button" class="gr-nl-more" data-gr-detail="n:${esc(g.N[si].id)}">${esc(t('grNlDetail'))}</button><ul class="gr-nl-rs">${nlChainHTML(g, vi, si)}</ul></div>` : '')).join('')}</div></section>`).join('');
  }

  function mkNarrowHTML(g, c) {
    const d = mkData(g, c);
    const packHTML = d.pack.length ? `<div class="gr-nl-step"><div class="gr-nl-hd"><span>${esc(MK_PACK_TX.name(d.pack.length))}</span></div><p class="note">${esc(d.pack.map(oi => orgLabel(g.N[oi].o)).join(', '))}</p></div>` : '';
    return d.orgs.map(oi => { const list = d.byOrg.get(oi) || []; return `<div class="gr-nl-step"><div class="gr-nl-hd"><span>${esc(orgLabel(g.N[oi].o))}</span><span>${esc(t('grNewsCntTpl', { n: fmt(list.length) }))}</span></div>
      <div class="gr-nl-items">${list.map(([ni]) => { const p = g.N[ni].p; return `<button type="button" class="gr-nl-it${state.selNode === ni ? ' is-sel' : ''}" data-gr-node="${esc(g.N[ni].id)}" data-gr-idx="${ni}">${esc([p['발표일자'], p['분류유형'] ? App.label(p['분류유형']) : ''].filter(Boolean).join(', '))} ${esc(String(p['핵심요약'] || g.N[ni].l))}</button>`; }).join('')}</div></div>`; }).join('') + packHTML;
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

  // ---------- 위임 이벤트 ----------
  document.addEventListener('input', e => {
    if (App.state.tab !== 'graph') return;
    if (e.target && e.target.id === 'gr-search') {
      updateSearchSugg(e.target.value);
    }
  });

  document.addEventListener('click', e => {
    if (App.state.tab !== 'graph') return;
    const c = App.ctx();

    const fullBtn = e.target.closest && e.target.closest('button[data-gr-full]');
    if (fullBtn) {
      e.stopPropagation();
      toggleFull(true);
      return;
    }
    const fullLeftBtn = e.target.closest && e.target.closest('[data-gr-full-left]');
    if (fullLeftBtn) {
      e.stopPropagation();
      toggleFullLeft();
      return;
    }
    const fullRightCloseBtn = e.target.closest && e.target.closest('[data-gr-full-right-close]');
    if (fullRightCloseBtn) {
      e.stopPropagation();
      closeFullRight();
      return;
    }

    // 3D 성좌 배치, 시점 및 광섬유 번들 토글 바
    const layBtn = e.target.closest && e.target.closest('[data-gr-lay]');
    if (layBtn) {
      e.stopPropagation();
      setLayoutPref(layBtn.dataset.grLay);
      return;
    }
    const camBtn = e.target.closest && e.target.closest('[data-gr-cam]');
    if (camBtn) {
      e.stopPropagation();
      setCamPreset(camBtn.dataset.grCam);
      return;
    }
    const bmBtn = e.target.closest && e.target.closest('[data-gr-bundle-mode]');
    if (bmBtn) {
      e.stopPropagation();
      setBundleMode(bmBtn.dataset.grBundleMode);
      return;
    }
    const dmBtn = e.target.closest && e.target.closest('[data-gr-drag-mode]');
    if (dmBtn) {
      e.stopPropagation();
      setDragMode(dmBtn.dataset.grDragMode);
      return;
    }
    const fzBtn = e.target.closest && e.target.closest('[data-gr-focus-zone]');
    if (fzBtn) {
      e.stopPropagation();
      setFocusZone(fzBtn.dataset.grFocusZone);
      return;
    }
    const orbBtn = e.target.closest && e.target.closest('[data-gr-orbit]');
    if (orbBtn) {
      e.stopPropagation();
      const act = orbBtn.dataset.grOrbit;
      if (act === 'left') stepOrbit(-0.24, 0);
      else if (act === 'right') stepOrbit(0.24, 0);
      else if (act === 'up') stepOrbit(0, -0.14);
      else if (act === 'down') stepOrbit(0, 0.14);
      else if (act === 'spin') toggleAutoSpin();
      return;
    }
    const zmBtn = e.target.closest && e.target.closest('[data-gr-zoom-step]');
    if (zmBtn) {
      e.stopPropagation();
      const dir = +zmBtn.dataset.grZoomStep;
      const factor = dir > 0 ? 1.22 : (1 / 1.22);
      zoomAroundPoint((cam.targetZoom || 1) * factor, (tensor.W || 800) * 0.5, (tensor.H || 600) * 0.5);
      return;
    }
    const altZmBtn = e.target.closest && e.target.closest('[data-gr-alt-zoom]');
    if (altZmBtn) {
      e.stopPropagation();
      const actZ = altZmBtn.dataset.grAltZoom;
      if (actZ === 'reset') {
        alt.cam.zoom = 1;
        alt.cam.vx = 0;
        alt.cam.vy = 0;
        syncAltCam();
      } else {
        const dir = +actZ;
        const factor = dir > 0 ? 1.25 : (1 / 1.25);
        zoomAltAround((alt.cam.zoom || 1) * factor, 0.5, 0.5);
      }
      return;
    }
    const mobGapBtn = e.target.closest && e.target.closest('[data-gr-mob-gap]');
    if (mobGapBtn) {
      e.stopPropagation();
      state.mobGapOnly = mobGapBtn.dataset.grMobGap === '1';
      syncMobDensityBar();
      if (state.preset === 'cover' && tensor.lay) {
        drawTensorFrame(performance.now());
      }
      return;
    }
    const mobExpBtn = e.target.closest && e.target.closest('[data-gr-mob-exp]');
    if (mobExpBtn) {
      e.stopPropagation();
      state.mobExpand = !state.mobExpand;
      rerenderGraph(false);
      if (App.ev && App.ev.sync) App.ev.sync();
      return;
    }
    const vtOrgBtn = e.target.closest && e.target.closest('[data-gr-vt-org]');
    if (vtOrgBtn) {
      e.stopPropagation();
      const g = ensureGraph();
      const code = vtOrgBtn.dataset.grVtOrg;
      const grp = vtVariantGroups(g).find(x => x.code === code);
      if (grp && grp.vars.length) {
        const nextVi = code === 'EPOST' ? (g.byId.get(c.baseId) ?? grp.vars[0]) : grp.vars[0];
        switchVariantTarget(nextVi);
      }
      return;
    }
    const vtStepBtn = e.target.closest && e.target.closest('[data-gr-vt-step]');
    if (vtStepBtn) {
      e.stopPropagation();
      if (vtStepBtn.dataset.grVtStep !== '') switchVariantTarget(+vtStepBtn.dataset.grVtStep);
      return;
    }

    const altS = e.target.closest && e.target.closest('#gr-vt-svg, #gr-mk-svg');
    if (altS) {
      e.stopPropagation();
      altClick(e);
      return;
    }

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

    // 상세 패널 내 L3 원문 특약/급부 드릴다운 버튼
    const l3p = e.target.closest && e.target.closest('[data-gr-l3-pick]');
    if (l3p) {
      e.stopPropagation();
      const ni = +l3p.dataset.grL3Pick;
      const g = ensureGraph();
      if (g.N[ni]) {
        const keepStd = state.selStd;
        pushUndo();
        state.selNode = ni;
        state.selEdge = null;
        state.selStd = keepStd;
        syncCoverTrail();
        refreshTrail();
        scheduleTensorTick(true);
        App.select('n:' + g.N[ni].id, { animate: true, focus: false });
      }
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

    const flt = e.target.closest && e.target.closest('[data-gr-filter]');
    if (flt) {
      e.stopPropagation();
      if (flt.getAttribute('aria-disabled') === 'true') return;
      pushUndo();
      state.filter = state.filter === flt.dataset.grFilter ? null : flt.dataset.grFilter;
      syncLeftActive();
      syncFilterDefaultPanel();
      if (state.preset === 'cover' && tensor.lay) {
        drawTensorFrame(performance.now());
      }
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
        state.filter = null;
        state.expSlot = null;
        if (state.preset === 'variant') state.vf = { renew: null, main: false, dom: null, rev: false };
        if (state.preset === 'cover') {
          cam.mode = 'iso';
          cam.targetYaw = CAM_PRESETS.iso.yaw;
          cam.targetPitch = CAM_PRESETS.iso.pitch;
          cam.targetZoom = 1;
          cam.targetPanX = 0;
          cam.targetPanY = 0;
          cam.bundleMode = 'bundle';
          cam.targetBeta = 0.82;
          if ((document.documentElement.dataset.motion || 'on') === 'off') {
            cam.yaw = cam.targetYaw; cam.pitch = cam.targetPitch;
            cam.zoom = 1; cam.panX = 0; cam.panY = 0; cam.beta = 0.82;
          }
        }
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
      const prevPreset = state.preset;
      restoreStateSnap(item.snap);
      trail = trail.slice(0, idx + 1);
      if (lastLeftEl && prevPreset !== state.preset) renderLeftZone(lastLeftEl);
      else syncLeftActive();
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

    const dt = e.target.closest && e.target.closest('[data-gr-detail]');
    if (dt) {
      e.stopPropagation();
      const inUnder = !!dt.closest('#gr-nl-under');
      App.select(dt.dataset.grDetail, { animate: true, focus: false, fromUnderList: inUnder });
      if (inUnder) App.reveal(dt);
      return;
    }

    const nd = e.target.closest && e.target.closest('[data-gr-node]');
    if (nd) {
      e.stopPropagation();
      const ni = +nd.dataset.grIdx;
      const inUnder = !!nd.closest('#gr-nl-under');
      if (nd.classList.contains('gr-nl-chip')) {
        if (state.preset === 'cover') {
          if (state.selStd === ni) { state.selStd = null; rerenderGraph(false); } else netSelectStd(ni, { rerender: true, noPanel: true, fromUnderList: inUnder });
        } else {
          state.selNode = state.selNode === ni ? null : ni;
          state.selEdge = null;
          rerenderGraph(false);
        }
        const again = lastCenterEl && lastCenterEl.querySelector(`.gr-nl-chip[data-gr-idx="${ni}"]`);
        if (again) again.focus({ preventScroll: true });
        return;
      }
      if (state.preset === 'cover') { netSelectStd(ni, { rerender: true, fromUnderList: inUnder }); return; }
      state.selNode = ni;
      state.selEdge = null;
      App.select('n:' + ensureGraph().N[ni].id, { animate: true, focus: false, fromUnderList: inUnder });
      rerenderGraph(false);
      if (inUnder) {
        const againIt = lastCenterEl && lastCenterEl.querySelector(`.gr-nl-it[data-gr-idx="${ni}"]`);
        if (againIt) App.reveal(againIt);
      }
      restoreGraphNodeFocus(ni);
    }
  });

  document.addEventListener('change', e => {
    if (App.state.tab !== 'graph') return;
    const sel = e.target.closest && e.target.closest('[data-gr-vt-sel]');
    if (!sel) return;
    const g = ensureGraph();
    const c = App.ctx();
    if (sel.dataset.grVtSel === 'org') {
      const code = sel.value;
      const grp = vtVariantGroups(g).find(x => x.code === code);
      if (grp && grp.vars.length) {
        const nextVi = code === 'EPOST' ? (g.byId.get(c.baseId) ?? grp.vars[0]) : grp.vars[0];
        switchVariantTarget(nextVi);
      }
    } else if (sel.dataset.grVtSel === 'var') {
      switchVariantTarget(+sel.value);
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

    const avEl = e.target.closest && e.target.closest('#gr-vt-svg [data-gr-fk], #gr-mk-svg [data-gr-fk]');
    if (avEl && !e.ctrlKey && !e.metaKey && !e.altKey) {
      if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.key)) { e.preventDefault(); svgArrow(avEl.closest('svg'), avEl, e.key); return; }
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); altActivate(avEl); return; }
    }

    const typing = e.target.closest && e.target.closest('input,select,textarea,[contenteditable="true"]');
    if (typing) return;
    if (e.code === 'KeyF' && !e.isComposing && !e.ctrlKey && !e.metaKey && !e.altKey && !isPortraitGraph()) {
      e.preventDefault();
      toggleFull(true);
      return;
    }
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
      : prev.selNode != null && g.N[prev.selNode] ? ('n:' + g.N[prev.selNode].id)
      : prev.selStd != null && g.N[prev.selStd] ? ('n:' + g.N[prev.selStd].id)
      : prev.selGroup ? ('grp:' + prev.selGroup)
      : null;
    if (matchKey === restoredKey) {
      undoStack.pop();
      syncLeftActive();
    }
  }

  App.on('select', (tabId, key) => {
    if (tabId !== 'graph') return;
    if (key == null) {
      if (fullOn && fullRightOpen) {
        fullRightOpen = false;
        syncFullPanels();
      }
      syncUndoOnNavBack(null);
      if (state.preset === 'cover' && (state.selNode != null || state.selEdge != null || state.selStd != null || state.selGroup)) {
        clearSel();
        dropSelTrail();
        rebuildTensor(false);
        refreshTrail();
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
      rebuildTensor(false);
      syncCoverTrail();
      refreshTrail();
    } else {
      applyAltState();
    }
    if (fullOn) {
      fullRightOpen = true;
      syncFullPanels();
    }
  });

  App.on('change', () => {
    if (App.state.tab !== 'graph') {
      cancelTensorRaf();
      return;
    }
    tensor.themeCache = null;
    if (state.preset === 'cover' && tensor.canvas && tensor.lay) {
      drawTensorFrame(performance.now());
    }
  });

  let lastPortraitFlag = null;
  App.on('resize', () => {
    if (App.state.tab !== 'graph' || !lastCenterEl) return;
    const pFlag = isPortraitGraph();
    if (pFlag && fullOn) {
      exitFull({ skipRender: true });
    }
    if (lastPortraitFlag !== pFlag) {
      lastPortraitFlag = pFlag;
      if (lastLeftEl) renderLeftZone(lastLeftEl);
      refreshTrail();
      syncCamBar();
    }
    if (state.preset !== 'cover') { rerenderGraph(false); return; }
    clearTimeout(tensor.resizeT);
    tensor.resizeT = setTimeout(() => { if (App.state.tab === 'graph') rerenderGraph(false); }, 120);
  });

  ui.registerLegend('graph', 'grLegendTitle', () => `<div class="gr-legend is-pop">${state.preset === 'cover' ? legendItemsHTML(ensureGraph(), false, false) : altLegendHTML(ensureGraph())}</div>`);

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

  function beforeStepUp() {
    if (fullOn) {
      exitFull({ restoreFocus: true });
      return true;
    }
    if (lastFsExitAt && (performance.now() - lastFsExitAt) < 280) {
      lastFsExitAt = 0;
      return true;
    }
    return false;
  }

  function beforeTabChange(nextTab) {
    if (nextTab !== 'graph' && fullOn) exitFull({ skipRender: true });
  }

  function beforeOpenModal() {
    if (fullOn) exitFull({ skipRender: false });
  }

  function beforePrint() {
    if (fullOn) exitFull({ skipRender: false, syncNow: true });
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
    beforeStepUp,
    beforeTabChange,
    beforeOpenModal,
    beforePrint,
    noSelLink: true,
  });
})();
