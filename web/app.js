/* GridFuture AI front-end. Plain JavaScript, no build step: edit and refresh. */
const $ = (s, e = document) => e.querySelector(s);
const main = $('#main');
const S = { meta: null, scenario: 'current_policies', geo: false };
const COL = { coal: '#ec4647', gas: '#6a4ce2', other_fossil: '#f47230', hydro: '#257de0', nuclear: '#ee7fac', bio: '#008a17', solar: '#f2a600', wind: '#00b894' };
const STACK = ['coal', 'gas', 'other_fossil', 'hydro', 'nuclear', 'bio', 'solar', 'wind'];
const LAB = { coal: 'Coal', gas: 'Natural gas', other_fossil: 'Oil & other fossil', hydro: 'Hydro', nuclear: 'Nuclear', bio: 'Bioenergy & other renewables', solar: 'Solar', wind: 'Wind', bioenergy: 'Bioenergy', other_renewables: 'Other renewables' };
const INK2 = '#5c6470', GRID = '#e7e7e7';
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const n = (v, d = 0) => (v === null || v === undefined || Number.isNaN(v)) ? '–' : Number(v).toLocaleString('en-US', { maximumFractionDigits: d, minimumFractionDigits: d });
const sgn = (v, d = 1) => (v === null || v === undefined) ? '–' : (v > 0 ? '+' : '') + n(v, d);
const badge = k => `<span class="k k-${k}" title="${esc(S.meta?.kinds?.[k] || '')}">${{ OBSERVED: '● Observed', MODEL: '▲ Modelled', ASSUMPTION: '■ Assumption', SCENARIO: '◆ Scenario', ESTIMATE: '○ Estimate' }[k] || k}</span>`;
const what = t => `<div class="what"><b>What am I looking at?</b> ${t}</div>`;
const grp = g => { const o = {}; STACK.forEach(k => o[k] = k === 'bio' ? g.bioenergy.map((v, i) => (v || 0) + (g.other_renewables[i] || 0)) : g[k]); return o; };
const cname = iso => (S.meta.countries.find(c => c.iso3 === iso) || {}).name || iso;
const scnName = id => (S.meta.scenarios.find(s => s.id === id) || {}).name || id;

// On GitHub Pages the site reads precomputed answers (instant); anything not precomputed goes to the live engine on Render.
const LIVE = /github\.io$/.test(location.hostname) ? 'https://gridfuture-ai.onrender.com' : '';
const skey = p => 'sapi/' + p.replace(/[^A-Za-z0-9._-]/g, '_') + '.json';
let QA = null, wakeT = null;
function waking(on) { const w = document.getElementById('waking'); if (w) w.hidden = !on; }
async function api(path, body) {
  if (LIVE && !body) { try { const r = await fetch(skey(path)); if (r.ok) return await r.json(); } catch (e) { } }
  if (LIVE && path === 'assistant') { QA = QA || await fetch('sapi/assistant_answers.json').then(r => r.json()).catch(() => ({})); if (QA[body.question]) return QA[body.question]; }
  if (LIVE) { clearTimeout(wakeT); wakeT = setTimeout(() => waking(true), 2500); }
  let r;
  try { r = await fetch(LIVE + '/api/' + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined); }
  catch (e) { throw new Error(LIVE ? 'The live forecasting engine could not be reached. Please try again in a minute.' : e.message); }
  finally { if (LIVE) { clearTimeout(wakeT); waking(false); } }
  const j = await r.json();
  if (j && j.error) throw new Error(j.error);
  return j;
}
let charts = [];
function mk(id, opt) {
  const el = typeof id === 'string' ? document.getElementById(id) : id;
  if (!el) return;
  if (opt.legend && !Array.isArray(opt.legend)) {   // legend under the plot so it can wrap without hitting the axis title
    const rows = Math.ceil((opt.series || []).length * 150 / Math.max(el.clientWidth - 20, 200));
    const lg = Object.assign({}, opt.legend, { bottom: 0, left: 'center', textStyle: { color: INK2 }, itemWidth: 12, itemHeight: 12 }); delete lg.top;
    const g = Object.assign({ left: 58, right: 20, bottom: 30 }, opt.grid || {});
    opt = Object.assign({}, opt, { legend: lg, grid: Object.assign(g, { top: 34, bottom: (g.bottom || 30) + 8 + rows * 24 }) });
  }
  const c = echarts.init(el);
  c.setOption(Object.assign({ animation: false, textStyle: { fontFamily: getComputedStyle(document.body).fontFamily, color: '#191919' },
    grid: { left: 58, right: 20, top: 40, bottom: 36 }, tooltip: { trigger: 'axis', confine: true } }, opt));
  charts.push(c); return c;
}
addEventListener('resize', () => charts.forEach(c => c.resize()));
const ax = (years, name) => ({ type: 'category', data: years.map(String), axisLine: { lineStyle: { color: '#c2c2c2' } }, axisLabel: { color: INK2 }, name, nameTextStyle: { color: INK2 } });
const ay = name => ({ type: 'value', name, nameTextStyle: { color: INK2, align: 'left' }, axisLabel: { color: INK2 }, splitLine: { lineStyle: { color: GRID } } });
const split = (y, txt = 'Forecast →') => ({ silent: true, symbol: 'none', lineStyle: { color: '#8a94a3', type: 'dashed' }, label: { formatter: txt, color: INK2, position: 'insideEndTop' }, data: [{ xAxis: String(y) }] });

