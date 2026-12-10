import { formatINR } from '@/lib/format'
import { cn } from '@/lib/utils'

export function Money({ paise, className }: { paise: number | null | undefined; className?: string }) {
  return <span className={cn('tabular-nums', className)}>{paise == null ? '—' : formatINR(paise)}</span>
}
