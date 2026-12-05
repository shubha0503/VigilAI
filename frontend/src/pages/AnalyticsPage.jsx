import { useCallback, useState } from 'react';
import { api } from '../api/client.js';
import DistributionChart from '../components/DistributionChart.jsx';
import DataGapNotice from '../components/DataGapNotice.jsx';
import ErrorState from '../components/ErrorState.jsx';
import LoadingState from '../components/LoadingState.jsx';
import MetricCard from '../components/MetricCard.jsx';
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
      {data && data.total_evaluations === 0 && (
        <DataGapNotice>No persisted evaluations are available for this period. Counts will populate from database records; no sample statistics are substituted.</DataGapNotice>
      )}
      <section className="analytics-summary-grid" aria-label="Analytics summary">
        <MetricCard label="Calls" icon="calls" tone="blue" value={data?.total_calls?.toLocaleString()} loading={loading} note="In selected period" />
        <MetricCard label="Evaluations" icon="evaluations" tone="violet" value={data?.total_evaluations?.toLocaleString()} loading={loading} note="In selected period" />
        <MetricCard label="Violations" icon="violations" tone="orange" value={data?.total_violations?.toLocaleString()} loading={loading} note="In selected period" />
        <MetricCard label="Average risk score" icon="analytics" tone="green" value={data?.average_risk_score == null ? '—' : data.average_risk_score.toFixed(2)} loading={loading} note="Across scored evaluations" />
      </section>
      <section className="analytics-grid">
        {visualizations.map((chart) => <article className="panel analytics-card" key={chart.key}>
          <div className="panel-heading"><div><h2>{chart.title}</h2><p>{chart.caption}</p></div></div>
          {loading ? <LoadingState /> : error ? <div className="chart-no-data">Analytics data could not be loaded.</div> : <DistributionChart items={data?.[chart.key] || []} label={chart.label} total={data?.[chart.total] || 0} />}
        </article>)}
      </section>
      {data && <p className="analytics-footnote">The current analytics API returns totals and grouped counts for the selected period; it does not provide daily time-series data for a trend chart.</p>}
      {data && <p className="analytics-footnote">Critical violations: <strong>{data.critical_violations}</strong>. Counts are aggregated by the backend within the selected creation-time range.</p>}
    </>
  );
}
