import { History } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { ReviewTable } from '../components/ReviewTable';
import { api } from '../services/api';

export function AnalysisHistoryPage({
  onInspectReview,
  onRetryReview,
  onDeleteReview,
  busyId,
  refreshSignal,
}) {
  const [batches, setBatches] = useState([]);
  const [reviews, setReviews] = useState([]);
  const [error, setError] = useState(null);

  const loadHistory = useCallback(async () => {
    setError(null);
    try {
      const [batchData, reviewData] = await Promise.all([
        api.listBatches({ limit: 30 }),
        api.listReviews({ limit: 50, sort_by: 'created_at', sort_order: 'desc' }),
      ]);
      setBatches(batchData.items || []);
      setReviews(reviewData.items || []);
    } catch (err) {
      setError(err.message || 'Could not load your past uploads.');
    }
  }, []);

  useEffect(() => {
    loadHistory();
  }, [loadHistory, refreshSignal]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      {error && <div className="alert alert-error">{error}</div>}

      <section className="panel" aria-labelledby="history-batches-title">
        <div className="panel-header">
          <div>
            <h2 id="history-batches-title" className="panel-title">
              Past Bulk & CSV Imports
            </h2>
            <p className="panel-subtitle">A record of every multi-review paste and spreadsheet upload</p>
          </div>
        </div>

        {batches.length === 0 ? (
          <div className="empty-state">
            <div className="empty-state-icon" aria-hidden="true">
              <History size={20} />
            </div>
            <h3>No bulk imports yet</h3>
            <p>When you upload a CSV file or check several reviews together, a summary will appear here.</p>
          </div>
        ) : (
          <div tabIndex={0} role="region" aria-label="Import history table" className="table-wrapper">
            <table className="data-table">
              <caption>Past bulk and spreadsheet imports</caption>
              <thead>
                <tr>
                  <th scope="col">Source</th>
                  <th scope="col">Reviews</th>
                  <th scope="col">Completed</th>
                  <th scope="col">Failed</th>
                  <th scope="col">Reused</th>
                  <th scope="col">Outcome</th>
                  <th scope="col">AI Used</th>
                  <th scope="col">Date</th>
                </tr>
              </thead>
              <tbody>
                {batches.map((b) => (
                  <tr key={b.batch_id}>
                    <td data-label="Source" style={{ fontWeight: 600 }}>
                      {b.source_type === 'csv' ? `Spreadsheet (${b.filename || 'CSV'})` : 'Pasted Batch'}
                    </td>
                    <td data-label="Reviews" className="tabular-nums">
                      {b.total_submitted}
                    </td>
                    <td data-label="Completed" className="tabular-nums" style={{ color: 'var(--pos-ink)' }}>
                      {b.success_count}
                    </td>
                    <td data-label="Failed" className="tabular-nums" style={{ color: b.failed_count ? 'var(--neg-ink)' : 'inherit' }}>
                      {b.failed_count}
                    </td>
                    <td data-label="Reused" className="tabular-nums">
                      {b.deduplicated_count}
                    </td>
                    <td data-label="Outcome" style={{ textTransform: 'capitalize' }}>
                      {b.status}
                    </td>
                    <td data-label="AI Used" style={{ fontSize: '12.5px' }}>
                      {b.ai_model}
                    </td>
                    <td data-label="Date" className="tabular-nums" style={{ fontSize: '12px', color: 'var(--ink-muted)' }}>
                      {new Date(b.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="panel" aria-labelledby="history-reviews-title">
        <div className="panel-header">
          <div>
            <h2 id="history-reviews-title" className="panel-title">
              Saved Review History
            </h2>
            <p className="panel-subtitle">All checked reviews stay saved here even if you close or restart the app</p>
          </div>
        </div>

        {reviews.length === 0 ? (
          <div className="empty-state">
            <h3>No saved reviews yet</h3>
            <p>Reviews you check will automatically be saved here.</p>
          </div>
        ) : (
          <ReviewTable
            reviews={reviews}
            caption="Saved customer review history"
            onInspect={onInspectReview}
            onRetry={onRetryReview}
            onDelete={onDeleteReview}
            busyId={busyId}
          />
        )}
      </section>
    </div>
  );
}