function mixChart(id, years, gen, splitYear, share = false) {
  const g = grp(gen);
  const tot = years.map((_, i) => STACK.reduce((a, k) => a + (g[k][i] || 0), 0));
  mk(id, { legend: { top: 0, textStyle: { color: INK2 }, itemWidth: 12, itemHeight: 12 }, grid: { left: 58, right: 20, top: 62, bottom: 30 },
    tooltip: { trigger: 'axis', confine: true, valueFormatter: v => share ? n(v, 1) + '%' : n(v, 1) + ' TWh' },
    xAxis: ax(years), yAxis: Object.assign(ay(share ? '% of generation' : 'TWh per year'), share ? { max: 100 } : {}),
    series: STACK.map((k, i) => ({ name: LAB[k], type: 'line', stack: 'a', symbol: 'none', lineStyle: { width: 1, color: '#fff' }, color: COL[k],
      areaStyle: { opacity: .92 }, data: g[k].map((v, j) => share ? (tot[j] ? v / tot[j] * 100 : 0) : v), markLine: i === 0 && splitYear ? split(splitYear) : undefined })) });
}
function bandChart(id, years, val, lo, hi, splitYear, unit, extra = []) {
  const i0 = years.indexOf(splitYear);
  const obs = val.map((v, i) => i <= i0 ? v : null), fc = val.map((v, i) => i >= i0 ? v : null);
  mk(id, { legend: { top: 0, textStyle: { color: INK2 } }, grid: { left: 62, right: 20, top: 44, bottom: 30 },
    tooltip: { trigger: 'axis', confine: true, formatter: p => { const i = p[0].dataIndex; return `<b>${years[i]}</b><br>${i <= i0 ? 'Observed' : 'Forecast'}: ${n(val[i], 1)} ${unit}` + (i > i0 && lo ? `<br>80% range: ${n(lo[i], 0)} – ${n(hi[i], 0)}` : '') + extra.map(e => e.data[i] != null ? `<br>${e.name}: ${n(e.data[i], 1)}` : '').join(''); } },
    xAxis: ax(years), yAxis: Object.assign(ay(unit), { scale: false }),
    series: [
      ...(lo ? [{ name: 'lo', type: 'line', stack: 'b', symbol: 'none', lineStyle: { opacity: 0 }, data: lo.map((v, i) => i >= i0 ? v : null), tooltip: { show: false }, legendHoverLink: false },
        { name: '80% uncertainty range', type: 'line', stack: 'b', symbol: 'none', lineStyle: { opacity: 0 }, areaStyle: { color: '#9dc8f7', opacity: .5 }, color: '#9dc8f7', data: hi.map((v, i) => i >= i0 ? v - lo[i] : null) }] : []),
      { name: 'Observed', type: 'line', symbol: 'none', color: '#191919', lineStyle: { width: 2 }, data: obs },
      { name: 'Forecast (central)', type: 'line', symbol: 'none', color: '#1f7a5c', lineStyle: { width: 2, type: 'dashed' }, data: fc, markLine: split(splitYear) },
      ...extra.map(e => ({ name: e.name, type: 'line', symbol: 'none', color: e.color, lineStyle: { width: 1.5, type: 'dotted' }, data: e.data })) ],
  });
  const c = charts[charts.length - 1];
  if (lo) c.setOption({ legend: { data: ['Observed', 'Forecast (central)', '80% uncertainty range', ...extra.map(e => e.name)] } });
}
function barH(id, labels, vals, unit, color = '#1f7a5c', signed = false) {
  mk(id, { grid: { left: 16, right: 60, top: 10, bottom: 24, containLabel: true }, tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: v => (signed ? sgn(v, 1) : n(v, 1)) + ' ' + unit },
    xAxis: Object.assign(ay(''), { name: unit, nameLocation: 'middle', nameGap: 24 }), yAxis: { type: 'category', data: labels, inverse: true, axisLabel: { color: '#191919', width: 190, overflow: 'break' }, axisLine: { lineStyle: { color: '#c2c2c2' } } },
    series: [{ type: 'bar', barMaxWidth: 16, data: vals.map(v => ({ value: v, itemStyle: { color: signed ? (v >= 0 ? '#1f7a5c' : '#f47230') : color, borderRadius: v >= 0 ? [0, 4, 4, 0] : [4, 0, 0, 4] } })),
      label: { show: true, position: 'right', color: '#191919', formatter: p => signed ? sgn(p.value, 1) : n(p.value, 1) } }] });
}
function tbl(rows, cols, cls = '') {
  if (!rows || !rows.length) return '<p class="small">No data.</p>';
  return `<div class="scroll ${cls}"><table><thead><tr>${cols.map(c => `<th class="${c.n ? 'n' : ''}">${c.t}</th>`).join('')}</tr></thead><tbody>` +
    rows.map(r => `<tr>${cols.map(c => `<td class="${c.n ? 'n' : ''}">${c.f ? c.f(r[c.k], r) : esc(r[c.k])}</td>`).join('')}</tr>`).join('') + '</tbody></table></div>';
}
const card = (title, kind, hint, id, cls = '') => `<div class="card"><div class="hd"><h2>${title}</h2>${kind ? badge(kind) : ''}</div><p class="hint">${hint || ''}</p><div id="${id}" class="chart ${cls}"></div></div>`;
const tile = (lab, val, ctx, kind) => `<div class="tile"><div class="lab">${lab} ${kind ? badge(kind) : ''}</div><div class="val">${val}</div><div class="ctx">${ctx || ''}</div></div>`;
const countrySelect = (id, sel) => `<select id="${id}">${S.meta.countries.filter(c => c.has_forecast).map(c => `<option value="${c.iso3}" ${c.iso3 === sel ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select>`;
const srcList = a => '<ul>' + a.map(s => `<li><a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.name)}</a></li>`).join('') + '</ul>';
const go = (r, p = {}) => { location.hash = '#/' + r + (Object.keys(p).length ? '?' + new URLSearchParams(p) : ''); };

/* ------------------------------------------------------------ pages */
const P = {};

P.home = async () => {
  const o = await api(`overview?scenario=current_policies&scope=WORLD`);
  const s = o.series, i = y => s.years.indexOf(y);
  main.innerHTML = `
  <section class="hero">
    <div class="eyebrow">Global electricity market intelligence</div>
    <h1><em>Foresight</em> for the world's <em>electricity</em>.</h1>
    <p>Where demand is heading in 200 countries to 2050, what will supply it, <b>why</b> the models think so, what could change it &ndash; and what it means for business and the climate.</p>
    <div class="cta"><a class="p" href="#/overview">Explore the world map</a><a class="s" href="#/simulator">Try a what-if</a></div>
  </section>
  <div class="grid g4">
    ${tile('World electricity demand, 2023', n(s.demand[i(2023)]) + ' <small>TWh</small>', 'Last year with data for nearly every country', 'OBSERVED')}
    ${tile('Forecast demand, 2035', n(s.demand[i(2035)]) + ' <small>TWh</small>', `80% range ${n(s.demand_lo[i(2035)])}–${n(s.demand_hi[i(2035)])} (indicative)`, 'MODEL')}
    ${tile('Clean electricity share', n(s.clean_share[i(2023)], 0) + '% → ' + n(s.clean_share[i(2035)], 0) + '%', '2023 observed → 2035 central forecast', 'MODEL')}
    ${tile('Coverage', S.meta.coverage.countries_forecast + ' <small>countries</small>', `of ${S.meta.coverage.countries_in_ember} in the source data; 11 scenarios to 2050`)}
  </div>
  <h2 class="sect">How it works, in <em>three steps</em></h2>
  <div class="grid g3 steps">
    <div class="card"><h3>We collect real data</h3>Electricity, population, income, climate and cost data from public sources (Ember, World Bank, IMF, NREL, US EIA). Nothing is made up; every download is logged.</div>
    <div class="card"><h3>Models forecast the future</h3>Statistical and machine-learning models forecast demand. A second engine projects which energy sources will supply it. A third works out the cheapest possible mix for comparison.</div>
    <div class="card"><h3>We explain and translate</h3>Every forecast answers ten questions (what, why, how sure, what could change it…). Then it is turned into market rankings and a calculator for companies.</div>
  </div>
  <h2 class="sect">How to <em>read</em> this site</h2>
  <div class="card">Every number carries one of four labels so you always know what kind of number it is:
    <p>${badge('OBSERVED')} really happened and was reported. ${badge('MODEL')} calculated by our models - an estimate with uncertainty. ${badge('ASSUMPTION')} a value we chose and state openly. ${badge('SCENARIO')} a "what if", not a prediction.</p>
    <p class="small">This is a research prototype built for a Duke University master's project. It is not investment advice. Known limitations are listed on the Methods page.</p></div>
  <h2 class="sect">Where to <em>go</em></h2>
  <div class="grid g3 navcards">
    ${[['overview', 'Global overview', 'World map, demand and energy mix to 2050.'], ['country', 'Country intelligence', 'A full profile for each of 200 countries.'], ['simulator', 'Future simulator', 'Change assumptions and watch the future change.'],
      ['explain', 'Prediction explorer', 'Pick any forecast and see why the model says so.'], ['opportunities', 'Market opportunities', 'Rank countries for developers, data centres, investors.'], ['assistant', 'Research assistant', 'Ask a question in plain English.']]
      .map(([r, t, d]) => `<a href="#/${r}"><div class="card"><h3 style="margin-top:0">${t} →</h3><span class="small">${d}</span></div></a>`).join('')}
  </div>`;
};

async function ensureGeo() {
  if (S.geo) return;
  const g = await (await fetch(LIVE ? 'sapi/world.geojson' : 'geo/world.geojson')).json();
  g.features.forEach(f => { const p = f.properties; p.name = (p.ISO_A3_EH && p.ISO_A3_EH !== '-99') ? p.ISO_A3_EH : p.ADM0_A3; });
  echarts.registerMap('world', g); S.geo = true;
}
const MAPM = { demand_twh: ['Electricity demand (TWh)', 0, v => n(v, v < 10 ? 1 : 0) + ' TWh'], growth_pct_yr: ['Demand growth (% a year from today)', 1, v => sgn(v, 1) + '% / yr'], clean_share: ['Clean electricity share (%)', 0, v => n(v, 0) + '%'], intensity_g_kwh: ['Carbon intensity (gCO2 per kWh)', 0, v => n(v, 0) + ' g/kWh'] };

P.overview = async (q) => {
  const scope = q.scope || 'WORLD', metric = q.metric || 'growth_pct_yr', year = +(q.year || 2035);
  const [o, feed, opp] = await Promise.all([api(`overview?scenario=${S.scenario}&scope=${encodeURIComponent(scope)}`), api('feed'), api(`opportunities?profile=developer&scenario=${S.scenario}`), ensureGeo()]);
  const s = o.series, i = y => s.years.indexOf(y);
  main.innerHTML = `<h1>Global overview</h1><p class="sub">${scope === 'WORLD' ? 'The world' : esc(scope)} · ${o.n_countries} countries · ${esc(scnName(S.scenario))}</p>
  ${what('The big picture: how much electricity is used, where it comes from, and where it is heading. History is <b>observed</b> data; everything after the dashed line is a <b>model forecast</b>. Change the scenario at the top to see a different future.')}
  <div class="controls">
    <label>Region<select id="scope"><option value="WORLD">World</option>${S.meta.regions.map(r => `<option ${r === scope ? 'selected' : ''}>${esc(r)}</option>`).join('')}</select></label>
    <label>Map shows<select id="metric">${Object.entries(MAPM).map(([k, v]) => `<option value="${k}" ${k === metric ? 'selected' : ''}>${v[0]}</option>`).join('')}</select></label>
    <label>Year<select id="year">${[2030, 2035, 2040, 2050].map(y => `<option ${y === year ? 'selected' : ''}>${y}</option>`).join('')}</select></label>
  </div>
  <div class="grid g4">
    ${tile('Demand 2023', n(s.demand[i(2023)]) + ' <small>TWh</small>', 'Observed', 'OBSERVED')}
    ${tile('Demand ' + year, n(s.demand[i(year)]) + ' <small>TWh</small>', `${sgn((s.demand[i(year)] / s.demand[i(2023)] - 1) * 100, 0)}% vs 2023`, 'MODEL')}
    ${tile('Clean share ' + year, n(s.clean_share[i(year)], 0) + '<small>%</small>', `was ${n(s.clean_share[i(2023)], 0)}% in 2023`, 'MODEL')}
    ${tile('Power emissions ' + year, n(s.emissions[i(year)]) + ' <small>MtCO2e</small>', `${sgn((s.emissions[i(year)] / s.emissions[i(2023)] - 1) * 100, 0)}% vs 2023`, 'MODEL')}
  </div>
  <div class="grid" style="margin-top:14px">${card(MAPM[metric][0] + ', ' + year, 'MODEL', 'Darker = higher. Hover for the value; click a country to open its profile. Grey = no forecast (too little data).', 'map', 'map')}</div>
  <div class="grid g2" style="margin-top:14px">
    ${card('Where the electricity comes from', '', 'Generation by source, in TWh per year. Left of the dashed line is observed; right is forecast.', 'mix', 'tall')}
    ${card('Electricity demand', '', 'Central forecast with an indicative 80% range (country ranges added together, which overstates it).', 'dem', 'tall')}
  </div>
  <div class="grid g2" style="margin-top:14px">
    <div class="card"><div class="hd"><h2>Fastest-growing markets to 2035</h2>${badge('MODEL')}</div><p class="hint">Countries above 5 TWh. Small systems can grow very fast from a low base.</p>
      ${tbl(o.movers.fastest, [{ k: 'name', t: 'Country', f: (v, r) => `<a href="#/country?iso=${r.iso3}">${esc(v)}</a>` }, { k: 'growth_pct_yr', t: '% a year', n: 1, f: v => n(v, 1) }, { k: 'added_twh', t: 'TWh added', n: 1, f: v => n(v, 0) }])}</div>
    <div class="card"><div class="hd"><h2>Largest absolute growth to 2035</h2>${badge('MODEL')}</div><p class="hint">Where the most new electricity will be needed.</p>
      ${tbl(o.movers.largest, [{ k: 'name', t: 'Country', f: (v, r) => `<a href="#/country?iso=${r.iso3}">${esc(v)}</a>` }, { k: 'added_twh', t: 'TWh added', n: 1, f: v => n(v, 0) }, { k: 'growth_pct_yr', t: '% a year', n: 1, f: v => n(v, 1) }])}</div>
  </div>
  <div class="grid g2" style="margin-top:14px">
    <div class="card"><div class="hd"><h2>Latest market developments</h2><a href="#/feed">All →</a></div><p class="hint">Top headlines by impact score from the monitoring engine.</p>
      ${feed.events.slice().sort((a, b) => b.impact_score - a.impact_score).slice(0, 5).map(e => `<div class="event"><a class="t" href="${esc(e.link)}" target="_blank" rel="noopener">${esc(e.title)}</a><div class="m">${esc(e.outlet)} · ${e.published.slice(0, 10)} · ${esc(e.type_label)}</div></div>`).join('') || '<p class="small">No events yet.</p>'}</div>
    <div class="card"><div class="hd"><h2>Emerging opportunities</h2><a href="#/opportunities">All →</a></div><p class="hint">Top markets for a renewable developer (default weights). A screen, not a recommendation to invest.</p>
      ${tbl(opp.rows.slice(0, 6), [{ k: 'name', t: 'Country', f: (v, r) => `<a href="#/country?iso=${r.iso3}">${esc(v)}</a>` }, { k: 'score', t: 'Score /100', n: 1, f: v => n(v, 0) }, { k: 'headline', t: 'Why' }])}</div>
  </div>`;
  ['scope', 'metric', 'year'].forEach(k => $('#' + k).onchange = () => go('overview', { scope: $('#scope').value, metric: $('#metric').value, year: $('#year').value }));
  const rows = o.map.filter(r => r.year === year), vals = rows.map(r => r[metric]).filter(v => v != null).sort((a, b) => a - b);
  const q95 = vals[Math.floor(vals.length * .95)] ?? 1, q05 = vals[Math.floor(vals.length * .05)] ?? 0;
  const c = mk('map', { tooltip: { trigger: 'item', formatter: p => p.data ? `<b>${esc(cname(p.name))}</b><br>${MAPM[metric][2](p.value)}` : `${esc(cname(p.name))}<br>No forecast` },
    visualMap: { min: Math.min(q05, 0), max: q95, calculable: true, orient: 'horizontal', left: 'center', bottom: 6, text: ['high', 'low'], textStyle: { color: INK2 }, inRange: { color: ['#edf6f0', '#b4dcc8', '#5fae8c', '#1f7a5c', '#0f3d2e'] } },
    series: [{ type: 'map', map: 'world', roam: true, scaleLimit: { min: 1, max: 8 }, top: 10, bottom: 54, itemStyle: { areaColor: '#eceff3', borderColor: '#fff', borderWidth: .6 }, emphasis: { label: { show: false }, itemStyle: { areaColor: '#f2a600' } }, select: { disabled: true },
      data: rows.map(r => ({ name: r.iso3, value: r[metric] })) }] });
  c.on('click', p => { if (p.data) go('country', { iso: p.name }); });
  mixChart('mix', s.years, s.gen, 2025);
  bandChart('dem', s.years, s.demand, s.demand_lo, s.demand_hi, 2025, 'TWh');
};

P.country = async (q) => {
  const iso = q.iso || 'USA';
  const c = await api(`country/${iso}?scenario=${S.scenario}`);
  const head = `<h1>Country intelligence</h1><div class="controls"><label>Country${countrySelect('iso', iso)}</label>
    <button class="btn ghost" onclick="go('explain',{iso:'${iso}',target:'demand'})">Why? Explain this forecast</button>
    <button class="btn ghost" onclick="go('simulator',{scope:'${iso}'})">Try a what-if</button></div>`;
  if (!c.has_forecast) { main.innerHTML = head + `<div class="warnbox">${esc(c.name)}: ${esc(c.reason)}</div>`; $('#iso').onchange = e => go('country', { iso: e.target.value }); return; }
  const s = c.series, T = c.last_obs_year, i = y => s.years.indexOf(y);
  const meth = {}; c.methods.forEach(m => { (meth[m.method] = meth[m.method] || {})[m.year] = m.demand_twh; });
  const mline = (k, name, color) => ({ name, color, data: s.years.map(y => y === T ? s.demand[i(T)] : (meth[k]?.[y] ?? null)) });
  const g = grp(s.gen), share = (k, y) => { const t = STACK.reduce((a, x) => a + g[x][i(y)], 0); return t ? g[k][i(y)] / t * 100 : 0; };
  const lpY = c.lp_year.filter(r => r.status === 'optimal');
  const lpShare = (y, k) => { const r = c.lp_tech.filter(x => x.year === y); const t = r.reduce((a, x) => a + x.gen_twh, 0); const v = r.filter(x => k === 'bio' ? ['bioenergy', 'other_renewables'].includes(x.tech) : x.tech === k).reduce((a, x) => a + x.gen_twh, 0); return t ? v / t * 100 : 0; };
  main.innerHTML = head + `<p class="sub"><b>${esc(c.name)}</b> · ${esc(c.region)} · ${esc(scnName(S.scenario))} · latest complete data year: ${T}</p>
  ${what('Everything we know and forecast about one country\'s electricity system. Observed history comes from Ember; the forecast is made by the models described on the Methods page.')}
  ${c.notes.map(x => `<div class="warnbox">⚠ ${esc(x)}</div>`).join('')}
  <div class="grid g4">
    ${tile('Demand ' + T, n(s.demand[i(T)], 1) + ' <small>TWh</small>', 'Observed', 'OBSERVED')}
    ${tile('Demand 2035', n(s.demand[i(2035)], 1) + ' <small>TWh</small>', `80% range ${n(s.demand_lo[i(2035)], 0)}–${n(s.demand_hi[i(2035)], 0)}`, 'MODEL')}
    ${tile('Clean share', n(s.clean_share[i(T)], 0) + '% → ' + n(s.clean_share[i(2035)], 0) + '%', `${T} → 2035`, 'MODEL')}
    ${tile('Carbon intensity', n(s.intensity[i(T)], 0) + ' → ' + n(s.intensity[i(2035)], 0), `gCO2 per kWh, ${T} → 2035`, 'MODEL')}
  </div>
  <div class="grid g2" style="margin-top:14px">
    ${card('Electricity demand', '', 'Black = observed. Dashed green = our central forecast. The shaded band is where we expect the truth to fall 8 times out of 10, based on past forecast errors. Dotted lines show what each individual method says.', 'dem', 'tall')}
    ${card('Generation by source', '', 'TWh per year. Fossil fuels fill whatever clean sources do not cover.', 'mix', 'tall')}
  </div>
  <div class="grid g2" style="margin-top:14px">
    ${card('Share of generation', '', 'The same data as a percentage of the total.', 'shr')}
    ${card('Installed capacity (GW)', '', 'Capacity is the size of the power plants (GW). It is not the same as the electricity they produce (TWh): a solar panel only runs at full power part of the day.', 'cap')}
  </div>
  <div class="grid g2" style="margin-top:14px">
    ${card('Power-sector emissions', '', 'Million tonnes of CO2-equivalent per year.', 'emi', 'short')}
    ${card('Carbon intensity of the grid', '', 'Grams of CO2 per kWh generated. This is what a company\'s location-based Scope 2 footprint follows.', 'int', 'short')}
  </div>
  <div class="grid g2" style="margin-top:14px">
    ${card('What drives the demand forecast', '', 'The forecast split into its building blocks. "Statistical" is the model blend; the others are stated add-ons.', 'parts')}
    ${card('Recent monthly data', 'OBSERVED', c.monthly.length ? 'Monthly generation by source (Ember). The freshest observed signal available.' : 'No monthly data is published for this country.', 'mon')}
  </div>
  <div class="card" style="margin-top:14px"><div class="hd"><h2>Likely path vs cheapest possible mix</h2>${badge('MODEL')}</div>
    <p class="hint">"Likely" follows how the country has actually been building. "Least cost" is what a planner minimising cost would build (using US technology costs and a simplified typical day). The gap between them shows where reality lags economics - or where the simple cost model misses real-world barriers.</p>
    ${tbl([2030, 2040, 2050].flatMap(y => lpY.find(r => r.year === y) ? [{ y, kind: 'Likely path', ...Object.fromEntries(STACK.map(k => [k, share(k, y)])) }, { y: '', kind: 'Least cost', ...Object.fromEntries(STACK.map(k => [k, lpShare(y, k)])), r: lpY.find(r => r.year === y) }] : []),
      [{ k: 'y', t: 'Year' }, { k: 'kind', t: '' }, ...STACK.map(k => ({ k, t: LAB[k].split(' ')[0] + ' %', n: 1, f: v => n(v, 0) })),
        { k: 'r', t: 'Modelled marginal cost', n: 1, f: v => v ? '$' + n(v.marginal_cost_usd_mwh, 0) + '/MWh' : '' }, { k: 'r', t: 'Batteries', n: 1, f: v => v ? n(v.battery_gw, 1) + ' GW' : '' }])}
    <details><summary>What held the least-cost answer back? (binding constraints)</summary>
      ${lpY.map(r => `<p><b>${r.year}</b>: ${(r.binding || []).map(b => esc(b.plain)).join(' ') || 'No binding limits.'}</p>`).join('')}
      <p class="small">Modelled marginal cost is the cost of supplying one more unit in the model. It is not a wholesale or retail price forecast.</p></details></div>
  <div class="card" style="margin-top:14px"><h2>How this country compares across scenarios (2035)</h2>
    ${tbl(c.scenario_range.filter(r => r.year === 2035).sort((a, b) => a.demand_twh - b.demand_twh), [{ k: 'scenario', t: 'Scenario', f: v => esc(scnName(v)) }, { k: 'demand_twh', t: 'Demand TWh', n: 1, f: v => n(v, 1) }, { k: 'clean_share', t: 'Clean %', n: 1, f: v => n(v, 0) }, { k: 'emissions_mt', t: 'Emissions Mt', n: 1, f: v => n(v, 1) }, { k: 'intensity_g_kwh', t: 'gCO2/kWh', n: 1, f: v => n(v, 0) }])}
    <h3>Sources</h3>${srcList(c.sources)}</div>`;
  $('#iso').onchange = e => go('country', { iso: e.target.value });
  bandChart('dem', s.years, s.demand, s.demand_lo, s.demand_hi, T, 'TWh', [mline('trend', 'Simple trend (baseline)', '#8a94a3'), mline('econ', 'Income-based model', '#f47230'), mline('ets', 'Time-series model', '#00b894'), mline('ml', 'Machine learning', '#6a4ce2')]);
  mixChart('mix', s.years, s.gen, T); mixChart('shr', s.years, s.gen, T, true);
  const cy = [T, 2030, 2040, 2050], cg = grp({ ...s.cap, bioenergy: s.cap.bioenergy.map(v => v || 0), other_renewables: s.cap.other_renewables.map(v => v || 0) });
  mk('cap', { legend: { top: 0, textStyle: { color: INK2 }, itemWidth: 12, itemHeight: 12 }, grid: { left: 50, right: 16, top: 62, bottom: 28 }, tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: v => n(v, 1) + ' GW' },
    xAxis: ax(cy.map((y, j) => j ? y : y + ' (obs.)')), yAxis: ay('GW'), series: STACK.map(k => ({ name: LAB[k], type: 'bar', stack: 'c', barMaxWidth: 46, color: COL[k], itemStyle: { borderColor: '#fff', borderWidth: 1 }, data: cy.map(y => cg[k][i(y)] || 0) })) });
  const one = (id, data, unit, color) => mk(id, { xAxis: ax(s.years), yAxis: ay(unit), tooltip: { trigger: 'axis', valueFormatter: v => n(v, 1) + ' ' + unit }, series: [{ type: 'line', symbol: 'none', color, lineStyle: { width: 2 }, data, markLine: split(T) }] });
  one('emi', s.emissions, 'MtCO2e', '#191919'); one('int', s.intensity, 'gCO2/kWh', '#1f7a5c');
  const pk = [['d_statistical', 'Statistical forecast', '#1f7a5c'], ['d_electrification', 'EVs & electric heating', '#f47230'], ['d_data_centres', 'Extra data centres', '#6a4ce2'], ['d_cooling', 'Extra cooling (climate)', '#f2a600'], ['d_approved_events', 'Approved events', '#00b894']];
  mk('parts', { legend: { top: 0, textStyle: { color: INK2 } }, grid: { left: 58, right: 16, top: 44, bottom: 28 }, tooltip: { trigger: 'axis', valueFormatter: v => n(v, 1) + ' TWh' }, xAxis: ax(c.parts.map(p => p.year)), yAxis: ay('TWh'),
    series: pk.map(([k, name, color]) => ({ name, type: 'line', stack: 'p', symbol: 'none', color, lineStyle: { width: 1, color: '#fff' }, areaStyle: { opacity: .9 }, data: c.parts.map(p => p[k]) })) });
  if (c.monthly.length) {
    const dates = [...new Set(c.monthly.map(m => m.date))].sort(), by = {};
    c.monthly.forEach(m => { const k = ['bioenergy', 'other_renewables'].includes(m.tech) ? 'bio' : m.tech; if (COL[k]) { (by[k] = by[k] || {}); by[k][m.date] = (by[k][m.date] || 0) + m.gen_twh; } });
    mk('mon', { legend: { top: 0, textStyle: { color: INK2 }, itemWidth: 12, itemHeight: 12 }, grid: { left: 50, right: 16, top: 62, bottom: 28 }, tooltip: { trigger: 'axis', valueFormatter: v => n(v, 2) + ' TWh' }, xAxis: ax(dates.map(d => d.slice(0, 7))), yAxis: ay('TWh / month'),
      series: STACK.filter(k => by[k]).map(k => ({ name: LAB[k], type: 'bar', stack: 'm', color: COL[k], data: dates.map(d => by[k][d] || 0) })) });
  } else $('#mon').outerHTML = '';
};

P.technology = async (q) => {
  const tech = q.tech || 'solar', tabs = [...S.meta.techs.map(t => [t.id, t.label]), ['storage', 'Battery storage']];
  const d = await api(`technology/${tech}?scenario=${S.scenario}`);
  const head = `<h1>Energy technology intelligence</h1><div class="controls"><label>Technology<select id="tech">${tabs.map(([k, l]) => `<option value="${k}" ${k === tech ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select></label></div>`;
  if (tech === 'storage') {
    const yrs = [2030, 2040, 2050], cur = d.lp_world.filter(r => r.scenario === S.scenario);
    main.innerHTML = head + what('Storage (batteries) does not generate electricity - it moves it from one time of day to another and loses a little on the way. So we keep it separate from generation.') + d.notes.map(x => `<div class="warnbox">${esc(x)}</div>`).join('') +
      `<div class="grid g2">${card('Batteries in the least-cost mix, world total', 'MODEL', 'GW of 4-hour batteries a cost-minimising planner would build, by scenario.', 'st1')}${card('Battery cost projection (4-hour system)', 'ESTIMATE', 'NREL Annual Technology Baseline 2024, moderate case, US dollars per kW.', 'st2')}</div>
      <div class="grid g2" style="margin-top:14px"><div class="card"><div class="hd"><h2>US storage pipeline: announced vs expected</h2>${badge('MODEL')}</div><p class="hint">Planned US storage projects (EIA) and how much our realisation model expects to be built. US only.</p>
      ${tbl(d.us_pipeline, [{ k: 'planned_year', t: 'Planned year', f: v => n(v) }, { k: 'projects', t: 'Projects', n: 1 }, { k: 'announced_mw', t: 'Announced MW', n: 1, f: v => n(v) }, { k: 'expected_mw', t: 'Expected MW', n: 1, f: v => n(v) }])}</div>
      <div class="card"><div class="hd"><h2>Largest least-cost battery fleets, 2050</h2>${badge('MODEL')}</div>${tbl(d.top, [{ k: 'name', t: 'Country' }, { k: 'battery_gw', t: 'GW', n: 1, f: v => n(v, 1) }])}<h3>Sources</h3>${srcList(d.sources)}</div></div>`;
    $('#tech').onchange = e => go('technology', { tech: e.target.value });
    const sc = [...new Set(d.lp_world.map(r => r.scenario))];
    mk('st1', { grid: { left: 8, right: 50, top: 30, bottom: 10, containLabel: true }, legend: { top: 0, textStyle: { color: INK2 } }, tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: v => n(v) + ' GW' }, xAxis: ay('GW'), yAxis: { type: 'category', inverse: true, data: sc.map(scnName), axisLabel: { width: 190, overflow: 'break' } },
      series: yrs.map((y, j) => ({ name: String(y), type: 'bar', color: ['#b4dcc8', '#5fae8c', '#155c45'][j], data: sc.map(s2 => (d.lp_world.find(r => r.scenario === s2 && r.year === y) || {}).battery_gw || 0) })) });
    mk('st2', { xAxis: ax(d.cost.map(r => r.year)), yAxis: ay('$ per kW'), tooltip: { trigger: 'axis', valueFormatter: v => '$' + n(v) }, series: [{ type: 'line', symbol: 'none', color: '#1f7a5c', lineStyle: { width: 2 }, data: d.cost.map(r => r.value) }] });
    return;
  }
  const s = d.series, yrs = s.map(r => r.year), last = d.top_now[0]?.y_now || 2024;
  main.innerHTML = head + `<p class="sub"><b>${esc(d.label)}</b> worldwide · ${esc(scnName(S.scenario))}</p>
  ${what('How one energy source is growing around the world: how much electricity it makes (TWh), how much is installed (GW), what it costs, and which countries lead.')}
  <div class="grid g2">${card('Electricity generated', '', 'World total, TWh per year. Observed, then forecast.', 't1')}${card('Share of world generation', '', 'Percent of all electricity.', 't2')}</div>
  <div class="grid g2" style="margin-top:14px">${card('Installed capacity', '', 'World total in GW. Capacity is plant size, not output.', 't3')}
    <div class="card"><div class="hd"><h2>Different futures</h2>${badge('SCENARIO')}</div><p class="hint">World generation from this source (TWh) in each scenario - and in the least-cost benchmark for 2050.</p>
    ${tbl(S.meta.scenarios.map(sc => ({ name: sc.name, ...Object.fromEntries([2030, 2040, 2050].map(y => [y, (d.by_scenario.find(r => r.scenario === sc.id && r.year === y) || {}).gen])), lc: (d.least_cost.find(r => r.scenario === sc.id && r.year === 2050) || {}).gen })),
      [{ k: 'name', t: 'Scenario' }, { k: 2030, t: '2030', n: 1, f: v => n(v) }, { k: 2040, t: '2040', n: 1, f: v => n(v) }, { k: 2050, t: '2050', n: 1, f: v => n(v) }, { k: 'lc', t: 'Least-cost 2050', n: 1, f: v => n(v) }])}</div></div>
  <div class="grid g3" style="margin-top:14px">
    <div class="card"><div class="hd"><h2>Biggest producers today</h2>${badge('OBSERVED')}</div>${tbl(d.top_now, [{ k: 'name', t: 'Country', f: (v, r) => `<a href="#/country?iso=${r.iso3}">${esc(v)}</a>` }, { k: 'g_now', t: 'TWh', n: 1, f: v => n(v, 1) }])}</div>
    <div class="card"><div class="hd"><h2>Most growth to 2035</h2>${badge('MODEL')}</div>${tbl(d.top_added, [{ k: 'name', t: 'Country', f: (v, r) => `<a href="#/country?iso=${r.iso3}">${esc(v)}</a>` }, { k: 'added', t: 'TWh added', n: 1, f: v => sgn(v, 1) }])}</div>
    <div class="card"><div class="hd"><h2>Highest output per GW</h2>${badge('OBSERVED')}</div><p class="hint">Capacity factor: how hard plants actually run (100% = flat out all year). A proxy for resource quality.</p>${tbl(d.best_cf, [{ k: 'name', t: 'Country' }, { k: 'cf', t: '%', n: 1, f: v => n(v, 0) }])}</div></div>
  <div class="grid g2" style="margin-top:14px">${d.lcoe.length ? card('Cost of electricity from new plants (world average)', 'OBSERVED', 'Levelised cost in $ per MWh (IRENA). Lower = cheaper.', 't4') : ''}${d.capex.length ? card('Projected cost to build', 'ESTIMATE', 'NREL ATB 2024 capital cost in $ per kW (US): conservative, moderate and advanced cases.', 't5') : ''}</div>
  <div class="card" style="margin-top:14px"><h3 style="margin-top:0">Sources</h3>${srcList(d.sources)}<p class="small">Free global data does not split rooftop from utility solar or onshore from offshore wind, so this platform does not either.</p></div>`;
  $('#tech').onchange = e => go('technology', { tech: e.target.value });
  const ck = tech === 'bioenergy' || tech === 'other_renewables' ? 'bio' : tech, color = COL[ck];
  const ln = (id, key, unit, d1 = 0) => mk(id, { xAxis: ax(yrs), yAxis: ay(unit), tooltip: { trigger: 'axis', valueFormatter: v => n(v, d1) + ' ' + unit }, series: [{ type: 'line', symbol: 'none', color, lineStyle: { width: 2 }, areaStyle: { opacity: .15 }, data: s.map(r => r[key]), markLine: split(2025) }] });
  ln('t1', 'gen', 'TWh'); ln('t2', 'share', '%', 1); ln('t3', 'cap', 'GW');
  if (d.lcoe.length) { const ks = [...new Set(d.lcoe.map(r => r.series))], ys = [...new Set(d.lcoe.map(r => r.year))].sort();
    mk('t4', { legend: { top: 0 }, xAxis: ax(ys), yAxis: ay('$ / MWh'), tooltip: { trigger: 'axis', valueFormatter: v => '$' + n(v, 0) }, series: ks.map((k, j) => ({ name: k.replace(/_/g, ' '), type: 'line', symbol: 'none', color: ['#1f7a5c', '#f47230'][j], lineStyle: { width: 2 }, connectNulls: true, data: ys.map(y => (d.lcoe.find(r => r.series === k && r.year === y) || {}).usd_mwh ?? null) })) }); }
  if (d.capex.length) { const ys = [...new Set(d.capex.map(r => r.year))].sort();
    mk('t5', { legend: { top: 0 }, xAxis: ax(ys), yAxis: ay('$ / kW'), tooltip: { trigger: 'axis', valueFormatter: v => '$' + n(v, 0) }, series: ['Conservative', 'Moderate', 'Advanced'].map((k, j) => ({ name: k, type: 'line', symbol: 'none', color: ['#f47230', '#1f7a5c', '#6a4ce2'][j], lineStyle: { width: 2, type: j === 1 ? 'solid' : 'dashed' }, data: ys.map(y => (d.capex.find(r => r.scenario === k && r.year === y) || {}).value ?? null) })) }); }
};

