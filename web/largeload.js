/* GridFuture AI - US large-load demand intelligence (ERCOT pilot).
   Colour-blind-safe: Okabe-Ito palette, and every series also differs by line style, marker shape or pattern, with text labels. */
const OI = { black: '#000000', orange: '#E69F00', sky: '#56B4E9', green: '#009E73', yellow: '#F0E442', blue: '#0072B2', verm: '#D55E00', purple: '#CC79A7', grey: '#7a7a7a' };
const SECTOR = {
  ai_data_center: ['AI data centre', 'circle', OI.blue], data_center: ['Data centre', 'rect', OI.sky], crypto_to_ai: ['Crypto-to-AI conversion', 'diamond', OI.purple],
  semiconductor: ['Semiconductor fab', 'triangle', OI.verm], battery_materials: ['Battery materials', 'pin', OI.orange], hydrogen: ['Hydrogen', 'roundRect', OI.green]
};
const INDUSTRIAL = ['semiconductor', 'battery_materials', 'hydrogen'];
const LL = { s: null, rows: null };
const llKind = k => badge(k);
const src = (url, txt) => `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(txt || 'source')}</a>`;
const mw = v => v === null || v === undefined ? '<span class="small">not disclosed</span>' : n(v, 0) + ' MW';
const STAGE_SYMBOL = { 1: '○', 2: '◔', 3: '◑', 4: '◕', 5: '●', 6: '▣', 7: '⚡', 8: '✔', 9: '⏸', 10: '✖' };
const stageTag = (s, lab) => `<span class="stg stg${s}" title="Stage ${s}">${STAGE_SYMBOL[s]} ${esc(lab)}</span>`;

async function llData() {
  if (!LL.s) LL.s = await api('v1/large-load/summary');
  if (!LL.rows) LL.rows = await api('v1/large-load/projects');
  return LL;
}
function llHead(title, sub) {
  return `<p class="eyebrow-dark">US large-load intelligence · ERCOT pilot · data as of ${esc(LL.s.as_of)}</p><h1>${title}</h1>${sub ? `<p class="sub">${sub}</p>` : ''}`;
}
function srcLine(items) { return `<p class="srcline">Source: ${items.join(' · ')}</p>`; }
function csvDownload(name, rows, cols) {
  const q = v => { v = v === null || v === undefined ? '' : String(v); return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
  const txt = [cols.map(c => c[1]).join(','), ...rows.map(r => cols.map(c => q(typeof c[0] === 'function' ? c[0](r) : r[c[0]])).join(','))].join('\n');
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([txt], { type: 'text/csv' })); a.download = name; a.click();
}
const lineSeries = (name, data, color, type, symbol, extra = {}) => Object.assign({
  name, type: 'line', data, color, symbol, symbolSize: 7, lineStyle: { width: 2.2, type },
  endLabel: { show: true, formatter: p => name.split(' (')[0], color, fontSize: 11 }
}, extra);
const decalOn = { aria: { enabled: true, decal: { show: true } } };

