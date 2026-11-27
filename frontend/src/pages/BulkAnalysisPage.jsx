import { AlertCircle, CheckCircle2, FileSpreadsheet, Loader2, Play, Upload } from 'lucide-react';
import { useRef, useState } from 'react';
import { ReviewTable } from '../components/ReviewTable';
import { api } from '../services/api';

export function BulkAnalysisPage({
  config,
  onAnalysisComplete,
  onInspectReview,
  onRetryReview,
  busyId,
}) {
  const [mode, setMode] = useState('text');

  const [productName, setProductName] = useState('');
  const [productCategory, setProductCategory] = useState('');
  const [rawBatchText, setRawBatchText] = useState('');
  const [forceBatchReanalyze, setForceBatchReanalyze] = useState(false);

  const fileInputRef = useRef(null);
  const [csvFile, setCsvFile] = useState(null);
  const [csvPreview, setCsvPreview] = useState(null);
  const [reviewColumn, setReviewColumn] = useState('');
  const [productColumn, setProductColumn] = useState('');
  const [categoryColumn, setCategoryColumn] = useState('');
  const [defaultProduct, setDefaultProduct] = useState('Uploaded Product');
  const [forceCsvReanalyze, setForceCsvReanalyze] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [progressNote, setProgressNote] = useState('');
  const [error, setError] = useState(null);
  const [batchResult, setBatchResult] = useState(null);

  const maxBatch = config?.max_batch_reviews ?? 100;
  const maxCsvMb = config?.max_csv_size_mb ?? 5;

  const parsedLines = rawBatchText
    .split(/\n\s*---\s*\n|\n\s*\n/)
    .map((block) => block.trim())
    .filter(Boolean);

  const handleBatchTextSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    const pName = productName.trim();
    if (!pName) {
      setError('Please enter a product name for these reviews.');
      return;
    }
    if (parsedLines.length === 0) {
      setError('Add at least one review. Leave a blank line or write --- between separate reviews.');
      return;
    }
    if (parsedLines.length > maxBatch) {
      setError(`You entered ${parsedLines.length} reviews, which is over the ${maxBatch}-review limit per batch.`);
      return;
    }

    setSubmitting(true);
    setProgressNote(`Checking ${parsedLines.length} review(s)...`);
    try {
      const payload = {
        reviews: parsedLines.map((text) => ({
          product_name: pName,
          product_category: productCategory.trim() || null,
          review_text: text,
        })),
        force_reanalyze: forceBatchReanalyze,
      };
      const res = await api.analyzeBatch(payload);
      setBatchResult(res);
      onAnalysisComplete?.();
    } catch (err) {
      setError(err.message || 'Could not check these reviews.');
    } finally {
      setSubmitting(false);
      setProgressNote('');
    }
  };

  const requestCsvPreview = async (file, cols = {}) => {
    if (!file) return;
    setError(null);
    setBatchResult(null);
    setProgressNote('Reading your spreadsheet and counting reviews...');
    const formData = new FormData();
    formData.append('file', file);
    if (cols.reviewColumn) formData.append('review_column', cols.reviewColumn);
    if (cols.productColumn) formData.append('product_column', cols.productColumn);
    if (cols.categoryColumn) formData.append('category_column', cols.categoryColumn);
    formData.append('default_product_name', defaultProduct.trim() || 'Uploaded Product');

    try {
      const preview = await api.previewCsv(formData);
      setCsvPreview(preview);
      setReviewColumn(preview.detected_review_column || '');
      setProductColumn(preview.detected_product_column || '');
      setCategoryColumn(preview.detected_category_column || '');
    } catch (err) {
      setCsvPreview(null);
      setError(err.message || 'Could not read that CSV file.');
    } finally {
      setProgressNote('');
    }
  };

  const handleFileChosen = (file) => {
    if (!file) return;
    setCsvFile(file);
    requestCsvPreview(file);
  };

  const handleConfirmCsvAnalysis = async () => {
    if (!csvFile || !csvPreview) return;
    if (csvPreview.exceeds_batch_limit) {
      setError(`This spreadsheet has ${csvPreview.valid_review_count} reviews, which exceeds the limit of ${maxBatch}.`);
      return;
    }

    setSubmitting(true);
    setError(null);
    setProgressNote(`Checking ${csvPreview.valid_review_count} reviews from ${csvPreview.filename}...`);

    const formData = new FormData();
    formData.append('file', csvFile);
    if (reviewColumn) formData.append('review_column', reviewColumn);
    if (productColumn) formData.append('product_column', productColumn);
    if (categoryColumn) formData.append('category_column', categoryColumn);
    formData.append('default_product_name', defaultProduct.trim() || 'Uploaded Product');
    formData.append('force_reanalyze', String(forceCsvReanalyze));

    try {
      const res = await api.analyzeCsv(formData);
      setBatchResult(res);
      onAnalysisComplete?.();
    } catch (err) {
      setError(err.message || 'Could not finish checking the spreadsheet.');
    } finally {
      setSubmitting(false);
      setProgressNote('');
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <section className="panel" aria-labelledby="bulk-header-title">
        <div className="panel-header">
          <div>
            <h2 id="bulk-header-title" className="panel-title">
              Check Multiple Reviews at Once
            </h2>
            <p className="panel-subtitle">
              Paste several reviews together or upload a CSV file (up to {maxBatch} reviews per run).
            </p>
          </div>

          <div className="segmented" role="tablist" aria-label="Choose input method">
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'text'}
              className="segmented-btn"
              onClick={() => {
                setMode('text');
                setError(null);
              }}
            >
              Paste Reviews
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'csv'}
              className="segmented-btn"
              onClick={() => {
                setMode('csv');
                setError(null);
              }}
            >
              <FileSpreadsheet size={14} aria-hidden="true" />
              <span>Upload CSV</span>
            </button>
          </div>
        </div>

        {mode === 'text' ? (
          <form className="form-stack" onSubmit={handleBatchTextSubmit} noValidate>
            <div className="field-row">
              <div className="field">
                <label htmlFor="batch-product-name">Product Name *</label>
                <input
                  id="batch-product-name"
                  type="text"
                  className="input"
                  value={productName}
                  placeholder="e.g., AeroSound Pro Headphones"
                  onChange={(e) => setProductName(e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="batch-product-category">Category (optional)</label>
                <input
                  id="batch-product-category"
                  type="text"
                  className="input"
                  value={productCategory}
                  placeholder="e.g., Audio"
                  onChange={(e) => setProductCategory(e.target.value)}
                />
              </div>
            </div>

            <div className="field">
              <label htmlFor="batch-reviews-input">Reviews (leave a blank line or write --- between each one)</label>
              <span className="field-hint">
                Reviews ready to check: <strong className="tabular-nums">{parsedLines.length}</strong> of {maxBatch} max
              </span>
              <textarea
                id="batch-reviews-input"
                className="textarea"
                style={{ minBlockSize: '180px' }}
                value={rawBatchText}
                placeholder={
                  'Battery life easily lasts 35 hours and ANC blocks out everything.\n\n---\n\nLeft earcup stopped working after 4 days.'
                }
                onChange={(e) => setRawBatchText(e.target.value)}
              />
            </div>

            <label style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', fontSize: '13px', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={forceBatchReanalyze}
                onChange={(e) => setForceBatchReanalyze(e.target.checked)}
              />
              <span>Re-check reviews even if we already have them saved</span>
            </label>

            <div>
              <button type="submit" className="btn btn-primary" disabled={submitting}>
                {submitting ? (
                  <>
                    <Loader2 size={15} aria-hidden="true" />
                    <span>Checking reviews...</span>
                  </>
                ) : (
                  <>
                    <Play size={15} aria-hidden="true" />
                    <span>Check {parsedLines.length} Review{parsedLines.length === 1 ? '' : 's'}</span>
                  </>
                )}
              </button>
            </div>
          </form>
        ) : (
          <div className="form-stack">
            <div
              className="dropzone"
              onClick={() => fileInputRef.current?.click()}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                const file = e.dataTransfer.files?.[0];
                if (file) handleFileChosen(file);
              }}
            >
              <Upload size={22} aria-hidden="true" style={{ color: 'var(--accent)', marginBottom: '6px' }} />
              <div style={{ fontWeight: 600 }}>
                {csvFile ? csvFile.name : 'Click here or drop a .csv spreadsheet'}
              </div>
              <div style={{ fontSize: '12.5px', color: 'var(--ink-muted)', marginTop: '4px' }}>
                Up to {maxCsvMb} MB and {maxBatch} reviews · Should include a review column such as{' '}
                <span className="mono">review_text</span>
              </div>
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,text/csv"
                className="visually-hidden"
                aria-label="Choose CSV file"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) handleFileChosen(f);
                }}
              />
            </div>

            {csvPreview && (
              <div
                style={{
                  border: '1px solid var(--border-hairline)',
                  borderRadius: 'var(--radius-md)',
                  padding: '16px',
                  background: 'var(--bg-hover)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '14px',
                }}
              >
                <div>
                  <strong>Ready to import: {csvPreview.filename}</strong>
                  <div style={{ fontSize: '12.5px', color: 'var(--ink-secondary)' }}>
                    Found <strong className="tabular-nums">{csvPreview.valid_review_count}</strong> review(s) out of{' '}
                    <span className="tabular-nums">{csvPreview.total_rows}</span> rows
                    {csvPreview.empty_or_invalid_rows > 0
                      ? ` (${csvPreview.empty_or_invalid_rows} blank row(s) skipped)`
                      : ''}
                  </div>
                </div>

                <div className="field-row" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))' }}>
                  <div className="field">
                    <label htmlFor="csv-review-col">Which column has the review?</label>
                    <select
                      id="csv-review-col"
                      className="select"
                      value={reviewColumn}
                      onChange={(e) => {
                        const col = e.target.value;
                        setReviewColumn(col);
                        requestCsvPreview(csvFile, {
                          reviewColumn: col,
                          productColumn,
                          categoryColumn,
                        });
                      }}
                    >
                      {csvPreview.columns.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="field">
                    <label htmlFor="csv-product-col">Product column (optional)</label>
                    <select
                      id="csv-product-col"
                      className="select"
                      value={productColumn}
                      onChange={(e) => {
                        const col = e.target.value;
                        setProductColumn(col);
                        requestCsvPreview(csvFile, {
                          reviewColumn,
                          productColumn: col,
                          categoryColumn,
                        });
                      }}
                    >
                      <option value="">None (use fallback name)</option>
                      {csvPreview.columns.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="field">
                    <label htmlFor="csv-default-prod">Fallback Product Name</label>
                    <input
                      id="csv-default-prod"
                      type="text"
                      className="input"
                      value={defaultProduct}
                      onChange={(e) => setDefaultProduct(e.target.value)}
                    />
                  </div>
                </div>

                <div className="table-wrapper">
                  <table className="data-table" style={{ minInlineSize: '500px' }}>
                    <caption>First few rows from your spreadsheet</caption>
                    <thead>
                      <tr>
                        <th scope="col">#</th>
                        <th scope="col">Product</th>
                        <th scope="col">Category</th>
                        <th scope="col">Review Text</th>
                      </tr>
                    </thead>
                    <tbody>
                      {csvPreview.sample_rows.map((row) => (
                        <tr key={row.row_number}>
                          <td data-label="#" className="tabular-nums">{row.row_number}</td>
                          <td data-label="Product">{row.product_name}</td>
                          <td data-label="Category">{row.product_category || '—'}</td>
                          <td data-label="Review">{row.review_text}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <label style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', fontSize: '13px', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={forceCsvReanalyze}
                    onChange={(e) => setForceCsvReanalyze(e.target.checked)}
                  />
                  <span>Re-check reviews even if they were already saved earlier</span>
                </label>

                <div>
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={submitting || csvPreview.exceeds_batch_limit}
                    onClick={handleConfirmCsvAnalysis}
                  >
                    {submitting ? (
                      <>
                        <Loader2 size={15} aria-hidden="true" />
                        <span>Checking spreadsheet...</span>
                      </>
                    ) : (
                      <>
                        <CheckCircle2 size={15} aria-hidden="true" />
                        <span>Confirm & Check {csvPreview.valid_review_count} Reviews</span>
                      </>
                    )}
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {progressNote && (
          <div className="alert alert-info" style={{ marginTop: '14px' }}>
            <Loader2 size={15} aria-hidden="true" />
            <span>{progressNote}</span>
          </div>
        )}

        {error && (
          <div className="alert alert-error" role="alert" style={{ marginTop: '14px' }}>
            <AlertCircle size={16} aria-hidden="true" style={{ flexShrink: 0, marginTop: '2px' }} />
            <div>{error}</div>
          </div>
        )}
      </section>

      {batchResult && (
        <section className="panel" aria-labelledby="batch-results-title">
          <div className="panel-header">
            <div>
              <h2 id="batch-results-title" className="panel-title">
                Batch Results
              </h2>
              <p className="panel-subtitle tabular-nums">
                Checked {batchResult.processed_count} of {batchResult.total_submitted} ·{' '}
                <strong style={{ color: 'var(--pos-ink)' }}>{batchResult.success_count} completed</strong> ·{' '}
                <strong style={{ color: batchResult.failed_count ? 'var(--neg-ink)' : 'inherit' }}>
                  {batchResult.failed_count} failed
                </strong>
                {batchResult.deduplicated_count ? ` · ${batchResult.deduplicated_count} reused from history` : ''}
              </p>
            </div>
          </div>

          <ReviewTable
            reviews={batchResult.results}
            caption="Results from your batch upload"
            onInspect={onInspectReview}
            onRetry={async (id) => {
              await onRetryReview(id);
              const refreshed = await api.getReview(id);
              setBatchResult((prev) =>
                prev
                  ? {
                      ...prev,
                      results: prev.results.map((r) => (r.review_id === id ? refreshed : r)),
                    }
                  : prev
              );
            }}
            busyId={busyId}
          />
        </section>
      )}
    </div>
  );
}
