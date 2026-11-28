/* 탭 6 관계 그래프(tab6.js):
   - proto_src/graph/graph.json(#graph-data)을 유휴 시간이나 처음 진입할 때 읽고, 수치는 summary, 엣지 속성, 집합 크기에서만 읽는다.
   - 보기 방식 셋: 담보별 연결(3D 뉴럴 텐서 슬래브 및 광섬유 번들), 종형 구성(방사형 계층 곡선 번들), 시장 동향(오비탈 아크 및 중력장 스파인 곡선 번들).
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
    filter: null,        // 'f:<비교결과>' | 'cls:<보유구분>' | 'dom:<보장대분류>'
    query: '',
  };

  let undoStack = [];
  let trail = [];

  // 3D 카메라 및 광섬유 번들 상태
  const CAM_PRESETS = {
    iso: { yaw: -0.58, pitch: 0.24 },
    front: { yaw: 0, pitch: 0 },
    side: { yaw: -1.24, pitch: 0.12 },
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
    bundleMode: 'bundle', // 'bundle' | 'curve'
    beta: 0.80,
    targetBeta: 0.80,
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

  // ---------- 담보별 연결 자료 계층 ----------
  const DOM_ORDER = ['암보장', '뇌혈관보장', '뇌심장보장', '심장보장', '공통보장'];
  const BTYPE_KEYS = ['grColDiag', 'grColSurg', 'grColHosp', 'grColTreat', 'grColEtc'];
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

  function btypeColOf(g, si) {
    const raw = String((g.N[si] && g.N[si].p && g.N[si].p['급부유형']) || '').trim();
    if (raw === '진단') return 0;
    if (raw === '수술') return 1;
    if (raw === '입원') return 2;
    if (raw === '치료') return 3;
    return 4;
  }

  function btypeNames() {
    return BTYPE_KEYS.map(k => t(k));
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
      const bin = nPeer > 3 ? binOf(ours, kp, nPeer) : null;
      const key = bin ? 'bin:' + bin : slots.map(s => codes[s]).join(',');
      let bens = 0;
      const per = slots.map(s => {
        const e = g.heldBy.get(types[s]).get(si);
        const p = e ? e.p : {};
        bens += +(p['급부수'] || 0);
        return { slot: s, vi: types[s], code: codes[s], e };
      });
      const it = { si, slots, ours, kp, cls, key, bin, bens, per, dom: domOf(g, si), col: btypeColOf(g, si) };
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
    if (it.cls === 'only') {
      out.push(cov.pv.some(x => x.v && x.v.cause === CAUSE_REL) ? 'peer-rel' : 'sole');
    } else if (it.cls === 'peer' && cov.oursRel) {
      if (cov.oursRel[0] === '넓은 담보') out.push('ours-wide');
      else if (cov.oursRel[0] === '부분 담보') out.push('ours-part');
    }
    if (it.per.some(x => x.e && ((+x.e.p['매핑검수대기급부수'] || 0) > 0 || (+x.e.p['추출검수대기급부수'] || 0) > 0))) out.push('wait');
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
      } else out.push(t(MARK_KEY[m]));
    });
    return out;
  }

  function verdictChips(jdMap, si) {
    const jd = jdMap.get(si);
    if (!jd || !jd.cov) return [];
    return jd.cov.pv.filter(x => x.v).map(x => [x.v.kind, `${orgOf((txt.vinfo(x.peer) || {})['기관코드'])} ${App.cover.chipText(x.v)}`]);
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

  // ---------- 왼쪽 영역 및 범례 ----------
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
      return swatchSVG('<polygon points="4,12 10,8 18,10 12,14" fill="var(--gold)" stroke="var(--gold-line)" stroke-width="1"/><polygon points="4,12 4,6 10,2 10,8" fill="var(--gold-open)" stroke="var(--gold-line)" stroke-width="1"/><polygon points="10,2 18,4 18,10 10,8" fill="var(--gold)" stroke="var(--gold-line)" stroke-width="1"/>');
    }
    if (role === 'red') {
      return swatchSVG('<polygon points="4,14 10,11 16,13 10,16" fill="var(--red)" stroke="var(--red-deep)" stroke-width="1"/><polygon points="4,14 4,7 10,4 10,11" fill="var(--red-hi)" stroke="var(--red-deep)" stroke-width="1"/><polygon points="16,4 19,7 16,10 13,7" fill="var(--red)" stroke="#fff" stroke-width=".9"/>');
    }
    return swatchSVG('<polygon points="4,13 10,9 18,11 12,15" fill="var(--neutral-pil)" stroke="var(--ink-0)" stroke-width="1"/><polygon points="4,13 4,7 10,3 10,9" fill="var(--slate-solid)" stroke="var(--ink-0)" stroke-width="1"/><polygon points="10,3 18,5 18,11 10,9" fill="var(--neutral-pil)" stroke="var(--ink-0)" stroke-width="1"/>');
  }

  function legendDrawn(g, c) {
    if (state.preset === 'cover') {
      const sc = sceneOf(g, c);
      const jd = judgeOf(g, c, sc);
      const doms = domOrder(g);
      const dIdx = si => { const i = doms.indexOf(sc.info.get(si).dom); return i < 0 ? 4 : Math.min(i, 4); };
      const si = state.selStd != null && sc.info.has(state.selStd) ? state.selStd : null;
      const fset = filterSetOf(sc, jd);
      const marks = new Set();
      sc.stds.forEach(s => jd.per.get(s).marks.forEach(m => {
        if (m === 'wait' || si === s || (fset && fset.has(s))) marks.add(m);
      }));
      const edges = new Set([cam.bundleMode === 'bundle' ? 'bundle' : 'held']);
      if (si != null) {
        edges.add('sel');
        netRelEdges(g, sc, si).map(x => x.e).concat(evidenceEdges(g, sc, jd, si)).forEach(e => edges.add(e.p['관계'] === '통합' ? 'rel-uni' : 'rel-inc'));
      } else if (state.selNode != null) {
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
    return {
      rider: has('.gr-v-r'), ben: has('.gr-v-b'), mwait: has('.gr-v.is-mwait'), wait: has('.gr-v.is-wait'),
      newrev: has('.gr-v-newrev'), link: has('.gr-v-link'), more: has('.gr-vmore'),
      inc: has('.gr-ve-inc'), map: has('.gr-ve-map'), relInc: has('.gr-e-rel-inc'), relUni: has('.gr-e-rel-uni'), cons: has('.gr-ve-cons'),
    };
  }

  function legendItemsHTML(g, clickable, _ring, drawn) {
    const doms = domOrder(g).slice(0, 5);
    const on = (set, k) => !drawn || (drawn[set] && drawn[set].has(k));
    const btn = (f, sw, label) => (clickable
      ? `<button type="button" class="gr-lg-it${state.filter === f ? ' is-on' : ''}" data-gr-filter="${esc(f)}" aria-pressed="${state.filter === f}">${sw}<span>${esc(label)}</span></button>`
      : `<span class="gr-lg-it">${sw}<span>${esc(label)}</span></span>`);
    const row = (sw, label) => `<span class="gr-lg-it">${sw}<span>${esc(label)}</span></span>`;

    const cls = [
      ['only', t('grClsOnly'), 'gold'],
      ['shared', t('grClsShared'), 'slate'],
      ['peer', t('grClsPeer'), 'red'],
    ].filter(([k]) => on('cls', k)).map(([k, nm, role]) => btn('cls:' + k, prismSwatchSVG(role), nm)).join('');

    const nodes = [
      row(swatchSVG('<rect x="4" y="4" width="14" height="10" fill="var(--panel-t)" stroke="var(--gold-line)" stroke-width="1.8"/><rect x="8" y="7" width="6" height="4" fill="var(--red)"/>'), t('grLgL1Node')),
      row(swatchSVG('<polygon points="11,2 19,9 11,16 3,9" fill="var(--panel-t)" stroke="var(--ink-0)" stroke-width="1.4"/>'), t('grLgL3Node')),
    ].join('');

    const dom = doms.map((d, i) => [d, i]).filter(([, i]) => on('dom', i))
      .map(([d, i]) => btn('dom:' + d, swatchSVG(`<rect class="gr-n-c" x="5" y="3" width="12" height="12" style="fill:var(--gr-dom-${i})"/>`), d)).join('');

    const mk = [
      ['wait', swatchSVG('<rect x="5" y="3" width="12" height="12" fill="none" stroke="var(--ink-0)" stroke-width="1.5" stroke-dasharray="2.5 2"/>'), t('grMkWait')],
    ].filter(([m]) => on('marks', m)).map(([, sw, nm]) => row(sw, nm)).join('')
      + (!drawn || drawn.fltOn ? row(swatchSVG('<rect x="4" y="3" width="14" height="12" fill="var(--gold-soft)" stroke="var(--ink-0)" stroke-width="2.2"/>'), t('grLgFltOn')) : '');

    const edges = [
      ['bundle', '<path class="gr-e gr-e-bundle" d="M2,14 C9,14 9,4 20,4" stroke-width="2.2"/>', t('grLgBundle')],
      ['held', '<path class="gr-e gr-e-held" d="M2,13 C8,13 14,5 20,5"/>', t('grLgHeldOne')],
      ['rel-inc', '<path class="gr-e gr-e-rel gr-e-rel-inc" d="M2,13 Q11,3 20,13"/>', t('grLgRelInc')],
      ['rel-uni', '<path class="gr-e gr-e-rel gr-e-rel-uni" d="M2,13 Q11,3 20,13"/>', t('grLgRelUni')],
      ['sel', '<path class="gr-e gr-lg-sel" d="M2,13 C9,13 13,5 20,5"/>', t('grLgSelEdge')],
    ].filter(([k]) => on('edges', k)).map(([, sw, nm]) => row(swatchSVG(sw), nm)).join('');

    const sec = (cls2, head, items) => (items ? `<div class="gr-lg-sec${cls2}"><span class="gr-lg-h">${esc(head)}</span>${items}</div>` : '');
    return sec('', t('grLgCls'), cls) + sec('', t('grPrismHead'), nodes) + sec(' is-2col', t('grPropDomain'), dom) + sec('', t('grLgMark'), mk) + sec(' is-2col', t('grLgEdgeHead'), edges);
  }

  function legendBodyHTML(g, c) {
    const drawn = legendDrawn(g, c);
    if (state.preset === 'cover') {
      const sc = sceneOf(g, c);
      return legendItemsHTML(g, true, sc.nPeer > 3, drawn) + `<p class="gr-lg-foot">${esc(t('grLegendDrawnNote'))}</p>`;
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
    more.hidden = !(innerWidth >= 1000 && rest > 4);
  }

  function syncLegBtn() {
    document.querySelectorAll('[data-legend="graph"]').forEach(b => {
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

  function camBarHTML() {
    const cm = cam.mode;
    const bm = cam.bundleMode;
    return `<div class="gr-cam-bar" id="gr-cam-bar" role="toolbar" aria-label="${esc(t('grCamBarAria'))}">
      <div class="gr-cam-grp" role="group">
        <button type="button" class="gr-cam-btn${cm === 'iso' ? ' is-on' : ''}" data-gr-cam="iso" aria-pressed="${cm === 'iso'}">${esc(t('grCamIso'))}</button>
        <button type="button" class="gr-cam-btn${cm === 'front' ? ' is-on' : ''}" data-gr-cam="front" aria-pressed="${cm === 'front'}">${esc(t('grCamFront'))}</button>
        <button type="button" class="gr-cam-btn${cm === 'side' ? ' is-on' : ''}" data-gr-cam="side" aria-pressed="${cm === 'side'}">${esc(t('grCamSide'))}</button>
        <button type="button" class="gr-cam-btn" data-gr-cam="reset">${esc(t('grCamReset'))}</button>
      </div>
      <span class="gr-cam-sep" aria-hidden="true"></span>
      <div class="gr-cam-grp" role="group">
        <button type="button" class="gr-cam-btn${bm === 'bundle' ? ' is-on' : ''}" data-gr-bundle-mode="bundle" aria-pressed="${bm === 'bundle'}">${esc(t('grBundleOn'))}</button>
        <button type="button" class="gr-cam-btn${bm === 'curve' ? ' is-on' : ''}" data-gr-bundle-mode="curve" aria-pressed="${bm === 'curve'}">${esc(t('grBundleOff'))}</button>
      </div>
      <span class="gr-cam-hint">${esc(t('grCamHint'))}</span>
    </div>`;
  }

  function syncCamBar() {
    const bar = lastCenterEl && lastCenterEl.querySelector('#gr-cam-bar');
    if (!bar) return;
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
  // 1. 주력 보기: 담보별 연결 (3D 뉴럴 텐서 슬래브 & 광섬유 번들 엔진)
  // =========================================================================
  const X_SPAN = 435;
  const L2_HALF_Y = 204;
  const L2_HALF_Z = 185;
  const FOV_DIST = 1520;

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
    hover: null,      // { kind: 'std'|'l1'|'l3Hub'|'l3Node'|'l3More'|'domHead'|'edge', ... }
    kbCursor: null,   // { kind, id }
    drag: null,
    suppressClick: false,
    pulseUntil: 0,
    themeCache: null,
    themeSig: '',
    lastDrawnLabels: [],
    lastDrawnHeaders: [],
    lastScale: 1,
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
      red: val('--red', dark ? '#CC2222' : '#A30D0D'),
      redHi: val('--red-hi', dark ? '#E03B3B' : '#B01212'),
      redDeep: val('--red-deep', dark ? '#A31616' : '#860000'),
      worse: val('--worse', dark ? '#38434E' : '#1E242B'),
      slate: val('--neutral-pil', dark ? '#6F7C89' : '#4A535D'),
      slateSolid: val('--slate-solid', dark ? '#424C56' : '#424A52'),
      fontKo: val('--f-ko', 'sans-serif'),
      fontBody: val('--f-body', 'sans-serif'),
      fontNum: val('--f-num', 'sans-serif'),
      slabFill: dark ? 'rgba(20,28,38,0.52)' : 'rgba(238,242,246,0.52)',
      slabAlt: dark ? 'rgba(255,255,255,0.03)' : 'rgba(21,29,36,0.032)',
      labelBg: dark ? 'rgba(18,25,33,0.94)' : 'rgba(241,244,247,0.95)',
      labelSelBg: dark ? 'rgba(34,44,56,0.97)' : 'rgba(250,251,252,0.98)',
      prismGoldTop: dark ? '#DECFA0' : '#D8CA8E',
      prismGoldA: dark ? '#C4B576' : '#C5B574',
      prismGoldB: dark ? '#9B8D54' : '#9E9054',
      prismRedTop: dark ? '#E23A3A' : '#C41B1B',
      prismRedA: dark ? '#C42222' : '#A30D0D',
      prismRedB: dark ? '#8C1414' : '#780808',
      prismSlateTop: dark ? '#7E8C9B' : '#636E7B',
      prismSlateA: dark ? '#5D6A77' : '#4A535D',
      prismSlateB: dark ? '#414B56' : '#333B44',
      prismWorseTop: dark ? '#535F6C' : '#353E48',
      prismWorseA: dark ? '#3C4652' : '#252C34',
      prismWorseB: dark ? '#272F38' : '#171D23',
    };
    return tensor.themeCache;
  }

  function moveDur() {
    const v = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--dur-graph-move')) || 480;
    return Math.round(v * (App.motionScale ? App.motionScale() : 1));
  }

  // 3계층 텐서 슬래브 월드 좌표 계산(완전 결정론)
  function buildTensorLayout(g, c) {
    const t0 = performance.now();
    const sc = sceneOf(g, c);
    const jd = judgeOf(g, c, sc);
    const doms = domOrder(g).slice(0, 5);
    const colNames = btypeNames();

    // 5x5 셀 분류
    const cells = Array.from({ length: 5 }, () => Array.from({ length: 5 }, () => []));
    const clsOrder = { only: 0, peer: 1, shared: 2 };
    sc.stds.forEach(si => {
      const it = sc.info.get(si);
      const ri = doms.indexOf(it.dom);
      const r = ri < 0 ? 4 : Math.min(ri, 4);
      const col = it.col;
      cells[r][col].push(si);
    });
    for (let r = 0; r < 5; r++) {
      for (let col = 0; col < 5; col++) {
        cells[r][col].sort((a, b) => {
          const ia = sc.info.get(a), ib = sc.info.get(b);
          return (clsOrder[ia.cls] - clsOrder[ib.cls]) || (ib.bens - ia.bens) || (a - b);
        });
      }
    }

    // 행 높이와 열 너비(다중 담보 셀에 여유 공간 배정)
    const rowWeights = cells.map(row => {
      const mx = Math.max(1, ...row.map(arr => arr.length));
      const nr = mx <= 2 ? 1 : mx <= 6 ? 2 : mx <= 12 ? 3 : 4;
      return 1 + (nr - 1) * 0.24;
    });
    const colWeights = [0, 1, 2, 3, 4].map(col => {
      const mx = Math.max(1, ...cells.map(row => row[col].length));
      const nc = mx <= 1 ? 1 : mx <= 4 ? 2 : mx <= 9 ? 3 : 4;
      return 1 + (nc - 1) * 0.14;
    });
    const rSum = rowWeights.reduce((a, b) => a + b, 0);
    const cSum = colWeights.reduce((a, b) => a + b, 0);

    const rowBounds = [];
    let curY = -L2_HALF_Y;
    for (let r = 0; r < 5; r++) {
      const h = (2 * L2_HALF_Y) * (rowWeights[r] / rSum);
      rowBounds.push([curY, curY + h, curY + h / 2]);
      curY += h;
    }
    const colBounds = [];
    let curZ = -L2_HALF_Z;
    for (let col = 0; col < 5; col++) {
      const w = (2 * L2_HALF_Z) * (colWeights[col] / cSum);
      colBounds.push([curZ, curZ + w, curZ + w / 2]);
      curZ += w;
    }

    // L2 표준담보 노드 및 3D 프리즘
    const l2 = [];
    const l2BySi = new Map();
    for (let r = 0; r < 5; r++) {
      const [y0, y1, rcy] = rowBounds[r];
      for (let col = 0; col < 5; col++) {
        const [z0, z1, ccz] = colBounds[col];
        const mem = cells[r][col];
        if (!mem.length) continue;
        const m = mem.length;
        const nc = m === 1 ? 1 : m <= 2 ? 2 : m <= 6 ? 3 : 4;
        const nr = Math.ceil(m / nc);
        const cellH = y1 - y0, cellW = z1 - z0;
        const padY = cellH * (nr === 1 ? 0.5 : 0.20);
        const padZ = cellW * (nc === 1 ? 0.5 : 0.18);
        const stepY = nr > 1 ? (cellH - 2 * padY) / (nr - 1) : 0;
        const stepZ = nc > 1 ? (cellW - 2 * padZ) / (nc - 1) : 0;
        const halfS = Math.max(4.8, Math.min(8.6, Math.min(cellH / (nr + 0.9), cellW / (nc + 0.9)) * 0.34));
        mem.forEach((si, idx) => {
          const sr = Math.floor(idx / nc);
          const scCol = idx % nc;
          const itemsInRow = sr === nr - 1 ? m - sr * nc : nc;
          const rowZOffset = itemsInRow < nc ? ((nc - itemsInRow) * stepZ) * 0.5 : 0;
          const y = nr === 1 ? rcy : y0 + padY + sr * stepY;
          const z = nc === 1 ? ccz : z0 + padZ + rowZOffset + scCol * stepZ;
          const it = sc.info.get(si);
          const j = jd.per.get(si);
          const peerRatio = sc.nPeer > 0 ? it.kp / sc.nPeer : (it.ours ? 1 : 0);
          let role = 'slate';
          if (it.cls === 'only' || j.hits.has('win')) role = 'gold';
          else if (it.cls === 'peer') role = 'red';
          else if (j.hits.has('lose')) role = 'worse';
          const prismH = it.cls === 'only'
            ? 22 + Math.min(14, it.bens * 1.3)
            : it.cls === 'peer'
              ? 20 + 44 * peerRatio
              : 12 + 34 * peerRatio + (j.hits.has('win') ? 6 : 0);
          const wait = j.marks.includes('wait') || j.hits.has('wait');
          const nd = {
            si,
            id: g.N[si].id,
            name: g.N[si].l,
            dom: it.dom,
            btype: colNames[col],
            row: r,
            col,
            cls: it.cls,
            group: it.key,
            mark: j.marks.join(' '),
            marks: j.marks,
            hits: Array.from(j.hits),
            kp: it.kp,
            nPeer: sc.nPeer,
            ours: it.ours,
            bens: it.bens,
            slots: it.slots,
            role,
            wait,
            prismH,
            halfS,
            x3: 0,
            y3: y,
            z3: z,
          };
          l2.push(nd);
          l2BySi.set(si, nd);
        });
      }
    }

    // L1 입력층(회사 및 종형 층, X = -X_SPAN): 우체국 맨 위, 아래 생명보험군과 손해보험군 정돈 배치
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

    const addL1 = (slot, vi, code, sec, y3, z3) => {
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
        x3: -X_SPAN,
        y3,
        z3,
      };
      l1.push(nd);
      l1BySlot.set(slot, nd);
    };

    if (sc.types.length > 0) {
      addL1(0, sc.types[0], sc.codes[0], 'ours', orderedPeers.length ? -178 : 0, 0);
    }
    const nP = orderedPeers.length;
    if (nP > 0 && nP <= 7) {
      const yStart = -96, yEnd = 158;
      const hasBoth = lifePeers.length > 0 && nonlifePeers.length > 0;
      const extraGap = hasBoth ? 18 : 0;
      const step = nP > 1 ? (yEnd - yStart - extraGap) / (nP - 1) : 0;
      orderedPeers.forEach((p, idx) => {
        const afterGap = hasBoth && idx >= lifePeers.length ? extraGap : 0;
        const y = nP === 1 ? 24 : yStart + idx * step + afterGap;
        addL1(p.slot, p.vi, p.code, p.sec, y, 0);
      });
    } else if (nP > 7) {
      // 다기관(예: 20개사) 2열 업권 분리 배치
      const placeCol = (arr, zVal) => {
        const m = arr.length;
        if (!m) return;
        const yStart = -112, yEnd = 192;
        const step = m > 1 ? (yEnd - yStart) / (m - 1) : 0;
        arr.forEach((p, idx) => {
          addL1(p.slot, p.vi, p.code, p.sec, m === 1 ? 30 : yStart + idx * step, zVal);
        });
      };
      if (lifePeers.length && nonlifePeers.length) {
        placeCol(lifePeers, -46);
        placeCol(nonlifePeers, 46);
      } else {
        const half = Math.ceil(nP / 2);
        placeCol(orderedPeers.slice(0, half), -46);
        placeCol(orderedPeers.slice(half), 46);
      }
    }

    // 업권 x 대분류 광섬유 스파인 수렴점 계산
    const secMeanY = { ours: -178, life: -40, nonlife: 100 };
    ['ours', 'life', 'nonlife'].forEach(sec => {
      const mem = l1.filter(n => n.sec === sec);
      if (mem.length) secMeanY[sec] = mem.reduce((s, n) => s + n.y3, 0) / mem.length;
    });
    const secZ = { ours: 0, life: -24, nonlife: 24 };

    // L1 -> L2 보유 광섬유
    const fibersL12 = [];
    l2.forEach(nd2 => {
      const domMidY = rowBounds[nd2.row][2];
      nd2.slots.forEach(slot => {
        const nd1 = l1BySlot.get(slot);
        if (!nd1) return;
        const he = g.heldBy.get(nd1.vi) && g.heldBy.get(nd1.vi).get(nd2.si);
        const sec = nd1.sec;
        const s1 = [-X_SPAN * 0.64, nd1.y3 * 0.62 + domMidY * 0.38, nd1.z3 * 0.4 + secZ[sec] * 0.6];
        const s2 = [-X_SPAN * 0.28, domMidY * 0.82 + nd2.y3 * 0.18, nd2.z3 * 0.40];
        const i1 = [-X_SPAN * 0.64, nd1.y3, nd1.z3];
        const i2 = [-X_SPAN * 0.32, nd2.y3, nd2.z3];
        fibersL12.push({
          slot,
          vi: nd1.vi,
          si: nd2.si,
          sec,
          row: nd2.row,
          cls: nd2.cls,
          role: nd2.role,
          eIdx: he ? he.i : -1,
          p0: [nd1.x3, nd1.y3, nd1.z3],
          s1, s2, i1, i2,
          p3: [0, nd2.y3, nd2.z3],
        });
      });
    });

    // L3 출력층: 미선택 시 5대 대분류 허브 / 표준담보 선택 시 실제 회사별 특약 및 급부 계보
    const activeStd = state.selStd != null && sc.info.has(state.selStd) ? state.selStd : null;
    const l3 = [];
    const fibersL23 = [];
    const l3Intra = [];
    let l3Mode = 'hubs';

    if (activeStd == null) {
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
        const hubY = rowBounds[r][2];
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
          x3: X_SPAN,
          y3: hubY,
          z3: 0,
        };
        l3.push(hub);
        domStdsInScene.forEach(nd => {
          const p0 = [nd.prismH, nd.y3, nd.z3];
          const s1 = [X_SPAN * 0.34, hubY * 0.75 + nd.y3 * 0.25, nd.z3 * 0.35];
          const s2 = [X_SPAN * 0.68, hubY, 0];
          const i1 = [nd.prismH + (X_SPAN - nd.prismH) * 0.35, nd.y3, nd.z3];
          const i2 = [X_SPAN * 0.68, hubY, 0];
          fibersL23.push({
            si: nd.si,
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
      let totalPairs = 0;
      it.per.forEach(per => {
        const ch = chainOf(g, per.vi, activeStd);
        const flat = [];
        ch.forEach(rc => {
          const bens = rc.bens;
          if (bens.length) flat.push({ ri: rc.ri, bi: bens[0].b, rec: bens[0].rec, extraBens: bens.length - 1 });
        });
        totalPairs += flat.length;
        groups.push({ slot: per.slot, vi: per.vi, code: per.code, org: orgOf(per.code), flat, rawChain: ch });
      });

      const maxRows = Math.min(12, Math.max(6, groups.length * 2));
      const perOrgCap = groups.length > 6 ? 1 : groups.length > 3 ? 2 : Math.max(2, Math.floor(maxRows / Math.max(1, groups.length)));
      const rows = [];
      groups.forEach(grp => {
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
        if (moreCnt > 0 && rows.length < 15) {
          rows.push({
            type: 'more',
            slot: grp.slot,
            vi: grp.vi,
            code: grp.code,
            org: grp.org,
            moreCount: moreCnt,
          });
        } else if (!take.length) {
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
        }
      });

      const nRows = rows.length || 1;
      const ySpan = Math.min(196, Math.max(70, (nRows - 1) * 21));
      const yTop = nRows === 1 ? 0 : -ySpan;
      const stepY = nRows > 1 ? (2 * ySpan) / (nRows - 1) : 0;
      const zRider = -46, zBen = 50;
      const p0 = [stdNd.prismH, stdNd.y3, stdNd.z3];

      rows.forEach((rw, idx) => {
        const ry = nRows === 1 ? 0 : yTop + idx * stepY;
        if (rw.type === 'more') {
          const mNode = {
            kind: 'more',
            id: `MORE:${rw.vi}:${idx}`,
            vi: rw.vi,
            slot: rw.slot,
            code: rw.code,
            org: rw.org,
            name: `${rw.org} +${fmt(rw.moreCount)}`,
            moreCount: rw.moreCount,
            x3: X_SPAN,
            y3: ry,
            z3: 0,
          };
          l3.push(mNode);
          const s1 = [X_SPAN * 0.36, stdNd.y3 * 0.5 + ry * 0.5, stdNd.z3 * 0.3];
          const s2 = [X_SPAN * 0.70, ry, 0];
          fibersL23.push({
            si: activeStd,
            slot: rw.slot,
            vi: rw.vi,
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
        const rNode = {
          kind: 'rider',
          ni: rw.ri,
          id: rN.id,
          vi: rw.vi,
          slot: rw.slot,
          code: rw.code,
          org: rw.org,
          firstInOrg: rw.firstInOrg,
          name: riderCore(rN.l),
          fullName: rN.l,
          x3: X_SPAN,
          y3: ry,
          z3: zRider,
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
          x3: X_SPAN,
          y3: ry,
          z3: zBen,
        };
        l3.push(rNode, bNode);
        const s1 = [X_SPAN * 0.35, stdNd.y3 * 0.65 + ry * 0.35, stdNd.z3 * 0.35];
        const s2 = [X_SPAN * 0.68, ry, zRider * 0.7];
        const i1 = [stdNd.prismH + (X_SPAN - stdNd.prismH) * 0.36, stdNd.y3, stdNd.z3];
        const i2 = [X_SPAN * 0.68, ry, zRider];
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
      sc, jd, doms, colNames, rowBounds, colBounds,
      l1, l1BySlot, l2, l2BySi, l3, l3Mode, activeStd,
      fibersL12, fibersL23, l3Intra, ms,
    };
  }

  function clipShortVar(nm) {
    const s = String(nm || '').replace(/^무배당\s*/, '').trim();
    return s.length > 14 ? s.slice(0, 13) + '…' : s;
  }
  function clipShortBen(nm) {
    const s = String(nm || '').replace(/^무배당\s*/, '').trim();
    return s.length > 15 ? s.slice(0, 14) + '…' : s;
  }

  // 원근 투영(정면 평면 시점에서는 왜곡 제로 직교 매트릭스 + L1/L3 좌우 레일 자동 전개)
  function makeProjector(W, H) {
    const cy = Math.cos(cam.yaw), sy = Math.sin(cam.yaw);
    const cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
    const frontness = Math.pow(Math.max(0, 1 - Math.hypot(cam.yaw / 0.42, cam.pitch / 0.32)), 2);
    const spanW = Math.max(820, 2 * (X_SPAN * Math.abs(sy) + 75 * Math.abs(cy)) + 150);
    const baseScale = Math.min((W - 190) / spanW, (H - 86) / 490) * cam.zoom;
    const cx = W * 0.5 + cam.panX;
    const cyScreen = H * 0.53 + cam.panY;
    tensor.lastScale = baseScale;

    return {
      frontness,
      baseScale,
      cx,
      cyScreen,
      proj(x, y, z) {
        let rx = z * cy - x * sy;
        let d0 = -z * sy - x * cy;
        if (frontness > 1e-4 && Math.abs(x) > 160) {
          // 정면 평면(yaw=0, pitch=0)에서 L1과 L3가 중앙 5x5 매트릭스를 가리지 않도록 좌우 레일로 부드럽게 펼침
          const railShift = (x < 0 ? -1 : 1) * 350 - z * 0.45;
          rx = rx * (1 - frontness) + railShift * frontness;
          d0 *= (1 - frontness);
        }
        const ry = y * cp + d0 * sp;
        const rz = -y * sp + d0 * cp;
        const persp = 1 - frontness + frontness * 0; // 1 in 3D, 0 in pure front
        const k = FOV_DIST / Math.max(320, FOV_DIST + rz * persp);
        return {
          sx: cx + rx * baseScale * k,
          sy: cyScreen + ry * baseScale * k,
          rz,
          k: baseScale * k,
        };
      },
    };
  }

  function lerp(a, b, u) { return a + (b - a) * u; }
  function lerp3(a, b, u) { return [lerp(a[0], b[0], u), lerp(a[1], b[1], u), lerp(a[2], b[2], u)]; }

  // 3D 큐빅 베지어 평가(시냅스 광자 펄스 및 엣지 히트 테스트용)
  function cubicAt2D(s0, s1, s2, s3, u) {
    const v = 1 - u;
    const b0 = v * v * v, b1 = 3 * v * v * u, b2 = 3 * v * u * u, b3 = u * u * u;
    return [
      b0 * s0.sx + b1 * s1.sx + b2 * s2.sx + b3 * s3.sx,
      b0 * s0.sy + b1 * s1.sy + b2 * s2.sy + b3 * s3.sy,
    ];
  }

  // 슬래브 사각 평면 렌더링(네 모서리 직각 FUI 눈금 포함)
  function drawSlabPlane(ctx, prj, x, y0, y1, z0, z1, th, titleTx, alignTop) {
    const c0 = prj.proj(x, y0, z0);
    const c1 = prj.proj(x, y0, z1);
    const c2 = prj.proj(x, y1, z1);
    const c3 = prj.proj(x, y1, z0);

    ctx.save();
    ctx.beginPath();
    ctx.moveTo(c0.sx, c0.sy);
    ctx.lineTo(c1.sx, c1.sy);
    ctx.lineTo(c2.sx, c2.sy);
    ctx.lineTo(c3.sx, c3.sy);
    ctx.closePath();
    ctx.fillStyle = th.slabFill;
    ctx.fill();
    ctx.lineWidth = 1;
    ctx.strokeStyle = th.line2;
    ctx.stroke();

    // 네 모서리 직각 FUI 브래킷
    const corners = [[c0, c1, c3], [c1, c0, c2], [c2, c1, c3], [c3, c0, c2]];
    ctx.strokeStyle = th.ink1;
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    corners.forEach(([o, a, b]) => {
      const dax = a.sx - o.sx, day = a.sy - o.sy, la = Math.hypot(dax, day) || 1;
      const dbx = b.sx - o.sx, dby = b.sy - o.sy, lb = Math.hypot(dbx, dby) || 1;
      const len = 7;
      ctx.moveTo(o.sx + dax / la * len, o.sy + day / la * len);
      ctx.lineTo(o.sx, o.sy);
      ctx.lineTo(o.sx + dbx / lb * len, o.sy + dby / lb * len);
    });
    ctx.stroke();
    ctx.restore();

    return {
      c0, c1, c2, c3,
      rz: (c0.rz + c2.rz) * 0.5,
      headAnchor: alignTop ? { sx: (c0.sx + c1.sx) * 0.5, sy: Math.min(c0.sy, c1.sy) - 10 } : null,
      titleTx,
    };
  }

  // L2 5x5 매트릭스 내부 격자선 렌더링
  function drawL2MatrixGrid(ctx, prj, lay, th, activeDom) {
    const { rowBounds, colBounds, doms } = lay;
    ctx.save();
    // 짝수 행 및 선택 대분류 행 은은한 배경
    for (let r = 0; r < 5; r++) {
      const [y0, y1] = rowBounds[r];
      const isDomOn = activeDom && doms[r] === activeDom;
      if (r % 2 === 1 || isDomOn) {
        const a = prj.proj(0, y0, -L2_HALF_Z);
        const b = prj.proj(0, y0, L2_HALF_Z);
        const c = prj.proj(0, y1, L2_HALF_Z);
        const d = prj.proj(0, y1, -L2_HALF_Z);
        ctx.beginPath();
        ctx.moveTo(a.sx, a.sy); ctx.lineTo(b.sx, b.sy); ctx.lineTo(c.sx, c.sy); ctx.lineTo(d.sx, d.sy);
        ctx.closePath();
        ctx.fillStyle = isDomOn ? (th.dark ? 'rgba(205,192,129,0.12)' : 'rgba(205,190,126,0.20)') : th.slabAlt;
        ctx.fill();
      }
    }
    ctx.strokeStyle = th.line;
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let r = 1; r < 5; r++) {
      const y = rowBounds[r][0];
      const p = prj.proj(0, y, -L2_HALF_Z), q = prj.proj(0, y, L2_HALF_Z);
      ctx.moveTo(p.sx, p.sy); ctx.lineTo(q.sx, q.sy);
    }
    for (let col = 1; col < 5; col++) {
      const z = colBounds[col][0];
      const p = prj.proj(0, -L2_HALF_Y, z), q = prj.proj(0, L2_HALF_Y, z);
      ctx.moveTo(p.sx, p.sy); ctx.lineTo(q.sx, q.sy);
    }
    ctx.stroke();
    ctx.restore();
  }

  // 3D 직육면체 프리즘 렌더링(6면 깊이 정렬로 어느 회전 각도에서도 무결점 입체 표현)
  function drawPrism3D(ctx, prj, xBase, xTip, y, z, hs, colors, alpha, isSel, isOn, isWait, hasBeacon) {
    const x0 = xBase, x1 = xTip;
    const y0 = y - hs, y1 = y + hs;
    const z0 = z - hs, z1 = z + hs;
    const V = [
      prj.proj(x0, y0, z0), // 0
      prj.proj(x0, y0, z1), // 1
      prj.proj(x0, y1, z1), // 2
      prj.proj(x0, y1, z0), // 3
      prj.proj(x1, y0, z0), // 4
      prj.proj(x1, y0, z1), // 5
      prj.proj(x1, y1, z1), // 6
      prj.proj(x1, y1, z0), // 7
    ];
    const faces = [
      { idx: [0, 1, 2, 3], fill: colors.sideB }, // base
      { idx: [4, 5, 1, 0], fill: colors.sideA }, // top wall (-Y)
      { idx: [7, 6, 2, 3], fill: colors.sideB }, // bottom wall (+Y)
      { idx: [4, 0, 3, 7], fill: colors.sideB }, // left wall (-Z)
      { idx: [5, 6, 2, 1], fill: colors.sideA }, // right wall (+Z)
      { idx: [4, 5, 6, 7], fill: colors.top },   // front/tip cap (+X)
    ];
    faces.forEach(f => {
      f.rz = (V[f.idx[0]].rz + V[f.idx[1]].rz + V[f.idx[2]].rz + V[f.idx[3]].rz) * 0.25;
    });
    faces.sort((a, b) => b.rz - a.rz);

    ctx.save();
    ctx.globalAlpha = alpha;
    // 뒤쪽 3개 면은 내부에 가려지므로 앞쪽 3개 면만 그려 깔끔한 입체 모서리 완성
    for (let i = 3; i < 6; i++) {
      const f = faces[i];
      ctx.beginPath();
      ctx.moveTo(V[f.idx[0]].sx, V[f.idx[0]].sy);
      ctx.lineTo(V[f.idx[1]].sx, V[f.idx[1]].sy);
      ctx.lineTo(V[f.idx[2]].sx, V[f.idx[2]].sy);
      ctx.lineTo(V[f.idx[3]].sx, V[f.idx[3]].sy);
      ctx.closePath();
      ctx.fillStyle = f.fill;
      ctx.fill();
      ctx.lineWidth = isSel ? 1.8 : isOn ? 1.5 : 0.9;
      ctx.strokeStyle = isSel ? '#FFFFFF' : colors.edge;
      ctx.stroke();
    }

    const tip = prj.proj(x1, y, z);
    const base = prj.proj(x0, y, z);
    const sr = Math.max(5.5, Math.hypot(V[5].sx - V[4].sx, V[5].sy - V[4].sy) * 0.62);

    // 검수 대기 점선 테두리 링
    if (isWait) {
      ctx.save();
      ctx.setLineDash([2.5, 2]);
      ctx.strokeStyle = colors.ink0;
      ctx.lineWidth = 1.4;
      ctx.strokeRect(tip.sx - sr - 2.5, tip.sy - sr - 2.5, (sr + 2.5) * 2, (sr + 2.5) * 2);
      ctx.restore();
    }

    // 선택 강조 외곽 프레임을 또렷하게 표시
    if (isSel) {
      ctx.strokeStyle = colors.red;
      ctx.lineWidth = 2.2;
      ctx.strokeRect(tip.sx - sr - 4, tip.sy - sr - 4, (sr + 4) * 2, (sr + 4) * 2);
    } else if (isOn) {
      ctx.strokeStyle = colors.ink0;
      ctx.lineWidth = 2.0;
      ctx.strokeRect(tip.sx - sr - 2.5, tip.sy - sr - 2.5, (sr + 2.5) * 2, (sr + 2.5) * 2);
    }

    // 타사만 보유(시장 공백 기회) 상단 적색 마름모 비콘
    if (hasBeacon) {
      const bc = prj.proj(x1 + 11 * (1 - prj.frontness * 0.7), y - (prj.frontness > 0.5 ? hs * 0.8 : 0), z);
      const br = isSel || isOn ? 4.8 : 3.8;
      ctx.beginPath();
      ctx.moveTo(bc.sx, bc.sy - br);
      ctx.lineTo(bc.sx + br, bc.sy);
      ctx.lineTo(bc.sx, bc.sy + br);
      ctx.lineTo(bc.sx - br, bc.sy);
      ctx.closePath();
      ctx.fillStyle = colors.redHi;
      ctx.fill();
      ctx.lineWidth = 1;
      ctx.strokeStyle = '#FFFFFF';
      ctx.stroke();
    }
    ctx.restore();

    return {
      sx: (tip.sx * 0.65 + base.sx * 0.35),
      sy: (tip.sy * 0.65 + base.sy * 0.35),
      tipX: tip.sx,
      tipY: tip.sy,
      sr: Math.max(7, sr + 2),
      rz: tip.rz,
    };
  }

  function prismColorsOf(nd, th, isSel) {
    if (isSel) {
      return { top: th.prismRedTop, sideA: th.prismRedA, sideB: th.prismRedB, edge: '#FFFFFF', ink0: th.ink0, red: th.red, redHi: th.redHi };
    }
    if (nd.role === 'gold') {
      return { top: th.prismGoldTop, sideA: th.prismGoldA, sideB: th.prismGoldB, edge: th.goldLine, ink0: th.ink0, red: th.red, redHi: th.redHi };
    }
    if (nd.role === 'red') {
      return { top: th.prismRedTop, sideA: th.prismRedA, sideB: th.prismRedB, edge: th.redDeep, ink0: th.ink0, red: th.red, redHi: th.redHi };
    }
    if (nd.role === 'worse') {
      return { top: th.prismWorseTop, sideA: th.prismWorseA, sideB: th.prismWorseB, edge: th.ink0, ink0: th.ink0, red: th.red, redHi: th.redHi };
    }
    return { top: th.prismSlateTop, sideA: th.prismSlateA, sideB: th.prismSlateB, edge: th.ink1, ink0: th.ink0, red: th.red, redHi: th.redHi };
  }

  // 포커스/강조 대상 집합 계산
  function computeTensorFocus(g, lay) {
    const hov = tensor.hover;
    const selStd = lay.activeStd;
    const selNode = state.selNode;
    const flt = filterSetOf(lay.sc, lay.jd);

    const keepL1 = new Set();
    const keepL2 = new Set();
    const keepL3 = new Set();
    let mode = 'none';

    const focusStd = hov && hov.kind === 'std' ? hov.si : selStd;
    const focusL1Slot = hov && hov.kind === 'l1' ? hov.slot
      : (selNode != null && g.N[selNode] && g.N[selNode].k === NK['종형'] ? (lay.l1.find(x => x.vi === selNode) || {}).slot : null);
    const focusHubDom = hov && (hov.kind === 'l3Hub' || hov.kind === 'domHead') ? hov.dom : null;
    const focusL3Ni = hov && hov.kind === 'l3Node' ? hov.ni
      : (selNode != null && g.N[selNode] && (g.N[selNode].k === NK['특약'] || g.N[selNode].k === NK['급부']) ? selNode : null);

    if (focusL3Ni != null && selStd != null) {
      mode = 'l3child';
      keepL2.add(selStd);
      lay.l3.forEach(n => {
        if (n.ni === focusL3Ni) {
          keepL3.add(n.id);
          keepL1.add(n.slot);
          // 같은 행의 짝 특약/급부도 함께 유지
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
    }

    return { mode, keepL1, keepL2, keepL3, flt, focusStd, focusL1Slot, focusHubDom, focusL3Ni };
  }

  // 라벨 충돌 검사(겹침 0건 보장)
  const boxOv = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];

  function tryPlaceCanvasLabel(placed, nodeObstacles, W, H, cands, ownKey) {
    for (let i = 0; i < cands.length; i++) {
      const b = cands[i];
      if (b[0] < 4 || b[1] < 4 || b[2] > W - 4 || b[3] > H - 4) continue;
      if (placed.some(q => boxOv(b, q))) continue;
      if (nodeObstacles.some(o => o.key !== ownKey && boxOv(b, o.box))) continue;
      placed.push(b);
      return b;
    }
    return null;
  }

  function candsAroundPoint(sx, sy, sr, w, h, preferSide) {
    const pad = sr + 4;
    const right = [sx + pad, sy - h / 2, sx + pad + w, sy + h / 2];
    const left = [sx - pad - w, sy - h / 2, sx - pad, sy + h / 2];
    const top = [sx - w / 2, sy - pad - h, sx + w / 2, sy - pad];
    const bot = [sx - w / 2, sy + pad, sx + w / 2, sy + pad + h];
    const tr = [sx + pad * 0.7, sy - pad * 0.7 - h, sx + pad * 0.7 + w, sy - pad * 0.7];
    const tl = [sx - pad * 0.7 - w, sy - pad * 0.7 - h, sx - pad * 0.7, sy - pad * 0.7];
    const br = [sx + pad * 0.7, sy + pad * 0.7, sx + pad * 0.7 + w, sy + pad * 0.7 + h];
    const bl = [sx - pad * 0.7 - w, sy + pad * 0.7, sx - pad * 0.7, sy + pad * 0.7 + h];
    if (preferSide === 'left') return [left, tl, bl, top, bot, right];
    if (preferSide === 'right') return [right, tr, br, top, bot, left];
    if (preferSide === 'top') return [top, tr, tl, right, left, bot];
    return [right, left, top, bot, tr, tl, br, bl];
  }

  function drawBackplateLabel(ctx, box, lines, th, opts = {}) {
    const [x0, y0, x1, y1] = box;
    const w = x1 - x0, h = y1 - y0;
    ctx.save();
    ctx.fillStyle = opts.sel ? th.labelSelBg : th.labelBg;
    ctx.fillRect(x0, y0, w, h);
    ctx.lineWidth = opts.sel ? 1.6 : opts.accent ? 1.25 : 1;
    ctx.strokeStyle = opts.sel ? th.red : opts.gold ? th.goldLine : opts.accent ? th.ink1 : th.line2;
    if (opts.dashed) ctx.setLineDash([4, 2.5]);
    ctx.strokeRect(x0, y0, w, h);
    ctx.setLineDash([]);
    if (opts.leftBar) {
      ctx.fillStyle = opts.leftBar;
      ctx.fillRect(x0, y0, 3, h);
    }
    const padX = opts.leftBar ? 7 : 5;
    const lh = 16;
    ctx.textBaseline = 'middle';
    lines.forEach((ln, idx) => {
      const weight = idx === 0 && (opts.bold !== false) ? 600 : 400;
      ctx.font = `${weight} ${NET_FS}px ${th.fontKo}`;
      ctx.fillStyle = idx === 0 ? th.ink0 : th.ink1;
      const ty = y0 + 9 + idx * lh;
      if (opts.align === 'center') {
        ctx.textAlign = 'center';
        ctx.fillText(ln, (x0 + x1) * 0.5, ty);
      } else {
        ctx.textAlign = 'left';
        ctx.fillText(ln, x0 + padX, ty);
      }
    });
    ctx.restore();
  }

  // 메인 3D 프레임 렌더링
  function drawTensorFrame(now) {
    const canvas = tensor.canvas;
    const ctx = tensor.ctx2d;
    const lay = tensor.lay;
    if (!canvas || !ctx || !lay) return;
    const g = ensureGraph();
    const W = tensor.W, H = tensor.H;
    const th = readThemeTokens();
    const prj = makeProjector(W, H);
    const beta = cam.beta;
    const frontPrismScale = 1 - prj.frontness * 0.92;

    // 조건 전환 모핑 보간 비율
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
    const activeDom = state.filter && state.filter.startsWith('dom:') ? state.filter.slice(4) : fc.focusHubDom;

    // 1. 3개 레이어 슬래브(깊이 정렬)
    const slabs = [
      { id: 'L1', x: -X_SPAN, y0: -L2_HALF_Y, y1: L2_HALF_Y, z0: -88, z1: 88, title: t('grLayerL1') },
      { id: 'L2', x: 0, y0: -L2_HALF_Y, y1: L2_HALF_Y, z0: -L2_HALF_Z, z1: L2_HALF_Z, title: t('grLayerL2') },
      { id: 'L3', x: X_SPAN, y0: -L2_HALF_Y, y1: L2_HALF_Y, z0: -92, z1: 92, title: lay.l3Mode === 'chain' ? t('grLayerL3Chain') : t('grLayerL3Hub') },
    ];
    slabs.forEach(s => { s.rz = prj.proj(s.x, 0, 0).rz; });
    slabs.sort((a, b) => b.rz - a.rz);
    const slabMeta = {};
    slabs.forEach(s => {
      slabMeta[s.id] = drawSlabPlane(ctx, prj, s.x, s.y0, s.y1, s.z0, s.z1, th, s.title, true);
      if (s.id === 'L2') drawL2MatrixGrid(ctx, prj, lay, th, activeDom);
    });

    // 2. 비활성 배경 광섬유(선택이나 필터 시 은은하게 감쇠)
    const bgAlpha = fc.mode === 'none' ? (lay.l1.length > 8 ? 0.13 : 0.20) : 0.045;
    const activeL12 = [];
    const activeL23 = [];

    ctx.save();
    ctx.lineWidth = 1;
    ctx.strokeStyle = th.ink2;
    ctx.globalAlpha = bgAlpha;
    ctx.beginPath();
    lay.fibersL12.forEach(fb => {
      const isAct = fc.mode !== 'none' && fc.keepL1.has(fb.slot) && fc.keepL2.has(fb.si)
        && (fc.mode !== 'std' || fb.si === fc.focusStd)
        && (fc.mode !== 'l3child' || fb.si === lay.activeStd);
      const c1 = lerp3(fb.i1, fb.s1, beta);
      const c2 = lerp3(fb.i2, fb.s2, beta);
      fb.s0 = prj.proj(fb.p0[0], fb.p0[1], fb.p0[2]);
      fb.sc1 = prj.proj(c1[0], c1[1], c1[2]);
      fb.sc2 = prj.proj(c2[0], c2[1], c2[2]);
      fb.s3 = prj.proj(fb.p3[0], fb.p3[1], fb.p3[2]);
      if (isAct) { activeL12.push(fb); return; }
      ctx.moveTo(fb.s0.sx, fb.s0.sy);
      ctx.bezierCurveTo(fb.sc1.sx, fb.sc1.sy, fb.sc2.sx, fb.sc2.sy, fb.s3.sx, fb.s3.sy);
    });
    lay.fibersL23.forEach(fb => {
      const isAct = fb.active
        ? (fc.mode !== 'l3child' || (fb.ri === fc.focusL3Ni || fb.bi === fc.focusL3Ni))
        : (fc.mode !== 'none' && fc.keepL2.has(fb.si) && fc.keepL3.has('HUB:' + fb.hubDom));
      const p0x = fb.p0[0] * frontPrismScale;
      const c1 = lerp3([p0x + (fb.i1[0] - fb.p0[0]), fb.i1[1], fb.i1[2]], fb.s1, beta);
      const c2 = lerp3(fb.i2, fb.s2, beta);
      fb.s0 = prj.proj(p0x, fb.p0[1], fb.p0[2]);
      fb.sc1 = prj.proj(c1[0], c1[1], c1[2]);
      fb.sc2 = prj.proj(c2[0], c2[1], c2[2]);
      fb.s3 = prj.proj(fb.p3[0], fb.p3[1], fb.p3[2]);
      if (isAct) { activeL23.push(fb); return; }
      ctx.moveTo(fb.s0.sx, fb.s0.sy);
      ctx.bezierCurveTo(fb.sc1.sx, fb.sc1.sy, fb.sc2.sx, fb.sc2.sy, fb.s3.sx, fb.s3.sy);
    });
    ctx.stroke();
    ctx.restore();

    // 3. L1, L2, L3 모든 입체 노드를 깊이(rz) 순으로 정렬해 그리기(Painter's Algorithm)
    const drawables = [];
    lay.l1.forEach(nd => {
      const p = prj.proj(nd.x3, nd.y3, nd.z3);
      nd.sx = p.sx; nd.sy = p.sy; nd.rz = p.rz;
      nd.sr = nd.slot === 0 ? 11 : (lay.l1.length > 10 ? 7.5 : 9);
      drawables.push({ kind: 'l1', nd, rz: p.rz });
    });
    lay.l2.forEach(nd => {
      let y3 = nd.y3, z3 = nd.z3, pH = nd.prismH;
      if (morphU < 1 && tensor.prevPos && tensor.prevPos.has(nd.id)) {
        const pv = tensor.prevPos.get(nd.id);
        y3 = lerp(pv.y3, nd.y3, morphU);
        z3 = lerp(pv.z3, nd.z3, morphU);
        pH = lerp(pv.prismH, nd.prismH, morphU);
      }
      const p = prj.proj(0, y3, z3);
      nd.rz = p.rz;
      nd._y3 = y3; nd._z3 = z3; nd._pH = pH * frontPrismScale;
      drawables.push({ kind: 'l2', nd, rz: p.rz });
    });
    lay.l3.forEach(nd => {
      const p = prj.proj(nd.x3, nd.y3, nd.z3);
      nd.sx = p.sx; nd.sy = p.sy; nd.rz = p.rz;
      nd.sr = nd.kind === 'hub' ? 10 : nd.kind === 'rider' ? 7.5 : 6.5;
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
        const alpha = isSel || isHov ? 1 : isKeep ? 0.96 : 0.20;
        const cols = prismColorsOf(nd, th, isSel);
        const res = drawPrism3D(
          ctx, prj, 0, Math.max(4, nd._pH), nd._y3, nd._z3, nd.halfS,
          cols, alpha, isSel || isHov, isFltOn || (lay.activeStd === nd.si), nd.wait, nd.cls === 'peer'
        );
        nd.sx = res.sx; nd.sy = res.sy; nd.tipX = res.tipX; nd.tipY = res.tipY; nd.sr = res.sr;
      } else if (item.kind === 'l1') {
        const isSel = state.selNode === nd.vi;
        const isHov = tensor.hover && tensor.hover.kind === 'l1' && tensor.hover.slot === nd.slot;
        const isKeep = fc.mode === 'none' || fc.keepL1.has(nd.slot);
        ctx.save();
        ctx.globalAlpha = isSel || isHov ? 1 : isKeep ? 0.96 : 0.24;
        const r = nd.sr;
        if (nd.slot === 0) {
          // 우체국 기준 종형: 금색 외곽 사각 프레임 + 적색 중심 코어
          ctx.fillStyle = th.panelT;
          ctx.fillRect(nd.sx - r - 3, nd.sy - r - 3, (r + 3) * 2, (r + 3) * 2);
          ctx.lineWidth = isSel || isHov ? 2.4 : 2;
          ctx.strokeStyle = isSel ? th.red : th.goldLine;
          ctx.strokeRect(nd.sx - r - 3, nd.sy - r - 3, (r + 3) * 2, (r + 3) * 2);
          ctx.fillStyle = isSel ? th.redHi : th.gold;
          ctx.fillRect(nd.sx - r + 1, nd.sy - r + 1, (r - 1) * 2, (r - 1) * 2);
          ctx.fillStyle = th.red;
          ctx.fillRect(nd.sx - 3.5, nd.sy - 3.5, 7, 7);
        } else {
          ctx.fillStyle = isSel ? th.red : th.panelT;
          ctx.fillRect(nd.sx - r, nd.sy - r, r * 2, r * 2);
          ctx.lineWidth = isSel || isHov ? 2.2 : 1.5;
          ctx.strokeStyle = isSel || isHov ? th.red : (nd.sec === 'life' ? th.ink0 : th.slateSolid);
          ctx.strokeRect(nd.sx - r, nd.sy - r, r * 2, r * 2);
          ctx.fillStyle = isSel ? '#FFFFFF' : (nd.sec === 'life' ? th.ink0 : th.slate);
          ctx.fillRect(nd.sx - 3, nd.sy - 3, 6, 6);
        }
        ctx.restore();
      } else {
        // L3 노드: 대분류 다이아몬드 허브 또는 실제 특약/급부 노드
        const isSel = (nd.ni != null && state.selNode === nd.ni) || (nd.kind === 'hub' && state.filter === 'dom:' + nd.dom);
        const isHov = tensor.hover && ((nd.kind === 'hub' && tensor.hover.kind === 'l3Hub' && tensor.hover.dom === nd.dom)
          || (nd.ni != null && tensor.hover.kind === 'l3Node' && tensor.hover.ni === nd.ni)
          || (nd.kind === 'more' && tensor.hover.kind === 'l3More' && tensor.hover.id === nd.id));
        const isKeep = fc.mode === 'none' || fc.keepL3.has(nd.id);
        ctx.save();
        ctx.globalAlpha = isSel || isHov ? 1 : isKeep ? 0.96 : 0.24;
        const r = nd.sr;
        if (nd.kind === 'hub') {
          ctx.beginPath();
          ctx.moveTo(nd.sx, nd.sy - r);
          ctx.lineTo(nd.sx + r, nd.sy);
          ctx.lineTo(nd.sx, nd.sy + r);
          ctx.lineTo(nd.sx - r, nd.sy);
          ctx.closePath();
          ctx.fillStyle = isSel ? th.red : th.panelT;
          ctx.fill();
          ctx.lineWidth = isSel || isHov ? 2.2 : 1.6;
          ctx.strokeStyle = isSel || isHov ? th.red : th.ink0;
          ctx.stroke();
        } else if (nd.kind === 'rider') {
          ctx.fillStyle = isSel ? th.red : th.panelT;
          ctx.fillRect(nd.sx - r, nd.sy - r, r * 2, r * 2);
          ctx.lineWidth = isSel || isHov ? 2.2 : (nd.slot === 0 ? 2.0 : 1.3);
          ctx.strokeStyle = isSel || isHov ? th.red : (nd.slot === 0 ? th.goldLine : th.ink0);
          ctx.strokeRect(nd.sx - r, nd.sy - r, r * 2, r * 2);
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

    // 4. 점등 광섬유 다발(L1 => L2 => L3) 및 L2 담보 관계 점선 아치, 시냅스 광자 펄스
    ctx.save();
    activeL12.forEach(fb => {
      const isEdgeSel = state.selEdge === 'e:' + fb.eIdx;
      const isOurs = fb.slot === 0;
      ctx.beginPath();
      ctx.moveTo(fb.s0.sx, fb.s0.sy);
      ctx.bezierCurveTo(fb.sc1.sx, fb.sc1.sy, fb.sc2.sx, fb.sc2.sy, fb.s3.sx, fb.s3.sy);
      ctx.lineWidth = isEdgeSel ? 3.0 : isOurs ? 2.3 : 1.7;
      ctx.strokeStyle = isEdgeSel ? th.redHi : isOurs ? th.goldLine : (fb.role === 'red' ? th.red : th.ink0);
      ctx.globalAlpha = 0.90;
      ctx.stroke();
    });

    activeL23.forEach(fb => {
      const isEdgeSel = fb.eIdx >= 0 && state.selEdge === 'e:' + fb.eIdx;
      ctx.beginPath();
      ctx.moveTo(fb.s0.sx, fb.s0.sy);
      ctx.bezierCurveTo(fb.sc1.sx, fb.sc1.sy, fb.sc2.sx, fb.sc2.sy, fb.s3.sx, fb.s3.sy);
      ctx.setLineDash(fb.dashed ? [4, 3] : []);
      ctx.lineWidth = isEdgeSel ? 3.0 : (fb.slot === 0 ? 2.3 : 1.65);
      ctx.strokeStyle = isEdgeSel ? th.redHi : (fb.slot === 0 ? th.goldLine : (fb.role === 'red' ? th.red : th.ink0));
      ctx.globalAlpha = 0.90;
      ctx.stroke();
      ctx.setLineDash([]);
    });

    // L3 내부 특약 -> 급부 연결 곡선
    lay.l3Intra.forEach(ed => {
      const s0 = prj.proj(ed.p0[0], ed.p0[1], ed.p0[2]);
      const s3 = prj.proj(ed.p3[0], ed.p3[1], ed.p3[2]);
      const mid = prj.proj(ed.p0[0] + 10, (ed.p0[1] + ed.p3[1]) * 0.5, (ed.p0[2] + ed.p3[2]) * 0.5);
      ed.s0 = s0; ed.sm = mid; ed.s3 = s3;
      const isAct = fc.mode !== 'l3child' || ed.ri === fc.focusL3Ni || ed.bi === fc.focusL3Ni;
      ctx.beginPath();
      ctx.moveTo(s0.sx, s0.sy);
      ctx.quadraticCurveTo(mid.sx, mid.sy, s3.sx, s3.sy);
      ctx.setLineDash(ed.rec ? [3, 2.5] : []);
      ctx.lineWidth = isAct ? 1.6 : 1.0;
      ctx.strokeStyle = ed.slot === 0 ? th.goldLine : th.ink1;
      ctx.globalAlpha = isAct ? 0.88 : 0.22;
      ctx.stroke();
      ctx.setLineDash([]);
    });

    // L2 담보 관계(포함/통합) 점선 아치 곡선
    const relArcs = [];
    if (fc.focusStd != null) {
      const seenRel = new Set();
      netRelEdges(g, lay.sc, fc.focusStd).forEach(({ e }) => { seenRel.add(e.i); relArcs.push(e); });
      evidenceEdges(g, lay.sc, lay.jd, fc.focusStd).forEach(e => { if (!seenRel.has(e.i)) { seenRel.add(e.i); relArcs.push(e); } });
    }
    tensor.lastRelArcs = [];
    relArcs.forEach(e => {
      const a = lay.l2BySi.get(e.s), b = lay.l2BySi.get(e.t);
      if (!a || !b) return;
      const archX = (Math.max(a._pH, b._pH) + 34) * (1 - prj.frontness * 0.55);
      const s0 = prj.proj(a._pH, a._y3, a._z3);
      const s3 = prj.proj(b._pH, b._y3, b._z3);
      const sc1 = prj.proj(archX, lerp(a._y3, b._y3, 0.33), lerp(a._z3, b._z3, 0.33));
      const sc2 = prj.proj(archX, lerp(a._y3, b._y3, 0.67), lerp(a._z3, b._z3, 0.67));
      const isUni = e.p['관계'] === '통합';
      ctx.beginPath();
      ctx.moveTo(s0.sx, s0.sy);
      ctx.bezierCurveTo(sc1.sx, sc1.sy, sc2.sx, sc2.sy, s3.sx, s3.sy);
      ctx.setLineDash(isUni ? [2, 3.5] : [6, 3.5]);
      ctx.lineWidth = state.selEdge === 'e:' + e.i ? 2.8 : 1.9;
      ctx.strokeStyle = state.selEdge === 'e:' + e.i ? th.red : th.ink0;
      ctx.globalAlpha = 0.95;
      ctx.stroke();
      ctx.setLineDash([]);
      tensor.lastRelArcs.push({ eIdx: e.i, s0, sc1, sc2, s3 });
    });

    // 시냅스 광자 펄스(애니메이션 켬 상태 + 활성 광섬유 존재 시)
    const motionMode = document.documentElement.dataset.motion || 'on';
    if (motionMode === 'on' && (activeL12.length || activeL23.length) && (lay.activeStd != null || state.selNode != null || tensor.hover)) {
      const tNow = now || performance.now();
      activeL12.slice(0, 24).forEach((fb, idx) => {
        const u = ((tNow * 0.00052) + idx * 0.13) % 1;
        const [px, py] = cubicAt2D(fb.s0, fb.sc1, fb.sc2, fb.s3, u);
        ctx.beginPath();
        ctx.arc(px, py, 2.5, 0, Math.PI * 2);
        ctx.fillStyle = fb.slot === 0 ? th.gold : th.redHi;
        ctx.globalAlpha = 0.95;
        ctx.fill();
      });
      activeL23.slice(0, 24).forEach((fb, idx) => {
        const u = ((tNow * 0.00052) + 0.45 + idx * 0.11) % 1;
        const [px, py] = cubicAt2D(fb.s0, fb.sc1, fb.sc2, fb.s3, u);
        ctx.beginPath();
        ctx.arc(px, py, 2.4, 0, Math.PI * 2);
        ctx.fillStyle = fb.slot === 0 ? th.gold : th.redHi;
        ctx.globalAlpha = 0.95;
        ctx.fill();
      });
    }
    ctx.restore();

    // 키보드 커서 표시
    if (tensor.kbCursor) {
      const kn = findNodeByCursor(lay, tensor.kbCursor);
      if (kn) {
        ctx.save();
        ctx.strokeStyle = th.ink0;
        ctx.lineWidth = 2;
        ctx.setLineDash([3, 2]);
        ctx.strokeRect(kn.sx - kn.sr - 5, kn.sy - kn.sr - 5, (kn.sr + 5) * 2, (kn.sr + 5) * 2);
        ctx.restore();
      }
    }

    // 5. 수평 정방향 한글 라벨 + 프로스티드 직각 백플레이트 + boxOv 충돌 회피 우선순위
    const placed = [];
    const drawnLabels = [];
    const drawnHeaders = [];
    const nodeObs = [];
    lay.l1.forEach(n => nodeObs.push({ key: 'l1:' + n.id, box: [n.sx - n.sr - 1, n.sy - n.sr - 1, n.sx + n.sr + 1, n.sy + n.sr + 1] }));
    lay.l2.forEach(n => {
      if (fc.mode === 'none' || fc.keepL2.has(n.si)) {
        const tx0 = Math.min(n.sx, n.tipX ?? n.sx) - n.sr;
        const ty0 = Math.min(n.sy, n.tipY ?? n.sy) - n.sr;
        const tx1 = Math.max(n.sx, n.tipX ?? n.sx) + n.sr;
        const ty1 = Math.max(n.sy, n.tipY ?? n.sy) + n.sr;
        nodeObs.push({ key: 'l2:' + n.id, box: [tx0, ty0, tx1, ty1] });
      }
    });
    lay.l3.forEach(n => nodeObs.push({ key: 'l3:' + n.id, box: [n.sx - n.sr - 1, n.sy - n.sr - 1, n.sx + n.sr + 1, n.sy + n.sr + 1] }));

    const pushLabel = (type, forId, lines, cands, ownKey, styleOpts = {}, headerMeta = null) => {
      const b = tryPlaceCanvasLabel(placed, nodeObs, W, H, cands, ownKey);
      if (!b) return null;
      drawBackplateLabel(ctx, b, lines, th, styleOpts);
      const rec = { type, for: forId, text: lines.join(' | '), box: b.map(f1), fs: NET_FS };
      if (headerMeta) Object.assign(rec, headerMeta);
      drawnLabels.push(rec);
      if (headerMeta) drawnHeaders.push(rec);
      return b;
    };

    // 우선순위 1: 선택된 노드 및 호버된 노드 라벨
    if (lay.activeStd != null) {
      const nd = lay.l2BySi.get(lay.activeStd);
      if (nd) {
        const lines = [nd.name, `${nd.dom} / ${nd.btype}`];
        const w = Math.max(textW(lines[0], 600), textW(lines[1], 400)) + 14, h = 36;
        pushLabel('std', nd.id, lines, candsAroundPoint(nd.tipX, nd.tipY, nd.sr, w, h, 'top'), 'l2:' + nd.id, { sel: state.selNode == null, accent: true });
      }
    }
    if (state.selNode != null) {
      const l1Hit = lay.l1.find(n => n.vi === state.selNode);
      if (l1Hit) {
        const lines = [l1Hit.org, `${l1Hit.shortVar} (${fmt(l1Hit.heldCount)})`];
        const w = Math.max(textW(lines[0], 600), textW(lines[1], 400)) + 16, h = 36;
        pushLabel('l1', l1Hit.id, lines, candsAroundPoint(l1Hit.sx, l1Hit.sy, l1Hit.sr, w, h, 'left'), 'l1:' + l1Hit.id, { sel: true, leftBar: l1Hit.slot === 0 ? th.gold : th.red });
      }
      const l3Hit = lay.l3.find(n => n.ni === state.selNode);
      if (l3Hit) {
        const lines = [l3Hit.name, l3Hit.org];
        const w = Math.max(textW(lines[0], 600), textW(lines[1], 400)) + 14, h = 36;
        pushLabel('l3', l3Hit.id, lines, candsAroundPoint(l3Hit.sx, l3Hit.sy, l3Hit.sr, w, h, 'right'), 'l3:' + l3Hit.id, { sel: true });
      }
    }
    if (tensor.hover && tensor.hover.kind === 'std' && tensor.hover.si !== lay.activeStd) {
      const nd = lay.l2BySi.get(tensor.hover.si);
      if (nd) {
        const lines = [nd.name];
        const w = textW(lines[0], 600) + 12, h = 20;
        pushLabel('std', nd.id, lines, candsAroundPoint(nd.tipX, nd.tipY, nd.sr, w, h, 'top'), 'l2:' + nd.id, { accent: true }, { hoverOnly: true });
      }
    }

    // 우선순위 2: L1 회사/종형 노드 라벨(누가 보유했는지 항상 최우선 노출)
    const denseL1 = lay.l1.length > 9;
    lay.l1.forEach(nd => {
      if (state.selNode === nd.vi) return;
      const lines = nd.slot === 0
        ? [`${nd.org}(기준)`, `${nd.shortVar}, ${fmt(nd.heldCount)}`]
        : denseL1
          ? [`${nd.org} (${fmt(nd.heldCount)})`]
          : [nd.org, `${nd.shortVar}, ${fmt(nd.heldCount)}`];
      const w = Math.max(...lines.map((s, i) => textW(s, i === 0 ? 600 : 400))) + 15;
      const h = lines.length === 1 ? 20 : 36;
      pushLabel('l1', nd.id, lines, candsAroundPoint(nd.sx, nd.sy, nd.sr, w, h, 'left'), 'l1:' + nd.id, {
        leftBar: nd.slot === 0 ? th.gold : (nd.sec === 'life' ? th.ink0 : th.slate),
        gold: nd.slot === 0,
      });
    });

    // 우선순위 3: 슬래브 상단 레이어 배지 + L2 5대 보장 대분류 행 헤더 & 5대 급부유형 열 헤더
    ['L1', 'L2', 'L3'].forEach(sid => {
      const sm = slabMeta[sid];
      if (!sm || !sm.headAnchor) return;
      const tx = sm.titleTx;
      const w = textW(tx, 600) + 12, h = 20;
      const ax = Math.max(6, Math.min(W - 6 - w, sm.headAnchor.sx - w / 2));
      const lift = sid === 'L2' ? 24 : 8;
      const ay = Math.max(4, sm.headAnchor.sy - h - lift);
      pushLabel('layer', sid, [tx], [[ax, ay, ax + w, ay + h], [ax, Math.max(4, ay - 16), ax + w, Math.max(4, ay - 16) + h]], 'slab:' + sid, { align: 'center', accent: sid === 'L2' }, { headerKind: 'layer' });
    });

    const showColHeaders = Math.abs(Math.cos(cam.yaw)) > 0.42;
    if (showColHeaders) {
      for (let col = 0; col < 5; col++) {
        const cz = lay.colBounds[col][2];
        const p = prj.proj(0, -L2_HALF_Y - 12, cz);
        const tx = lay.colNames[col];
        const w = textW(tx, 600) + 10, h = 20;
        pushLabel('colHead', 'COL:' + col, [tx], [
          [p.sx - w / 2, p.sy - h - 2, p.sx + w / 2, p.sy - 2],
          [p.sx - w / 2, p.sy - h - 14, p.sx + w / 2, p.sy - 14],
        ], 'col:' + col, { align: 'center' }, { headerKind: 'col', col });
      }
    }

    for (let r = 0; r < 5; r++) {
      const ry = lay.rowBounds[r][2];
      const p = prj.proj(0, ry, -L2_HALF_Z - 10);
      const d = lay.doms[r];
      const w = textW(d, 600) + 12, h = 20;
      const isDomOn = state.filter === 'dom:' + d;
      pushLabel('rowHead', 'DOM:' + d, [d], [
        [p.sx - w - 4, p.sy - h / 2, p.sx - 4, p.sy + h / 2],
        [p.sx - w / 2, p.sy - h - 4, p.sx + w / 2, p.sy - 4],
      ], 'row:' + r, { align: 'center', sel: isDomOn, accent: true }, { headerKind: 'row', dom: d });
    }

    // 우선순위 4: L3 허브/특약 계보 라벨

    lay.l3.forEach(nd => {
      if (nd.ni != null && state.selNode === nd.ni) return;
      if (nd.kind === 'hub') {
        const isDomOn = state.filter === 'dom:' + nd.dom;
        const lines = [nd.name, nd.sub];
        const w = Math.max(textW(lines[0], 600), textW(lines[1], 400)) + 12, h = 36;
        pushLabel('l3Hub', nd.id, lines, candsAroundPoint(nd.sx, nd.sy, nd.sr, w, h, 'right'), 'l3:' + nd.id, { sel: isDomOn, accent: true });
      } else if (nd.kind === 'rider') {
        const tx = nd.firstInOrg ? `${nd.org}: ${nd.name}` : nd.name;
        const w = textW(tx, 600) + 12, h = 20;
        pushLabel('l3Rider', nd.id, [tx], candsAroundPoint(nd.sx, nd.sy, nd.sr, w, h, 'left'), 'l3:' + nd.id, { gold: nd.slot === 0 });
      } else if (nd.kind === 'ben') {
        const w = textW(nd.name, 400) + 12, h = 20;
        pushLabel('l3Ben', nd.id, [nd.name], candsAroundPoint(nd.sx, nd.sy, nd.sr, w, h, 'right'), 'l3:' + nd.id, { bold: false, dashed: nd.rec });
      } else {
        const w = textW(nd.name, 600) + 12, h = 20;
        pushLabel('l3More', nd.id, [nd.name], candsAroundPoint(nd.sx, nd.sy, 16, w, h, 'right'), 'l3:' + nd.id, { dashed: true });
      }
    });

    // 우선순위 4: 필터 일치 담보 -> 우체국 단독/타사만 보유 기회 담보 -> 일반 담보
    const stdLabelPool = lay.l2.filter(nd => nd.si !== lay.activeStd && !(tensor.hover && tensor.hover.kind === 'std' && tensor.hover.si === nd.si));
    if (fc.mode === 'flt' && fc.flt) {
      // 필터 활성 시 일치하는 담보만 우선 노출
      stdLabelPool.filter(nd => fc.flt.has(nd.si)).sort((a, b) => b.prismH - a.prismH || a.si - b.si).forEach(nd => {
        const w = textW(nd.name, 600) + 12, h = 20;
        pushLabel('std', nd.id, [nd.name], candsAroundPoint(nd.tipX, nd.tipY, nd.sr, w, h, 'top'), 'l2:' + nd.id, { accent: true, gold: nd.role === 'gold', dashed: nd.cls === 'peer' });
      });
    } else if (fc.mode === 'std' || fc.mode === 'l1' || fc.mode === 'dom') {
      stdLabelPool.filter(nd => fc.keepL2.has(nd.si)).sort((a, b) => b.prismH - a.prismH || a.si - b.si).forEach(nd => {
        const w = textW(nd.name, 600) + 12, h = 20;
        pushLabel('std', nd.id, [nd.name], candsAroundPoint(nd.tipX, nd.tipY, nd.sr, w, h, 'top'), 'l2:' + nd.id, { gold: nd.role === 'gold', dashed: nd.cls === 'peer' });
      });
    } else {
      const rankStd = nd => (nd.cls === 'only' ? 0 : nd.cls === 'peer' ? 1 : nd.role === 'gold' ? 2 : nd.role === 'worse' ? 3 : 4);
      const maxAutoLabels = prj.frontness > 0.6 || cam.zoom > 1.25 ? 42 : (W >= 900 ? 14 : 8);
      let autoCnt = 0;
      stdLabelPool.slice().sort((a, b) => rankStd(a) - rankStd(b) || b.prismH - a.prismH || a.si - b.si).forEach(nd => {
        if (autoCnt >= maxAutoLabels) return;
        const w = textW(nd.name, nd.cls !== 'shared' ? 600 : 400) + 12, h = 20;
        const hit = pushLabel('std', nd.id, [nd.name], candsAroundPoint(nd.tipX, nd.tipY, nd.sr, w, h, 'top'), 'l2:' + nd.id, {
          bold: nd.cls !== 'shared',
          gold: nd.role === 'gold',
          dashed: nd.cls === 'peer',
        });
        if (hit) autoCnt++;
      });
    }

    tensor.lastDrawnLabels = drawnLabels;
    tensor.lastDrawnHeaders = drawnHeaders;
  }

  // 트윈 및 펄스 루프 스케줄러
  function scheduleTensorTick(kickPulse) {
    if (kickPulse) tensor.pulseUntil = performance.now() + 8000;
    if (tensor.raf) return;
    const step = now => {
      tensor.raf = 0;
      if (App.state.tab !== 'graph' || state.preset !== 'cover' || !tensor.canvas || !tensor.canvas.isConnected) return;
      const motion = document.documentElement.dataset.motion || 'on';
      const k = motion === 'off' ? 1 : (motion === 'calm' ? 0.34 : 0.22);

      let moving = false;
      const stepParam = (cur, tgt, eps) => {
        if (Math.abs(tgt - cur) <= eps) return tgt;
        moving = true;
        return cur + (tgt - cur) * k;
      };
      cam.yaw = stepParam(cam.yaw, cam.targetYaw, 0.0008);
      cam.pitch = stepParam(cam.pitch, cam.targetPitch, 0.0008);
      cam.zoom = stepParam(cam.zoom, cam.targetZoom, 0.001);
      cam.panX = stepParam(cam.panX, cam.targetPanX, 0.2);
      cam.panY = stepParam(cam.panY, cam.targetPanY, 0.2);
      cam.beta = stepParam(cam.beta, cam.targetBeta, 0.004);

      if (tensor.prevPos && tensor.morphDur > 0 && now - tensor.morphStart < tensor.morphDur) moving = true;
      const pulsing = motion === 'on' && now < tensor.pulseUntil && (state.selStd != null || state.selNode != null || tensor.hover != null);

      drawTensorFrame(now);
      if (moving || pulsing) tensor.raf = requestAnimationFrame(step);
    };
    tensor.raf = requestAnimationFrame(step);
  }

  function setCamPreset(modeName) {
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
      drawTensorFrame(performance.now());
      return;
    }
    syncCamBar();
    scheduleTensorTick(true);
  }

  function setBundleMode(bm) {
    cam.bundleMode = bm === 'curve' ? 'curve' : 'bundle';
    cam.targetBeta = cam.bundleMode === 'bundle' ? 0.80 : 0.0;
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

  // 3D 캔버스 히트 테스트(그려진 라벨 상자 -> 전방 노드 -> 활성 곡선)
  function tensorHitAt(x, y) {
    const lay = tensor.lay;
    if (!lay) return null;

    // 1. 노드 및 프리즘 정밀 직격 히트 우선(라벨 상자가 옆 프리즘 위를 스쳐도 직격 클릭 보장)
    let direct = null, directScore = Infinity;
    lay.l2.forEach(nd => {
      const dTip = Math.hypot(x - (nd.tipX ?? nd.sx), y - (nd.tipY ?? nd.sy));
      const dMid = Math.hypot(x - nd.sx, y - nd.sy);
      const d = Math.min(dTip, dMid);
      if (d <= Math.max(nd.sr + 1.5, 7.5)) {
        const sc2 = d + (nd.rz || 0) * 0.002;
        if (sc2 < directScore) { directScore = sc2; direct = { kind: 'std', si: nd.si, id: nd.id }; }
      }
    });
    lay.l1.forEach(nd => {
      const d = Math.hypot(x - nd.sx, y - nd.sy);
      if (d <= nd.sr + 2 && d < directScore) {
        directScore = d;
        direct = { kind: 'l1', slot: nd.slot, vi: nd.vi, id: nd.id };
      }
    });
    lay.l3.forEach(nd => {
      const d = Math.hypot(x - nd.sx, y - nd.sy);
      if (d <= (nd.kind === 'more' ? 14 : nd.sr + 2) && d < directScore) {
        directScore = d;
        if (nd.kind === 'hub') direct = { kind: 'l3Hub', dom: nd.dom, id: nd.id };
        else if (nd.kind === 'more') direct = { kind: 'l3More', id: nd.id, vi: nd.vi };
        else direct = { kind: 'l3Node', ni: nd.ni, id: nd.id };
      }
    });
    if (direct) return direct;

    // 2. 클릭 가능한 라벨 상자 확인(일시 호버 라벨은 인접 프리즘 조준을 가리지 않도록 제외)
    for (let i = tensor.lastDrawnLabels.length - 1; i >= 0; i--) {
      const lb = tensor.lastDrawnLabels[i];
      if (lb.hoverOnly) continue;
      const b = lb.box;
      if (x < b[0] || x > b[2] || y < b[1] || y > b[3]) continue;
      if (lb.type === 'std') {
        const si = ensureGraph().byId.get(lb.for);
        if (si != null) return { kind: 'std', si, id: lb.for };
      } else if (lb.type === 'l1') {
        const hit = lay.l1.find(n => n.id === lb.for);
        if (hit) return { kind: 'l1', slot: hit.slot, vi: hit.vi, id: hit.id };
      } else if (lb.type === 'l3Hub') {
        return { kind: 'l3Hub', dom: lb.for.slice(4), id: lb.for };
      } else if (lb.type === 'rowHead' && lb.dom) {
        return { kind: 'domHead', dom: lb.dom, id: lb.for };
      } else if (lb.type === 'l3Rider' || lb.type === 'l3Ben' || lb.type === 'l3') {
        const hit = lay.l3.find(n => n.id === lb.for && n.ni != null);
        if (hit) return { kind: 'l3Node', ni: hit.ni, id: hit.id };
      } else if (lb.type === 'l3More') {
        const hit = lay.l3.find(n => n.id === lb.for);
        if (hit) return { kind: 'l3More', id: hit.id, vi: hit.vi };
      }
    }

    // 3. 투영된 노드 주변 여유 반경 히트
    let best = null, bestScore = Infinity;
    lay.l2.forEach(nd => {
      const dTip = Math.hypot(x - (nd.tipX ?? nd.sx), y - (nd.tipY ?? nd.sy));
      const dMid = Math.hypot(x - nd.sx, y - nd.sy);
      const d = Math.min(dTip, dMid);
      const lim = Math.max(nd.sr + 4, 11);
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
      const lim = nd.kind === 'more' ? 18 : Math.max(nd.sr + 5, 12);
      const d = Math.hypot(x - nd.sx, y - nd.sy);
      if (d <= lim && d < bestScore) {
        bestScore = d;
        if (nd.kind === 'hub') best = { kind: 'l3Hub', dom: nd.dom, id: nd.id };
        else if (nd.kind === 'more') best = { kind: 'l3More', id: nd.id, vi: nd.vi };
        else best = { kind: 'l3Node', ni: nd.ni, id: nd.id };
      }
    });
    if (best) return best;

    // 3. 담보 관계 아치 엣지 히트
    for (const arc of (tensor.lastRelArcs || [])) {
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

  // 네이티브 HUD 툴팁 및 조준선 프록시 연동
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
    let sx = 0, sy = 0, sr = 10, shape = 'rect', title = '', sub = '', chips = null;
    if (h.kind === 'std') {
      const nd = lay.l2BySi.get(h.si);
      if (!nd) return;
      sx = nd.tipX ?? nd.sx; sy = nd.tipY ?? nd.sy; sr = nd.sr;
      title = nd.name;
      const grpName = groupLines(lay.sc, lay.sc.groupMap.get(nd.group))[0];
      const ringTx = nd.nPeer > 3 ? t('grRingTpl', { n: fmt(nd.nPeer), k: fmt(nd.kp) }) : '';
      sub = [nd.dom, nd.btype, grpName, ringTx].concat(markLines(g, c, lay.sc, lay.jd.per, nd.si)).filter(Boolean).join(' / ');
      const vc = verdictChips(lay.jd.per, nd.si);
      if (vc.length) chips = vc.slice(0, 3);
    } else if (h.kind === 'l1') {
      const nd = lay.l1BySlot.get(h.slot);
      if (!nd) return;
      sx = nd.sx; sy = nd.sy; sr = nd.sr + 2;
      title = nd.varName;
      sub = [nd.org, t('grAnchorHeldTpl', { n: fmt(nd.heldCount) })].filter(Boolean).join(' / ');
    } else if (h.kind === 'l3Hub' || h.kind === 'domHead') {
      const hub = lay.l3.find(n => n.kind === 'hub' && n.dom === h.dom);
      const lb = tensor.lastDrawnHeaders.find(x => x.dom === h.dom);
      if (h.kind === 'domHead' && lb) {
        sx = (lb.box[0] + lb.box[2]) * 0.5; sy = (lb.box[1] + lb.box[3]) * 0.5; sr = 12;
      } else if (hub) {
        sx = hub.sx; sy = hub.sy; sr = hub.sr + 2;
      } else return;
      title = h.dom;
      sub = [hub ? hub.sub : '', t('grHubTip')].filter(Boolean).join(' / ');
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
      sx = nd.sx; sy = nd.sy; sr = 14;
      title = nd.name;
      sub = t('grExpSumTip');
    } else if (h.kind === 'edge' && h.key && h.key.startsWith('e:')) {
      const e = g.E[+h.key.slice(2)];
      if (!e) return;
      const arc = (tensor.lastRelArcs || []).find(a => a.eIdx === e.i);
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

  function activateTensorHit(h) {
    const g = ensureGraph();
    if (!h) {
      if (App.state.sel.graph != null || state.selStd != null || state.selNode != null || state.selEdge != null) {
        App.unselect({ restoreFocus: false });
      }
      return;
    }
    if (h.kind === 'std') {
      if (state.selStd === h.si && state.selNode == null && App.state.sel.graph === 'n:' + g.N[h.si].id) {
        App.unselect({ restoreFocus: false });
        return;
      }
      netSelectStd(h.si);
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
      App.select('n:' + g.N[h.vi].id, { animate: true, focus: false });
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
      if (state.selNode === h.ni && App.state.sel.graph === 'n:' + g.N[h.ni].id) {
        // 재클릭 시 상위 표준담보로 복귀하거나 선택 해제
        if (keepStd != null) netSelectStd(keepStd);
        else App.unselect({ restoreFocus: false });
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
      App.select('n:' + g.N[h.ni].id, { animate: true, focus: false });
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
      App.select('edge:' + h.key, { animate: true, focus: false });
    }
  }

  function bindTensorCanvasEvents(canvas) {
    if (!canvas || canvas.dataset.grBound) return;
    canvas.dataset.grBound = '1';

    canvas.addEventListener('pointerdown', e => {
      if (e.button !== 0 && e.button !== 1) return;
      tensor.drag = {
        id: e.pointerId,
        startX: e.clientX,
        startY: e.clientY,
        yaw0: cam.targetYaw,
        pitch0: cam.targetPitch,
        panX0: cam.targetPanX,
        panY0: cam.targetPanY,
        panMode: e.shiftKey || e.button === 1,
        moved: false,
      };
      try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* */ }
    });

    canvas.addEventListener('pointermove', e => {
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
          if (tensor.drag.panMode) {
            cam.targetPanX = Math.max(-280, Math.min(280, tensor.drag.panX0 + dx));
            cam.targetPanY = Math.max(-220, Math.min(220, tensor.drag.panY0 + dy));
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
      if (!tensor.drag || tensor.drag.id !== e.pointerId) return;
      const wasMoved = tensor.drag.moved;
      tensor.drag = null;
      canvas.style.cursor = tensor.hover ? 'pointer' : 'grab';
      if (wasMoved) {
        tensor.suppressClick = true;
        setTimeout(() => { tensor.suppressClick = false; }, 60);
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
      activateTensorHit(h);
    });

    canvas.addEventListener('dblclick', e => {
      e.stopPropagation();
      e.preventDefault();
      setCamPreset(cam.mode === 'front' ? 'iso' : 'front');
    });

    canvas.addEventListener('wheel', e => {
      e.preventDefault();
      const factor = Math.exp(-e.deltaY * 0.0011);
      cam.targetZoom = Math.max(0.58, Math.min(2.45, cam.targetZoom * factor));
      if ((document.documentElement.dataset.motion || 'on') === 'off') {
        cam.zoom = cam.targetZoom;
        drawTensorFrame(performance.now());
      } else {
        scheduleTensorTick(false);
      }
    }, { passive: false });

    canvas.addEventListener('keydown', e => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === '1') { e.preventDefault(); setCamPreset('iso'); return; }
      if (e.key === '2') { e.preventDefault(); setCamPreset('front'); return; }
      if (e.key === '3') { e.preventDefault(); setCamPreset('side'); return; }
      if (e.key === '0') { e.preventDefault(); setCamPreset('reset'); return; }
      if (e.key === '+' || e.key === '=') {
        e.preventDefault();
        cam.targetZoom = Math.min(2.45, cam.targetZoom * 1.15);
        scheduleTensorTick(false);
        return;
      }
      if (e.key === '-' || e.key === '_') {
        e.preventDefault();
        cam.targetZoom = Math.max(0.58, cam.targetZoom / 1.15);
        scheduleTensorTick(false);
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
    const cs = getComputedStyle(zc);
    const W = Math.floor(host.clientWidth);
    const H = Math.floor(zc.getBoundingClientRect().bottom - parseFloat(cs.paddingBottom) - host.getBoundingClientRect().top);
    return [W, H];
  }

  function rebuildTensor(withMorph) {
    if (!tensor.canvas || !tensor.ctx2d) return;
    const prevMap = new Map();
    if (withMorph && tensor.lay && moveDur() > 0) {
      tensor.lay.l2.forEach(nd => prevMap.set(nd.id, { y3: nd._y3 ?? nd.y3, z3: nd._z3 ?? nd.z3, prismH: nd.prismH }));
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
    drawTensorFrame(performance.now());
    if (tensor.morphDur > 0 || state.selStd != null || state.selNode != null) {
      scheduleTensorTick(state.selStd != null || state.selNode != null);
    }
    syncLegend();
    syncFilterDefaultPanel();
  }

  function rerenderNet(g, c) {
    const isNarrow = innerWidth < 1000;
    if (isNarrow) {
      cancelTensorRaf();
      tensor.lay = null;
      lastCenterEl.innerHTML = `<div class="gr-wrap" id="gr-stage-root">${trailNavHTML()}<div class="gr-nl">${netNarrowHTML(g, c)}</div></div>`;
      syncLeftActive();
      return;
    }
    let stage = lastCenterEl.querySelector('#gr-stage-root');
    let host = lastCenterEl.querySelector('#gr-net');
    let canvas = lastCenterEl.querySelector('#gr-tensor-canvas');
    if (!stage || !host || !canvas || !lastCenterEl.querySelector('#gr-cam-bar')) {
      lastCenterEl.innerHTML = `<div class="gr-wrap" id="gr-stage-root">${trailNavHTML()}${camBarHTML()}<div class="gr-net live" id="gr-net"><canvas class="gr-tensor-canvas" id="gr-tensor-canvas" tabindex="0" aria-label="${esc(t('grNetAria'))}"></canvas><div class="gr-canvas-proxy" id="gr-canvas-proxy" aria-hidden="true"></div></div></div>`;
      host = lastCenterEl.querySelector('#gr-net');
      canvas = lastCenterEl.querySelector('#gr-tensor-canvas');
    } else {
      const nav = stage.querySelector(':scope > .gr-trail');
      if (nav) nav.outerHTML = trailNavHTML();
      host.classList.add('live');
      host.classList.remove('is-scroll');
      syncCamBar();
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

    bindTensorCanvasEvents(canvas);
    syncLeftActive();
    const hadPrevScene = !!(tensor.lay && tensor.lay.sc.sig !== sceneOf(g, c).sig);
    rebuildTensor(hadPrevScene);
    if (document.fonts && document.fonts.status !== 'loaded') {
      document.fonts.ready.then(() => {
        if (App.state.tab === 'graph' && state.preset === 'cover') {
          lineMetrics = null;
          drawTensorFrame(performance.now());
        }
      });
    }
  }

  // 측정 및 검증 훅(graph_check.py 동기화)
  App.graphDebugState = () => {
    const g = ensureGraph();
    const c = App.ctx();
    if (state.preset !== 'cover' || !tensor.lay || !tensor.canvas) {
      return { preset: state.preset, ready: false };
    }
    // 즉시 동기 투영 보장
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
        bundleMode: cam.bundleMode,
        beta: +cam.beta.toFixed(3),
      },
      l1: lay.l1.map(n => ({
        id: n.id, vi: n.vi, slot: n.slot, code: n.code, sec: n.sec, org: n.org, name: n.varName,
        heldCount: n.heldCount, x3: f1(n.x3), y3: f1(n.y3), z3: f1(n.z3),
        sx: f1(n.sx), sy: f1(n.sy), sr: f1(n.sr),
        keep: fc.mode === 'none' || fc.keepL1.has(n.slot),
      })),
      l2: lay.l2.map(n => ({
        id: n.id, si: n.si, name: n.name, dom: n.dom, btype: n.btype, row: n.row, col: n.col,
        cls: n.cls, group: n.group, mark: n.mark, role: n.role, wait: n.wait,
        prismH: f1(n.prismH), kp: n.kp, nPeer: n.nPeer, hits: n.hits,
        x3: 0, y3: f1(n.y3), z3: f1(n.z3),
        sx: f1(n.sx), sy: f1(n.sy), tipX: f1(n.tipX), tipY: f1(n.tipY), sr: f1(n.sr),
        on: !!(fc.flt && fc.flt.has(n.si)),
        keep: fc.mode === 'none' || fc.keepL2.has(n.si),
      })),
      l3Mode: lay.l3Mode,
      l3: lay.l3.map(n => ({
        id: n.id, kind: n.kind, ni: n.ni ?? null, vi: n.vi ?? null, slot: n.slot ?? null,
        org: n.org || '', dom: n.dom || '', name: n.name, fullName: n.fullName || n.name,
        rCount: n.rCount ?? null, bCount: n.bCount ?? null, moreCount: n.moreCount ?? null,
        x3: f1(n.x3), y3: f1(n.y3), z3: f1(n.z3), sx: f1(n.sx), sy: f1(n.sy), sr: f1(n.sr),
      })),
      fibers: {
        l12: lay.fibersL12.length,
        l23: lay.fibersL23.length,
        l3Intra: lay.l3Intra.length,
        relArcs: (tensor.lastRelArcs || []).length,
      },
      relArcPairs: (tensor.lastRelArcs || []).map(a => [g.N[g.E[a.eIdx].s].id, g.N[g.E[a.eIdx].t].id]),
      morphing: !!(tensor.morphDur > 0 && (performance.now() - tensor.morphStart) < tensor.morphDur),
      camTweening: !!tensor.camTween,
      labels: tensor.lastDrawnLabels,
      headers: tensor.lastDrawnHeaders,
      flt: fltBtns,
      sel: {
        selStd: state.selStd,
        selNode: state.selNode,
        selEdge: state.selEdge,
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
    if (!opts.noPanel) App.select('n:' + g.N[si].id, { animate: true, focus: false });
  }

  function netOpenVariant(vi) {
    openAlt('variant', vi, null);
  }

  function refreshTrail() {
    const nav = lastCenterEl && lastCenterEl.querySelector('#gr-stage-root > .gr-trail');
    if (nav) nav.outerHTML = trailNavHTML();
    if (App.state.tab === 'graph' && App.syncPath) App.syncPath();
  }

  // 1,000px 미만 모바일 카드 목록(기존 구조 유지 및 보강)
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
    const btype = btypeNames()[it.col];
    const marks = markLines(g, c, sc, jdAll.per, si);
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
          return `<li><button type="button" class="cv-lk" data-gr-l3-pick="${b.b}">${esc(g.N[b.b].l)}</button><span class="note"> ${esc([role ? App.label(role) : '', st, ext].filter(Boolean).join(', '))}</span></li>`;
        }).join('');
        return `<li><button type="button" class="cv-lk" data-gr-l3-pick="${rc.ri}"><b>${esc(g.N[rc.ri].l)}</b></button><ul class="evl gr-bl">${bens}</ul></li>`;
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
        : pv.map(x => ui.verdict(x.v.kind, `${orgOf((txt.vinfo(x.peer) || {})['기관코드'])}: ${relChipText(x.v)}`, x.v.why)).join('');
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
        const verd = p.cov ? p.cov.pv.filter(x => x.v).map(x => `${orgOf((txt.vinfo(x.peer) || {})['기관코드'])} ${App.cover.chipText(x.v)}`).join(', ') : '';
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
  const MK_RO = 14, MK_RN = 7, MK_RC = 11, MK_MX = 96, MK_MY = 24, MK_CAT_RHO = 0.36, MK_CAT_GAP = 96, MK_U = 0.5;
  const MK_TITLE_N = 12, MK_TITLE_LEN = [16, 10];
  const MK_NONE = { week: 'grNewsNoneWeek', allweek: 'grNewsNoneAllWeek', all: 'grNewsNoneAll' };
  const alt = { lay: null };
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

  // 종형 구성 레이아웃(모든 간선 100% 방사형 계층 곡선 및 대분류 스파인 번들)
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

    const capR = Math.floor(ring.P * 0.36 / VT_GAP), capB = Math.floor(ring.P * 0.63 / VT_GAP);
    let kLim = null;
    const more = new Map();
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

    const PS = ring.P * VT_RHO.s;
    const st = new Map();
    sectors.forEach(({ dom, a, b }) => {
      const mem = stds.filter(s => domOf(g, s) === dom);
      const [px, gp] = pavaSpread(mem.map(s => target.get(s) * PS), a * PS + VT_STD_PAD, b * PS - VT_STD_PAD, VT_STD_GAP);
      const off = zigzag(gp, VT_STD_GAP);
      mem.forEach((s, i) => st.set(s, [px[i] / PS, off ? (i % 2 ? off : -off) : 0]));
    });
    stds = stds.filter(s => st.has(s));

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

    const riderSpine = r => {
      if (lonelySet.has(r)) return lonelySpine;
      const mappedDoms = (g.riderBens.get(r) || []).flatMap(b => stdsOf(b)).map(s => domOf(g, s)).filter(Boolean);
      const primaryDom = mappedDoms[0] || ((g.N[r].p['보장대분류'] || [])[0]) || sectors[0].dom;
      return domMidMap.get(primaryDom) || lonelySpine;
    };

    // 1) 종형 상자 -> 특약: 대분류 스파인 수렴(beta = 0.72) 3차 베지어 곡선
    const BETA_VT = 0.72;
    riders.forEach(r => {
      const nd = nmap.get(r);
      const sp = riderSpine(r);
      const indiv = ring.pt(nd.t, 0.21);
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

    // 5) 담보 관계(표준담보 -> 표준담보): 전부 2차 베지어 곡선 후보만 사용
    const rels = [];
    stds.forEach(s => (g.stdRels.get(s) || []).forEach(x => {
      if (x.dir !== 'out' || !nmap.has(x.other)) return;
      const p = nmap.get(s), q = nmap.get(x.other);
      const p0 = [p.x, p.y], p1 = [q.x, q.y];
      const L = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]) || 1;
      const mx = (p0[0] + p1[0]) / 2, my = (p0[1] + p1[1]) / 2, nxp = -(p1[1] - p0[1]) / L, nyp = (p1[0] - p0[0]) / L;
      const cands = [];
      [0.18, 0.34, 0.48].forEach(k => [1, -1].forEach(sg => {
        const c = [mx + sg * k * L * nxp, my + sg * k * L * nyp];
        cands.push([c, quadPts(p0, c, p1, 12)]);
      }));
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

    const secLines = sectors.map(sc => [ring.pt(sc.a, VT_RHO.b + 0.08), ring.pt(sc.a, 1.0)]);
    const badges = [];
    more.forEach((n, s) => {
      const nd = nmap.get(s);
      if (!nd) return;
      const tx = '+' + fmt(n), w = textW(tx, 600) + 8, h = 16;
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
      const marker = e.k === '결합제약' ? ' marker-end="url(#gr-arrow)"' : '';
      const attrs = `class="gr-e ${cls}" data-gr-ekind="${esc(e.k)}" data-gr-s="${esc(sId)}" data-gr-t="${esc(tId)}"${e.e >= 0 ? ` data-gr-e="${e.e}"` : ''} data-tip-title="${esc(nm)}" data-tip-sub="${esc(`${g.N[e.s].l} -> ${g.N[e.t].l}`)}"${marker}`;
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
        const d = domOf(g, nd.ni), di = doms.indexOf(d);
        fill = ` style="fill:var(--gr-dom-${di < 0 ? 4 : Math.min(di, 4)})"`;
        sub.push(d);
        const bd = lay.badges.find(b => b.s === nd.ni);
        if (bd) sub.push(t('grMoreBenTpl', { n: fmt(bd.n) }));
      }
      parts.push(`<g class="${cls}" transform="translate(${f1(nd.x)} ${f1(nd.y)})" tabindex="-1" role="button" aria-label="${esc(n.l)}" data-gr-fk="v:${esc(n.id)}" data-gr-id="${esc(n.id)}" data-gr-mid="${esc(n.id)}" data-gr-idx="${nd.ni}" data-gr-kind="${KIND_NM[nd.kind]}" data-gr-r="${f1(nd.r)}"${nd.kind === 'r' && n.p['갱신여부'] ? ` data-gr-renew="${esc(n.p['갱신여부'])}"` : ''} data-aim="circle" data-tip-title="${esc(n.l)}" data-tip-sub="${esc(sub.join(' / '))}"><circle class="gr-v-c" r="${f1(nd.r)}"${fill}/>${glyph}</g>`);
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
    parts.push(`<g class="gr-l-box"><g class="gr-vbox" transform="translate(${f1(lay.ring.cx)} ${f1(lay.ring.cy)})" tabindex="0" role="button" aria-label="${esc(fullVarName(g, vi))}" data-gr-fk="v:${esc(vn.id)}" data-gr-id="${esc(vn.id)}" data-gr-mid="${esc(vn.id)}" data-gr-idx="${vi}" data-gr-kind="종형"${um != null ? ` data-gr-unmapped="${um}"` : ''} data-aim="rect" data-tip-title="${esc(fullVarName(g, vi))}" data-tip-sub="${esc([orgLabel(vn.o), umTx].filter(Boolean).join(' / '))}">`
      + `<rect class="gr-vbox-r" x="${f1(-bw / 2)}" y="${f1(-bh / 2)}" width="${f1(bw)}" height="${f1(bh)}"/>`
      + `<text class="gr-tx" x="${f1(-bw / 2 + 7)}" y="${f1(-bh / 2 + 4 + asc)}">${esc(org)}</text>`
      + (umTx ? `<text class="gr-tx gr-vbox-um" x="${f1(bw / 2 - 7 - VT_GO)}" y="${f1(-bh / 2 + 4 + asc)}" text-anchor="end">${esc(umTx)}</text>` : '')
      + `<text class="gr-tx gr-vbox-nm" x="${f1(-bw / 2 + 7)}" y="${f1(-bh / 2 + 4 + asc + NET_FS + 5)}">${lay.nameLines.map((ln, k) => `<tspan x="${f1(-bw / 2 + 7)}"${k ? ` dy="${VT_NAME_LH}"` : ''}>${esc(ln)}</tspan>`).join('')}</text>`
      + `<line class="gr-vbox-div" x1="${f1(bw / 2 - VT_GO)}" y1="${f1(-bh / 2 + 6)}" x2="${f1(bw / 2 - VT_GO)}" y2="${f1(bh / 2 - 6)}"/>`
      + `<path class="gr-vbox-go" d="M${f1(bw / 2 - VT_GO / 2 - 3)},-7 L${f1(bw / 2 - VT_GO / 2 + 4)},0 L${f1(bw / 2 - VT_GO / 2 - 3)},7"/></g></g>`);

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
    const orgs = cmp.concat(rest.map(n => n.i));
    const catOf = ni => String(g.N[ni].p['분류유형'] || '');
    const catCnt = new Map();
    news.forEach(ni => catCnt.set(catOf(ni), (catCnt.get(catOf(ni)) || 0) + 1));
    const cats = Array.from(catCnt.keys()).sort((a, b) => catCnt.get(b) - catCnt.get(a) || a.localeCompare(b));
    return { news, byOrg, cmp, orgs, cats, catCnt, catOf };
  }

  function norm2(dx, dy) {
    const L = Math.hypot(dx, dy) || 1;
    return [dx / L, dy / L, L];
  }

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
    const Po = perim(rx, ry);
    for (let round = 0; round < 4; round++) {
      const tgt = d.orgs.map(oi => { const ks = (d.byOrg.get(oi) || []).map(([ni]) => tC.get(d.catOf(ni))); return [oi, ks.length ? circMean(ks) : tO.get(oi)]; });
      circSpread(tgt, Po, Po / Math.max(1, nO) * 0.9).forEach(([tt], oi) => tO.set(oi, tt));
      placeCats();
    }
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

    const nodeBox = nodes.map(n => [n.kind === 'c' ? n.key : n.ni, cbox(n.x, n.y, n.r + 1)]);
    const placed = [];
    const free = (b, own) => b[0] >= 1 && b[1] >= 1 && b[2] <= W - 1 && b[3] <= H - 1 && !placed.some(q => boxOv(b, q)) && !nodeBox.some(([k, q]) => k !== own && boxOv(b, q));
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
    lay.cedges.forEach(e => parts.push(`<path class="gr-e gr-mc" data-gr-ekind="${esc(t('grMkCatEdge'))}" data-gr-s="${esc(g.N[e.s].id)}" data-gr-t="${esc(e.t)}" d="M${f1(e.p0[0])},${f1(e.p0[1])} C${f1(e.c1[0])},${f1(e.c1[1])} ${f1(e.c2[0])},${f1(e.c2[1])} ${f1(e.p3[0])},${f1(e.p3[1])}"/>`));
    lay.edges.forEach(e => parts.push(`<path class="gr-e gr-me" data-gr-ekind="발표" data-gr-s="${esc(g.N[e.s].id)}" data-gr-t="${esc(g.N[e.t].id)}" data-gr-e="${e.e}" d="M${f1(e.p0[0])},${f1(e.p0[1])} C${f1(e.c1[0])},${f1(e.c1[1])} ${f1(e.c2[0])},${f1(e.c2[1])} ${f1(e.p3[0])},${f1(e.p3[1])}" data-tip-title="${esc(g.ekindLabels[EK['발표']])}"/>`));
    parts.push('</g><g class="gr-l-ghost" aria-hidden="true"></g><g class="gr-l-nodes">');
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

  // ---------- 종형 구성 & 시장 동향 렌더링 및 상호작용 ----------
  function renderAltView(g, c, _animate) {
    if (innerWidth < 1000) {
      lastCenterEl.innerHTML = `<div class="gr-wrap" id="gr-stage-root">${trailNavHTML()}<div class="gr-nl">${state.preset === 'variant' ? vtNarrowHTML(g) : mkNarrowHTML(g, c)}</div></div>`;
      tensor.lay = null;
      alt.lay = null;
      syncLeftActive();
      return;
    }
    lastCenterEl.innerHTML = `<div class="gr-wrap" id="gr-stage-root">${trailNavHTML()}<div class="gr-net" id="gr-net"></div></div>`;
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
    const lay = state.preset === 'variant' ? vtLayout(g, state.varIdx, W, H) : mkLayout(g, c, W, H);
    alt.lay = lay;
    host.classList.toggle('is-scroll', !!lay.scroll);
    host.style.height = H + 'px';
    host.innerHTML = state.preset === 'variant' ? vtSVG(g, c, lay) : mkSVG(g, c, lay);
    syncLeftActive();
    const svg = host.querySelector('svg');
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
      pushUndo();
      state.selCat = catId;
      state.selNode = null;
      state.selEdge = null;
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
      pushUndo();
      state.selNode = ni;
      state.selCat = null;
      state.selEdge = null;
      App.select(key, { animate: true, focus: false });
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
        on('cat') && row('<g class="gr-mk-c" transform="translate(11 9)"><rect class="gr-v-c" x="-5" y="-5" width="10" height="10" transform="rotate(45)"/></g>', t('grMkCatNode')),
        on('passed') && row('<g class="gr-mk-n" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', g.kindLabels[NK['시장 동향']]),
        on('below') && row('<g class="gr-mk-n is-below" transform="translate(11 9)"><circle class="gr-v-c" r="5"/></g>', App.label('below')),
      ]) + sec('', t('grLgEdgeHead'), [
        on('pub') && row('<path class="gr-e gr-me" d="M2,13 C8,13 14,5 20,5"/>', g.ekindLabels[EK['발표']]),
        on('catEdge') && row('<path class="gr-e gr-mc" d="M2,13 C8,13 14,5 20,5"/>', t('grMkCatEdge')),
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

    // 3D 시점 및 광섬유 번들 토글 바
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
          cam.targetBeta = 0.80;
          if ((document.documentElement.dataset.motion || 'on') === 'off') {
            cam.yaw = cam.targetYaw; cam.pitch = cam.targetPitch;
            cam.zoom = 1; cam.panX = 0; cam.panY = 0; cam.beta = 0.80;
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
      App.select(dt.dataset.grDetail, { animate: true, focus: false });
      return;
    }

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

    const avEl = e.target.closest && e.target.closest('#gr-vt-svg [data-gr-fk], #gr-mk-svg [data-gr-fk]');
    if (avEl && !e.ctrlKey && !e.metaKey && !e.altKey) {
      if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.key)) { e.preventDefault(); svgArrow(avEl.closest('svg'), avEl, e.key); return; }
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

  App.on('resize', () => {
    if (App.state.tab !== 'graph' || !lastCenterEl) return;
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
