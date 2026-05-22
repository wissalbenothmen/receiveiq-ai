import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, RefreshCw, CheckCircle, ChevronUp, ChevronDown, MessageSquare, ArrowUpRight, Mic, Send, Clipboard, Play, User, Clock, ShieldCheck, Thermometer, Package } from 'lucide-react'
import api from '../api'
import { severityBadge, statusBadge } from '../components/Badge'

interface Discrepancy {
  id: string
  receipt_id: string
  discrepancy_type: string
  severity: string
  status: string
  sku: string | null
  expected_quantity: number | null
  received_quantity: number | null
  variance_pct: number | null
  description: string
  ai_detection_confidence: number | null
  is_overridden: boolean
}

const varianceDisplay = (d: Discrepancy) => {
  if (d.discrepancy_type === 'sku_substitution') {
    return <span className="text-orange-600 font-medium">Wrong SKU</span>
  }
  if (d.variance_pct == null) return <span>—</span>
  return (
    <span className={d.variance_pct > 0 ? 'text-orange-600' : 'text-red-600'}>
      {d.variance_pct > 0 ? '+' : ''}{d.variance_pct.toFixed(1)}%
    </span>
  )
}

const formatLabel = (str: string) =>
  str.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

// --- Verbal Exception Transcript helpers -----------------------------------
type EntityKind = 'sku' | 'qty' | 'damage' | 'temp'
interface TranscriptTurn {
  speaker: string
  role: string
  ts: string
  text: string
  entities: { kind: EntityKind; value: string }[]
}
interface ActionItem {
  id: string
  title: string
  detail: string
  priority: 'high' | 'medium' | 'low'
}

const entityClass = (k: EntityKind) => {
  switch (k) {
    case 'sku': return 'bg-blue-100 text-blue-800 border-blue-200'
    case 'qty': return 'bg-purple-100 text-purple-800 border-purple-200'
    case 'damage': return 'bg-red-100 text-red-800 border-red-200'
    case 'temp': return 'bg-amber-100 text-amber-800 border-amber-200'
  }
}

const renderHighlighted = (text: string, entities: { kind: EntityKind; value: string }[]) => {
  if (!entities.length) return <span>{text}</span>
  let parts: (string | JSX.Element)[] = [text]
  entities.forEach((e, idx) => {
    const next: (string | JSX.Element)[] = []
    parts.forEach((p) => {
      if (typeof p !== 'string') { next.push(p); return }
      const i = p.indexOf(e.value)
      if (i === -1) { next.push(p); return }
      if (i > 0) next.push(p.slice(0, i))
      next.push(
        <span key={`${idx}-${i}`} className={`inline-flex items-center gap-1 px-1.5 py-0.5 mx-0.5 rounded border text-xs font-medium ${entityClass(e.kind)}`}>
          {e.kind === 'sku' && <Package size={10} />}
          {e.kind === 'temp' && <Thermometer size={10} />}
          {e.value}
        </span>,
      )
      if (i + e.value.length < p.length) next.push(p.slice(i + e.value.length))
    })
    parts = next
  })
  return <>{parts.map((p, i) => <span key={i}>{p}</span>)}</>
}

