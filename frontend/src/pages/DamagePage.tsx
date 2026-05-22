import { useState, useRef } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Camera, Plus, Upload, X, CheckCircle, AlertTriangle, XCircle, Sparkles, ShieldAlert, Image as ImageIcon } from 'lucide-react'
import api from '../api'
import Badge from '../components/Badge'

interface DamageResult {
  id: string
  receipt_id: string
  recommended_action: string
  severity_score: number
  damage_types: string[]
  ai_confidence: number
  ai_notes: string | null
}

interface DamageHistory {
  id: string
  shipment_id: string
  damage_type: string
  severity_score: number
  recommended_action: string
  gpt_reasoning: string | null
  insurance_claim_eligible: string
  affected_skus: string[] | null
  affected_qty: number | null
  photo_urls: string[] | null
}

const actionStyle = (action: string) => {
  if (action === 'reject') return 'bg-red-50 border-red-200 text-red-700'
  if (action === 'accept_with_reserve') return 'bg-amber-50 border-amber-200 text-amber-700'
  return 'bg-emerald-50 border-emerald-200 text-emerald-700'
}
const actionLabel = (action: string) => {
  if (action === 'reject') return 'Reject'
  if (action === 'accept_with_reserve') return 'Accept w/ Reserve'
  return 'Accept'
}
const severityBarColor = (s: number) => {
  if (s >= 61) return 'bg-red-500'
  if (s >= 26) return 'bg-amber-500'
  return 'bg-emerald-500'
}

const scoreBadge = (score: number) => {
  if (score <= 25) return { label: 'Accept', variant: 'green' as const, icon: <CheckCircle size={14} /> }
  if (score <= 60) return { label: 'Accept with Reserve', variant: 'yellow' as const, icon: <AlertTriangle size={14} /> }
  return { label: 'Reject', variant: 'red' as const, icon: <XCircle size={14} /> }
}

