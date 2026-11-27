import { BarChart3 } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ProductComparisonChart } from '../charts/ProductComparisonChart';
import { SentimentDistributionChart } from '../charts/SentimentDistributionChart';
import { SentimentTrendChart } from '../charts/SentimentTrendChart';
import { StatStrip } from '../components/StatStrip';
import { api } from '../services/api';

export function SentimentAnalyticsPage({ productsList, refreshSignal }) {
  const [productName, setProductName] = useState('All');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const [summary, setSummary] = useState(null);
  const [trends, setTrends] = useState([]);
  const [products, setProducts] = useState([]);
  const [error, setError] = useState(null);

  const loadAnalytics = useCallback(async () => {
    setError(null);
    const params = {
      product_name: productName,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
    };
    try {
      const [s, t, p] = await Promise.all([
        api.getAnalyticsSummary(params),
        api.getAnalyticsTrends(params),
        api.getAnalyticsProducts({ date_from: dateFrom || undefined, date_to: dateTo || undefined }),
      ]);
      setSummary(s);
      setTrends(t);
      setProducts(p);
    } catch (err) {
      setError(err.message || 'Could not load trends right now.');
    }
  }, [productName, dateFrom, dateTo]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics, refreshSignal]);

  const posVsNegData = summary
    ? [
        {
          label: 'Happy vs Unhappy',
          Positive: summary.positive_count,
          Negative: summary.negative_count,
        },
      ]
    : [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <section className="panel" aria-labelledby="analytics-filter-title">
        <div className="panel-header" style={{ marginBottom: '12px' }}>
          <div>
            <h2 id="analytics-filter-title" className="panel-title">
              Filter Charts & Trends
            </h2>
            <p className="panel-subtitle">Narrow down customer feedback by product or date range</p>
          </div>
        </div>

        <search>
          <div className="filter-bar">
            <div className="field">
              <label htmlFor="analytics-product">Product</label>
              <select
                id="analytics-product"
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
              <label htmlFor="analytics-date-from">From</label>
              <input
                id="analytics-date-from"
                type="date"
                className="input"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="analytics-date-to">To</label>
              <input
                id="analytics-date-to"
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

      <StatStrip summary={summary} />

      <div className="grid-asymmetric heavy-section">
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">How Customers Feel</h2>
              <p className="panel-subtitle">Share of positive, negative, and neutral reviews</p>
            </div>
          </div>
          <SentimentDistributionChart summary={summary} />
        </section>

        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Reviews Over Time</h2>
              <p className="panel-subtitle">Daily volume broken down by customer mood</p>
            </div>
          </div>
          <SentimentTrendChart trends={trends} />
        </section>
      </div>

      <div className="grid-2 heavy-section">
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Praise vs Complaints</h2>
              <p className="panel-subtitle">Direct comparison between positive and negative reviews</p>
            </div>
          </div>
          {!summary || summary.positive_count + summary.negative_count === 0 ? (
            <div className="empty-state">
              <div className="empty-state-icon" aria-hidden="true">
                <BarChart3 size={20} />
              </div>
              <h3>No positive or negative reviews in this view</h3>
              <p>Try widening your date range or selecting all products.</p>
            </div>
          ) : (
            <div style={{ width: '100%', height: 260 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={posVsNegData} margin={{ top: 14, right: 20, left: -10, bottom: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 12, fill: '#4b5563' }} axisLine={{ stroke: '#d1d5db' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#6b7280' }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      borderRadius: '10px',
                      border: '1px solid #e5e7eb',
                      boxShadow: '0 4px 12px rgba(17,24,39,0.08)',
                      fontSize: '12.5px',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '12.5px' }} />
                  <Bar dataKey="Positive" fill="#10b981" radius={[6, 6, 0, 0]} barSize={64} />
                  <Bar dataKey="Negative" fill="#ef4444" radius={[6, 6, 0, 0]} barSize={64} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        <section className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Product Comparison</h2>
              <p className="panel-subtitle">See which products delight buyers and which need attention</p>
            </div>
          </div>
          <ProductComparisonChart products={products} />
        </section>
      </div>
    </div>
  );
}
