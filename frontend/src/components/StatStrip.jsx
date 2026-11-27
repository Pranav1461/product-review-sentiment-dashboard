import { MessageSquareText, MinusCircle, ThumbsDown, ThumbsUp } from 'lucide-react';

export function StatStrip({ summary }) {
  const completed = summary?.completed_reviews ?? 0;
  const positive = summary?.positive_count ?? 0;
  const negative = summary?.negative_count ?? 0;
  const neutral = summary?.neutral_count ?? 0;

  return (
    <section aria-label="Review summary numbers" className="kpi-strip">
      <div className="kpi-cell">
        <div className="kpi-label">
          <span>Reviews Checked</span>
          <span className="kpi-icon-box" aria-hidden="true">
            <MessageSquareText size={15} />
          </span>
        </div>
        <div className="kpi-value-row">
          <div className="kpi-value tabular-nums">{completed.toLocaleString()}</div>
        </div>
        <div className="kpi-meta tabular-nums">
          Across {summary?.distinct_products ?? 0} {summary?.distinct_products === 1 ? 'product' : 'products'}
          {summary?.failed_reviews ? ` · ${summary.failed_reviews} need retry` : ''}
        </div>
      </div>

      <div className="kpi-cell">
        <div className="kpi-label">
          <span>Positive Reviews</span>
          <span className="kpi-icon-box" style={{ background: 'var(--pos-bg)', color: 'var(--pos-ink)' }} aria-hidden="true">
            <ThumbsUp size={14} />
          </span>
        </div>
        <div className="kpi-value-row">
          <div className="kpi-value tabular-nums">{positive.toLocaleString()}</div>
          <span
            className="kpi-share-pill tabular-nums"
            style={{ background: 'var(--pos-bg)', color: 'var(--pos-ink)' }}
          >
            {(summary?.positive_percentage ?? 0).toFixed(1)}%
          </span>
        </div>
        <div className="kpi-meta">Happy & satisfied customers</div>
      </div>

      <div className="kpi-cell">
        <div className="kpi-label">
          <span>Negative Reviews</span>
          <span className="kpi-icon-box" style={{ background: 'var(--neg-bg)', color: 'var(--neg-ink)' }} aria-hidden="true">
            <ThumbsDown size={14} />
          </span>
        </div>
        <div className="kpi-value-row">
          <div className="kpi-value tabular-nums">{negative.toLocaleString()}</div>
          <span
            className="kpi-share-pill tabular-nums"
            style={{ background: 'var(--neg-bg)', color: 'var(--neg-ink)' }}
          >
            {(summary?.negative_percentage ?? 0).toFixed(1)}%
          </span>
        </div>
        <div className="kpi-meta">Complaints or issues raised</div>
      </div>

      <div className="kpi-cell">
        <div className="kpi-label">
          <span>Neutral Reviews</span>
          <span className="kpi-icon-box" style={{ background: 'var(--neu-bg)', color: 'var(--neu-ink)' }} aria-hidden="true">
            <MinusCircle size={14} />
          </span>
        </div>
        <div className="kpi-value-row">
          <div className="kpi-value tabular-nums">{neutral.toLocaleString()}</div>
          <span
            className="kpi-share-pill tabular-nums"
            style={{ background: 'var(--neu-bg)', color: 'var(--neu-ink)' }}
          >
            {(summary?.neutral_percentage ?? 0).toFixed(1)}%
          </span>
        </div>
        <div className="kpi-meta">Factual or evenly balanced</div>
      </div>
    </section>
  );
}
