import { watchWorker } from './worker-feed.js';

const status = document.getElementById('worker-now');
const stamp = document.getElementById('worker-stamp');
const nodes = document.getElementById('nodes');
const fields = new Set(Array.from(document.querySelectorAll('[data-field]'), node => node.dataset.field));
let field;

function mark() {
  for (const node of nodes.querySelectorAll('.topic')) {
    node.classList.toggle('worker-active', Boolean(field) && node.dataset.key === 'q-' + field);
  }
}

const labels = {
  checking: 'Checking worker…',
  waiting: 'Between runs',
  failed: 'Last run stopped early',
  stale: 'No recent worker update',
  offline: 'Worker feed unavailable'
};

watchWorker((state, sample) => {
  const running = state === 'running';
  field = running && fields.has(sample.field) ? sample.field : null;
  const label = running ? 'Working · ' + sample.task : labels[state];
  if (status.textContent !== label) status.textContent = label;
  status.href = field && field !== 'notebook' ? '#field/' + field + '/records' : '#rounds';
  if (sample) {
    const when = new Date(sample.observed_at);
    stamp.textContent = when.toLocaleTimeString([], {hour:'2-digit', minute:'2-digit', second:'2-digit'});
    stamp.dateTime = sample.observed_at;
    stamp.title = 'Last worker report · ' + when.toLocaleString();
  }
  mark();
});

new MutationObserver(mark).observe(nodes, {childList:true});
