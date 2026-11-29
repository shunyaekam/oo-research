(() => {
  const main = document.getElementById('discoveries');
  window.labExhibits?.install(main);
  const slides = Array.from(main.querySelectorAll('[data-result]'));
  const byId = new Map(slides.map((slide, i) => [slide.dataset.result, i]));
  const nav = document.querySelector('.deck');
  const choose = document.getElementById('choose-slide');
  const picker = document.getElementById('discovery-index');
  const links = document.getElementById('slide-links');
  const play = document.getElementById('play-slides');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const wait = 16000;
  let index = 0;
  let playing = !reduced.matches && !location.hash;
  let timer;

  function schedule() {
    clearTimeout(timer);
    const label = playing ? 'Pause slideshow' : 'Play slideshow';
    play.setAttribute('aria-label', label);
    play.title = label;
    play.firstElementChild.textContent = playing ? 'Ⅱ' : '▷';
    if (playing && !document.hidden && !document.querySelector('dialog[open]')) {
      timer = setTimeout(() => move(1, true), wait);
    }
  }
  function pause() { playing = false; schedule(); }

  function render(next) {
    const restore = slides[index].contains(document.activeElement) && next !== index;
    index = next;
    slides.forEach((slide, i) => { slide.hidden = i !== index; });
    for (const [i, link] of Array.from(links.children).entries()) {
      if (i === index) link.setAttribute('aria-current', 'true');
      else link.removeAttribute('aria-current');
    }
    const label = slides[index].dataset.label;
    document.getElementById('slide-number').textContent = (index + 1) + ' / ' + slides.length;
    document.getElementById('slide-name').textContent = 'All discoveries';
    choose.setAttribute('aria-label', 'Choose a discovery, ' + (index + 1) + ' of ' + slides.length + ', ' + label);
    document.title = label + ' · oo research';
    if (restore) choose.focus({preventScroll: true});
    schedule();
  }

  function move(step, automatic = false) {
    const next = (index + step + slides.length) % slides.length;
    const hash = '#' + slides[next].dataset.result;
    if (automatic) history.replaceState(null, '', hash);
    else { pause(); history.pushState(null, '', hash); }
    render(next);
  }
  function fromUrl() {
    const id = location.hash.slice(1);
    if ((id && id !== 'results' && !byId.has(id)) ||
        (!id && ['q','area','method'].some(key => new URLSearchParams(location.search).has(key)))) {
      location.replace('catalogue.html' + location.search + location.hash);
      return;
    }
    render(byId.get(id) ?? 0);
  }

  slides.forEach(slide => {
    const link = document.createElement('a');
    link.href = '#' + slide.dataset.result;
    link.textContent = slide.dataset.label;
    link.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (slide !== slides[index]) history.pushState(null, '', link.hash);
      picker.close();
      render(byId.get(slide.dataset.result));
    });
    links.append(link);
  });
  choose.onclick = () => {
    pause();
    picker.showModal();
    links.querySelector('[aria-current]')?.focus({preventScroll: true});
  };
  picker.querySelector('.picker-close').onclick = () => picker.close();
  picker.addEventListener('click', event => { if (event.target === picker) picker.close(); });
  picker.addEventListener('close', () => choose.focus({preventScroll: true}));
  document.getElementById('prev-slide').onclick = () => move(-1);
  document.getElementById('next-slide').onclick = () => move(1);
  play.onclick = () => { playing = !playing; schedule(); };
  document.addEventListener('focusin', event => { if (event.target !== play) pause(); });
  document.addEventListener('pointerdown', event => { if (!play.contains(event.target)) pause(); });
  document.addEventListener('visibilitychange', schedule);
  reduced.addEventListener('change', event => { if (event.matches) pause(); });
  window.addEventListener('hashchange', () => { pause(); fromUrl(); });
  // popstate also fires when returning from a manually advanced slide to the bare URL.
  window.addEventListener('popstate', () => { pause(); fromUrl(); });

  document.addEventListener('keydown', event => {
    if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey ||
        document.querySelector('dialog[open]') || event.target.closest('input,select,textarea,[contenteditable=true],canvas,[role=slider]')) return;
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault(); move(event.key === 'ArrowRight' ? 1 : -1);
    }
  });
  let touch;
  main.addEventListener('touchstart', event => {
    touch = event.touches.length === 1 && !event.target.closest('button,a,select,input,canvas,[role=slider]') ? event.touches[0] : null;
  }, {passive:true});
  main.addEventListener('touchcancel', () => { touch = null; });
  main.addEventListener('touchend', event => {
    const end = event.changedTouches[0];
    if (touch && end.identifier === touch.identifier) {
      const dx = end.clientX - touch.clientX, dy = end.clientY - touch.clientY;
      if (Math.abs(dx) > 46 && Math.abs(dx) > Math.abs(dy) * 1.6) move(dx < 0 ? 1 : -1);
    }
    touch = null;
  }, {passive:true});

  const certificates = new Map();
  const grid = document.getElementById('code-grid');
  const scene = grid.closest('.qubit-scene');
  scene.addEventListener('pointermove', event => {
    if (event.pointerType !== 'mouse' || reduced.matches) return;
    const rect = scene.getBoundingClientRect();
    scene.style.setProperty('--tray-x', (32 - 10 * ((event.clientY - rect.top) / rect.height - .5)) + 'deg');
    scene.style.setProperty('--tray-y', (14 * ((event.clientX - rect.left) / rect.width - .5)) + 'deg');
  });
  scene.addEventListener('pointerleave', () => {
    scene.style.removeProperty('--tray-x');
    scene.style.removeProperty('--tray-y');
  });
  const caption = document.getElementById('check-caption');
  const nextCheck = document.getElementById('next-check');
  let selectedCode = '4', generators = [], check = 0;
  function showCheck() {
    const word = generators[check];
    const weight = Array.from(word).filter(letter => letter !== 'I').length;
    grid.replaceChildren(...Array.from(word, (letter, i) => {
      const qubit = document.createElement('span');
      qubit.className = 'qubit'; qubit.dataset.op = letter;
      const face = document.createElement('i'), position = document.createElement('small');
      face.textContent = letter === 'I' ? '·' : letter;
      position.textContent = i + 1;
      qubit.append(face, position);
      return qubit;
    }));
    const text = 'Check ' + (check + 1) + ' of ' + generators.length + ' · ' + weight + ' qubits touched';
    grid.setAttribute('aria-label', text + '. Pauli operators: ' + word);
    caption.textContent = text;
    nextCheck.disabled = false;
  }
  async function loadCode(k) {
    selectedCode = k;
    nextCheck.disabled = true;
    const url = k === '1' ? 'checks/small_qec/codes.json' : 'certificates/wei-12-' + k + '-4.json';
    const source = document.getElementById('certificate');
    source.href = url;
    source.textContent = k === '1' ? 'Source data' : 'Certificate';
    document.querySelectorAll('[data-k]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.k === k)));
    try {
      if (!certificates.has(k)) {
        const response = await fetch(url);
        if (!response.ok) throw Error();
        const record = await response.json();
        if (k === '1') {
          // The paper extends its ten-qubit basis with two independent Z checks.
          const ten = record.find(code => code.n === 10 && code.k === 1 && code.d === 4 && code.weight === 4);
          certificates.set(k, [...ten.generators.map(word => word + 'II'), 'I'.repeat(10) + 'ZI', 'I'.repeat(11) + 'Z']);
        } else certificates.set(k, record.witness.generators);
      }
      if (selectedCode !== k) return;
      generators = certificates.get(k);
      const weights = generators.map(word => word.replaceAll('I','').length);
      check = weights.indexOf(Math.max(...weights));
      showCheck();
    } catch {
      if (selectedCode === k) { grid.replaceChildren(); caption.textContent = 'Diagram unavailable. Read the linked certificate.'; }
    }
  }
  nextCheck.onclick = () => { check = (check + 1) % generators.length; showCheck(); };
  document.querySelectorAll('[data-k]').forEach(button => { button.onclick = () => loadCode(button.dataset.k); });
  document.querySelectorAll('[data-lattice]').forEach(button => {
    button.onclick = () => {
      const cycle = button.dataset.lattice === 'cycle';
      document.getElementById('lattice-figure').classList.toggle('traced', cycle);
      document.getElementById('lattice-caption').textContent = cycle ? '12 edges around the center' : '13 sites in the disk';
      document.querySelectorAll('[data-lattice]').forEach(b => b.setAttribute('aria-pressed',String(b === button)));
    };
  });
  nav.hidden = false;
  fromUrl();
  loadCode('4');
})();
