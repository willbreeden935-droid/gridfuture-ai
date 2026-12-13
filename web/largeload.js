/* GridFuture AI - US large-load demand intelligence (all US regions; ERCOT in depth).
   Colour-blind-safe: Okabe-Ito palette, and every series also differs by line style, marker shape or pattern, with text labels. */
const OI = { black: '#000000', orange: '#E69F00', sky: '#56B4E9', green: '#009E73', yellow: '#F0E442', blue: '#0072B2', verm: '#D55E00', purple: '#CC79A7', grey: '#7a7a7a' };
const SECTOR = {
  ai_data_center: ['AI data centre', 'circle', OI.blue], data_center: ['Data centre', 'rect', OI.sky], crypto_to_ai: ['Crypto-to-AI conversion', 'diamond', OI.purple],
  semiconductor: ['Semiconductor fab', 'triangle', OI.verm], battery_materials: ['Battery materials', 'pin', OI.orange], hydrogen: ['Hydrogen', 'roundRect', OI.green]
};
const INDUSTRIAL = ['semiconductor', 'battery_materials', 'hydrogen'];
const LL = { s: null, rows: null, us: null, usRows: null };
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
async function usData() {
  await llData();
  if (!LL.us) LL.us = await api('v1/national/summary');
  if (!LL.usRows) LL.usRows = await api('v1/national/projects');
  return LL;
}
function llHead(title, sub, scope) {
  const sc = scope || 'ERCOT deep dive (Texas)';
  return `<p class="eyebrow-dark">US large-load intelligence · ${esc(sc)} · data as of ${esc(LL.s.as_of)}</p><h1>${title}</h1>${sub ? `<p class="sub">${sub}</p>` : ''}`;
}
const EVID = { deep: ['●●●●', 'Deep'], moderate: ['●●●○', 'Moderate'], thin: ['●●○○', 'Thin'], 'very thin': ['●○○○', 'Very thin'] };
const evidTag = lv => `<span class="evid ev-${lv.replace(' ', '')}" title="Evidence level: ${esc(lv)}"><span aria-hidden="true">${EVID[lv][0]}</span> ${EVID[lv][1]} evidence</span>`;
async function usMap() {
  if (!echarts.getMap('usa')) { const g = await (await fetch(LIVE ? 'sapi/us_states.geojson' : 'geo/us_states.geojson')).json(); echarts.registerMap('usa', g); }
}
const fmtPts = o => Object.entries(o.points).map(([y, v]) => `${y}: <b>${n(v, v < 20 ? 1 : 0)}</b>`).join(' · ') + ' ' + esc(o.unit);
function fanChart(id, years, g, ann, unit) {
  mk(id, {
    legend: { top: 0, data: ['80% range', 'Probability-weighted (P50)', 'Announced (naive)'] }, grid: { left: 64, right: 150, top: 56, bottom: 40 }, tooltip: { trigger: 'axis', valueFormatter: v => n(v, 0) + ' ' + unit },
    xAxis: ax(years.map(String)), yAxis: ay(unit + ' (grid peak)'),
    series: [
      { name: 'p10', type: 'line', stack: 'b', data: g.p10, symbol: 'none', lineStyle: { opacity: 0 }, tooltip: { show: false } },
      { name: '80% range', type: 'line', stack: 'b', data: g.p90.map((v, i) => v - g.p10[i]), symbol: 'none', lineStyle: { opacity: 0 }, color: OI.sky, areaStyle: { color: OI.sky, opacity: .3 } },
      lineSeries('Probability-weighted (P50)', g.p50, OI.blue, 'solid', 'circle'),
      lineSeries('Announced (naive)', ann, OI.orange, 'dashed', 'triangle')]
  });
}