const LEVERS = [['demand_mult', .5, 1.5, .05], ['dc_twh_2035', 0, 3000, 100], ['ev_heat_mult', 0, 2.5, .1], ['solar_wind_cost', .5, 1.5, .05], ['fossil_price', .5, 3, .1], ['carbon_price', 0, 200, 5], ['nuclear_mult', 1, 4, .5], ['build_mult', .4, 2, .1], ['delay_years', 0, 5, 1], ['vre_cap', .5, .9, .05]];
const LNAME = { demand_mult: ['Demand growth', '1.0 = central forecast. 1.2 = demand grows 20% more.'], dc_twh_2035: ['Extra AI / data-centre demand', 'Extra world data-centre use by 2035, in TWh (shared by country size). For scale: the world uses about 31,000 TWh today.'], ev_heat_mult: ['Electric vehicles & heating', 'How strongly cars and heating switch to electricity. 1.0 = central.'], solar_wind_cost: ['Solar, wind & battery cost', '1.0 = central. 0.75 = 25% cheaper, so more gets built.'], fossil_price: ['Gas & coal prices', '1.0 = recent 10-year average. 2.0 = twice as expensive.'], carbon_price: ['Carbon price ($ per tonne CO2)', 'A charge on pollution: pushes coal out, pulls clean power in.'], nuclear_mult: ['Nuclear build-out', '1.0 = recent trend. 3.0 = three times faster (only where nuclear exists).'], build_mult: ['Grid & transmission build speed', 'Below 1 = bottlenecks slow new solar and wind. Above 1 = faster.'], delay_years: ['Renewable project delays (years)', 'Years before new solar and wind start arriving.'], vre_cap: ['Grid limit on solar + wind', 'Largest share of generation solar plus wind may reach. 0.70 = central.'] };

