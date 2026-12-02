import { watchWorker } from '../worker-feed.js';

const get = id => document.getElementById(id);
const showTime = new Intl.DateTimeFormat(undefined, {
  month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', second: '2-digit',
  timeZone: 'UTC', timeZoneName: 'short'
});

function write(id, value) {
  const element = get(id);
  const content = value || '';
  if (element.textContent !== content) element.textContent = content;
}

function optional(id, value) {
  write(id, value);
  get(id).hidden = !value;
}

function time(id, value) {
  const date = Date.parse(value);
  if (!Number.isFinite(date)) return false;
  get(id).dateTime = value;
  write(id, showTime.format(date));
  return true;
}

const statusLabels = {
  checking: 'Checking worker…',
  waiting: 'Between runs',
  failed: 'Last run stopped early',
  stale: 'No recent worker report',
  offline: 'Worker feed unavailable'
};

watchWorker((state, sample) => {
  const current = get('current');
  current.dataset.state = state;
  write('current-status', state === 'running' ? sample.task : statusLabels[state]);
  optional('current-detail', state === 'running' ? 'Running now' : state === 'failed' ? sample.task : '');

  const focus = sample?.focus;
  const next = focus?.next;
  const nextFallback = state === 'checking' ? 'Checking queue…' : 'Queue unavailable';
  write('next-title', next?.title || (focus?.next === null && state !== 'offline' ? 'No benchmark task queued' : nextFallback));
  const nextStage = next?.title && (state === 'offline' || state === 'stale')
    ? [next.stage, 'Last reported queue'].filter(Boolean).join(' · ')
    : next?.stage;
  optional('next-stage', nextStage);

  const last = focus?.last;
  optional('last-detail', [last?.title, last?.stage, last?.outcome].filter(Boolean).join(' · '));
  get('last').hidden = !last?.title;
  get('last-when').hidden = !time('last-when', last?.at);
  get('worker-report').hidden = !time('observed-at', sample?.observed_at);
});

const reviews = [2857, 3703];
const reviewInterval = 15 * 60000;
let lastReview = -Infinity;

async function updateReview(number, now) {
  const status = get('review-' + number);
  try {
    const base = 'https://api.github.com/repos/Okidoki9903/unsolved-science/pulls/';
    const response = await fetch(base + number + '?t=' + Math.floor(now / 60000), {
      cache: 'no-store', signal: AbortSignal.timeout(7000)
    });
    if (!response.ok) throw Error('Upstream unavailable');
    const review = await response.json();
    const labels = review.merged === true ? 'Merged' : { open: 'Awaiting upstream review', closed: 'Closed without merge' }[review.state];
    if (review.number !== number || !labels) throw Error('Invalid review status');
    status.textContent = labels;
  } catch {
    status.textContent = 'Upstream status unavailable';
  }
}

function checkReviews() {
  const now = Date.now();
  if (document.hidden || now - lastReview < reviewInterval) return;
  lastReview = now;
  for (const number of reviews) updateReview(number, now);
}

document.addEventListener('visibilitychange', checkReviews);
setInterval(checkReviews, reviewInterval);
checkReviews();