/* ------------------------------------------------------------ 1. dashboard */
P.ll = async () => {
  await llData();
  const s = LL.s, h = s.headline, rf = s.regional.scenarios, yrs = s.regional.years.map(String);
  const revs = await api('v1/forecasts/revisions');
  main.innerHTML = llHead('Electricity intelligence dashboard', 'How much of the announced large-load electricity demand in Texas will actually show up, where, and when?') + `
  ${what(`ERCOT's queue holds <b>${n(h.queue_gw)} GW</b> of large-load requests (mostly data centres) against a record peak of <b>${n(s.record_peak.mw / 1000, 1)} GW</b>. GridFuture estimates how much of that is likely to draw power, with ranges, and keeps every number tied to a source. <b>The probabilities are stated assumptions, not validated predictions.</b>`)}
  <div class="grid g4">
    <div class="card kpi"><div class="kl">Requested large load in ERCOT's queue</div><div class="kv">${n(h.queue_gw)} GW</div><div class="small">${llKind('OBSERVED')} June 2026 · ${n(s.queue.data_center_share * 100)}% data centres</div></div>
    <div class="card kpi"><div class="kl">Already drawing power</div><div class="kv">${n(s.queue.rows[0].mw / 1000, 1)} GW</div><div class="small">${llKind('OBSERVED')} non-simultaneous peak of energized large loads</div></div>
    <div class="card kpi"><div class="kl">New large load at 2030 peak (P50)</div><div class="kv">${n(h.new_large_load_2030_p50_gw, 0)} GW</div><div class="small">${llKind('MODEL')} 80% range ${n(h.new_large_load_2030_p10_gw, 0)}–${n(h.new_large_load_2030_p90_gw, 0)} GW</div></div>
    <div class="card kpi"><div class="kl">2032 peak: ERCOT preliminary vs GridFuture P50</div><div class="kv">${n(rf.utility_reported.peak_gw['2032'], 0)} vs ${n(rf.probability_weighted.peak_gw['2032'], 0)} GW</div><div class="small">${llKind('SCENARIO')} TSP-submitted forecast vs probability-weighted</div></div>
  </div>
  <div class="grid g2" style="margin-top:18px">
    <div class="card"><div class="hd"><h3>What changed</h3><a href="#/ll_alerts">All alerts →</a></div>
      ${revs.slice(0, 4).map(r => `<div class="event"><b>${esc(r.date)}</b> · ${esc(r.what_changed)}${r.impact ? `<div class="m">Expected grid demand in 2030: ${sgn(r.impact.change_mw_2030, 0)} MW (${esc(r.impact.stage_before)} → ${esc(r.impact.stage_after)})</div>` : `<div class="m">${esc(r.forecast_effect || '')}</div>`}</div>`).join('')}
    </div>
    <div class="card"><h3>Why it matters and what to consider</h3>
      <ul class="tight">
        <li><b>Predicted:</b> by 2030 new large loads most likely add about ${n(h.new_large_load_2030_p50_gw, 0)} GW to ERCOT's peak (range ${n(h.new_large_load_2030_p10_gw, 0)}–${n(h.new_large_load_2030_p90_gw, 0)} GW), far below what has been requested.</li>
        <li><b>Significance:</b> ERCOT's preliminary 2032 forecast (${n(rf.utility_reported.peak_gw['2032'], 0)} GW) counts transmission-provider submissions at face value. Planning, procurement and investment built on it would over-build.</li>
        <li><b>Consider:</b> treat projects with energized substations, binding leases or construction (stages 5-8) as the firm core, and the rest as options. Watch ERCOT's Batch Zero study in January.</li>
        <li><b>Reliability:</b> the queue figures are ERCOT's (transcribed by third parties); project records cite their sources; conversion rates are judgement calls with ranges. See <a href="#/ll_methods">Methods</a>.</li>
      </ul></div>
  </div>
  <div class="card" style="margin-top:18px"><div class="hd"><h3>ERCOT peak demand under five views (GW)</h3>${llKind('SCENARIO')}</div>
    <p class="hint">Peak demand only; energy (TWh) is on the Regional demand page. Line styles and end labels identify each view.</p>
    <div id="c_scen" class="chart" style="height:380px"></div>
    ${srcLine([src('https://www.ercot.com/services/comm/mkt_notices/M-B051826-01', 'ERCOT 2026 preliminary LTLF'), src('https://www.ercot.com/files/docs/2026/12/10/ERCOT-Data-Center-State-and-Community-Impact-Report-2026-.pdf', 'ERCOT Data Center report (Dec 2026)'), 'GridFuture queue model'])}
  </div>
  <div class="card" style="margin-top:18px"><div class="hd"><h3>ERCOT large-load queue by status, and how much GridFuture expects to convert</h3>${llKind('OBSERVED')}</div>
    <div id="c_queue" class="chart" style="height:300px"></div>
    ${srcLine([src(s.queue.url, s.queue.publisher), 'as of ' + s.queue.as_of])}
  </div>`;
  scenChart('c_scen', s.regional);
  const q = s.queue.rows, qm = s.queue_status_model;
  mk('c_queue', Object.assign({}, decalOn, {
    legend: { top: 0 }, grid: { left: 250, right: 40, top: 40, bottom: 40 },
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: v => n(v, 1) + ' GW' },
    xAxis: Object.assign(ay('GW'), { type: 'value' }), yAxis: { type: 'category', data: q.map(r => r.label), axisLabel: { color: INK2 } },
    series: [{ name: 'Requested (GW)', type: 'bar', color: OI.sky, data: q.map(r => r.mw / 1000), label: { show: true, position: 'right', formatter: p => n(p.value, 1) } },
      { name: 'Expected to convert (central assumption, GW)', type: 'bar', color: OI.blue, data: q.map(r => r.mw / 1000 * qm[r.status].p), label: { show: true, position: 'right', formatter: p => n(p.value, 1) } }]
  }));
};

function scenChart(id, reg) {
  const yrs = reg.years.map(String), sc = reg.scenarios;
  const ser = (k) => yrs.map(y => sc[k].peak_gw[y] ?? null);
  const p10 = yrs.map(y => sc.probability_weighted.p10[y]), p90 = yrs.map(y => sc.probability_weighted.p90[y]);
  mk(id, {
    legend: { top: 0, data: ['GridFuture 80% range', 'Base without new large loads', 'Delayed development', 'Probability-weighted (P50)', 'Announced (RFI requests)', 'ERCOT preliminary (TSP)'] }, grid: { left: 58, right: 190, top: 60, bottom: 40 },
    tooltip: { trigger: 'axis', valueFormatter: v => v === null || v === undefined ? '–' : n(v, 1) + ' GW' },
    xAxis: ax(yrs), yAxis: ay('GW (peak)'),
    series: [
      { name: 'p10', type: 'line', stack: 'band', data: p10, symbol: 'none', lineStyle: { opacity: 0 }, tooltip: { show: false } },
      { name: 'GridFuture 80% range', type: 'line', stack: 'band', data: p90.map((v, i) => v - p10[i]), symbol: 'none', lineStyle: { opacity: 0 }, color: OI.sky, areaStyle: { color: OI.sky, opacity: .25 } },
      lineSeries('Base without new large loads', ser('baseline_no_new_large_load'), OI.grey, 'dotted', 'none'),
      lineSeries('Delayed development', ser('delayed'), OI.purple, [2, 4], 'diamond'),
      lineSeries('Probability-weighted (P50)', ser('probability_weighted'), OI.blue, 'solid', 'circle'),
      lineSeries('Announced (RFI requests)', ser('announced'), OI.orange, 'dashed', 'triangle'),
      lineSeries('ERCOT preliminary (TSP)', ser('utility_reported'), OI.verm, [8, 3, 2, 3], 'rect', { connectNulls: true }),
    ]
  });
}

/* ------------------------------------------------------------ 2-4. project tracker (map / data centres / industrial) */
async function tracker(q, preset) {
  await llData();
  const rows = LL.rows;
  const sector = q.sector ?? (preset === 'dc' ? 'dc' : preset === 'ind' ? 'ind' : ''), stage = q.stage || '', text = (q.q || '').toLowerCase();
  const keep = r => (!sector || (sector === 'dc' ? !INDUSTRIAL.includes(r.sector) : sector === 'ind' ? INDUSTRIAL.includes(r.sector) : r.sector === sector))
    && (!stage || String(r.stage) === stage) && (!text || (r.name + ' ' + r.developer + ' ' + (r.county || '') + ' ' + (r.tenant || '')).toLowerCase().includes(text));
  const shown = rows.filter(keep);
  const title = preset === 'dc' ? 'Data center tracker' : preset === 'ind' ? 'Industrial demand tracker' : 'Large-load project map';
  const page = preset === 'dc' ? 'll_dc' : preset === 'ind' ? 'll_ind' : 'll_map';
  const tot = shown.reduce((a, r) => a + (r.in_base_year_demand ? 0 : r.capacity_basis_mw), 0), exp30 = shown.reduce((a, r) => a + r.expected_grid_mw['2030'], 0);
  main.innerHTML = llHead(title, `${shown.length} of ${rows.length} named ERCOT projects · ${n(tot)} MW announced (facility basis) · ${n(exp30)} MW expected on the grid in 2030 (probability-weighted)`) + `
  ${what('Every row is a project named in a public source, with its stage, its MW exactly as published (and what the MW means), and links to the evidence. Projects with no published MW stay listed but add 0 MW: GridFuture never converts investment dollars into megawatts.')}
  <div class="controls">
    <label>Search<input id="f_q" value="${esc(q.q || '')}" placeholder="name, developer, county"></label>
    <label>Sector<select id="f_sec"><option value="">All</option><option value="dc" ${sector === 'dc' ? 'selected' : ''}>All data centres</option><option value="ind" ${sector === 'ind' ? 'selected' : ''}>All industrial</option>${Object.entries(SECTOR).map(([k, v]) => `<option value="${k}" ${k === sector ? 'selected' : ''}>${v[0]}</option>`).join('')}</select></label>
    <label>Stage<select id="f_stg"><option value="">All</option>${Object.entries(LL.s.stages).map(([k, v]) => `<option value="${k}" ${k === stage ? 'selected' : ''}>${STAGE_SYMBOL[k]} ${esc(v.label)}</option>`).join('')}</select></label>
    <button class="btn ghost" id="dl">Download CSV</button>
  </div>
  <div class="grid g2">
    <div class="card"><div class="hd"><h3>Where (approximate city or county location)</h3>${llKind('OBSERVED')}</div><div id="c_map" class="chart" style="height:440px"></div>
      <p class="small">Marker shape = sector; size = announced MW. ${rows.filter(r => r.lat === null).length} projects without a published site are not mapped. Boundaries: Natural Earth (public domain).</p></div>
    <div class="card"><div class="hd"><h3>Evidence</h3><span class="small">click a row or marker</span></div><div id="evid"><p class="small">Select a project to see its sources, MW definition and stage history.</p></div></div>
  </div>
  <div class="card" style="margin-top:18px;overflow:auto"><table class="tbl" id="tbl"><thead><tr><th>Project</th><th>County</th><th>Sector</th><th>Stage</th><th class="r">Announced (definition)</th><th class="r">P(complete)</th><th class="r">Expected grid MW 2030</th><th>Confidence</th></tr></thead><tbody>
  ${shown.map(r => `<tr data-id="${r.project_id}" tabindex="0"><td><b>${esc(r.name)}</b><div class="small">${esc(r.developer)}${r.tenant ? ' · ' + esc(r.tenant) : ''}</div></td><td>${esc(r.county || '–')}</td><td>${esc(SECTOR[r.sector]?.[0] || r.sector)}</td><td>${stageTag(r.stage, r.stage_label)}</td>
    <td class="r">${mw(r.announced_mw)}<div class="small wrapdef">${esc(r.mw_definition.split(' (')[0].split('. ')[0])}</div>${r.in_base_year_demand ? '<div class="small">already in base demand</div>' : ''}</td><td class="r">${n(r.p_complete * 100)}% ${llKind('ASSUMPTION')}</td><td class="r">${n(r.expected_grid_mw['2030'])}${r.grid_share < 1 ? `<div class="small">${r.grid_share === 0 ? 'behind the meter' : 'partly behind the meter'}</div>` : ''}</td><td>${esc(r.confidence)}</td></tr>`).join('')}
  </tbody></table>
  ${srcLine(['GridFuture ERCOT inventory v' + esc(LL.s.version), 'company releases, regulators and trackers cited per project'])}</div>
  <div class="card" style="margin-top:18px"><h3>Excluded after checking the grid</h3><p class="small">Fermi America's 11 GW "HyperGrid" near Amarillo is served by Southwestern Public Service (Southwest Power Pool), not ERCOT, so it is not counted.</p></div>`;
  const upd = () => go(page, Object.fromEntries(Object.entries({ q: $('#f_q').value, sector: $('#f_sec').value, stage: $('#f_stg').value }).filter(([, v]) => v)));
  $('#f_sec').onchange = upd; $('#f_stg').onchange = upd; $('#f_q').onchange = upd;
  $('#dl').onclick = () => csvDownload('gridfuture_ercot_large_loads.csv', shown, [['project_id', 'project_id'], ['name', 'name'], ['developer', 'developer'], ['tenant', 'tenant'], ['county', 'county'], ['sector', 'sector'], ['stage', 'stage'], ['stage_label', 'stage_label'], ['announced_mw', 'announced_mw'], ['mw_definition', 'mw_definition'], ['capacity_basis_mw', 'capacity_basis_mw'], ['p_complete', 'p_complete_assumption'], [r => r.expected_grid_mw['2030'], 'expected_grid_mw_2030'], ['behind_the_meter', 'behind_the_meter'], ['confidence', 'confidence'], [r => r.evidence.map(e => e.url).join(' | '), 'evidence_urls']]);
  const show = id => {
    const r = rows.find(x => x.project_id === id); if (!r) return;
    $('#evid').innerHTML = `<h4 style="margin:0">${esc(r.name)} <span class="small mono">${r.project_id}</span></h4>
      <p class="small">${stageTag(r.stage, r.stage_label)} since ${esc(r.stage_date)} · confidence ${esc(r.confidence)} · ISO ${esc(r.iso)}${r.iso_verified ? ' (stated in source)' : ' (inferred from location)'}</p>
      <table class="kvt"><tr><td>Announced</td><td>${mw(r.announced_mw)}: ${esc(r.mw_definition)}</td></tr>
      ${r.it_mw ? `<tr><td>IT load</td><td>${n(r.it_mw)} MW</td></tr>` : ''}<tr><td>Used in model</td><td>${n(r.capacity_basis_mw)} MW facility (${esc(r.capacity_basis_how)})</td></tr>
      <tr><td>Grid vs on-site</td><td>${esc(r.behind_the_meter)}</td></tr><tr><td>Expected energization</td><td>${esc(r.expected_energization || 'not stated')}</td></tr>
      <tr><td>Financing / contracts</td><td>${esc(r.financing || '–')}</td></tr><tr><td>Utility agreement</td><td>${esc(r.utility_agreement || '–')}</td></tr>
      <tr><td>Expected grid MW</td><td>${Object.entries(r.expected_grid_mw).map(([y, v]) => `${y}: ${n(v)}`).join(' · ')}</td></tr></table>
      ${r.duplicate_review ? `<div class="warnbox">${esc(r.duplicate_review)}</div>` : ''}
      <h4>Evidence</h4><ol class="evl">${r.evidence.map(e => `<li>${esc(e.claim)}<div class="small">${src(e.url, e.publisher)} · ${esc(e.published || 'date not shown')} · ${e.source_type === 'primary' ? '<b>primary</b>' : 'secondary'}</div></li>`).join('')}</ol>`;
    document.querySelectorAll('#tbl tr[data-id]').forEach(t => t.classList.toggle('sel', t.dataset.id === id));
  };
  document.querySelectorAll('#tbl tr[data-id]').forEach(t => { t.onclick = () => show(t.dataset.id); t.onkeydown = e => { if (e.key === 'Enter') show(t.dataset.id); }; });
  if (!echarts.getMap('txregion')) { const g = await (await fetch(LIVE ? 'sapi/texas_region.geojson' : 'geo/texas_region.geojson')).json(); echarts.registerMap('txregion', g); }
  const c = mk('c_map', {
    tooltip: { trigger: 'item', formatter: p => p.data ? `<b>${esc(p.data.r.name)}</b><br>${esc(p.data.r.stage_label)}<br>${p.data.r.announced_mw ? n(p.data.r.announced_mw) + ' MW (' + esc(p.data.r.mw_definition.split('(')[0]) + ')' : 'MW not disclosed'}` : esc(p.name) },
    legend: { bottom: 0, data: Object.values(SECTOR).map(v => v[0]) },
    geo: { map: 'txregion', roam: true, center: [-99.5, 31.2], zoom: 1.9, itemStyle: { areaColor: '#f3f4f1', borderColor: '#9aa39c' }, emphasis: { disabled: true }, label: { show: false } },
    series: Object.entries(SECTOR).map(([k, v]) => ({
      name: v[0], type: 'scatter', coordinateSystem: 'geo', symbol: v[1], color: v[2], itemStyle: { borderColor: '#111', borderWidth: 1 },
      symbolSize: d => d[2] ? 8 + Math.sqrt(d[2]) / 2.2 : 9,
      data: shown.filter(r => r.sector === k && r.lat !== null).map(r => ({ value: [r.lon, r.lat, r.announced_mw || 0], r }))
    }))
  });
  c && c.on('click', p => p.data && p.data.r && show(p.data.r.project_id));
}
P.ll_map = q => tracker(q, 'map');
P.ll_dc = q => tracker(q, 'dc');
P.ll_ind = q => tracker(q, 'ind');