P.simulator = async (q) => {
  const scope = q.scope || 'WORLD', base = S.meta.base_levers;
  const cur = Object.assign({}, base, (S.meta.scenarios.find(s => s.id === S.scenario) || {}).levers || {});
  main.innerHTML = `<h1>Future market simulator</h1><p class="sub">Change the assumptions, press Run, and the models recalculate the future in a second or two.</p>
  ${what('A "what if" machine. Each slider is one assumption about the future. The charts compare <b>your scenario</b> with the <b>central case</b>, and the table underneath tells you how much each slider mattered on its own.')}
  <div class="grid" style="grid-template-columns:minmax(280px,360px) minmax(0,1fr)">
    <div class="card"><h2>Your assumptions ${badge('ASSUMPTION')}</h2>
      <div class="controls" style="margin-top:8px"><label>Where<select id="scope"><option value="WORLD">World</option>${S.meta.regions.map(r => `<option ${r === scope ? 'selected' : ''}>${esc(r)}</option>`).join('')}<optgroup label="Countries">${S.meta.countries.filter(c => c.has_forecast).map(c => `<option value="${c.iso3}" ${c.iso3 === scope ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</optgroup></select></label>
      <label>Start from<select id="preset">${S.meta.scenarios.map(s => `<option value="${s.id}" ${s.id === S.scenario ? 'selected' : ''}>${esc(s.name)}</option>`).join('')}</select></label></div>
      ${LEVERS.map(([k, a, b, st]) => `<div class="slider"><span class="nm">${LNAME[k][0]}</span><input type="range" id="lv_${k}" min="${a}" max="${b}" step="${st}" value="${cur[k]}" aria-label="${LNAME[k][0]}"><output id="o_${k}">${cur[k]}</output><span class="ds">${LNAME[k][1]}</span></div>`).join('')}
      <div class="slider"><span class="nm">Climate</span><select id="lv_climate" style="grid-column:1/3"><option value="ssp245">Middle-of-the-road warming</option><option value="ssp585" ${cur.climate === 'ssp585' ? 'selected' : ''}>Hot world (more air-conditioning)</option></select></div>
      <button class="btn" id="run">Run simulation</button> <button class="btn ghost" id="reset">Reset</button></div>
    <div id="simout"><div class="loading">Running…</div></div></div>`;
  const read = () => { const lv = { climate: $('#lv_climate').value }; LEVERS.forEach(([k]) => lv[k] = +$('#lv_' + k).value); return lv; };
  const setL = lv => { LEVERS.forEach(([k]) => { $('#lv_' + k).value = lv[k]; $('#o_' + k).textContent = lv[k]; }); $('#lv_climate').value = lv.climate; };
  LEVERS.forEach(([k]) => $('#lv_' + k).oninput = e => $('#o_' + k).textContent = e.target.value);
  $('#preset').onchange = e => { setL(Object.assign({}, base, S.meta.scenarios.find(s => s.id === e.target.value).levers)); run(); };
  $('#reset').onclick = () => { setL(base); run(); };
  async function run() {
    const out = $('#simout'); out.innerHTML = '<div class="loading">Running the models…</div>';
    try {
      const r = await api('simulate', { scope: $('#scope').value, levers: read() }), a = r.result, b = r.baseline, i = y => a.years.indexOf(y);
      const dlt = (x, y, d = 0, u = '') => `<span class="${x - y >= 0 ? 'up' : 'down'}">${sgn(x - y, d)}${u} vs central</span>`;
      out.innerHTML = `<div class="grid g3">
        ${tile('Demand 2050', n(a.demand[i(2050)]) + ' <small>TWh</small>', dlt(a.demand[i(2050)], b.demand[i(2050)]), 'SCENARIO')}
        ${tile('Clean share 2050', n(a.clean_share[i(2050)], 0) + '<small>%</small>', dlt(a.clean_share[i(2050)], b.clean_share[i(2050)], 1, ' pts'), 'SCENARIO')}
        ${tile('Emissions 2050', n(a.emissions[i(2050)]) + ' <small>Mt</small>', dlt(a.emissions[i(2050)], b.emissions[i(2050)]), 'SCENARIO')}</div>
        <div class="grid g2" style="margin-top:14px">${card('Your scenario: generation by source', 'SCENARIO', 'TWh per year.', 's1')}${card('Clean electricity share', 'SCENARIO', 'Your scenario (solid) against the central case (dashed).', 's2')}</div>
        <div class="grid g2" style="margin-top:14px">${card('Power emissions', 'SCENARIO', 'MtCO2e per year.', 's3')}${card('Demand', 'SCENARIO', 'TWh per year.', 's4')}</div>
        <div class="card" style="margin-top:14px"><h2>How much did each assumption matter?</h2><p class="hint">Each row changes only that one slider and compares with the central case, so you can see its individual effect. ${esc(r.note)}</p>
        ${r.effects.length ? tbl(r.effects, [{ k: 'name', t: 'Assumption', f: (v, e) => `<b>${esc(v)}</b><br><span class="small">${esc(e.how)}</span>` }, { k: 'value', t: 'You set', n: 1, f: (v, e) => `${v} <span class="small">(central ${e.central})</span>` }, { k: 'd_demand_2050', t: 'Demand 2050 (TWh)', n: 1, f: v => sgn(v, 0) }, { k: 'd_clean_2050', t: 'Clean share 2050 (pts)', n: 1, f: v => sgn(v, 1) }, { k: 'd_emissions_2050', t: 'Emissions 2050 (Mt)', n: 1, f: v => sgn(v, 0) }]) : '<p class="small">All sliders are at their central values, so your scenario equals the central case. Move a slider and run again.</p>'}</div>
        ${r.least_cost ? `<div class="card" style="margin-top:14px"><div class="hd"><h2>Cheapest possible mix under your assumptions</h2>${badge('MODEL')}</div><p class="hint">Solved live by the optimisation engine (HiGHS) for this country. A benchmark, not a prediction.</p>
          ${tbl(r.least_cost, [{ k: 'year', t: 'Year' }, ...['solar', 'wind', 'gas', 'coal', 'nuclear', 'hydro'].map(k => ({ k: 'gen', t: LAB[k] + ' TWh', n: 1, f: v => n(v[k], 0) })), { k: 'battery_gw', t: 'Batteries GW', n: 1, f: v => n(v, 1) }, { k: 'marginal_cost_usd_mwh', t: 'Marginal cost $/MWh', n: 1, f: v => n(v, 0) }, { k: 'emissions_mt', t: 'Emissions Mt', n: 1, f: v => n(v, 0) }])}
          ${r.least_cost.map(x => `<p class="small"><b>${x.year} limits that mattered:</b> ${x.binding.map(b => esc(b.plain)).join(' ') || 'none'}</p>`).join('')}</div>` : ''}`;
      mixChart('s1', a.years, a.gen, null);
      const two = (id, k, unit, d1 = 0) => mk(id, { legend: { top: 0 }, xAxis: ax(a.years), yAxis: ay(unit), tooltip: { trigger: 'axis', valueFormatter: v => n(v, d1) + ' ' + unit }, series: [{ name: 'Your scenario', type: 'line', symbol: 'none', color: '#1f7a5c', lineStyle: { width: 2 }, data: a[k] }, { name: 'Central case', type: 'line', symbol: 'none', color: '#8a94a3', lineStyle: { width: 2, type: 'dashed' }, data: b[k] }] });
      two('s2', 'clean_share', '%', 1); two('s3', 'emissions', 'Mt'); two('s4', 'demand', 'TWh');
    } catch (e) { out.innerHTML = `<p class="err">${esc(e.message)}</p>`; }
  }
  $('#run').onclick = run; $('#scope').onchange = run; run();
};

const TARGETS = [['demand', 'Electricity demand'], ['solar', 'Solar generation'], ['wind', 'Wind generation'], ['gas', 'Natural gas generation'], ['coal', 'Coal generation'], ['nuclear', 'Nuclear generation'], ['hydro', 'Hydro generation'], ['clean_share', 'Clean electricity share'], ['emissions', 'Power-sector emissions']];
P.explain = async (q) => {
  const iso = q.iso || 'IND', target = q.target || 'solar', year = +(q.year || 2035);
  const d = await api(`explain?iso=${iso}&target=${target}&year=${year}&scenario=${S.scenario}`), a = d.answers, u = d.unit;
  const qa = (i, t, body) => `<div class="card qa"><h3><span class="num">${i}</span>${t}</h3>${body}</div>`;
  main.innerHTML = `<h1>AI prediction explorer</h1><p class="sub">Pick any forecast. The platform answers the same ten questions about it, using numbers calculated by the models - never invented by a chatbot.</p>
  <div class="controls"><label>Country${countrySelect('iso', iso)}</label><label>Prediction<select id="target">${TARGETS.map(([k, l]) => `<option value="${k}" ${k === target ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
    <label>Year<select id="year">${[2030, 2035, 2040, 2050].map(y => `<option ${y === year ? 'selected' : ''}>${y}</option>`).join('')}</select></label></div>
  <div class="grid g2">
    ${qa(1, 'What is being predicted?', `<p style="font-size:16px">${esc(a.q1_what.text)}</p>${badge('MODEL')}`)}
    ${qa(2, 'Why is this the predicted outcome?', `<p>${esc(a.q2_why.text)}</p>`)}
  </div>
  <div class="grid g2" style="margin-top:14px">
    ${qa(6, 'Which factors had the greatest influence?', `<div id="fac" class="chart short"></div><p class="small">Bars add up to the total change of ${sgn(a.q6_factors.check.change, 1)} ${u} (check: ${sgn(a.q6_factors.check.sum, 1)}). ${esc(a.q6_factors.note)}</p>
      <details><summary>See the detail behind each factor</summary>${a.q6_factors.items.map(f => `<p><b>${esc(f.factor)}</b> ${badge(f.kind)} ${sgn(f.contribution, 1)} ${u}<br><span class="small">${esc(f.detail)}</span></p>`).join('')}</details>`)}
    ${qa(8, 'What could prove it wrong? (sensitivity test)', `<div id="tor" class="chart short"></div><p class="small">Each bar re-runs the model with one assumption pushed low and high. Longer bar = the forecast depends more on it.</p><ul>${a.q8_invalidate.slice(-2).map(x => `<li>${esc(x)}</li>`).join('')}</ul>`)}
  </div>
  <div class="grid g2" style="margin-top:14px">
    ${qa(3, 'How was it calculated?', `<p>${esc(a.q3_how.text)}</p><a href="#/methodology">Full methodology →</a>`)}
    ${qa(7, 'How uncertain is it?', `<p><b>${n(a.q7_uncertainty.low, 1)} – ${n(a.q7_uncertainty.high, 1)} ${u}</b><br><span class="small">${esc(a.q7_uncertainty.kind)}</span></p><p>${esc(a.q7_uncertainty.text)}</p>`)}
    ${qa(4, 'Which data sources support it?', srcList(a.q4_sources))}
    ${qa(5, 'Which assumptions influenced it?', `<ul>${a.q5_assumptions.map(x => `<li>${esc(x)} ${badge('ASSUMPTION')}</li>`).join('')}</ul>`)}
    ${qa(9, 'What other outcomes are possible?', tbl(a.q9_alternatives.scenarios, [{ k: 'scenario', t: 'Scenario' }, { k: 'value', t: u, n: 1, f: v => n(v, 1) }]) + (a.q9_alternatives.least_cost ? `<p>Least-cost benchmark (${a.q9_alternatives.least_cost.year}): <b>${n(a.q9_alternatives.least_cost.value, 1)} ${u}</b></p>` : '') + `<p class="small">${esc(a.q9_alternatives.note)}</p>`)}
    ${qa(10, 'What does it mean for business?', `<ul>${a.q10_business.items.map(x => `<li>${esc(x)}</li>`).join('')}</ul><p class="small">${esc(a.q10_business.note)}</p>`)}
  </div>
  ${d.extra && d.extra.shap ? `<div class="card" style="margin-top:14px"><div class="hd"><h2>Inside the machine-learning model (SHAP)</h2>${badge('MODEL')}</div><p class="hint">${esc(d.extra.shap_note)} Right = pushes this country's growth above the average country; left = below.</p><div id="shap" class="chart"></div></div>` : ''}`;
  ['iso', 'target', 'year'].forEach(k => $('#' + k).onchange = () => go('explain', { iso: $('#iso').value, target: $('#target').value, year: $('#year').value }));
  const f = a.q6_factors.items.filter(x => Math.abs(x.contribution) > 1e-9);
  barH('fac', f.map(x => x.factor), f.map(x => x.contribution), u, null, true);
  const sv = d.sensitivity.filter(x => x.swing > 1e-9).slice(0, 7);
  mk('tor', { grid: { left: 8, right: 30, top: 28, bottom: 24, containLabel: true }, legend: { top: 0 }, tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: v => sgn(v, 1) + ' ' + u },
    xAxis: Object.assign(ay(''), { name: 'change in forecast (' + u + ')', nameLocation: 'middle', nameGap: 24 }), yAxis: { type: 'category', inverse: true, data: sv.map(x => x.label), axisLabel: { width: 220, overflow: 'break', color: '#191919' } },
    series: [{ name: 'Low setting', type: 'bar', stack: 't', color: '#f47230', barMaxWidth: 14, data: sv.map(x => x.low) }, { name: 'High setting', type: 'bar', stack: 't', color: '#1f7a5c', barMaxWidth: 14, data: sv.map(x => x.high) }] });
  if (d.extra && d.extra.shap) barH('shap', d.extra.shap.map(x => x.plain), d.extra.shap.map(x => x.shap * 100), '% effect on predicted growth (log points × 100)', null, true);
};

P.feed = async (q) => {
  const [f, revs] = await Promise.all([api('feed'), api('revisions')]);
  const sort = q.sort || 'impact', type = q.type || '';
  let ev = f.events.filter(e => !type || e.type === type);
  ev.sort((a, b) => sort === 'impact' ? b.impact_score - a.impact_score : b.published.localeCompare(a.published));
  const types = [...new Map(f.events.map(e => [e.type, e.type_label])).entries()];
  const live = revs.filter(r => r.kind === 'live'), A0 = q.a || (revs.find(r => r.kind === 'reconstructed') || revs[0]).run_id, B0 = q.b || live[live.length - 1].run_id, ciso = q.iso || 'DEU';
  const cmp = await api(`revisions/compare?a=${A0}&b=${B0}&iso=${ciso}`);
  const pending = f.events.filter(e => e.review === 'needs_review');
  main.innerHTML = `<h1>Global intelligence feed</h1><p class="sub">The monitoring engine reads public news feeds every 6 hours and checks the data sources daily. It never changes a forecast on its own because of a headline: big items wait here for a human to approve.</p>
  ${what('Three things: (1) proposals waiting for your decision, (2) ranked energy headlines with the facts pulled out of them, and (3) a record of how and why forecasts have changed.')}
  <div class="controls"><button class="btn" id="refresh">Check for news and data updates now</button><span class="small" id="rstat">${f.rebuild.running ? 'Forecasts are being recalculated…' : ''}</span></div>
  <div class="card"><div class="hd"><h2>Waiting for your review (${pending.length})</h2>${badge('ASSUMPTION')}</div><p class="hint">Large demand announcements. Approving adds the proposed demand to that country's forecast, re-runs all models (about a minute) and logs the change below.</p>
    ${pending.map(e => `<div class="event"><a class="t" href="${esc(e.link)}" target="_blank" rel="noopener">${esc(e.title)}</a><div class="m">${esc(e.outlet)} · ${e.published.slice(0, 10)} · ${esc(e.verification)}</div>
      <div class="warnbox"><b>Proposed change:</b> add ${n(e.proposal.twh, 2)} TWh a year to ${esc(f.names[e.proposal.iso3] || e.proposal.iso3)} from ${e.proposal.start_year}.<br><span class="small">${esc(e.proposal.basis)}</span></div>
      <button class="btn small" data-rev="approve" data-id="${e.id}">Approve and re-forecast</button> <button class="btn ghost small" data-rev="reject" data-id="${e.id}">Reject</button></div>`).join('') || '<p class="small">Nothing waiting.</p>'}
    ${f.adjustments.length ? `<h3>Approved so far</h3>${tbl(f.adjustments, [{ k: 'title', t: 'Event' }, { k: 'iso3', t: 'Country', f: v => esc(f.names[v] || v) }, { k: 'twh', t: 'TWh / yr', n: 1 }, { k: 'start_year', t: 'From', n: 1 }])}` : ''}</div>
  <div class="grid" style="grid-template-columns:minmax(0,3fr) minmax(0,2fr);margin-top:14px">
    <div class="card"><div class="hd"><h2>Headlines (${ev.length})</h2></div>
      <div class="controls"><label>Sort by<select id="sort"><option value="impact">Impact score</option><option value="date" ${sort === 'date' ? 'selected' : ''}>Newest</option></select></label>
      <label>Type<select id="type"><option value="">All</option>${types.map(([k, l]) => `<option value="${k}" ${k === type ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select></label></div>
      <div class="scroll" style="max-height:900px">${ev.slice(0, 80).map(e => `<div class="event"><a class="t" href="${esc(e.link)}" target="_blank" rel="noopener">${esc(e.title)}</a>
        <div class="m">${esc(e.outlet)} · ${e.published.slice(0, 10)} · <span class="pill ${e.corroborated_by.length || e.reliability >= .9 ? 'ok' : 'warn'}">${esc(e.verification)}</span></div>
        <div class="m"><span class="pill">${esc(e.type_label)}</span>${e.countries.map(c => `<a class="pill" href="#/country?iso=${c}">${esc(f.names[c] || c)}</a>`).join('')}${e.techs.map(t => `<span class="pill">${esc(t)}</span>`).join('')}${e.companies.map(t => `<span class="pill">${esc(t)}</span>`).join('')}${e.capacity_gw ? `<span class="pill">${n(e.capacity_gw, 2)} GW</span>` : ''}</div>
        <div class="m">Impact ${n(e.impact_score, 0)} = relevance ${e.relevance} · size ${n(e.materiality, 0)} · source reliability ${n(e.reliability * 100)}%. ${esc(e.materiality_note)}</div></div>`).join('')}</div>
      <p class="small">Facts are pulled from headlines by keyword rules, which can mis-tag. Only the headline, link, date and outlet are stored.</p></div>
    <div>
      <div class="card"><h2>Are the data sources up to date?</h2><p class="hint">Checked ${esc((f.data_status.checked_at || '').slice(0, 16).replace('T', ' '))} UTC. Sources update on their own schedule - annual data does not change every day.</p>
        ${tbl(f.data_status.sources || [], [{ k: 'key', t: 'Dataset' }, { k: 'publishes', t: 'Updates' }, { k: 'update_available', t: 'Status', f: v => v ? '<span class="pill warn">New version at source</span>' : v === false ? '<span class="pill ok">Up to date</span>' : '<span class="pill">Unknown</span>' }])}
        <p class="small">To pull a new version: <span class="mono">./run.sh update</span></p>
        <h3>Sources monitored</h3>${tbl(f.feeds, [{ k: 'outlet', t: 'Outlet' }, { k: 'why', t: 'Type' }, { k: 'reliability', t: 'Reliability', n: 1, f: v => n(v * 100) + '%' }])}</div>
      <div class="card" style="margin-top:14px"><h2>How have forecasts changed?</h2><p class="hint">Every forecast run is archived. Pick two runs to compare. The archive began with this platform's first run, so the "earlier" run offered now is a reconstruction using only data up to 2023.</p>
        <div class="controls"><label>Earlier<select id="ra">${revs.map(r => `<option value="${r.run_id}" ${r.run_id === A0 ? 'selected' : ''}>${esc(r.label)}</option>`).join('')}</select></label><label>Later<select id="rb">${revs.map(r => `<option value="${r.run_id}" ${r.run_id === B0 ? 'selected' : ''}>${esc(r.label)}</option>`).join('')}</select></label><label>Country${countrySelect('riso', ciso)}</label></div>
        <h3>World demand (TWh)</h3>${tbl(cmp.world, [{ k: 'year', t: 'Year' }, { k: 'demand_twh_a', t: 'Earlier', n: 1, f: v => n(v) }, { k: 'demand_twh_b', t: 'Later', n: 1, f: v => n(v) }, { k: 'x', t: 'Change', n: 1, f: (v, r) => sgn((r.demand_twh_b / r.demand_twh_a - 1) * 100, 1) + '%' }])}
        ${cmp.country ? `<h3>${esc(cmp.country.name)}</h3>${tbl(cmp.country.years, [{ k: 'year', t: 'Year' }, { k: 'demand_twh_a', t: 'Earlier TWh', n: 1, f: v => n(v, 1) }, { k: 'demand_twh_b', t: 'Later TWh', n: 1, f: v => n(v, 1) }, { k: 'x', t: 'Change', n: 1, f: (v, r) => sgn((r.demand_twh_b / r.demand_twh_a - 1) * 100, 1) + '%' }])}
          <p><b>Why it changed:</b></p><ul>${cmp.country.why.map(w => `<li>${esc(w)}</li>`).join('') || '<li>No recorded cause (identical inputs).</li>'}</ul>` : ''}
        <h3>Biggest changes to 2035 demand</h3>${tbl(cmp.top_changes.slice(0, 8), [{ k: 'name', t: 'Country' }, { k: 'd_twh', t: 'TWh', n: 1, f: v => sgn(v, 1) }, { k: 'd_pct', t: '%', n: 1, f: v => sgn(v, 1) }])}
        <details><summary>All archived runs</summary>${tbl(revs, [{ k: 'label', t: 'Run' }, { k: 'created_at', t: 'Created', f: v => esc(v.slice(0, 16).replace('T', ' ')) }, { k: 'note', t: 'Reason' }])}</details></div>
    </div></div>`;
  const nav = () => go('feed', { sort: $('#sort').value, type: $('#type').value, a: $('#ra').value, b: $('#rb').value, iso: $('#riso').value });
  ['sort', 'type', 'ra', 'rb', 'riso'].forEach(k => $('#' + k).onchange = nav);
  $('#refresh').onclick = async () => { $('#rstat').textContent = 'Checking…'; try { const r = await api('feed/refresh', {}); $('#rstat').textContent = `${r.new} new headline(s).`; route(); } catch (e) { $('#rstat').textContent = e.message; } };
  main.querySelectorAll('[data-rev]').forEach(b => b.onclick = async () => { b.disabled = true; try { await api('feed/review', { id: b.dataset.id, action: b.dataset.rev }); if (b.dataset.rev === 'approve') alert('Approved. All forecasts are being recalculated in the background (about a minute). Reload this page afterwards to see the new archived run.'); route(); } catch (e) { alert(e.message); } });
};

P.opportunities = async (q) => {
  const profile = q.profile || 'developer', region = q.region || '';
  let w = q.w ? JSON.parse(q.w) : null;
  const d = await api(`opportunities?profile=${profile}&scenario=${S.scenario}&region=${encodeURIComponent(region)}${w ? '&weights=' + encodeURIComponent(JSON.stringify(w)) : ''}`);
  main.innerHTML = `<h1>Market opportunities</h1><p class="sub">Countries ranked for a type of company. You control what matters.</p>
  ${what('A screening tool. Each country gets a 0–100 score on seven criteria (its rank among all countries). Your weights combine them into one score. <b>A high score means "worth a closer look" - never "guaranteed profit".</b>')}
  <div class="grid" style="grid-template-columns:minmax(260px,330px) minmax(0,1fr)">
    <div class="card"><h2>Who are you?</h2><div class="controls" style="margin-top:8px"><label>Company type<select id="profile">${Object.entries(d.profiles).map(([k, v]) => `<option value="${k}" ${k === profile ? 'selected' : ''}>${esc(v.name)}</option>`).join('')}</select></label>
      <label>Region<select id="region"><option value="">All regions</option>${S.meta.regions.map(r => `<option ${r === region ? 'selected' : ''}>${esc(r)}</option>`).join('')}</select></label></div>
      <h3>What matters to you? ${badge('ASSUMPTION')}</h3>
      ${Object.entries(d.criteria).map(([k, l]) => `<div class="slider"><span class="nm" style="font-weight:500">${esc(l)}</span><input type="range" min="0" max="50" step="5" id="w_${k}" value="${d.weights[k]}" aria-label="${esc(l)}"><output id="wo_${k}">${d.weights[k]}</output></div>`).join('')}
      <button class="btn" id="apply">Update ranking</button> <button class="btn ghost" id="wreset">Defaults</button>
      <p class="small" style="margin-top:10px">${esc(d.method)}</p><p class="small"><b>Not scored:</b> political, regulatory and currency risk (no licensed data connected).</p></div>
    <div><div class="warnbox">${esc(d.caveat)}</div>
      ${d.rows.map((r, i) => `<div class="card" style="margin-bottom:10px"><div class="hd"><h2>${i + 1}. <a href="#/country?iso=${r.iso3}">${esc(r.name)}</a> <span class="small">${esc(r.region)}</span></h2><div style="text-align:right"><b style="font-size:20px">${n(r.score, 0)}</b><span class="small"> / 100</span></div></div>
        <div class="bar" role="img" aria-label="Score ${n(r.score, 0)} out of 100"><i style="width:${r.score}%"></i></div><p style="margin:8px 0 4px">${esc(r.headline)}</p>
        <details><summary>Evidence, risks and next steps</summary>
          <div class="grid g2"><div><h3>Evidence ${badge('MODEL')}</h3><ul>${r.evidence.map(x => `<li>${esc(x)}</li>`).join('')}</ul>
            <h3>Estimated environmental effect</h3><p class="small">Each TWh of clean power added here would avoid roughly ${n(r.metrics.avoided_mt_per_twh * 1000, 0)} thousand tonnes of CO2 a year at the 2035 grid average (estimate; the true marginal effect differs).</p></div>
          <div><h3>Risks and unknowns</h3><ul>${r.risks.map(x => `<li>${esc(x)}</li>`).join('')}</ul><h3>Next steps / due diligence</h3><ul>${r.next_steps.map(x => `<li>${esc(x)}</li>`).join('')}</ul></div></div>
          <h3>Score by criterion (0–100 rank)</h3>${Object.entries(d.criteria).map(([k, l]) => `<div class="small" style="display:grid;grid-template-columns:300px 1fr 40px;gap:8px;align-items:center"><span>${esc(l.split(' (')[0])}</span><div class="bar"><i style="width:${r.parts[k]}%;background:#84b9f3"></i></div><span>${n(r.parts[k], 0)}</span></div>`).join('')}
          <p><a href="#/explain?iso=${r.iso3}&target=demand">Why is demand forecast to change? →</a></p></details></div>`).join('')}</div></div>`;
  Object.keys(d.criteria).forEach(k => $('#w_' + k).oninput = e => $('#wo_' + k).textContent = e.target.value);
  $('#profile').onchange = e => go('opportunities', { profile: e.target.value, region: $('#region').value });
  $('#region').onchange = e => go('opportunities', { profile, region: e.target.value, ...(q.w ? { w: q.w } : {}) });
  $('#apply').onclick = () => go('opportunities', { profile, region: $('#region').value, w: JSON.stringify(Object.fromEntries(Object.keys(d.criteria).map(k => [k, +$('#w_' + k).value]))) });
  $('#wreset').onclick = () => go('opportunities', { profile, region: $('#region').value });
};

P.assistant = async () => {
  const ex = await api('assistant/examples');
  main.innerHTML = `<h1>AI research assistant</h1><p class="sub">Ask in plain English. Answers are built only from this platform's data and model results, and every fact is labelled and sourced.</p>
  ${what('First the platform looks up the facts in its own database. If a Claude API connection is set up, Claude then rewrites them in friendlier language - and its text is rejected automatically if it contains any number that is not in the looked-up facts. Without a connection you get the plain version.')}
  <div class="chips">${ex.map(e => `<button class="chip">${esc(e)}</button>`).join('')}</div>
  <div class="chat" id="chat"></div>
  <form id="askf" class="controls" style="margin-top:14px"><input type="text" id="qin" placeholder="e.g. What will Brazil's electricity mix look like in 2040?" style="flex:1;min-width:260px" aria-label="Your question"><button class="btn">Ask</button></form>`;
  const chat = $('#chat');
  async function ask(t) {
    if (!t.trim()) return;
    chat.insertAdjacentHTML('beforeend', `<div class="msg u">${esc(t)}</div><div class="msg a pend">Looking that up…</div>`);
    const pend = chat.lastElementChild;
    try {
      const r = await api('assistant', { question: t });
      pend.outerHTML = `<div class="msg a"><p style="margin-top:0">${esc(r.text)}</p>
        ${r.facts.length ? `<details open><summary>Facts used (${r.facts.length})</summary>${tbl(r.facts, [{ k: 'label', t: 'Fact' }, { k: 'value', t: 'Value' }, { k: 'kind', t: 'Type', f: v => badge(v) }, { k: 'source', t: 'Source', f: v => `<a href="${esc(v.url)}" ${v.url.startsWith('#') ? '' : 'target="_blank" rel="noopener"'}>${esc(v.name)}</a>` }])}</details>` : ''}
        <p class="small">${r.mode === 'claude' ? 'Wording by Claude from the verified facts above (numbers checked).' : r.mode === 'template' ? 'Plain answer assembled directly from the database.' : ''} ${r.links.map(l => `<a href="${l}">Open the related page →</a>`).join(' ')}</p></div>`;
    } catch (e) { pend.outerHTML = `<div class="msg a err">${esc(e.message)}</div>`; }
    chat.lastElementChild.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }
  main.querySelectorAll('.chip').forEach(c => c.onclick = () => ask(c.textContent));
  $('#askf').onsubmit = e => { e.preventDefault(); ask($('#qin').value); $('#qin').value = ''; };
};

P.value = async (q) => {
  main.innerHTML = `<h1>Corporate value calculator</h1><p class="sub">Enter your company's electricity use to see what different futures could mean for your costs and emissions.</p>
  ${what('A rough, transparent estimate - not a quote. It uses the grid forecasts for the country you choose. Every result says how it was calculated. <b>None of these benefits has been demonstrated with a real customer.</b>')}
  <div class="grid" style="grid-template-columns:minmax(260px,340px) minmax(0,1fr)">
    <form class="card" id="vf"><h2>Your company</h2>
      <div class="controls" style="flex-direction:column;align-items:stretch;margin-top:8px">
      <label>Country of operations${countrySelect('v_iso', q.iso || 'USA')}</label>
      <label>Electricity used per year (MWh)<input type="number" id="v_mwh" value="50000" min="1"></label>
      <label>Average price you pay ($ per MWh)<input type="number" id="v_price" value="90" min="1"></label>
      <label>Share of your bill that follows wholesale energy cost (%)<input type="number" id="v_exp" value="50" min="0" max="100"></label>
      <label>Share you plan to cover with a renewable contract / PPA (%)<input type="number" id="v_ppa" value="40" min="0" max="100"></label>
      <label>Target year<select id="v_year"><option>2030</option><option>2040</option><option>2050</option></select></label></div>
      <button class="btn">Calculate</button><p class="small">Uses the scenario selected at the top of the page.</p></form>
    <div id="vout"></div></div>`;
  async function calc(e) {
    e && e.preventDefault();
    const out = $('#vout'); out.innerHTML = '<div class="loading">Calculating…</div>';
    try {
      const r = await api('value', { iso3: $('#v_iso').value, annual_mwh: +$('#v_mwh').value, price_usd_mwh: +$('#v_price').value, exposed_share: +$('#v_exp').value / 100, ppa_share: +$('#v_ppa').value / 100, year: +$('#v_year').value, scenario: S.scenario });
      const em = r.emissions, c = r.cost, p = r.ppa;
      out.innerHTML = `<div class="grid g3">
        ${tile('Your electricity emissions today', n(em.now_t) + ' <small>tCO2</small>', `${n(em.now_intensity)} gCO2/kWh grid (${em.now_year})`, 'ESTIMATE')}
        ${tile('In ' + r.year + ' if you change nothing', n(em.future_t) + ' <small>tCO2</small>', `${sgn((em.future_t / em.now_t - 1) * 100, 0)}% as the grid changes`, 'MODEL')}
        ${tile('Annual electricity bill', '$' + n(c.annual_bill), `$${n(c.exposed_energy_cost)} follows wholesale energy cost`)}</div>
        <div class="card" style="margin-top:14px"><div class="hd"><h2>Financial exposure across futures</h2>${badge('SCENARIO')}</div><p class="hint">${esc(c.label)}</p><div id="vc" class="chart"></div></div>
        <div class="grid g2" style="margin-top:14px">
          <div class="card"><div class="hd"><h2>Renewable contract (PPA) - indicative</h2>${badge('ESTIMATE')}</div>
            <p>Cheapest new-build option in ${esc(r.country)}: <b>${p.tech}</b> at about <b>$${n(p.indicative_cost_usd_mwh, 0)}/MWh</b> (solar $${n(p.both.solar, 0)}, wind $${n(p.both.wind, 0)}).</p>
            <p>Covering ${n(p.covered_mwh)} MWh: indicative saving <b>$${n(p.indicative_saving_usd)}</b> a year; contractual (market-based) emissions claim <b>${n(p.claimed_avoided_t)} tCO2</b>.</p><p class="small">${esc(p.label)}</p></div>
          <div class="card"><h2>Location-based vs market-based</h2><p>Your <b>location-based</b> footprint is your MWh × the grid's average intensity - it only falls when the grid gets cleaner or you use less.</p><p>Your <b>market-based</b> footprint can fall when you sign a contract for clean power. Both are reported under the GHG Protocol; they answer different questions.</p>
            <p class="small">${esc(em.label)}</p><p class="small"><b>${esc(r.demonstrated)}</b></p><h3>Sources</h3>${srcList(r.sources)}</div></div>`;
      const sc = c.scenarios.slice().sort((a, b) => a.cost_change_usd - b.cost_change_usd);
      barH('vc', sc.map(x => x.scenario), sc.map(x => x.cost_change_usd), '$ per year vs central case', null, true);
    } catch (err) { out.innerHTML = `<p class="err">${esc(err.message)}</p>`; }
  }
  $('#vf').onsubmit = calc; calc();
};

P.methodology = async () => {
  const [m, r] = await Promise.all([api('methodology'), api('realization')]);
  const v = m.validation, mname = { trend: 'Simple trend (baseline)', ets: 'Time-series model', econ: 'Income-based regression', ml: 'Machine learning', ensemble: 'Blend (used in the product)' };
  const piv = (rows, key) => Object.keys(mname).map(k => ({ method: mname[k], ...Object.fromEntries([1, 3, 5, 10].map(h => [h, (rows.find(x => x.method === k && x.h === h) || {})[key]])) }));
  const ab = [...new Set(m.bt_ablation.map(x => x.feature_set))].map(fs => ({ fs, ...Object.fromEntries([1, 3, 5, 10].map(h => [h, (m.bt_ablation.find(x => x.feature_set === fs && x.h === h) || {}).mape_pct])) }));
  const pipe = {}; r.pipeline.forEach(p => { const o = pipe[p.tech] = pipe[p.tech] || { tech: p.tech, a: 0, e: 0, n: 0 }; o.a += p.announced_mw; o.e += p.expected_mw; o.n += p.projects; });
  const hc = [{ k: 1, t: '1 yr', n: 1, f: x => n(x, 1) }, { k: 3, t: '3 yrs', n: 1, f: x => n(x, 1) }, { k: 5, t: '5 yrs', n: 1, f: x => n(x, 1) }, { k: 10, t: '10 yrs', n: 1, f: x => n(x, 1) }];
  const ev = r.evaluation;
  main.innerHTML = `<h1>Research, methods and validation</h1><p class="sub">How the numbers are made, how well the models did when tested on the past, and what this platform cannot do. Run ${esc(v.run_at.slice(0, 16).replace('T', ' '))} UTC.</p>
  ${what('The honesty page. Before trusting a forecast, check how the same method would have done in the past ("backtesting"). We show the results - including where fancier models did <b>not</b> beat simple ones.')}
  <div class="grid g4">${tile('Countries forecast', v.coverage.countries_forecast, `of ${v.coverage.countries_in_ember} in source data`)}${tile('Optimisations solved', n(v.consistency.lp_solved), `${v.consistency.lp_infeasible} infeasible`)}${tile('Fuel totals check', 'Pass', `largest gap ${v.consistency.max_abs_gap_sum_of_fuels_vs_total_twh.toExponential(1)} TWh`)}${tile('Explanation check', 'Pass', `SHAP values add up to the model output (gap ${v.shap_additivity_max_gap.toExponential(1)})`)}</div>
  <div class="card" style="margin-top:14px"><h2>1. Does the demand forecast work? (backtest)</h2><p class="hint">We pretended it was 2005, 2008, 2011, 2014, 2017 and 2019, forecast forward using only data available then, and compared with what happened. Error = average % miss, weighted by country size (WAPE). Lower is better. ${(m.bt_demand.find(x => x.h === 5) || {}).n} country-forecasts at 5 years.</p>
    ${tbl(piv(m.bt_demand, 'wape_pct'), [{ k: 'method', t: 'Method' }, ...hc])}
    <details><summary>Unweighted average error (MAPE) - small countries count equally</summary>${tbl(piv(m.bt_demand, 'mape_pct'), [{ k: 'method', t: 'Method' }, ...hc])}</details>
    <p><b>Reading it:</b> the blend is the most accurate at every horizon, but the gain over the simple trend is modest at 1 year and larger at 5–10 years. The income-based regression alone is <i>worse</i> than the simple time-series model at 3–5 years.</p>
    <h3>Are the uncertainty ranges honest?</h3><p class="hint">Ranges were set using early test years and checked on later ones. A well-calibrated 80% range should contain the truth about 80% of the time.</p>
    ${tbl(m.bt_coverage, [{ k: 'h', t: 'Years ahead' }, { k: 'n', t: 'Cases', n: 1 }, { k: 'target_pct', t: 'Target %', n: 1 }, { k: 'actual_coverage_pct', t: 'Actually inside %', n: 1 }])}</div>
  <div class="grid g2" style="margin-top:14px">
    <div class="card"><h2>2. Does adding more data help?</h2><p class="hint">The machine-learning model re-trained with more and more datasets. Average % error (MAPE).</p>${tbl(ab, [{ k: 'fs', t: 'Data given to the model' }, ...hc])}<p class="small">Income data helps clearly at long horizons. Climate data adds almost nothing measurable. More data is not automatically better.</p></div>
    <div class="card"><h2>3. Does the energy-mix engine work?</h2><p class="hint">Started in 2013, 2016 and 2018, given actual demand, and compared fuel shares 5 years later. Error in percentage points. "Naive" = assume shares never change.</p>
      ${tbl(m.bt_mix, [{ k: 'tech', t: 'Source', f: x => esc(LAB[x] || 'All sources') }, { k: 'model_wmae_pp', t: 'Model (weighted)', n: 1, f: x => n(x, 2) }, { k: 'naive_wmae_pp', t: 'Naive (weighted)', n: 1, f: x => n(x, 2) }, { k: 'model_mae_pp', t: 'Model (simple avg)', n: 1, f: x => n(x, 2) }, { k: 'naive_mae_pp', t: 'Naive (simple avg)', n: 1, f: x => n(x, 2) }])}
      <p class="small"><b>Honest result:</b> weighted by country size the model beats the naive baseline, mainly on coal, solar and wind. On a simple average across all countries it is slightly <i>worse</i> - it struggles with small, volatile systems (hydro and oil swings).</p></div></div>
  <div class="card" style="margin-top:14px"><div class="hd"><h2>4. Announced vs actually built (project realisation model)</h2>${badge('MODEL')}</div><p class="hint">${esc(r.scope)} ${n(ev.n_train)} planned generators to train, ${n(ev.n_test)} later ones to test. The same generator can appear in more than one yearly list, so cases are not fully independent.</p>
    <div class="grid g4">${tile('Announced in test set', n(ev.mw_announced_gw, 0) + ' <small>GW</small>', '')}${tile('Actually built', n(ev.mw_actual_gw, 0) + ' <small>GW</small>', n(ev.mw_actual_gw / ev.mw_announced_gw * 100, 0) + '% of announced', 'OBSERVED')}${tile('Model predicted', n(ev.mw_predicted_gw, 0) + ' <small>GW</small>', 'before seeing outcomes', 'MODEL')}${tile('Skill (AUC)', n(ev.auc_model, 2), `status-only rule: ${n(ev.auc_status_only, 2)}; 0.5 = coin flip`)}</div>
    <div class="grid g2" style="margin-top:14px"><div><h3>Calibration: do "70% chances" happen 70% of the time?</h3><div id="rel" class="chart short"></div><p class="small">Brier score ${n(ev.brier_model, 3)} (lower is better) vs ${n(ev.brier_status_only, 3)} using status alone and ${n(ev.brier_base_rate, 3)} for a constant guess. The model is somewhat over-confident in the 40–70% range.</p></div>
      <div><h3>What history shows, by development stage</h3>${tbl(r.by_status, [{ k: 'plain', t: 'Stage when listed' }, { k: 'n', t: 'Projects', n: 1, f: x => n(x) }, { k: 'built_share', t: 'Built %', n: 1, f: x => n(x * 100, 0) }, { k: 'median_delay_months', t: 'Typical delay (months)', n: 1, f: x => n(x, 0) }])}</div></div>
    <h3>Today's US pipeline: announced vs expected</h3>${tbl(Object.values(pipe).sort((a, b) => b.a - a.a), [{ k: 'tech', t: 'Technology' }, { k: 'n', t: 'Projects', n: 1, f: x => n(x) }, { k: 'a', t: 'Announced GW', n: 1, f: x => n(x / 1000, 1) }, { k: 'e', t: 'Expected GW', n: 1, f: x => n(x / 1000, 1) }, { k: 'x', t: 'Expected %', n: 1, f: (x, row) => n(row.e / row.a * 100, 0) }])}
    <div class="warnbox">Outside the United States no project-level outcome data is connected, so the platform shows <b>no project probabilities</b> there. Data-centre announcements use stated assumptions (70% utilisation, 50% chance of being built), not a trained model.</div></div>
  <div class="grid g2" style="margin-top:14px">
    <div class="card"><h2>5. Assumptions you should know about ${badge('ASSUMPTION')}</h2><h3>Scenarios</h3>${tbl(m.scenarios, [{ k: 'name', t: 'Scenario', f: (x, row) => `<b>${esc(x)}</b><br><span class="small">${esc(row.plain)}</span>` }, { k: 'levers', t: 'What is changed', f: x => `<span class="mono">${esc(JSON.stringify(x).replace(/[{}"]/g, '').replace(/,/g, ', ') || 'nothing (central)')}</span>` }])}
      <details><summary>Mix-engine and optimisation parameters</summary><pre class="mono" style="white-space:pre-wrap">${esc(JSON.stringify({ mix_engine: m.assumptions, least_cost_engine: m.lp_assumptions }, null, 1))}</pre></details></div>
    <div class="card"><h2>6. What this platform cannot do</h2><ul>${m.limitations.map(x => `<li>${esc(x)}</li>`).join('')}</ul><p class="small">Countries without a forecast: ${esc(S.meta.not_forecast.join(', '))}.</p></div></div>
  <div class="card" style="margin-top:14px"><h2>7. Data sources and licences</h2><p class="hint">Every dataset investigated: whether it is connected, how often it updates, and whether commercial use is allowed. Full detail in DATA_SOURCES.md.</p>
    ${tbl(m.sources, [{ k: 'name', t: 'Source', f: (x, row) => `<a href="${esc(row.url)}" target="_blank" rel="noopener">${esc(x)}</a><br><span class="small">${esc(row.publisher)}</span>` }, { k: 'used_in_gridfuture', t: 'Connected?', f: x => String(x).toLowerCase() === 'true' ? '<span class="pill ok">Connected</span>' : '<span class="pill">Not yet</span>' }, { k: 'update_frequency', t: 'Updates' }, { k: 'licence', t: 'Licence' }, { k: 'commercial_use', t: 'Commercial use', f: x => `<span class="pill ${/Allowed|Public/.test(x) ? 'ok' : /Restricted|Requires/.test(x) ? 'bad' : 'warn'}">${esc(x)}</span>` }])}
    <details><summary>Download log (what was actually retrieved, and when)</summary>${tbl(m.ingest, [{ k: 'key', t: 'File' }, { k: 'status', t: 'Status' }, { k: 'retrieved_at', t: 'Retrieved (UTC)', f: x => esc(String(x).slice(0, 16).replace('T', ' ')) }, { k: 'bytes', t: 'Bytes', n: 1, f: x => n(x) }, { k: 'url', t: 'URL', f: x => `<span class="mono">${esc(String(x).slice(0, 70))}</span>` }])}</details></div>`;
  mk('rel', { grid: { left: 52, right: 16, top: 30, bottom: 44 }, legend: { top: 0 }, tooltip: { trigger: 'axis', valueFormatter: x => n(x, 0) + '%' },
    xAxis: Object.assign(ax(ev.reliability.map(b => n(b.predicted * 100, 0) + '%')), { name: 'Model said: chance of being built', nameLocation: 'middle', nameGap: 28 }), yAxis: Object.assign(ay('% actually built'), { max: 100 }),
    series: [{ name: 'What happened', type: 'line', color: '#1f7a5c', symbolSize: 8, lineStyle: { width: 2 }, data: ev.reliability.map(b => b.observed * 100) }, { name: 'Perfect calibration', type: 'line', symbol: 'none', color: '#8a94a3', lineStyle: { type: 'dashed', width: 1.5 }, data: ev.reliability.map(b => b.predicted * 100) }] });
};

/* ------------------------------------------------------------ router */
async function route() {
  const [name, qs] = (location.hash.replace(/^#\//, '') || 'll_us').split('?');
  const q = Object.fromEntries(new URLSearchParams(qs || ''));
  charts.forEach(c => c.dispose()); charts = [];
  document.querySelectorAll('.side a[data-r]').forEach(a => a.classList.toggle('on', a.dataset.r === name));
  $('.side').classList.remove('open');
  document.body.classList.toggle('llmode', name.startsWith('ll'));
  main.innerHTML = '<div class="loading">Loading…</div>';
  try { await (P[name] || P.ll_us)(q); } catch (e) { main.innerHTML = `<h1>Something went wrong</h1><p class="err">${esc(e.message)}</p>${LIVE ? '' : '<p>Is the server running? Start it with <span class="mono">./run.sh</span></p>'}`; console.error(e); }
  main.focus({ preventScroll: true }); scrollTo(0, 0);
}
(async function init() {
  try {
    S.meta = await api('meta');
    const sel = $('#scenario');
    sel.innerHTML = S.meta.scenarios.map(s => `<option value="${s.id}">${esc(s.name)}</option>`).join('');
    const upd = () => { $('#scnplain').textContent = (S.meta.scenarios.find(s => s.id === S.scenario) || {}).plain || ''; };
    sel.onchange = () => { S.scenario = sel.value; upd(); route(); }; upd();
    $('#runinfo').innerHTML = `Forecasts last run<br>${esc(S.meta.run_at.slice(0, 16).replace('T', ' '))} UTC<br>${S.meta.coverage.countries_forecast} countries · to ${S.meta.forecast_end}`;
    $('#menuBtn').onclick = () => $('.side').classList.toggle('open');
    addEventListener('hashchange', route); route();
  } catch (e) { main.innerHTML = `<h1>Cannot reach the GridFuture server</h1><p class="err">${esc(e.message)}</p>`; }
})();
