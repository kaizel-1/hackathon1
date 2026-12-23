window.AppComponents = window.AppComponents || {};

(function () {
  const { useState, useEffect } = React;
  const { Icon, apiFetch } = window.AppComponents;

  const EVENT_BADGES = {
    PRIORITY_OVERRIDE: { label: 'Priority Override', cls: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300', icon: 'Sliders' },
    EMAIL_ANALYZED: { label: 'Email Analyzed', cls: 'bg-purple-100 text-purple-800 dark:bg-purple-950 dark:text-purple-300', icon: 'Brain' },
    TASK_CREATED: { label: 'Task Created', cls: 'bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300', icon: 'PlusCircle' },
    TASK_UPDATED: { label: 'Task Updated', cls: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300', icon: 'CheckCircle2' },
    ACTION_APPROVED: { label: 'Action Approved', cls: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300', icon: 'Check' },
    ACTION_REJECTED: { label: 'Action Rejected', cls: 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300', icon: 'X' },
    AI_BATCH_ANALYSIS: { label: 'Batch Indexed', cls: 'bg-indigo-100 text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300', icon: 'Sparkles' },
    SETTINGS_UPDATED: { label: 'Settings Updated', cls: 'bg-slate-100 text-slate-800 dark:bg-slate-800 dark:text-slate-300', icon: 'Settings' },
  };

  function ActivityHistory({ onOpenEmail, onToast }) {
    const [activities, setActivities] = useState([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
      apiFetch('/api/activity')
        .then((res) => setActivities(res.activities || []))
        .catch((err) => onToast(err.message, 'error'))
        .finally(() => setLoading(false));
    }, []);

    return (
      <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 md:p-6 shadow-sm fade-in">
        <div className="flex items-center justify-between mb-5">
          <div>
            <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Icon name="History" className="w-5 h-5 text-brand-600" />
              Activity History & Audit Log
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">Tracks AI analyses, manual priority overrides, task completions, and workflow approvals</p>
          </div>
        </div>

        {loading ? (
          <div className="py-12 text-center text-slate-500">Loading activity history...</div>
        ) : activities.length === 0 ? (
          <div className="py-12 text-center text-slate-400">No activity recorded yet.</div>
        ) : (
          <div className="space-y-3">
            {activities.map((act) => {
              const meta = EVENT_BADGES[act.event_type] || {
                label: act.event_type,
                cls: 'bg-slate-100 text-slate-700',
                icon: 'Activity',
              };
              return (
                <div key={act.id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200/60 dark:border-slate-800">
                  <div className="flex items-start sm:items-center gap-3">
                    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-semibold shrink-0 ${meta.cls}`}>
                      <Icon name={meta.icon} className="w-3.5 h-3.5" />
                      {meta.label}
                    </span>
                    <p className="text-sm text-slate-800 dark:text-slate-200">{act.description}</p>
                  </div>
                  <div className="flex items-center gap-3 shrink-0 text-xs">
                    {act.email_id && (
                      <button
                        onClick={() => onOpenEmail(act.email_id)}
                        className="text-brand-600 hover:underline font-semibold"
                      >
                        View Email
                      </button>
                    )}
                    <span className="font-mono text-slate-400">{act.created_at}</span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    );
  }

  window.AppComponents.ActivityHistory = ActivityHistory;
})();
