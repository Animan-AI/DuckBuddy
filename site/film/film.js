'use strict';

const chapters = [
  [0, 'pcb', '从铜线到电路板', 'From copper to PCB'],
  [15.5, 'cpu', '香橙派与双机型', 'Orange Pi, two builds'],
  [39, 'build', '整机装配', 'Exploded assembly'],
  [45.6, 'senses', '它怎么看、怎么听', 'Sight, sound and behavior'],
  [68, 'steps', '小黑第一次走路', 'Xiaohei’s first walk'],
  [75, 'turn', '喊它一声', 'Call its name'],
  [89, 'motion', '轮滑与前滚翻', 'Walk, skate and roll'],
  [103, 'next', '两个二次开发构想', 'Two project ideas'],
];

const player = document.querySelector('#film');
const start = document.querySelector('.start');
const list = document.querySelector('#chapters');
const language = document.querySelector('#language');
const address = new URL(window.location.href);
const english = address.searchParams.get('lang') === 'en';
if (english) {
  document.documentElement.lang = 'en';
  for (const el of document.querySelectorAll('[data-en]')) el.textContent = el.dataset.en;
  language.textContent = '中文';
  language.hreflang = language.lang = 'zh-CN';
  document.title = 'From a pulse to a first step · DuckBuddy';
  document.querySelector('#repository').href += '/blob/main/README-EN.md';
  player.setAttribute('aria-label', document.title);
  for (const track of player.textTracks) {
    track.mode = track.language === 'en' ? 'showing' : 'disabled';
  }
}

const seconds = s => String(Math.floor(s)).padStart(2, '0');
const clock = t => seconds(t / 60) + ':' + seconds(t % 60);
const buttons = chapters.map(([t, file, zh, en]) => {
  const li = document.createElement('li');
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'chapter';
  button.innerHTML = `<img alt="" width="196" height="110" src="${file}.jpg"><span class="info"><time datetime="PT${t}S">${clock(t)}</time><span>${english ? en : zh}</span></span>`;
  button.addEventListener('click', () => {
    address.searchParams.set('t', t);
    history.replaceState(null, '', address.href);
    playAt(t);
    if (player.getBoundingClientRect().top < 0) player.scrollIntoView({block:'center'});
  });
  li.append(button);
  list.append(li);
  return button;
});

function showPosition(t) {
  let index = 0;
  while (index + 1 < chapters.length && chapters[index + 1][0] <= t + 0.002) index++;
  if (!buttons[index].hasAttribute('aria-current')) {
    for (const b of buttons) b.removeAttribute('aria-current');
    buttons[index].setAttribute('aria-current', 'true');
  }
  const alternate = new URL(address);
  if (english) alternate.searchParams.delete('lang');
  else alternate.searchParams.set('lang','en');
  if (t > 0) alternate.searchParams.set('t', Math.floor(t));
  else alternate.searchParams.delete('t');
  language.href = alternate.href;
}

async function playAt(t) {
  const focusPlayer = document.activeElement === start;
  start.hidden = true;
  player.controls = true;
  player.currentTime = t;
  if (focusPlayer) player.focus({preventScroll:true});
  try {
    await player.play();
  } catch (error) {
    if (error.name !== 'AbortError' && error.name !== 'NotAllowedError') showError();
  }
}
function showError() {
  start.hidden = true;
  player.controls = true;
  document.querySelector('.problem').hidden = false;
}

const t = Number(address.searchParams.get('t'));
const initial = Number.isFinite(t) && t >= 0 && t < 117 ? t : 0;
document.querySelector('.chapters').hidden = false;
player.addEventListener('error', showError);
player.querySelector('source').addEventListener('error', showError);
player.addEventListener('timeupdate', () => showPosition(player.currentTime));
player.addEventListener('play', () => {
  start.hidden = true;
  player.controls = true;
});
showPosition(initial);
if (initial) {
  // Arrive on the requested frame. Only an explicit play action starts sound.
  player.preload = 'auto';
  player.currentTime = initial;
} else {
  player.controls = false;
  start.hidden = false;
  start.addEventListener('click', () => playAt(0));
}
