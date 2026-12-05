const copyButton = document.querySelector('#copy');
if (navigator.clipboard) {
  copyButton.hidden = false;
  copyButton.addEventListener('click', async () => {
    const status = document.querySelector('#copy-status');
    try {
      await navigator.clipboard.writeText(document.querySelector('#instruction').textContent.trim());
      status.textContent = 'Copied. Paste the instruction with your question.';
    } catch {
      status.textContent = 'Select and copy the instruction above.';
    }
  });
}

// Arctic Data Center, arctic-data.14653.1. June 8, 2015, local time UTC−4.
const readings = [-14.06,-13.34,-13.63,-13.2,-13.38,-13.53,-13.82,-14.15,-13.99,-14.14,-14.66,-14.92,-15.12,-15.97,-16.23,-17.65,-16.85,-18.33,-21.74,-20.62,-19.44,-18.31,-17.64,-17.24,-17.39,-18.57,-23.06,-25.62];
const slider = document.querySelector('#time-index');
const canvas = document.querySelector('#trace');
const ctx = canvas.getContext('2d');
function drawReading() {
  const {width, height} = canvas.getBoundingClientRect();
  if (!width || !ctx) return;
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  const left = 38, right = width - 12, top = 17, bottom = height - 20;
  const x = i => left + i * (right-left)/(readings.length-1);
  const y = degrees => top + (-10-degrees)*(bottom-top)/16;
  ctx.font = '12px Play, sans-serif';
  ctx.textAlign = 'right';
  for (const degree of [-10, -15, -20, -25]) {
    ctx.fillStyle = '#5c6368';
    ctx.fillText('−' + Math.abs(degree), left-8, y(degree)+4);
    ctx.strokeStyle = '#e0e5e6';
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(left,y(degree)); ctx.lineTo(right,y(degree)); ctx.stroke();
  }
  ctx.strokeStyle = '#3d6872';
  ctx.lineWidth = 2;
  ctx.beginPath();
  readings.forEach((v,i) => i ? ctx.lineTo(x(i), y(v)) : ctx.moveTo(x(i), y(v)));
  ctx.stroke();
  const index = Number(slider.value);
  ctx.fillStyle = '#244f5b';
  ctx.beginPath(); ctx.arc(x(index),y(readings[index]),4.5,0,Math.PI*2); ctx.fill();
  const time = String(10 + Math.floor(index/2)) + (index%2 ? ':30' : ':00');
  const value = '−' + Math.abs(readings[index]).toFixed(2) + ' °C';
  document.querySelector('#local-time').textContent = time;
  document.querySelector('#temperature').textContent = value;
  slider.setAttribute('aria-valuetext', time + ', ' + value);
}
if (ctx) {
  canvas.hidden = false;
  slider.parentElement.hidden = false;
  slider.addEventListener('input', drawReading);
  window.addEventListener('resize', drawReading);
  document.fonts.ready.then(drawReading);
  drawReading();
}
