type Variant = 'green' | 'red' | 'yellow' | 'blue' | 'gray' | 'orange'

const variants: Record<Variant, string> = {
  green: 'bg-green-100 text-green-800',
  red: 'bg-red-100 text-red-800',
  yellow: 'bg-yellow-100 text-yellow-800',
  blue: 'bg-blue-100 text-blue-800',
  gray: 'bg-gray-100 text-gray-700',
  orange: 'bg-orange-100 text-orange-800',
}

export default function Badge({ label, variant = 'gray' }: { label: string; variant?: Variant }) {
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${variants[variant]}`}>
      {label}
    </span>
  )
}

export function severityBadge(severity: string) {
  const map: Record<string, Variant> = {
    critical: 'red',
    major: 'orange',
    minor: 'yellow',
    none: 'green',
  }
  return <Badge label={severity} variant={map[severity] ?? 'gray'} />
}

export function statusBadge(status: string) {
  const map: Record<string, Variant> = {
    // Receipt statuses
    pending: 'gray',
    processing: 'blue',
    ocr_complete: 'blue',
    verification_pending: 'yellow',
    discrepancy_flagged: 'orange',
    accepted: 'green',
    accepted_with_reserve: 'yellow',
    rejected: 'red',
    putaway_complete: 'green',
    // Cold chain
    compliant: 'green',
    excursion: 'red',
    quarantined: 'orange',
    released: 'green',
    // Purchase Order statuses — all must have a styled badge
    open: 'blue',
    received: 'green',
    partially_received: 'yellow',
    cancelled: 'red',
    // Discrepancy / general
    resolved: 'green',
    closed: 'gray',
    under_review: 'blue',
  }
  return <Badge label={status.replace(/_/g, ' ')} variant={map[status] ?? 'gray'} />
}
