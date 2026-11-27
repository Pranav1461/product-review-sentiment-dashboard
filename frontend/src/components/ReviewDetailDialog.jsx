import { RotateCcw, Trash2, X } from 'lucide-react';
import { useEffect, useId, useRef } from 'react';
import { SentimentBadge } from './SentimentBadge';

export function ReviewDetailDialog({ review, onClose, onRetry, onDelete, busyId }) {
  const dialogRef = useRef(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (review && !dialog.open) {
      dialog.showModal();
    } else if (!review && dialog.open) {
      dialog.close();
    }
  }, [review]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog || 'closedBy' in HTMLDialogElement.prototype) return undefined;

    let pressedOutside = false;
    const isOutside = (e) => {
      const rect = dialog.getBoundingClientRect();
      return e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom;
    };
    const onPointerDown = (e) => {
      pressedOutside = isOutside(e);
    };
    const onPointerUp = (e) => {
      if (pressedOutside && isOutside(e)) dialog.close();
    };
    dialog.addEventListener('pointerdown', onPointerDown);
    dialog.addEventListener('pointerup', onPointerUp);
    return () => {
      dialog.removeEventListener('pointerdown', onPointerDown);
      dialog.removeEventListener('pointerup', onPointerUp);
    };
  }, []);

  return (
    <dialog
      ref={dialogRef}
      className="app-dialog"
      aria-labelledby={titleId}
      closedby="any"
      onClose={() => {
        if (dialogRef.current) dialogRef.current.returnValue = '';
        onClose();
      }}
    >
      {review && (
        <>
          <div className="dialog-header">
            <div>
              <h1 id={titleId} className="dialog-title">
                {review.product_name}
              </h1>
              <div style={{ fontSize: '12.5px', color: 'var(--ink-muted)', marginTop: '2px' }}>
                {review.product_category || 'General product'}
              </div>
            </div>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => dialogRef.current?.close()}
              aria-label="Close review details"
              autoFocus
            >
              <X size={15} aria-hidden="true" />
              <span>Close</span>
            </button>
          </div>

          <div className="dialog-body">
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '8px' }}>
              <SentimentBadge sentiment={review.sentiment} status={review.status} />
              {review.confidence !== null && review.confidence !== undefined && (
                <span
                  className="chip tabular-nums"
                  title="Rough certainty estimated by the AI model (not a formal statistical probability)"
                >
                  AI certainty: {(review.confidence * 100).toFixed(0)}% (estimate)
                </span>
              )}
              {review.ai_model && (
                <span className="chip">
                  Checked by {review.ai_model}
                </span>
              )}
            </div>

            <div>
              <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--ink-muted)', marginBottom: '6px' }}>
                What the customer wrote
              </div>
              <div
                style={{
                  padding: '13px 15px',
                  background: 'var(--bg-hover)',
                  border: '1px solid var(--border-hairline)',
                  borderRadius: 'var(--radius-md)',
                  whiteSpace: 'pre-wrap',
                }}
              >
                {review.review_text}
              </div>
            </div>

            {review.status === 'failed' ? (
              <div className="alert alert-error">
                <div>
                  <strong>Could not check this review:</strong> {review.error_details || 'Please try again.'}
                </div>
              </div>
            ) : (
              <>
                <div>
                  <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--ink-muted)', marginBottom: '4px' }}>
                    Summary
                  </div>
                  <p style={{ margin: 0, color: 'var(--ink-primary)' }}>
                    {review.explanation || 'No summary available.'}
                  </p>
                </div>

                <div>
                  <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--ink-muted)', marginBottom: '6px' }}>
                    Standout phrases
                  </div>
                  {review.key_phrases?.length ? (
                    <div className="chip-list">
                      {review.key_phrases.map((phrase, idx) => (
                        <span key={idx} className="chip">
                          “{phrase}”
                        </span>
                      ))}
                    </div>
                  ) : (
                    <span style={{ color: 'var(--ink-muted)', fontSize: '13px' }}>None highlighted.</span>
                  )}
                </div>

                <div>
                  <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--ink-muted)', marginBottom: '6px' }}>
                    Topics mentioned
                  </div>
                  {review.aspects?.length ? (
                    <div className="chip-list">
                      {review.aspects.map((item, idx) => (
                        <span key={idx} className="chip">
                          <strong>{item.aspect}:</strong>
                          <SentimentBadge sentiment={item.sentiment} />
                        </span>
                      ))}
                    </div>
                  ) : (
                    <span style={{ color: 'var(--ink-muted)', fontSize: '13px' }}>
                      No specific topics (like price, quality, or delivery) were mentioned.
                    </span>
                  )}
                </div>
              </>
            )}

            <div
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: '10px',
                paddingTop: '12px',
                borderTop: '1px solid var(--border-hairline)',
                fontSize: '12px',
                color: 'var(--ink-muted)',
              }}
            >
              <div>
                Checked on{' '}
                {review.analyzed_at
                  ? new Date(review.analyzed_at).toLocaleString()
                  : new Date(review.created_at).toLocaleString()}
              </div>
              <div style={{ display: 'flex', gap: '8px' }}>
                {onRetry && (
                  <button
                    type="button"
                    className="btn btn-sm"
                    disabled={busyId === review.review_id}
                    onClick={() => onRetry(review.review_id)}
                  >
                    <RotateCcw size={13} aria-hidden="true" />
                    <span>{busyId === review.review_id ? 'Checking...' : 'Check again'}</span>
                  </button>
                )}
                {onDelete && (
                  <button
                    type="button"
                    className="btn btn-sm btn-danger-ghost"
                    disabled={busyId === review.review_id}
                    onClick={() => onDelete(review.review_id)}
                  >
                    <Trash2 size={13} aria-hidden="true" />
                    <span>Remove</span>
                  </button>
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </dialog>
  );
}
