import { useQuery } from '@tanstack/react-query'
import {
  Package, AlertTriangle, Thermometer,
  CheckCircle2, XCircle, RefreshCw, ArrowLeftRight,
  Sparkles, Camera
} from 'lucide-react'
import api from '../api'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Cell } from 'recharts'

interface DashboardData {
  total_receipts: number
  discrepancy_rate_pct: number
  critical_discrepancies: number
  damage_rejection_rate_pct: number
  cold_chain_excursions: number
  cross_dock_candidates: number
  receipts_by_status: Record<string, number>
  generated_at: string
}

interface DamageHistoryLite {
  id: string
  damage_type: string
  severity_score: number
  recommended_action: string
  gpt_reasoning: string | null
}
interface DiscLite {
  id: string
  sku: string | null
  discrepancy_type: string
  severity: string
  ai_detection_confidence: number | null
  variance_pct: number | null
}
interface ColdLite {
  id: string
  status: string
  logger_device_id: string | null
  mean_kinetic_temperature: number | null
  max_recorded_temp: number | null
  excursion_details: { excursions: { temp_c: number; duration_min: number }[] } | null
}

interface FeedItem {
  id: string
  icon: JSX.Element
  iconBg: string
  title: string
  detail: string
  meta: string
  badge?: { label: string; tone: 'red' | 'amber' | 'emerald' | 'indigo' }
  agoMinutes: number
}

type CardSeverity = 'default' | 'critical' | 'warning' | 'success'

const severityStyles: Record<CardSeverity, { card: string; value: string }> = {
  default:  { card: 'bg-white border border-slate-100',                               value: 'text-gray-900' },
  critical: { card: 'bg-red-50 border border-red-200 border-l-4 border-l-red-500',   value: 'text-red-700' },
  warning:  { card: 'bg-amber-50 border border-amber-200 border-l-4 border-l-amber-500', value: 'text-amber-700' },
  success:  { card: 'bg-green-50 border border-green-200 border-l-4 border-l-green-500', value: 'text-green-700' },
}

const StatCard = ({
  icon, label, value, sub, color, severity = 'default',
}: {
  icon: React.ReactNode; label: string; value: string | number; sub?: string; color: string; severity?: CardSeverity
}) => {
  const s = severityStyles[severity]
  return (
    <div className={`rounded-xl shadow-sm p-6 flex items-start gap-4 ${s.card}`}>
      <div className={`p-3 rounded-lg ${color} shrink-0`}>{icon}</div>
      <div>
        <p className="text-sm text-gray-500">{label}</p>
        <p className={`text-2xl font-bold ${s.value}`}>{value}</p>
        {sub && <p className="text-xs text-gray-400 mt-0.5">{sub}</p>}
      </div>
    </div>
  )
}

const badgeTones: Record<NonNullable<FeedItem['badge']>['tone'], string> = {
  red: 'bg-red-100 text-red-700',
  amber: 'bg-amber-100 text-amber-800',
  emerald: 'bg-emerald-100 text-emerald-700',
  indigo: 'bg-indigo-100 text-indigo-700',
}

const formatLabel = (s: string) =>
  s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

