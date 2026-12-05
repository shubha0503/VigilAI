import { useCallback, useEffect, useState } from 'react';
import { api, ApiError } from '../api/client.js';
import EmptyState from '../components/EmptyState.jsx';
import ErrorState from '../components/ErrorState.jsx';
import FilterSelect from '../components/FilterSelect.jsx';
import Icon from '../components/Icon.jsx';
import LoadingState from '../components/LoadingState.jsx';
import PageHeader from '../components/PageHeader.jsx';
import Pagination from '../components/Pagination.jsx';
import SearchField from '../components/SearchField.jsx';
import StatusBadge from '../components/StatusBadge.jsx';
import Toast from '../components/Toast.jsx';
import { useApiQuery } from '../hooks/useApiQuery.js';

const PAGE_SIZE = 20;

export default function CallsPage({ onTaskSubmitted }) {
  const [page, setPage] = useState(1);
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [callStatus, setCallStatus] = useState('');
  const [selectedId, setSelectedId] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState(null);

  const loadCalls = useCallback(
    () => api.getCalls({ page, page_size: PAGE_SIZE, search, call_status: callStatus }),
    [page, search, callStatus],
  );
  const { data, loading, error, retry } = useApiQuery(loadCalls, 'calls');
  const loadDetail = useCallback(
    () => selectedId ? api.getCall(selectedId) : Promise.resolve(null),
    [selectedId],
  );
  const { data: selectedCall, loading: detailLoading, error: detailError, retry: retryDetail } = useApiQuery(loadDetail, selectedId);

  useEffect(() => {
    const timer = window.setTimeout(() => setSearch(searchInput.trim()), 250);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  function updateSearch(value) {
    setSearchInput(value);
    setPage(1);
  }

  async function handleEvaluate() {
    if (!selectedCall) return;
    setSubmitting(true);
    setMessage(null);
    try {
      const result = await api.submitEvaluation(selectedCall.id);
      onTaskSubmitted({
        task_id: result.task_id,
        call_id: result.call_id,
        state: result.state || 'PENDING',
        duplicate: result.duplicate,
      });
      setMessage({ tone: 'success', text: result.duplicate ? `Already queued. Existing task: ${result.task_id}` : `Accepted by the backend. Task ID: ${result.task_id}` });
    } catch (reason) {
      const errorMessage = reason instanceof ApiError
        ? reason.status === 404 ? 'This call no longer exists.'
          : reason.status === 422 ? 'The call ID was rejected by request validation.'
            : reason.status === 503 ? 'The evaluation worker is unavailable. Try again later.'
              : reason.message
        : 'Evaluation could not be submitted.';
      setMessage({ tone: 'danger', text: errorMessage });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <PageHeader eyebrow="CALLS" title="Call monitoring" description="Find stored conversations, inspect transcripts, and submit safety evaluations." />
      <Toast message={message} onDismiss={() => setMessage(null)} />
      <section className="panel table-panel calls-inventory">
        <div className="panel-heading panel-heading--row"><div><h2>Call inventory</h2><p>Search is matched against provider call ID and agent name.</p></div></div>
        <div className="filter-toolbar">
          <SearchField label="Search calls" value={searchInput} onChange={updateSearch} placeholder="Search calls or agents…" />
          <FilterSelect label="Status" value={callStatus} onChange={(value) => { setCallStatus(value); setPage(1); }} options={[
            { value: '', label: 'All statuses' }, { value: 'received', label: 'Received' },
            { value: 'processing', label: 'Processing' }, { value: 'completed', label: 'Completed' },
            { value: 'failed', label: 'Failed' },
          ]} />
        </div>
        {loading && <LoadingState label="Loading calls…" />}
        {error && <ErrorState message={error} onRetry={retry} />}
        {!loading && !error && data?.items.length === 0 && <EmptyState title="No calls found" description="There are no stored calls matching these filters." />}
        {!loading && !error && data?.items.length > 0 && <>
          <div className="table-scroll"><table className="data-table"><caption className="sr-only">Stored calls and evaluation counts</caption><thead><tr><th>Provider call ID</th><th>Agent</th><th>Status</th><th>Started</th><th>Evaluations</th><th /></tr></thead>
            <tbody>{data.items.map((call) => <tr key={call.id} className={selectedId === call.id ? 'selected-row' : ''}>
              <td><code className="id-code">{call.external_call_id}</code></td>
              <td><strong className="table-primary">{call.agent_name}</strong><small className="table-sub">{call.agent_type}</small></td>
              <td><StatusBadge state={call.call_status} /></td>
              <td>{new Date(call.started_at).toLocaleString()}</td>
              <td>{call.evaluation_count}</td>
              <td><button className="text-button" onClick={() => { setSelectedId(call.id); setMessage(null); }}>Review</button></td>
            </tr>)}</tbody>
          </table></div>
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} pages={data.pages} onPageChange={setPage} />
        </>}
      </section>

      {selectedId && <section className="panel call-detail-panel">
        <div className="panel-heading panel-heading--row"><div><p className="eyebrow">CALL DETAIL</p><h2>{selectedCall?.external_call_id || 'Selected call'}</h2></div><button className="icon-button" aria-label="Close call details" onClick={() => setSelectedId('')}><span aria-hidden="true">×</span></button></div>
        {detailLoading && <LoadingState label="Loading transcript…" />}
        {detailError && <ErrorState message={detailError} onRetry={retryDetail} />}
        {selectedCall && <>
          <div className="call-meta"><span><small>Agent</small><strong>{selectedCall.agent_name}</strong></span><span><small>Call status</small><strong>{selectedCall.call_status}</strong></span><span><small>Duration</small><strong>{selectedCall.duration_seconds == null ? '—' : `${selectedCall.duration_seconds}s`}</strong></span></div>
          <div className="transcript-box"><div className="transcript-heading"><strong>Transcript</strong><span>Stored conversation</span></div><p>{selectedCall.transcript}</p></div>
          <div className="detail-actions"><button className="button button--primary" onClick={handleEvaluate} disabled={submitting}><Icon name="evaluations" size={16} />{submitting ? 'Submitting…' : 'Evaluate call'}</button></div>
        </>}
      </section>}
    </>
  );
}
