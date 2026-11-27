import { Package } from 'lucide-react';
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

export function ProductComparisonChart({ products }) {
  if (!products || products.length === 0) {
    return (
      <div className="empty-state">
        <div className="empty-state-icon" aria-hidden="true">
          <Package size={20} />
        </div>
        <h3>No products to compare yet</h3>
        <p>Check reviews for one or more products to see how they stack up side by side.</p>
      </div>
    );
  }

  const chartData = products.slice(0, 10);

  return (
    <div style={{ width: '100%', height: 290 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} layout="vertical" margin={{ top: 6, right: 18, left: 10, bottom: 6 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" horizontal={false} />
          <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12, fill: '#6b7280' }} axisLine={{ stroke: '#d1d5db' }} />
          <YAxis
            type="category"
            dataKey="product_name"
            width={145}
            tick={{ fontSize: 12, fill: '#374151' }}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip
            contentStyle={{
              borderRadius: '10px',
              border: '1px solid #e5e7eb',
              boxShadow: '0 4px 12px rgba(17,24,39,0.08)',
              fontSize: '12.5px',
            }}
          />
          <Legend wrapperStyle={{ fontSize: '12.5px' }} />
          <Bar dataKey="positive" name="Positive" stackId="s" fill="#10b981" barSize={20} />
          <Bar dataKey="neutral" name="Neutral" stackId="s" fill="#64748b" barSize={20} />
          <Bar dataKey="negative" name="Negative" stackId="s" fill="#ef4444" radius={[0, 6, 6, 0]} barSize={20} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
