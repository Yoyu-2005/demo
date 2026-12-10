import type { ClaimStatus } from '@/api/types'
import { Badge } from '@/components/ui/badge'
import { humanize, STATUS_LABELS } from '@/lib/labels'
import { cn } from '@/lib/utils'

const sky = 'border-sky-200 bg-sky-50 text-sky-800'
const emerald = 'border-emerald-200 bg-emerald-50 text-emerald-800'

const STYLES: Record<ClaimStatus, string> = {
  DRAFT: 'border-slate-200 bg-slate-100 text-slate-700',
  SUBMITTED: sky,
  AI_PROCESSING: sky,
  NEEDS_INFO: 'border-amber-200 bg-amber-50 text-amber-800',
  UNDER_REVIEW: 'border-indigo-200 bg-indigo-50 text-indigo-800',
  AUTO_APPROVED: emerald,
  APPROVED: emerald,
  SETTLED: emerald,
  PARTIALLY_APPROVED: 'border-teal-200 bg-teal-50 text-teal-800',
  REJECTED: 'border-rose-200 bg-rose-50 text-rose-800',
}

export function StatusBadge({ status }: { status: string }) {
  const key = status as ClaimStatus
  return (
    <Badge variant="outline" className={cn(STYLES[key])}>
      {STATUS_LABELS[key] ?? humanize(status)}
    </Badge>
  )
}
