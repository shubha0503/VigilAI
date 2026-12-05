import { useCallback, useEffect, useState } from 'react';
import { api } from '../api/client.js';
import EmptyState from '../components/EmptyState.jsx';
import EvidenceContext from '../components/EvidenceContext.jsx';
import FilterSelect from '../components/FilterSelect.jsx';
import ErrorState from '../components/ErrorState.jsx';
import EvaluationTable from '../components/EvaluationTable.jsx';
import Icon from '../components/Icon.jsx';
import LoadingState from '../components/LoadingState.jsx';
import PageHeader from '../components/PageHeader.jsx';
import Pagination from '../components/Pagination.jsx';
import RiskIndicator from '../components/RiskIndicator.jsx';
import SeverityBadge from '../components/SeverityBadge.jsx';
import StatusBadge from '../components/StatusBadge.jsx';
import TaskTable from '../components/TaskTable.jsx';
import { useApiQuery } from '../hooks/useApiQuery.js';

const PAGE_SIZE = 20;

function EvaluationDetailPanel({ evaluation, onClose }) {
  const findingCount = evaluation.violations.length;
  const loadCall = useCallback(
    () => findingCount ? api.getCall(evaluation.call_id) : Promise.resolve(null),
    [evaluation.call_id, findingCount],
  );
  const { data: sourceCall, loading: transcriptLoading } = useApiQuery(loadCall, evaluation.call_id);
  return <section className="panel eval-detail-panel">
    <div className="panel-heading panel-heading--row"><div><p className="eyebrow">EVALUATION DETAIL</p><h2>{evaluation.external_call_id}</h2></div><button className="icon-button" aria-label="Close evaluation details" onClick={onClose}><span aria-hidden="true">×</span></button></div>
    <div className="eval-detail-metrics">
      <div><small>Status</small><StatusBadge state={evaluation.evaluation_status} /></div>
      <div><small>Risk score</small><RiskIndicator score={evaluation.risk_score} level={evaluation.risk_level} /></div>
      <div><small>Rule engine</small><StatusBadge state={evaluation.rule_engine_status} /></div>
      <div><small>LLM evaluation</small><StatusBadge state={evaluation.llm_evaluation_status} /></div>
      <div><small>Started</small><strong>{new Date(evaluation.started_at).toLocaleString()}</strong></div>
      <div><small>Completed</small><strong>{evaluation.completed_at ? new Date(evaluation.completed_at).toLocaleString() : '—'}</strong></div>
    </div>
    <div className="risk-explanation"><strong>Why this score?</strong><p>The backend calculates the score from the persisted findings below. Review each finding’s severity, confidence, policy version, and transcript evidence.</p></div>
    <div className="detail-section"><h3>Policy versions used</h3>{evaluation.policy_snapshot.length ? <div className="policy-chip-list">{evaluation.policy_snapshot.map((policy) => <span className="policy-chip" key={policy.policy_id}>{policy.policy_code} <small>v{policy.policy_version}</small></span>)}</div> : <p className="table-empty-copy">No policy versions recorded.</p>}</div>
    <div className="detail-section"><h3>Evidence-backed violations <span>{evaluation.violations.length}</span></h3>
      {evaluation.violations.length ? <div className="finding-list">{evaluation.violations.map((finding) => <article className="finding-card" key={finding.id}>
        <div className="finding-card-heading"><div><strong>{finding.policy_name}</strong><small>{finding.policy_code} · v{finding.policy_version}</small></div><SeverityBadge severity={finding.severity} /></div>
        <blockquote><mark>{finding.evidence_text}</mark></blockquote>
        {transcriptLoading ? <p className="muted">Loading transcript context…</p> : sourceCall?.transcript ? <EvidenceContext transcript={sourceCall.transcript} start={finding.evidence_start_char} end={finding.evidence_end_char} /> : <p className="transcript-context-unavailable">Source transcript context could not be loaded.</p>}
        <p>{finding.explanation}</p>
        <div className="finding-meta"><span>Chars {finding.evidence_start_char}–{finding.evidence_end_char}</span><span>{finding.detection_source}</span><span>{finding.confidence_score == null ? '—' : `${Math.round(finding.confidence_score * 100)}% confidence`}</span><StatusBadge state={finding.review_status} /></div>
      </article>)}</div> : <EmptyState compact title="No violations recorded" description="This persisted evaluation has no findings." />}
    </div>
  </section>;
}

