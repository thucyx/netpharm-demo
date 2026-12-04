/* Offline checks for the generated showcase. Uses only Node built-ins, no browser.
 * Rebuild first: python -X utf8 tools/build_showcase.py
 * Run: node tools/tests/showcase_behavior.cjs
 * This verifies generated controls/data/SVG and links, not rendered page layout.
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const root = path.resolve(__dirname, '../..');
const pagePath = path.join(root, 'outputs/showcase/index.html');
const page = fs.readFileSync(pagePath, 'utf8');
const scripts = [...page.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
assert.equal(scripts.length, 2, 'Expected the explorer and main scripts');
scripts.forEach(s => new vm.Script(s));
assert.equal((page.match(/(?<![A-Za-z])[A-Za-z]:[\\/]/g) || []).length, 0, 'Machine path in generated page');
const payloadMatch = scripts[1].match(/var D=([\s\S]*?), S=D\.summary/);
assert.ok(payloadMatch, 'Missing embedded payload');
const payload = JSON.parse(payloadMatch[1]);
const extension = payload.extension;
assert.equal(extension.tasks.length, 6);
assert.equal(extension.targets.length, 4);
const start = '/* ---------- treatment evidence: every value comes from archived JSON ---------- */';
const end = '/* ---------- mini markdown ---------- */';
assert.ok(scripts[1].includes(start) && scripts[1].includes(end));
const source = scripts[1].split(start)[1].split(end)[0];
const nodes = new Map();
function node(id) {
  if (!nodes.has(id)) nodes.set(id, {
    innerHTML: '', textContent: '', value: '', disabled: false, attrs: {}, handlers: {}, dataset: {},
    addEventListener(name, callback) { this.handlers[name] = callback; },
    setAttribute(name, value) { this.attrs[name] = value; }
  });
  return nodes.get(id);
}
const cards = extension.tasks.filter(t => !t.id.startsWith('ps_')).map(t => {
  const card = node('card-' + t.id); card.dataset.task = t.id; return card;
});
const context = {
  D: {extension}, $: node, $$: selector => selector === '.follow-card' ? cards : [],
  esc: value => String(value ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])),
  statusPill: value => '<span>' + value + '</span>',
  document: {documentElement: {dataset: {theme: 'light'}}},
  window: {dispatchEvent() {}}, Event: function Event() {}
};
vm.createContext(context);
vm.runInContext(source, context);
const fragments = new Set();
const allViews = [];
const decodeHtml = value => value.replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&#39;/g, "'");
function collectFragments() {
  for (const element of nodes.values()) if (element.innerHTML) fragments.add(element.innerHTML);
}
function render(task, gene, probe) {
  vm.runInContext('followState.task=' + JSON.stringify(task) + ';followState.gene=' + JSON.stringify(gene) +
    ';followState.probe=' + JSON.stringify(probe) + ';renderFollowup()', context);
  collectFragments();
  return node('#followPlot').innerHTML;
}
const format = (value, digits = 6) => (value > 0 ? '+' : value < 0 ? '−' : '') + Math.abs(value).toFixed(digits);
for (const task of extension.tasks) {
  const raw = JSON.parse(fs.readFileSync(path.join(root, task.raw_path), 'utf8'));
  const cohort = raw.cohorts ? raw.cohorts.find(c => c.tissue === task.tissue) : raw;
  assert.deepEqual(task.results, cohort.results, task.id + ' payload differs from raw values');
  for (const arm of ['A', 'B']) {
    const result = JSON.parse(fs.readFileSync(path.join(root, task.arms[arm].files['result.json']), 'utf8'));
    assert.equal(task.arms[arm].status, result.status);
    assert.equal(task.arms[arm].rows, result.data.validation.length);
  }
  for (const gene of extension.targets) {
    const probes = task.results[gene].length ? task.results[gene] : [{probe: ''}];
    for (const probe of probes) {
      const plot = render(task.id, gene, probe.probe);
      const table = node('#followValues').innerHTML;
      assert.ok(node('#originalColumns').innerHTML.includes('原始程序'));
      assert.ok(node('#followTitle').textContent.includes(task.disease));
      assert.ok(node('#followTitle').textContent.includes(task.tissue));
      if (!task.results[gene].length) {
        assert.ok(plot.includes('无匹配记录'));
        assert.ok(!plot.includes('<svg'), 'Missing gene must not be plotted as zero');
      } else {
        assert.ok(plot.includes('<svg') && !/NaN|Infinity/.test(plot));
        assert.ok(table.includes('<tbody>'));
        const values = task.mode === 'severity' ? [probe.values.severe_minus_mild] : Object.values(probe.values).map(v => v.mean_change);
        values.forEach(v => assert.ok(table.includes(format(v)), task.id + '/' + gene + ': table value mismatch'));
        if (task.window === '4–6') {
          assert.ok(plot.includes('第 4–6 周'));
          assert.ok(!plot.includes('第 5 周'));
          assert.ok(node('#followCaption').textContent.includes('随访 4–6 周'));
        }
      }
      allViews.push({task: task.id, gene, probe: probe.probe || null});
    }
  }
}
assert.equal(allViews.length, 30);
const trajectory = render('ps_followup', 'IL6', '205207_at');
assert.ok(node('#followValues').innerHTML.includes('第 4 周</td><td>14'));
const polyline = trajectory.match(/<polyline points="([^"]+)"/);
assert.ok(polyline, 'Expected a time trajectory');
const coords = polyline[1].trim().split(/\s+/).map(point => point.split(',').map(Number));
assert.equal(coords.length, 4);
const differences = coords.slice(1).map((point, i) => point[0] - coords[i][0]);
const ratios = differences.map(dx => dx / differences[0]);
[1, 2, 8].forEach((expected, i) => assert.ok(Math.abs(ratios[i] - expected) < 1e-10, 'Time axis must reflect weeks 1, 2, 4, 12'));
const zeroPlot = render('ps_severity', 'CACNG3', '206384_at');
assert.ok(zeroPlot.includes('<svg') && node('#followValues').innerHTML.includes('0.000000'), 'Measured zero must remain a valid plot');
node('#themeToggle').handlers.click();
assert.equal(context.document.documentElement.dataset.theme, 'dark');
assert.equal(node('#themeToggle').attrs['aria-pressed'], 'true');
node('#themeToggle').handlers.click();
assert.equal(context.document.documentElement.dataset.theme, 'light');
cards[1].handlers.click();
assert.ok(node('#followTitle').textContent.includes('克罗恩病'));
assert.equal(node('#followGene').value, 'IL6');
assert.ok(page.includes('@media(prefers-reduced-motion:reduce)'));
const replayCall = scripts[1].match(/mountReplay\(\$\("#claudeReplay"\), D\.replays, 1, ([^;]+)\);/);
assert.ok(replayCall, 'Missing reduced-motion replay guard');
for (const reduced of [true, false]) {
  assert.equal(vm.runInNewContext(replayCall[1], {matchMedia: () => ({matches: reduced})}), !reduced);
}
assert.ok(/\.follow-plot svg\{[^}]*min-width:500px/.test(page), 'Mobile plot must preserve readable labels');
// Check hrefs only in actual HTML and rendered fragments, not strings inside scripts.
const html = page.replace(/<script>[\s\S]*?<\/script>/g, '') + '\n' + [...fragments].join('\n');
const paths = new Set();
for (const match of html.matchAll(/href=["']([^"']+)["']/g)) {
  const href = decodeHtml(match[1]);
  if (/^(?:https?:|#)/.test(href)) continue;
  const relative = decodeURIComponent(href.split(/[?#]/)[0]);
  const target = path.resolve(path.dirname(pagePath), relative);
  assert.ok(fs.existsSync(target), 'Broken relative link: ' + href);
  paths.add(path.relative(root, target).replace(/\\/g, '/'));
}
const summary = {
  status: 'passed', method: 'Node built-ins: script syntax, vm control rendering, SVG/data and local-link checks',
  browser_rendering_verified: false,
  page: 'outputs/showcase/index.html', page_sha256: crypto.createHash('sha256').update(page).digest('hex'),
  script_syntax_checks: scripts.length, machine_absolute_path_matches: 0,
  tested_views: allViews.length, task_count: extension.tasks.length,
  trajectory_weeks: [1, 2, 4, 12], svg_x_spacing_ratios: ratios,
  week4_paired_patients: 14, window_4_to_6_preserved: true,
  missing_not_zero: true, measured_zero_plotted: true, theme_toggle: true,
  reduced_motion_guard: true, mobile_svg_min_width: 500,
  relative_link_targets_checked: paths.size, all_view_details: allViews
};
const destination = path.join(root, 'outputs/verification/latest/showcase_checks.json');
fs.mkdirSync(path.dirname(destination), {recursive: true});
fs.writeFileSync(destination, JSON.stringify(summary, null, 2) + '\n', 'utf8');
console.log(JSON.stringify({...summary, all_view_details: undefined}, null, 2));
