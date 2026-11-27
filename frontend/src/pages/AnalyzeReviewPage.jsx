import { AlertCircle, CheckCircle2, Loader2, RotateCcw, Send, Sparkles } from 'lucide-react';
import { useId, useState } from 'react';
import { SentimentBadge } from '../components/SentimentBadge';
import { api } from '../services/api';

const SAMPLE_EXAMPLES = [
  {
    label: 'Sarcastic complaint',
    productName: 'AeroSound Pro Headphones',
    category: 'Audio',
    text: 'Oh wonderful, the left earcup stopped working after 4 days. Support told me to pay return shipping. Best purchase ever 🙄',
  },
  {
    label: 'Mixed feelings',
    productName: 'BrewMaster Espresso Mini',
    category: 'Kitchen',
    text: 'Decent crema for the price point and setup took five minutes. Water tank is small so I refill daily, still happy overall.',
  },
  {
    label: 'Quiet praise',
    productName: 'VoltCharge 65W GaN Adapter',
    category: 'Accessories',
    text: 'Not bad at all! Charges my laptop and phone together without overheating.',
  },
];

export function AnalyzeReviewPage({ onAnalysisComplete, maxLength = 5000 }) {
  const [productName, setProductName] = useState('');
  const [productCategory, setProductCategory] = useState('');
  const [reviewText, setReviewText] = useState('');
  const [forceReanalyze, setForceReanalyze] = useState(false);

  const [touched, setTouched] = useState({ productName: false, reviewText: false });
  const [submitAttempted, setSubmitAttempted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  const productErrId = useId();
  const reviewErrId = useId();
  const reviewHintId = useId();

  const productTrimmed = productName.trim();
  const reviewTrimmed = reviewText.trim();

  const productInvalid = (touched.productName || submitAttempted) && !productTrimmed;
  const reviewEmptyInvalid = (touched.reviewText || submitAttempted) && !reviewTrimmed;
  const reviewLengthInvalid = reviewTrimmed.length > maxLength;
  const reviewInvalid = reviewEmptyInvalid || reviewLengthInvalid;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitAttempted(true);
    setError(null);

    if (!productTrimmed || !reviewTrimmed || reviewTrimmed.length > maxLength) {
      return;
    }

    setSubmitting(true);
    try {
      const data = await api.analyzeSingle({
        product_name: productTrimmed,
        product_category: productCategory.trim() || null,
        review_text: reviewTrimmed,
        force_reanalyze: forceReanalyze,
      });
      setResult(data);
      onAnalysisComplete?.();
    } catch (err) {
      setError(err.message || 'Could not check this review right now.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetryResult = async () => {
    if (!result?.review_id) return;
    setSubmitting(true);
    setError(null);
    try {
      const updated = await api.retryReview(result.review_id);
      setResult(updated);
      onAnalysisComplete?.();
    } catch (err) {
      setError(err.message || 'Trying again failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const applySample = (sample) => {
    setProductName(sample.productName);
    setProductCategory(sample.category);
    setReviewText(sample.text);
    setError(null);
  };

  return (
    <div className="grid-asymmetric">
      <section className="panel" aria-labelledby="single-analyze-title">
        <div className="panel-header">
          <div>
            <h2 id="single-analyze-title" className="panel-title">
              Check a Customer Review
            </h2>
            <p className="panel-subtitle">
              Paste a review to see whether it is positive, negative, or neutral—and why.
            </p>
          </div>
        </div>

        <div style={{ marginBottom: '16px' }}>
          <div style={{ fontSize: '12px', color: 'var(--ink-muted)', marginBottom: '6px' }}>
            Try an example:
          </div>
          <div className="chip-list">
            {SAMPLE_EXAMPLES.map((ex) => (
              <button key={ex.label} type="button" className="btn btn-sm" onClick={() => applySample(ex)}>
                {ex.label}
              </button>
            ))}
          </div>
        </div>

        <form className="form-stack" onSubmit={handleSubmit} noValidate>
          <div className="field-row">
            <div className="field">
              <label htmlFor="single-product-name">
                Product Name <span aria-hidden="true">*</span>
              </label>
              <input
                id="single-product-name"
                name="product_name"
                type="text"
                className={`input ${productInvalid ? 'user-invalid-fallback' : ''}`}
                value={productName}
                maxLength={160}
                required
                aria-invalid={productInvalid ? 'true' : 'false'}
                aria-describedby={productInvalid ? productErrId : undefined}
                placeholder="e.g., AeroSound Pro Headphones"
                onBlur={() => setTouched((t) => ({ ...t, productName: true }))}
                onChange={(e) => setProductName(e.target.value)}
              />
              {productInvalid && (
                <div id={productErrId} className="error-text">
                  <AlertCircle size={13} aria-hidden="true" />
                  <span>Please enter the product name.</span>
                </div>
              )}
            </div>

            <div className="field">
              <label htmlFor="single-product-category">Category (optional)</label>
              <input
                id="single-product-category"
                name="product_category"
                type="text"
                className="input"
                value={productCategory}
                maxLength={100}
                placeholder="e.g., Audio, Kitchen, Home"
                onChange={(e) => setProductCategory(e.target.value)}
              />
            </div>
          </div>

          <div className="field">
            <label htmlFor="single-review-text">
              Customer Review <span aria-hidden="true">*</span>
            </label>
            <span id={reviewHintId} className="field-hint">
              Understands sarcasm, mixed praise and complaints, emojis, and multiple languages.
            </span>
            <textarea
              id="single-review-text"
              name="review_text"
              className={`textarea ${reviewInvalid ? 'user-invalid-fallback' : ''}`}
              value={reviewText}
              required
              aria-invalid={reviewInvalid ? 'true' : 'false'}
              aria-describedby={reviewInvalid ? `${reviewHintId} ${reviewErrId}` : reviewHintId}
              placeholder="Paste or type what the customer wrote..."
              onBlur={() => setTouched((t) => ({ ...t, reviewText: true }))}
              onChange={(e) => setReviewText(e.target.value)}
            />
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                {reviewEmptyInvalid && (
                  <div id={reviewErrId} className="error-text">
                    <AlertCircle size={13} aria-hidden="true" />
                    <span>Please enter the customer’s review text.</span>
                  </div>
                )}
                {reviewLengthInvalid && (
                  <div id={reviewErrId} className="error-text">
                    <AlertCircle size={13} aria-hidden="true" />
                    <span>Please shorten this review to under {maxLength.toLocaleString()} characters.</span>
                  </div>
                )}
              </div>
              <span className="field-hint tabular-nums">
                {reviewText.length.toLocaleString()} / {maxLength.toLocaleString()}
              </span>
            </div>
          </div>

          <label style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', fontSize: '13px', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={forceReanalyze}
              onChange={(e) => setForceReanalyze(e.target.checked)}
            />
            <span>Run a fresh check even if this exact review was checked before</span>
          </label>

          {error && (
            <div className="alert alert-error" role="alert">
              <AlertCircle size={16} aria-hidden="true" style={{ flexShrink: 0, marginTop: '2px' }} />
              <div>{error}</div>
            </div>
          )}

          <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? (
                <>
                  <Loader2 size={15} aria-hidden="true" />
                  <span>Checking review...</span>
                </>
              ) : (
                <>
                  <Send size={15} aria-hidden="true" />
                  <span>Check Review</span>
                </>
              )}
            </button>
            <button
              type="button"
              className="btn"
              disabled={submitting}
              onClick={() => {
                setProductName('');
                setProductCategory('');
                setReviewText('');
                setTouched({ productName: false, reviewText: false });
                setSubmitAttempted(false);
                setError(null);
              }}
            >
              Clear
            </button>
          </div>
        </form>
      </section>

      <section className="panel" aria-labelledby="single-result-title">
        <div className="panel-header">
          <div>
            <h2 id="single-result-title" className="panel-title">
              Result
            </h2>
            <p className="panel-subtitle">Customer mood, summary, and highlighted topics</p>
          </div>
        </div>

        {!result ? (
          <div className="empty-state">
            <div className="empty-state-icon" aria-hidden="true">
              <Sparkles size={20} />
            </div>
            <h3>Waiting for a review</h3>
            <p>
              Fill in the product and review on the left, then click Check Review to see the rating and key takeaways.
            </p>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '8px' }}>
              <SentimentBadge sentiment={result.sentiment} status={result.status} />
              {result.confidence !== null && result.confidence !== undefined && (
                <span
                  className="chip tabular-nums"
                  title="Rough certainty estimated by the AI model (not a formal statistical probability)"
                >
                  AI certainty: {(result.confidence * 100).toFixed(0)}% (estimate)
                </span>
              )}
              {result.deduplicated && (
                <span className="chip">
                  <CheckCircle2 size={12} aria-hidden="true" />
                  Loaded saved result
                </span>
              )}
            </div>

            {result.status === 'failed' ? (
              <div className="alert alert-error">
                <div style={{ flex: 1 }}>
                  <strong>Could not check this review:</strong> {result.error_details}
                </div>
                <button type="button" className="btn btn-sm" onClick={handleRetryResult} disabled={submitting}>
                  <RotateCcw size={13} aria-hidden="true" />
                  <span>Try again</span>
                </button>
              </div>
            ) : (
              <>
                <div>
                  <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--ink-muted)', marginBottom: '4px' }}>
                    Why it was rated this way
                  </div>
                  <p style={{ margin: 0 }}>{result.explanation}</p>
                </div>

                <div>
                  <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--ink-muted)', marginBottom: '6px' }}>
                    Standout phrases
                  </div>
                  {result.key_phrases?.length ? (
                    <div className="chip-list">
                      {result.key_phrases.map((phrase, idx) => (
                        <span key={idx} className="chip">
                          “{phrase}”
                        </span>
                      ))}
                    </div>
                  ) : (
                    <span style={{ color: 'var(--ink-muted)' }}>None highlighted</span>
                  )}
                </div>

                <div>
                  <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--ink-muted)', marginBottom: '6px' }}>
                    Topics mentioned
                  </div>
                  {result.aspects?.length ? (
                    <div className="chip-list">
                      {result.aspects.map((asp, idx) => (
                        <span key={idx} className="chip">
                          <strong>{asp.aspect}:</strong>
                          <SentimentBadge sentiment={asp.sentiment} />
                        </span>
                      ))}
                    </div>
                  ) : (
                    <span style={{ color: 'var(--ink-muted)' }}>
                      No specific topics (like price or shipping) were mentioned.
                    </span>
                  )}
                </div>
              </>
            )}

            <div
              style={{
                paddingTop: '12px',
                borderTop: '1px solid var(--border-hairline)',
                fontSize: '12px',
                color: 'var(--ink-muted)',
                display: 'flex',
                flexWrap: 'wrap',
                gap: '12px',
              }}
            >
              <span>
                Product: <strong>{result.product_name}</strong>
              </span>
              {result.ai_model && <span>Checked by {result.ai_model}</span>}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
