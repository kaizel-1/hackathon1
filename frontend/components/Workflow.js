window.AppComponents = window.AppComponents || {};

(function () {
  const { useState, useEffect, useCallback } = React;
  const { Icon, PriorityBadge, CategoryBadge, apiFetch } = window.AppComponents;

  function Workflow({ onOpenEmail, onToast, onDataChanged }) {
    const [tasks, setTasks] = useState([]);
    const [actions, setActions] = useState([]);
    const [loading, setLoading] = useState(true);
    const [taskFilter, setTaskFilter] = useState('All');

    // New Task Form
    const [newTitle, setNewTitle] = useState('');
    const [newDeadline, setNewDeadline] = useState('');
    const [newPriority, setNewPriority] = useState('High');

    // Action draft edits
    const [editedDrafts, setEditedDrafts] = useState({});

    const loadWorkflow = useCallback(async () => {
      setLoading(true);
      try {
        const [tRes, aRes] = await Promise.all([
          apiFetch('/api/tasks'),
          apiFetch('/api/actions'),
        ]);
        setTasks(tRes.tasks || []);
        setActions(aRes.actions || []);
        const drafts = {};
        (aRes.actions || []).forEach((a) => {
          drafts[a.id] = a.draft_content || '';
        });
        setEditedDrafts(drafts);
      } catch (err) {
        onToast(err.message, 'error');
      } finally {
        setLoading(false);
      }
    }, []);

    useEffect(() => {
      loadWorkflow();
    }, [loadWorkflow]);

    const handleCreateTask = async (e) => {
      e.preventDefault();
      if (!newTitle.trim()) return;
      try {
        await apiFetch('/api/tasks', {
          method: 'POST',
          body: JSON.stringify({
            title: newTitle.trim(),
            deadline: newDeadline.trim() || 'This Week',
            priority: newPriority,
          }),
        });
        setNewTitle('');
        setNewDeadline('');
        onToast('Task created and added to workflow', 'success');
        await loadWorkflow();
        onDataChanged();
      } catch (err) {
        onToast(err.message, 'error');
      }
    };

    const handleToggleTask = async (task) => {
      const nextStatus = task.status === 'Pending' ? 'Completed' : 'Pending';
      try {
        await apiFetch(`/api/tasks/${task.id}`, {
          method: 'PATCH',
          body: JSON.stringify({ status: nextStatus }),
        });
        onToast(`Task marked as ${nextStatus}`, 'success');
        await loadWorkflow();
        onDataChanged();
      } catch (err) {
        onToast(err.message, 'error');
      }
    };

    const handleDeleteTask = async (taskId) => {
      try {
        await apiFetch(`/api/tasks/${taskId}`, { method: 'DELETE' });
        onToast('Task removed', 'info');
        await loadWorkflow();
        onDataChanged();
      } catch (err) {
        onToast(err.message, 'error');
      }
    };

    const handleDecideAction = async (actionId, decision) => {
      try {
        await apiFetch(`/api/actions/${actionId}/decide`, {
          method: 'POST',
          body: JSON.stringify({
            decision,
            edited_content: editedDrafts[actionId],
          }),
        });
        onToast(`Action ${decision.toLowerCase()} successfully`, decision === 'Approved' ? 'success' : 'info');
        await loadWorkflow();
        onDataChanged();
      } catch (err) {
        onToast(err.message, 'error');
      }
    };

    const filteredTasks = tasks.filter((t) => taskFilter === 'All' || t.status === taskFilter);
    const pendingTasksCount = tasks.filter((t) => t.status === 'Pending').length;
    const completedTasksCount = tasks.filter((t) => t.status === 'Completed').length;
    const pendingActions = actions.filter((a) => a.status === 'Pending');
    const resolvedActions = actions.filter((a) => a.status !== 'Pending');

    return (
      <div className="space-y-6 fade-in">
        {/* Human-in-the-loop Safety Banner */}
        <div className="rounded-2xl bg-indigo-50 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-900 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start sm:items-center gap-3">
            <div className="p-2 rounded-xl bg-navy-600 text-white shrink-0">
              <Icon name="ShieldCheck" className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-navy-700 dark:text-indigo-200">Human-in-the-Loop Workflow Orchestration</h3>
              <p className="text-xs text-slate-600 dark:text-slate-300">
                AI detects tasks, deadlines, and draft replies automatically—nothing is sent or executed externally without your explicit approval.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3 text-xs font-semibold shrink-0">
            <span className="px-3 py-1 rounded-full bg-white dark:bg-slate-900 border border-indigo-200 dark:border-indigo-800 text-navy-700 dark:text-indigo-300">
              {pendingTasksCount} Pending Tasks
            </span>
            <span className="px-3 py-1 rounded-full bg-purple-600 text-white">
              {pendingActions.length} Awaiting Approval
            </span>
          </div>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
          {/* Left: To-Do List & Task Completion Tracking */}
          <div className="xl:col-span-6 space-y-4">
            <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">Smart To-Do & Deadlines</h3>
                  <p className="text-xs text-slate-500">{completedTasksCount} of {tasks.length} tasks completed</p>
                </div>
                <div className="flex rounded-xl bg-slate-100 dark:bg-slate-800 p-1 text-xs font-medium">
                  {['All', 'Pending', 'Completed'].map((tab) => (
                    <button
                      key={tab}
                      onClick={() => setTaskFilter(tab)}
                      className={`px-3 py-1 rounded-lg transition ${
                        taskFilter === tab
                          ? 'bg-white dark:bg-slate-700 text-navy-700 dark:text-white shadow-sm'
                          : 'text-slate-600 dark:text-slate-400'
                      }`}
                    >
                      {tab}
                    </button>
                  ))}
                </div>
              </div>

              {/* Add Task Form */}
              <form onSubmit={handleCreateTask} className="grid grid-cols-1 sm:grid-cols-12 gap-2">
                <input
                  type="text"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="Add a custom task..."
                  className="sm:col-span-6 px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
                <input
                  type="text"
                  value={newDeadline}
                  onChange={(e) => setNewDeadline(e.target.value)}
                  placeholder="Deadline (e.g. Tomorrow 5 PM)"
                  className="sm:col-span-3 px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
                <select
                  value={newPriority}
                  onChange={(e) => setNewPriority(e.target.value)}
                  className="sm:col-span-2 px-2 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs font-semibold"
                >
                  <option value="Critical">Critical</option>
                  <option value="High">High</option>
                  <option value="Normal">Normal</option>
                  <option value="Low">Low</option>
                </select>
                <button
                  type="submit"
                  className="sm:col-span-1 inline-flex items-center justify-center px-3 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 text-white transition"
                  title="Add task"
                >
                  <Icon name="Plus" className="w-4 h-4" />
                </button>
              </form>

              {/* Task Items */}
              <div className="space-y-2.5 max-h-[54vh] overflow-y-auto pr-1">
                {loading ? (
                  <div className="py-8 text-center text-slate-400">Loading tasks...</div>
                ) : filteredTasks.length === 0 ? (
                  <div className="py-8 text-center text-slate-400 text-sm">No tasks in this view.</div>
                ) : (
                  filteredTasks.map((t) => (
                    <div
                      key={t.id}
                      className={`p-3.5 rounded-xl border transition flex items-start justify-between gap-3 ${
                        t.status === 'Completed'
                          ? 'bg-slate-50/70 dark:bg-slate-800/30 border-slate-200/60 dark:border-slate-800 opacity-75'
                          : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 hover:border-brand-500/40'
                      }`}
                    >
                      <div className="flex items-start gap-3 min-w-0">
                        <button
                          onClick={() => handleToggleTask(t)}
                          className={`mt-0.5 w-5 h-5 rounded-md border flex items-center justify-center shrink-0 transition ${
                            t.status === 'Completed'
                              ? 'bg-emerald-500 border-emerald-500 text-white'
                              : 'border-slate-300 dark:border-slate-600 hover:border-brand-600'
                          }`}
                        >
                          {t.status === 'Completed' && <Icon name="Check" className="w-3.5 h-3.5" />}
                        </button>
                        <div className="min-w-0">
                          <p className={`text-sm font-medium ${t.status === 'Completed' ? 'line-through text-slate-400' : 'text-slate-900 dark:text-white'}`}>
                            {t.title}
                          </p>
                          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs">
                            <PriorityBadge priority={t.priority} />
                            {t.deadline && (
                              <span className="inline-flex items-center gap-1 text-slate-500 dark:text-slate-400">
                                <Icon name="Clock" className="w-3 h-3" /> {t.deadline}
                              </span>
                            )}
                            {t.email_id && (
                              <button
                                onClick={() => onOpenEmail(t.email_id)}
                                className="text-brand-600 hover:underline font-medium"
                              >
                                View Source Email
                              </button>
                            )}
                          </div>
                          {t.reminder_suggested && (
                            <p className="mt-1 text-[11px] text-slate-400 flex items-center gap-1">
                              <Icon name="Bell" className="w-3 h-3" /> {t.reminder_suggested}
                            </p>
                          )}
                        </div>
                      </div>
                      <button
                        onClick={() => handleDeleteTask(t.id)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition shrink-0"
                        title="Delete task"
                      >
                        <Icon name="Trash2" className="w-4 h-4" />
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          {/* Right: Suggested Actions Queue (Approve / Reject) */}
          <div className="xl:col-span-6 space-y-4">
            <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">Suggested Actions & Draft Replies</h3>
                  <p className="text-xs text-slate-500">Approve or reject AI-recommended next steps</p>
                </div>
                <Icon name="Sparkles" className="w-5 h-5 text-brand-600" />
              </div>

              <div className="space-y-4 max-h-[60vh] overflow-y-auto pr-1">
                {pendingActions.length === 0 ? (
                  <div className="py-8 text-center text-slate-400 text-sm">
                    <Icon name="CheckCircle2" className="w-10 h-10 mx-auto mb-2 text-emerald-400" />
                    All suggested actions have been reviewed!
                  </div>
                ) : (
                  pendingActions.map((act) => (
                    <div key={act.id} className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 space-y-3">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="flex flex-wrap items-center gap-2 mb-1">
                            <span className="px-2 py-0.5 rounded bg-navy-600 text-white text-[11px] font-semibold">{act.action_type}</span>
                            <PriorityBadge priority={act.email_priority} />
                            <CategoryBadge category={act.email_category} />
                          </div>
                          <h4 className="text-sm font-bold text-slate-900 dark:text-white">{act.title}</h4>
                          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                            To: {act.sender_name} ({act.sender_email})
                          </p>
                        </div>
                        <button
                          onClick={() => onOpenEmail(act.email_id)}
                          className="text-xs font-semibold text-brand-600 hover:underline shrink-0"
                        >
                          Open Email
                        </button>
                      </div>

                      <p className="text-xs text-slate-700 dark:text-slate-300 bg-white dark:bg-slate-900 p-2.5 rounded-lg border border-slate-200/70 dark:border-slate-800">
                        <strong className="text-navy-700 dark:text-purple-300">Why:</strong> {act.description}
                      </p>

                      <div>
                        <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1">
                          Editable Draft Reply
                        </label>
                        <textarea
                          rows={3}
                          value={editedDrafts[act.id] ?? ''}
                          onChange={(e) => setEditedDrafts({ ...editedDrafts, [act.id]: e.target.value })}
                          className="w-full p-2.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-xs text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-brand-500"
                        />
                      </div>

                      <div className="flex items-center justify-end gap-2">
                        <button
                          onClick={() => handleDecideAction(act.id, 'Rejected')}
                          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-600 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                        >
                          <Icon name="X" className="w-3.5 h-3.5 text-rose-500" />
                          Reject
                        </button>
                        <button
                          onClick={() => handleDecideAction(act.id, 'Approved')}
                          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-xs font-semibold shadow-sm transition"
                        >
                          <Icon name="Check" className="w-3.5 h-3.5" />
                          Approve & Execute
                        </button>
                      </div>
                    </div>
                  ))
                )}

                {resolvedActions.length > 0 && (
                  <div className="pt-2 border-t border-slate-200 dark:border-slate-800">
                    <p className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Recently Reviewed ({resolvedActions.length})</p>
                    <div className="space-y-2">
                      {resolvedActions.slice(0, 5).map((act) => (
                        <div key={act.id} className="flex items-center justify-between text-xs p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/40">
                          <span className="truncate text-slate-700 dark:text-slate-300 font-medium">{act.title}</span>
                          <span className={`px-2 py-0.5 rounded-full font-semibold ${
                            act.status === 'Approved'
                              ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300'
                              : 'bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300'
                          }`}>
                            {act.status}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  window.AppComponents.Workflow = Workflow;
})();
