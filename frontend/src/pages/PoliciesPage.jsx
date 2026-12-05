import { useCallback, useState } from 'react';
import { api } from '../api/client.js';
import EmptyState from '../components/EmptyState.jsx';
import ErrorState from '../components/ErrorState.jsx';
import LoadingState from '../components/LoadingState.jsx';
import PageHeader from '../components/PageHeader.jsx';
import Pagination from '../components/Pagination.jsx';
import StatusBadge from '../components/StatusBadge.jsx';
import { useApiQuery } from '../hooks/useApiQuery.js';

const PAGE_SIZE = 20;

export default function PoliciesPage() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [severity, setSeverity] = useState('');
  const [active, setActive] = useState('');
  const [historyCode, setHistoryCode] = useState('');
  const [historyPage, setHistoryPage] = useState(1);
  const [selectedId, setSelectedId] = useState('');
  const loadPolicies = useCallback(() => api.getPolicies({
    page, page_size: PAGE_SIZE, search, category, severity, active,
  }), [page, search, category, severity, active]);
  const { data, loading, error, retry } = useApiQuery(loadPolicies, 'policies');
  const loadHistory = useCallback(() => historyCode
    ? api.getPolicyVersions(historyCode, { page: historyPage, page_size: PAGE_SIZE })
    : Promise.resolve(null), [historyCode, historyPage]);
  const { data: history, loading: historyLoading, error: historyError, retry: retryHistory } = useApiQuery(loadHistory, historyCode);
  const loadDetail = useCallback(() => selectedId ? api.getPolicy(selectedId) : Promise.resolve(null), [selectedId]);
  const { data: selectedPolicy, loading: detailLoading, error: detailError, retry: retryDetail } = useApiQuery(loadDetail, selectedId);

  function changeFilter(setter, value) { setter(value); setPage(1); }

  return (
    <>
      <PageHeader eyebrow="POLICIES" title="Policy library" description="Browse immutable policy versions used by the safety engine." />
      <section className="panel table-panel">
        <div className="panel-heading"><div><h2>Policy versions</h2><p>Each row represents a preserved version; active status comes from the database.</p></div></div>
        <div className="filter-toolbar">
          <label className="search-field"><span className="search-glyph" aria-hidden="true">⌕</span><span className="sr-only">Search policies</span><input value={search} onChange={(event) => changeFilter(setSearch, event.target.value)} placeholder="Search name, code or category…" /></label>
          <label className="category-filter-label"><span className="sr-only">Category</span><input className="category-filter" value={category} onChange={(event) => changeFilter(setCategory, event.target.value)} placeholder="Category" /></label>
          <label className="filter-select"><span>Severity</span><select value={severity} onChange={(event) => changeFilter(setSeverity, event.target.value)}><option value="">All severities</option><option value="critical">Critical</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option><option value="info">Info</option></select></label>
          <label className="filter-select"><span>Status</span><select value={active} onChange={(event) => changeFilter(setActive, event.target.value)}><option value="">All policies</option><option value="true">Active</option><option value="false">Inactive</option></select></label>
        </div>
        {loading && <LoadingState label="Loading policies…" />}
        {error && <ErrorState message={error} onRetry={retry} />}
        {!loading && !error && !data?.items.length && <EmptyState title="No policy versions found" description="There are no policy records matching these filters." />}
        {!loading && !error && data?.items.length > 0 && <>
          <div className="table-scroll"><table className="data-table"><thead><tr><th>Policy name</th><th>Code</th><th>Category</th><th>Severity</th><th>Version</th><th>Status</th><th /></tr></thead>
            <tbody>{data.items.map((policy) => <tr key={policy.id}>
              <td><strong className="table-primary">{policy.policy_name}</strong></td><td><code className="id-code">{policy.policy_code}</code></td><td>{policy.category}</td><td><span className={`severity-label severity-label--${policy.severity}`}>{policy.severity}</span></td><td>v{policy.policy_version}</td><td><StatusBadge state={policy.is_active ? 'active' : 'inactive'} /></td>
              <td><button className="text-button" onClick={() => { setHistoryCode(policy.policy_code); setHistoryPage(1); }}>History</button><button className="text-button" onClick={() => setSelectedId(policy.id)}>Details</button></td>
            </tr>)}</tbody>
          </table></div>
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} pages={data.pages} onPageChange={setPage} />
        </>}
      </section>

      {historyCode && <section className="panel history-panel"><div className="panel-heading panel-heading--row"><div><h2>Version history · {historyCode}</h2><p>Historical policy versions are immutable and retained.</p></div><button className="icon-button" aria-label="Close policy history" onClick={() => setHistoryCode('')}><span aria-hidden="true">×</span></button></div>
        {historyLoading && <LoadingState />}{historyError && <ErrorState message={historyError} onRetry={retryHistory} />}
        {history?.items.length > 0 && <><div className="table-scroll"><table className="data-table"><thead><tr><th>Version</th><th>Severity</th><th>Category</th><th>Status</th><th>Created</th></tr></thead><tbody>{history.items.map((version) => <tr key={version.id}><td>v{version.policy_version}</td><td>{version.severity}</td><td>{version.category}</td><td><StatusBadge state={version.is_active ? 'active' : 'inactive'} /></td><td>{new Date(version.created_at).toLocaleString()}</td></tr>)}</tbody></table></div><Pagination page={history.page} pageSize={history.page_size} total={history.total} pages={history.pages} onPageChange={setHistoryPage} /></>}
      </section>}

      {selectedId && <section className="panel policy-detail-panel"><div className="panel-heading panel-heading--row"><div><p className="eyebrow">POLICY DEFINITION</p><h2>{selectedPolicy?.policy_name || 'Policy detail'}</h2></div><button className="icon-button" aria-label="Close policy detail" onClick={() => setSelectedId('')}><span aria-hidden="true">×</span></button></div>{detailLoading && <LoadingState />}{detailError && <ErrorState message={detailError} onRetry={retryDetail} />}{selectedPolicy && <><div className="policy-detail-meta"><span>{selectedPolicy.policy_code}</span><span>v{selectedPolicy.policy_version}</span><span>{selectedPolicy.category}</span><StatusBadge state={selectedPolicy.is_active ? 'active' : 'inactive'} /></div><p className="policy-description">{selectedPolicy.description || 'No description.'}</p><pre className="policy-definition">{JSON.stringify(selectedPolicy.policy_definition, null, 2)}</pre></>}</section>}
    </>
  );
}
