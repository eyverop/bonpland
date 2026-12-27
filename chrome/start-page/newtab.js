'use strict';
const words = {
  en: ['Start Page', 'Favorites', 'Frequently Visited'],
  es: ['Página de inicio', 'Favoritos', 'Visitados con frecuencia'],
  zh: ['起始页', '个人收藏', '经常访问'],
}[navigator.language.slice(0, 2)] ?? ['Start Page', 'Favorites', 'Frequently Visited'];
// What Favorites shows while the bookmarks bar is empty.
const starters = [
  ['Google', 'https://www.google.com/', '#4285f4'], ['YouTube', 'https://www.youtube.com/', '#ff0033'],
  ['Wikipedia', 'https://www.wikipedia.org/', '#54595d'], ['GitHub', 'https://github.com/', '#24292f'],
  ['Gmail', 'https://mail.google.com/', '#ea4335'], ['Maps', 'https://maps.google.com/', '#34a853'],
];

const faviconURL = (url) => `/_favicon/?pageUrl=${encodeURIComponent(url)}&size=64`;
const pixels = async (url) => (await (await fetch(faviconURL(url))).blob()).text();
// What Chrome answers for a site that it has no icon of.
const missing = pixels('https://no-icon.invalid/');
const tints = ['#007aff', '#34c759', '#ff9500', '#ff3b30', '#af52de', '#5856d6', '#00a3b4', '#8e8e93'];
const tint = (text) => tints[[...text].reduce((sum, c) => sum + c.codePointAt(0), 0) % tints.length];

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function favicon(url) {
  const img = element('img');
  img.src = faviconURL(url);
  img.alt = '';
  return img;
}

// As Safari: a coloured letter instead of a blank icon.
function lettered(icon, url, name) {
  Promise.all([pixels(url), missing]).then(([mine, none]) => {
    if (mine !== none) return;
    icon.replaceChildren(name[0].toUpperCase());
    icon.style.background = tint(name);
  });
}

function thumbnail({ title, url }) {
  const small = element('span', 'small');
  small.append(favicon(url));
  lettered(small, url, title || new URL(url).hostname);
  return small;
}

function tile(node, name, icon) {
  node.classList.add('site');
  node.title = name;
  node.append(icon, element('span', 'name', name));
  return node;
}

function site({ title, url, color }) {
  const link = element('a');
  link.href = url;
  const name = title || new URL(url).hostname.replace(/^www\./, '');
  const icon = element('span', 'icon', color ? name[0] : '');
  if (color) icon.style.background = color;
  else {
    icon.append(favicon(url));
    lettered(icon, url, name);
  }
  return tile(link, name, icon);
}

const openable = (b) => b.children || /^(https?|file):/.test(b.url);

function show(items, title) {
  const section = document.getElementById('favorites');
  const heading = section.querySelector('h1');
  heading.textContent = title ?? words[1];
  if (title) {
    const back = element('button', '', '‹');
    back.ariaLabel = words[1];
    back.onclick = load;
    heading.prepend(back);
  }
  section.querySelector('nav').replaceChildren(...items.filter(openable).map((b) => {
    if (!b.children) return site(b);
    const button = element('button');
    const icon = element('span', 'icon folder');
    icon.append(...b.children.filter((c) => c.url && openable(c)).slice(0, 9).map(thumbnail));
    button.onclick = () => show(b.children, b.title);
    return tile(button, b.title, icon);
  }));
}

async function load() {
  const [bar] = await chrome.bookmarks.getSubTree('1'); // the bookmarks bar
  show(bar.children.length ? bar.children : starters.map(([title, url, color]) => ({ title, url, color })));
}

document.title = words[0];
document.querySelector('#frequent h1').textContent = words[2];
load();
chrome.topSites.get((sites) => {
  const frequent = document.getElementById('frequent');
  // A new profile lists the Web Store without anybody having opened it.
  const visited = sites.filter((s) => openable(s) && !s.url.startsWith('https://chromewebstore.google.com/') && !s.url.startsWith('https://chrome.google.com/webstore'));
  frequent.querySelector('nav').replaceChildren(...visited.slice(0, 8).map(site));
  frequent.hidden = !visited.length;
});
