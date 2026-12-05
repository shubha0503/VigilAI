export default function Pagination({ page, pageSize, total, pages, onPageChange }) {
  return (
    <nav className="pagination" aria-label="Pagination">
      <span>{total ? `${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, total)} of ${total}` : '0 records'}</span>
      <div>
        <button className="button button--secondary" type="button" onClick={() => onPageChange(page - 1)} disabled={page <= 1}>Previous</button>
        <span className="pagination-page" aria-live="polite">Page {pages ? page : 0} of {pages}</span>
        <button className="button button--secondary" type="button" onClick={() => onPageChange(page + 1)} disabled={!pages || page >= pages}>Next</button>
      </div>
    </nav>
  );
}
