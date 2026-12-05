import { useCallback, useEffect, useState } from 'react';
import { api } from '../api/client.js';
import EmptyState from '../components/EmptyState.jsx';
import ErrorState from '../components/ErrorState.jsx';
import EvidenceContext from '../components/EvidenceContext.jsx';
import FilterSelect from '../components/FilterSelect.jsx';
import LoadingState from '../components/LoadingState.jsx';
import PageHeader from '../components/PageHeader.jsx';
import Pagination from '../components/Pagination.jsx';
import SearchField from '../components/SearchField.jsx';
import SeverityBadge from '../components/SeverityBadge.jsx';
import StatusBadge from '../components/StatusBadge.jsx';
import ViolationList from '../components/ViolationList.jsx';
import { useApiQuery } from '../hooks/useApiQuery.js';

const PAGE_SIZE = 20;

export default function ViolationsPage({ initialSelection = '' }) {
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
  const loadCall = useCallback(
    () => detail?.call_id ? api.getCall(detail.call_id) : Promise.resolve(null),
    [detail?.call_id],
  );
  const { data: sourceCall, loading: transcriptLoading } = useApiQuery(loadCall, detail?.call_id);

  useEffect(() => { setSelectedId(initialSelection); }, [initialSelection]);

  function changeFilter(setter, value) { setter(value); setPage(1); }

  return (
    <>
      <PageHeader eyebrow="VIOLATIONS" title="Violation explorer" description="Investigate policy findings with exact source evidence and review context." />
      <section className="panel table-panel">
        <div className="panel-heading"><div><h2>Evidence-backed findings</h2><p>Filter by policy, evidence, severity, category, and review state.</p></div></div>
        <div className="filter-toolbar filter-toolbar--multi">
          <SearchField label="Search violations" value={search} onChange={(value) => changeFilter(setSearch, value)} placeholder="Search policy, evidence or call…" />
          <FilterSelect label="Severity" value={severity} onChange={(value) => changeFilter(setSeverity, value)} options={[
            { value: '', label: 'All severities' }, { value: 'critical', label: 'Critical' },
            { value: 'high', label: 'High' }, { value: 'medium', label: 'Medium' },
            { value: 'low', label: 'Low' }, { value: 'info', label: 'Info' },
          ]} />
          <FilterSelect label="Review" value={reviewStatus} onChange={(value) => changeFilter(setReviewStatus, value)} options={[
            { value: '', label: 'All reviews' }, { value: 'pending', label: 'Pending' },
            { value: 'confirmed', label: 'Confirmed' }, { value: 'dismissed', label: 'Dismissed' },
          ]} />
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
          <div className="panel-heading panel-heading--row"><div><p className="eyebrow">VIOLATION DETAIL</p><h2>{detail.policy_name} <SeverityBadge severity={detail.severity} /></h2></div><button className="icon-button" aria-label="Close violation detail" onClick={() => setSelectedId('')}><span aria-hidden="true">×</span></button></div>
          <div className="violation-detail-grid"><div><small>Policy version</small><strong>{detail.policy_code} · v{detail.policy_version}</strong></div><div><small>Category</small><strong>{detail.violation_category}</strong></div><div><small>Confidence</small><strong>{detail.confidence_score == null ? '—' : `${Math.round(detail.confidence_score * 100)}%`}</strong></div><div><small>Detection source</small><strong>{detail.detection_source}</strong></div><div><small>Review status</small><StatusBadge state={detail.review_status} /></div><div><small>Call</small><strong>{detail.external_call_id}</strong></div></div>
          <div className="detail-section"><h3>Supporting transcript evidence</h3><blockquote className="evidence-quote"><mark>{detail.evidence_text}</mark></blockquote><p className="evidence-offset">Exact transcript characters {detail.evidence_start_char}–{detail.evidence_end_char}</p><p className="finding-explanation">{detail.explanation}</p>
            <h3 className="transcript-context-title">Transcript context</h3>
            {transcriptLoading ? <LoadingState label="Loading source transcript…" /> : sourceCall?.transcript ? <EvidenceContext transcript={sourceCall.transcript} start={detail.evidence_start_char} end={detail.evidence_end_char} /> : <p className="transcript-context-unavailable">Transcript context could not be loaded. The exact evidence snippet above remains available.</p>}
          </div>
        </>}
      </section>}
    </>
  );
}
