const url = 'https://api.github.com/repos/shunyaekam/oo-research/contents/worker.json?ref=worker-status';
const pollInterval = 75000;

export function workerState(sample, offline) {
  if (offline) return 'offline';
  if (!sample) return 'checking';
  const age = Date.now() - Date.parse(sample.observed_at);
  if (age < -15000 || age >= 30 * 60000) return 'stale';
  if (sample.state === 'running') return age <= 120000 ? 'running' : 'stale';
  return sample.state === 'idle' ? 'waiting' : sample.state;
}

export function watchWorker(render) {
  let sample, offline = false, lastPoll = -Infinity;

  async function poll() {
    const now = Date.now();
    if (document.hidden || now - lastPoll < pollInterval) return;
    lastPoll = now;
    try {
      const response = await fetch(url + '&t=' + Math.floor(now / pollInterval), {
        headers: { Accept: 'application/vnd.github.raw+json' },
        cache: 'no-store',
        signal: AbortSignal.timeout(7000)
      });
      if (!response.ok) throw Error('Worker feed unavailable');
      const data = await response.json();
      if (!['running','idle','waiting','failed'].includes(data.state) || typeof data.task !== 'string' ||
          !Number.isFinite(Date.parse(data.observed_at))) throw Error('Invalid worker report');
      if (!sample || Date.parse(data.observed_at) >= Date.parse(sample.observed_at)) sample = data;
      offline = false;
    } catch {
      offline = true;
    }
    draw();
  }

  function draw() {
    if (!document.hidden) render(workerState(sample, offline), sample);
  }

  function refresh() {
    draw();
    poll();
  }

  document.addEventListener('visibilitychange', refresh);
  setInterval(refresh, 5000);
  refresh();
}
