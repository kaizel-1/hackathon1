window.AppComponents = window.AppComponents || {};

(function () {
  const { useState } = React;
  const { Icon, PriorityBadge, CategoryBadge, apiFetch } = window.AppComponents;

  const DEMO_PRESETS = [
    {
      label: 'Urgent Client Escalation',
      sender_name: 'Elena Rostova (Enterprise Client)',
      sender_email: 'elena@fintechglobal.com',
      subject: 'ESCALATED: Checkout API 500 Errors Before Board Demo Today',
      body: 'Hi team,\n\nOur production export crashed twice today right before our board presentation at 4:00 PM. Please investigate immediately and confirm a hotfix within 2 hours, or we will have to escalate for a refund.\n\nRegards,\nElena',
    },
    {
      label: 'Assignment Deadline',
      sender_name: 'Prof. Arvind Nair',
      sender_email: 'arvind.nair@campus.edu',
      subject: 'Reminder: CS402 Machine Learning Project Due Tonight 11:59 PM',
      body: 'Dear Students,\n\nPlease upload your final project report PDF and GitHub link to the LMS portal before tonight 11:59 PM. Late submissions will not be accepted.\n\nProf. Nair',
    },
    {
      label: 'Overdue Payment Notice',
      sender_name: 'University Finance Office',
      sender_email: 'billing@campus.edu',
      subject: 'FINAL NOTICE: Overdue Tuition Balance - Action Required',
      body: 'Dear Student,\n\nYour semester fee balance of $450 is overdue. Please complete payment within 24 hours to avoid portal suspension.\n\nFinance Office',
    },
    {
      label: 'Job Interview Invite',
      sender_name: 'Ananya Kapoor (Tech Recruiting)',
      sender_email: 'recruiting@novatech.ai',
      subject: 'Interview Invitation: AI Software Engineer Intern',
      body: 'Hi Aarav,\n\nWe would love to invite you for a technical interview on Dec 26, 2026 at 11:00 AM. Please confirm your availability by tomorrow EOD.\n\nBest,\nNovaTech Recruiting',
    },
    {
      label: 'Promotional Sale',
      sender_name: 'DevTools Pro',
      sender_email: 'deals@devtoolspro.io',
      subject: 'Flash Sale: 70% OFF Annual Plan Ends Midnight!',
      body: 'Upgrade your developer toolkit today and save 70% on annual plans. Limited time offer! Click here to claim or unsubscribe anytime.',
    },
  ];

  function Analyzer({ onToast, onDataChanged, onOpenEmail }) {
    const [subject, setSubject] = useState('');
    const [body, setBody] = useState('');
    const [senderName, setSenderName] = useState('');
    const [senderEmail, setSenderEmail] = useState('');
    const [saveToInbox, setSaveToInbox] = useState(false);

    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState(null);

    const applyPreset = (preset) => {
      setSubject(preset.subject);
      setBody(preset.body);
      setSenderName(preset.sender_name);
      setSenderEmail(preset.sender_email);
      setResult(null);
    };

    const handleAnalyze = async (e) => {
      e.preventDefault();
      if (!senderName.trim() || !senderEmail.trim() || !subject.trim() || !body.trim()) {
        onToast('Please enter sender name, sender email, subject, and body.', 'error');
        return;
      }
      setLoading(true);
      try {
        const res = await apiFetch('/api/analyze', {
          method: 'POST',
          body: JSON.stringify({
            subject: subject.trim(),
            body: body.trim(),
            sender_name: senderName.trim(),
            sender_email: senderEmail.trim(),
            save_to_inbox: saveToInbox,
          }),
        });
        setResult(res);
        if (saveToInbox) {
          onToast('Email analyzed and saved to Inbox & Workflow!', 'success');
          onDataChanged();
        } else {
          onToast('Email analysis complete!', 'success');
        }
      } catch (err) {
        onToast(err.message, 'error');
      } finally {
        setLoading(false);
      }
    };

    const urgencyColor =
      (result?.urgency_score || 0) >= 75
        ? 'bg-rose-500'
        : (result?.urgency_score || 0) >= 52
        ? 'bg-amber-500'
        : (result?.urgency_score || 0) >= 30
        ? 'bg-blue-500'
        : 'bg-slate-400';

    return (
      <div className="space-y-6 fade-in">
        {/* Header & Demo Presets */}
        <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 mb-4">
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Icon name="Brain" className="w-5 h-5 text-brand-600" />
                Intelligent Email Analysis Lab
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Paste any email subject and body to run real-time Scikit-learn NLP classification, priority scoring, and task/deadline extraction.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 mr-1">Quick Demo Examples:</span>
            {DEMO_PRESETS.map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => applyPreset(p)}
                className="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-indigo-50 hover:text-navy-700 dark:bg-slate-800 dark:hover:bg-purple-950/60 dark:hover:text-purple-300 text-xs font-medium transition border border-transparent hover:border-indigo-200 dark:hover:border-purple-800"
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Input Form */}
          <form
            onSubmit={handleAnalyze}
            className="lg:col-span-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm space-y-4 h-fit"
          >
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">Sender Name *</label>
                <input
                  type="text"
                  required
                  value={senderName}
                  onChange={(e) => setSenderName(e.target.value)}
                  placeholder="e.g. Prof. Arvind Nair"
                  className="w-full px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">Sender Email *</label>
                <input
                  type="email"
                  required
                  value={senderEmail}
                  onChange={(e) => setSenderEmail(e.target.value)}
                  placeholder="e.g. prof@campus.edu"
                  className="w-full px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">Email Subject *</label>
              <input
                type="text"
                required
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="Paste email subject line..."
                className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">Email Body *</label>
              <textarea
                required
                rows={8}
                value={body}
                onChange={(e) => setBody(e.target.value)}
                placeholder="Paste complete email message body..."
                className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>

            <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={saveToInbox}
                onChange={(e) => setSaveToInbox(e.target.checked)}
                className="rounded border-slate-300 text-brand-600 focus:ring-brand-500"
              />
              Also save this email to Inbox & extract tasks to Workflow
            </label>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 rounded-xl bg-gradient-to-r from-navy-600 to-brand-600 hover:from-navy-700 hover:to-brand-700 text-white font-semibold text-sm shadow-md flex items-center justify-center gap-2 transition disabled:opacity-60"
            >
              {loading ? (
                <>
                  <Icon name="Loader2" className="w-4 h-4 animate-spin" />
                  Analysing Email...
                </>
              ) : (
                <>
                  <Icon name="Sparkles" className="w-4 h-4" />
                  Analyse Email
                </>
              )}
            </button>
          </form>

          {/* 8 Structured Analysis Outputs */}
          <div className="lg:col-span-7">
            {!result ? (
              <div className="rounded-2xl bg-white dark:bg-slate-900 border border-dashed border-slate-300 dark:border-slate-700 p-12 text-center flex flex-col items-center justify-center h-full min-h-[400px]">
                <div className="p-4 rounded-2xl bg-indigo-50 dark:bg-slate-800 text-brand-600 mb-3">
                  <Icon name="ScanSearch" className="w-10 h-10" />
                </div>
                <h3 className="text-base font-bold text-slate-800 dark:text-white">Ready to Analyse</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-md">
                  Select a quick demo preset above or paste your own email and click <strong>Analyse Email</strong> to view all 8 AI intelligence outputs.
                </p>
              </div>
            ) : (
              <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 md:p-6 shadow-sm space-y-5 fade-in">
                <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-100 dark:border-slate-800">
                  <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-600 dark:text-purple-400">
                    <Icon name="Cpu" className="w-4 h-4" />
                    Engine: {result.model_used} (Confidence: {Math.round(result.confidence * 100)}%)
                  </span>
                  {result.saved_email_id && (
                    <button
                      onClick={() => onOpenEmail(result.saved_email_id)}
                      className="text-xs font-semibold text-navy-600 dark:text-indigo-400 hover:underline"
                    >
                      Open in Inbox →
                    </button>
                  )}
                </div>

                {/* 1. Category, 2. Priority, 3. Urgency Score */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/70 dark:border-slate-800">
                    <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-2">1. Predicted Category</p>
                    <CategoryBadge category={result.category} />
                  </div>

                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/70 dark:border-slate-800">
                    <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-2">2. Predicted Priority</p>
                    <PriorityBadge priority={result.priority} />
                  </div>

                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/70 dark:border-slate-800">
                    <div className="flex items-center justify-between mb-2">
                      <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">3. Urgency Score</p>
                      <span className="font-mono text-sm font-bold text-slate-900 dark:text-white">{result.urgency_score}/100</span>
                    </div>
                    <div className="h-2.5 w-full rounded-full bg-slate-200 dark:bg-slate-700 overflow-hidden">
                      <div style={{ width: `${result.urgency_score}%` }} className={`h-full rounded-full ${urgencyColor} transition-all duration-500`} />
                    </div>
                  </div>
                </div>

                {/* 4. Important Keywords & 5. Extracted Deadlines */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/70 dark:border-slate-800">
                    <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-2">4. Important Keywords</p>
                    <div className="flex flex-wrap gap-1.5">
                      {result.keywords.length ? (
                        result.keywords.map((kw, idx) => (
                          <span key={idx} className="px-2.5 py-1 rounded-lg bg-indigo-50 dark:bg-indigo-950/70 text-indigo-700 dark:text-indigo-300 text-xs font-mono">
                            {kw}
                          </span>
                        ))
                      ) : (
                        <span className="text-xs text-slate-400">None extracted</span>
                      )}
                    </div>
                  </div>

                  <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/70 dark:border-slate-800">
                    <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-2">5. Extracted Deadlines</p>
                    {result.deadlines.length ? (
                      <div className="flex flex-wrap gap-1.5">
                        {result.deadlines.map((dl, idx) => (
                          <span key={idx} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-rose-50 dark:bg-rose-950/70 text-rose-700 dark:text-rose-300 text-xs font-semibold">
                            <Icon name="Clock" className="w-3.5 h-3.5" /> {dl}
                          </span>
                        ))}
                      </div>
                    ) : (
                      <span className="text-xs text-slate-400">No explicit deadline found</span>
                    )}
                  </div>
                </div>

                {/* 6. Detected Action Items */}
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/70 dark:border-slate-800">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-2">6. Detected Action Items</p>
                  {result.action_items.length ? (
                    <ul className="space-y-1.5">
                      {result.action_items.map((item, idx) => (
                        <li key={idx} className="flex items-start gap-2 text-sm text-slate-800 dark:text-slate-200">
                          <Icon name="CheckCircle2" className="w-4 h-4 text-brand-600 shrink-0 mt-0.5" />
                          <span>{item}</span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-slate-400">No specific action items detected.</p>
                  )}
                </div>

                {/* 7. Recommended Next Action */}
                <div className="p-4 rounded-xl bg-indigo-50/80 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-900">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-navy-700 dark:text-indigo-300 mb-1">7. Recommended Next Action</p>
                  <p className="text-sm font-medium text-slate-900 dark:text-white">{result.recommended_next_action}</p>
                </div>

                {/* 8. AI-Generated Explanation */}
                <div className="p-4 rounded-xl bg-purple-50/80 dark:bg-purple-950/30 border border-purple-200 dark:border-purple-900">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-brand-700 dark:text-purple-300 mb-1">8. AI-Generated Explanation</p>
                  <p className="text-sm text-slate-800 dark:text-slate-200 leading-relaxed">{result.explanation}</p>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  window.AppComponents.Analyzer = Analyzer;
})();
