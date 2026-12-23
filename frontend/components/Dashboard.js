window.AppComponents = window.AppComponents || {};

(function () {
  const { Icon, PriorityBadge, CategoryBadge } = window.AppComponents;

  const PRIORITY_BAR_COLORS = {
    Critical: 'bg-rose-500',
    High: 'bg-amber-500',
    Normal: 'bg-blue-500',
    Low: 'bg-slate-400',
  };

  const CATEGORY_BAR_COLORS = {
    Work: 'bg-indigo-600',
    Education: 'bg-purple-600',
    Finance: 'bg-emerald-600',
    Meetings: 'bg-sky-500',
    Complaints: 'bg-orange-500',
    Promotions: 'bg-pink-500',
    Personal: 'bg-teal-500',
  };

  function StatCard({ label, value, icon, accent, subtext, onClick }) {
    return (
      <div
        onClick={onClick}
        className={`group rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-4 shadow-sm hover:shadow-md transition-all duration-200 ${onClick ? 'cursor-pointer hover:-translate-y-0.5' : ''}`}
      >
        <div className="flex items-start justify-between">
          <div>
            <p className="text-xs font-medium text-slate-500 dark:text-slate-400 uppercase tracking-wider">{label}</p>
            <p className="mt-1.5 text-2xl font-bold text-slate-900 dark:text-white font-mono">{value}</p>
            {subtext && <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{subtext}</p>}
          </div>
          <div className={`p-2.5 rounded-xl ${accent}`}>
            <Icon name={icon} className="w-5 h-5" />
          </div>
        </div>
      </div>
    );
  }

  function Dashboard({ data, loading, onNavigate, onOpenEmail }) {
    if (loading || !data) {
      return (
        <div className="flex items-center justify-center h-64">
          <div className="flex items-center gap-3 text-slate-500">
            <Icon name="Loader2" className="w-6 h-6 animate-spin text-brand-600" />
            <span>Loading Email Intelligence Dashboard...</span>
          </div>
        </div>
      );
    }

    const total = Math.max(data.total_emails, 1);
    const maxCat = Math.max(...(data.category_distribution || []).map((c) => c.count), 1);

    return (
      <div className="space-y-6 fade-in">
        {/* Hero Banner */}
        <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-navy-700 via-navy-600 to-brand-700 text-white p-6 shadow-lg">
          <div className="relative z-10 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
            <div>
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/15 backdrop-blur-sm text-xs font-medium mb-2">
                <Icon name="Sparkles" className="w-3.5 h-3.5 text-purple-200" />
                <span>AI Priority Engine Active • {data.total_emails} Emails Indexed</span>
              </div>
              <h2 className="text-2xl font-bold tracking-tight">Email Intelligence Overview</h2>
              <p className="text-sm text-indigo-100 mt-1 max-w-2xl">
                Automatically classifying incoming messages, predicting urgency, and orchestrating tasks with human-in-the-loop approval.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <button
                onClick={() => onNavigate('analyzer')}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white text-navy-700 font-semibold text-sm shadow hover:bg-indigo-50 transition"
              >
                <Icon name="Brain" className="w-4 h-4 text-brand-600" />
                Analyse New Email
              </button>
              <button
                onClick={() => onNavigate('workflow')}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white/15 hover:bg-white/25 text-white font-medium text-sm border border-white/20 transition"
              >
                <Icon name="CheckSquare" className="w-4 h-4" />
                Review Actions ({data.pending_actions})
              </button>
            </div>
          </div>
        </div>

        {/* 7 KPI Cards */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-7 gap-4">
          <StatCard
            label="Total Emails"
            value={data.total_emails}
            icon="Mail"
            accent="bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
            subtext={`${data.unread_emails} unread`}
            onClick={() => onNavigate('inbox')}
          />
          <StatCard
            label="Critical"
            value={data.critical_emails}
            icon="ShieldAlert"
            accent="bg-rose-50 text-rose-600 dark:bg-rose-950 dark:text-rose-300"
            subtext="Immediate action"
            onClick={() => onNavigate('inbox', { priority: 'Critical' })}
          />
          <StatCard
            label="High Priority"
            value={data.high_emails}
            icon="AlertTriangle"
            accent="bg-amber-50 text-amber-600 dark:bg-amber-950 dark:text-amber-300"
            subtext="Quick response"
            onClick={() => onNavigate('inbox', { priority: 'High' })}
          />
          <StatCard
            label="Normal"
            value={data.normal_emails}
            icon="Inbox"
            accent="bg-blue-50 text-blue-600 dark:bg-blue-950 dark:text-blue-300"
            subtext="Regular flow"
            onClick={() => onNavigate('inbox', { priority: 'Normal' })}
          />
          <StatCard
            label="Low Priority"
            value={data.low_emails}
            icon="Archive"
            accent="bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
            subtext="Informational"
            onClick={() => onNavigate('inbox', { priority: 'Low' })}
          />
          <StatCard
            label="Pending Tasks"
            value={data.pending_tasks}
            icon="ListTodo"
            accent="bg-purple-50 text-purple-600 dark:bg-purple-950 dark:text-purple-300"
            subtext={`${data.completed_tasks} completed`}
            onClick={() => onNavigate('workflow')}
          />
          <StatCard
            label="Deadlines"
            value={data.upcoming_deadlines_count}
            icon="CalendarClock"
            accent="bg-emerald-50 text-emerald-600 dark:bg-emerald-950 dark:text-emerald-300"
            subtext="Upcoming due"
            onClick={() => onNavigate('workflow')}
          />
        </div>

        {/* Charts Row */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Priority Distribution Chart */}
          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Priority Distribution</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">AI-predicted urgency breakdown across {data.total_emails} emails</p>
              </div>
              <Icon name="PieChart" className="w-5 h-5 text-brand-600" />
            </div>

            {/* Stacked visual bar */}
            <div className="h-4 w-full rounded-full overflow-hidden flex bg-slate-100 dark:bg-slate-800 mb-5">
              {(data.priority_distribution || []).map((item) => {
                const pct = (item.count / total) * 100;
                return (
                  <div
                    key={item.priority}
                    style={{ width: `${pct}%` }}
                    title={`${item.priority}: ${item.count} (${pct.toFixed(1)}%)`}
                    className={`${PRIORITY_BAR_COLORS[item.priority]} transition-all duration-500`}
                  />
                );
              })}
            </div>

            <div className="space-y-3">
              {(data.priority_distribution || []).map((item) => {
                const pct = ((item.count / total) * 100).toFixed(1);
                return (
                  <div key={item.priority} className="space-y-1">
                    <div className="flex items-center justify-between text-sm">
                      <div className="flex items-center gap-2">
                        <span className={`w-2.5 h-2.5 rounded-full ${PRIORITY_BAR_COLORS[item.priority]}`} />
                        <span className="font-medium text-slate-700 dark:text-slate-200">{item.priority}</span>
                      </div>
                      <span className="font-mono text-xs text-slate-600 dark:text-slate-400">
                        {item.count} ({pct}%)
                      </span>
                    </div>
                    <div className="h-2 w-full rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                      <div
                        style={{ width: `${pct}%` }}
                        className={`h-full rounded-full ${PRIORITY_BAR_COLORS[item.priority]} transition-all duration-500`}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Category Distribution Chart */}
          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Email Categories</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">Scikit-learn TF-IDF + NLP classification</p>
              </div>
              <Icon name="BarChart3" className="w-5 h-5 text-navy-600 dark:text-indigo-400" />
            </div>

            <div className="space-y-3">
              {(data.category_distribution || []).map((item) => {
                const widthPct = ((item.count / maxCat) * 100).toFixed(1);
                const sharePct = ((item.count / total) * 100).toFixed(1);
                return (
                  <div
                    key={item.category}
                    onClick={() => onNavigate('inbox', { category: item.category })}
                    className="cursor-pointer group"
                  >
                    <div className="flex items-center justify-between text-sm mb-1">
                      <span className="font-medium text-slate-700 dark:text-slate-200 group-hover:text-brand-600 transition">
                        {item.category}
                      </span>
                      <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
                        {item.count} emails ({sharePct}%)
                      </span>
                    </div>
                    <div className="h-2.5 w-full rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                      <div
                        style={{ width: `${widthPct}%` }}
                        className={`h-full rounded-full ${CATEGORY_BAR_COLORS[item.category] || 'bg-indigo-500'} transition-all duration-500`}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Bottom Row: Critical/High Emails & Upcoming Deadlines */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Attention Required Emails */}
          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <Icon name="Zap" className="w-5 h-5 text-rose-500" />
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Top Priority Emails</h3>
              </div>
              <button
                onClick={() => onNavigate('inbox', { priority: 'Critical' })}
                className="text-xs font-semibold text-brand-600 hover:text-brand-700 dark:text-purple-400"
              >
                View all →
              </button>
            </div>
            <div className="divide-y divide-slate-100 dark:divide-slate-800">
              {(data.recent_priority_emails || []).map((em) => (
                <div
                  key={em.id}
                  onClick={() => onOpenEmail(em.id)}
                  className="py-3 first:pt-0 last:pb-0 cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/50 -mx-2 px-2 rounded-xl transition"
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-xs font-semibold text-slate-600 dark:text-slate-300 truncate">{em.sender_name}</span>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <PriorityBadge priority={em.priority} overridden={em.priority_overridden} />
                      <span className="text-[11px] font-mono text-slate-400">{em.urgency_score}/100</span>
                    </div>
                  </div>
                  <p className="text-sm font-semibold text-slate-900 dark:text-white truncate">{em.subject}</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400 truncate mt-0.5">{em.recommended_action}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Upcoming Deadlines */}
          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <Icon name="CalendarClock" className="w-5 h-5 text-brand-600" />
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Upcoming Deadlines</h3>
              </div>
              <button
                onClick={() => onNavigate('workflow')}
                className="text-xs font-semibold text-brand-600 hover:text-brand-700 dark:text-purple-400"
              >
                Open workflow →
              </button>
            </div>
            <div className="space-y-2.5">
              {(data.upcoming_deadlines || []).map((dl) => (
                <div
                  key={dl.id}
                  onClick={() => dl.email_id && onOpenEmail(dl.email_id)}
                  className="flex items-start justify-between gap-3 p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-100 dark:border-slate-800 cursor-pointer hover:border-brand-500/40 transition"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-slate-900 dark:text-white truncate">{dl.title}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                      From: {dl.sender_name || 'Manual Task'} • {dl.reminder_suggested}
                    </p>
                  </div>
                  <div className="shrink-0 text-right">
                    <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-xs font-semibold text-navy-700 dark:text-purple-300">
                      <Icon name="Clock" className="w-3 h-3" />
                      {dl.deadline}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

  window.AppComponents.Dashboard = Dashboard;
})();
