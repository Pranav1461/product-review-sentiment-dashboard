import { TrendingUp } from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

export function SentimentTrendChart({ trends }) {
  if (!trends || trends.length === 0) {
    return (
      <div className="empty-state">
        <div className="empty-state-icon" aria-hidden="true">
          <TrendingUp size={20} />
        </div>
        <h3>No timeline data yet</h3>
        <p>Daily sentiment trends will appear here as you check customer reviews over time.</p>
      </div>
    );
  }

  return (
    <div style={{ width: '100%', height: 300 }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={trends} margin={{ top: 10, right: 16, left: -12, bottom: 0 }}>
          <defs>
            <linearGradient id="posFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#10b981" stopOpacity={0.28} />
              <stop offset="95%" stopColor="#10b981" stopOpacity={0.03} />
            </linearGradient>
            <linearGradient id="neuFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#64748b" stopOpacity={0.22} />
              <stop offset="95%" stopColor="#64748b" stopOpacity={0.03} />
            </linearGradient>
            <linearGradient id="negFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#ef4444" stopOpacity={0.25} />
              <stop offset="95%" stopColor="#ef4444" stopOpacity={0.03} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" vertical={false} />
          <XAxis dataKey="date" tick={{ fontSize: 12, fill: '#6b7280' }} tickLine={false} axisLine={{ stroke: '#d1d5db' }} />
          <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#6b7280' }} tickLine={false} axisLine={false} />
          <Tooltip
            contentStyle={{
              borderRadius: '10px',
              border: '1px solid #e5e7eb',
              boxShadow: '0 4px 12px rgba(17,24,39,0.08)',
              fontSize: '12.5px',
            }}
          />
          <Legend wrapperStyle={{ fontSize: '12.5px' }} />
          <Area
            type="monotone"
            dataKey="positive"
            name="Positive"
            stackId="1"
            stroke="#10b981"
            fill="url(#posFill)"
            strokeWidth={2}
          />
          <Area
            type="monotone"
            dataKey="neutral"
            name="Neutral"
            stackId="1"
            stroke="#64748b"
            fill="url(#neuFill)"
            strokeWidth={2}
          />
          <Area
            type="monotone"
            dataKey="negative"
            name="Negative"
            stackId="1"
            stroke="#ef4444"
            fill="url(#negFill)"
            strokeWidth={2}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
