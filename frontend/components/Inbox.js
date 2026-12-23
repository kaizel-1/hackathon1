window.AppComponents = window.AppComponents || {};

(function () {
  const { useState, useEffect, useCallback } = React;
  const { Icon, PriorityBadge, CategoryBadge, apiFetch } = window.AppComponents;

  const CATEGORIES = ['All', 'Work', 'Education', 'Finance', 'Meetings', 'Complaints', 'Promotions', 'Personal'];
  const PRIORITIES = ['All', 'Critical', 'High', 'Normal', 'Low'];

  function Inbox({ initialFilter, selectedEmailId, onSelectEmailId, onToast, onDataChanged }) {
    const [emails, setEmails] = useState([]);
    const [total, setTotal] = useState(0);
    const [loading, setLoading] = useState(true);

    const [search, setSearch] = useState('');
    const [priority, setPriority] = useState(initialFilter?.priority || 'All');
    const [category, setCategory] = useState(initialFilter?.category || 'All');
    const [sort, setSort] = useState('newest');
    const [starredOnly, setStarredOnly] = useState(false);
    const [unreadOnly, setUnreadOnly] = useState(false);

    const [detail, setDetail] = useState(null);
    const [detailLoading, setDetailLoading] = useState(false);
    const [replyDraft, setReplyDraft] = useState('');
    const [actionMessage, setActionMessage] = useState('');

    useEffect(() => {
      if (initialFilter) {
        setPriority(initialFilter.priority || 'All');
        setCategory(initialFilter.category || 'All');
      }
    }, [initialFilter]);

    const fetchEmails = useCallback(async () => {
      setLoading(true);
      try {
        const params = new URLSearchParams();
        if (search.trim()) params.set('search', search.trim());
        if (priority !== 'All') params.set('priority', priority);
        if (category !== 'All') params.set('category', category);
        params.set('sort', sort);
        if (starredOnly) params.set('starred', 'true');
        if (unreadOnly) params.set('unread_only', 'true');
        params.set('limit', '500');

        const res = await apiFetch(`/api/emails?${params.toString()}`);
        setEmails(res.emails || []);
        setTotal(res.total || 0);
      } catch (err) {
        onToast(err.message, 'error');
      } finally {
        setLoading(false);
      }
    }, [search, priority, category, sort, starredOnly, unreadOnly]);

    useEffect(() => {
      const timer = setTimeout(fetchEmails, 180);
      return () => clearTimeout(timer);
    }, [fetchEmails]);

    const loadDetail = useCallback(async (id) => {
      if (!id) {
        setDetail(null);
        return;
      }
      setDetailLoading(true);
      try {
        const d = await apiFetch(`/api/emails/${id}`);
        setDetail(d);
        setReplyDraft(d.suggested_reply || '');
        if (!d.is_read) {
          await apiFetch(`/api/emails/${id}`, {
            method: 'PATCH',
            body: JSON.stringify({ is_read: true }),
          });
          setEmails((prev) => prev.map((e) => (e.id === id ? { ...e, is_read: true } : e)));
          setDetail((prev) => (prev ? { ...prev, is_read: true } : prev));
          onDataChanged();
        }
      } catch (err) {
        onToast(err.message, 'error');
      } finally {
        setDetailLoading(false);
      }
    }, []);

    useEffect(() => {
      if (selectedEmailId) {
        loadDetail(selectedEmailId);
      }
    }, [selectedEmailId, loadDetail]);

    const toggleFlag = async (emailObj, field, e) => {
      if (e) e.stopPropagation();
      try {
        const updated = await apiFetch(`/api/emails/${emailObj.id}`, {
          method: 'PATCH',
          body: JSON.stringify({ [field]: !emailObj[field] }),
        });
        setEmails((prev) => prev.map((item) => (item.id === emailObj.id ? updated : item)));
        if (detail?.id === emailObj.id) {
          setDetail((prev) => ({ ...prev, ...updated }));
        }
        onDataChanged();
      } catch (err) {
        onToast(err.message, 'error');
      }
    };

    const handlePriorityOverride = async (newPriority) => {
      if (!detail || detail.priority === newPriority) return;
      try {
        const updated = await apiFetch(`/api/emails/${detail.id}/priority`, {
          method: 'PATCH',
          body: JSON.stringify({ priority: newPriority }),
        });
        setDetail((prev) => ({ ...prev, ...updated }));
        setEmails((prev) => prev.map((item) => (item.id === detail.id ? updated : item)));
        onToast(`Priority updated to ${newPriority} (logged to Activity History)`, 'success');
        onDataChanged();
      } catch (err) {
        onToast(err.message, 'error');
      }
    };

    const handleApproveSuggestedAction = async (actionId, decision) => {
      try {
        await apiFetch(`/api/actions/${actionId}/decide`, {
          method: 'POST',
          body: JSON.stringify({ decision, edited_content: replyDraft }),
        });
        onToast(`Suggested action ${decision.toLowerCase()}!`, 'success');
        loadDetail(detail.id);
        onDataChanged();
      } catch (err) {
        onToast(err.message, 'error');
      }
    };

    const handleAddReplyTask = async () => {
      if (!detail) return;
      try {
        await apiFetch('/api/tasks', {
          method: 'POST',
          body: JSON.stringify({
            email_id: detail.id,
            title: `Reply to ${detail.sender_name}: ${detail.subject.slice(0, 55)}`,
            deadline: detail.deadlines?.[0] || 'Tomorrow',
            priority: detail.priority,
          }),
        });
        setActionMessage('Added to Workflow To-Do List!');
        setTimeout(() => setActionMessage(''), 2500);
        onToast('Task added to Workflow To-Do List', 'success');
        onDataChanged();
      } catch (err) {
        onToast(err.message, 'error');
      }
    };

    return (
      <div className="space-y-4 fade-in">
        {/* Search & Filter Toolbar */}
        <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-4 shadow-sm space-y-3">
          <div className="flex flex-col md:flex-row gap-3">
            <div className="relative flex-1">
              <Icon name="Search" className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search by sender, subject, or email content..."
                className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="px-3 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                {PRIORITIES.map((p) => (
                  <option key={p} value={p}>{p === 'All' ? 'All Priorities' : p}</option>
                ))}
              </select>

              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="px-3 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>{c === 'All' ? 'All Categories' : c}</option>
                ))}
              </select>

              <select
                value={sort}
                onChange={(e) => setSort(e.target.value)}
                className="px-3 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                <option value="newest">Sort: Newest First</option>
                <option value="oldest">Sort: Oldest First</option>
                <option value="priority">Sort: Priority Level</option>
                <option value="urgency_desc">Sort: Urgency Score</option>
              </select>

              <button
                onClick={() => setStarredOnly(!starredOnly)}
                className={`inline-flex items-center gap-1.5 px-3 py-2.5 rounded-xl text-sm font-medium border transition ${
                  starredOnly
                    ? 'bg-amber-50 border-amber-300 text-amber-700 dark:bg-amber-950/60 dark:border-amber-700 dark:text-amber-300'
                    : 'bg-slate-50 border-slate-200 text-slate-600 dark:bg-slate-800 dark:border-slate-700 dark:text-slate-300'
                }`}
              >
                <Icon name="Star" className="w-4 h-4" />
                Starred
              </button>

              <button
                onClick={() => setUnreadOnly(!unreadOnly)}
                className={`inline-flex items-center gap-1.5 px-3 py-2.5 rounded-xl text-sm font-medium border transition ${
                  unreadOnly
                    ? 'bg-brand-50 border-brand-500 text-brand-700 dark:bg-purple-950/60 dark:border-purple-700 dark:text-purple-300'
                    : 'bg-slate-50 border-slate-200 text-slate-600 dark:bg-slate-800 dark:border-slate-700 dark:text-slate-300'
                }`}
              >
                <Icon name="MailOpen" className="w-4 h-4" />
                Unread
              </button>
            </div>
          </div>

          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
            <span>Showing {emails.length} of {total} matching emails</span>
            {(priority !== 'All' || category !== 'All' || search || starredOnly || unreadOnly) && (
              <button
                onClick={() => {
                  setSearch('');
                  setPriority('All');
                  setCategory('All');
                  setStarredOnly(false);
                  setUnreadOnly(false);
                }}
                className="text-brand-600 hover:underline font-medium"
              >
                Clear filters
              </button>
            )}
          </div>
        </div>

        {/* Split Inbox Layout */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Email List */}
          <div className={`${detail ? 'hidden lg:block lg:col-span-5' : 'lg:col-span-5'} rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 shadow-sm overflow-hidden flex flex-col max-h-[72vh]`}>
            <div className="overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800">
              {loading ? (
                <div className="p-8 text-center text-slate-500 flex items-center justify-center gap-2">
                  <Icon name="Loader2" className="w-5 h-5 animate-spin text-brand-600" />
                  Loading emails...
                </div>
              ) : emails.length === 0 ? (
                <div className="p-10 text-center text-slate-500">
                  <Icon name="Inbox" className="w-10 h-10 mx-auto mb-2 text-slate-300" />
                  <p className="font-medium">No emails match your filters</p>
                </div>
              ) : (
                emails.map((em) => {
                  const isSelected = detail?.id === em.id;
                  return (
                    <div
                      key={em.id}
                      onClick={() => onSelectEmailId(em.id)}
                      className={`p-4 cursor-pointer transition border-l-4 ${
                        isSelected
                          ? 'bg-indigo-50/70 dark:bg-slate-800/90 border-l-brand-600'
                          : !em.is_read
                          ? 'bg-white dark:bg-slate-900 border-l-navy-600 hover:bg-slate-50 dark:hover:bg-slate-800/40'
                          : 'bg-slate-50/40 dark:bg-slate-900/60 border-l-transparent hover:bg-slate-50 dark:hover:bg-slate-800/40'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <div className="flex items-center gap-2 min-w-0">
                          {!em.is_read && <span className="w-2 h-2 rounded-full bg-brand-600 shrink-0" />}
                          <span className={`text-sm truncate ${!em.is_read ? 'font-bold text-slate-900 dark:text-white' : 'font-medium text-slate-700 dark:text-slate-300'}`}>
                            {em.sender_name}
                          </span>
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <button
                            onClick={(e) => toggleFlag(em, 'is_starred', e)}
                            className={`p-1 rounded hover:bg-slate-200/60 dark:hover:bg-slate-700 ${em.is_starred ? 'text-amber-500' : 'text-slate-300 dark:text-slate-600'}`}
                            title="Star email"
                          >
                            <Icon name="Star" className="w-4 h-4" />
                          </button>
                          <span className="text-[11px] text-slate-400 font-mono">{em.received_at.slice(5, 16)}</span>
                        </div>
                      </div>

                      <p className={`text-sm truncate ${!em.is_read ? 'font-semibold text-slate-900 dark:text-white' : 'text-slate-700 dark:text-slate-300'}`}>
                        {em.subject}
                      </p>

                      <div className="mt-2 flex flex-wrap items-center gap-1.5">
                        <PriorityBadge priority={em.priority} overridden={em.priority_overridden} />
                        <CategoryBadge category={em.category} />
                        <span className="ml-auto text-[11px] font-mono text-slate-400">Urgency {em.urgency_score}</span>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>

          {/* Email Detail & AI Intelligence Panel */}
          <div className={`${detail ? 'lg:col-span-7' : 'hidden lg:flex lg:col-span-7'} rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 shadow-sm overflow-y-auto max-h-[72vh]`}>
            {detailLoading ? (
              <div className="w-full p-12 flex items-center justify-center text-slate-500 gap-2">
                <Icon name="Loader2" className="w-5 h-5 animate-spin text-brand-600" />
                Loading email intelligence...
              </div>
            ) : !detail ? (
              <div className="w-full p-12 flex flex-col items-center justify-center text-center text-slate-400">
                <Icon name="MailSearch" className="w-12 h-12 mb-3 text-slate-300 dark:text-slate-700" />
                <p className="font-semibold text-slate-600 dark:text-slate-300">Select an email to inspect</p>
                <p className="text-xs mt-1 max-w-sm">View full message content, AI priority explanation, extracted deadlines, action items, and suggested replies.</p>
              </div>
            ) : (
              <div className="p-5 md:p-6 space-y-5 w-full">
                {/* Mobile back + actions bar */}
                <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-slate-100 dark:border-slate-800">
                  <button
                    onClick={() => {
                      setDetail(null);
                      onSelectEmailId(null);
                    }}
                    className="lg:hidden inline-flex items-center gap-1 text-sm font-medium text-brand-600"
                  >
                    <Icon name="ArrowLeft" className="w-4 h-4" /> Back to list
                  </button>

                  <div className="flex flex-wrap items-center gap-2">
                    <PriorityBadge priority={detail.priority} overridden={detail.priority_overridden} />
                    <CategoryBadge category={detail.category} />
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-mono bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                      Urgency: {detail.urgency_score}/100
                    </span>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => toggleFlag(detail, 'is_read')}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 transition"
                    >
                      <Icon name={detail.is_read ? 'Mail' : 'MailOpen'} className="w-3.5 h-3.5" />
                      Mark {detail.is_read ? 'Unread' : 'Read'}
                    </button>
                    <button
                      onClick={() => toggleFlag(detail, 'is_starred')}
                      className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                        detail.is_starred
                          ? 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                          : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                      }`}
                    >
                      <Icon name="Star" className="w-3.5 h-3.5" />
                      {detail.is_starred ? 'Starred' : 'Star'}
                    </button>
                  </div>
                </div>

                {/* Subject & Sender */}
                <div>
                  <h2 className="text-lg font-bold text-slate-900 dark:text-white">{detail.subject}</h2>
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
                    <div>
                      <span className="font-semibold text-slate-800 dark:text-slate-200">{detail.sender_name}</span>{' '}
                      <span>&lt;{detail.sender_email}&gt;</span>
                    </div>
                    <span className="font-mono">{detail.received_at}</span>
                  </div>
                </div>

                {/* Email Body */}
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200/70 dark:border-slate-800 text-sm text-slate-800 dark:text-slate-200 whitespace-pre-line leading-relaxed">
                  {detail.body}
                </div>

                {/* AI Intelligence Box */}
                <div className="rounded-xl bg-gradient-to-br from-navy-50 to-brand-50 dark:from-slate-800/80 dark:to-purple-950/30 border border-indigo-200/70 dark:border-purple-900/50 p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Icon name="Sparkles" className="w-4 h-4 text-brand-600 dark:text-purple-400" />
                      <h4 className="text-sm font-bold text-navy-700 dark:text-white">AI Priority & Intelligence Breakdown</h4>
                    </div>
                    <div className="flex items-center gap-2">
                      <label className="text-xs font-medium text-slate-600 dark:text-slate-300">Override Priority:</label>
                      <select
                        value={detail.priority}
                        onChange={(e) => handlePriorityOverride(e.target.value)}
                        className="px-2.5 py-1 rounded-lg bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-brand-500"
                      >
                        <option value="Critical">Critical</option>
                        <option value="High">High</option>
                        <option value="Normal">Normal</option>
                        <option value="Low">Low</option>
                      </select>
                    </div>
                  </div>

                  <p className="text-xs text-slate-700 dark:text-slate-300 leading-relaxed">{detail.explanation}</p>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                    <div className="bg-white/80 dark:bg-slate-900/70 rounded-lg p-3 border border-slate-200/60 dark:border-slate-800">
                      <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1.5">Extracted Deadlines</p>
                      {detail.deadlines?.length ? (
                        <div className="flex flex-wrap gap-1.5">
                          {detail.deadlines.map((dl, idx) => (
                            <span key={idx} className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300 text-xs font-medium">
                              <Icon name="Clock" className="w-3 h-3" /> {dl}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <p className="text-xs text-slate-400">No explicit deadlines detected</p>
                      )}
                    </div>

                    <div className="bg-white/80 dark:bg-slate-900/70 rounded-lg p-3 border border-slate-200/60 dark:border-slate-800">
                      <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1.5">Important Keywords</p>
                      <div className="flex flex-wrap gap-1.5">
                        {(detail.keywords || []).map((kw, idx) => (
                          <span key={idx} className="px-2 py-0.5 rounded bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 text-xs font-mono">
                            #{kw}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>

                  {detail.action_items?.length > 0 && (
                    <div className="bg-white/80 dark:bg-slate-900/70 rounded-lg p-3 border border-slate-200/60 dark:border-slate-800">
                      <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1.5">Detected Action Items</p>
                      <ul className="space-y-1">
                        {detail.action_items.map((item, idx) => (
                          <li key={idx} className="flex items-start gap-2 text-xs text-slate-700 dark:text-slate-200">
                            <Icon name="CheckCircle2" className="w-3.5 h-3.5 text-brand-600 shrink-0 mt-0.5" />
                            <span>{item}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <p className="text-xs font-medium text-navy-700 dark:text-purple-300">
                      <span className="font-bold">Recommended Action:</span> {detail.recommended_action}
                    </p>
                    <button
                      onClick={handleAddReplyTask}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-navy-600 hover:bg-navy-700 text-white text-xs font-semibold transition"
                    >
                      <Icon name="Plus" className="w-3.5 h-3.5" />
                      Add to To-Do
                    </button>
                  </div>
                  {actionMessage && <p className="text-xs text-emerald-600 font-semibold">{actionMessage}</p>}
                </div>

                {/* Suggested Reply & Human-in-the-loop Approval */}
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Icon name="MessageSquare" className="w-4 h-4 text-navy-600 dark:text-indigo-400" />
                      <h4 className="text-sm font-bold text-slate-900 dark:text-white">AI Suggested Reply (Requires Approval)</h4>
                    </div>
                    <span className="text-[11px] text-slate-400">Never sent automatically</span>
                  </div>
                  <textarea
                    rows={4}
                    value={replyDraft}
                    onChange={(e) => setReplyDraft(e.target.value)}
                    className="w-full p-3 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-brand-500"
                  />
                  {detail.suggested_actions?.length > 0 ? (
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs text-slate-500">
                        Status: <strong className="text-slate-800 dark:text-slate-200">{detail.suggested_actions[0].status}</strong>
                      </span>
                      {detail.suggested_actions[0].status === 'Pending' && (
                        <div className="flex items-center gap-2">
                          <button
                            onClick={() => handleApproveSuggestedAction(detail.suggested_actions[0].id, 'Rejected')}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                          >
                            <Icon name="X" className="w-3.5 h-3.5" /> Reject
                          </button>
                          <button
                            onClick={() => handleApproveSuggestedAction(detail.suggested_actions[0].id, 'Approved')}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-xs font-semibold"
                          >
                            <Icon name="Check" className="w-3.5 h-3.5" /> Approve Reply
                          </button>
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="flex justify-end">
                      <button
                        onClick={() => onToast('Reply draft copied to clipboard!', 'success') || navigator.clipboard?.writeText(replyDraft)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-navy-600 hover:bg-navy-700 text-white text-xs font-semibold"
                      >
                        <Icon name="Copy" className="w-3.5 h-3.5" /> Copy Draft Reply
                      </button>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  window.AppComponents.Inbox = Inbox;
})();
