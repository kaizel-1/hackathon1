(function () {
  const { useState, useEffect, useCallback } = React;
  const {
    Icon,
    apiFetch,
    Dashboard,
    Inbox,
    Workflow,
    Analyzer,
    Analytics,
    ActivityHistory,
    SettingsPage,
    ReviewPage,
    EvaluationPage,
  } = window.AppComponents;

  const NAV_ITEMS = [
    { id: 'dashboard', label: 'Dashboard', icon: 'LayoutDashboard' },
    { id: 'inbox', label: 'Smart Inbox', icon: 'Inbox' },
    { id: 'workflow', label: 'Workflow & Tasks', icon: 'CheckSquare' },
    { id: 'analyzer', label: 'Email Analysis Lab', icon: 'Brain' },
    { id: 'analytics', label: 'Priority Analytics', icon: 'BarChart3' },
    { id: 'activity', label: 'Activity History', icon: 'History' },
    { id: 'settings', label: 'Settings', icon: 'Settings' },
  ];

  function App() {
    const [activeTab, setActiveTab] = useState('dashboard');
    const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

    const [dashboardData, setDashboardData] = useState(null);
    const [dashboardLoading, setDashboardLoading] = useState(true);

    const [inboxFilter, setInboxFilter] = useState(null);
    const [selectedEmailId, setSelectedEmailId] = useState(null);

    const [notifications, setNotifications] = useState([]);
    const [unreadNotifs, setUnreadNotifs] = useState(0);
    const [notifOpen, setNotifOpen] = useState(false);

    const [settings, setSettings] = useState({
      dark_mode: false,
      user_name: 'Aarav Sharma',
      user_email: 'aarav.sharma@campus.edu',
      user_role: 'Computer Science Senior & Hackathon Lead',
      ai_sensitivity: 'Balanced',
    });

    const [toast, setToast] = useState(null);

    const showToast = useCallback((message, type = 'info') => {
      setToast({ message, type, id: Date.now() });
      setTimeout(() => {
        setToast((prev) => (prev && Date.now() - prev.id >= 2900 ? null : prev));
      }, 3100);
    }, []);

    const refreshAll = useCallback(async () => {
      try {
        const [dash, notifRes] = await Promise.all([
          apiFetch('/api/dashboard'),
          apiFetch('/api/notifications'),
        ]);
        setDashboardData(dash);
        setNotifications(notifRes.notifications || []);
        setUnreadNotifs(notifRes.unread_count || 0);
      } catch (err) {
        console.error(err);
      } finally {
        setDashboardLoading(false);
      }
    }, []);

    useEffect(() => {
      refreshAll();
      apiFetch('/api/settings')
        .then((s) => setSettings(s))
        .catch(() => {});
    }, [refreshAll]);

    useEffect(() => {
      if (settings.dark_mode) {
        document.documentElement.classList.add('dark');
      } else {
        document.documentElement.classList.remove('dark');
      }
    }, [settings.dark_mode]);

    const toggleDarkMode = async () => {
      const next = !settings.dark_mode;
      setSettings((prev) => ({ ...prev, dark_mode: next }));
      try {
        await apiFetch('/api/settings', {
          method: 'PATCH',
          body: JSON.stringify({ dark_mode: next }),
        });
      } catch (_) {}
    };

    const handleNavigate = (tab, filter = null) => {
      setActiveTab(tab);
      if (filter) setInboxFilter(filter);
      setMobileMenuOpen(false);
    };

    const handleOpenEmail = (emailId) => {
      setSelectedEmailId(emailId);
      setActiveTab('inbox');
      setNotifOpen(false);
    };

    const handleMarkAllNotifsRead = async () => {
      try {
        await apiFetch('/api/notifications/mark-all-read', { method: 'POST' });
        refreshAll();
      } catch (_) {}
    };

    const currentTitle = NAV_ITEMS.find((n) => n.id === activeTab)?.label || 'Dashboard';

    return (
      <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
        {/* Mobile Sidebar Backdrop */}
        {mobileMenuOpen && (
          <div
            onClick={() => setMobileMenuOpen(false)}
            className="fixed inset-0 bg-slate-950/50 z-40 lg:hidden"
          />
        )}

        {/* Sidebar Navigation */}
        <aside
          className={`fixed lg:sticky top-0 left-0 z-50 h-screen w-64 bg-navy-800 text-slate-100 flex flex-col justify-between transition-transform duration-200 ${
            mobileMenuOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
          }`}
        >
          <div>
            {/* Brand */}
            <div className="px-5 py-5 flex items-center gap-3 border-b border-white/10">
              <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-brand-500 to-indigo-500 flex items-center justify-center shadow-lg">
                <Icon name="Sparkles" className="w-5 h-5 text-white" />
              </div>
              <div>
                <h1 className="text-base font-extrabold tracking-tight text-white">PulseMail AI</h1>
                <p className="text-[11px] text-indigo-300">Email Intelligence</p>
              </div>
            </div>

            {/* Nav Links */}
            <nav className="p-3 space-y-1">
              {NAV_ITEMS.map((item) => {
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => handleNavigate(item.id)}
                    className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium transition ${
                      active
                        ? 'bg-gradient-to-r from-brand-600 to-indigo-600 text-white shadow-md'
                        : 'text-slate-300 hover:bg-white/10 hover:text-white'
                    }`}
                  >
                    <span className="flex items-center gap-3">
                      <Icon name={item.icon} className="w-4 h-4" />
                      {item.label}
                    </span>
                    {item.id === 'inbox' && dashboardData?.unread_emails > 0 && (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-white/15 text-white">
                        {dashboardData.unread_emails}
                      </span>
                    )}
                    {item.id === 'workflow' && dashboardData?.pending_actions > 0 && (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-500 text-white">
                        {dashboardData.pending_actions}
                      </span>
                    )}
                  </button>
                );
              })}
            </nav>
          </div>

          {/* User Profile Card in Sidebar */}
          <div className="p-4 border-t border-white/10">
            <div
              onClick={() => handleNavigate('settings')}
              className="flex items-center gap-3 p-2.5 rounded-xl bg-white/5 hover:bg-white/10 cursor-pointer transition"
            >
              <div className="w-9 h-9 rounded-full bg-brand-600 flex items-center justify-center font-bold text-sm text-white shrink-0">
                {(settings.user_name || 'A')[0]}
              </div>
              <div className="min-w-0">
                <p className="text-xs font-bold text-white truncate">{settings.user_name}</p>
                <p className="text-[11px] text-indigo-300 truncate">{settings.user_email}</p>
              </div>
            </div>
          </div>
        </aside>

        {/* Main Content Area */}
        <div className="flex-1 flex flex-col min-w-0">
          {/* Top Bar */}
          <header className="sticky top-0 z-30 h-16 bg-white/85 dark:bg-slate-900/85 backdrop-blur-md border-b border-slate-200/80 dark:border-slate-800 px-4 md:px-6 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <button
                onClick={() => setMobileMenuOpen(true)}
                className="lg:hidden p-2 rounded-xl hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <Icon name="Menu" className="w-5 h-5" />
              </button>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">{currentTitle}</h2>
              <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 text-[11px] font-semibold border border-emerald-200 dark:border-emerald-800">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                Demo Mode • SQLite + Scikit-learn
              </span>
            </div>

            <div className="flex items-center gap-2.5">
              <button
                onClick={toggleDarkMode}
                className="p-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 transition"
                title="Toggle Dark Mode"
              >
                <Icon name={settings.dark_mode ? 'Sun' : 'Moon'} className="w-4 h-4" />
              </button>

              {/* Notification Centre */}
              <div className="relative">
                <button
                  onClick={() => setNotifOpen(!notifOpen)}
                  className="relative p-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 transition"
                  title="Notification Centre"
                >
                  <Icon name="Bell" className="w-4 h-4" />
                  {unreadNotifs > 0 && (
                    <span className="absolute -top-1 -right-1 w-5 h-5 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center">
                      {unreadNotifs}
                    </span>
                  )}
                </button>

                {notifOpen && (
                  <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-xl z-50 overflow-hidden fade-in">
                    <div className="px-4 py-3 border-b border-slate-100 dark:border-slate-800 flex items-center justify-between">
                      <span className="text-sm font-bold">Notification Centre</span>
                      <button
                        onClick={handleMarkAllNotifsRead}
                        className="text-xs font-semibold text-brand-600 hover:underline"
                      >
                        Mark all read
                      </button>
                    </div>
                    <div className="max-h-80 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800">
                      {notifications.length === 0 ? (
                        <div className="p-6 text-center text-xs text-slate-400">No notifications</div>
                      ) : (
                        notifications.map((n) => (
                          <div
                            key={n.id}
                            onClick={() => n.email_id && handleOpenEmail(n.email_id)}
                            className={`p-3.5 cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/60 transition ${
                              !n.is_read ? 'bg-indigo-50/40 dark:bg-indigo-950/20' : ''
                            }`}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-xs font-bold text-slate-900 dark:text-white">{n.title}</span>
                              {!n.is_read && <span className="w-2 h-2 rounded-full bg-rose-500" />}
                            </div>
                            <p className="text-xs text-slate-600 dark:text-slate-300 mt-0.5 line-clamp-2">{n.message}</p>
                            <p className="text-[10px] font-mono text-slate-400 mt-1">{n.created_at}</p>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </header>

          {/* Page Content */}
          <main className="flex-1 p-4 md:p-6 max-w-7xl w-full mx-auto">
            {activeTab === 'dashboard' && (
              <Dashboard
                data={dashboardData}
                loading={dashboardLoading}
                onNavigate={handleNavigate}
                onOpenEmail={handleOpenEmail}
              />
            )}
            {activeTab === 'inbox' && (
              <Inbox
                initialFilter={inboxFilter}
                selectedEmailId={selectedEmailId}
                onSelectEmailId={setSelectedEmailId}
                onToast={showToast}
                onDataChanged={refreshAll}
              />
            )}
            {activeTab === 'workflow' && (
              <Workflow
                onOpenEmail={handleOpenEmail}
                onToast={showToast}
                onDataChanged={refreshAll}
              />
            )}
            {activeTab === 'analyzer' && (
              <Analyzer
                onToast={showToast}
                onDataChanged={refreshAll}
                onOpenEmail={handleOpenEmail}
              />
            )}
            {activeTab === 'analytics' && <Analytics onToast={showToast} />}
            {activeTab === 'activity' && (
              <ActivityHistory onOpenEmail={handleOpenEmail} onToast={showToast} />
            )}
            {activeTab === 'settings' && (
              <SettingsPage
                settings={settings}
                onSettingsUpdated={setSettings}
                onToast={showToast}
                onDataChanged={refreshAll}
              />
            )}
          </main>
        </div>

        {/* Toast Notification */}
        {toast && (
          <div className={`fixed bottom-5 right-5 z-50 px-4 py-3 rounded-xl shadow-lg text-sm font-semibold text-white flex items-center gap-2 fade-in ${
            toast.type === 'error'
              ? 'bg-rose-600'
              : toast.type === 'success'
              ? 'bg-emerald-600'
              : 'bg-navy-700'
          }`}>
            <Icon name={toast.type === 'error' ? 'AlertCircle' : 'CheckCircle2'} className="w-4 h-4" />
            {toast.message}
          </div>
        )}
      </div>
    );
  }

  class ErrorBoundary extends React.Component {
    constructor(props) {
      super(props);
      this.state = { error: null };
    }
    static getDerivedStateFromError(error) {
      return { error };
    }
    render() {
      if (this.state.error) {
        return (
          <div className="p-6 m-6 rounded-xl bg-rose-50 border border-rose-300 text-rose-800">
            <h2 className="font-bold text-lg mb-2">React Render Error</h2>
            <pre className="text-xs whitespace-pre-wrap">{String(this.state.error.stack || this.state.error)}</pre>
          </div>
        );
      }
      return this.props.children;
    }
  }

  function RootRouter() {
    const path = window.location.pathname || '/';
    const params = new URLSearchParams(window.location.search || '');
    const viewParam = params.get('view');

    const reviewMatch = path.match(/^\/review\/(\d+)/);
    if (reviewMatch && ReviewPage) {
      return <ReviewPage emailId={Number(reviewMatch[1])} />;
    }
    if (viewParam === 'review' && params.get('emailId') && ReviewPage) {
      return <ReviewPage emailId={Number(params.get('emailId'))} />;
    }
    if ((path === '/evaluation' || viewParam === 'evaluation') && EvaluationPage) {
      return <EvaluationPage />;
    }
    return <App />;
  }

  const root = ReactDOM.createRoot(document.getElementById('root'));
  root.render(
    <ErrorBoundary>
      <RootRouter />
    </ErrorBoundary>
  );
})();
