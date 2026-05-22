import { useState } from 'react'
import { FileText, Upload, Eye, CheckCircle, Clock, AlertCircle } from 'lucide-react'
import { statusBadge } from '../components/Badge'

interface DocEntry {
  name: string
  type: string
  status: string
  conf: number | null
  extractedFields?: Record<string, string>
}

const DEMO_DOCS: DocEntry[] = [
  {
    name: 'BOL_2026_04_25_001.pdf',
    type: 'BOL',
    status: 'complete',
    conf: 97,
    extractedFields: {
      'Shipper': 'FreshFarm Distributors LLC',
      'Consignee': 'ReceiveIQ Warehouse A',
      'PRO Number': 'PRO-9823741',
      'Carrier': 'Swift Logistics',
      'Weight (kg)': '1,240',
      'Pieces': '48',
    },
  },
  {
    name: 'PACKING_LIST_PO-234.pdf',
    type: 'Packing List',
    status: 'processing',
    conf: null,
  },
  {
    name: 'BOL_TRUCK_892.pdf',
    type: 'BOL',
    status: 'pending',
    conf: null,
  },
]

const statusIcon = (status: string) => {
  if (status === 'complete') return <CheckCircle size={15} className="text-green-500" />
  if (status === 'processing') return <Clock size={15} className="text-blue-500 animate-pulse" />
  return <AlertCircle size={15} className="text-gray-400" />
}

export default function DocumentsPage() {
  const [selectedDoc, setSelectedDoc] = useState<DocEntry | null>(null)

  return (
    <div className="p-8 space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Document Processing</h2>
        <p className="text-gray-500 text-sm mt-1">
          Azure Document Intelligence OCR — extract and validate BOL, packing lists, and SSCC labels automatically
        </p>
      </div>

      <div className="bg-white rounded-xl shadow-sm p-8 text-center border-2 border-dashed border-gray-200 cursor-pointer hover:border-blue-400 hover:bg-blue-50 transition-colors">
        <Upload size={40} className="mx-auto mb-3 text-gray-300" />
        <p className="text-gray-600 font-medium">Upload Shipping Documents</p>
        <p className="text-gray-400 text-sm mt-1">Supports PDF, TIFF, JPG, PNG up to 200 MB</p>
        <p className="text-xs text-gray-400 mt-3">
          Azure Document Intelligence OCR extracts: shipper, consignee, PRO number, carrier,
          SKU/GTIN, quantities, lot numbers, expiry dates
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {[
          { label: 'Bill of Lading', desc: 'Extracts shipper, consignee, PRO#, carrier, weight, pieces', icon: '📋' },
          { label: 'Packing List', desc: 'Extracts up to 500 line items with SKU/GTIN, quantities, lots, expiry', icon: '📦' },
          { label: 'SSCC Labels', desc: 'Validates GS1 barcode check digits per GS1 compliance standards', icon: '🏷️' },
        ].map((item) => (
          <div key={item.label} className="bg-white rounded-xl shadow-sm p-5">
            <div className="text-2xl mb-2">{item.icon}</div>
            <h3 className="font-semibold text-sm text-gray-900">{item.label}</h3>
            <p className="text-xs text-gray-500 mt-1">{item.desc}</p>
          </div>
        ))}
      </div>

      <div className="bg-white rounded-xl shadow-sm p-6">
        <h3 className="font-semibold text-gray-900 mb-4">Processing Queue</h3>
        <div className="space-y-3">
          {DEMO_DOCS.map((doc) => (
            <div
              key={doc.name}
              className={`flex items-center justify-between p-3 rounded-lg cursor-pointer transition-colors ${
                selectedDoc?.name === doc.name
                  ? 'bg-blue-50 border border-blue-200'
                  : 'bg-gray-50 hover:bg-blue-50'
              }`}
              onClick={() => setSelectedDoc(selectedDoc?.name === doc.name ? null : doc)}
            >
              <div className="flex items-center gap-3">
                <FileText size={18} className="text-blue-500" />
                <div>
                  <p className="text-sm font-medium text-gray-900">{doc.name}</p>
                  <p className="text-xs text-gray-500">{doc.type}</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                {doc.conf && (
                  <span className="text-xs text-gray-500">{doc.conf}% confidence</span>
                )}
                {statusIcon(doc.status)}
                {statusBadge(doc.status)}
                {doc.status === 'complete' && (
                  <button className="flex items-center gap-1 text-blue-600 text-xs hover:text-blue-700 font-medium">
                    <Eye size={12} /> View
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* AI OCR Result Panel */}
      {selectedDoc && selectedDoc.status === 'complete' && selectedDoc.extractedFields && (
        <div className="bg-white rounded-xl shadow-sm p-6 border border-blue-100">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-gray-900 flex items-center gap-2">
              <FileText size={18} className="text-blue-600" />
              OCR Extraction Result — {selectedDoc.name}
            </h3>
            <div className="flex items-center gap-2">
              <span className="text-xs text-gray-500">{selectedDoc.conf}% confidence</span>
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-green-100 text-green-800">
                <CheckCircle size={11} /> Verified
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-4 mb-4">
            {Object.entries(selectedDoc.extractedFields).map(([key, val]) => (
              <div key={key} className="bg-gray-50 rounded-lg p-3">
                <p className="text-xs text-gray-500 uppercase tracking-wide">{key}</p>
                <p className="font-medium text-gray-900 mt-1 text-sm">{val}</p>
              </div>
            ))}
          </div>

          <div className="bg-blue-50 rounded-lg p-3 text-sm text-blue-800">
            AI extracted 6 fields with high confidence. Review highlighted fields before applying to receipt.
          </div>

          <div className="mt-4 flex gap-3">
            <button className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700">
              Approve &amp; Apply to Receipt
            </button>
            <button className="text-gray-500 text-sm px-4 py-2 hover:text-gray-700">
              Edit Fields
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
