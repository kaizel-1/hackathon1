window.AppComponents = window.AppComponents || {};

(function () {
  const { createElement } = React;

  function toPascalCase(str) {
    return str.replace(/(^\w|-\w)/g, (m) => m.replace('-', '').toUpperCase());
  }

  function Icon({ name, className = 'w-4 h-4', strokeWidth = 2 }) {
    const iconKey = name in (window.lucide?.icons || {}) ? name : toPascalCase(name);
    const iconDef = window.lucide?.icons?.[iconKey];
    if (!iconDef || !window.lucide?.createElement) {
      return <span className={`inline-block ${className}`} />;
    }
    let svgInner = '';
    try {
      const el = window.lucide.createElement(iconDef);
      svgInner = el ? el.innerHTML : '';
    } catch (_) {
      return <span className={`inline-block ${className}`} />;
    }
    return createElement('svg', {
      xmlns: 'http://www.w3.org/2000/svg',
      viewBox: '0 0 24 24',
      fill: 'none',
      stroke: 'currentColor',
      strokeWidth,
      strokeLinecap: 'round',
      strokeLinejoin: 'round',
      className,
      dangerouslySetInnerHTML: { __html: svgInner },
    });
  }

  const PRIORITY_STYLES = {
    Critical: 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800',
    High: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800',
    Normal: 'bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800',
    Low: 'bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700',
  };

  const PRIORITY_DOTS = {
    Critical: 'bg-rose-500',
    High: 'bg-amber-500',
    Normal: 'bg-blue-500',
    Low: 'bg-slate-400',
  };

  const CATEGORY_STYLES = {
    Work: 'bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-300 dark:border-indigo-800',
    Education: 'bg-purple-50 text-purple-700 border-purple-200 dark:bg-purple-950/60 dark:text-purple-300 dark:border-purple-800',
    Finance: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800',
    Meetings: 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800',
    Complaints: 'bg-orange-50 text-orange-700 border-orange-200 dark:bg-orange-950/60 dark:text-orange-300 dark:border-orange-800',
    Promotions: 'bg-pink-50 text-pink-700 border-pink-200 dark:bg-pink-950/60 dark:text-pink-300 dark:border-pink-800',
    Personal: 'bg-teal-50 text-teal-700 border-teal-200 dark:bg-teal-950/60 dark:text-teal-300 dark:border-teal-800',
  };

  function PriorityBadge({ priority, overridden = false }) {
    const cls = PRIORITY_STYLES[priority] || PRIORITY_STYLES.Normal;
    const dot = PRIORITY_DOTS[priority] || PRIORITY_DOTS.Normal;
    return (
      <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cls}`}>
        <span className={`w-1.5 h-1.5 rounded-full ${dot}`} />
        {priority}
        {overridden && <span title="Manually overridden">*</span>}
      </span>
    );
  }

  function CategoryBadge({ category }) {
    const cls = CATEGORY_STYLES[category] || CATEGORY_STYLES.Work;
    return (
      <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}>
        {category}
      </span>
    );
  }

  const API_BASE_URL = window.PULSEMAIL_API_BASE || 'https://pulsemail-ai-backend.onrender.com';

  async function apiFetch(url, options = {}) {
    const targetUrl = url.startsWith('http://') || url.startsWith('https://')
      ? url
      : `${API_BASE_URL}${url}`;
    const res = await fetch(targetUrl, {
      headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
      ...options,
    });
    if (!res.ok) {
      let msg = `Request failed (${res.status})`;
      try {
        const err = await res.json();
        if (err.detail) msg = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail);
      } catch (_) {}
      throw new Error(msg);
    }
    return res.json();
  }

  window.AppComponents.Icon = Icon;
  window.AppComponents.PriorityBadge = PriorityBadge;
  window.AppComponents.CategoryBadge = CategoryBadge;
  window.AppComponents.API_BASE_URL = API_BASE_URL;
  window.AppComponents.apiFetch = apiFetch;
})();