/* ------------------------------------------------------------ 0. national dashboard */
P.ll_us = async () => {
  await usData();
  const u = LL.us, yrs = u.years, i30 = yrs.indexOf(2030), t = u.total_named_grid_mw;
  const withProj = u.regions.filter(r => r.named.n_projects > 0).length;
  const pipes = u.regions.flatMap(r => r.pipelines.map(p => Object.assign({ region: r.id }, p)));
  main.innerHTML = llHead('Electricity intelligence dashboard', 'Large new electricity users across the United States: what is announced, what utilities expect, and how much is likely to show up', 'All US regions') + `
  ${what(`GridFuture covers all ${u.regions.length} US grid regions in the lower 48 states. For each one it shows observed demand (EIA), the grid operator's or utilities' own forecast, reported pipelines of large-load requests, and named projects with a public source. <b>How much evidence exists differs a lot by region</b>, so every region carries an evidence label. Texas (ERCOT) is covered in the most depth. <b>Probabilities are stated assumptions, not validated predictions.</b>`)}
  <div class="grid g4">
    <div class="card kpi"><div class="kl">Regions covered</div><div class="kv">${u.regions.length}</div><div class="small">${llKind('OBSERVED')} ${withProj} with named projects · all with EIA demand data</div></div>
    <div class="card kpi"><div class="kl">Named large-load projects tracked</div><div class="kv">${n(u.n_projects)}</div><div class="small">${llKind('OBSERVED')} each with sources; ${n(LL.usRows.filter(r => r.announced_mw === null).length)} have no published MW</div></div>
    <div class="card kpi"><div class="kl">Named projects on the grid in 2030 (P50)</div><div class="kv">${n(t.p50[i30] / 1000, 1)} GW</div><div class="small">${llKind('MODEL')} 80% range ${n(t.p10[i30] / 1000, 1)}–${n(t.p90[i30] / 1000, 1)} GW · a floor, not a forecast</div></div>
    <div class="card kpi"><div class="kl">Largest reported utility pipeline</div><div class="kv">${n(Math.max(...pipes.map(p => p.gw || 0)), 1)} GW</div><div class="small">${llKind('OBSERVED')} ${esc(pipes.sort((a, b) => (b.gw || 0) - (a.gw || 0))[0].name)}</div></div>
  </div>
  <div class="card" style="margin-top:18px;overflow:auto"><div class="hd"><h3>Every US region at a glance</h3><span class="small">click a region for detail</span></div>
    <table class="tbl" id="regtbl"><thead><tr><th>Region</th><th>Evidence</th><th class="r">2025 peak (GW)</th><th>Operator / utility forecast</th><th>Reported pipelines (not added together)</th><th class="r">Named projects</th><th class="r">Named projects on grid, 2030 P50 (MW)</th></tr></thead><tbody>
    ${u.regions.map(r => `<tr data-r="${esc(r.id)}" tabindex="0"><td><b>${esc(r.id)}</b><div class="small">${esc(r.label)}</div></td><td>${evidTag(r.evidence_level)}</td>
      <td class="r">${r.last_full_year && r.last_full_year.peak_gw ? n(r.last_full_year.peak_gw, 1) : '<span class="small">see note</span>'}</td>
      <td class="small">${r.official.map(o => `${esc(o.name)}: ${fmtPts(o)}`).join('<br>')}</td>
      <td class="small">${r.pipelines.length ? r.pipelines.map(p => `${esc(p.name)}: <b>${p.gw ? n(p.gw, 1) + ' GW' : esc(p.gw_range.join('–')) + ' GW'}</b>`).join('<br>') : 'none published'}</td>
      <td class="r">${r.named.n_projects}${r.named.n_projects ? `<div class="small">${r.named.n_mw_disclosed} with MW</div>` : ''}</td>
      <td class="r">${r.named.grid_mw ? n(r.named.grid_mw.p50[i30]) + `<div class="small">${n(r.named.grid_mw.p10[i30])}–${n(r.named.grid_mw.p90[i30])}</div>` : '–'}</td></tr>`).join('')}
    </tbody></table>
    <p class="small">Peaks are the highest hour of summed balancing-authority demand (EIA-930). Forecasts use each operator's own definition and year; they are shown, not combined. ${evidTag('deep')} ${evidTag('moderate')} ${evidTag('thin')} ${evidTag('very thin')}</p>
    ${srcLine([esc(u.meta.eia930.source), 'operator and utility documents cited on each region page'])}</div>
  <div class="grid g2" style="margin-top:18px">
    <div class="card"><div class="hd"><h3>Where the named projects are</h3>${llKind('OBSERVED')}</div><div id="c_usmap" class="chart" style="height:420px"></div>
      <p class="small">Marker shape = sector; size = published MW. Projects with no published MW are drawn small. <a href="#/ll_map">Open the full project map →</a></p></div>
    <div class="card"><div class="hd"><h3>Named projects nationwide: grid demand (MW)</h3>${llKind('MODEL')}</div><div id="c_usfan" class="chart" style="height:380px"></div>
      <p class="small">All ${n(u.n_projects)} named projects through the same stage model, with shared risk across regions. Behind-the-meter load is excluded from grid demand; loads already running before 2026 are excluded.</p></div>
  </div>
  <div class="card" style="margin-top:18px"><h3>Read this before using the numbers</h3><ul class="tight">${u.caveats.map(c => `<li>${esc(c)}</li>`).join('')}
    <li>Duplicate check across the whole country: ${u.duplicates.merged.length} automatic merges, ${u.duplicates.known_phases.length} known phase splits of the same campus, ${u.duplicates.review.length} pairs flagged for a person to check (see Methods).</li></ul></div>`;
  document.querySelectorAll('#regtbl tr[data-r]').forEach(tr => { const g = () => go('ll_region', { r: tr.dataset.r }); tr.onclick = g; tr.onkeydown = e => { if (e.key === 'Enter') g(); }; });
  fanChart('c_usfan', yrs, t, u.total_announced_grid_mw, 'MW');
  await usMap();
  const c = mk('c_usmap', {
    tooltip: { trigger: 'item', formatter: p => p.data ? `<b>${esc(p.data.r.name)}</b><br>${esc(p.data.r.iso)} · ${esc(p.data.r.iso)} · ${esc(p.data.r.stage_label)}<br>${p.data.r.announced_mw ? n(p.data.r.announced_mw) + ' MW' : 'MW not disclosed'}` : esc(p.name) },
    legend: { bottom: 0, data: Object.values(SECTOR).map(v => v[0]) },
    geo: { map: 'usa', roam: true, center: [-96.5, 38.2], zoom: 1.3, itemStyle: { areaColor: '#f3f4f1', borderColor: '#9aa39c' }, emphasis: { disabled: true } },
    series: Object.entries(SECTOR).map(([k, v]) => ({ name: v[0], type: 'scatter', coordinateSystem: 'geo', symbol: v[1], color: v[2], itemStyle: { borderColor: '#111', borderWidth: 1 },
      symbolSize: d => d[2] ? 6 + Math.sqrt(d[2]) / 3 : 7, data: LL.usRows.filter(r => r.sector === k && r.lat !== null).map(r => ({ value: [r.lon, r.lat, r.announced_mw || 0], r })) }))
  });
  c && c.on('click', p => p.data && p.data.r && go('ll_map', { q: p.data.r.name }));
};

