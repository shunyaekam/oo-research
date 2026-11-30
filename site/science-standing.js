// Use the deployed registry. Upstream creates contributor profiles from accepted work.
(async () => {
  const status = document.querySelector('[data-science-standing]');
  if (!status) return;
  const handle = 'shunyaekam';
  try {
    const response = await fetch('https://unsolvedscience.org/data/leaderboard.json', {cache:'no-cache', signal:AbortSignal.timeout(8000)});
    if (!response.ok) throw Error('Leaderboard unavailable');
    const board = await response.json();
    const ranked = board.contributors.filter(person => !person.reference).sort((a,b) => b.points - a.points);
    const index = ranked.findIndex(person => person.handle.toLowerCase() === handle);
    if (index < 0) {
      status.textContent = '@shunyaekam is awaiting a first credited contribution.';
      return;
    }
    const person = ranked[index];
    status.textContent = '#' + (index + 1) + ' · ' + person.points + ' points · ' + person.solved_count + ' full solutions · ' + person.milestones_verified + ' milestones';
    const list = document.getElementById('science-credits');
    if (!list) return;
    for (const entry of person.verified_baselines || []) {
      const path = entry.certificate?.submission_path;
      if (!path || !path.startsWith('submissions/')) continue;
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.href = 'https://github.com/Okidoki9903/unsolved-science/blob/main/' + path.split('/').map(encodeURIComponent).join('/');
      a.textContent = entry.problem_id + ' · ' + entry.title;
      li.append(a); list.append(li);
    }
  } catch {
    status.textContent = 'The live standing is unavailable. Check the official leaderboard.';
  }
})();
