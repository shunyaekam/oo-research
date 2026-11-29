'use strict';

(() => {
  const certificates = new URL('../certificates/', document.currentScript.src);
  const number = new Intl.NumberFormat(undefined, {maximumFractionDigits: 2});
  const compact = new Intl.NumberFormat(undefined, {notation: 'compact', maximumFractionDigits: 2});
  const scope = ['Unassessed', 'Specific benchmark', 'General result', 'Foundational question'];
  const axes = {
    time: {label: 'Worker time', title: 'Measured worker time (s)', unit: 'worker seconds', key: 'seconds'},
    rate: {label: 'Output rate', title: 'Output tokens per hosted job second', unit: 'output tokens per hosted job second', key: 'outputPerHostedSecond'},
  };
  const outcomes = {
    bound_checked: 'Bound checked',
    bounded_result: 'Bounded result',
    duplicate: 'Duplicate target',
    insufficient_evidence: 'Insufficient evidence',
    no_new_receipt: 'No new receipt',
    prior_resolution: 'Prior resolution found',
    search_receipt: 'Search receipt',
    shortlist: 'Shortlisted',
    timeout: 'Timed out',
  };

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text != null) element.textContent = text;
    return element;
  }

  function metric(value, unit = '') {
    return Number.isFinite(value) ? number.format(value) + unit : 'Unmeasured';
  }

  function ticks(maximum, count) {
    const roughStep = maximum / count;
    const magnitude = 10 ** Math.floor(Math.log10(roughStep));
    const step = [1, 2, 2.5, 5, 10].find(value => value * magnitude >= roughStep) * magnitude;
    const length = Math.ceil(maximum / step);
    return Array.from({length: length + 1}, (_, index) => index * step);
  }

  function symbol(tier) {
    const mark = node('span', 'research-plot__mark');
    mark.dataset.tier = tier || 0;
    mark.setAttribute('aria-hidden', 'true');
    return mark;
  }

  function inspector(row) {
    if (!row) return [node('p', '', 'Select a target to see its recorded effort and outcome.')];
    const title = node('h3', '', row.title);
    const readings = node('dl', 'research-plot__readings');
    for (const [label, value] of [
      ['Model tokens', metric(row.tokens)],
      ['Worker time', metric(row.seconds, ' s')],
    ]) {
      const reading = node('div');
      reading.append(node('dt', '', label), node('dd', '', value));
      readings.append(reading);
    }
    const assessment = node('p', 'research-plot__assessment');
    assessment.append(node('strong', '', scope[row.tier] || scope[0]));
    if (row.rationale) assessment.append(' · ' + row.rationale);
    const outcome = node('p', 'research-plot__outcome');
    const file = row.certificate?.file;
    if (/^[-\w]+\.json$/.test(file || '')) {
      const link = node('a', '', 'Full certificate ↗');
      link.href = new URL(file, certificates);
      outcome.append(link);
    } else {
      outcome.append(outcomes[row.outcome] || (row.outcome ? row.outcome.replaceAll('_', ' ') : 'Outcome unknown'));
    }
    if (row.hosted) outcome.append(node('small', '', row.measured + ' of ' + row.hosted + ' model jobs report tokens'));
    const details = [title, readings, assessment, outcome];
    if (Number.isFinite(row.outputPerHostedSecond) && row.rateSamples > 0) {
      const sampleLabel = row.rateSamples === 1 ? '1 matched hosted job' : number.format(row.rateSamples) + ' matched hosted jobs';
      details.push(node('p', 'research-plot__rate',
        number.format(row.outputPerHostedSecond) + ' output tokens / hosted second · ' + sampleLabel));
    }
    return details;
  }

  function drawChart(measured, targetButton, axis, selector) {
    const chart = node('div', 'research-plot__chart');
    chart.setAttribute('role', 'group');
    chart.setAttribute('aria-label', 'Scatter plot of model tokens and ' + axis.label.toLowerCase());
    const heading = node('div', 'research-plot__chart-heading');
    heading.append(node('div', 'research-plot__axis research-plot__axis--y', axis.title), selector);
    chart.append(heading);
    if (!measured.length) {
      chart.append(node('p', 'research-plot__empty', 'No targets have both measurements.'));
      return chart;
    }

    const xTicks = ticks(Math.max(1, ...measured.map(row => row.tokens)) * 1.03, 5);
    const yTicks = ticks(Math.max(1, ...measured.map(row => row[axis.key])) * 1.03, 5);
    const x = value => 100 * value / xTicks.at(-1) + '%';
    const y = value => 100 * value / yTicks.at(-1) + '%';
    const field = node('div', 'research-plot__field');
    for (const tick of xTicks) {
      const division = node('div', 'research-plot__tick research-plot__tick--x');
      division.style.left = x(tick);
      division.append(node('span', '', compact.format(tick)));
      field.append(division);
    }
    for (const tick of yTicks) {
      const division = node('div', 'research-plot__tick research-plot__tick--y');
      division.style.bottom = y(tick);
      division.append(node('span', '', number.format(tick)));
      field.append(division);
    }

    const points = measured.slice().sort((a, b) => a.tokens - b.tokens || a[axis.key] - b[axis.key]);
    for (const row of points) {
      const point = targetButton(row, 'research-plot__point');
      point.style.left = x(row.tokens);
      point.style.bottom = y(row[axis.key]);
      point.setAttribute('aria-label', row.title + ', ' + metric(row.tokens) + ' tokens, ' + metric(row[axis.key]) + ' ' + axis.unit);
      point.title = row.title;
      field.append(point);
    }
    chart.append(field, node('div', 'research-plot__axis research-plot__axis--x', 'Recorded model tokens'));
    return chart;
  }

  function mount(container, rows) {
    const previous = container.dataset.plotTarget;
    const mode = container.dataset.plotAxis || (rows.some(row => row.rateSamples > 0 && Number.isFinite(row.outputPerHostedSecond)) ? 'rate' : 'time');
    const axis = axes[mode];
    const hasMeasurements = row => Number.isFinite(row.tokens) && Number.isFinite(row[axis.key]) &&
      (mode !== 'rate' || row.rateSamples > 0);
    const measured = rows.filter(hasMeasurements);
    const unmeasured = rows.filter(row => !hasMeasurements(row));
    const verified = unmeasured.filter(row => row.certificate);
    const other = unmeasured.filter(row => !row.certificate);
    const detail = node('article', 'research-plot__detail');
    detail.setAttribute('aria-label', 'Selected target');
    detail.setAttribute('aria-live', 'polite');
    let selectedButton;

    function targetButton(row, className) {
      const button = node('button', className);
      button.type = 'button';
      button.setAttribute('aria-pressed', 'false');
      button.append(symbol(row.tier));
      if (className !== 'research-plot__point') button.append(row.title);
      if (row.certificate) button.dataset.verified = 'true';
      const select = () => {
        if (button === selectedButton) return;
        selectedButton?.setAttribute('aria-pressed', 'false');
        selectedButton = button;
        button.setAttribute('aria-pressed', 'true');
        container.dataset.plotTarget = row.id;
        detail.replaceChildren(...inspector(row));
      };
      button.addEventListener('click', select);
      if (row.id === previous) select();
      return button;
    }

    const plot = node('div', 'research-plot');
    const main = node('div', 'research-plot__main');
    const selector = node('select', 'research-plot__axis-selector');
    selector.setAttribute('aria-label', 'Y-axis measurement');
    for (const [value, choice] of Object.entries(axes)) selector.add(new Option(choice.label, value));
    selector.value = mode;
    selector.addEventListener('change', () => {
      container.dataset.plotAxis = selector.value;
      mount(container, rows);
      container.querySelector('.research-plot__axis-selector').focus({preventScroll: true});
    });
    main.append(drawChart(measured, targetButton, axis, selector));

    const legend = node('div', 'research-plot__legend');
    legend.append(node('strong', '', 'Assessed scope'));
    scope.forEach((label, tier) => {
      const item = node('span');
      item.append(symbol(tier), label);
      legend.append(item);
    });
    if (measured.some(row => row.certificate)) {
      const item = node('span');
      item.dataset.verified = 'true';
      item.append(symbol(0), 'Certificate');
      legend.append(item);
    }
    main.append(legend);

    const aside = node('div', 'research-plot__aside');
    aside.append(detail);
    if (unmeasured.length) {
      const shelf = node('section', 'research-plot__shelf');
      shelf.append(node('h3', '', 'Unmeasured effort'),
        node('p', '', mode === 'rate'
          ? 'Recorded model tokens or matched hosted output rate are unavailable.'
          : 'Recorded model tokens or worker time are unavailable.'));
      if (verified.length) {
        const results = node('ul', 'research-plot__targets');
        for (const row of verified) {
          const item = node('li');
          item.append(targetButton(row, 'research-plot__target'));
          results.append(item);
        }
        shelf.append(node('strong', '', 'Verified results'), results);
      }
      if (other.length) {
        const rest = node('details');
        if (other.some(row => row.id === previous)) rest.open = true;
        rest.append(node('summary', '', other.length + ' other targets'));
        const results = node('ul', 'research-plot__targets');
        for (const row of other) {
          const item = node('li');
          item.append(targetButton(row, 'research-plot__target'));
          results.append(item);
        }
        rest.append(results);
        shelf.append(rest);
      }
      aside.append(shelf);
    }
    if (!selectedButton) {
      const first = main.querySelector('.research-plot__point[data-verified]') ||
        main.querySelector('.research-plot__point:has([data-tier="2"])') ||
        main.querySelector('.research-plot__point') || aside.querySelector('.research-plot__target');
      if (first) first.click();
      else detail.append(...inspector());
    }

    plot.append(main, aside, node('p', 'research-plot__note',
      mode === 'rate'
        ? 'Output rate uses matched hosted jobs with recorded output tokens and end-to-end durations. Model tokens on the horizontal axis cover separately recorded usage.'
        : 'Worker time includes local computation. Model tokens cover jobs with recorded usage. Interactive and earlier work may be missing from both totals.'));
    container.replaceChildren(plot);
  }

  window.researchPlot = {mount};
})();
