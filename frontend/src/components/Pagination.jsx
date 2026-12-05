export default function Pagination({ page, pageSize, total, pages, onPageChange }) {
  return (
    <div className="pagination" aria-label="Pagination">
      <span>{total ? `${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, total)} of ${total}` : '0 records'}</span>
      <div>
        <button className="button button--secondary" onClick={() => onPageChange(page - 1)} disabled={page <= 1}>Previous</button>
        <span className="pagination-page">Page {pages ? page : 0} of {pages}</span>
        <button className="button button--secondary" onClick={() => onPageChange(page + 1)} disabled={!pages || page >= pages}>Next</button>
      </div>
    </div>
  );
}