/* ------------------------------------------------------------ 5. demand realization forecast */
P.ll_forecast = async () => {
  await llData();
  const s = LL.s, pf = s.project_forecast, yrs = pf.years.map(String);
  const val = await api('v1/models/validation');
  main.innerHTML = llHead('Demand realization forecast', 'Named ERCOT projects: how much of the announced load is likely to be drawing power each year') + `
  ${what('Each project gets a probability of reaching full operation from its development stage, a start date (the developer\'s date plus typical slippage), a ramp, and a utilisation factor. A Monte Carlo run (2,000 draws) lets shared risks hit many projects at once, so the range is wider than if each project were independent.')}
  <div class="card"><div class="hd"><h3>Grid peak demand from the ${s.n_projects} named projects (MW)</h3>${llKind('MODEL')}</div>
    <div id="c_fan" class="chart" style="height:380px"></div>
    <p class="small">Shaded band = 80% range (P10-P90). "Announced" = every project arrives on the developer's date at full size, counting only the grid-served share like the other lines. Behind-the-meter campuses are excluded from grid demand. Loads already operating before 2026 are excluded.</p>
    ${srcLine(['GridFuture project model v' + esc(s.version)])}</div>
  <div class="grid g2" style="margin-top:18px">
    <div class="card"><h3>Stage probabilities ${llKind('ASSUMPTION')}</h3><p class="hint">Chance a project at this stage eventually reaches full operation. Judgement informed by ERCOT's queue history, not fitted to outcomes.</p>
      <table class="tbl"><tr><th>Stage</th><th class="r">Central</th><th class="r">Range tested</th><th class="r">Typical slip (years)</th></tr>
      ${Object.entries(s.stages).map(([k, v]) => `<tr><td>${stageTag(+k, v.label)}</td><td class="r">${n(v.p * 100)}%</td><td class="r">${n(v.low * 100)}–${n(v.high * 100)}%</td><td class="r">${n(v.slip, 1)}</td></tr>`).join('')}</table></div>
    <div class="card"><h3>Sensitivity of 2030 expected grid MW (P50)</h3><p class="hint">Re-run with one assumption changed at a time.</p>
      <div id="c_sens" class="chart" style="height:260px"></div>
      <h4>Other assumptions</h4><table class="tbl">${Object.entries(s.assumptions).map(([k, a]) => `<tr><td>${esc(k.replace(/_/g, ' '))}</td><td>${typeof a.value === 'object' ? Object.entries(a.value).map(([x, y]) => esc(x.replace(/_/g, ' ')) + ' ' + y).join(', ') : a.value}${a.low !== undefined ? ` (range ${a.low}–${a.high})` : ''}</td><td>${llKind(a.kind)}</td></tr><tr><td></td><td colspan="2" class="small">${esc(a.why)}</td></tr>`).join('')}</table></div>
  </div>`;
  const g = pf.grid;
  mk('c_fan', {
    legend: { top: 0, data: ['80% range', 'Probability-weighted (P50)', 'Delayed (+2 yr, low)', 'Announced (naive)'] }, grid: { left: 64, right: 150, top: 56, bottom: 40 }, tooltip: { trigger: 'axis', valueFormatter: v => n(v, 0) + ' MW' },
    xAxis: ax(yrs), yAxis: ay('MW (grid peak)'),
    series: [
      { name: 'p10', type: 'line', stack: 'b', data: g.p10, symbol: 'none', lineStyle: { opacity: 0 }, tooltip: { show: false } },
      { name: '80% range', type: 'line', stack: 'b', data: g.p90.map((v, i) => v - g.p10[i]), symbol: 'none', lineStyle: { opacity: 0 }, color: OI.sky, areaStyle: { color: OI.sky, opacity: .3 } },
      lineSeries('Probability-weighted (P50)', g.p50, OI.blue, 'solid', 'circle'),
      lineSeries('Delayed (+2 yr, low)', pf.delayed_p50, OI.purple, [2, 4], 'diamond'),
      lineSeries('Announced (naive)', pf.announced, OI.orange, 'dashed', 'triangle')]
  });
  const sens = val.sensitivity;
  mk('c_sens', Object.assign({}, decalOn, {
    grid: { left: 230, right: 50, top: 10, bottom: 30 }, tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: v => n(v, 0) + ' MW' },
    xAxis: Object.assign(ay('MW'), { type: 'value' }), yAxis: { type: 'category', data: ['Central case', ...sens.map(r => r.case)], axisLabel: { color: INK2 } },
    series: [{ type: 'bar', color: OI.blue, data: [sens[0].base_p50, ...sens.map(r => r.grid_mw_2030_p50)], label: { show: true, position: 'right', formatter: p => n(p.value, 0) } }]
  }));
};