/* ------------------------------------------------------------ region detail */
P.ll_region = async q => {
  await usData();
  const u = LL.us, rid = q.r && u.regions.find(x => x.id === q.r) ? q.r : 'PJM', r = u.regions.find(x => x.id === rid), yrs = u.years, i30 = yrs.indexOf(2030);
  const hist = r.eia930.filter(h => h.hours >= 8700), hy = hist.map(h => String(h.year));
  const rows = LL.usRows.filter(x => x.iso === rid);
  main.innerHTML = llHead(`${esc(r.label)}`, `Regional electricity demand and large loads · ${evidTag(r.evidence_level)}`, 'All US regions') + `
  <div class="controls"><label>Region<select id="f_reg">${u.regions.map(x => `<option value="${esc(x.id)}" ${x.id === rid ? 'selected' : ''}>${esc(x.id)} (${esc(x.evidence_level)} evidence)</option>`).join('')}</select></label>
    ${rid === 'ERCOT' ? '<a class="btn" href="#/ll">Open the ERCOT deep dive →</a>' : ''}</div>
  ${what(`${esc(r.evidence_note)} Annual energy (TWh) and peak demand (GW) are different quantities and are shown separately.`)}
  <div class="grid g2">
    <div class="card"><div class="hd"><h3>Annual electricity demand (TWh)</h3>${llKind('OBSERVED')}</div><div id="c_twh" class="chart" style="height:260px"></div></div>
    <div class="card"><div class="hd"><h3>Hourly peak demand (GW)</h3>${llKind('OBSERVED')}</div>${r.eia930_note ? `<p class="small">${esc(r.eia930_note)}</p>` : '<div id="c_pk" class="chart" style="height:260px"></div>'}</div>
  </div>
  ${srcLine([esc(u.meta.eia930.source), 'balancing authorities: ' + r.balancing_authorities.map(esc).join(', '), 'complete calendar years only'])}
  <div class="grid g2" style="margin-top:18px">
    <div class="card"><h3>What the grid operator or utilities expect ${llKind('OBSERVED')}</h3>
      ${r.official.map(o => `<div class="event"><b>${esc(o.name)}</b> <span class="small">(${esc(o.metric)})</span><div>${fmtPts(o)}</div>${o.note ? `<div class="small">${esc(o.note)}</div>` : ''}<div class="small">${src(o.source.url, o.source.publisher)} · ${esc(o.source.published)} · ${o.source.source_type === 'primary' ? '<b>primary</b>' : 'secondary'}</div></div>`).join('')}</div>
    <div class="card"><h3>Reported pipelines and queues ${llKind('OBSERVED')}</h3>
      ${r.pipelines.length ? r.pipelines.map(p => `<div class="event"><b>${esc(p.name)}: ${p.gw ? n(p.gw, 2) + ' GW' : esc(p.gw_range.join('–')) + ' GW'}</b> <span class="small">as of ${esc(p.date)}</span><div class="small">${esc(p.note)}</div><div class="small">${src(p.source.url, p.source.publisher)}</div></div>`).join('') : '<p class="small">No pipeline or queue total has been published for this region.</p>'}
      <p class="small">${rid === 'ERCOT' ? 'ERCOT publishes its queue by status, so GridFuture converts it into expected load (see the ERCOT deep dive).' : 'Shown as reported. GridFuture does not convert these into expected load, because no status breakdown is published and the same project often applies to several utilities.'}</p></div>
  </div>
  <div class="card" style="margin-top:18px"><div class="hd"><h3>Named projects in ${esc(rid)}: grid demand (MW)</h3>${llKind('MODEL')}</div>
    ${r.named.grid_mw ? `<div id="c_rfan" class="chart" style="height:320px"></div><p class="small">${r.named.n_projects} named projects (${r.named.n_mw_disclosed} with a published MW). 2030 P50 ${n(r.named.grid_mw.p50[i30])} MW, 80% range ${n(r.named.grid_mw.p10[i30])}–${n(r.named.grid_mw.p90[i30])} MW. This covers named projects only and is a floor for the region, not a regional forecast.</p>` : '<p>No named large-load project with a public MW figure was found for this region. That reflects thin public disclosure, not an absence of new load.</p>'}</div>
  ${rows.length ? `<div class="card" style="margin-top:18px;overflow:auto"><h3>Projects</h3><table class="tbl"><tr><th>Project</th><th>Place</th><th>Stage</th><th class="r">Published MW (definition)</th><th class="r">Expected grid MW 2030</th><th>Sources</th></tr>
    ${rows.map(x => `<tr><td><b>${esc(x.name)}</b><div class="small">${esc(x.developer)}${x.tenant ? ' · ' + esc(x.tenant) : ''}</div></td><td>${esc(x.city || x.county || '–')}</td><td>${stageTag(x.stage, x.stage_label)}${x.stage_note ? `<div class="small">${esc(x.stage_note)}</div>` : ''}</td>
      <td class="r">${mw(x.announced_mw)}<div class="small wrapdef">${esc(x.mw_definition.split(' (')[0])}</div></td><td class="r">${n(x.expected_grid_mw['2030'])}${x.grid_share < 1 ? `<div class="small">${x.grid_share === 0 ? 'behind the meter' : 'partly behind the meter'}</div>` : ''}${x.in_base_year_demand ? '<div class="small">already in base demand</div>' : ''}</td>
      <td class="small">${x.evidence.map(e => src(e.url, e.publisher)).join('<br>')}</td></tr>`).join('')}</table></div>` : ''}`;
  $('#f_reg').onchange = () => go('ll_region', { r: $('#f_reg').value });
  mk('c_twh', { grid: { left: 58, right: 30, top: 20, bottom: 30 }, tooltip: { trigger: 'axis', valueFormatter: v => n(v, 0) + ' TWh' }, xAxis: ax(hy), yAxis: Object.assign(ay('TWh'), { scale: true }), series: [lineSeries(rid, hist.map(h => h.twh), OI.blue, 'solid', 'circle', { endLabel: { show: false } })] });
  if (!r.eia930_note) mk('c_pk', { grid: { left: 58, right: 30, top: 20, bottom: 30 }, tooltip: { trigger: 'axis', valueFormatter: v => n(v, 1) + ' GW' }, xAxis: ax(hy), yAxis: Object.assign(ay('GW'), { scale: true }), series: [lineSeries(rid, hist.map(h => h.peak_gw), OI.verm, 'dashed', 'triangle', { endLabel: { show: false } })] });
  if (r.named.grid_mw) fanChart('c_rfan', yrs, r.named.grid_mw, r.named.announced_grid_mw, 'MW');
};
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
  main.innerHTML = llHead('ERCOT dashboard', 'How much of the announced large-load electricity demand in Texas will actually show up, where, and when?') + `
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
  await usData();
  const rows = LL.usRows, region = q.region || '';
  const sector = q.sector ?? (preset === 'dc' ? 'dc' : preset === 'ind' ? 'ind' : ''), stage = q.stage || '', text = (q.q || '').toLowerCase();
  const keep = r => (!sector || (sector === 'dc' ? !INDUSTRIAL.includes(r.sector) : sector === 'ind' ? INDUSTRIAL.includes(r.sector) : r.sector === sector))
    && (!stage || String(r.stage) === stage) && (!region || r.iso === region) && (!text || (r.name + ' ' + r.developer + ' ' + (r.county || '') + ' ' + (r.city || '') + ' ' + (r.state || '') + ' ' + (r.tenant || '')).toLowerCase().includes(text));
  const shown = rows.filter(keep);
  const title = preset === 'dc' ? 'Data center tracker' : preset === 'ind' ? 'Industrial demand tracker' : 'Large-load project map';
  const page = preset === 'dc' ? 'll_dc' : preset === 'ind' ? 'll_ind' : 'll_map';
  const tot = shown.reduce((a, r) => a + (r.in_base_year_demand ? 0 : r.capacity_basis_mw), 0), exp30 = shown.reduce((a, r) => a + r.expected_grid_mw['2030'], 0);
  main.innerHTML = llHead(title, `${shown.length} of ${rows.length} named US projects · ${n(tot)} MW announced (facility basis) · ${n(exp30)} MW expected on the grid in 2030 (probability-weighted)`, 'All US regions') + `
  ${what('Every row is a project named in a public source, with its stage, its MW exactly as published (and what the MW means), and links to the evidence. Projects with no published MW stay listed but add 0 MW: GridFuture never converts investment dollars into megawatts.')}
  <div class="controls">
    <label>Search<input id="f_q" value="${esc(q.q || '')}" placeholder="name, developer, city, state"></label>
    <label>Sector<select id="f_sec"><option value="">All</option><option value="dc" ${sector === 'dc' ? 'selected' : ''}>All data centres</option><option value="ind" ${sector === 'ind' ? 'selected' : ''}>All industrial</option>${Object.entries(SECTOR).map(([k, v]) => `<option value="${k}" ${k === sector ? 'selected' : ''}>${v[0]}</option>`).join('')}</select></label>
    <label>Region<select id="f_reg"><option value="">All US</option>${LL.us.regions.map(x => `<option value="${esc(x.id)}" ${x.id === region ? 'selected' : ''}>${esc(x.id)}</option>`).join('')}</select></label>
    <label>Stage<select id="f_stg"><option value="">All</option>${Object.entries(LL.s.stages).map(([k, v]) => `<option value="${k}" ${k === stage ? 'selected' : ''}>${STAGE_SYMBOL[k]} ${esc(v.label)}</option>`).join('')}</select></label>
    <button class="btn ghost" id="dl">Download CSV</button>
  </div>
  <div class="grid g2">
    <div class="card"><div class="hd"><h3>Where (approximate city or county location)</h3>${llKind('OBSERVED')}</div><div id="c_map" class="chart" style="height:440px"></div>
      <p class="small">Marker shape = sector; size = announced MW. ${rows.filter(r => r.lat === null).length} projects without a published site are not mapped. Boundaries: Natural Earth (public domain).</p></div>
    <div class="card"><div class="hd"><h3>Evidence</h3><span class="small">click a row or marker</span></div><div id="evid"><p class="small">Select a project to see its sources, MW definition and stage history.</p></div></div>
  </div>
  <div class="card" style="margin-top:18px;overflow:auto"><table class="tbl" id="tbl"><thead><tr><th>Project</th><th>Region</th><th>Place</th><th>Sector</th><th>Stage</th><th class="r">Announced (definition)</th><th class="r">P(complete)</th><th class="r">Expected grid MW 2030</th><th>Confidence</th></tr></thead><tbody>
  ${shown.map(r => `<tr data-id="${r.project_id}" tabindex="0"><td><b>${esc(r.name)}</b><div class="small">${esc(r.developer)}${r.tenant ? ' · ' + esc(r.tenant) : ''}</div></td><td>${esc(r.iso)}</td><td>${esc(r.city || r.county || '–')}</td><td>${esc(SECTOR[r.sector]?.[0] || r.sector)}</td><td>${stageTag(r.stage, r.stage_label)}</td>
    <td class="r">${mw(r.announced_mw)}<div class="small wrapdef">${esc(r.mw_definition.split(' (')[0].split('. ')[0])}</div>${r.in_base_year_demand ? '<div class="small">already in base demand</div>' : ''}</td><td class="r">${n(r.p_complete * 100)}% ${llKind('ASSUMPTION')}</td><td class="r">${n(r.expected_grid_mw['2030'])}${r.grid_share < 1 ? `<div class="small">${r.grid_share === 0 ? 'behind the meter' : 'partly behind the meter'}</div>` : ''}</td><td>${esc(r.confidence)}</td></tr>`).join('')}
  </tbody></table>
  ${srcLine(['GridFuture inventories: ERCOT v' + esc(LL.s.version) + ', US v' + esc(LL.us.version), 'company releases, regulators, Epoch AI and EEI, cited per project'])}</div>
  <div class="card" style="margin-top:18px"><h3>Excluded after checking the grid</h3><p class="small">Fermi America's 11 GW "HyperGrid" near Amarillo is served by Southwestern Public Service (Southwest Power Pool), not ERCOT, so it is not counted.</p></div>`;
  const upd = () => go(page, Object.fromEntries(Object.entries({ q: $('#f_q').value, region: $('#f_reg').value, sector: $('#f_sec').value, stage: $('#f_stg').value }).filter(([, v]) => v)));
  $('#f_reg').onchange = upd; $('#f_sec').onchange = upd; $('#f_stg').onchange = upd; $('#f_q').onchange = upd;
  $('#dl').onclick = () => csvDownload('gridfuture_us_large_loads.csv', shown, [['project_id', 'project_id'], ['iso', 'region'], ['state', 'state'], ['name', 'name'], ['developer', 'developer'], ['tenant', 'tenant'], ['county', 'county'], ['sector', 'sector'], ['stage', 'stage'], ['stage_label', 'stage_label'], ['announced_mw', 'announced_mw'], ['mw_definition', 'mw_definition'], ['capacity_basis_mw', 'capacity_basis_mw'], ['p_complete', 'p_complete_assumption'], [r => r.expected_grid_mw['2030'], 'expected_grid_mw_2030'], ['behind_the_meter', 'behind_the_meter'], ['confidence', 'confidence'], [r => r.evidence.map(e => e.url).join(' | '), 'evidence_urls']]);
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
  await usMap();
  const tx = region === 'ERCOT', focus = shown.filter(r => r.lat !== null);
  const ctr = tx ? [-99.5, 31.2] : region && focus.length ? [focus.reduce((a, r) => a + r.lon, 0) / focus.length, focus.reduce((a, r) => a + r.lat, 0) / focus.length] : [-96.5, 38.5];
  const c = mk('c_map', {
    tooltip: { trigger: 'item', formatter: p => p.data ? `<b>${esc(p.data.r.name)}</b><br>${esc(p.data.r.stage_label)}<br>${p.data.r.announced_mw ? n(p.data.r.announced_mw) + ' MW (' + esc(p.data.r.mw_definition.split('(')[0]) + ')' : 'MW not disclosed'}` : esc(p.name) },
    legend: { bottom: 0, data: Object.values(SECTOR).map(v => v[0]) },
    geo: { map: 'usa', roam: true, center: ctr, zoom: tx ? 4.2 : region ? 2.2 : 1.3, itemStyle: { areaColor: '#f3f4f1', borderColor: '#9aa39c' }, emphasis: { disabled: true }, label: { show: false } },
    series: Object.entries(SECTOR).map(([k, v]) => ({
      name: v[0], type: 'scatter', coordinateSystem: 'geo', symbol: v[1], color: v[2], itemStyle: { borderColor: '#111', borderWidth: 1 },
      symbolSize: d => d[2] ? 6 + Math.sqrt(d[2]) / 3 : 7,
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
  main.innerHTML = llHead('ERCOT energy outlook', 'Observed demand in ERCOT, PJM and MISO, and the ERCOT energy outlook. Every other region is on the Regions page.') + `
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
  await usData();
  const s = LL.s, v = (await api('v1/models/validation')).validation, ag = v.aggregate, d = v.dedupe;
  main.innerHTML = llHead('Research and methodology', 'How the numbers are made, what was tested, and what is not yet proven', 'All US regions') + `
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
  <div class="card" style="margin-top:18px"><h3>Nationwide coverage and duplicate check</h3>
    <p>The same project model runs in every region. Evidence differs: ${LL.us.regions.map(r => `${esc(r.id)} ${evidTag(r.evidence_level)}`).join(' · ')}.</p>
    <p class="small">Outside ERCOT, no operator publishes its large-load queue by status, so only named projects are modelled and utility pipelines are shown as reported. Stage probabilities are the same everywhere and are not validated outside Texas. Project MW outside Texas often comes from Epoch AI satellite estimates (labelled secondary) or the EEI large-load list.</p>
    <p>Duplicate check over all ${LL.us.duplicates.n} projects: ${LL.us.duplicates.merged.length} automatic merges; known phases of one campus kept apart on purpose: ${LL.us.duplicates.known_phases.map(m => `<span class="mono">${m.a} ↔ ${m.b}</span>`).join(', ') || 'none'}.</p>
    <table class="tbl"><tr><th>Pair for a person to check</th><th class="r">Similarity</th><th>Why it was not merged</th></tr>${LL.us.duplicates.review.map(r => `<tr><td class="mono">${r.a} ↔ ${r.b}</td><td class="r">${n(r.score * 100)}%</td><td class="small">${r.name_conflict ? 'Different names: ' + r.name_conflict.map(esc).join(', ') : 'Below the merge threshold'}${r.km !== null ? ' · ' + n(r.km, 0) + ' km apart' : ''}</td></tr>`).join('')}</table></div>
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
