// Shared code of all covers and end cards. Data comes in window.CARD (see render_cards.py, card_data).
const C = window.CARD, root = document.documentElement.style, $ = i => document.getElementById(i), $$ = s => [...document.querySelectorAll(s)];
// --- colour: text stays readable whatever the brand colours are
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), hex = c => '#' + c.map(v => Math.round(v).toString(16).padStart(2, '0')).join('');
const mix = (a, b, k) => hex(rgb(a).map((v, i) => v + (rgb(b)[i] - v) * k));
const lum = h => { const [r, g, b] = rgb(h).map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b };
const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + .05) / (y + .05) };
const until = (c, bg, min, to) => { for (let i = 0; i < 40 && contrast(c, bg) < min; i++) c = mix(c, to, .05); return c };
const CREAM = '#F4EFE2', main = until(C.colors.main, '#ffffff', 6.5, '#000000'), accent = C.colors.accent;
const third = C.colors.third || mix(accent, '#ffffff', .45), fourth = C.colors.fourth || mix(accent, main, .35);
const COLORS = { main, accent, third, fourth, 'accent-dark': until(accent, main, 3.4, '#ffffff'), 'accent-light': until(accent, CREAM, 3, '#000000'), 'accent-solid': until(accent, '#ffffff', 3.2, '#000000'),
  mid: until(mix(main, accent, .4), CREAM, 4, '#000000'), 'third-solid': until(C.colors.third || mix(main, accent, .45), '#ffffff', 3.2, '#000000'), 'fourth-light': until(fourth, CREAM, 3.4, '#000000') };