/* ------------------------------------------------------------ 6. regional electricity demand */
P.ll_regional = async () => {
  await llData();
  const s = LL.s, h = s.regional_history, reg = s.regional, yrs = reg.years.map(String);
  const all = h.data, bas = ['ERCO', 'PJM', 'MISO'], lab = { ERCO: 'ERCOT', PJM: 'PJM', MISO: 'MISO' };
  const years = all.ERCO.filter(r => r.hours >= 8700).map(r => r.year);
  main.innerHTML = llHead('Regional electricity demand', 'Observed demand in the three pilot markets, and the ERCOT energy outlook') + `
  ${what('Annual energy (TWh) and peak demand (GW) are different quantities and are shown separately. History is EIA Form 930 hourly demand for each balancing authority.')}
  <div class="grid g2">
    <div class="card"><div class="hd"><h3>Annual electricity demand (TWh)</h3>${llKind('OBSERVED')}</div><div id="c_twh" class="chart" style="height:300px"></div></div>
    <div class="card"><div class="hd"><h3>Hourly peak demand (GW)</h3>${llKind('OBSERVED')}</div><div id="c_pk" class="chart" style="height:300px"></div></div>
  </div>
  ${srcLine([esc(h.source), 'retrieved ' + esc(h.retrieved), 'complete calendar years only'])}
  <div class="card" style="margin-top:18px"><div class="hd"><h3>ERCOT annual energy outlook (TWh)</h3>${llKind('MODEL')}</div>
    <div id="c_e" class="chart" style="height:320px"></div>
    <p class="small">Base energy grows in step with ERCOT's base peak path (ASSUMPTION); new large loads add their probability-weighted peak x 8,760 h x 0.8 load factor (ASSUMPTION). ERCOT reported 488 TWh for 2025.</p></div>`;
  const pick = (ba, f) => years.map(y => (all[ba].find(r => r.year === y) || {})[f] ?? null);
  const styles = { ERCO: [OI.blue, 'solid', 'circle'], PJM: [OI.orange, 'dashed', 'triangle'], MISO: [OI.green, 'dotted', 'rect'] };
  mk('c_twh', { legend: { top: 0 }, grid: { left: 58, right: 70, top: 44, bottom: 30 }, tooltip: { trigger: 'axis', valueFormatter: v => n(v, 0) + ' TWh' }, xAxis: ax(years), yAxis: Object.assign(ay('TWh'), { scale: true }), series: bas.map(b => lineSeries(lab[b], pick(b, 'twh'), ...styles[b])) });
  mk('c_pk', { legend: { top: 0 }, grid: { left: 58, right: 70, top: 44, bottom: 30 }, tooltip: { trigger: 'axis', valueFormatter: v => n(v, 1) + ' GW' }, xAxis: ax(years), yAxis: Object.assign(ay('GW'), { scale: true }), series: bas.map(b => lineSeries(lab[b], pick(b, 'peak_gw'), ...styles[b])) });
  const pw = reg.scenarios.probability_weighted.twh, bt = reg.scenarios.baseline_no_new_large_load.twh;
  mk('c_e', { legend: { top: 0 }, grid: { left: 58, right: 170, top: 44, bottom: 30 }, tooltip: { trigger: 'axis', valueFormatter: v => n(v, 0) + ' TWh' }, xAxis: ax(yrs), yAxis: Object.assign(ay('TWh per year'), { scale: true }),
    series: [lineSeries('Base without new large loads', yrs.map(y => bt[y]), OI.grey, 'dotted', 'none'), lineSeries('Probability-weighted (P50)', yrs.map(y => pw[y]), OI.blue, 'solid', 'circle')] });
};

