import { Card, CardContent } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'

export function CardSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <Card aria-busy="true" aria-label="Loading">
      <CardContent className="space-y-3">
        <Skeleton className="h-5 w-1/3" />
        {Array.from({ length: rows }, (_, i) => (
          <Skeleton key={i} className="h-4 w-full" />
        ))}
      </CardContent>
    </Card>
  )
}
