import { Search } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { ReviewTable } from '../components/ReviewTable';
import { api } from '../services/api';

export function ReviewExplorerPage({
  products,
  onInspectReview,
  onRetryReview,
  onDeleteReview,
  busyId,
  refreshSignal,
}) {
  const [reviews, setReviews] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [search, setSearch] = useState('');
  const [sentiment, setSentiment] = useState('All');
  const [productName, setProductName] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');
  const [sortBy, setSortBy] = useState('created_at');
  const [sortOrder, setSortOrder] = useState('desc');

  const fetchReviews = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.listReviews({
        search: search.trim() || undefined,
        sentiment,
        product_name: productName,
        status: statusFilter,
        sort_by: sortBy,
        sort_order: sortOrder,
        limit: 100,
      });
      setReviews(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(err.message || 'Could not load reviews.');
    } finally {
      setLoading(false);
    }
  }, [search, sentiment, productName, statusFilter, sortBy, sortOrder]);

  useEffect(() => {
    fetchReviews();
  }, [fetchReviews, refreshSignal]);

  const handleSortChange = (col, dir) => {
    setSortBy(col);
    setSortOrder(dir);
  };

  return (
    <section className="panel" aria-labelledby="explorer-title">
      <div className="panel-header">
        <div>
          <h2 id="explorer-title" className="panel-title">
            All Customer Reviews
          </h2>
          <p className="panel-subtitle tabular-nums">
            Showing {reviews.length} of {total} saved reviews — click View to read the full summary and phrases
          </p>
        </div>
      </div>

      <search style={{ marginBottom: '18px' }}>
        <form
          className="filter-bar"
          onSubmit={(e) => {
            e.preventDefault();
            fetchReviews();
          }}
        >
          <div className="field field-search">
            <label htmlFor="explorer-search">Search reviews or products</label>
            <input
              id="explorer-search"
              type="search"
              className="input"
              value={search}
              placeholder="Find a keyword, product name, or phrase..."
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <div className="field">
            <label htmlFor="explorer-sentiment">Mood</label>
            <select
              id="explorer-sentiment"
              className="select"
              value={sentiment}
              onChange={(e) => setSentiment(e.target.value)}
            >
              <option value="All">All Moods</option>
              <option value="Positive">Positive</option>
              <option value="Negative">Negative</option>
              <option value="Neutral">Neutral</option>
            </select>
          </div>

          <div className="field">
            <label htmlFor="explorer-product">Product</label>
            <select
              id="explorer-product"
              className="select"
              value={productName}
              onChange={(e) => setProductName(e.target.value)}
            >
              <option value="All">All Products</option>
              {products.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </div>

          <div className="field">
            <label htmlFor="explorer-status">Check Status</label>
            <select
              id="explorer-status"
              className="select"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="All">Everything</option>
              <option value="completed">Completed</option>
              <option value="failed">Needs Retry</option>
            </select>
          </div>

          <button type="submit" className="btn">
            <Search size={14} aria-hidden="true" />
            <span>Search</span>
          </button>
        </form>
      </search>

      {error && (
        <div className="alert alert-error" style={{ marginBottom: '14px' }}>
          {error}
        </div>
      )}

      {loading && reviews.length === 0 ? (
        <div className="empty-state">
          <p>Loading reviews...</p>
        </div>
      ) : reviews.length === 0 ? (
        <div className="empty-state">
          <div className="empty-state-icon" aria-hidden="true">
            <Search size={20} />
          </div>
          <h3>No matching reviews found</h3>
          <p>Try clearing your filters or check a few new reviews first.</p>
        </div>
      ) : (
        <ReviewTable
          reviews={reviews}
          caption="Searchable and sortable customer reviews"
          sortBy={sortBy}
          sortOrder={sortOrder}
          onSortChange={handleSortChange}
          onInspect={onInspectReview}
          onRetry={onRetryReview}
          onDelete={onDeleteReview}
          busyId={busyId}
        />
      )}
    </section>
  );
}
