(() => {
  const chart = document.getElementById('metrics-chart');
  const views = document.getElementById('metrics-views');
  let mode = 'plot';
  let rows;
  let panel;

  function showView() {
    if (!panel) return;
    chart.dataset.view = mode;
    panel.hidden = mode !== 'plot';
    for (const button of views.querySelectorAll('button')) {
      button.setAttribute('aria-pressed', String(button.dataset.view === mode));
    }
    if (mode === 'plot' && !panel.hasChildNodes()) window.researchPlot.mount(panel, rows);
  }

  views.addEventListener('click', event => {
    const button = event.target.closest('button[data-view]');
    if (!button) return;
    mode = button.dataset.view;
    showView();
  });

  chart.addEventListener('metrics:rows', event => {
    if (!window.researchPlot) return;
    rows = event.detail.rows;
    panel = document.createElement('div');
    panel.className = 'metrics-plot-panel';
    chart.insertBefore(panel, chart.querySelector('.metrics-notes'));
    views.hidden = false;
    showView();
  });

  if (window.researchMetrics) {
    window.researchMetrics.mount(chart);
  } else {
    const link = document.createElement('a');
    link.href = 'https://github.com/shunyaekam/oo-research/blob/research/campaign/research-methods.md';
    link.textContent = 'Read the research records';
    chart.replaceChildren(link);
  }
})();
