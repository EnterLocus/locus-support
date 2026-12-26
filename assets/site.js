// Shared navigation. Search and language selection keep their existing public behavior.
(() => {
  const header = document.querySelector('.site-header');
  const nav = header?.querySelector('nav');
  if (!header || !nav) return;
  const t = text => window.LocusLocalization?.strings?.[text] || text;
  const actions = document.createElement('div');
  actions.className = 'site-actions';
  const search = nav.querySelector('.search-trigger');
  if (search) actions.append(search);
  const toggle = document.createElement('button');
  toggle.className = 'menu-toggle'; toggle.type = 'button';
  toggle.innerHTML = '<span></span><span></span>';
  toggle.setAttribute('aria-expanded', 'false');
  toggle.setAttribute('aria-label', t('Open menu'));
  nav.id = 'site-navigation'; toggle.setAttribute('aria-controls', nav.id);
  actions.append(toggle); header.append(actions); header.classList.add('is-enhanced');
  const narrow = matchMedia('(max-width: 1100px)');
  const isOpen = () => toggle.getAttribute('aria-expanded') === 'true';
  function setOpen(open, restore = false) {
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', t(open ? 'Close menu' : 'Open menu'));
    document.body.classList.toggle('menu-open', open);
    if (restore) toggle.focus();
  }
  toggle.addEventListener('click', () => setOpen(!isOpen()));
  nav.addEventListener('click', event => { if (event.target.closest('a')) setOpen(false); });
  search?.addEventListener('click', () => setOpen(false));
  document.addEventListener('keydown', event => {
    if (!isOpen() || document.querySelector('dialog[open]')) return;
    if (event.key === 'Escape') { event.preventDefault(); setOpen(false, true); }
    if (event.key === 'Tab') {
      const items = [toggle, ...nav.querySelectorAll('a, button:not([hidden]), select')];
      const index = items.indexOf(document.activeElement);
      event.preventDefault();
      items[(index + (event.shiftKey ? -1 : 1) + items.length) % items.length].focus();
    }
  });
  narrow.addEventListener('change', () => setOpen(false));
})();

// Terminal commands: copy exactly what is shown, without wrapping.
for (const terminal of document.querySelectorAll('.terminal')) {
  const code = terminal.querySelector('code');
  const t = text => window.LocusLocalization?.strings?.[text] || text;
  const icons = {
    Copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h8"/>',
    Copied: '<path d="m5 13 4 4L19 7"/>',
  };
  const button = document.createElement('button');
  button.className = 'terminal-copy'; button.type = 'button';
  button.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"></svg><span aria-live="polite"></span>';
  const show = state => {
    button.firstChild.innerHTML = icons[state];
    button.lastChild.textContent = t(state);
    button.classList.toggle('is-copied', state === 'Copied');
  };
  let timer;
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(code.textContent);
      show('Copied'); clearTimeout(timer); timer = setTimeout(show, 2000, 'Copy');
    } catch {
      // Without clipboard access, select the command for a manual copy.
      getSelection().selectAllChildren(code);
    }
  });
  show('Copy'); terminal.append(button);
}

// Keep Locus Studio download links and version labels pointed at the latest GitHub release.
(() => {
  const links = [...document.querySelectorAll('[data-studio-download]')];
  const labels = [...document.querySelectorAll('[data-studio-version]')];
  if (!links.length && !labels.length) return;
  const TAG_RE = /^locus-studio-v(\d+(?:\.\d+)+)-b(\d+)$/i;
  const DMG_RE = /^LocusStudio-[^/]+\.dmg$/;
  const URL_PREFIX = 'https://github.com/EnterLocus/locus-support/releases/download/';
  const CACHE_KEY = 'locus.studio.latestRelease.v1';
  const CACHE_TTL_MS = 15 * 60 * 1000;

  const parseRelease = release => {
    if (!release || release.draft || release.prerelease) return null;
    const match = TAG_RE.exec(release.tag_name || '');
    if (!match) return null;
    const asset = (release.assets || []).find(
      item => DMG_RE.test(item?.name || '') && typeof item?.browser_download_url === 'string' && item.browser_download_url.startsWith(URL_PREFIX)
    );
    return asset ? { version: match[1], url: asset.browser_download_url } : null;
  };

  const apply = latest => {
    for (const link of links) link.href = latest.url;
    for (const label of labels) {
      const current = label.dataset.studioVersion;
      if (current && current !== latest.version && label.textContent.includes(current)) {
        label.textContent = label.textContent.replace(current, latest.version);
        label.dataset.studioVersion = latest.version;
      }
    }
  };

  try {
    const cached = JSON.parse(sessionStorage.getItem(CACHE_KEY) || 'null');
    if (cached && cached.url && cached.version && Date.now() - cached.at < CACHE_TTL_MS) {
      apply(cached);
      return;
    }
  } catch {}

  const headers = { Accept: 'application/vnd.github+json' };
  const load = async () => {
    const latestRes = await fetch('https://api.github.com/repos/EnterLocus/locus-support/releases/latest', { headers });
    let latest = latestRes.ok ? parseRelease(await latestRes.json()) : null;
    if (!latest) {
      const listRes = await fetch('https://api.github.com/repos/EnterLocus/locus-support/releases?per_page=10', { headers });
      if (listRes.ok) {
        const releases = await listRes.json();
        latest = Array.isArray(releases) ? releases.map(parseRelease).find(Boolean) : null;
      }
    }
    if (!latest) return;
    apply(latest);
    try { sessionStorage.setItem(CACHE_KEY, JSON.stringify({ ...latest, at: Date.now() })); } catch {}
  };
  load().catch(() => {});
})();

import('/assets/motion/motion.js');
