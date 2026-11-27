import { useCallback, useEffect, useState } from 'react';
import { AspectSentimentChart } from '../charts/AspectSentimentChart';
import { api } from '../services/api';

export function AspectAnalysisPage({ productsList, refreshSignal }) {
  const [productName, setProductName] = useState('All');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [aspects, setAspects] = useState([]);
  const [error, setError] = useState(null);

  const loadAspects = useCallback(async () => {
    setError(null);
    try {
      const data = await api.getAnalyticsAspects({
        product_name: productName,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      });
      setAspects(data);
    } catch (err) {
      setError(err.message || 'Could not load topic details.');
    }
  }, [productName, dateFrom, dateTo]);

  useEffect(() => {
    loadAspects();
  }, [loadAspects, refreshSignal]);

  const topPositive = [...aspects].sort((a, b) => b.positive - a.positive)[0];
  const topNegative = [...aspects].sort((a, b) => b.negative - a.negative)[0];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <section className="panel" aria-labelledby="aspect-filter-title">
        <div className="panel-header" style={{ marginBottom: '12px' }}>
          <div>
            <h2 id="aspect-filter-title" className="panel-title">
              Topics People Mention
            </h2>
            <p className="panel-subtitle">
              See what customers love or complain about most—like product quality, price, shipping, or support.
            </p>
          </div>
        </div>

        <search>
          <div className="filter-bar">
            <div className="field">
              <label htmlFor="aspect-product">Product</label>
              <select
                id="aspect-product"
                className="select"
                value={productName}
                onChange={(e) => setProductName(e.target.value)}
              >
                <option value="All">All Products</option>
                {productsList.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </div>

            <div className="field">
              <label htmlFor="aspect-from">From</label>
              <input
                id="aspect-from"
                type="date"
                className="input"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="aspect-to">To</label>
              <input
                id="aspect-to"
                type="date"
                className="input"
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
              />
            </div>

            <button
              type="button"
              className="btn"
              onClick={() => {
                setProductName('All');
                setDateFrom('');
                setDateTo('');
              }}
            >
              Reset
            </button>
          </div>
        </search>
      </section>

      {error && <div className="alert alert-error">{error}</div>}

      {aspects.length > 0 && (
        <div className="meta-strip">
          <span>
            Topics Spotted: <strong className="tabular-nums">{aspects.length}</strong>
          </span>
          {topPositive && topPositive.positive > 0 && (
            <span>
              Most Praised:{' '}
              <strong style={{ color: 'var(--pos-ink)' }}>
                {topPositive.aspect} ({topPositive.positive} positive)
              </strong>
            </span>
          )}
          {topNegative && topNegative.negative > 0 && (
            <span>
              Most Criticized:{' '}
              <strong style={{ color: 'var(--neg-ink)' }}>
                {topNegative.aspect} ({topNegative.negative} negative)
              </strong>
            </span>
          )}
        </div>
      )}

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Sentiment by Topic</h2>
            <p className="panel-subtitle">Only topics explicitly mentioned in checked reviews are shown</p>
          </div>
        </div>
        <AspectSentimentChart aspects={aspects} />
      </section>

      {aspects.length > 0 && (
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Topic Breakdown</h2>
              <p className="panel-subtitle">Exact counts for every topic found in customer reviews</p>
            </div>
          </div>

          <div tabIndex={0} role="region" aria-label="Topic breakdown table" className="table-wrapper">
            <table className="data-table">
              <caption>Customer feedback broken down by topic</caption>
              <thead>
                <tr>
                  <th scope="col">Topic</th>
                  <th scope="col">Mentions</th>
                  <th scope="col">Positive</th>
                  <th scope="col">Neutral</th>
                  <th scope="col">Negative</th>
                  <th scope="col">Positive %</th>
                  <th scope="col">Negative %</th>
                </tr>
              </thead>
              <tbody>
                {aspects.map((row) => (
                  <tr key={row.aspect}>
                    <td data-label="Topic" style={{ fontWeight: 600 }}>
                      {row.aspect}
                    </td>
                    <td data-label="Mentions" className="tabular-nums">
                      {row.total}
                    </td>
                    <td data-label="Positive" className="tabular-nums" style={{ color: 'var(--pos-ink)' }}>
                      {row.positive}
                    </td>
                    <td data-label="Neutral" className="tabular-nums">
                      {row.neutral}
                    </td>
                    <td data-label="Negative" className="tabular-nums" style={{ color: 'var(--neg-ink)' }}>
                      {row.negative}
                    </td>
                    <td data-label="Positive %" className="tabular-nums">
                      {row.positive_rate.toFixed(1)}%
                    </td>
                    <td data-label="Negative %" className="tabular-nums">
                      {row.negative_rate.toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
