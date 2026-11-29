'use strict';

(() => {
  const assets = new URL('.', document.currentScript.src);
  const repository = 'https://github.com/shunyaekam/oo-research';
  const report = 'https://raw.githubusercontent.com/shunyaekam/oo-research/research/campaign/method-summary.json';
  const number = new Intl.NumberFormat(undefined, {maximumFractionDigits: 1});
  const compact = new Intl.NumberFormat(undefined, {notation: 'compact', maximumFractionDigits: 1});
  const importance = ['Unassessed', 'Specific benchmark', 'General result', 'Foundational question'];
  // Editorial assessments based on the registered statements. A tier describes
  // the target at its registered scope, regardless of its outcome or cost.
  const assessments = {
    'wei-12-3-4': [1, 'Exact check-weight optimum for one stabilizer code parameter set.'],
    'wei-12-4-4': [1, 'Exact check-weight optimum for one stabilizer code parameter set.'],
    'wei-10-2-4': [1, 'Exact check-weight optimum for one stabilizer code parameter set.'],
    golay43: [1, 'Fixed gate budget for preparing one specific logical code state.'],
    'e27-schmidt': [2, 'The claim would simplify a local-basis optimization across bipartite pure qubit states.'],
    'gagatsos-2026-c1': [2, 'A sharp bound connecting heterodyne measurements with Wigner negativity across optical states.'],
    'refined-bmv': [2, 'A bound for symmetrized products across an admissible class of positive matrix pairs.'],
    'werner-endpoint': [1, 'The registered witness test concerns a fixed Werner state at specified copy counts.'],
    'transport-polygon': [2, 'An operator approximation bound over arbitrary finite spectra.'],
  };
  const names = {
    'wei-12-3-4': 'Stabilizer [[12,3,4]]',
    'wei-12-4-4': 'Stabilizer [[12,4,4]]',
    'wei-10-2-4': 'Stabilizer [[10,2,4]]',
    'bernasconi-table2': 'Bernasconi Table 2',
    'e27-schmidt': 'Schmidt basis and nonlocal magic',
    'gagatsos-2026-c1': 'Wigner–Husimi inequality',
    golay43: '43-gate quantum Golay state',
    'refined-bmv': 'Refined BMV bound',
    'support-enumeration': 'Werner support enumeration',
    'werner-endpoint': 'Finite-copy Werner endpoint',
    'transport-polygon': 'Quantum transport polygon bound',
    // Short display names from the public catalogue index and scout leads.
    'lts-Arxiv.2607.27197.maxwell_conjecture.variants.three_charges.R1.H1': 'Maxwell’s conjecture · three charges, step 1',
    'lts-Arxiv.2607.27197.maxwell_conjecture.variants.three_equal_magnitudes': 'Maxwell’s conjecture · three equal magnitudes',
    'lts-Erdos1164.erdos_1164.R1.H2.R1.H1': 'Discounted first arrival of a planar walk · step 1',
    'lts-Erdos1165.erdos_1165.R1.H1': 'Erdős problem 1165 · step 1',
    'lts-Erdos1165.erdos_1165.R1.H2': 'Erdős problem 1165 · step 2',
    'lts-Erdos1166.erdos_1166.variants.dembo_peres_rosen_zeitouni.R1.H2': 'Erdős problem 1166 · Dembo–Peres–Rosen–Zeitouni, step 2',
    'lts-OpenQuantumProblem23.hasSICPOVM_68.R1.H1': 'SIC-POVM in dimension 68 · step 1',
    'lts-mo-338936': 'Quantum-inspired matrix inequality',
    'lts-mo-352675': 'Counting self-avoiding walks in a strip',
    'lts-oeis-a100691': 'Self-avoiding paths in a triangular strip',
    'lts-oeis-a284230': 'Self-avoiding walks returning to the origin',
    'oqp:A13': 'Approximate hardness of random-circuit sampling',
    'oqp:A27': 'Random circuits as pseudorandom unitaries',
    'oqp:A42': 'Shallow relative-error designs from brickwork circuits',
    'oqp:A43': 'Scrooge hypothesis for shallow 2D circuits',
  };
  const metrics = [
    ['tokens', 'Recorded model tokens', value => compact.format(value)],
    ['seconds', 'Measured job time', value => compact.format(value) + ' s'],
    ['tier', 'Problem importance', value => importance[value]],
  ];
  const shortLabels = {tokens: 'Model tokens', seconds: 'Job time', tier: 'Importance'};
  const metricText = (key, value) => value === null ? '—' :
    key === 'tier' ? importance[value] : number.format(value) + (key === 'seconds' ? ' s' : '');

  function numeric(value) {
    if (typeof value !== 'string' || !/^\d[\d,]*(\.\d+)?$/.test(value)) return null;
    const result = Number(value.replaceAll(',', ''));
    return Number.isFinite(result) ? result : null;
  }

  function readRows(methods, certificates, rates, rateSampleDate, rateSampleSource) {
    const rows = new Map();
    function get(id) {
      if (!rows.has(id)) {
        const [tier = null, rationale = ''] = assessments[id] || [];
        const title = names[id] || id.replace(/^lts-/, '').replace(/^thomson-(\d+)$/, 'Thomson problem ($1 points)');
        rows.set(id, {id, title, tier, rationale, tokens: null, seconds: null, runs: null});
      }
      return rows.get(id);
    }

    for (const run of methods.problems) {
      if (typeof run.problem !== 'string' || !Number.isInteger(run.runs) || run.runs < 1) continue;
      const row = get(run.problem);
      const [input, output] = typeof run.tokens === 'string' ? run.tokens.split(' / ').map(numeric) : [];
      const counts = typeof run.coverage === 'string' && /^(\d+)\/(\d+)$/.exec(run.coverage);
      const rate = rates?.[run.problem];
      Object.assign(row, {
        outputPerHostedSecond: rate?.hosted_seconds > 0 ? rate.output_tokens / rate.hosted_seconds : null,
        rateSamples: rate?.samples ?? 0,
        rateSampleDate: rate?.samples ? rateSampleDate : null,
        rateSampleSource: rate?.samples ? rateSampleSource : null,
        outcome: typeof run.outcome === 'string' ? run.outcome : null,
        runs: run.runs,
        seconds: numeric(run.seconds),
        tokens: input != null && output != null ? input + output : null,
        input, output,
        hosted: counts ? Number(counts[2]) : null,
        measured: counts ? Number(counts[1]) : null,
      });
    }
    for (const [id, certificate] of Object.entries(certificates)) {
      if (!/^[-\w]+\.json$/.test(certificate?.file || '')) continue;
      get(id).certificate = certificate;
    }
    return Array.from(rows.values());
  }

  function node(tag, className, value) {
    const result = document.createElement(tag);
    if (className) result.className = className;
    if (value != null) result.textContent = value;
    return result;
  }

  function link(label, href) {
    const a = node('a', '', label);
    a.href = href;
    return a;
  }

  function control(title, input) {
    const label = node('label', 'metrics-control');
    input.setAttribute('aria-label', title);
    label.append(node('span', '', title), input);
    return label;
  }

  function measure(key, row, maximum) {
    const value = row[key];
    const cell = node('td', 'metrics-cell metrics-cell--' + key);
    cell.dataset.label = shortLabels[key];
    cell.setAttribute('role', 'cell');
    if (value !== null) {
      const track = node('div', 'metrics-track');
      track.setAttribute('aria-hidden', 'true');
      const bar = node('span', 'metrics-bar');
      bar.style.width = (maximum ? 100 * value / maximum : 0) + '%';
      track.append(bar);
      cell.append(track);
    }
    const caption = node('span', 'metrics-value', metricText(key, value));
    if (row.rationale && key === 'tier') caption.title = row.rationale;
    if (value === null) {
      caption.setAttribute('aria-hidden', 'true');
      cell.append(node('span', 'metrics-sr', key === 'tier' ? 'Unassessed' : 'Unmeasured'));
    }
    cell.append(caption);
    if (key === 'tokens' && row.hosted) {
      const coverage = node('small', 'metrics-coverage', row.measured + ' of ' + row.hosted + ' model jobs');
      if (value !== null) coverage.title = 'Input ' + number.format(row.input) + ' · Output ' + number.format(row.output);
      cell.append(coverage);
    }
    if (key === 'tokens' && row.outputPerHostedSecond != null) {
      const rate = node('small', 'metrics-coverage',
        number.format(row.outputPerHostedSecond) + ' output/s · ' + row.rateSamples + ' sampled');
      const sampleDate = new Date(row.rateSampleDate).toLocaleDateString(undefined, {timeZone: 'UTC'});
      rate.title = 'Output per hosted job second · ' + row.rateSampleSource + ' samples through ' + sampleDate + ' UTC';
      cell.append(rate);
    }
    return cell;
  }

  function render(container, {methods, certificates, observedAt, snapshot}) {
    const fromLive = methods.hosted_rates && Number.isFinite(Date.parse(methods.hosted_rates_updated_at));
    const rateSampleDate = fromLive ? methods.hosted_rates_updated_at : snapshot?.research_updated_at;
    const rateSampleSource = fromLive ? 'live' : 'snapshot';
    const rates = fromLive ? methods.hosted_rates : snapshot?.hosted_rates;
    const rows = readRows(methods, certificates, rates, rateSampleDate, rateSampleSource);
    const maximum = Object.fromEntries(metrics.map(([key]) => [
      key, key === 'tier' ? 3 : Math.max(0, ...rows.map(row => row[key] ?? 0)),
    ]));
    const withValue = key => rows.filter(row => row[key] !== null);
    const total = key => withValue(key).length
      ? metricText(key, withValue(key).reduce((sum, row) => sum + row[key], 0)) : '—';

    const summary = node('dl', 'metrics-summary');
    const when = observedAt && new Date(observedAt);
    for (const [label, value, detail] of [
      ['Recorded model tokens', total('tokens'), withValue('tokens').length + ' targets with token counts'],
      ['Measured job time', total('seconds'), withValue('seconds').length + ' targets with timings'],
      ['Full lab certificates', number.format(rows.filter(row => row.certificate).length), 'Publication register'],
    ]) {
      const stat = node('div', 'metrics-stat');
      stat.append(node('dt', '', label), node('dd', '', value), node('span', 'metrics-caption', detail));
      summary.append(stat);
    }

    const tools = node('div', 'metrics-controls');
    const search = node('input');
    search.type = 'search';
    search.placeholder = 'Search by name or ID';
    const filter = node('select');
    filter.append(new Option('All targets', 'all'), new Option('Full certificates', 'certified'),
      new Option('With recorded tokens', 'tokens'), new Option('Assessed importance', 'tier'));
    const sort = node('select');
    sort.append(new Option('Job time', 'seconds'), new Option('Model tokens', 'tokens'),
      new Option('Importance', 'tier'), new Option('Certificates first', 'certificate'));
    tools.append(control('Find target', search), control('Show', filter), control('Sort by', sort));

    const chart = node('div', 'metrics-chart');
    const table = node('table', 'metrics-table');
    table.setAttribute('role', 'table');
    table.append(node('caption', 'metrics-sr', 'Recorded research effort, problem importance and published outcomes by target'));
    const thead = table.createTHead();
    const headings = thead.insertRow();
    const columnLabels = [
      ['Target', ''], ...metrics.map(([key, label, format]) => [
        label, key === 'tier' ? '3 tiers' : '0–' + format(maximum[key]),
      ]), ['Outcome', ''],
    ];
    for (const [label, scale] of columnLabels) {
      const column = node('th', '', label);
      column.scope = 'col';
      if (scale) column.append(node('small', 'metrics-scale', scale));
      if (label === 'Recorded model tokens' && rateSampleDate) {
        const date = new Date(rateSampleDate).toLocaleDateString(undefined, {
          month: 'short', day: 'numeric', timeZone: 'UTC',
        });
        column.append(node('small', 'metrics-scale', (fromLive ? 'Live' : 'Snapshot') + ' rates · ' + date + ' UTC'));
      }
      headings.append(column);
    }
    const tbody = table.createTBody();
    tbody.setAttribute('role', 'rowgroup');
    chart.append(table);
    const result = node('p', 'metrics-result');
    result.setAttribute('role', 'status');

    function update() {
      const query = search.value.trim().toLowerCase();
      const key = sort.value;
      const matches = rows.filter(row =>
        (row.title.toLowerCase().includes(query) || row.id.toLowerCase().includes(query)) &&
        (filter.value === 'all' || (filter.value === 'certified' ? row.certificate : row[filter.value] !== null)));
      matches.sort((a, b) => (key === 'certificate'
        ? Number(Boolean(b.certificate)) - Number(Boolean(a.certificate))
        : (b[key] ?? -1) - (a[key] ?? -1)) || a.title.localeCompare(b.title));
      const items = matches.map(row => {
        const item = node('tr', row.certificate ? 'metrics-certified' : '');
        const target = node('th', 'metrics-target', row.title);
        item.setAttribute('role', 'row');
        target.scope = 'row';
        target.setAttribute('role', 'rowheader');
        const outcome = node('td', 'metrics-outcome');
        outcome.setAttribute('role', 'cell');
        if (row.certificate) {
          const certificate = link('Full certificate', new URL('../certificates/' + row.certificate.file, assets));
          certificate.title = row.certificate.title;
          outcome.append(certificate);
        } else {
          const dash = node('span', '', '—');
          dash.setAttribute('aria-hidden', 'true');
          outcome.append(dash, node('span', 'metrics-sr', 'No full certificate in the publication register'));
        }
        item.append(target, ...metrics.map(([measureKey]) => measure(measureKey, row, maximum[measureKey])), outcome);
        return item;
      });
      tbody.replaceChildren(...items);
      chart.hidden = !items.length;
      result.textContent = items.length
        ? number.format(items.length) + ' of ' + number.format(rows.length) + ' targets'
        : 'No matching targets';
    }

    const notes = node('details', 'metrics-notes');
    notes.append(node('summary', '', 'Sources and methodology'));
    notes.append(
      node('p', '', 'Job time sums measured worker durations, including failed and timed-out jobs. Model totals add input (including cached input) and output for jobs with complete usage. Dashes indicate missing measurements or no published certificate. Interactive sessions and work predating instrumentation have unknown costs. Job time includes local computation.'),
      node('p', '', 'Importance is an editorial assessment of the target’s scope. Tier 1 resolves a specific case or benchmark. Tier 2 settles a claim across a class of systems or parameters. Tier 3 would resolve a foundational question in its field. Unassessed targets have no score.'),
      node('p', '', 'Full certificates count unique registered targets listed in the publication register. Board acceptances, scoped results and working papers have separate records.'),
    );
    if (rateSampleDate) {
      const date = new Date(rateSampleDate);
      const rateDate = date.toLocaleDateString(undefined, {timeZone: 'UTC'});
      notes.append(node('p', '', 'Output per second divides output tokens by hosted elapsed time for the same jobs with complete usage. These rates come from the ' + (fromLive ? 'live worker report' : 'bundled worker snapshot') + ' dated ' + rateDate + ' UTC. Hosted time includes session overhead and any tool use inside the session.'));
    }
    const rationale = node('ul', 'metrics-rationale');
    for (const row of rows.filter(row => row.rationale)) {
      rationale.append(node('li', '', row.title + ' · ' + importance[row.tier] + '. ' + row.rationale));
    }
    if (rationale.childNodes.length) notes.append(rationale);
    const links = node('p', 'metrics-sources');
    links.append(link('Worker ledger', repository + '/tree/research/campaign/method-runs'),
      link('Worker report', repository + '/blob/research/campaign/research-methods.md'),
      link('Certificate register', new URL('../certificates/index.json', assets)),
      link('Verification model', new URL('../discovery/proof-system.md', assets)));
    notes.append(links);
    if (when && Number.isFinite(when.getTime())) {
      const date = node('time', 'metrics-caption', 'Worker snapshot · ' + when.toLocaleString());
      date.dateTime = observedAt;
      notes.append(date);
    }
    search.addEventListener('input', update);
    sort.addEventListener('change', update);
    filter.addEventListener('change', update);
    update();
    container.replaceChildren(summary, tools, result, chart, notes);
    container.dispatchEvent(new CustomEvent('metrics:rows', {bubbles: true, detail: {rows}}));
  }

  async function json(url) {
    const response = await fetch(url, {cache: 'no-cache', signal: AbortSignal.timeout(6000)});
    if (!response.ok) throw Error('Metrics source unavailable');
    return response.json();
  }

  function validMethods(value) {
    return Array.isArray(value?.problems) &&
      value.problems.every(row => typeof row?.problem === 'string' && Number.isInteger(row.runs));
  }

  function validCertificates(value) {
    return value && typeof value === 'object' && !Array.isArray(value) &&
      Object.values(value).every(entry => typeof entry?.file === 'string');
  }

  async function mount(container) {
    if (!container) return;
    container.classList.add('metrics-view');
    const loading = node('p', 'metrics-caption', 'Loading research metrics…');
    loading.setAttribute('role', 'status');
    container.replaceChildren(loading);
    const fallback = json(new URL('metrics-data.json', assets)).catch(() => null);
    const [methodResult, certificateResult, fallbackResult] = await Promise.allSettled([
      json(report),
      json(new URL('../certificates/index.json', assets)),
      fallback,
    ]);
    if (!loading.isConnected || loading.parentElement !== container) return;
    let methods = methodResult.value;
    let certificates = certificateResult.value;
    const snapshot = fallbackResult.value;
    let observedAt;
    if (!validMethods(methods) || !validCertificates(certificates)) {
      try {
        if (!snapshot) throw Error('Metrics fallback unavailable');
        if (!validMethods(methods)) {
          methods = snapshot.methods;
          observedAt = snapshot.research_updated_at;
        }
        if (!validCertificates(certificates)) certificates = snapshot.certificates;
      } catch {
        loading.textContent = 'Research metrics are temporarily unavailable.';
        return;
      }
    }
    if (loading.parentElement === container) render(container, {methods, certificates, observedAt, snapshot});
  }

  window.researchMetrics = {mount};
})();