export default function EvaluationsPage({ tasks, onTrackTask, onRemoveTask, pollError, initialSelection = '' }) {
  const [page, setPage] = useState(1);
  const [evaluationStatus, setEvaluationStatus] = useState('');
  const [riskLevel, setRiskLevel] = useState('');
  const [selectedId, setSelectedId] = useState('');
  const [manualTaskId, setManualTaskId] = useState('');
  const [trackError, setTrackError] = useState('');

  const loadEvaluations = useCallback(() => api.getEvaluations({
    page, page_size: PAGE_SIZE, evaluation_status: evaluationStatus, risk_level: riskLevel,
  }), [page, evaluationStatus, riskLevel]);
  const { data, loading, error, retry } = useApiQuery(loadEvaluations, 'evaluations');
  const loadDetail = useCallback(() => selectedId ? api.getEvaluation(selectedId) : Promise.resolve(null), [selectedId]);
  const { data: selectedEvaluation, loading: detailLoading, error: detailError, retry: retryDetail } = useApiQuery(loadDetail, selectedId);

  useEffect(() => { setSelectedId(initialSelection); }, [initialSelection]);

  function trackTask(event) {
    event.preventDefault();
    const value = manualTaskId.trim();
    setTrackError('');
    if (tasks.some((task) => task.task_id === value)) {
      setTrackError('That task ID is already being monitored.');
      return;
    }
    onTrackTask({ task_id: value, state: 'PENDING' });
    setManualTaskId('');
  }

  return (
    <>
      <PageHeader eyebrow="EVALUATIONS" title="Evaluation activity" description="Review persisted safety outcomes and monitor asynchronous task processing." />
      <section className="panel table-panel evaluation-list">
        <div className="panel-heading panel-heading--row"><div><h2>Evaluation history</h2><p>Persisted attempts with status, risk, and violation counts</p></div></div>
        <div className="filter-toolbar">
          <FilterSelect label="Status" value={evaluationStatus} onChange={(value) => { setEvaluationStatus(value); setPage(1); }} options={[
            { value: '', label: 'All statuses' }, { value: 'pending', label: 'Pending' },
            { value: 'running', label: 'Running' }, { value: 'completed', label: 'Completed' },
            { value: 'failed', label: 'Failed' },
          ]} />
          <FilterSelect label="Risk level" value={riskLevel} onChange={(value) => { setRiskLevel(value); setPage(1); }} options={[
            { value: '', label: 'All risk levels' }, { value: 'critical', label: 'Critical' },
            { value: 'high', label: 'High' }, { value: 'medium', label: 'Medium' },
            { value: 'low', label: 'Low' }, { value: 'none', label: 'None' },
          ]} />
        </div>
        {loading && <LoadingState label="Loading evaluations…" />}
        {error && <ErrorState message={error} onRetry={retry} />}
        {!loading && !error && !data?.items.length && <EmptyState title="No evaluations found" description="There are no persisted evaluations matching these filters." />}
        {!loading && !error && data?.items.length > 0 && <>
          <EvaluationTable evaluations={data.items} onSelect={setSelectedId} />
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} pages={data.pages} onPageChange={setPage} />
        </>}
      </section>

      {selectedId && (detailLoading ? <LoadingState label="Loading evaluation detail…" /> : detailError ? <ErrorState message={detailError} onRetry={retryDetail} /> : selectedEvaluation && <EvaluationDetailPanel evaluation={selectedEvaluation} onClose={() => setSelectedId('')} />)}

      <section className="panel tracked-task-panel">
        <div className="panel-heading panel-heading--row"><div><h2>Task status monitoring</h2><p>Task status is refreshed every 4 seconds until terminal state.</p></div><span className="refresh-indicator"><span />Polling</span></div>
        <form className="track-form track-form--inline" onSubmit={trackTask}>
          <label className="sr-only" htmlFor="task-id">Task ID</label>
          <input id="task-id" value={manualTaskId} onChange={(event) => setManualTaskId(event.target.value)} placeholder="Track another task ID" maxLength={128} required />
          <button className="button button--secondary" type="submit"><Icon name="plus" size={15} />Track task</button>
        </form>
        {trackError && <p className="form-message form-message--danger" role="alert">{trackError}</p>}
        {pollError && <p className="inline-error" role="status">{pollError}</p>}
        <TaskTable tasks={tasks} onRemove={onRemoveTask} onViewEvaluation={setSelectedId} />
      </section>
    </>
  );
}