/* ------------------------------------------------------------ 7. infrastructure opportunities */
P.ll_opps = async () => {
  await llData();
  const o = await api('v1/infrastructure/opportunities');
  main.innerHTML = llHead('Infrastructure opportunities', 'Where expected demand could create needs for generation, storage, transmission and flexibility') + `
  ${what('These are aggregate signals from expected demand. They are <b>not</b> verified local grid constraints, and a nearby renewable project cannot be assumed to serve a specific load without transmission, a contract and suitable grid conditions.')}
  <div class="grid g3">
    <div class="card kpi"><div class="kl">New large-load peak by 2030 (P50)</div><div class="kv">${n(o.system.new_large_load_peak_gw_2030_p50, 1)} GW</div><div class="small">${llKind('MODEL')}</div></div>
    <div class="card kpi"><div class="kl">Indicative firm capacity need</div><div class="kv">${n(o.system.firm_capacity_need_gw_2030, 1)} GW</div><div class="small">${llKind('ASSUMPTION')} new peak x 1.15 margin</div></div>
    <div class="card kpi"><div class="kl">Requested 2032 load by ERCOT zone</div><div class="kv">${o.zones.rows.map(z => z.zone + ' ' + n(z.share * 100) + '%').join(' · ')}</div><div class="small">${llKind('OBSERVED')} ERCOT RFI respondents</div></div>
  </div>
  <div class="card" style="margin-top:18px;overflow:auto"><h3>By county (named projects, 2030 probability-weighted)</h3>
    <table class="tbl"><tr><th>County</th><th>Projects</th><th class="r">Facility MW</th><th class="r">Grid MW</th><th class="r">Behind-the-meter MW</th><th>Indicative needs</th></tr>
    ${o.counties.map(c => `<tr><td><b>${esc(c.county)}</b></td><td class="small">${c.projects.map(esc).join('; ')}</td><td class="r">${n(c.expected_facility_mw_2030)}</td><td class="r">${n(c.expected_grid_mw_2030)}</td><td class="r">${n(c.btm_mw_2030)}</td><td class="small">${c.indicative_needs.map(esc).join('<br>')}</td></tr>`).join('')}</table>
    <p class="small">${esc(o.system.note)}</p>
    <p class="small"><b>For Landlight and ClimateGrid:</b> versioned data contract <span class="mono">${esc(o.landlight_contract.endpoint)}</span> (v${esc(o.landlight_contract.version)}). ${esc(o.landlight_contract.note)}</p></div>`;
};