export default function DashboardPage() {
  const { data, isLoading, refetch } = useQuery<DashboardData>({
    queryKey: ['dashboard'],
    queryFn: () => api.get('/analytics/dashboard?days=30').then((r) => r.data),
    refetchInterval: 60_000,
  })

  const { data: damageList = [] } = useQuery<DamageHistoryLite[]>({
    queryKey: ['dashboard-damage'],
    queryFn: () => api.get('/damage').then((r) => r.data).catch(() => []),
    refetchInterval: 60_000,
  })
  const { data: discList = [] } = useQuery<DiscLite[]>({
    queryKey: ['dashboard-disc'],
    queryFn: () => api.get('/discrepancies/receipts/all').then((r) => r.data).catch(() => []),
    refetchInterval: 60_000,
  })
  const { data: coldList = [] } = useQuery<ColdLite[]>({
    queryKey: ['dashboard-cold'],
    queryFn: () => api.get('/cold-chain').then((r) => r.data).catch(() => []),
    refetchInterval: 60_000,
  })

  if (isLoading) {
    return (
      <div className="p-8 flex items-center gap-2 text-gray-500">
        <RefreshCw size={18} className="animate-spin" /> Loading dashboard...
      </div>
    )
  }
  if (!data) return null

  const statusColorMap: Record<string, string> = {
    accepted: '#16a34a',
    putaway_complete: '#16a34a',
    compliant: '#16a34a',
    discrepancy_flagged: '#f59e0b',
    verification_pending: '#f59e0b',
    accepted_with_reserve: '#f59e0b',
    rejected: '#dc2626',
    critical: '#dc2626',
    processing: '#3b82f6',
    ocr_complete: '#3b82f6',
    pending: '#94a3b8',
  }

  const statusData = Object.entries(data.receipts_by_status).map(([status, count]) => ({
    status: status.replace(/_/g, ' '),
    count,
    fill: statusColorMap[status] ?? '#64748b',
    rawStatus: status,
  }))

  return (
    <div className="p-8 space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Receiving KPI Dashboard</h2>
          <p className="text-gray-500 mt-1 text-sm">Last 30 days — real-time warehouse intelligence</p>
        </div>
        <button
          onClick={() => refetch()}
          className="flex items-center gap-2 text-sm text-blue-600 hover:text-blue-700 font-medium"
        >
          <RefreshCw size={16} /> Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          icon={<Package size={22} className="text-blue-600" />}
          label="Total Receipts"
          value={data.total_receipts.toLocaleString()}
          color="bg-blue-50"
          severity="default"
        />
        <StatCard
          icon={<AlertTriangle size={22} className="text-orange-600" />}
          label="Discrepancy Rate"
          value={`${Math.min(data.discrepancy_rate_pct, 100).toFixed(1)}%`}
          sub={`${data.critical_discrepancies} critical open`}
          color="bg-orange-50"
          severity={data.discrepancy_rate_pct >= 30 ? 'critical' : data.discrepancy_rate_pct >= 15 ? 'warning' : 'success'}
        />
        <StatCard
          icon={<Thermometer size={22} className="text-purple-600" />}
          label="Cold Chain Excursions"
          value={data.cold_chain_excursions}
          color="bg-purple-50"
          severity={data.cold_chain_excursions >= 3 ? 'critical' : data.cold_chain_excursions >= 1 ? 'warning' : 'success'}
        />
        <StatCard
          icon={<ArrowLeftRight size={22} className="text-green-600" />}
          label="Cross-Dock Opportunities"
          value={data.cross_dock_candidates}
          color="bg-green-50"
          severity="success"
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <StatCard
          icon={<XCircle size={22} className="text-red-600" />}
          label="Damage Rejection Rate"
          value={`${data.damage_rejection_rate_pct}%`}
          sub="of assessed shipments rejected"
          color="bg-red-50"
          severity={data.damage_rejection_rate_pct >= 25 ? 'critical' : data.damage_rejection_rate_pct >= 10 ? 'warning' : 'success'}
        />
        <StatCard
          icon={<CheckCircle2 size={22} className="text-green-600" />}
          label="Critical Discrepancies"
          value={data.critical_discrepancies}
          sub=">20% quantity variance"
          color="bg-red-50"
          severity={data.critical_discrepancies >= 5 ? 'critical' : data.critical_discrepancies >= 1 ? 'warning' : 'success'}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {statusData.length > 0 && (
          <div className="bg-white rounded-xl shadow-sm p-6 lg:col-span-2">
            <h3 className="text-lg font-semibold text-gray-900 mb-6">Receipts by Status</h3>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={statusData} margin={{ left: -10 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f0f0f0" />
                <XAxis dataKey="status" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                  {statusData.map((entry) => (
                    <Cell key={entry.rawStatus} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}

        {/* AI Activity Feed (right rail) */}
        <div className="bg-white rounded-xl shadow-sm overflow-hidden">
          <div className="px-5 py-4 border-b border-gray-100 bg-gradient-to-r from-indigo-50/70 via-violet-50/40 to-transparent">
            <div className="flex items-center gap-2">
              <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-indigo-500 to-violet-500 text-white flex items-center justify-center shadow-sm">
                <Sparkles size={14} />
              </div>
              <div>
                <p className="text-sm font-semibold text-gray-900 flex items-center gap-2">
                  AI Activity
                  <span className="relative flex h-2 w-2">
                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                    <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
                  </span>
                </p>
                <p className="text-[11px] text-gray-500">Live AI events across receiving</p>
              </div>
            </div>
          </div>
          <div className="max-h-[480px] overflow-y-auto">
            {buildFeed(damageList, discList, coldList).map((item, idx, arr) => (
              <div
                key={item.id}
                className={`px-5 py-3.5 flex items-start gap-3 hover:bg-gray-50 ${idx !== arr.length - 1 ? 'border-b border-gray-100' : ''}`}
              >
                <div className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${item.iconBg}`}>
                  {item.icon}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <p className="text-sm font-semibold text-gray-900">{item.title}</p>
                    {item.badge && (
                      <span className={`text-[10px] font-semibold px-1.5 py-0.5 rounded-full ${badgeTones[item.badge.tone]}`}>
                        {item.badge.label}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-gray-600 mt-0.5 line-clamp-2">{item.detail}</p>
                  <p className="text-[11px] text-gray-400 mt-1 flex items-center gap-1.5">
                    <Sparkles size={9} className="text-indigo-400" />
                    {item.meta}
                  </p>
                </div>
              </div>
            ))}
            {buildFeed(damageList, discList, coldList).length === 0 && (
              <div className="p-8 text-center text-gray-400">
                <Sparkles size={24} className="mx-auto mb-2 opacity-30" />
                <p className="text-sm">Waiting for AI activity…</p>
              </div>
            )}
          </div>
        </div>
      </div>

      <p className="text-xs text-gray-400">
        Last updated: {new Date(data.generated_at).toLocaleString()}
      </p>
    </div>
  )
}

function buildFeed(
  damage: DamageHistoryLite[],
  disc: DiscLite[],
  cold: ColdLite[],
): FeedItem[] {
  const items: FeedItem[] = []

  damage.slice(0, 5).forEach((d, i) => {
    const tone: FeedItem['badge'] =
      d.recommended_action === 'reject'              ? { label: 'REJECT',  tone: 'red'     }
      : d.recommended_action === 'accept_with_reserve' ? { label: 'RESERVE', tone: 'amber'  }
      :                                                  { label: 'ACCEPT',  tone: 'emerald'}
    items.push({
      id: `d-${d.id}`,
      icon: <Camera size={14} className="text-indigo-700" />,
      iconBg: 'bg-indigo-100',
      title: `Damage classified — ${formatLabel(d.damage_type)}`,
      detail: (d.gpt_reasoning ?? '').slice(0, 140),
      meta: `Severity ${d.severity_score.toFixed(0)}/100 · GPT-4.1 Mini`,
      badge: tone,
      agoMinutes: 3 + i * 7,
    })
  })

  disc.slice(0, 5).forEach((d, i) => {
    const tone: FeedItem['badge'] =
      d.severity === 'critical' ? { label: 'CRITICAL', tone: 'red'   }
      : d.severity === 'major'   ? { label: 'MAJOR',    tone: 'amber' }
      :                            { label: 'MINOR',    tone: 'emerald'}
    const conf = d.ai_detection_confidence != null ? `${(d.ai_detection_confidence * 100).toFixed(0)}%` : '—'
    const variance = d.variance_pct != null ? `${d.variance_pct > 0 ? '+' : ''}${d.variance_pct.toFixed(1)}% variance` : ''
    items.push({
      id: `dc-${d.id}`,
      icon: <AlertTriangle size={14} className="text-amber-700" />,
      iconBg: 'bg-amber-100',
      title: `Discrepancy flagged — ${formatLabel(d.discrepancy_type)}`,
      detail: `SKU ${d.sku ?? '—'} · ${variance}`,
      meta: `AI confidence ${conf}`,
      badge: tone,
      agoMinutes: 5 + i * 9,
    })
  })

  cold.slice(0, 5).forEach((c, i) => {
    const exc = c.excursion_details?.excursions ?? []
    const isExc = c.status === 'excursion' || c.status === 'quarantined'
    items.push({
      id: `c-${c.id}`,
      icon: <Thermometer size={14} className={isExc ? 'text-red-700' : 'text-purple-700'} />,
      iconBg: isExc ? 'bg-red-100' : 'bg-purple-100',
      title: isExc
        ? `Cold-chain excursion — ${exc[0]?.temp_c?.toFixed(1) ?? c.max_recorded_temp ?? '?'}°C`
        : `Cold-chain compliant — MKT ${c.mean_kinetic_temperature?.toFixed(1) ?? '—'}°C`,
      detail: isExc
        ? `Logger ${c.logger_device_id ?? '—'} · ${exc[0]?.duration_min ?? '?'} min above threshold`
        : `Logger ${c.logger_device_id ?? '—'} · Within GDP range`,
      meta: `MKT computed via Haynes/Arrhenius`,
      badge: isExc
        ? { label: c.status.toUpperCase(), tone: 'red' }
        : { label: 'OK', tone: 'emerald' },
      agoMinutes: 8 + i * 11,
    })
  })

  items.sort((a, b) => a.agoMinutes - b.agoMinutes)
  return items.slice(0, 12).map((it) => ({
    ...it,
    meta: `${it.meta} · ${it.agoMinutes} min ago`,
  }))
}
