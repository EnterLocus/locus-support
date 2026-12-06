// Keep the scenery switch manual; labels and alternatives are localized at build time.
const places = {
  day: { image: 'promo/still-02-seat-v120.jpg', slug: 'sunlit-cafe' },
  night: { image: 'screenshots/milky-way-winter-garden-v120.jpg', slug: 'winter-garden-breeze' },
  space: { image: 'screenshots/saturn-winter-garden-v120.jpg', slug: 'winter-garden-breeze' },
};
const tabs = [...document.querySelectorAll('[data-place][role="tab"]')];
const picture = document.querySelector('#place-image');
const placeLink = document.querySelector('#place-link');
const panel = document.querySelector('#place-panel');
function selectPlace(tab) {
  const place = places[tab.dataset.place];
  picture.alt = tab.dataset.imageAlt;
  placeLink.setAttribute('aria-label', tab.dataset.imageLabel);
  for (const item of tabs) {
    item.setAttribute('aria-selected', String(item === tab));
    item.tabIndex = item === tab ? 0 : -1;
  }
  picture.src = '/assets/' + place.image;
  const language = document.documentElement.lang;
  const prefix = language === 'en' ? '' : '/' + language;
  placeLink.href = `${prefix}/gallery/place/${place.slug}/`;
  panel.setAttribute('aria-labelledby', tab.id);
}
for (const [index, tab] of tabs.entries()) {
  tab.addEventListener('click', () => selectPlace(tab));
  tab.addEventListener('keydown', event => {
    const next = {
      ArrowRight: (index + 1) % tabs.length,
      ArrowLeft: (index + tabs.length - 1) % tabs.length,
      Home: 0,
      End: tabs.length - 1,
    }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    selectPlace(tabs[next]);
    tabs[next].focus();
  });
}
for (const place of Object.values(places)) {
  const image = new Image();
  image.src = '/assets/' + place.image;
}

const filmLink = document.querySelector('a[data-promo-video]');
if (filmLink && typeof HTMLDialogElement !== 'undefined') {
  filmLink.addEventListener('click', event => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    let dialog = document.querySelector('#promo-video-dialog');
    if (!dialog) {
      dialog = document.createElement('dialog');
      dialog.id = 'promo-video-dialog';
      dialog.className = 'promo-video-dialog';
      dialog.setAttribute('aria-label', filmLink.getAttribute('aria-label') || 'Locus film');
      const closeBtn = document.createElement('button');
      closeBtn.type = 'button';
      closeBtn.className = 'promo-video-close';
      closeBtn.setAttribute('aria-label', 'Close');
      closeBtn.textContent = '×';
      const video = document.createElement('video');
      video.controls = true;
      video.playsInline = true;
      video.preload = 'auto';
      video.poster = filmLink.dataset.promoPoster || '';
      const source = document.createElement('source');
      source.src = filmLink.dataset.promoVideo;
      source.type = 'video/mp4';
      video.appendChild(source);
      dialog.appendChild(closeBtn);
      dialog.appendChild(video);
      closeBtn.addEventListener('click', () => dialog.close());
      dialog.addEventListener('click', e => { if (e.target === dialog) dialog.close(); });
      dialog.addEventListener('close', () => { video.pause(); });
      document.body.appendChild(dialog);
    }
    const video = dialog.querySelector('video');
    dialog.showModal();
    video.play().catch(() => {});
  });
}
