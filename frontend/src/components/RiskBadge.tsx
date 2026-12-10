import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

const STYLES: Record<string, string> = {
  LOW: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  MEDIUM: 'border-amber-200 bg-amber-50 text-amber-800',
  HIGH: 'border-rose-200 bg-rose-50 text-rose-800',
}

export function RiskBadge({ level, score }: { level: string | null; score?: number | null }) {
  if (!level) return <span className="text-xs text-muted-foreground">Not scored</span>
  return (
    <Badge variant="outline" className={cn(STYLES[level])}>
      {level.charAt(0) + level.slice(1).toLowerCase()} risk{score != null && ` · ${score}`}
    </Badge>
  )
}
