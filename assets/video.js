// Load only visible films. Keep native player controls and direct watch links
// available when the browser or an extension prevents autoplay.
let activeTutorial;

function loadVideo(link, focus = false, start = 0) {
  if (!link.isConnected) return;
  const id = link.dataset.youtubeId;
  if (!/^[A-Za-z0-9_-]{11}$/.test(id)) return;
  const iframe = document.createElement('iframe');
  const tutorial = link.closest('.tutorial-film');
  iframe.src = tutorial
    ? `https://www.youtube-nocookie.com/embed/${id}?autoplay=1&playsinline=1&rel=0&start=${start}`
    : `https://www.youtube-nocookie.com/embed/${id}?autoplay=1&mute=1&playsinline=1&rel=0&loop=1&playlist=${id}`;
  iframe.title = link.getAttribute('aria-label');
  iframe.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
  iframe.allowFullscreen = true;
  iframe.referrerPolicy = 'strict-origin-when-cross-origin';
  if (tutorial) activeTutorial = { iframe, link };
  link.replaceWith(iframe);
  if (focus) iframe.focus();
}

const observer = 'IntersectionObserver' in window ? new IntersectionObserver(entries => {
  for (const entry of entries) {
    if (!entry.isIntersecting) continue;
    observer.unobserve(entry.target);
    loadVideo(entry.target);
  }
}, { threshold: 0.25 }) : null;

for (const link of document.querySelectorAll('a[data-youtube-id]')) {
  // Narrated tutorials start on demand. Keep only one lesson playing at a time.
  const film = link.closest('.tutorial-film');
  if (!film) observer?.observe(link);
  const triggers = film ? [link, ...film.querySelectorAll('.film-chapters a')] : [link];
  for (const trigger of triggers) {
    trigger.addEventListener('click', event => {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      if (!/^[A-Za-z0-9_-]{11}$/.test(link.dataset.youtubeId)) return;
      event.preventDefault();
      if (film && activeTutorial) activeTutorial.iframe.replaceWith(activeTutorial.link);
      observer?.unobserve(link);
      const start = parseInt(new URL(trigger.href).searchParams.get('t'), 10) || 0;
      loadVideo(link, true, start);
    });
  }
}
