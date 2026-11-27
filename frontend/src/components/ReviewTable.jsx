import { ArrowDown, ArrowUp, ArrowUpDown, Eye, RotateCcw, Trash2 } from 'lucide-react';
import { useId, useState } from 'react';
import { SentimentBadge } from './SentimentBadge';

function SortIcon({ active, direction }) {
  if (!active) return <ArrowUpDown size={13} aria-hidden="true" />;
  return direction === 'ascending' ? (
    <ArrowUp size={13} aria-hidden="true" />
  ) : (
    <ArrowDown size={13} aria-hidden="true" />
  );
}

export function ReviewTable({
  reviews,
  caption = 'Checked product reviews',
  sortBy = 'created_at',
  sortOrder = 'desc',
  onSortChange,
  onInspect,
  onRetry,
  onDelete,
  busyId = null,
}) {
  const captionId = useId();
  const [liveMsg, setLiveMsg] = useState('');

  const handleSortClick = (columnKey, label) => {
    if (!onSortChange) return;
    const nextOrder = sortBy === columnKey && sortOrder === 'asc' ? 'desc' : 'asc';
    const dirLabel = nextOrder === 'asc' ? 'ascending' : 'descending';
    setLiveMsg(`Sorted by ${label}, ${dirLabel}, ${reviews.length} rows`);
    onSortChange(columnKey, nextOrder);
  };

  const ariaSortFor = (col) => {
    if (sortBy !== col) return undefined;
    return sortOrder === 'asc' ? 'ascending' : 'descending';
  };

  return (
    <>
      <div className="visually-hidden" role="status">
        {liveMsg}
      </div>

      <div tabIndex={0} role="region" aria-labelledby={captionId} className="table-wrapper">
        <table className="data-table">
          <caption id={captionId}>{caption}</caption>
          <thead>
            <tr>
              <th scope="col" aria-sort={ariaSortFor('product_name')}>
                {onSortChange ? (
                  <button
                    type="button"
                    className="sort-btn"
                    onClick={() => handleSortClick('product_name', 'Product')}
                  >
                    <span>Product</span>
                    <SortIcon active={sortBy === 'product_name'} direction={ariaSortFor('product_name')} />
                  </button>
                ) : (
                  'Product'
                )}
              </th>
              <th scope="col">Customer Review</th>
              <th scope="col" aria-sort={ariaSortFor('sentiment')}>
                {onSortChange ? (
                  <button
                    type="button"
                    className="sort-btn"
                    onClick={() => handleSortClick('sentiment', 'Sentiment')}
                  >
                    <span>Mood</span>
                    <SortIcon active={sortBy === 'sentiment'} direction={ariaSortFor('sentiment')} />
                  </button>
                ) : (
                  'Mood'
                )}
              </th>
              <th scope="col" aria-sort={ariaSortFor('confidence')}>
                {onSortChange ? (
                  <button
                    type="button"
                    className="sort-btn"
                    onClick={() => handleSortClick('confidence', 'Certainty')}
                  >
                    <span>Certainty</span>
                    <SortIcon active={sortBy === 'confidence'} direction={ariaSortFor('confidence')} />
                  </button>
                ) : (
                  'Certainty'
                )}
              </th>
              <th scope="col">Summary</th>
              <th scope="col" aria-sort={ariaSortFor('created_at')}>
                {onSortChange ? (
                  <button
                    type="button"
                    className="sort-btn"
                    onClick={() => handleSortClick('created_at', 'Date')}
                  >
                    <span>Checked</span>
                    <SortIcon active={sortBy === 'created_at'} direction={ariaSortFor('created_at')} />
                  </button>
                ) : (
                  'Checked'
                )}
              </th>
              <th scope="col">Actions</th>
            </tr>
          </thead>
          <tbody>
            {reviews.map((rev) => {
              const timestamp = rev.analyzed_at || rev.created_at;
              return (
                <tr key={rev.review_id}>
                  <td data-label="Product">
                    <div style={{ fontWeight: 600 }}>{rev.product_name}</div>
                    {rev.product_category && (
                      <div style={{ fontSize: '12px', color: 'var(--ink-muted)' }}>{rev.product_category}</div>
                    )}
                  </td>
                  <td data-label="Customer Review">
                    <div className="review-snippet" title={rev.review_text}>
                      {rev.review_text}
                    </div>
                  </td>
                  <td data-label="Mood">
                    <SentimentBadge sentiment={rev.sentiment} status={rev.status} />
                  </td>
                  <td data-label="Certainty" className="tabular-nums">
                    {rev.confidence !== null && rev.confidence !== undefined
                      ? `${(rev.confidence * 100).toFixed(0)}%`
                      : '—'}
                  </td>
                  <td data-label="Summary">
                    <div className="explanation-snippet">
                      {rev.status === 'failed'
                        ? rev.error_details || 'Could not be checked'
                        : rev.explanation || '—'}
                    </div>
                  </td>
                  <td data-label="Checked" className="tabular-nums" style={{ whiteSpace: 'nowrap', fontSize: '12px', color: 'var(--ink-muted)' }}>
                    {timestamp ? new Date(timestamp).toLocaleDateString() : '—'}
                  </td>
                  <td data-label="Actions">
                    <div style={{ display: 'flex', gap: '4px', alignItems: 'center' }}>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => onInspect(rev)}
                        aria-label={`View details for ${rev.product_name}`}
                      >
                        <Eye size={13} aria-hidden="true" />
                        <span>View</span>
                      </button>
                      {rev.status === 'failed' && onRetry && (
                        <button
                          type="button"
                          className="btn btn-sm"
                          disabled={busyId === rev.review_id}
                          onClick={() => onRetry(rev.review_id)}
                          aria-label={`Try again for ${rev.product_name}`}
                        >
                          <RotateCcw size={13} aria-hidden="true" />
                        </button>
                      )}
                      {onDelete && (
                        <button
                          type="button"
                          className="btn btn-danger-ghost"
                          disabled={busyId === rev.review_id}
                          onClick={() => onDelete(rev.review_id)}
                          aria-label={`Remove review for ${rev.product_name}`}
                        >
                          <Trash2 size={13} aria-hidden="true" />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
