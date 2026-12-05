import { useCallback } from 'react';
import { api } from '../api/client.js';
import DataGapNotice from '../components/DataGapNotice.jsx';
import DistributionChart from '../components/DistributionChart.jsx';
import EmptyState from '../components/EmptyState.jsx';
import ErrorState from '../components/ErrorState.jsx';
import EvaluationTable from '../components/EvaluationTable.jsx';
import Icon from '../components/Icon.jsx';
import LoadingState from '../components/LoadingState.jsx';
import MetricCard from '../components/MetricCard.jsx';
import PageHeader from '../components/PageHeader.jsx';
import ViolationList from '../components/ViolationList.jsx';
import { useApiQuery } from '../hooks/useApiQuery.js';

const metricMeta = [
  { key: 'total_calls', label: 'Total calls', icon: 'calls', tone: 'blue' },
  { key: 'total_evaluations', label: 'Evaluations', icon: 'evaluations', tone: 'violet' },
  { key: 'total_violations', label: 'Violations', icon: 'violations', tone: 'orange' },
  { key: 'critical_violations', label: 'Critical violations', icon: 'shield', tone: 'red' },
];

export default function OverviewPage({ onNavigate, systemInfo }) {
  const loadDashboard = useCallback(async () => {
    const [analytics, evaluations, violations] = await Promise.all([
      api.getAnalytics(),
      api.getEvaluations({ page: 1, page_size: 5 }),
      api.getViolations({ page: 1, page_size: 5 }),
    ]);
    return { analytics, evaluations, violations };
  }, []);
  const { data, loading, error, retry } = useApiQuery(loadDashboard, 'overview');
  const analytics = data?.analytics;

  return (
    <>
      <PageHeader
        eyebrow="OVERVIEW"
        title="Safety monitoring"
        description="A live view of voice-agent evaluation activity and policy risk."
        action={<span className="date-chip"><span className="date-chip-dot" />{systemInfo?.environment || 'Development'} environment</span>}
      />
      {error && <ErrorState message={error} onRetry={retry} />}
      <section className="metric-grid" aria-label="Safety metrics">
        {metricMeta.map((metric) => (
          <MetricCard key={metric.key} label={metric.label} icon={metric.icon} tone={metric.tone}
            value={analytics?.[metric.key]?.toLocaleString()} loading={loading}
            note={error ? 'Could not load from API' : 'From current database'} />
        ))}
        <MetricCard label="Average risk score" icon="analytics" tone="green"
          value={analytics?.average_risk_score == null ? '—' : analytics.average_risk_score.toFixed(2)}
          loading={loading} note={analytics?.average_risk_score == null && !loading ? 'No scored evaluations' : 'Across scored evaluations'} />
      </section>
      {!loading && !error && analytics?.total_evaluations === 0 && (
        <DataGapNotice>
          No persisted evaluations are available yet. Dashboard totals and charts will reflect real database records after calls have been evaluated.
        </DataGapNotice>
      )}

      <section className="overview-grid">
        <article className="panel chart-panel">
          <div className="panel-heading"><div><h2>Risk distribution</h2><p>Evaluations grouped by persisted risk level</p></div></div>
          {loading ? <LoadingState /> : error ? <EmptyState compact title="Risk data unavailable" description="Check the API connection and retry." /> : <DistributionChart items={(analytics?.risk_distribution || []).map(({ risk_level, count }) => ({ name: risk_level, count }))} total={analytics?.total_evaluations || 0} emptyDescription="Persisted risk scores will appear here after evaluations are completed." />}
        </article>
        <article className="panel chart-panel">
          <div className="panel-heading"><div><h2>Evaluation status</h2><p>Persisted evaluation workflow status</p></div></div>
          {loading ? <LoadingState /> : error ? <EmptyState compact title="Status data unavailable" description="Check the API connection and retry." /> : <DistributionChart items={analytics?.evaluation_status_distribution || []} total={analytics?.total_evaluations || 0} emptyDescription="Persisted evaluation statuses will appear here when records are available." />}
        </article>
      </section>

      <section className="overview-grid overview-grid--bottom">
        <article className="panel table-panel">
          <div className="panel-heading panel-heading--row"><div><h2>Recent evaluations</h2><p>Latest persisted evaluation attempts</p></div><button className="link-button" onClick={() => onNavigate('evaluations')}>View all <Icon name="arrow" size={15} /></button></div>
          {loading ? <LoadingState /> : error ? <EmptyState compact title="Evaluations unavailable" description="Retry once the API is reachable." /> : <EvaluationTable evaluations={data?.evaluations.items || []} onSelect={(id) => onNavigate('evaluations', id)} />}
        </article>
        <article className="panel recent-violations">
          <div className="panel-heading"><div><h2>Recent violations</h2><p>Latest evidence-backed findings</p></div><button className="link-button" onClick={() => onNavigate('violations')}>Explore <Icon name="arrow" size={15} /></button></div>
          {loading ? <LoadingState /> : error ? <EmptyState compact title="Violations unavailable" description="Retry once the API is reachable." /> : data?.violations.items.length ? <ViolationList violations={data.violations.items} onSelect={(violation) => onNavigate('violations', violation.id)} /> : <EmptyState compact title="No violations found" description="The database currently has no matching violation records." />}
        </article>
      </section>
    </>
  );
}