function buildTranscript(d: Discrepancy): {
  inspectorName: string
  inspectorRole: string
  recordedAt: string
  duration: string
  mic: string
  turns: TranscriptTurn[]
  actions: ActionItem[]
  confidence: number
  wer: number
  vendorEmail: string
} {
  const sku = d.sku ?? 'SKU-UNKNOWN'
  const expected = d.expected_quantity ?? 0
  const received = d.received_quantity ?? 0
  const shortType = formatLabel(d.discrepancy_type)
  return {
    inspectorName: 'Marcus Reyes',
    inspectorRole: 'Senior Receiving Inspector · Dock 3',
    recordedAt: '2026-05-20 09:42 AM CST',
    duration: '01:48',
    mic: 'Zebra TC52 headset · Bluetooth · 16 kHz mono',
    turns: [
      {
        speaker: 'Inspector',
        role: 'Marcus Reyes',
        ts: '00:00',
        text: `Opening pallet for ${sku}. Vendor packing slip shows ${expected} units, I am counting ${received} units on the floor. Confirming a ${shortType.toLowerCase()} exception.`,
        entities: [
          { kind: 'sku', value: sku },
          { kind: 'qty', value: `${expected} units` },
          { kind: 'qty', value: `${received} units` },
        ],
      },
      {
        speaker: 'Inspector',
        role: 'Marcus Reyes',
        ts: '00:31',
        text: 'Outer carton on row 4 shows crushed corner damage, shrink wrap is torn, two inner cases look compromised. Recommending hold.',
        entities: [
          { kind: 'damage', value: 'crushed corner damage' },
          { kind: 'damage', value: 'shrink wrap is torn' },
        ],
      },
      {
        speaker: 'System',
        role: 'Cold-Chain Logger',
        ts: '00:58',
        text: 'Trailer reefer reading 8.2 C at door open, above the 4 C target for chilled receiving.',
        entities: [
          { kind: 'temp', value: '8.2 C' },
          { kind: 'temp', value: '4 C' },
        ],
      },
      {
        speaker: 'Inspector',
        role: 'Marcus Reyes',
        ts: '01:22',
        text: `Photographing pallet #4, quarantining until QA reviews. Will notify vendor of GTIN mismatch on ${sku}.`,
        entities: [
          { kind: 'sku', value: sku },
          { kind: 'damage', value: 'quarantining' },
        ],
      },
    ],
    actions: [
      { id: 'a1', title: 'Quarantine pallet #4', detail: 'Move to QA hold zone, attach yellow tag, log in WMS.', priority: 'high' },
      { id: 'a2', title: `Notify vendor of GTIN mismatch on ${sku}`, detail: 'Open dispute ticket and attach inspector audio + photos.', priority: 'high' },
      { id: 'a3', title: 'Escalate cold-chain breach (8.2 C)', detail: 'Page food-safety officer per SOP-CC-014.', priority: 'medium' },
      { id: 'a4', title: 'Re-count remaining 3 pallets', detail: `Verify whether short of ${Math.max(expected - received, 0)} units extends beyond pallet #4.`, priority: 'medium' },
    ],
    confidence: 0.94,
    wer: 0.061,
    vendorEmail: `Hi Vendor Team, during receiving today we identified a ${shortType.toLowerCase()} on ${sku} — expected ${expected} units, received ${received} units, with additional damage and a cold-chain excursion at 8.2 C. Pallet #4 has been quarantined and inspector audio plus photos are attached for your review. Please confirm corrective action and credit timeline within 48 hours.`,
  }
}

