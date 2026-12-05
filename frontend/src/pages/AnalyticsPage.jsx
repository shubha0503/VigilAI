import { useCallback, useState } from 'react';
import { api } from '../api/client.js';
import DistributionChart from '../components/DistributionChart.jsx';
import ErrorState from '../components/ErrorState.jsx';
import LoadingState from '../components/LoadingState.jsx';
import PageHeader from '../components/PageHeader.jsx';
import { useApiQuery } from '../hooks/useApiQuery.js';

const visualizations = [
  { key: 'risk_distribution', title: 'Risk distribution', caption: 'Evaluations by persisted risk level', label: 'risk_level', total: 'total_evaluations' },
  { key: 'violations_by_severity', title: 'Violations by severity', caption: 'Finding counts grouped by policy severity', label: 'name', total: 'total_violations' },
  { key: 'policy_category_breakdown', title: 'Policy category breakdown', caption: 'Violation counts grouped by category', label: 'name', total: 'total_violations' },
  { key: 'evaluation_status_distribution', title: 'Evaluation status', caption: 'Persisted workflow status counts', label: 'name', total: 'total_evaluations' },
];

function rangeParams(range) {
  if (range === 'all') return {};
  const end = new Date();
  const start = new Date(end);
  start.setDate(start.getDate() - Number(range));
  return { start_date: start.toISOString(), end_date: end.toISOString() };
}

export default function AnalyticsPage() {
  const [range, setRange] = useState('30');
  const loadAnalytics = useCallback(() => api.getAnalytics(rangeParams(range)), [range]);
  const { data, loading, error, retry } = useApiQuery(loadAnalytics, range);

  return (
    <>
      <PageHeader eyebrow="ANALYTICS" title="Safety analytics" description="Explore database-backed risk and compliance aggregates." action={<label className="range-select"><span className="sr-only">Time period</span><select value={range} onChange={(event) => setRange(event.target.value)}><option value="7">Last 7 days</option><option value="30">Last 30 days</option><option value="90">Last 90 days</option><option value="all">All time</option></select></label>} />
      {error && <ErrorState message={error} onRetry={retry} />}
      <section className="analytics-summary-grid">
        <article className="metric-card"><span className="metric-label">Calls</span><strong className="metric-value">{loading ? '…' : data?.total_calls ?? '—'}</strong><span className="metric-note">In selected period</span></article>
        <article className="metric-card"><span className="metric-label">Evaluations</span><strong className="metric-value">{loading ? '…' : data?.total_evaluations ?? '—'}</strong><span className="metric-note">In selected period</span></article>
        <article className="metric-card"><span className="metric-label">Violations</span><strong className="metric-value">{loading ? '…' : data?.total_violations ?? '—'}</strong><span className="metric-note">In selected period</span></article>
        <article className="metric-card"><span className="metric-label">Average risk score</span><strong className="metric-value">{loading ? '…' : data?.average_risk_score == null ? '—' : data.average_risk_score.toFixed(2)}</strong><span className="metric-note">Across scored evaluations</span></article>
      </section>
      <section className="analytics-grid">
        {visualizations.map((chart) => <article className="panel analytics-card" key={chart.key}>
          <div className="panel-heading"><div><h2>{chart.title}</h2><p>{chart.caption}</p></div></div>
          {loading ? <LoadingState /> : error ? <div className="chart-no-data">Analytics data could not be loaded.</div> : <DistributionChart items={data?.[chart.key] || []} label={chart.label} total={data?.[chart.total] || 0} />}
        </article>)}
      </section>
      {data && <p className="analytics-footnote">Critical violations: <strong>{data.critical_violations}</strong>. Counts are aggregated by the backend within the selected creation-time range.</p>}
    </>
  );
}
