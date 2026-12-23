window.AppComponents = window.AppComponents || {};

(function () {
  const { useState, useEffect } = React;
  const { Icon, apiFetch } = window.AppComponents;

  function SettingsPage({ settings, onSettingsUpdated, onToast, onDataChanged }) {
    const [form, setForm] = useState(settings || {});
    const [saving, setSaving] = useState(false);
    const [resetting, setResetting] = useState(false);

    useEffect(() => {
      if (settings) setForm(settings);
    }, [settings]);

    const handleSave = async (e) => {
      e.preventDefault();
      setSaving(true);
      try {
        const updated = await apiFetch('/api/settings', {
          method: 'PATCH',
          body: JSON.stringify({
            user_name: form.user_name,
            user_email: form.user_email,
            user_role: form.user_role,
            dark_mode: !!form.dark_mode,
            ai_sensitivity: form.ai_sensitivity,
            auto_extract_tasks: !!form.auto_extract_tasks,
            deadline_reminders: !!form.deadline_reminders,
            critical_alerts: !!form.critical_alerts,
          }),
        });
        onSettingsUpdated(updated);
        onToast('Settings saved successfully!', 'success');
      } catch (err) {
        onToast(err.message, 'error');
      } finally {
        setSaving(false);
      }
    };

    const handleResetDemo = async () => {
      setResetting(true);
      try {
        await apiFetch('/api/demo/reset', { method: 'POST' });
        onToast('Demo dataset reset to fresh 325 realistic emails!', 'success');
        onDataChanged();
      } catch (err) {
        onToast(err.message, 'error');
      } finally {
        setResetting(false);
      }
    };

    return (
      <div className="max-w-4xl space-y-6 fade-in">
        <form onSubmit={handleSave} className="space-y-6">
          {/* User Profile Section */}
          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-6 shadow-sm space-y-4">
            <div className="flex items-center gap-3 pb-3 border-b border-slate-100 dark:border-slate-800">
              <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-navy-600 to-brand-600 text-white flex items-center justify-center font-bold text-lg">
                {(form.user_name || 'A')[0]}
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">User Profile</h3>
                <p className="text-xs text-slate-500">Used for personalized AI reply drafts and workflow notifications</p>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">Full Name</label>
                <input
                  type="text"
                  value={form.user_name || ''}
                  onChange={(e) => setForm({ ...form, user_name: e.target.value })}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">Email Address</label>
                <input
                  type="email"
                  value={form.user_email || ''}
                  onChange={(e) => setForm({ ...form, user_email: e.target.value })}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm"
                />
              </div>
              <div className="md:col-span-2">
                <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">Role / Department</label>
                <input
                  type="text"
                  value={form.user_role || ''}
                  onChange={(e) => setForm({ ...form, user_role: e.target.value })}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm"
                />
              </div>
            </div>
          </div>

          {/* Appearance & AI Preferences */}
          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-6 shadow-sm space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white pb-2 border-b border-slate-100 dark:border-slate-800">
              AI Intelligence & Appearance
            </h3>

            <div className="flex items-center justify-between py-2">
              <div>
                <p className="text-sm font-semibold text-slate-800 dark:text-slate-200">Dark Mode</p>
                <p className="text-xs text-slate-500">Switch between clean light theme and dark theme</p>
              </div>
              <button
                type="button"
                onClick={() => setForm({ ...form, dark_mode: !form.dark_mode })}
                className={`w-12 h-6 rounded-full transition p-0.5 ${form.dark_mode ? 'bg-brand-600' : 'bg-slate-300 dark:bg-slate-700'}`}
              >
                <div className={`w-5 h-5 rounded-full bg-white shadow transform transition ${form.dark_mode ? 'translate-x-6' : 'translate-x-0'}`} />
              </button>
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-2">
              <div>
                <p className="text-sm font-semibold text-slate-800 dark:text-slate-200">Priority Prediction Sensitivity</p>
                <p className="text-xs text-slate-500">Controls how aggressively emails are flagged as Critical or High</p>
              </div>
              <select
                value={form.ai_sensitivity || 'Balanced'}
                onChange={(e) => setForm({ ...form, ai_sensitivity: e.target.value })}
                className="px-3.5 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm font-semibold"
              >
                <option value="Strict">Strict (More Critical Alerts)</option>
                <option value="Balanced">Balanced (Recommended)</option>
                <option value="Relaxed">Relaxed (Fewer Alerts)</option>
              </select>
            </div>

            {[
              { key: 'auto_extract_tasks', title: 'Auto-Extract Action Items to To-Do', desc: 'Automatically create workflow tasks from high-priority emails' },
              { key: 'deadline_reminders', title: 'Deadline Reminder Suggestions', desc: 'Generate smart reminder schedules for extracted dates' },
              { key: 'critical_alerts', title: 'Critical Email Notifications', desc: 'Show instant alerts in the Notification Centre for Critical emails' },
            ].map((item) => (
              <div key={item.key} className="flex items-center justify-between py-2">
                <div>
                  <p className="text-sm font-semibold text-slate-800 dark:text-slate-200">{item.title}</p>
                  <p className="text-xs text-slate-500">{item.desc}</p>
                </div>
                <button
                  type="button"
                  onClick={() => setForm({ ...form, [item.key]: !form[item.key] })}
                  className={`w-12 h-6 rounded-full transition p-0.5 ${form[item.key] ? 'bg-brand-600' : 'bg-slate-300 dark:bg-slate-700'}`}
                >
                  <div className={`w-5 h-5 rounded-full bg-white shadow transform transition ${form[item.key] ? 'translate-x-6' : 'translate-x-0'}`} />
                </button>
              </div>
            ))}

            <div className="pt-2 flex justify-end">
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold shadow-sm transition disabled:opacity-60"
              >
                <Icon name="Save" className="w-4 h-4" />
                {saving ? 'Saving...' : 'Save Preferences'}
              </button>
            </div>
          </div>
        </form>

        {/* Demo Mode Controls */}
        <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-6 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white">Hackathon Demo Mode</h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Offline-ready SQLite + Scikit-learn demo mode with 325 realistic sample emails. Reset anytime before judging.
            </p>
          </div>
          <button
            type="button"
            onClick={handleResetDemo}
            disabled={resetting}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-rose-300 dark:border-rose-800 text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/40 text-sm font-semibold transition shrink-0"
          >
            <Icon name="RefreshCw" className={`w-4 h-4 ${resetting ? 'animate-spin' : ''}`} />
            {resetting ? 'Resetting...' : 'Reset Demo Dataset'}
          </button>
        </div>
      </div>
    );
  }

  window.AppComponents.SettingsPage = SettingsPage;
})();