export default function DamagePage() {
  const [receiptId, setReceiptId] = useState('')
  const [selectedFiles, setSelectedFiles] = useState<File[]>([])
  const [previews, setPreviews] = useState<string[]>([])
  const [showForm, setShowForm] = useState(false)
  const [result, setResult] = useState<DamageResult | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const qc = useQueryClient()

  const { data: history = [] } = useQuery<DamageHistory[]>({
    queryKey: ['damage-all'],
    queryFn: () => api.get('/damage').then((r) => r.data).catch(() => [] as DamageHistory[]),
    refetchInterval: 60_000,
  })

  const submitMutation = useMutation({
    mutationFn: (body: { receipt_id: string; photo_urls: string[] }) =>
      api.post('/damage', body).then((r) => r.data),
    onSuccess: (data: DamageResult) => {
      setResult(data)
      qc.invalidateQueries({ queryKey: ['damage-all'] })
      setShowForm(false)
      setSelectedFiles([])
      setPreviews([])
      setReceiptId('')
    },
  })

  const handleFiles = (files: FileList | null) => {
    if (!files) return
    const arr = Array.from(files).slice(0, 20)
    setSelectedFiles(arr)
    const urls = arr.map((f) => URL.createObjectURL(f))
    setPreviews(urls)
  }

  const removeFile = (idx: number) => {
    setSelectedFiles((prev) => prev.filter((_, i) => i !== idx))
    setPreviews((prev) => prev.filter((_, i) => i !== idx))
  }

  const handleSubmit = () => {
    // In demo mode we pass placeholder URLs derived from file names
    const urls = selectedFiles.map(
      (f) => `https://storage.receiveiq.demo/damage/${Date.now()}-${f.name}`
    )
    submitMutation.mutate({ receipt_id: receiptId, photo_urls: urls })
  }

  return (
    <div className="p-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Damage Assessment</h2>
          <p className="text-gray-500 text-sm mt-1">
            AI-powered photo analysis — assess damage severity and generate vendor claims
          </p>
        </div>
        <button
          onClick={() => setShowForm(true)}
          className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700"
        >
          <Plus size={16} /> New Assessment
        </button>
      </div>

      {showForm && (
        <div className="bg-white rounded-xl shadow-sm p-6 border border-blue-100 space-y-4">
          <h3 className="font-semibold text-gray-900">Submit Damage Photos</h3>
          <div className="grid grid-cols-1 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Receipt ID</label>
              <input
                value={receiptId}
                onChange={(e) => setReceiptId(e.target.value)}
                className="w-full border rounded-lg px-3 py-2 text-sm"
                placeholder="UUID of receipt"
              />
            </div>

            {/* File Upload Widget */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Damage Photos (max 20 images)
              </label>
              <div
                className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center cursor-pointer hover:border-blue-400 hover:bg-blue-50 transition-colors"
                onClick={() => fileInputRef.current?.click()}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault()
                  handleFiles(e.dataTransfer.files)
                }}
              >
                <Upload size={32} className="mx-auto mb-2 text-gray-400" />
                <p className="text-sm text-gray-600 font-medium">
                  Drag &amp; drop photos here, or click to browse
                </p>
                <p className="text-xs text-gray-400 mt-1">
                  Supports JPG, PNG, WEBP — up to 20 images
                </p>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  multiple
                  className="hidden"
                  onChange={(e) => handleFiles(e.target.files)}
                  capture="environment"
                />
              </div>

              {previews.length > 0 && (
                <div className="mt-3 grid grid-cols-4 sm:grid-cols-6 gap-2">
                  {previews.map((src, idx) => (
                    <div key={idx} className="relative group">
                      <img
                        src={src}
                        alt={`Damage photo ${idx + 1}`}
                        className="w-full aspect-square object-cover rounded-lg border"
                      />
                      <button
                        type="button"
                        onClick={() => removeFile(idx)}
                        className="absolute -top-1 -right-1 bg-red-500 text-white rounded-full p-0.5 opacity-0 group-hover:opacity-100 transition-opacity"
                      >
                        <X size={10} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="flex gap-3">
            <button
              onClick={handleSubmit}
              disabled={submitMutation.isPending || !receiptId || selectedFiles.length === 0}
              className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-60 flex items-center gap-2"
            >
              {submitMutation.isPending ? (
                <>
                  <span className="inline-block w-3 h-3 border-2 border-white border-t-transparent rounded-full animate-spin" />
                  AI Analyzing...
                </>
              ) : (
                'Submit & Analyze'
              )}
            </button>
            <button
              onClick={() => { setShowForm(false); setSelectedFiles([]); setPreviews([]) }}
              className="text-gray-500 text-sm px-4 py-2 hover:text-gray-700"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {/* AI Output Panel */}
      {result && (
        <div className="bg-white rounded-xl shadow-sm p-6 border border-blue-100">
          <h3 className="font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <Camera size={18} className="text-blue-600" />
            AI Analysis Result
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="bg-gray-50 rounded-lg p-4">
              <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Severity Score</p>
              <p className="text-3xl font-bold text-gray-900">{result.severity_score}</p>
              <p className="text-xs text-gray-400 mt-1">out of 100</p>
            </div>
            <div className="bg-gray-50 rounded-lg p-4">
              <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Recommendation</p>
              <div className="mt-1 flex items-center gap-2">
                {(() => {
                  const { label, variant, icon } = scoreBadge(result.severity_score)
                  return (
                    <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-sm font-medium
                      ${variant === 'green' ? 'bg-green-100 text-green-800' : variant === 'yellow' ? 'bg-yellow-100 text-yellow-800' : 'bg-red-100 text-red-800'}`}>
                      {icon}{label}
                    </span>
                  )
                })()}
              </div>
            </div>
            <div className="bg-gray-50 rounded-lg p-4">
              <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">AI Confidence</p>
              <p className="text-3xl font-bold text-blue-600">
                {result.ai_confidence != null ? `${(result.ai_confidence * 100).toFixed(0)}%` : '—'}
              </p>
            </div>
          </div>

          {result.damage_types && result.damage_types.length > 0 && (
            <div className="mt-4">
              <p className="text-sm font-medium text-gray-700 mb-2">Detected Damage Types</p>
              <div className="flex flex-wrap gap-2">
                {result.damage_types.map((dt) => (
                  <span key={dt} className="px-2.5 py-0.5 bg-orange-100 text-orange-800 rounded-full text-xs font-medium capitalize">
                    {dt.replace(/_/g, ' ')}
                  </span>
                ))}
              </div>
            </div>
          )}

          {result.ai_notes && (
            <div className="mt-4 bg-blue-50 rounded-lg p-3 text-sm text-blue-800">
              <strong>AI Notes:</strong> {result.ai_notes}
            </div>
          )}
        </div>
      )}

      {!result && !showForm && history.length > 0 && (
        <div className="bg-white rounded-xl shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between bg-gradient-to-r from-indigo-50/40 to-transparent">
            <div className="flex items-center gap-2">
              <Sparkles size={16} className="text-indigo-600" />
              <h3 className="text-sm font-semibold text-gray-900">Recent AI Damage Assessments</h3>
              <span className="px-2 py-0.5 text-[10px] font-semibold rounded-full bg-indigo-100 text-indigo-700 uppercase tracking-wide">GPT-4.1 Mini Vision</span>
            </div>
            <span className="text-xs text-gray-400">{history.length} assessments</span>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-px bg-gray-100">
            {history.map((h) => {
              return (
                <div key={h.id} className="bg-white p-5 hover:bg-gray-50 transition-colors">
                  <div className="flex items-start justify-between gap-3 mb-3">
                    <div className="flex items-center gap-2">
                      <div className="w-9 h-9 rounded-lg bg-indigo-100 text-indigo-700 flex items-center justify-center">
                        <Camera size={16} />
                      </div>
                      <div>
                        <p className="text-xs uppercase tracking-wide text-gray-500">Damage Type</p>
                        <p className="text-sm font-semibold text-gray-900 capitalize">{h.damage_type.replace(/_/g, ' ')}</p>
                      </div>
                    </div>
                    <span className={`text-xs font-semibold px-2.5 py-1 rounded-full border ${actionStyle(h.recommended_action)}`}>
                      {actionLabel(h.recommended_action)}
                    </span>
                  </div>
                  <div className="mb-3">
                    <div className="flex items-center justify-between text-xs text-gray-500 mb-1">
                      <span>Severity Score (AI)</span>
                      <span className="font-mono font-semibold text-gray-900">{h.severity_score.toFixed(0)} / 100</span>
                    </div>
                    <div className="h-2 rounded-full bg-gray-100 overflow-hidden">
                      <div className={`h-full ${severityBarColor(h.severity_score)}`} style={{ width: `${Math.min(h.severity_score, 100)}%` }} />
                    </div>
                  </div>
                  {h.gpt_reasoning && (
                    <div className="rounded-lg bg-indigo-50/70 border border-indigo-100 p-3 mb-3">
                      <div className="flex items-center gap-1.5 mb-1">
                        <Sparkles size={11} className="text-indigo-600" />
                        <p className="text-[10px] font-semibold text-indigo-700 uppercase tracking-wide">GPT-4.1 Mini Reasoning</p>
                      </div>
                      <p className="text-xs text-gray-700 leading-relaxed line-clamp-3">{h.gpt_reasoning}</p>
                    </div>
                  )}
                  <div className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-3">
                      {h.photo_urls && h.photo_urls.length > 0 && (
                        <span className="flex items-center gap-1 text-gray-500">
                          <ImageIcon size={11} /> {h.photo_urls.length} photos
                        </span>
                      )}
                      {h.affected_qty != null && h.affected_qty > 0 && (
                        <span className="text-gray-500">
                          {h.affected_qty} units affected
                        </span>
                      )}
                    </div>
                    {h.insurance_claim_eligible === 'true' && (
                      <span className="flex items-center gap-1 text-red-600 font-medium">
                        <ShieldAlert size={11} /> Claim eligible
                      </span>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {!result && !showForm && history.length === 0 && (
        <div className="bg-white rounded-xl shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b bg-gray-50">
            <p className="text-sm text-gray-600">
              Click "New Assessment" to upload damage photos and get an AI-powered severity score.
            </p>
          </div>
          <div className="p-8 text-center text-gray-400">
            <Camera size={48} className="mx-auto mb-3 opacity-20" />
            <p className="text-sm">No assessments yet.</p>
            <p className="text-xs mt-1">
              GPT-4.1 Mini vision classifies: crush, puncture, moisture, temperature, contamination
            </p>
          </div>
        </div>
      )}

      <div className="bg-blue-50 rounded-xl p-6 border border-blue-100">
        <h3 className="font-semibold text-blue-900 mb-3">AI Damage Scoring Guide</h3>
        <div className="grid grid-cols-3 gap-4 text-sm">
          <div className="bg-white rounded-lg p-3">
            <Badge label="Accept" variant="green" />
            <p className="mt-2 text-gray-600">Score 0–25: No significant damage, safe to accept</p>
          </div>
          <div className="bg-white rounded-lg p-3">
            <Badge label="Accept with Reserve" variant="yellow" />
            <p className="mt-2 text-gray-600">Score 26–60: Minor damage, document for vendor claim</p>
          </div>
          <div className="bg-white rounded-lg p-3">
            <Badge label="Reject" variant="red" />
            <p className="mt-2 text-gray-600">Score 61–100: Safety risk or significant value loss</p>
          </div>
        </div>
      </div>
    </div>
  )
}