/* ------------------------------------------------------------ 8. utility forecast comparison */
P.ll_compare = async () => {
  await llData();
  const s = LL.s, reg = s.regional, sc = reg.scenarios;
  const keys = ['utility_reported', 'announced', 'probability_weighted', 'high_growth', 'delayed', 'baseline_no_new_large_load'];
  const cols = ['2027', '2029', '2030', '2032'];
  main.innerHTML = llHead('Utility forecast comparison', 'ERCOT peak demand (GW) under each view, side by side') + `
  ${what('GridFuture never adds its own project list on top of a utility forecast that already contains the same loads. Each row below is a separate, complete view of ERCOT peak demand.')}
  <div class="card" style="overflow:auto"><table class="tbl"><tr><th>View</th><th>Type</th>${cols.map(c => `<th class="r">${c}</th>`).join('')}</tr>
  ${keys.map(k => `<tr><td><b>${esc(sc[k].label)}</b>${sc[k].note ? `<div class="small">${esc(sc[k].note)}</div>` : ''}</td><td>${llKind(sc[k].kind === 'UTILITY' ? 'OBSERVED' : sc[k].kind)}</td>${cols.map(c => `<td class="r">${sc[k].peak_gw[c] !== undefined ? n(sc[k].peak_gw[c], 1) : '–'}${k === 'probability_weighted' ? `<div class="small">${n(sc[k].p10[c], 0)}–${n(sc[k].p90[c], 0)}</div>` : ''}</td>`).join('')}</tr>`).join('')}
  </table>${srcLine([src('https://www.ercot.com/services/comm/mkt_notices/M-B051826-01', 'ERCOT market notice M-B051826-01'), src('https://www.ercot.com/files/docs/2026/12/10/ERCOT-Data-Center-State-and-Community-Impact-Report-2026-.pdf', 'ERCOT Data Center report'), 'GridFuture'])}</div>
  <div class="card" style="margin-top:18px"><h3>Same views as a chart (GW)</h3><div id="c_cmp" class="chart" style="height:380px"></div></div>
  <div class="card" style="margin-top:18px"><h3>Notes</h3><ul class="tight">${reg.notes.map(x => `<li>${esc(x)}</li>`).join('')}</ul></div>`;
  scenChart('c_cmp', reg);
};

