/* GitHub Pages static-demo fetch shim: read-only fixtures, no backend. */
(() => {
  window.__MTPAN_STATIC_DEMO__ = true;
  const realFetch = window.fetch.bind(window);
  const endpoints = new Set([
    'dashboard', 'notifications', 'schedule', 'exams',
    'todos', 'papers', 'projects', 'targets',
  ]);
  window.fetch = (input, init = {}) => {
    const raw = typeof input === 'string' ? input : (input && input.url) || '';
    try {
      const url = new URL(raw, window.location.href);
      if (url.origin === window.location.origin && url.pathname.startsWith('/api/')) {
        const name = url.pathname.slice('/api/'.length).replace(/\/+$/, '');
        if (endpoints.has(name) && (!init.method || init.method.toUpperCase() === 'GET')) {
          const fixture = new URL(`demo-data/${name}.json`, document.baseURI).href;
          return realFetch(fixture, { ...init, cache: 'no-store' });
        }
        return Promise.resolve(new Response(JSON.stringify({
          ok: false,
          error: { code: 'static_demo_read_only', message: 'GitHub Pages 静态演示为只读快照，写操作不会保存。' },
        }), { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8' } }));
      }
    } catch (error) {
      /* Fall through to the real fetch for anything unexpected. */
    }
    return realFetch(input, init);
  };
})();
