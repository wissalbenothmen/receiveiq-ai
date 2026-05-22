import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Thermometer, Plus, RefreshCw, Trash2, ShieldAlert, ShieldCheck, AlertTriangle, Sparkles } from 'lucide-react'
import api from '../api'
import { statusBadge } from '../components/Badge'

interface TempReading {
  datetime: string
  temp_c: string
}

interface ColdChainResult {
  id: string
  receipt_id: string
  status: string
  min_recorded_temp: number | null
  max_recorded_temp: number | null
  mean_kinetic_temperature: number | null
  required_min_temp: number | null
  required_max_temp: number | null
  excursion_details: { excursions: unknown[] } | null
  dwell_minutes: number | null
  dwell_alert_sent: boolean
}

interface ColdChainHistory {
  id: string
  receipt_id: string
  logger_device_id: string | null
  logger_type: string | null
  min_recorded_temp: number | null
  max_recorded_temp: number | null
  mean_kinetic_temperature: number | null
  required_min_temp: number | null
  required_max_temp: number | null
  status: string
  dwell_minutes: number | null
  max_dwell_minutes: number | null
  excursion_details: { excursions: { at: string; temp_c: number; duration_min: number; exceeds_max_by_c: number }[] } | null
  notes: string | null
}

const statusTone = (status: string) => {
  if (status === 'excursion') return { card: 'border-red-200 bg-red-50/40',   pill: 'bg-red-100 text-red-700',         icon: <ShieldAlert size={14} className="text-red-600" /> }
  if (status === 'quarantined') return { card: 'border-amber-200 bg-amber-50/40', pill: 'bg-amber-100 text-amber-800', icon: <AlertTriangle size={14} className="text-amber-600" /> }
  if (status === 'released')   return { card: 'border-indigo-200 bg-indigo-50/40', pill: 'bg-indigo-100 text-indigo-700', icon: <ShieldCheck size={14} className="text-indigo-600" /> }
  return                            { card: 'border-emerald-200 bg-emerald-50/40', pill: 'bg-emerald-100 text-emerald-700', icon: <ShieldCheck size={14} className="text-emerald-600" /> }
}

