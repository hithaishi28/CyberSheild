
(() => {
  const pages = {
    '/': 'index.html',
    '/index': 'index.html',
    '/dashboard': 'dashboard.html',
    '/detector': 'detector.html',
    '/simulator': 'simulator.html',
    '/visualizer': 'visualizer.html',
    '/permissions': 'permissions.html',
    '/learn': 'learn.html',
    '/resources': 'resources.html',
    '/auth': 'auth.html'
  };

  function localPage(path) {
    const target = pages[path];

    if (!target) return null;

    return target;
  }

  // Convert internal website links into local mobile page links.
  document.querySelectorAll('a[href^="/"]').forEach(link => {
    const url = new URL(link.href, location.href);

    if (url.origin !== location.origin) return;

    const target = localPage(url.pathname.replace(/\/$/, '') || '/');

    if (!target) return;

    link.href = target + url.search + url.hash;
  });

  // Handle login and other redirects that use location.assign().
  const originalAssign = window.location.assign.bind(window.location);

  window.cyberShieldMobileNavigate = path => {
    const url = new URL(path, location.href);

    if (url.origin === location.origin) {
      const target = localPage(url.pathname.replace(/\/$/, '') || '/');

      if (target) {
        originalAssign(target + url.search + url.hash);
        return;
      }
    }

    originalAssign(path);
  };
})();