/* ------------------------------------------------------------ 9. alerts / revision feed */
P.ll_alerts = async () => {
  await llData();
  const revs = await api('v1/forecasts/revisions');
  main.innerHTML = llHead('Intelligence alerts', 'Every change to a project or the queue, what it did to the forecast, and the evidence') + `
  ${what('Each alert shows the previous and revised status, the change in expected grid demand for 2030 (central assumptions), what remains uncertain, and the source. Alerts are added when new evidence is reviewed; nothing is changed by a news mention alone.')}
  ${revs.map(r => `<div class="card alert"><div class="hd"><h3>${esc(r.date)} · ${esc(r.scope === 'project' ? r.project_id : r.scope)}</h3>${r.impact ? `<span class="delta ${r.impact.change_mw_2030 > 0 ? 'up' : r.impact.change_mw_2030 < 0 ? 'down' : ''}">${r.impact.change_mw_2030 > 0 ? '▲' : r.impact.change_mw_2030 < 0 ? '▼' : '■'} ${sgn(r.impact.change_mw_2030, 0)} MW in 2030</span>` : ''}</div>
    <p><b>What changed:</b> ${esc(r.what_changed)}</p>
    ${r.impact ? `<table class="kvt"><tr><td>Status</td><td>${esc(r.impact.stage_before)} → <b>${esc(r.impact.stage_after)}</b></td></tr><tr><td>P(complete)</td><td>${n(r.impact.p_before * 100)}% → <b>${n(r.impact.p_after * 100)}%</b> ${llKind('ASSUMPTION')}</td></tr><tr><td>Expected grid MW 2030</td><td>${n(r.impact.expected_grid_mw_2030_before)} → <b>${n(r.impact.expected_grid_mw_2030_after)}</b></td></tr></table>`
      : `<table class="kvt"><tr><td>Previous</td><td>${esc(r.previous)}</td></tr><tr><td>Revised</td><td>${esc(r.revised)}</td></tr><tr><td>Forecast effect</td><td>${esc(r.forecast_effect)}</td></tr></table>`}
    <p class="small"><b>Infrastructure:</b> ${esc(r.infrastructure)} · <b>Still uncertain:</b> ${esc(r.uncertainty)}</p>
    <p class="small">Evidence: ${r.evidence.map(e => src(e.url, e.publisher) + ' (' + esc(e.published) + ')').join(' · ')}</p></div>`).join('')}`;
};

