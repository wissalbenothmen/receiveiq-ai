import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Truck, Plus, RefreshCw, TrendingUp, Eye, CheckCircle } from 'lucide-react'
import api from '../api'
import Badge from '../components/Badge'

interface Vendor {
  id: string
  name: string
  vendor_code: string
  contact_email: string | null
  compliance_score: number | null
  on_time_delivery_score: number | null
  quantity_accuracy_score: number | null
  label_compliance_score: number | null
  damage_rate_score: number | null
  total_shipments: number
  is_active: boolean
}

const scoreColor = (score: number | null) => {
  if (score == null) return 'gray'
  if (score >= 90) return 'green'
  if (score >= 75) return 'yellow'
  return 'red'
}

export default function VendorsPage() {
  const [showCreate, setShowCreate] = useState(false)
  const [name, setName] = useState('')
  const [code, setCode] = useState('')
  const [email, setEmail] = useState('')
  const [toast, setToast] = useState<string | null>(null)
  const [expandedVendor, setExpandedVendor] = useState<string | null>(null)
  const qc = useQueryClient()

  const showToast = (msg: string) => { setToast(msg); setTimeout(() => setToast(null), 3000) }

  const { data: vendors = [], isLoading } = useQuery<Vendor[]>({
    queryKey: ['vendors'],
    queryFn: () => api.get('/vendors').then((r) => r.data),
  })

  const createMutation = useMutation({
    mutationFn: (body: { name: string; vendor_code: string; contact_email?: string }) =>
      api.post('/vendors', body),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['vendors'] }); setShowCreate(false); setName(''); setCode(''); setEmail('') },
  })

  const refreshScoreMutation = useMutation({
    mutationFn: (vendorId: string) => api.post(`/vendors/${vendorId}/refresh-score`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['vendors'] }); showToast('Compliance score refreshed') },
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
          <h2 className="text-2xl font-bold text-gray-900">Vendor Management</h2>
          <p className="text-gray-500 text-sm mt-1">90-day rolling compliance scores — on-time delivery, quantity accuracy, and label compliance</p>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700"
        >
          <Plus size={16} /> Add Vendor
        </button>
      </div>

      {showCreate && (
        <div className="bg-white rounded-xl shadow-sm p-6 border border-blue-100 space-y-4">
          <h3 className="font-semibold text-gray-900">Add Vendor</h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Name *</label>
              <input value={name} onChange={(e) => setName(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Vendor Code *</label>
              <input value={code} onChange={(e) => setCode(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Contact Email</label>
              <input value={email} onChange={(e) => setEmail(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm" type="email" />
            </div>
          </div>
          <div className="flex gap-3">
            <button
              onClick={() => createMutation.mutate({ name, vendor_code: code, contact_email: email || undefined })}
              disabled={createMutation.isPending || !name || !code}
              className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-60"
            >
              {createMutation.isPending ? 'Creating...' : 'Create Vendor'}
            </button>
            <button onClick={() => setShowCreate(false)} className="text-gray-500 text-sm px-4 py-2">Cancel</button>
          </div>
        </div>
      )}

      {isLoading ? (
        <div className="flex items-center gap-2 text-gray-500">
          <RefreshCw size={16} className="animate-spin" /> Loading vendors...
        </div>
      ) : (
        <div className="bg-white rounded-xl shadow-sm overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b">
              <tr>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Vendor</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Code</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Compliance</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">On-Time</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Qty Accuracy</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Label</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Shipments</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {vendors.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-6 py-8 text-center text-gray-400">
                    <Truck size={32} className="mx-auto mb-2 opacity-30" />
                    No vendors yet.
                  </td>
                </tr>
              )}
              {vendors.map((v) => (
                <>
                  <tr
                    key={v.id}
                    className="hover:bg-blue-50 cursor-pointer transition-colors"
                    onClick={() => setExpandedVendor(expandedVendor === v.id ? null : v.id)}
                  >
                    <td className="px-6 py-4 font-medium text-blue-700">{v.name}</td>
                    <td className="px-6 py-4 font-mono text-gray-600">{v.vendor_code}</td>
                    <td className="px-6 py-4">
                      {v.compliance_score != null ? (
                        <Badge label={`${v.compliance_score.toFixed(1)}%`} variant={scoreColor(v.compliance_score)} />
                      ) : <span className="text-gray-400">—</span>}
                    </td>
                    <td className="px-6 py-4 text-gray-600">{v.on_time_delivery_score?.toFixed(1) ?? '—'}</td>
                    <td className="px-6 py-4 text-gray-600">{v.quantity_accuracy_score?.toFixed(1) ?? '—'}</td>
                    <td className="px-6 py-4 text-gray-600">{v.label_compliance_score?.toFixed(1) ?? '—'}</td>
                    <td className="px-6 py-4 text-gray-700">{v.total_shipments}</td>
                    <td className="px-6 py-4" onClick={(e) => e.stopPropagation()}>
                      <div className="flex items-center gap-3">
                        <button
                          onClick={() => refreshScoreMutation.mutate(v.id)}
                          className="flex items-center gap-1 text-blue-600 text-xs hover:text-blue-700 font-medium"
                        >
                          <TrendingUp size={13} /> Refresh Score
                        </button>
                        <button
                          onClick={() => setExpandedVendor(expandedVendor === v.id ? null : v.id)}
                          className="flex items-center gap-1 text-gray-500 text-xs hover:text-gray-700 font-medium"
                        >
                          <Eye size={13} /> Details
                        </button>
                      </div>
                    </td>
                  </tr>
                  {expandedVendor === v.id && (
                    <tr key={`${v.id}-detail`} className="bg-blue-50">
                      <td colSpan={8} className="px-6 py-4">
                        <div className="bg-white rounded-lg border border-blue-100 p-4 grid grid-cols-2 sm:grid-cols-4 gap-4 text-sm">
                          <div>
                            <p className="text-xs text-gray-500 uppercase tracking-wide">Contact Email</p>
                            <p className="font-medium text-gray-900 mt-1">{v.contact_email ?? '—'}</p>
                          </div>
                          <div>
                            <p className="text-xs text-gray-500 uppercase tracking-wide">Damage Rate Score</p>
                            <p className="font-medium text-gray-900 mt-1">{v.damage_rate_score?.toFixed(1) ?? '—'}</p>
                          </div>
                          <div>
                            <p className="text-xs text-gray-500 uppercase tracking-wide">Active</p>
                            <p className="font-medium mt-1">{v.is_active ? <Badge label="Active" variant="green" /> : <Badge label="Inactive" variant="gray" />}</p>
                          </div>
                          <div>
                            <p className="text-xs text-gray-500 uppercase tracking-wide">Total Shipments</p>
                            <p className="font-medium text-gray-900 mt-1">{v.total_shipments}</p>
                          </div>
                        </div>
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