function VerbalExceptionTranscript({ d }: { d: Discrepancy }) {
  const t = buildTranscript(d)
  return (
    <div className="mt-3 rounded-lg bg-white border border-indigo-100 p-4 space-y-4">
      {/* Header */}
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div className="flex items-start gap-3">
          <div className="h-10 w-10 rounded-full bg-indigo-100 text-indigo-700 flex items-center justify-center">
            <Mic size={18} />
          </div>
          <div>
            <p className="text-xs font-semibold text-indigo-700 uppercase tracking-wide">Verbal Exception Transcript</p>
            <p className="text-sm font-semibold text-gray-900 flex items-center gap-2">
              <User size={14} className="text-gray-400" /> {t.inspectorName}
              <span className="text-xs font-normal text-gray-500">· {t.inspectorRole}</span>
            </p>
          </div>
        </div>
        <div className="text-xs text-gray-500 space-y-0.5">
          <div className="flex items-center gap-1"><Clock size={12} /> {t.recordedAt} · {t.duration}</div>
          <div className="flex items-center gap-1"><Mic size={12} /> {t.mic}</div>
        </div>
      </div>

      {/* Player */}
      <div className="flex items-center gap-3 rounded-lg bg-gray-50 border border-gray-200 px-3 py-2">
        <button className="h-8 w-8 rounded-full bg-indigo-600 text-white flex items-center justify-center hover:bg-indigo-700" title="Play audio">
          <Play size={14} />
        </button>
        <div className="flex-1 h-2 rounded-full bg-gray-200 overflow-hidden">
          <div className="h-full w-1/3 bg-indigo-500" />
        </div>
        <span className="text-xs font-mono text-gray-500">00:36 / {t.duration}</span>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap gap-2 text-xs">
        <span className={`px-2 py-0.5 rounded border ${entityClass('sku')}`}>SKU</span>
        <span className={`px-2 py-0.5 rounded border ${entityClass('qty')}`}>Quantity</span>
        <span className={`px-2 py-0.5 rounded border ${entityClass('damage')}`}>Damage</span>
        <span className={`px-2 py-0.5 rounded border ${entityClass('temp')}`}>Temperature</span>
      </div>

      {/* Diarized turns */}
      <div className="space-y-2">
        {t.turns.map((turn, i) => (
          <div key={i} className="flex gap-3">
            <div className="w-14 shrink-0 text-xs font-mono text-gray-400 pt-1">{turn.ts}</div>
            <div className="flex-1">
              <div className="text-xs font-semibold text-gray-700">
                {turn.speaker}
                <span className="font-normal text-gray-400"> · {turn.role}</span>
              </div>
              <div className="text-sm text-gray-800 leading-relaxed">
                {renderHighlighted(turn.text, turn.entities)}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Action items */}
      <div>
        <p className="text-xs font-semibold text-gray-700 uppercase tracking-wide mb-2">AI-Extracted Action Items</p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
          {t.actions.map((a) => (
            <div key={a.id} className="rounded-lg border border-gray-200 p-3 bg-gray-50 hover:bg-white transition-colors">
              <div className="flex items-start justify-between gap-2">
                <p className="text-sm font-semibold text-gray-900">{a.title}</p>
                <span className={`text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded-full font-semibold ${
                  a.priority === 'high'
                    ? 'bg-red-100 text-red-700'
                    : a.priority === 'medium'
                      ? 'bg-amber-100 text-amber-700'
                      : 'bg-gray-200 text-gray-700'
                }`}>
                  {a.priority}
                </span>
              </div>
              <p className="text-xs text-gray-600 mt-1">{a.detail}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Footer: confidence + WER */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-gray-600 border-t border-gray-100 pt-3">
        <div className="flex items-center gap-3">
          <span className="flex items-center gap-1"><ShieldCheck size={12} className="text-emerald-600" /> ASR confidence <strong className="text-gray-900">{(t.confidence * 100).toFixed(1)}%</strong></span>
          <span>WER <strong className="text-gray-900">{(t.wer * 100).toFixed(1)}%</strong></span>
          <span className="text-gray-400">Model: whisper-large-v3 · diarization: pyannote-3.1</span>
        </div>
        <div className="flex items-center gap-2">
          <button className="flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium rounded border border-gray-300 text-gray-700 hover:bg-gray-50">
            <RefreshCw size={12} /> Re-transcribe
          </button>
          <button className="flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium rounded border border-blue-200 text-blue-700 hover:bg-blue-50">
            <Send size={12} /> Send to Vendor
          </button>
          <button className="flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium rounded bg-emerald-600 text-white hover:bg-emerald-700">
            <CheckCircle size={12} /> Approve Action Items
          </button>
        </div>
      </div>

      {/* Auto-drafted vendor dispute */}
      <div className="rounded-lg border border-dashed border-indigo-200 bg-indigo-50/50 p-3">
        <div className="flex items-center justify-between mb-1">
          <p className="text-xs font-semibold text-indigo-700 uppercase tracking-wide">Auto-Drafted Vendor Dispute</p>
          <button
            className="flex items-center gap-1 text-xs text-indigo-700 hover:text-indigo-900 font-medium"
            onClick={() => { try { navigator.clipboard.writeText(t.vendorEmail) } catch { /* noop */ } }}
          >
            <Clipboard size={12} /> Copy
          </button>
        </div>
        <p className="text-sm text-gray-800 leading-relaxed whitespace-pre-line">{t.vendorEmail}</p>
      </div>
    </div>
  )
}
// ---------------------------------------------------------------------------

export default function DiscrepanciesPage() {
  const qc = useQueryClient()
  const [expandedId, setExpandedId] = useState<string | null>(null)
  const [toast, setToast] = useState<{ msg: string; type: 'success' | 'error' } | null>(null)

  const showToast = (msg: string, type: 'success' | 'error' = 'success') => {
    setToast({ msg, type })
    setTimeout(() => setToast(null), 3500)
  }

  const { data = [], isLoading } = useQuery<Discrepancy[]>({
    queryKey: ['discrepancies-all'],
    queryFn: () =>
      api
        .get('/discrepancies/receipts/all')
        .then((r) => r.data)
        .catch(() => [] as Discrepancy[]),
  })

  const resolveMutation = useMutation({
    mutationFn: (id: string) => api.patch(`/discrepancies/${id}`, { status: 'resolved' }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['discrepancies-all'] }); showToast('Discrepancy resolved') },
    onError: () => showToast('Failed to resolve discrepancy', 'error'),
  })

  const escalateMutation = useMutation({
    mutationFn: (id: string) => api.patch(`/discrepancies/${id}`, { status: 'escalated' }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['discrepancies-all'] }); showToast('Discrepancy escalated to manager') },
    onError: () => showToast('Failed to escalate discrepancy', 'error'),
  })

  return (
    <div className="p-8 space-y-6">
      {/* Toast */}
      {toast && (
        <div className={`fixed top-4 right-4 z-50 px-4 py-3 rounded-lg shadow-lg text-sm font-medium text-white transition-all ${toast.type === 'success' ? 'bg-green-600' : 'bg-red-600'}`}>
          {toast.type === 'success' ? <CheckCircle size={14} className="inline mr-2" /> : <AlertTriangle size={14} className="inline mr-2" />}
          {toast.msg}
        </div>
      )}

      <div>
        <h2 className="text-2xl font-bold text-gray-900">Discrepancies</h2>
        <p className="text-gray-500 text-sm mt-1">Quantity, SKU, and label discrepancy management</p>
      </div>

      {isLoading ? (
        <div className="flex items-center gap-2 text-gray-500">
          <RefreshCw size={16} className="animate-spin" /> Loading discrepancies...
        </div>
      ) : (
        <div className="bg-white rounded-xl shadow-sm overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b">
              <tr>
                <th className="px-6 py-3 text-left font-medium text-gray-600">SKU</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Type</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Severity</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Status</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Expected</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Received</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Variance</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">AI Confidence</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {data.length === 0 && (
                <tr>
                  <td colSpan={9} className="px-6 py-8 text-center text-gray-400">
                    <AlertTriangle size={32} className="mx-auto mb-2 opacity-30" />
                    No discrepancies found.
                  </td>
                </tr>
              )}
              {data.map((d) => (
                <>
                  <tr
                    key={d.id}
                    className="hover:bg-blue-50 cursor-pointer transition-colors"
                    onClick={() => setExpandedId(expandedId === d.id ? null : d.id)}
                  >
                    <td className="px-6 py-4 font-mono font-medium">{d.sku ?? '—'}</td>
                    <td className="px-6 py-4 capitalize">{formatLabel(d.discrepancy_type)}</td>
                    <td className="px-6 py-4">{severityBadge(d.severity)}</td>
                    <td className="px-6 py-4">{statusBadge(d.status)}</td>
                    <td className="px-6 py-4">{d.expected_quantity ?? '—'}</td>
                    <td className="px-6 py-4">{d.received_quantity ?? '—'}</td>
                    <td className="px-6 py-4">{varianceDisplay(d)}</td>
                    <td className="px-6 py-4">
                      {d.ai_detection_confidence != null ? (
                        <div
                          className="flex items-center gap-2 min-w-[120px]"
                          title={`AI is ${(d.ai_detection_confidence * 100).toFixed(0)}% confident this is a ${formatLabel(d.discrepancy_type)} based on document analysis`}
                        >
                          <div className="flex-1 h-2 rounded-full bg-gray-100 overflow-hidden">
                            <div
                              className={`h-full ${
                                d.ai_detection_confidence >= 0.9
                                  ? 'bg-emerald-500'
                                  : d.ai_detection_confidence >= 0.75
                                    ? 'bg-indigo-500'
                                    : 'bg-amber-500'
                              }`}
                              style={{ width: `${d.ai_detection_confidence * 100}%` }}
                            />
                          </div>
                          <span className="text-xs font-mono font-semibold text-gray-700 w-9 text-right">
                            {(d.ai_detection_confidence * 100).toFixed(0)}%
                          </span>
                        </div>
                      ) : '—'}
                    </td>
                    <td className="px-6 py-4" onClick={(e) => e.stopPropagation()}>
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => resolveMutation.mutate(d.id)}
                          disabled={resolveMutation.isPending || d.status === 'resolved'}
                          className="flex items-center gap-1 text-green-600 text-xs hover:text-green-700 font-medium disabled:opacity-40"
                          title="Mark as resolved"
                        >
                          <CheckCircle size={13} /> Resolve
                        </button>
                        <button
                          onClick={() => escalateMutation.mutate(d.id)}
                          disabled={escalateMutation.isPending || d.status === 'escalated'}
                          className="flex items-center gap-1 text-orange-600 text-xs hover:text-orange-700 font-medium disabled:opacity-40"
                          title="Escalate to manager"
                        >
                          <ArrowUpRight size={13} /> Escalate
                        </button>
                        <button
                          onClick={() => setExpandedId(expandedId === d.id ? null : d.id)}
                          className="flex items-center gap-1 text-blue-600 text-xs hover:text-blue-700 font-medium"
                          title="View AI analysis"
                        >
                          <MessageSquare size={13} />
                          {expandedId === d.id ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                        </button>
                      </div>
                    </td>
                  </tr>
                  {expandedId === d.id && (
                    <tr key={`${d.id}-detail`} className="bg-blue-50">
                      <td colSpan={9} className="px-6 py-4">
                        <div className="rounded-lg bg-white border border-blue-100 p-4 space-y-2">
                          <p className="text-xs font-semibold text-blue-700 uppercase tracking-wide">AI Analysis</p>
                          <p className="text-sm text-gray-700">{d.description}</p>
                          {d.ai_detection_confidence != null && (
                            <p className="text-xs text-gray-500">
                              The AI is{' '}
                              <strong>{(d.ai_detection_confidence * 100).toFixed(0)}%</strong> confident
                              this is a <strong>{formatLabel(d.discrepancy_type)}</strong> based on
                              packing list vs. received quantity analysis.
                              {d.discrepancy_type === 'sku_substitution' &&
                                ' A different SKU was detected — quantity may match but the product identity is wrong.'}
                            </p>
                          )}
                          <div className="flex gap-2 pt-1">
                            <span className="text-xs text-gray-400">Receipt: {d.receipt_id.slice(0, 8)}…</span>
                            {d.is_overridden && (
                              <span className="text-xs text-orange-600 font-medium">Override applied</span>
                            )}
                          </div>
                        </div>
                        <VerbalExceptionTranscript d={d} />
                      </td>
                    </tr>
                  )}
                </>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
