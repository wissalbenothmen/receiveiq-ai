import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { BarChart3, RefreshCw, Calendar } from 'lucide-react'
import api from '../api'
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer
} from 'recharts'

interface ThroughputPoint {
  date: string
  count: number
}

type DateRange = '7d' | '30d' | '90d'

const DATE_RANGE_OPTIONS: { label: string; value: DateRange; days: number }[] = [
  { label: '7 Days',  value: '7d',  days: 7  },
  { label: '30 Days', value: '30d', days: 30 },
  { label: '90 Days', value: '90d', days: 90 },
]

export default function AnalyticsPage() {
  const [range, setRange] = useState<DateRange>('7d')
  const selectedDays = DATE_RANGE_OPTIONS.find((o) => o.value === range)?.days ?? 7

  const { data: throughput = [], isLoading } = useQuery<ThroughputPoint[]>({
    queryKey: ['throughput', range],
    queryFn: () =>
      api.get(`/analytics/receiving-throughput?days=${selectedDays}`).then((r) => r.data),
  })

  const { data: dashboard } = useQuery({
    queryKey: ['dashboard-analytics'],
    queryFn: () => api.get('/analytics/dashboard?days=30').then((r) => r.data),
  })

  return (
    <div className="p-8 space-y-8">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Analytics & Reporting</h2>
        <p className="text-gray-500 text-sm mt-1">Receiving throughput, KPIs, and compliance trends</p>
      </div>

      {isLoading ? (
        <div className="flex items-center gap-2 text-gray-500">
          <RefreshCw size={16} className="animate-spin" /> Loading analytics...
        </div>
      ) : (
        <>
          {/* Chart with date filter controls */}
          <div className="bg-white rounded-xl shadow-sm p-6">
            {/* Chart header + date range filter */}
            <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
              <h3 className="text-lg font-semibold text-gray-900">Daily Receiving Throughput</h3>
              <div className="flex items-center gap-2">
                <Calendar size={15} className="text-gray-400" />
                <div className="flex rounded-lg border border-gray-200 overflow-hidden">
                  {DATE_RANGE_OPTIONS.map((opt) => (
                    <button
                      key={opt.value}
                      onClick={() => setRange(opt.value)}
                      className={`px-4 py-1.5 text-xs font-medium transition-colors ${
                        range === opt.value
                          ? 'bg-blue-600 text-white'
                          : 'bg-white text-gray-600 hover:bg-gray-50'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {throughput.length > 0 ? (
              <ResponsiveContainer width="100%" height={260}>
                <AreaChart data={throughput} margin={{ left: -10, right: 8 }}>
                  <defs>
                    <linearGradient id="throughputGradient" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.25} />
                      <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f0f0f0" />
                  <XAxis
                    dataKey="date"
                    tick={{ fontSize: 11 }}
                    label={{ value: 'Date', position: 'insideBottom', offset: -2, style: { fontSize: 11, fill: '#94a3b8' } }}
                  />
                  <YAxis
                    tick={{ fontSize: 11 }}
                    allowDecimals={false}
                    label={{ value: 'Receipts', angle: -90, position: 'insideLeft', offset: 12, style: { fontSize: 11, fill: '#94a3b8' } }}
                  />
                  <Tooltip
                    contentStyle={{ borderRadius: '8px', border: '1px solid #e2e8f0', fontSize: 12 }}
                    labelStyle={{ fontWeight: 600, color: '#0f172a' }}
                    cursor={{ stroke: '#3b82f6', strokeWidth: 1, strokeDasharray: '4 4' }}
                  />
                  <Area
                    type="monotone"
                    dataKey="count"
                    stroke="#2563eb"
                    strokeWidth={2.5}
                    fill="url(#throughputGradient)"
                    dot={{ r: 4, fill: '#2563eb', strokeWidth: 2, stroke: '#fff' }}
                    activeDot={{ r: 6, fill: '#2563eb', stroke: '#fff', strokeWidth: 2 }}
                    name="Receipts"
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-48 flex items-center justify-center text-gray-400">
                <div className="text-center">
                  <BarChart3 size={32} className="mx-auto mb-2 opacity-30" />
                  <p className="text-sm">No throughput data for this period</p>
                </div>
              </div>
            )}
          </div>

          {dashboard && (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {[
                { label: 'OCR Accuracy Target', value: '> 97%', sub: 'BOL & packing list fields', color: 'text-green-600' },
                { label: 'Discrepancy Detection', value: '> 94%', sub: 'precision < 3% false positive', color: 'text-green-600' },
                { label: 'Processing Time', value: '< 45s', sub: 'per shipment receiving doc', color: 'text-blue-600' },
                { label: 'Platform SLA', value: '99.9%', sub: 'monthly uptime (8.7h/yr max)', color: 'text-blue-600' },
                { label: 'WMS Sync Latency', value: '< 30s', sub: 'bi-directional updates', color: 'text-blue-600' },
                { label: 'Mobile PWA Load', value: '< 3s', sub: 'page load on 4G mobile connection', color: 'text-blue-600' },
              ].map((kpi) => (
                <div key={kpi.label} className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
                  <p className="text-xs text-gray-400 uppercase tracking-wide">{kpi.label}</p>
                  <p className={`text-2xl font-bold ${kpi.color} mt-1`}>{kpi.value}</p>
                  <p className="text-xs text-gray-500 mt-1">{kpi.sub}</p>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  )
}
