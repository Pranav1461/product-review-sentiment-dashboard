import { Layers } from 'lucide-react';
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

export function AspectSentimentChart({ aspects }) {
  if (!aspects || aspects.length === 0) {
    return (
      <div className="empty-state">
        <div className="empty-state-icon" aria-hidden="true">
          <Layers size={20} />
        </div>
        <h3>No specific topics spotted yet</h3>
        <p>
          When customers mention topics like quality, price, shipping, or customer support, they will show up here.
        </p>
      </div>
    );
  }

  const chartData = aspects.slice(0, 12);

  return (
    <div style={{ width: '100%', height: 300 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} margin={{ top: 10, right: 16, left: -10, bottom: 18 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" vertical={false} />
          <XAxis
            dataKey="aspect"
            tick={{ fontSize: 11.5, fill: '#374151' }}
            interval={0}
            angle={-18}
            textAnchor="end"
            height={52}
            axisLine={{ stroke: '#d1d5db' }}
          />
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
          <Bar dataKey="positive" name="Positive" stackId="a" fill="#10b981" barSize={28} />
          <Bar dataKey="neutral" name="Neutral" stackId="a" fill="#64748b" barSize={28} />
          <Bar dataKey="negative" name="Negative" stackId="a" fill="#ef4444" radius={[6, 6, 0, 0]} barSize={28} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
