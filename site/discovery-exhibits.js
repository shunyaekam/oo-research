(() => {
  function element(tag, className, value) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (value !== undefined) node.textContent = value;
    return node;
  }

  function link(label, url) {
    const anchor = element('a', 'source', label);
    anchor.href = url.startsWith('https://') ? url : 'papers/' + url + '/';
    const arrow = element('span', '', '↗');
    arrow.setAttribute('aria-hidden', 'true');
    anchor.append(arrow);
    return anchor;
  }

  function panel(label) {
    const node = element('div', 'exhibit-panel');
    node.setAttribute('role', 'img');
    node.setAttribute('aria-label', label);
    return node;
  }

  function comparisons(rows, maximum = Math.max(...rows.map(row => row[1]))) {
    const figure = panel(rows.map(([label, value, text]) => label + ': ' + (text ?? value)).join('. '));
    figure.classList.add('exhibit-comparison');
    for (const [label, value, text] of rows) {
      const line = element('div', 'exhibit-compare-row');
      const track = element('div', 'exhibit-track');
      const bar = element('i');
      bar.style.inlineSize = (100 * value / maximum) + '%';
      track.append(bar);
      line.append(element('span', '', label), track, element('b', '', text ?? String(value)));
      figure.append(line);
    }
    return figure;
  }

  function values(entries) {
    const figure = panel(entries.map(([label, value]) => label + ': ' + value).join('. '));
    figure.classList.add('exhibit-values');
    for (const [label, value] of entries) {
      const item = element('div');
      item.append(element('b', '', value), element('span', '', label));
      figure.append(item);
    }
    return figure;
  }

  function plot(label) {
    const figure = panel(label);
    figure.classList.add('exhibit-plot');
    return figure;
  }

  function mark(figure, type, x, y, value) {
    const point = element(value === undefined ? 'i' : 'span', 'exhibit-' + type, value);
    point.style.left = x + '%';
    point.style.top = y + '%';
    figure.append(point);
    return point;
  }

  function edge(figure, [x1, y1], [x2, y2], type = 'edge') {
    const line = mark(figure, type, x1, y1);
    line.style.inlineSize = Math.hypot(x2 - x1, (y2 - y1) * 0.6) + '%';
    line.style.transform = 'rotate(' + Math.atan2((y2 - y1) * 0.6, x2 - x1) + 'rad)';
  }

  const cases = (label, caption, draw) => ({ label, caption, draw });
  const notebook = 'https://github.com/shunyaekam/oo-research/blob/research/';

  function lightAxis() {
    const figure = plot('Husimi entropy orders. Orders below 0.288703 and above one half have counterexamples.');
    const x = order => 7 + 86 * order;
    const cutoff = x(0.288703);
    edge(figure, [x(0), 43], [x(1), 43]);
    edge(figure, [cutoff, 43], [x(0.5), 43], 'route');
    mark(figure, 'dot', cutoff, 43);
    mark(figure, 'dot', x(0.5), 43);
    mark(figure, 'axis-label', cutoff, 59, '0.288703…');
    mark(figure, 'axis-label', x(0.5), 30, '½');
    mark(figure, 'axis-label', x(0), 59, '0');
    mark(figure, 'axis-label', x(1), 59, '1');
    return figure;
  }

  function photonPairs() {
    const figure = panel('All fifteen pairs of photon numbers 0 to 5 are certified.');
    figure.classList.add('exhibit-pairs');
    for (let row = -1; row < 5; row++) {
      figure.append(element('span', '', row < 0 ? '' : row));
      for (let column = 1; column <= 5; column++) {
        figure.append(row < 0 ? element('span', '', column) : element('i', column > row ? 'covered' : ''));
      }
    }
    return figure;
  }

  function radialProfile(count) {
    const figure = plot('Signed radial Wigner density for ' + count + ' photons, with its zero line.');
    edge(figure, [6, 50], [94, 50]);
    const points = Array.from({ length: 97 }, (_, i) => {
      const r = 3.5 * i / 96;
      const u = 2 * r * r;
      let laguerre = 1;
      let lower = 0;
      for (let k = 0; k < count; k++) {
        [lower, laguerre] = [laguerre, ((2 * k + 1 - u) * laguerre - k * lower) / (k + 1)];
      }
      const density = (-1) ** count * Math.exp(-r * r) * laguerre;
      return [6 + 88 * i / 96, 50 - 38 * density];
    });
    points.slice(1).forEach((point, i) => edge(figure, points[i], point, 'curve'));
    mark(figure, 'axis-label', 18, 15, 'π W(r)');
    mark(figure, 'axis-label', 50, 91, 'Distance from center');
    return figure;
  }

  function railPhasePlane() {
    const figure = plot('The equal-amplitude state has a circular negative Wigner region shifted left of the origin.');
    edge(figure, [18, 50], [82, 50]);
    edge(figure, [50, 7], [50, 93]);
    mark(figure, 'negative-disk', 36, 50);
    mark(figure, 'dot', 50, 50);
    return figure;
  }

  function schmidtBar(amplitudes) {
    const sumSquares = amplitudes.reduce((sum, x) => sum + x * x, 0);
    const probabilities = [...amplitudes, 0].map(x => x * x / sumSquares);
    const largest = Math.max(...probabilities);
    const figure = panel('Sorted Schmidt probabilities: ' + probabilities.map(p => (100 * p).toFixed(2) + '%').join(', '));
    figure.classList.add('exhibit-spectrum');
    for (const [i, probability] of probabilities.entries()) {
      const bar = element('div');
      const fill = element('i');
      fill.style.blockSize = (100 * probability / largest) + '%';
      bar.append(fill, element('span', '', i.toString(2).padStart(3, '0')));
      figure.append(bar);
    }
    return figure;
  }

  function transport(route) {
    const costs = route.slice(1).map((level, i) => (level - route[i]) ** 2);
    const figure = plot('Five energy levels with route ' + route.join(', ') + '. Squared gaps cost ' + costs.join(', ') + '. The direct cost is 16.');
    const position = level => 11 + 19.5 * level;
    edge(figure, [11, 25], [89, 25], 'edge');
    edge(figure, [11, 57], [89, 57], 'edge');
    mark(figure, 'axis-label', 50, 15, 'Direct cost 16');
    for (let level = 0; level < 5; level++) {
      mark(figure, route.includes(level) ? 'dot' : 'dim-dot', position(level), 57);
      mark(figure, 'axis-label', position(level), 72, level);
    }
    for (const [i, cost] of costs.entries()) {
      const a = position(route[i]);
      const b = position(route[i + 1]);
      edge(figure, [a + 1, 57], [b - 1, 57], 'route');
      mark(figure, 'axis-label', (a + b) / 2, 83, cost);
    }
    return figure;
  }

  function triples(words) {
    const columns = [...words[0]].map((_, i) => new Set(words.map(word => word[i])).size === 3);
    const figure = panel('Basis words ' + words.join(', ') + '. ' + columns.filter(Boolean).length + ' positions have three distinct symbols.');
    figure.classList.add('exhibit-words');
    for (const word of words) {
      const row = element('div');
      [...word].forEach((digit, i) => row.append(element('i', columns[i] ? 'distinct' : '', digit)));
      figure.append(row);
    }
    return figure;
  }

  function bmv(spectrum) {
    const alternate = 1 + spectrum ** 2 + 0.5 * spectrum;
    const adjacent = 1.25 * (1 + spectrum ** 2);
    const mean = (alternate + 2 * adjacent) / 3;
    const format = num => num.toFixed(3);
    return comparisons([
      ['ABAB', alternate, format(alternate)],
      ['Mean of all six orders', mean, format(mean)],
      ['AABB', adjacent, format(adjacent)]
    ], 6.25);
  }

  function grid(width, height, trail, start = [0, 0]) {
    const figure = plot('A ' + width + ' by ' + height + ' lattice. From the start, the highlighted path steps ' + [...trail].join(', ') + '.');
    const size = Math.min(17, 75 / Math.max(1, width - 1), 45 / Math.max(1, height - 1));
    const position = (x, y) => [50 + (x - (width - 1) / 2) * size, 50 + (y - (height - 1) / 2) * size / 0.6];
    for (let x = 0; x < width; x++) {
      for (let y = 0; y < height; y++) {
        if (x + 1 < width) edge(figure, position(x, y), position(x + 1, y));
        if (y + 1 < height) edge(figure, position(x, y), position(x, y + 1));
        mark(figure, 'dim-dot', ...position(x, y));
      }
    }
    const directions = { L: [-1, 0], R: [1, 0], U: [0, -1], D: [0, 1] };
    let [x, y] = start;
    for (const move of trail) {
      const [dx, dy] = directions[move];
      edge(figure, position(x, y), position(x + dx, y + dy), 'route');
      x += dx;
      y += dy;
    }
    mark(figure, 'dot', ...position(...start));
    mark(figure, 'dot', ...position(x, y));
    return figure;
  }

  function lattice(witness) {
    const norm = (x, y) => x * x + x * y + y * y;
    const center = witness ? [1 / 3, 1 / 3] : [0, 0];
    const radius2 = witness ? 7 / 3 : 4;
    const figure = plot(witness ? 'A closed 12-step walk inside a triangular lattice disk of squared radius 7/3.' : 'A site-centered triangular lattice disk of diameter four holds 19 sites.');
    const xy = ([x, y]) => [50 + 13 * (x - center[0] + (y - center[1]) / 2),
      50 - 13 * (y - center[1]) * Math.sqrt(3) / 1.2];
    const boundary = mark(figure, 'lattice-boundary', 50, 50);
    boundary.style.inlineSize = (26 * Math.sqrt(radius2)) + '%';
    const points = [];
    for (let x = -3; x <= 3; x++) {
      for (let y = -3; y <= 3; y++) {
        if (norm(x - center[0], y - center[1]) <= radius2 + 1e-9) points.push([x, y]);
      }
    }
    for (const [i, a] of points.entries()) {
      for (const b of points.slice(i + 1)) {
        if (norm(a[0] - b[0], a[1] - b[1]) === 1) edge(figure, xy(a), xy(b));
      }
    }
    if (witness) {
      const walk = [[-1,0],[-1,1],[-1,2],[0,1],[0,2],[1,1],[1,0],[2,0],[2,-1],[1,-1],[0,-1],[0,0]];
      walk.forEach((point, i) => edge(figure, xy(point), xy(walk[(i + 1) % walk.length]), 'route'));
    }
    points.forEach(point => mark(figure, witness ? 'dot' : 'dim-dot', ...xy(point)));
    return figure;
  }

  const exhibits = [
    {
      slug: 'wigner',
      label: 'Wigner negativity',
      field: 'Quantum optics · Scoped proofs',
      title: 'We proved new bounds on Wigner negativity.',
      claim: 'Heterodyne measurements bound Wigner negativity for several classes of light. We also found when changing the entropy order breaks the bound.',
      sources: [['Optical qubits', 'single-rail-wigner'], ['Photon-number mixtures', 'phase-invariant-wigner'],
        ['Photon pairs', 'sparse-fock-coherence'], ['Entropy orders', 'renyi-obstructions']],
      frames: [
        cases('Photon-number mixtures', 'The proof covers any mixture of exact photon counts, with no upper cutoff. The curve shows the signed radial profile of the five-photon state.', () => radialProfile(5)),
        cases('Optical qubit', 'Every state on zero and one photon obeys the bound. In the equal-amplitude superposition, the negative region shifts away from the origin.', railPhasePlane),
        cases('Photon pairs', 'The bound covers coherence within all 15 pairs from zero through five, and mixtures across those pairs.', photonPairs),
        cases('Entropy orders', 'Orders below 0.288703… and above ½ have counterexamples. The unrestricted conjecture at order ½ remains open.', lightAxis)
      ]
    },
    {
      slug: 'schmidt',
      label: 'Schmidt bases',
      field: 'Quantum information · Scoped proof',
      title: 'Sorting seven amplitudes minimizes stabilizer entropy.',
      claim: 'With two three-qubit registers and seven nonzero Schmidt amplitudes, we proved that matching sorted amplitudes to binary labels minimizes nonlocal stabilizer entropy.',
      sources: [['Read paper', 'schmidt-rank-seven']],
      frames: [
        cases('Unequal amplitudes', 'These are the probabilities for amplitudes proportional to 7, 6, …, 1. The proof covers every rank-seven spectrum on this pair of registers.', () => schmidtBar([7, 6, 5, 4, 3, 2, 1])),
        cases('Equal amplitudes', 'Seven equal Schmidt amplitudes give seven equal probabilities, on binary labels 000 through 110.', () => schmidtBar([1, 1, 1, 1, 1, 1, 1])),
        cases('Larger registers', 'The paper covers three rank-seven spectral regions in larger registers. For equally sized registers it also covers spectra where all but at most two amplitudes coincide, counting zeros.', () => values([['Rank-seven spectral regions', '3'], ['Exceptional amplitudes', '≤ 2']]))
      ]
    },
    {
      slug: 'transport',
      label: 'Quantum transport',
      field: 'Quantum transport · Exact optimum',
      title: 'We found the exact error for fitting transport costs.',
      claim: 'For finite energy spectra, we proved the strongest increasing-route bound gives the exact uniform error when fitting power-law quantum transport costs with lower powers up to one.',
      sources: [['Read paper', 'transport-polygon']],
      frames: [
        cases('Via level 2', 'With squared gaps, the direct cost is 16 and the route costs 8. The three visited levels give the sharp bound (16 − 8) / 3 = 8/3.', () => transport([0, 2, 4])),
        cases('All five levels', 'Four unit steps cost 4 in total. Their five visited levels give (16 − 4) / 5 = 12/5.', () => transport([0, 1, 2, 3, 4])),
        cases('Attaining the error', 'Relabel the levels as 0, 10/3, 20/3, 10 and 40/3. Their line distances differ from the squared gaps by at most 8/3.', () => values([['Best uniform error', '8/3'], ['Energy levels in this example', '5']]))
      ]
    },
    {
      slug: 'werner',
      label: 'Werner states',
      field: 'Quantum entanglement · Exact characterization',
      title: 'Three words can expose a negative direction.',
      claim: 'We characterized which coordinate restrictions preserve positivity at the Werner endpoint and found the largest possible positive support for three copies.',
      sources: [['Parity test', 'coordinate-supports'], ['Exact support sizes', 'finite-maxima']],
      frames: [
        cases('Odd triple', 'Only the first position has three distinct symbols. This odd count gives a negative direction of Schmidt rank three. Distillability requires rank at most two.', () => triples(['00', '10', '20'])),
        cases('Even triple', 'Both positions have three distinct symbols. This triple passes the parity test. A whole support must pass it for every triple.', () => triples(['00', '11', '22'])),
        cases('Three copies', 'With local dimension d, the exact maximum is max(8, 2d). At d = 5, the repeated-symbol construction wins with 10 basis words.', () => comparisons([['Binary box', 8], ['Repeated symbol, d = 5', 10]])),
        cases('Ternary alphabet', 'Three available symbols give at most 2ᵏ words at k copies. If some coordinate actually uses all three, the sharp maximum drops to 3 × 2ᵏ⁻².', () => comparisons([['Four copies, binary box', 16], ['Four copies, a three-symbol position', 12]], 16))
      ]
    },
    {
      slug: 'matrix-traces',
      label: 'Matrix traces',
      field: 'Matrix analysis · Sharp spectral threshold',
      title: 'Two eigenvalues give trace bounds for every word count.',
      claim: 'For positive semidefinite matrices, we bounded the average trace across all product orders whenever one matrix has at most two distinct eigenvalues.',
      sources: [['Read paper', 'bmv-trace-12-3']],
      frames: [
        cases('Distinct eigenvalues', 'For A = diag(1, 0.3) and B with diagonal 1 and off-diagonal ½, two of the six orders share the ABAB trace and four share the AABB trace.', () => bmv(0.3)),
        cases('Equal eigenvalues', 'For A = diag(1, 1), every order gives the same trace. The proof covers any positive counts of A and B.', () => bmv(1)),
        cases('Farther apart', 'For A = diag(1, 2), the average still lies between the two traces. A known three-eigenvalue counterexample makes the upper-bound threshold sharp.', () => bmv(2))
      ]
    },
    {
      slug: 'hydrogen',
      label: 'Hydrogen',
      field: 'Atomic physics · Exact counterexamples',
      title: 'Two hydrogen formulas miss by one ångström.',
      claim: 'We checked the proposed rules against their stated rounding and found the first mismatch in both the wavelength sequence and its sequence of gaps.',
      sources: [['Wavelength proof', 'hydrogen-wavelengths'], ['Gap proof', 'hydrogen-gaps']],
      frames: [
        cases('Wavelength', 'Level 15 is the first wavelength mismatch. The recurrence predicts one ångström less than the stated rounding rule.', () => values([['Rounded wavelength', '205,035 Å'], ['Recurrence', '205,034 Å']])),
        cases('Wavelength gap', 'The jump from level 14 to 15 shows the same one-ångström mismatch in the proposed gap recurrence.', () => values([['Rounded gap', '26,427 Å'], ['Recurrence', '26,426 Å']]))
      ]
    },
    {
      slug: 'lattice-records',
      label: 'Walk records',
      field: 'Triangular lattices · Exact proofs',
      title: 'Beyond one step, every optimal record walk closes.',
      claim: 'We proved that every record walk longer than one step closes at the smallest fitting radius, and that at integer diameters from two up a fullest disk admits a cycle through every site.',
      sources: [['Record walks', 'record-walks'], ['Integer diameters', 'integer-diameter-walks']],
      frames: [
        cases('Record walk', 'This 12-step cycle fits at squared radius 7/3. It supplies shorter paths and handles the exceptional disk in the record proof.', () => lattice(true)),
        cases('Integer diameter', 'At diameter four, this disk holds 19 sites. Its size rules out the 13-site exception as a fullest disk at this or any larger diameter.', () => lattice(false)),
        cases('Diameters 2 and 3', 'The opposite tips of the exceptional 13-site graph lie 2√3 apart, too far for a disk of diameter two or three.', () => values([['Tip-to-tip distance', '2√3'], ['Largest tested diameter', '3']]))
      ]
    },
    {
      slug: 'strip-recurrences',
      label: 'Strip paths',
      field: 'Lattice paths · Exact recurrences',
      title: 'A few connection patterns count paths of any length.',
      claim: 'We proved three proposed recurrences for self-avoiding paths and boundary-covering loops on strips of fixed width.',
      sources: [['Boundary loops', 'boundary-loops'], ['Midpoint paths', 'midpoint-paths'], ['Four-column paths', 'four-column-paths']],
      frames: [
        cases('Boundary loops', 'Five cycles cover the boundary on the displayed 3-by-5 grid. Twenty connection states prove the recurrence for every strip length from eleven onward.', () => grid(3, 5, 'RRDDDDLLUUUU')),
        cases('Midpoint paths', 'Ten paths cross this 3-by-3 grid through its center. Five connection states give a 25-dimensional transfer as columns are added symmetrically.', () => grid(3, 3, 'RDDR')),
        cases('Four-column paths', 'Twenty-eight paths connect the left corners of a four-column, three-row grid. Twelve connection states prove the proposed recurrence for the fixed-width strip.', () => grid(4, 3, 'RRRDDLLL'))
      ]
    },
    {
      slug: 'prudent-walks',
      label: 'Prudent walks',
      field: 'Lattice paths · Exact recurrence',
      title: 'We proved a recurrence for prudent walks.',
      claim: 'We proved the proposed recurrence for two-sided prudent walks ending at the northeast corner of their bounding box by checking an exact polynomial identity.',
      sources: [['Read proof', 'prudent-walks']],
      frames: [
        cases('East then south', 'Each step avoids pointing toward a visited site. The endpoint stays on the top or right edge of the current box.', () => grid(3, 2, 'RDRU')),
        cases('North then west', 'This is another of the 24 qualifying four-step walks. The proposed relation holds at every length from nine onward.', () => grid(2, 3, 'ULUR', [1, 2])),
        cases('Straight east', 'Four eastward steps finish at the northeast corner of the one-row bounding box.', () => grid(5, 1, 'RRRR'))
      ]
    },
    {
      slug: 'wave-trace',
      label: 'Periodic waves',
      field: 'Wave physics · Scope counterexample',
      title: 'An imaginary potential can make the spectral slope vanish.',
      claim: 'We constructed an imaginary cosine potential that gives a stationary point inside the interval posed in a periodic-wave question.',
      sources: [['Read the argument', 'periodic-wave-trace']],
      frames: [
        cases('Imaginary cosine', 'For a sufficiently small nonzero imaginary cosine, the derivative vanishes at a real energy with half-trace strictly between −1 and 1.', () => values([['Derivative at the example', '0'], ['Half-trace range', '(−1, 1)']])),
        cases('Real potential', 'With a real continuous symmetric periodic potential and real shear, classical Floquet theory excludes a stationary point in this interval.', () => values([['Derivative throughout the interval', '≠ 0'], ['Half-trace range', '(−1, 1)']]))
      ]
    },
    {
      slug: 'spin-audit',
      label: 'Spin sequences',
      field: 'Spin sequences · Table correction',
      title: 'We corrected 5 of 12 printed spin distances.',
      claim: 'We replayed the published formula and found smaller exact distances for five of twelve even-length spin sequences when the allowed insertions are included.',
      sources: [['Read the audit', notebook + 'checks/zhang-table2.md'], ['Published table', 'https://arxiv.org/html/2504.00987v2#S4.T2']],
      frames: [[92, 12, 9], [98, 13, 12], [106, 14, 9], [110, 16, 15], [120, 18, 17]].map(([length, printed, exact]) =>
        cases(length + ' spins', length === 92
          ? 'For this sequence the audit enumerates 25,576 allowed edits and proves the exact minimum is 9. The overall minimum for the even-length rows stays 9.'
          : 'For this sequence the printed value matches the deletion-only minimum. Allowing insertions under the published formula reduces it to ' + exact + '.',
        () => comparisons([['Printed distance', printed], ['Exact distance', exact]], 18)))
    }
  ];

  function install(container) {
    const slides = document.createDocumentFragment();
    for (const { slug, label, field, title, claim, sources, frames } of exhibits) {
      const section = element('section', 'result discovery-exhibit');
      section.hidden = true;
      section.dataset.result = slug;
      section.dataset.label = label;

      const description = element('div', 'description');
      const heading = element('h1', '', title);
      heading.id = slug + '-title';
      section.setAttribute('aria-labelledby', heading.id);
      const links = element('div', 'exhibit-sources');
      sources.forEach(([text, url]) => links.append(link(text, url)));
      description.append(element('p', 'field', field), heading, element('p', 'claim', claim), links);

      const figure = element('figure', 'discovery-figure');
      const drawing = element('div', 'exhibit-drawing');
      const controls = element('div', 'switch exhibit-switch');
      controls.setAttribute('role', 'group');
      controls.setAttribute('aria-label', label + ' views');
      const caption = element('figcaption');
      caption.setAttribute('aria-live', 'polite');
      const buttons = frames.map(({ label }) => {
        const button = element('button', '', label);
        button.type = 'button';
        controls.append(button);
        return button;
      });

      function show(index) {
        drawing.replaceChildren(frames[index].draw());
        caption.textContent = frames[index].caption;
        buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)));
      }

      buttons.forEach((button, i) => button.addEventListener('click', () => show(i)));
      show(0);
      figure.append(drawing, controls, caption);
      section.append(description, figure);
      slides.append(section);
    }
    container.append(slides);
  }

  window.labExhibits = { install };
})();
