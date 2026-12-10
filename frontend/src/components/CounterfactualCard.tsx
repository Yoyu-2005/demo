import { Lightbulb } from 'lucide-react'

import type { Counterfactual } from '@/api/types'
import { formatINR } from '@/lib/format'

export function CounterfactualCard({ counterfactual }: { counterfactual: Counterfactual }) {
  const { message, delta_paise, new_payable_paise } = counterfactual
  return (
    <div className="flex gap-3 rounded-xl border border-indigo-200 bg-indigo-50 p-4">
      <Lightbulb className="size-5 shrink-0 text-primary" aria-hidden="true" />
      <div className="space-y-1">
        <p className="text-sm">{message}</p>
        {delta_paise !== 0 && (
          <p className="text-sm font-semibold text-indigo-800 tabular-nums">
            {delta_paise > 0 ? '+' : '−'}
            {formatINR(Math.abs(delta_paise))} · payout would be {formatINR(new_payable_paise)}
          </p>
        )}
      </div>
    </div>
  )
}

export function CounterfactualList({ items }: { items: Counterfactual[] }) {
  return (
    <div className="space-y-3">
      {items.map((item) => (
        <CounterfactualCard key={item.change} counterfactual={item} />
      ))}
    </div>
  )
}