export default function ColdChainPage() {
  const [showForm, setShowForm] = useState(false)
  const [receiptId, setReceiptId] = useState('')
  const [loggerType, setLoggerType] = useState('USB')
  const [minTemp, setMinTemp] = useState('2')
  const [maxTemp, setMaxTemp] = useState('8')
  const [readings, setReadings] = useState<TempReading[]>([
    { datetime: '', temp_c: '' },
  ])
  const [result, setResult] = useState<ColdChainResult | null>(null)

  const { data: history = [] } = useQuery<ColdChainHistory[]>({
    queryKey: ['cold-chain-all'],
    queryFn: () => api.get('/cold-chain').then((r) => r.data).catch(() => [] as ColdChainHistory[]),
    refetchInterval: 60_000,
  })

  const submitMutation = useMutation({
    mutationFn: (body: object) => api.post('/cold-chain', body).then((r) => r.data),
    onSuccess: (data: ColdChainResult) => {
      setResult(data)
      setShowForm(false)
    },
  })

  const addRow = () => setReadings((prev) => [...prev, { datetime: '', temp_c: '' }])

  const removeRow = (idx: number) =>
    setReadings((prev) => prev.filter((_, i) => i !== idx))

  const updateRow = (idx: number, field: keyof TempReading, value: string) =>
    setReadings((prev) =>
      prev.map((row, i) => (i === idx ? { ...row, [field]: value } : row))
    )

  const handleSubmit = () => {
    const parsedReadings = readings
      .filter((r) => r.datetime && r.temp_c !== '')
      .map((r) => ({
        ts: new Date(r.datetime).toISOString(),
        temp_c: parseFloat(r.temp_c),
      }))

    if (parsedReadings.length === 0) {
      alert('Please add at least one temperature reading.')
      return
    }

    submitMutation.mutate({
      receipt_id: receiptId,
      logger_type: loggerType,
      temperature_readings: parsedReadings,
      required_min_temp: parseFloat(minTemp),
      required_max_temp: parseFloat(maxTemp),
    })
  }

  return (
    <div className="p-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Cold Chain Monitoring</h2>
          <p className="text-gray-500 text-sm mt-1">GDP compliance, MKT calculation, and real-time excursion detection for temperature-sensitive shipments</p>
        </div>
        <button
          onClick={() => setShowForm(true)}
          className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700"
        >
          <Plus size={16} /> Submit Logger Data
        </button>
      </div>

      {showForm && (
        <div className="bg-white rounded-xl shadow-sm p-6 border border-blue-100 space-y-4">
          <h3 className="font-semibold text-gray-900">Submit Temperature Logger Data</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Receipt ID</label>
              <input
                value={receiptId}
                onChange={(e) => setReceiptId(e.target.value)}
                className="w-full border rounded-lg px-3 py-2 text-sm"
                placeholder="UUID of receipt"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Logger Type</label>
              <select
                value={loggerType}
                onChange={(e) => setLoggerType(e.target.value)}
                className="w-full border rounded-lg px-3 py-2 text-sm"
              >
                <option value="USB">USB</option>
                <option value="BLE">Bluetooth BLE</option>
                <option value="NFC">NFC</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Min Temp Required (°C)</label>
              <input
                value={minTemp}
                onChange={(e) => setMinTemp(e.target.value)}
                type="number"
                step="0.1"
                className="w-full border rounded-lg px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Max Temp Required (°C)</label>
              <input
                value={maxTemp}
                onChange={(e) => setMaxTemp(e.target.value)}
                type="number"
                step="0.1"
                className="w-full border rounded-lg px-3 py-2 text-sm"
              />
            </div>
          </div>

          {/* Temperature Reading Rows */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="block text-sm font-medium text-gray-700">Temperature Readings</label>
              <button
                type="button"
                onClick={addRow}
                className="text-xs text-blue-600 hover:text-blue-700 font-medium flex items-center gap-1"
              >
                <Plus size={12} /> Add Reading
              </button>
            </div>
            <div className="border rounded-lg overflow-hidden">
              <table className="w-full text-sm">
                <thead className="bg-gray-50 border-b">
                  <tr>
                    <th className="px-3 py-2 text-left font-medium text-gray-600 w-3/5">Date &amp; Time</th>
                    <th className="px-3 py-2 text-left font-medium text-gray-600">Temperature (°C)</th>
                    <th className="px-3 py-2 w-8"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {readings.map((row, idx) => (
                    <tr key={idx}>
                      <td className="px-3 py-2">
                        <input
                          type="datetime-local"
                          value={row.datetime}
                          onChange={(e) => updateRow(idx, 'datetime', e.target.value)}
                          className="w-full border rounded px-2 py-1 text-sm"
                        />
                      </td>
                      <td className="px-3 py-2">
                        <input
                          type="number"
                          step="0.1"
                          value={row.temp_c}
                          onChange={(e) => updateRow(idx, 'temp_c', e.target.value)}
                          className="w-full border rounded px-2 py-1 text-sm"
                          placeholder="e.g. 4.5"
                        />
                      </td>
                      <td className="px-3 py-2">
                        {readings.length > 1 && (
                          <button
                            type="button"
                            onClick={() => removeRow(idx)}
                            className="text-gray-400 hover:text-red-500"
                          >
                            <Trash2 size={14} />
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="text-xs text-gray-400 mt-1">
              Add one row per logger data point. For bulk import, use the API with raw JSON.
            </p>
          </div>

          <div className="flex gap-3">
            <button
              onClick={handleSubmit}
              disabled={submitMutation.isPending || !receiptId}
              className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-60 flex items-center gap-2"
            >
              {submitMutation.isPending ? (
                <><RefreshCw size={14} className="animate-spin" />Validating...</>
              ) : (
                'Submit & Validate'
              )}
            </button>
            <button
              onClick={() => setShowForm(false)}
              className="text-gray-500 text-sm px-4 py-2 hover:text-gray-700"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {result && (
        <div
          className={`rounded-xl p-6 border-2 ${
            result.status === 'excursion' ? 'bg-red-50 border-red-200' : 'bg-green-50 border-green-200'
          }`}
        >
          <div className="flex items-center gap-3 mb-4">
            <Thermometer
              size={24}
              className={result.status === 'excursion' ? 'text-red-600' : 'text-green-600'}
            />
            <h3 className="font-semibold text-lg">Validation Result</h3>
            {statusBadge(result.status)}
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-sm">
            <div>
              <p className="text-gray-500">Min Recorded</p>
              <p className="font-semibold">{result.min_recorded_temp?.toFixed(2) ?? '—'}°C</p>
            </div>
            <div>
              <p className="text-gray-500">Max Recorded</p>
              <p className="font-semibold">{result.max_recorded_temp?.toFixed(2) ?? '—'}°C</p>
            </div>
            <div>
              <p className="text-gray-500">MKT</p>
              <p className="font-semibold">{result.mean_kinetic_temperature?.toFixed(3) ?? '—'}°C</p>
            </div>
            <div>
              <p className="text-gray-500">Required Range</p>
              <p className="font-semibold">
                {result.required_min_temp}°C – {result.required_max_temp}°C
              </p>
            </div>
          </div>
          {result.excursion_details && result.excursion_details.excursions.length > 0 && (
            <div className="mt-4 bg-red-100 rounded-lg p-3 text-sm text-red-800">
              ⚠️ {result.excursion_details.excursions.length} temperature excursion(s) detected. Shipment
              auto-quarantined.
            </div>
          )}
        </div>
      )}

      {history.length > 0 && (
        <div className="bg-white rounded-xl shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between bg-gradient-to-r from-indigo-50/40 to-transparent">
            <div className="flex items-center gap-2">
              <Sparkles size={16} className="text-indigo-600" />
              <h3 className="text-sm font-semibold text-gray-900">Cold-Chain Logger History</h3>
              <span className="px-2 py-0.5 text-[10px] font-semibold rounded-full bg-indigo-100 text-indigo-700 uppercase tracking-wide">GDP + MKT</span>
            </div>
            <span className="text-xs text-gray-400">{history.length} sessions</span>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-px bg-gray-100">
            {history.map((h) => {
              const tone = statusTone(h.status)
              const exc = h.excursion_details?.excursions ?? []
              return (
                <div key={h.id} className={`p-5 bg-white border-l-4 ${tone.card.includes('red') ? 'border-l-red-500' : tone.card.includes('amber') ? 'border-l-amber-500' : tone.card.includes('indigo') ? 'border-l-indigo-500' : 'border-l-emerald-500'} hover:bg-gray-50 transition-colors`}>
                  <div className="flex items-start justify-between gap-3 mb-3">
                    <div className="flex items-center gap-2">
                      <div className="w-9 h-9 rounded-lg bg-purple-100 text-purple-700 flex items-center justify-center">
                        <Thermometer size={16} />
                      </div>
                      <div>
                        <p className="text-xs uppercase tracking-wide text-gray-500">
                          Logger {h.logger_type ?? '—'}
                        </p>
                        <p className="text-sm font-mono font-semibold text-gray-900">{h.logger_device_id ?? '—'}</p>
                      </div>
                    </div>
                    <span className={`text-xs font-semibold px-2.5 py-1 rounded-full inline-flex items-center gap-1 ${tone.pill}`}>
                      {tone.icon} {h.status.replace(/_/g, ' ')}
                    </span>
                  </div>

                  <div className="grid grid-cols-4 gap-3 mb-3 text-center">
                    <div>
                      <p className="text-[10px] uppercase tracking-wide text-gray-400">Min</p>
                      <p className="text-sm font-mono font-semibold text-gray-900">{h.min_recorded_temp?.toFixed(1) ?? '—'}°C</p>
                    </div>
                    <div>
                      <p className="text-[10px] uppercase tracking-wide text-gray-400">Max</p>
                      <p className="text-sm font-mono font-semibold text-gray-900">{h.max_recorded_temp?.toFixed(1) ?? '—'}°C</p>
                    </div>
                    <div>
                      <p className="text-[10px] uppercase tracking-wide text-indigo-500">MKT</p>
                      <p className="text-sm font-mono font-semibold text-indigo-700">{h.mean_kinetic_temperature?.toFixed(2) ?? '—'}°C</p>
                    </div>
                    <div>
                      <p className="text-[10px] uppercase tracking-wide text-gray-400">Required</p>
                      <p className="text-sm font-mono font-semibold text-gray-900">
                        {h.required_min_temp != null ? h.required_min_temp.toFixed(0) : '?'} / {h.required_max_temp != null ? h.required_max_temp.toFixed(0) : '?'}°C
                      </p>
                    </div>
                  </div>

                  {exc.length > 0 && (
                    <div className="rounded-lg bg-red-50 border border-red-100 p-3 mb-3">
                      <div className="flex items-center gap-1.5 mb-1">
                        <ShieldAlert size={11} className="text-red-600" />
                        <p className="text-[10px] font-semibold text-red-700 uppercase tracking-wide">Excursion Detected</p>
                      </div>
                      <p className="text-xs text-red-900">
                        {exc[0].temp_c.toFixed(1)}°C for {exc[0].duration_min} min · exceeds max by +{exc[0].exceeds_max_by_c.toFixed(1)}°C
                      </p>
                    </div>
                  )}

                  {h.notes && (
                    <p className="text-xs text-gray-600 leading-relaxed line-clamp-2">{h.notes}</p>
                  )}

                  <div className="flex items-center justify-between mt-2 text-[11px] text-gray-400">
                    <span>Dwell: <strong className="text-gray-700">{h.dwell_minutes?.toFixed(0) ?? '—'} min</strong> / max {h.max_dwell_minutes?.toFixed(0) ?? '—'}</span>
                    <span>Receipt {h.receipt_id.slice(0, 8)}…</span>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        {[
          {
            title: 'GDP Compliance',
            desc: 'Validates against product-specific GDP ranges per SKU master data',
          },
          {
            title: 'MKT Calculation',
            desc: 'Mean Kinetic Temperature using Haynes/Arrhenius equation for pharma shipments',
          },
          {
            title: 'Dwell Time Alerts',
            desc: 'Monitors time between unloading and putaway — alerts on configurable thresholds',
          },
          {
            title: 'Excursion Detection',
            desc: 'Automatically flags temperature events outside GDP bands and quarantines affected shipments',
          },
        ].map((item) => (
          <div key={item.title} className="bg-white rounded-xl shadow-sm p-5">
            <div className="flex items-center gap-2 mb-2">
              <Thermometer size={16} className="text-purple-600" />
              <h3 className="font-semibold text-sm text-gray-900">{item.title}</h3>
            </div>
            <p className="text-xs text-gray-500">{item.desc}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
