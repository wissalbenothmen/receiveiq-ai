import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Plus, Package, RefreshCw, Eye, CheckCircle, Mic, FileText } from 'lucide-react'
import api from '../api'
import { statusBadge } from '../components/Badge'

interface Receipt {
  id: string
  receipt_number: string
  status: string
  po_id: string | null
  vendor_id: string | null
  dock_id: string | null
  bol_shipper: string | null
  bol_consignee: string | null
  bol_pro_number: string | null
  bol_carrier: string | null
  bol_total_weight_kg: number | null
  bol_piece_count: number | null
  is_cross_dock_candidate: boolean
  cross_dock_savings_usd: number | null
  wms_sync_status: string | null
}

interface VoiceRecord {
  id: string
  voice_transcript: string | null
  transcript_status: string | null
  provider: string | null
  created_at: string | null
}

export default function ReceiptsPage() {
  const [showCreate, setShowCreate] = useState(false)
  const [dockId, setDockId] = useState('')
  const [notes, setNotes] = useState('')
  const [toast, setToast] = useState<string | null>(null)
  const [expandedReceipt, setExpandedReceipt] = useState<string | null>(null)
  const [voiceAudit, setVoiceAudit] = useState<Record<string, any> | null>(null)
  const [auditingId, setAuditingId] = useState<string | null>(null)
  const [pdfLoadingId, setPdfLoadingId] = useState<string | null>(null)
  const [voiceRecordsById, setVoiceRecordsById] = useState<Record<string, VoiceRecord[]>>({})
  const qc = useQueryClient()

  const loadVoiceRecords = async (id: string) => {
    try {
      const r = await api.get<VoiceRecord[]>(`/receipts/${id}/voice-records`)
      setVoiceRecordsById((prev) => ({ ...prev, [id]: r.data }))
    } catch {
      setVoiceRecordsById((prev) => ({ ...prev, [id]: [] }))
    }
  }

  const handleToggleExpand = (id: string) => {
    if (expandedReceipt === id) {
      setExpandedReceipt(null)
    } else {
      setExpandedReceipt(id)
      if (!voiceRecordsById[id]) loadVoiceRecords(id)
    }
  }

  const showToast = (msg: string) => { setToast(msg); setTimeout(() => setToast(null), 3000) }

  const runVoiceAudit = async (id: string) => {
    setAuditingId(id)
    try {
      const r = await api.post(`/receipts/${id}/voice-audit`)
      setVoiceAudit({ id, ...r.data })
      showToast(`Audit complete: ${r.data.decision ?? 'done'}`)
    } catch (e: any) {
      showToast(e?.response?.data?.detail ?? 'Audit failed')
    } finally {
      setAuditingId(null)
    }
  }

  const downloadInspectionPdf = async (id: string, receiptNumber: string) => {
    setPdfLoadingId(id)
    try {
      const r = await api.get(`/receipts/${id}/inspection-brief.pdf`, { responseType: 'blob' })
      const url = URL.createObjectURL(new Blob([r.data], { type: 'application/pdf' }))
      const a = document.createElement('a')
      a.href = url
      a.download = `inspection-brief-${receiptNumber}.pdf`
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
      showToast('Inspection brief downloaded')
    } catch (e: any) {
      showToast(e?.response?.data?.detail ?? 'PDF download failed')
    } finally {
      setPdfLoadingId(null)
    }
  }

  const { data: receipts = [], isLoading } = useQuery<Receipt[]>({
    queryKey: ['receipts'],
    queryFn: () => api.get('/receipts').then((r) => r.data),
  })

  const createMutation = useMutation({
    mutationFn: (body: { dock_id?: string; notes?: string }) => api.post('/receipts', body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['receipts'] })
      setShowCreate(false)
      setDockId('')
      setNotes('')
      showToast('Receipt created successfully')
    },
  })

  return (
    <div className="p-8 space-y-6">
      {toast && (
        <div className="fixed top-4 right-4 z-50 px-4 py-3 rounded-lg shadow-lg text-sm font-medium text-white bg-green-600 flex items-center gap-2">
          <CheckCircle size={14} /> {toast}
        </div>
      )}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Shipment Receipts</h2>
          <p className="text-gray-500 text-sm mt-1">Manage inbound shipment receiving workflow</p>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 transition-colors"
        >
          <Plus size={16} /> New Receipt
        </button>
      </div>

      {showCreate && (
        <div className="bg-white rounded-xl shadow-sm p-6 border border-blue-100 space-y-4">
          <h3 className="font-semibold text-gray-900">Create New Receipt</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Dock ID</label>
              <input
                value={dockId}
                onChange={(e) => setDockId(e.target.value)}
                className="w-full border rounded-lg px-3 py-2 text-sm"
                placeholder="e.g. DOCK-01"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Notes</label>
              <input
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full border rounded-lg px-3 py-2 text-sm"
                placeholder="Optional notes"
              />
            </div>
          </div>
          <div className="flex gap-3">
            <button
              onClick={() => createMutation.mutate({ dock_id: dockId || undefined, notes: notes || undefined })}
              disabled={createMutation.isPending}
              className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-60"
            >
              {createMutation.isPending ? 'Creating...' : 'Create Receipt'}
            </button>
            <button onClick={() => setShowCreate(false)} className="text-gray-500 text-sm px-4 py-2 hover:text-gray-700">
              Cancel
            </button>
          </div>
        </div>
      )}

      {isLoading ? (
        <div className="flex items-center gap-2 text-gray-500">
          <RefreshCw size={16} className="animate-spin" /> Loading receipts...
        </div>
      ) : (
        <div className="bg-white rounded-xl shadow-sm overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b">
              <tr>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Receipt #</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Status</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Dock</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Carrier</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Pieces</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Weight (kg)</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Cross-Dock</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">WMS Sync</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {receipts.length === 0 && (
                <tr>
                  <td colSpan={9} className="px-6 py-8 text-center text-gray-400">
                    <Package size={32} className="mx-auto mb-2 opacity-30" />
                    No receipts yet. Create your first receipt.
                  </td>
                </tr>
              )}
              {receipts.map((r) => (
                <>
                  <tr
                    key={r.id}
                    className="hover:bg-blue-50 cursor-pointer transition-colors"
                    onClick={() => handleToggleExpand(r.id)}
                  >
                    <td className="px-6 py-4 font-mono font-medium text-blue-700">{r.receipt_number}</td>
                    <td className="px-6 py-4">{statusBadge(r.status)}</td>
                    <td className="px-6 py-4 text-gray-600">{r.dock_id ?? '—'}</td>
                    <td className="px-6 py-4 text-gray-600">{r.bol_carrier ?? '—'}</td>
                    <td className="px-6 py-4 text-gray-700">{r.bol_piece_count ?? '—'}</td>
                    <td className="px-6 py-4 text-gray-700">{r.bol_total_weight_kg ?? '—'}</td>
                    <td className="px-6 py-4">
                      {r.is_cross_dock_candidate ? (
                        <span className="text-green-600 font-medium">
                          ✓ {new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(r.cross_dock_savings_usd ?? 0)} saved
                        </span>
                      ) : (
                        <span className="text-gray-400">—</span>
                      )}
                    </td>
                    <td className="px-6 py-4">
                      {r.wms_sync_status
                        ? statusBadge(r.wms_sync_status)
                        : <span className="text-gray-400 text-xs">Not Synced</span>}
                    </td>
                    <td className="px-6 py-4" onClick={(e) => e.stopPropagation()}>
                      <button
                        onClick={() => handleToggleExpand(r.id)}
                        className="flex items-center gap-1 text-blue-600 text-xs hover:text-blue-700 font-medium"
                      >
                        <Eye size={13} /> Details
                      </button>
                    </td>
                  </tr>
                  {expandedReceipt === r.id && (
                    <tr key={`${r.id}-detail`} className="bg-blue-50">
                      <td colSpan={9} className="px-6 py-4">
                        <div className="bg-white rounded-lg border border-blue-100 p-4 grid grid-cols-2 sm:grid-cols-4 gap-4 text-sm">
                          <div>
                            <p className="text-xs text-gray-500 uppercase tracking-wide">BOL Shipper</p>
                            <p className="font-medium text-gray-900 mt-1">{r.bol_shipper ?? '—'}</p>
                          </div>
                          <div>
                            <p className="text-xs text-gray-500 uppercase tracking-wide">BOL Consignee</p>
                            <p className="font-medium text-gray-900 mt-1">{r.bol_consignee ?? '—'}</p>
                          </div>
                          <div>
                            <p className="text-xs text-gray-500 uppercase tracking-wide">PRO Number</p>
                            <p className="font-medium text-gray-900 mt-1">{r.bol_pro_number ?? '—'}</p>
                          </div>
                          <div>
                            <p className="text-xs text-gray-500 uppercase tracking-wide">PO Linked</p>
                            <p className="font-mono text-gray-900 mt-1 text-xs">{r.po_id ? r.po_id.slice(0, 8) + '…' : '—'}</p>
                          </div>
                        </div>
                        {/* Voice Transcript Viewer */}
                        <div className="mt-4 bg-white rounded-lg border-l-4 border-blue-500 border-t border-r border-b border-blue-100 p-4">
                          <h4 className="text-sm font-semibold text-gray-900 flex items-center gap-2 mb-2">
                            <Mic size={14} className="text-blue-600" /> 🎙️ Voice Transcript
                          </h4>
                          {voiceRecordsById[r.id] === undefined ? (
                            <p className="text-xs text-gray-400">Loading transcripts…</p>
                          ) : voiceRecordsById[r.id].length === 0 ? (
                            <p className="text-xs text-gray-500">No voice inspection recorded for this receipt yet.</p>
                          ) : (
                            <>
                              <div className="flex items-center gap-3 flex-wrap text-xs text-gray-500 mb-2">
                                <span className="font-medium text-gray-700">Latest transcript</span>
                                {voiceRecordsById[r.id][0].provider && (
                                  <span className="px-2 py-0.5 bg-blue-50 text-blue-700 rounded border border-blue-100">
                                    {voiceRecordsById[r.id][0].provider}
                                  </span>
                                )}
                                {voiceRecordsById[r.id][0].created_at && (
                                  <span>{new Date(voiceRecordsById[r.id][0].created_at!).toLocaleString()}</span>
                                )}
                                {voiceRecordsById[r.id].length > 1 && (
                                  <span className="text-gray-400">+{voiceRecordsById[r.id].length - 1} earlier</span>
                                )}
                              </div>
                              <pre className="whitespace-pre-wrap text-sm text-gray-800 bg-gray-50 border border-gray-200 rounded p-3 font-sans leading-relaxed max-h-64 overflow-auto">
                                {voiceRecordsById[r.id][0].voice_transcript || '— empty transcript —'}
                              </pre>
                            </>
                          )}
                        </div>
                        <div className="mt-4 flex flex-wrap gap-3">
                          <button
                            onClick={() => runVoiceAudit(r.id)}
                            disabled={auditingId === r.id}
                            className="flex items-center gap-2 bg-purple-600 text-white px-3 py-2 rounded-lg text-xs font-medium hover:bg-purple-700 disabled:opacity-60"
                          >
                            <Mic size={13} /> {auditingId === r.id ? 'Auditing…' : '🎙️ Receiving Audit'}
                          </button>
                          <button
                            onClick={() => downloadInspectionPdf(r.id, r.receipt_number)}
                            disabled={pdfLoadingId === r.id}
                            className="flex items-center gap-2 bg-blue-600 text-white px-3 py-2 rounded-lg text-xs font-medium hover:bg-blue-700 disabled:opacity-60"
                          >
                            <FileText size={13} /> {pdfLoadingId === r.id ? 'Generating…' : '📄 Inspection Brief PDF'}
                          </button>
                        </div>
                        {voiceAudit && voiceAudit.id === r.id && (
                          <div className="mt-4 bg-white rounded-lg border border-purple-200 p-4 text-sm space-y-2">
                            <div className="flex flex-wrap gap-4">
                              <div>
                                <span className="text-xs uppercase text-gray-500">Decision</span>
                                <p className="font-semibold text-purple-700">{voiceAudit.decision ?? '—'}</p>
                              </div>
                              <div>
                                <span className="text-xs uppercase text-gray-500">Mode</span>
                                <p className="font-medium text-gray-700">{voiceAudit.mode ?? '—'}</p>
                              </div>
                              <div>
                                <span className="text-xs uppercase text-gray-500">Qty Drift</span>
                                <p className={`font-semibold ${voiceAudit.qty_drift ? 'text-red-600' : 'text-green-600'}`}>{voiceAudit.qty_drift ? 'YES' : 'NO'}</p>
                              </div>
                              <div>
                                <span className="text-xs uppercase text-gray-500">Cold-Chain Breach</span>
                                <p className={`font-semibold ${voiceAudit.unrecorded_cold_chain_breach ? 'text-red-600' : 'text-green-600'}`}>{voiceAudit.unrecorded_cold_chain_breach ? 'YES' : 'NO'}</p>
                              </div>
                              <div>
                                <span className="text-xs uppercase text-gray-500">Missing Damage</span>
                                <p className={`font-semibold ${voiceAudit.missing_damage_record ? 'text-red-600' : 'text-green-600'}`}>{voiceAudit.missing_damage_record ? 'YES' : 'NO'}</p>
                              </div>
                            </div>
                            {Array.isArray(voiceAudit.talking_points) && voiceAudit.talking_points.length > 0 && (
                              <div className="pt-2 border-t border-purple-100">
                                <p className="text-xs uppercase text-gray-500 mb-1">Talking Points</p>
                                <ul className="list-disc list-inside text-gray-700 space-y-0.5">
                                  {voiceAudit.talking_points.map((t: string, i: number) => (<li key={i}>{t}</li>))}
                                </ul>
                              </div>
                            )}
                          </div>
                        )}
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
