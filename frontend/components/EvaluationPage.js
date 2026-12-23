window.AppComponents = window.AppComponents || {};

(function () {
  const { useState, useEffect } = React;
  const { Icon, apiFetch } = window.AppComponents;

  function MatrixTable({ title, labels, matrix }) {
    return (
      <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm overflow-x-auto">
        <h3 className="text-sm font-bold mb-3">{title}</h3>
        <table className="w-full text-xs text-center border-collapse">
          <thead>
            <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
              <th className="py-2 px-2 text-left">True \ Pred</th>
              {labels.map((l) => (
                <th key={l} className="py-2 px-2">{l}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {labels.map((rowLabel, i) => (
              <tr key={rowLabel}>
                <td className="py-2 px-2 text-left font-semibold">{rowLabel}</td>
                {(matrix[i] || []).map((val, j) => (
                  <td key={j} className="py-2 px-2 font-mono">
                    <span className={`inline-block min-w-[2rem] px-1.5 py-0.5 rounded ${
                      i === j && val > 0
                        ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 font-bold'
                        : val > 0
                        ? 'bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
                        : 'text-slate-400'
                    }`}>
                      {val}
                    </span>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  function EvaluationPage() {
    const [report, setReport] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
      apiFetch('/api/evaluation/latest')
        .then(setReport)
        .catch((err) => setError(err.message))
        .finally(() => setLoading(false));
    }, []);

    if (loading) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950 text-slate-500 gap-2">
          <Icon name="Loader2" className="w-5 h-5 animate-spin text-brand-600" />
          Loading Evaluation Report...
        </div>
      );
    }

    if (error || !report) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950 p-6">
          <div className="max-w-md w-full rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 p-6 text-center space-y-2">
            <Icon name="AlertCircle" className="w-8 h-8 text-rose-500 mx-auto" />
            <h2 className="font-bold">Evaluation Report Unavailable</h2>
            <p className="text-xs text-slate-500">{error}</p>
          </div>
        </div>
      );
    }

    const { category, priority, linking, extraction } = report;

    return (
      <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 p-4 md:p-8">
        <div className="max-w-6xl mx-auto space-y-6 fade-in">
          <div className="rounded-2xl bg-gradient-to-r from-navy-700 to-brand-700 text-white p-6 shadow-lg">
            <h1 className="text-2xl font-bold">PulseMail AI — Offline Evaluation Report</h1>
            <p className="text-xs text-indigo-100 mt-1">
              Read-only evaluation on {report.dataset_size} distinct labelled emails (Train: {report.train_size}, Held-out Test: {report.test_size}, StratifiedGroupKFold).
            </p>
          </div>

          {/* Caveats */}
          <div className="rounded-2xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 p-4 text-xs text-amber-900 dark:text-amber-200 space-y-1">
            <div className="font-bold flex items-center gap-1.5">
              <Icon name="Info" className="w-4 h-4" />
              Methodological Caveats
            </div>
            <ul className="list-disc pl-5 space-y-0.5">
              {(report.caveats || []).map((c, i) => <li key={i}>{c}</li>)}
            </ul>
          </div>

          {/* Summary Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-4 shadow-sm">
              <p className="text-xs font-bold uppercase text-slate-500">Category Accuracy</p>
              <p className="text-2xl font-bold font-mono mt-1">{(category.accuracy * 100).toFixed(1)}%</p>
              <p className="text-xs text-slate-500 mt-1">
                Macro-F1: {(category.macro_f1 * 100).toFixed(1)}% • 5-Fold CV: {(category.cv_5fold_accuracy_mean * 100).toFixed(1)}% ± {(category.cv_5fold_accuracy_std * 100).toFixed(1)}%
              </p>
              <p className="text-[11px] text-slate-400 mt-1">
                Baselines: Maj {(category.baselines.majority_class_accuracy * 100).toFixed(1)}% / KW {(category.baselines.keyword_rule_accuracy * 100).toFixed(1)}%
              </p>
            </div>

            <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-4 shadow-sm">
              <p className="text-xs font-bold uppercase text-slate-500">Priority Accuracy</p>
              <p className="text-2xl font-bold font-mono mt-1">{(priority.accuracy * 100).toFixed(1)}%</p>
              <p className="text-xs text-slate-500 mt-1">
                Within-1-Level: {(priority.within_one_level_accuracy * 100).toFixed(1)}% • Macro-F1: {(priority.macro_f1 * 100).toFixed(1)}%
              </p>
              <p className="text-[11px] text-slate-400 mt-1">
                Majority baseline: {(priority.baselines.majority_class_accuracy * 100).toFixed(1)}%
              </p>
            </div>

            <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-4 shadow-sm">
              <p className="text-xs font-bold uppercase text-slate-500">Thread Linking</p>
              <p className="text-2xl font-bold font-mono mt-1">R {(linking.recall * 100).toFixed(1)}%</p>
              <p className="text-xs text-slate-500 mt-1">
                Precision: {(linking.precision * 100).toFixed(1)}% ({linking.gold_pairs} gold pairs)
              </p>
            </div>

            <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-4 shadow-sm">
              <p className="text-xs font-bold uppercase text-slate-500">Extraction (P / R)</p>
              <p className="text-sm font-mono font-bold mt-2">
                Refs: {(extraction.references.precision * 100).toFixed(1)}% / {(extraction.references.recall * 100).toFixed(1)}%
              </p>
              <p className="text-sm font-mono font-bold mt-1">
                Dates: {(extraction.dates.precision * 100).toFixed(1)}% / {(extraction.dates.recall * 100).toFixed(1)}%
              </p>
            </div>
          </div>

          {/* Per-Class Category Metrics */}
          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm overflow-x-auto">
            <h3 className="text-sm font-bold mb-3">Per-Class Category Metrics</h3>
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                  <th className="py-2 px-2">Category</th>
                  <th className="py-2 px-2 text-right">Precision</th>
                  <th className="py-2 px-2 text-right">Recall</th>
                  <th className="py-2 px-2 text-right">F1</th>
                  <th className="py-2 px-2 text-right">Support</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {(category.per_class || []).map((row) => (
                  <tr key={row.category}>
                    <td className="py-2 px-2 font-semibold">{row.category}</td>
                    <td className="py-2 px-2 text-right font-mono">{row.precision}</td>
                    <td className="py-2 px-2 text-right font-mono">{row.recall}</td>
                    <td className="py-2 px-2 text-right font-mono">{row.f1}</td>
                    <td className="py-2 px-2 text-right font-mono">{row.support}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Confusion Matrices */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <MatrixTable title="Category Confusion Matrix" labels={category.labels} matrix={category.confusion_matrix} />
            <MatrixTable title="Priority Confusion Matrix" labels={priority.labels} matrix={priority.confusion_matrix} />
          </div>

          {/* Top Misclassifications */}
          <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 p-5 shadow-sm overflow-x-auto">
            <h3 className="text-sm font-bold mb-3">Top Misclassifications (Test Split)</h3>
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                  <th className="py-2 px-2">Email ID</th>
                  <th className="py-2 px-2">Task</th>
                  <th className="py-2 px-2">True</th>
                  <th className="py-2 px-2">Predicted</th>
                  <th className="py-2 px-2">Snippet</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {(report.top_misclassifications || []).map((m, i) => (
                  <tr key={i}>
                    <td className="py-2 px-2 font-mono">{m.email_id}</td>
                    <td className="py-2 px-2">{m.task}</td>
                    <td className="py-2 px-2 font-semibold text-emerald-600">{m.true_label}</td>
                    <td className="py-2 px-2 font-semibold text-rose-600">{m.predicted_label}</td>
                    <td className="py-2 px-2 text-slate-600 dark:text-slate-300">{m.snippet}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  window.AppComponents.EvaluationPage = EvaluationPage;
})();
