import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { ClipboardList, Plus, RefreshCw, Eye } from 'lucide-react'
import api from '../api'
import { statusBadge } from '../components/Badge'

const formatUSD = (val: number) =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(val)

interface PO {
  id: string
  po_number: string
  vendor_id: string
  status: string
  expected_delivery_date: string | null
  ship_to_dock: string | null
  total_value_usd: number | null
  notes: string | null
}

export default function PurchaseOrdersPage() {
  const [showCreate, setShowCreate] = useState(false)
  const [poNumber, setPoNumber] = useState('')
  const [vendorId, setVendorId] = useState('')
  const [expandedPO, setExpandedPO] = useState<string | null>(null)
  const qc = useQueryClient()

  const { data: pos = [], isLoading } = useQuery<PO[]>({
    queryKey: ['purchase-orders'],
    queryFn: () => api.get('/purchase-orders').then((r) => r.data),
  })

  const createMutation = useMutation({
    mutationFn: (body: { po_number: string; vendor_id: string }) =>
      api.post('/purchase-orders', body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['purchase-orders'] })
      setShowCreate(false)
      setPoNumber('')
      setVendorId('')
    },
  })

  return (
    <div className="p-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Purchase Orders</h2>
          <p className="text-gray-500 text-sm mt-1">Track PO fulfillment and receipt matching</p>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700"
        >
          <Plus size={16} /> Create PO
        </button>
      </div>

      {showCreate && (
        <div className="bg-white rounded-xl shadow-sm p-6 border border-blue-100 space-y-4">
          <h3 className="font-semibold text-gray-900">Create Purchase Order</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">PO Number *</label>
              <input value={poNumber} onChange={(e) => setPoNumber(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm" placeholder="PO-2026-001" />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Vendor ID *</label>
              <input value={vendorId} onChange={(e) => setVendorId(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm" placeholder="UUID" />
            </div>
          </div>
          <div className="flex gap-3">
            <button
              onClick={() => createMutation.mutate({ po_number: poNumber, vendor_id: vendorId })}
              disabled={createMutation.isPending || !poNumber || !vendorId}
              className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-60"
            >
              {createMutation.isPending ? 'Creating...' : 'Create PO'}
            </button>
            <button onClick={() => setShowCreate(false)} className="text-gray-500 text-sm px-4 py-2">Cancel</button>
          </div>
        </div>
      )}

      {isLoading ? (
        <div className="flex items-center gap-2 text-gray-500">
          <RefreshCw size={16} className="animate-spin" /> Loading purchase orders...
        </div>
      ) : (
        <div className="bg-white rounded-xl shadow-sm overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b">
              <tr>
                <th className="px-6 py-3 text-left font-medium text-gray-600">PO Number</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Status</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Expected Delivery</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Dock</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Value (USD)</th>
                <th className="px-6 py-3 text-left font-medium text-gray-600">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {pos.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-6 py-8 text-center text-gray-400">
                    <ClipboardList size={32} className="mx-auto mb-2 opacity-30" />
                    No purchase orders yet.
                  </td>
                </tr>
              )}
              {pos.map((po) => (
                <>
                  <tr
                    key={po.id}
                    className="hover:bg-blue-50 cursor-pointer transition-colors"
                    onClick={() => setExpandedPO(expandedPO === po.id ? null : po.id)}
                  >
                    <td className="px-6 py-4 font-mono font-medium text-blue-700">{po.po_number}</td>
                    <td className="px-6 py-4">{statusBadge(po.status)}</td>
                    <td className="px-6 py-4 text-gray-600">{po.expected_delivery_date ?? '—'}</td>
                    <td className="px-6 py-4 text-gray-600">{po.ship_to_dock ?? '—'}</td>
                    <td className="px-6 py-4 text-gray-700 font-medium">
                      {po.total_value_usd ? formatUSD(po.total_value_usd) : '—'}
                    </td>
                    <td className="px-6 py-4" onClick={(e) => e.stopPropagation()}>
                      <button
                        onClick={() => setExpandedPO(expandedPO === po.id ? null : po.id)}
                        className="flex items-center gap-1 text-blue-600 text-xs hover:text-blue-700 font-medium"
                      >
                        <Eye size={13} /> Details
                      </button>
                    </td>
                  </tr>
                  {expandedPO === po.id && (
                    <tr key={`${po.id}-detail`} className="bg-blue-50">
                      <td colSpan={6} className="px-6 py-4">
                        <div className="bg-white rounded-lg border border-blue-100 p-4 text-sm space-y-2">
                          <p className="text-xs font-semibold text-blue-700 uppercase tracking-wide">PO Details</p>
                          <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
                            <div>
                              <p className="text-xs text-gray-500">Notes</p>
                              <p className="text-gray-800 mt-0.5">{po.notes ?? '—'}</p>
                            </div>
                            <div>
                              <p className="text-xs text-gray-500">Vendor ID</p>
                              <p className="font-mono text-gray-800 mt-0.5 text-xs">{po.vendor_id.slice(0, 8)}…</p>
                            </div>
                            <div>
                              <p className="text-xs text-gray-500">Total Value</p>
                              <p className="font-semibold text-gray-900 mt-0.5">
                                {po.total_value_usd ? formatUSD(po.total_value_usd) : '—'}
                              </p>
                            </div>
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
