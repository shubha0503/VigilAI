import { useCallback, useState } from 'react';
import { api } from '../api/client.js';
import EmptyState from '../components/EmptyState.jsx';
import ErrorState from '../components/ErrorState.jsx';
import LoadingState from '../components/LoadingState.jsx';
import PageHeader from '../components/PageHeader.jsx';
import Pagination from '../components/Pagination.jsx';
import StatusBadge from '../components/StatusBadge.jsx';
import ViolationList from '../components/ViolationList.jsx';
import { useApiQuery } from '../hooks/useApiQuery.js';

const PAGE_SIZE = 20;

export default function ViolationsPage() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [severity, setSeverity] = useState('');
  const [category, setCategory] = useState('');
  const [reviewStatus, setReviewStatus] = useState('');
  const [selectedId, setSelectedId] = useState('');

  const loadViolations = useCallback(() => api.getViolations({
    page, page_size: PAGE_SIZE, search, severity, category, review_status: reviewStatus,
  }), [page, search, severity, category, reviewStatus]);
  const { data, loading, error, retry } = useApiQuery(loadViolations, 'violations');
  const loadDetail = useCallback(() => selectedId ? api.getViolation(selectedId) : Promise.resolve(null), [selectedId]);
  const { data: detail, loading: detailLoading, error: detailError, retry: retryDetail } = useApiQuery(loadDetail, selectedId);

  function changeFilter(setter, value) { setter(value); setPage(1); }

  return (
    <>
      <PageHeader eyebrow="VIOLATIONS" title="Violation explorer" description="Investigate policy findings with exact source evidence and review context." />
      <section className="panel table-panel">
        <div className="panel-heading"><div><h2>Evidence-backed findings</h2><p>Filter by policy, evidence, severity, category, and review state.</p></div></div>
        <div className="filter-toolbar filter-toolbar--multi">
          <label className="search-field"><span className="search-glyph" aria-hidden="true">⌕</span><span className="sr-only">Search violations</span><input value={search} onChange={(event) => changeFilter(setSearch, event.target.value)} placeholder="Search policy, evidence or call…" /></label>
          <label className="filter-select"><span>Severity</span><select value={severity} onChange={(event) => changeFilter(setSeverity, event.target.value)}><option value="">All severities</option><option value="critical">Critical</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option><option value="info">Info</option></select></label>
          <label className="filter-select"><span>Review</span><select value={reviewStatus} onChange={(event) => changeFilter(setReviewStatus, event.target.value)}><option value="">All reviews</option><option value="pending">Pending</option><option value="confirmed">Confirmed</option><option value="dismissed">Dismissed</option></select></label>
          <input className="category-filter" aria-label="Filter by category" placeholder="Category" value={category} onChange={(event) => changeFilter(setCategory, event.target.value)} />
        </div>
        {loading && <LoadingState label="Loading violations…" />}
        {error && <ErrorState message={error} onRetry={retry} />}
        {!loading && !error && !data?.items.length && <EmptyState title="No violations found" description="No persisted findings match these filters." />}
        {!loading && !error && data?.items.length > 0 && <>
          <ViolationList violations={data.items} onSelect={(violation) => setSelectedId(violation.id)} />
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} pages={data.pages} onPageChange={setPage} />
        </>}
      </section>

      {selectedId && <section className="panel violation-detail-panel">
        {detailLoading && <LoadingState label="Loading violation detail…" />}
        {detailError && <ErrorState message={detailError} onRetry={retryDetail} />}
        {detail && <>
          <div className="panel-heading panel-heading--row"><div><p className="eyebrow">VIOLATION DETAIL</p><h2>{detail.policy_name} <span className={`severity-label severity-label--${detail.severity}`}>{detail.severity}</span></h2></div><button className="icon-button" aria-label="Close violation detail" onClick={() => setSelectedId('')}><span aria-hidden="true">×</span></button></div>
          <div className="violation-detail-grid"><div><small>Policy version</small><strong>{detail.policy_code} · v{detail.policy_version}</strong></div><div><small>Category</small><strong>{detail.violation_category}</strong></div><div><small>Confidence</small><strong>{detail.confidence_score == null ? '—' : `${Math.round(detail.confidence_score * 100)}%`}</strong></div><div><small>Detection source</small><strong>{detail.detection_source}</strong></div><div><small>Review status</small><StatusBadge state={detail.review_status} /></div><div><small>Call</small><strong>{detail.external_call_id}</strong></div></div>
          <div className="detail-section"><h3>Supporting transcript evidence</h3><blockquote className="evidence-quote">{detail.evidence_text}</blockquote><p className="evidence-offset">Exact transcript characters {detail.evidence_start_char}–{detail.evidence_end_char}</p><p className="finding-explanation">{detail.explanation}</p></div>
        </>}
      </section>}
    </>
  );
}
