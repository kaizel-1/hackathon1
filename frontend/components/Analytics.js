window.AppComponents = window.AppComponents || {};

(function () {
  const { useState, useEffect } = React;
  const { Icon, apiFetch } = window.AppComponents;

  function Analytics({ onToast }) {
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
      apiFetch('/api/analytics')
        .then(setData)
        .catch((err) => onToast(err.message, 'error'))
        .finally(() => setLoading(false));
    }, []);

    if (loading || !data) {
      return (
        <div className="flex items-center justify-center h-64 text-slate-500 gap-2">
          <Icon name="Loader2" className="w-5 h-5 animate-spin text-brand-600" />
          Loading Email Priority Analytics...
        </div>
      );
    }

    const pendingTasks = data.task_stats?.Pending || 0;
    const completedTasks = data.task_stats?.Completed || 0;
    const totalTasks = Math.max(pendingTasks + completedTasks, 1);
    const taskRate = Math.round((completedTasks / totalTasks) * 100);

    const categories = ['Work', 'Education', 'Finance', 'Meetings', 'Complaints', 'Promotions', 'Personal'];
    const priorities = ['Critical', 'High', 'Normal', 'Low'];

    const matrixMap = {};
    (data.category_priority_matrix || []).forEach((row) => {
      matrixMap[`${row.category}_${row.priority}`] = row.cnt;
    });

    return (
      <div className="space-y-6 fade-in">
        {/* Top Metrics */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">AI Prediction Acceptance</span>
              <Icon name="Target" className="w-5 h-5 text-brand-600" />
            </div>
            <p className="text-3xl font-bold font-mono text-slate-900 dark:text-white">{data.ai_acceptance_rate}%</p>
            <p className="text-xs text-slate-500 mt-1">
              {data.override_count} manual overrides across {data.total_emails} emails
            </p>
          </div>

          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">Task Completion Rate</span>
              <Icon name="CheckCircle2" className="w-5 h-5 text-emerald-500" />
            </div>
            <p className="text-3xl font-bold font-mono text-slate-900 dark:text-white">{taskRate}%</p>
            <div className="mt-2 h-2 w-full rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
              <div style={{ width: `${taskRate}%` }} className="h-full bg-emerald-500 rounded-full transition-all duration-500" />
            </div>
            <p className="text-xs text-slate-500 mt-1.5">{completedTasks} completed / {pendingTasks} pending</p>
          </div>

          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">Workflow Action Decisions</span>
              <Icon name="GitPullRequest" className="w-5 h-5 text-navy-600 dark:text-indigo-400" />
            </div>
            <div className="flex items-center gap-4 mt-2">
              <div>
                <p className="text-xl font-bold font-mono text-emerald-600">{data.action_stats?.Approved || 0}</p>
                <p className="text-xs text-slate-500">Approved</p>
              </div>
              <div>
                <p className="text-xl font-bold font-mono text-amber-600">{data.action_stats?.Pending || 0}</p>
                <p className="text-xs text-slate-500">Pending</p>
              </div>
              <div>
                <p className="text-xl font-bold font-mono text-slate-500">{data.action_stats?.Rejected || 0}</p>
                <p className="text-xs text-slate-500">Rejected</p>
              </div>
            </div>
          </div>
        </div>

        {/* Average Urgency by Category */}
        <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm">
          <h3 className="text-base font-bold text-slate-900 dark:text-white mb-1">Average Urgency Score by Category</h3>
          <p className="text-xs text-slate-500 mb-4">Helps identify which communication channels carry the highest operational urgency</p>
          <div className="space-y-3">
            {(data.category_urgency || []).map((row) => (
              <div key={row.category} className="space-y-1">
                <div className="flex items-center justify-between text-sm">
                  <span className="font-medium text-slate-700 dark:text-slate-200">{row.category} ({row.total} emails)</span>
                  <span className="font-mono text-xs font-semibold text-navy-700 dark:text-purple-300">{row.avg_urgency} / 100</span>
                </div>
                <div className="h-2.5 w-full rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                  <div
                    style={{ width: `${row.avg_urgency}%` }}
                    className="h-full rounded-full bg-gradient-to-r from-navy-600 to-brand-600 transition-all duration-500"
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Category x Priority Matrix */}
        <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm overflow-x-auto">
          <h3 className="text-base font-bold text-slate-900 dark:text-white mb-1">Category × Priority Distribution Matrix</h3>
          <p className="text-xs text-slate-500 mb-4">Cross-tabulation of all indexed emails</p>
          <table className="w-full text-sm text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-xs uppercase text-slate-500">
                <th className="py-2.5 px-3">Category</th>
                {priorities.map((p) => (
                  <th key={p} className="py-2.5 px-3 text-center">{p}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {categories.map((cat) => (
                <tr key={cat} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="py-2.5 px-3 font-semibold text-slate-800 dark:text-slate-200">{cat}</td>
                  {priorities.map((p) => {
                    const val = matrixMap[`${cat}_${p}`] || 0;
                    return (
                      <td key={p} className="py-2.5 px-3 text-center font-mono text-xs">
                        <span className={`inline-block min-w-[2.2rem] px-2 py-0.5 rounded-md ${
                          val > 0
                            ? 'bg-indigo-50 text-navy-700 dark:bg-purple-950/60 dark:text-purple-300 font-semibold'
                            : 'text-slate-400'
                        }`}>
                          {val}
                        </span>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  window.AppComponents.Analytics = Analytics;
})();
