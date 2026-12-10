import type { Decision } from '@/api/types'
import { InfoTooltip } from '@/components/InfoTooltip'
import { Money } from '@/components/Money'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { docLabel, humanize } from '@/lib/labels'

function Total({ label, paise, strong }: { label: React.ReactNode; paise: number; strong?: boolean }) {
  return (
    <div className={`flex justify-between gap-4 ${strong ? 'border-t pt-2 text-base font-semibold' : 'text-sm'}`}>
      <dt>{label}</dt>
      <dd>
        <Money paise={paise} />
      </dd>
    </div>
  )
}

const cell =
  'max-sm:flex max-sm:justify-between max-sm:gap-4 max-sm:py-0.5 max-sm:text-right max-sm:before:text-muted-foreground max-sm:before:content-[attr(data-label)] whitespace-normal'

export function PayoutBreakdown({ decision }: { decision: Decision }) {
  const items = decision.lines.reduce((sum, line) => sum + line.amount_paise, 0)
  const depreciation = decision.lines.reduce((sum, line) => sum + line.deduction_paise, 0)
  // The engine never pays more than was claimed (or the insured value); say so when that bites.
  const capped =
    decision.lines.length > 0 &&
    decision.payable_paise > 0 &&
    decision.payable_paise < items - depreciation - decision.deductible_paise

  return (
    <div className="space-y-4">
      {decision.hard_rule_failures.map((failure) => (
        <div key={failure.code} className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-900">
          <p className="font-medium">Not covered: {failure.message}</p>
          <p className="text-xs">{failure.clause}</p>
        </div>
      ))}
      {decision.missing_documents.length > 0 && (
        <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
          Documents still needed: {decision.missing_documents.map(docLabel).join(', ')}
        </p>
      )}
      {decision.lines.length > 0 && (
        <Table>
          <TableHeader className="max-sm:sr-only">
            <TableRow>
              <TableHead>Item</TableHead>
              <TableHead className="text-right">Amount</TableHead>
              <TableHead className="text-right">
                Depreciation{' '}
                <InfoTooltip label="Depreciation">The value a part has lost with use. It is not paid for.</InfoTooltip>
              </TableHead>
              <TableHead className="text-right">Deducted</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {decision.lines.map((line, index) => (
              <TableRow key={index} className="max-sm:block max-sm:py-2">
                <TableCell data-label="Item" className={cell}>
                  <span>
                    {line.description} <InfoTooltip label="Policy clause">{line.clause}</InfoTooltip>
                    <span className="block text-xs text-muted-foreground">{humanize(line.category)}</span>
                  </span>
                </TableCell>
                <TableCell data-label="Amount" className={`${cell} sm:text-right`}>
                  <Money paise={line.amount_paise} />
                </TableCell>
                <TableCell data-label="Depreciation" className={`${cell} sm:text-right`}>
                  {Math.round(line.dep_rate * 100)}%
                </TableCell>
                <TableCell data-label="Deducted" className={`${cell} sm:text-right`}>
                  <Money paise={line.deduction_paise} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
      <dl className="space-y-2">
        {decision.lines.length > 0 && (
          <>
            <Total label="Total of items" paise={items} />
            <Total label="Less depreciation" paise={depreciation} />
          </>
        )}
        {decision.lines.length === 0 && <Total label="Claimed" paise={decision.claimed_paise} />}
        <Total
          label={
            <>
              Less deductible{' '}
              <InfoTooltip label="Deductible">The fixed part of every claim that you pay yourself.</InfoTooltip>
            </>
          }
          paise={decision.deductible_paise}
        />
        <Total label="Payable" paise={decision.payable_paise} strong />
        {capped && (
          <p className="text-xs text-muted-foreground">
            Limited to the amount claimed or the insured value of the car, whichever is lower.
          </p>
        )}
      </dl>
    </div>
  )
}
