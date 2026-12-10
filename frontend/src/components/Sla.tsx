import { Clock } from 'lucide-react'
import { useEffect, useState } from 'react'

import { formatDateTime } from '@/lib/format'
import { cn } from '@/lib/utils'

export function SlaCountdown({ due }: { due: string | null }) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 60_000)
    return () => clearInterval(timer)
  }, [])
  if (!due) return <span className="text-muted-foreground">—</span>
  const ms = new Date(due).getTime() - now
  const hours = Math.floor(Math.abs(ms) / 3_600_000)
  const span = hours >= 48 ? `${Math.floor(hours / 24)}d ${hours % 24}h` : `${hours}h`
  return (
    <span
      title={formatDateTime(due)}
      className={cn('inline-flex items-center gap-1 whitespace-nowrap', ms < 0 && 'font-semibold text-destructive')}
    >
      <Clock className="size-3.5" aria-hidden="true" />
      {ms < 0 ? `Overdue by ${span}` : `${span} left`}
    </span>
  )
}
