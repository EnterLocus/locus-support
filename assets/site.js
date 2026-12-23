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

import('/assets/motion/motion.js');
