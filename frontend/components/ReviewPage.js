window.AppComponents = window.AppComponents || {};

(function () {
  const { useState, useEffect } = React;
  const { Icon, PriorityBadge, CategoryBadge, apiFetch } = window.AppComponents;

  function HighlightedBody({ body, extraction }) {
    if (!body) return null;
    const spans = [];
    (extraction?.references || []).forEach((r) => {
      if (typeof r.start === 'number' && typeof r.end === 'number') {
        spans.push({ start: r.start, end: r.end, kind: 'ref', label: `Ref (${r.type})` });
      }
    });
    (extraction?.entities || []).forEach((e) => {
      if (typeof e.start === 'number' && typeof e.end === 'number') {
        spans.push({ start: e.start, end: e.end, kind: 'ent', label: e.type });
      }
    });
    (extraction?.dates || []).forEach((d) => {
      if (typeof d.start === 'number' && typeof d.end === 'number') {
        spans.push({ start: d.start, end: d.end, kind: 'date', label: `${d.kind} -> ${d.resolved_iso}` });
      }
    });

    spans.sort((a, b) => a.start - b.start || (b.end - b.start) - (a.end - a.start));
    const filtered = [];
    let cursor = 0;
    for (const sp of spans) {
      if (sp.start >= cursor && sp.end <= body.length) {
        filtered.push(sp);
        cursor = sp.end;
      }
    }

    const parts = [];
    let pos = 0;
    filtered.forEach((sp, idx) => {
      if (sp.start > pos) {
        parts.push(<span key={`t-${idx}`}>{body.slice(pos, sp.start)}</span>);
      }
      const cls =
        sp.kind === 'ref'
          ? 'bg-indigo-100 text-indigo-900 dark:bg-indigo-900/70 dark:text-indigo-200 border-b-2 border-indigo-500'
          : sp.kind === 'date'
          ? 'bg-rose-100 text-rose-900 dark:bg-rose-900/70 dark:text-rose-200 border-b-2 border-rose-500'
          : 'bg-emerald-100 text-emerald-900 dark:bg-emerald-900/70 dark:text-emerald-200 border-b-2 border-emerald-500';
      parts.push(
        <mark key={`m-${idx}`} title={sp.label} className={`px-1 rounded ${cls}`}>
          {body.slice(sp.start, sp.end)}
        </mark>
      );
      pos = sp.end;
    });
    if (pos < body.length) {
      parts.push(<span key="t-end">{body.slice(pos)}</span>);
    }

    return <div className="whitespace-pre-line text-sm leading-relaxed text-slate-800 dark:text-slate-200">{parts}</div>;
  }

  function ReviewPage({ emailId }) {
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
      setLoading(true);
      setError('');
      apiFetch(`/api/emails/${emailId}/review`)
        .then(setData)
        .catch((err) => setError(err.message))
        .finally(() => setLoading(false));
    }, [emailId]);

    if (loading) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950 text-slate-500 gap-2">
          <Icon name="Loader2" className="w-5 h-5 animate-spin text-brand-600" />
          Loading email review #{emailId}...
        </div>
      );
    }

    if (error || !data) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950 p-6">
          <div className="max-w-md w-full rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 dark:border-rose-800 p-6 text-center space-y-2">
            <Icon name="AlertCircle" className="w-8 h-8 text-rose-500 mx-auto" />
            <h2 className="font-bold text-slate-900 dark:text-white">Unable to Load Email Review</h2>
            <p className="text-xs text-slate-500">{error || 'Email not found'}</p>
          </div>
        </div>
      );
    }

    const { email, extraction, routing } = data;

    return (
      <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 p-4 md:p-8">
        <div className="max-w-6xl mx-auto space-y-6 fade-in">
          {/* Header */}
          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 md:p-6 shadow-sm space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-bold uppercase tracking-wider text-brand-600 dark:text-purple-400">
                Single-Email Deep Review • ID #{email.id}
              </span>
              <div className="flex flex-wrap items-center gap-2">
                <PriorityBadge priority={data.priority} />
                <CategoryBadge category={data.category} />
                <span className="px-2.5 py-0.5 rounded-full text-xs font-mono bg-slate-100 dark:bg-slate-800">
                  Urgency {data.urgency_score}/100
                </span>
              </div>
            </div>
            <h1 className="text-xl font-bold text-slate-900 dark:text-white">{email.subject}</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              From <strong className="text-slate-800 dark:text-slate-200">{email.sender_name}</strong> &lt;{email.sender_email}&gt; • {email.received_at}
            </p>
            <p className="text-xs text-indigo-700 dark:text-indigo-300 bg-indigo-50 dark:bg-indigo-950/40 px-3 py-2 rounded-xl">
              <strong>Category Reason:</strong> {data.category_reason} ({data.model_used}{data.confidence != null ? ` • Confidence: ${Math.round(data.confidence * 100)}%` : ''})
            </p>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Highlighted Body & Extraction */}
            <div className="lg:col-span-7 space-y-6">
              <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-bold">Body with Extracted Spans</h2>
                  <div className="flex flex-wrap gap-2 text-[11px]">
                    <span className="px-2 py-0.5 rounded bg-indigo-100 text-indigo-900 dark:bg-indigo-900/70 dark:text-indigo-200">Reference</span>
                    <span className="px-2 py-0.5 rounded bg-rose-100 text-rose-900 dark:bg-rose-900/70 dark:text-rose-200">Date / Deadline</span>
                    <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-900 dark:bg-emerald-900/70 dark:text-emerald-200">Person / Org</span>
                  </div>
                </div>
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200/70 dark:border-slate-800">
                  <HighlightedBody body={email.body} extraction={extraction} />
                </div>
              </div>

              {/* Structured Extraction */}
              <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-bold">Structured Extraction</h2>
                  <span className="text-[11px] font-mono text-slate-400">NER: {extraction.entity_method}</span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60">
                    <p className="font-bold text-slate-500 uppercase text-[10px] mb-1.5">Sender & Recipient</p>
                    <div className="space-y-1">
                      <div><strong>Sender:</strong> {extraction.sender || <span className="text-slate-400">Unavailable</span>}</div>
                      <div><strong>Recipient:</strong> {extraction.recipient || <span className="text-slate-400">Unavailable</span>}</div>
                    </div>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60">
                    <p className="font-bold text-slate-500 uppercase text-[10px] mb-1.5">Monetary Amounts</p>
                    {extraction.monetary_amounts?.length ? (
                      <ul className="space-y-1">
                        {extraction.monetary_amounts.map((m, i) => (
                          <li key={i} className="font-mono font-semibold text-emerald-700 dark:text-emerald-300">{m.text} ({m.currency})</li>
                        ))}
                      </ul>
                    ) : <span className="text-slate-400">None</span>}
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60">
                    <p className="font-bold text-slate-500 uppercase text-[10px] mb-1.5">References</p>
                    {extraction.references?.length ? (
                      <ul className="space-y-1">
                        {extraction.references.map((r, i) => (
                          <li key={i} className="font-mono">{r.text} <span className="text-slate-400">({r.type})</span></li>
                        ))}
                      </ul>
                    ) : <span className="text-slate-400">None</span>}
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60">
                    <p className="font-bold text-slate-500 uppercase text-[10px] mb-1.5">People & Organizations</p>
                    {extraction.entities?.length ? (
                      <ul className="space-y-1">
                        {extraction.entities.map((e, i) => (
                          <li key={i}>{e.text} <span className="text-slate-400">({e.type})</span></li>
                        ))}
                      </ul>
                    ) : <span className="text-slate-400">None</span>}
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 text-xs">
                  <p className="font-bold text-slate-500 uppercase text-[10px] mb-1.5">Resolved Dates & Times</p>
                  {extraction.dates?.length ? (
                    <ul className="space-y-1">
                      {extraction.dates.map((d, i) => (
                        <li key={i} className="flex flex-wrap justify-between gap-2">
                          <span><strong>{d.text}</strong> ({d.kind})</span>
                          <span className="font-mono text-slate-500">{d.resolved_iso}</span>
                        </li>
                      ))}
                    </ul>
                  ) : <span className="text-slate-400">None</span>}
                </div>

                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 text-xs">
                  <p className="font-bold text-slate-500 uppercase text-[10px] mb-1.5">Requested Actions</p>
                  {extraction.actions?.length ? (
                    <ul className="space-y-2">
                      {extraction.actions.map((a, i) => (
                        <li key={i} className="p-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200/70 dark:border-slate-700">
                          <div><strong>{a.verb}</strong> → {a.object} {a.due && <span className="text-rose-600 font-semibold">({a.due})</span>}</div>
                          <div className="text-[11px] text-slate-400 mt-0.5">Evidence: "{a.evidence_span?.text}"</div>
                        </li>
                      ))}
                    </ul>
                  ) : <span className="text-slate-400">No explicit actions extracted</span>}
                </div>

                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 text-xs">
                  <p className="font-bold text-slate-500 uppercase text-[10px] mb-1.5">Commitments & Follow-up Requirements</p>
                  {extraction.commitments?.length ? (
                    <ul className="space-y-1">
                      {extraction.commitments.map((c, i) => (
                        <li key={i} className="text-slate-700 dark:text-slate-300">• {c.text}</li>
                      ))}
                    </ul>
                  ) : <span className="text-slate-400">None detected</span>}
                </div>
              </div>
            </div>

            {/* Right Column: Urgency Breakdown, Routing & Related Emails */}
            <div className="lg:col-span-5 space-y-6">
              <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm space-y-3">
                <h2 className="text-sm font-bold">Itemized Urgency Breakdown (Total: {data.urgency_score}/100)</h2>
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 text-left">
                      <th className="py-1.5">Rule</th>
                      <th className="py-1.5 text-right">Pts</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {(data.urgency_breakdown || []).map((b, i) => (
                      <tr key={i}>
                        <td className="py-1.5 pr-2">
                          <div className="font-medium">{b.rule}</div>
                          <div className="text-[11px] text-slate-400">{b.evidence}</div>
                        </td>
                        <td className="py-1.5 text-right font-mono font-semibold">
                          {b.points >= 0 ? `+${b.points}` : b.points}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="text-xs text-slate-600 dark:text-slate-300 pt-1">{data.explanation}</p>
              </div>

              <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm space-y-3">
                <h2 className="text-sm font-bold">Routing & Next Steps</h2>
                <div className="p-3 rounded-xl bg-indigo-50/70 dark:bg-indigo-950/30 text-xs space-y-1">
                  <div><strong>Department:</strong> {routing.department}</div>
                  {routing.responsible_role && <div><strong>Responsible Role:</strong> {routing.responsible_role}</div>}
                  {routing.recommended_workflow && <div><strong>Recommended Workflow:</strong> {routing.recommended_workflow}</div>}
                  <div><strong>Queue:</strong> {routing.queue}</div>
                  <div><strong>SLA:</strong> {routing.sla_hours} hours • <em>Human approval required</em></div>
                  <div className="text-slate-500 dark:text-slate-400 pt-0.5">{routing.reason}</div>
                </div>
                <ul className="space-y-1.5 text-xs">
                  {(data.next_steps || []).map((step, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <Icon name="CheckCircle2" className="w-4 h-4 text-brand-600 shrink-0 mt-0.5" />
                      <span>{step}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm space-y-3">
                <h2 className="text-sm font-bold">Related Emails & Threads ({data.related_emails?.length || 0})</h2>
                {data.related_emails?.length ? (
                  <div className="space-y-2 max-h-64 overflow-y-auto">
                    {data.related_emails.map((rel) => (
                      <a
                        key={rel.id}
                        href={`?view=review&emailId=${rel.id}`}
                        className="block p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/50 hover:border-brand-500/40 border border-slate-200/60 dark:border-slate-800 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold truncate">{rel.subject}</span>
                          <span className="font-mono text-[10px] text-slate-400 shrink-0">{rel.score}</span>
                        </div>
                        <div className="text-[11px] text-slate-500 mt-0.5 flex flex-wrap items-center gap-2">
                          <span>{rel.sender_name} • Reason: <span className="text-brand-600 dark:text-purple-400">{rel.reason}</span></span>
                          {rel.is_potential_duplicate && (
                            <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300 font-semibold">
                              Potential Duplicate
                            </span>
                          )}
                        </div>
                      </a>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-400">No related emails linked.</p>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  window.AppComponents.ReviewPage = ReviewPage;
})();