for (const k in COLORS) root.setProperty('--' + k, COLORS[k]);
if (C.logo) root.setProperty('--logo', `url("${C.logo}")`);
// --- text
const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;'), put = (s, h) => $$(s).forEach(e => e.innerHTML = h);
const problems = [];
const fit = (e, max, min) => { if (!e) return; let px = parseFloat(getComputedStyle(e).fontSize); const w = () => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect().width }; while (w() > max && px > min) e.style.fontSize = --px + 'px'; if (w() > max + 1) problems.push(`${e.id || e.className}: too long, does not fit ${max}px`) };
const loaded = async () => { await Promise.all([['600 60px Display', 'aşğıİ'], ['700 60px Display', 'Aı1'], ['500 60px Display', 'ağ'], ['500 60px Editorial', 'ağı1']].map(([f, t]) => document.fonts.load(f, t))); await document.fonts.ready; await Promise.all([...document.images].map(i => i.src ? i.decode().catch(() => problems.push('image missing: ' + i.id + i.className)) : 0)) };
// --- end card
const at = (t, a, s) => Math.min(1, Math.max(0, (t - a) / s)), out = p => p >= 1 ? 1 : 1 - 2 ** (-10 * p), soft = p => p * p * (3 - 2 * p);
const sharp = p => p <= 0 ? 0 : p >= 1 ? 1 : p < .5 ? 2 ** (20 * p - 10) / 2 : (2 - 2 ** (-20 * p + 10)) / 2, spring = p => p >= 1 ? 1 : 1 - Math.exp(-7.4 * p) * Math.cos(5.2 * p), cubic = p => 1 - (1 - p) ** 3;
const [A, T, F, L] = C.beats || [.614, 2.757, 3.829, 4.9];           // music beats: city, date, place, logos
const move = (e, s) => { if (e) e.style.transform = s }, show = (e, v) => { if (e) e.style.visibility = v ? 'visible' : 'hidden' };
const O = { head: t => 372 * (1 - sharp(at(t, T - .72, .86))), letterY: 340, letterTurn: 9, digitAt: -.26, digitY: 330, gap: [42, 12], cityMax: 985 };
function fillEnd() {
  const h = $('head');
  h.innerHTML = C.heading.map((x, i) => `<div class="s line m" style="top:${252 + 70 * i}px"><span class="r">${esc(x)}</span></div>`).join('') + '<div id="city" class="s"></div>';
  $('city').innerHTML = [...C.city].map(x => `<span class="h">${esc(x)}</span>`).join(''); if (/[İÖÜ]/.test(C.city)) $('city').classList.add('dots');
  if ($('day')) $('day').innerHTML = [...C.day].map(d => `<i class="digit">${esc(d)}</i>`).join('');
  put('#date', C.date.map(esc).join('<br>') + `<br><b>${esc(C.time)}</b>`); put('#venue', esc(C.venue)); put('#address', C.address.map(esc).join('<br>'));
  $('cta').innerHTML = `<div class="m"><span class="c">${esc(C.footer)}</span></div>`;
  for (const [i, src] of [['logo', C.logo], ['mark', C.mark]]) { const e = $(i); if (!src) e.remove(); else if (e.tagName === 'IMG') e.src = src; else e.style.setProperty('--src', `url("${src}")`) }
}
function shared(t) {
  show($('v'), t < .95);                                              // covered from here on: do not draw it
  move($('head'), `translateY(${O.head(t)}px)`); move($('glow'), `translate(${-520 + t * 62}px,${-330 + Math.sin(t * .5) * 90}px)`);
  $$('.h').forEach((e, i) => { const p = 1 - out(at(t, A - .20 + i * .042, .80)); move(e, `translateY(${O.letterY * p}px) rotate(${O.letterTurn * p}deg)`) });
  $$('.r').forEach((e, i) => move(e, `translateY(${90 * (1 - out(at(t, A + .36 + i * .10, .75)))}px)`));
  $$('.digit').forEach((e, i) => move(e, `translateY(${O.digitY * (1 - out(at(t, T + O.digitAt + i * .09, .8)))}px)`));
  move($('sheen'), `translateX(${-300 + 1500 * soft(at(t, L + .25, 1))}px) skewX(-18deg)`); if ($('sheen')) $('sheen').style.opacity = t > L + .2 && t < L + 1.3 ? 1 : 0;
  $$('.c').forEach((e, i) => move(e, `translateY(${90 * (1 - out(at(t, L - .42 + i * .10, .75)))}px)`));
  const l = out(at(t, L - .16, .8)), a = out(at(t, L - .06, .8));
  if ($('logo')) { $('logo').style.opacity = Math.min(1, at(t, L - .16, .22)); move($('logo'), `translateY(${64 * (1 - l)}px) scale(${.90 + .10 * l})`) }
  if ($('mark')) { $('mark').style.opacity = Math.min(1, at(t, L - .06, .22)); move($('mark'), `translateY(${-50 * (1 - a)}px) scale(${.90 + .10 * a})`) }
}
function endCard(draw, speed) {
  fillEnd();
  window.frame = t => { shared(t); draw(t) };
  window.photo = async s => { const v = $('v'); if (v.dataset.s !== s) { v.dataset.s = s; v.src = s; await v.decode() } };
  window.ready = async () => {
    await loaded(); $$('.line').forEach(e => fit(e.firstElementChild, C.mark ? 710 : 920, 40)); fit($('city'), O.cityMax, 150);
    fit($('venue'), O.venueMax || 820, 44); fit($('address'), O.addressMax || 820, 27); fit($('date'), O.dateMax || 440, 44); fit($('cta'), 560, 38);
    let x = 0; $$('.digit').forEach(e => { e.style.left = x + 'px'; x += e.offsetWidth + (e.textContent === '1' ? O.gap[0] : O.gap[1]) }); frame(0); return problems };
  // pixels the fastest visible part moves between t and t+dt: decides how many exposures one frame needs
  window.motion = (t, dt) => {
    const box = () => $$('.s:not(#glow):not(#v),.h,.r,.c,.digit,.moves').map(e => { const r = e.getBoundingClientRect(), c = getComputedStyle(e); return { on: r.width && r.right > 0 && r.left < 1080 && r.bottom > 0 && r.top < 1920 && c.visibility !== 'hidden' && +c.opacity > 0, r: [r.left, r.top, r.right, r.bottom] } });
    frame(t); const a = box(); frame(t + dt); const b = box(); let m = speed ? speed(t, dt) : 0;
    a.forEach((p, i) => { if (p.on || b[i].on) p.r.forEach((v, j) => m = Math.max(m, Math.abs(v - b[i].r[j]))) }); return m };
  frame(0);
}
// --- cover: C.cover = {title[], name, lines[], person{src,size,face,box}, photo{src,size,face}, background, place, title_px}
const TITLE = { max: 936, min: 84 };
function cover(opt) {
  const c = C.cover, img = c.person && opt.person !== false ? c.person : c.photo, F = $$('.frame')[0];
  put('h1', c.title.map(esc).join('<br>')); put('.name', esc(c.name)); put('.lines', c.lines.map(esc).join('<br>'));
  $$('.logo').forEach(e => C.logo ? e.src = C.logo : e.remove()); $$('.mark').forEach(e => C.mark ? e.style.setProperty('--src', `url("${C.mark}")`) : e.remove());
  const p = document.createElement('img'); p.className = 'person'; p.src = img.src; F.prepend(p);
  const w = F.offsetWidth, h = F.offsetHeight, X = F.offsetLeft, Y = F.offsetTop, [W, H] = img.size; let s, x, y;
  if (c.place) [s, x, y] = [c.place[0] * 1080 / W, c.place[1], c.place[2]];
  else {
    const f = img.face || [W * .35, H * .2, W * .65, H * .42], [cx, cy, fh] = opt.face, b = img.box, mid = [(f[0] + f[2]) / 2, (f[1] + f[3]) / 2]; s = fh / (f[3] - f[1]);
    for (let i = 0; i < 60; i++, s *= 1.02) {                          // grow until no cut edge of the picture shows inside the frame
      if (!b && opt.zoom) s = Math.min(s, Math.max(w / W, h / H) * opt.zoom); x = cx - X - mid[0] * s; y = cy - Y - mid[1] * s;
      if (b) { const top = b[1] * s + y; if (top < opt.headroom) y += opt.headroom - top; const left = b[0] > 2 || x <= 0, right = b[2] < W - 2 || x + W * s >= w, low = b[3] * s + y >= (opt.bottom || h); if (left && right && low) break }
      else { x = Math.min(0, Math.max(w - W * s, x)); y = Math.min(0, Math.max(h - H * s, y)); if (W * s >= w && H * s >= h) break }
    }
  }
  p.style.cssText = `width:${W * s}px;left:${x}px;top:${y}px`;
  const f = img.face; window.FACE = f ? [X + x + f[0] * s, Y + y + f[1] * s, X + x + f[2] * s, Y + y + f[3] * s] : null; window.PLACE = [s * W / 1080, x, y];
  window.ready = async () => { await loaded(); if (c.title_px) $$('h1')[0].style.fontSize = c.title_px + 'px'; fit($$('h1')[0], opt.titleMax || TITLE.max, TITLE.min); fit($$('.name')[0], opt.nameMax || 700, 30); fit($$('.lines')[0], 720, 24); return problems };
}