/* ------------------------------------------------------------ 10. research & methodology */
P.ll_methods = async () => {
  await llData();
  const s = LL.s, v = (await api('v1/models/validation')).validation, ag = v.aggregate, d = v.dedupe;
  main.innerHTML = llHead('Research and methodology', 'How the numbers are made, what was tested, and what is not yet proven') + `
  <div class="warnbox"><b>Verdict:</b> ${esc(v.verdict)}</div>
  <div class="card"><h3>Research question</h3><p>What share of announced large-load electricity demand in ERCOT materialises, when, and can stage-based evidence predict it better than taking announcements at face value?</p>
  <h4>Method in five steps</h4><ol class="tight"><li><b>Inventory:</b> named projects from primary sources (company releases, regulator filings) and labelled secondary trackers; every MW keeps its published definition.</li>
  <li><b>De-duplication:</b> fuzzy name, developer, distance and MW matching; pairs that share a developer and town but name different tenants or sites are sent to manual review instead of being merged.</li>
  <li><b>Realization:</b> stage-based completion probability, developer date plus typical slip, ramp, utilisation; correlated Monte Carlo (Gaussian copula, ρ = ${s.assumptions.correlation.value}).</li>
  <li><b>Region:</b> ERCOT's whole queue (by status) converted with stated rates, added to ERCOT's base demand that excludes new large loads, so nothing is counted twice.</li>
  <li><b>Revision:</b> each new piece of evidence changes a project's stage; the alert records the before/after forecast.</li></ol></div>
  <div class="grid g2" style="margin-top:18px">
    <div class="card"><div class="hd"><h3>Backtest 1: does approved load show up?</h3>${llKind('OBSERVED')}</div>
      <p class="hint">ERCOT's approved-to-energize large load vs the load actually observed, monthly.</p><div id="c_ao" class="chart" style="height:280px"></div>
      <table class="tbl"><tr><td>Error if every approved MW drew at full size</td><td class="r"><b>${n(ag.naive_mape, 0)}%</b> MAPE</td></tr><tr><td>Error with steady-state utilisation only (x0.75)</td><td class="r"><b>${n(ag.utilisation_only_mape, 0)}%</b> MAPE</td></tr></table>
      <p class="small">${esc(ag.note)}</p>${srcLine([src(s.approved_vs_observed.url, s.approved_vs_observed.publisher)])}</div>
    <div class="card"><div class="hd"><h3>Backtest 2: duplicate detection</h3>${llKind('MODEL')}</div>
      <p>${d.n_announcements} hand-labelled announcements of ${d.n_projects_truth} projects → ${d.n_clusters} clusters. Pairwise precision <b>${n(d.pairwise_precision * 100)}%</b>, recall <b>${n(d.pairwise_recall * 100)}%</b>.</p>
      <p class="small">The rules were tuned on these same examples, so this is an in-sample check. The remaining error is a campus-level "2 GW" announcement merged with its 1.4 GW first phase.</p>
      <h4>Manual review queue</h4><table class="tbl">${d.review_queue.map(r => `<tr><td class="mono">${r.a} ↔ ${r.b}</td><td class="r">${n(r.score * 100)}%</td><td class="small">${r.name_conflict ? 'Different names: ' + r.name_conflict.map(esc).join(', ') : ''}</td></tr>`).join('') || '<tr><td>Empty</td></tr>'}</table></div>
  </div>
  <div class="card" style="margin-top:18px"><h3>Backtest 3: projects whose promised date has passed</h3>
    <table class="tbl"><tr><th>Project</th><th>Promised</th><th>Stage now</th><th class="r">Announced</th><th class="r">Operating</th></tr>
    ${v.due_projects.map(p => `<tr><td>${esc(p.name)}</td><td>${esc(p.promised)}</td><td>${esc(p.stage_now)}</td><td class="r">${mw(p.announced_mw)}</td><td class="r">${mw(p.operational_mw)}</td></tr>`).join('')}</table>
    <p class="small">Announced and operating MW can use different definitions (for example facility vs IT power); see each project. Stalled or cancelled: ${v.stalled.map(x => esc(x.name)).join('; ')}. With ${v.due_projects.length} matured projects, no accuracy statistic would mean anything; this table is kept so the record grows over time.</p></div>
  <div class="card" style="margin-top:18px"><h3>What would make this a validated predictor</h3><ul class="tight">
    <li>Monthly snapshots of ERCOT's queue by status (2022 onward) to estimate stage-to-stage transition rates and times (survival analysis).</li>
    <li>At least 100 named projects with dated stage histories and known outcomes, frozen at past prediction dates to avoid look-ahead.</li>
    <li>Calibration plots of predicted vs realised completion, compared with: all announced, simple historical rate, and stage scoring.</li></ul>
    <p class="small">Full detail: RESEARCH_METHODOLOGY.md, MODEL_CARD.md and DATA_CATALOG.md in the repository.</p></div>`;
  mk('c_ao', { legend: { top: 0 }, grid: { left: 58, right: 120, top: 44, bottom: 30 }, tooltip: { trigger: 'axis', valueFormatter: v => n(v, 0) + ' MW' }, xAxis: ax(ag.months), yAxis: ay('MW'),
    series: [lineSeries('Approved', ag.approved, OI.orange, 'dashed', 'triangle'), lineSeries('Observed', ag.observed, OI.blue, 'solid', 'circle')] });
};
