const find = document.querySelector('#find-field');
const level = document.querySelector('#level');
const sections = [...document.querySelectorAll('.coverage-group')];
function filterFields() {
  const query = find.value.trim().toLocaleLowerCase();
  let count = 0;
  for (const section of sections) {
    let matches = 0;
    const groupMatch = section.querySelector('h2').textContent.toLocaleLowerCase().includes(query);
    for (const row of section.querySelectorAll('.field-row')) {
      const name = row.querySelector('summary span').textContent.toLocaleLowerCase();
      const summaryMatch = groupMatch || name.includes(query);
      const specialty = row.querySelector('.specialties');
      let specialtyMatch = false;
      for (const child of row.querySelectorAll('li')) {
        const match = child.querySelector('span').textContent.toLocaleLowerCase().includes(query);
        child.hidden = !summaryMatch && !match;
        specialtyMatch ||= match;
      }
      row.hidden = !(summaryMatch || specialtyMatch) || (level.value !== '' && level.value !== row.dataset.level);
      if (query) {
        row.open = !row.hidden;
        if (specialty) specialty.open = !row.hidden && !summaryMatch && specialtyMatch;
      } else {
        row.open = false;
        if (specialty) specialty.open = false;
      }
      if (!row.hidden) matches++;
    }
    section.hidden = matches === 0;
    count += matches;
  }
  document.querySelector('#match-count').textContent = count + (count === 1 ? ' field' : ' fields');
}
document.querySelector('#filters').hidden = false;
find.addEventListener('input', filterFields);
level.addEventListener('change', filterFields);
find.value = new URLSearchParams(location.search).get('q') || '';
filterFields();
const initial = document.getElementById(location.hash.slice(1));
if (initial?.classList.contains('field-row')) initial.open = true;
