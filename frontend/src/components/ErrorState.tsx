import { TriangleAlert } from 'lucide-react'

import { Button } from '@/components/ui/button'

export function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center gap-3 rounded-xl border border-rose-200 bg-card p-8 text-center">
      <TriangleAlert className="size-8 text-destructive" aria-hidden="true" />
      <p className="text-sm">{message}</p>
      <Button variant="outline" onClick={onRetry}>
        Try again
      </Button>
    </div>
  )
}
