import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'

import type { Decision } from '@/api/types'
import { TooltipProvider } from '@/components/ui/tooltip'

import { PayoutBreakdown } from './PayoutBreakdown'

afterEach(cleanup)

const line = (description: string, category: string, rupees: number, rate: number) => ({
  description,
  category,
  amount_paise: rupees * 100,
  dep_rate: rate,
  deduction_paise: rupees * 100 * rate,
  clause: 'Clause 4',
})

const golden: Decision = {
  outcome: 'PARTIALLY_APPROVED',
  claimed_paise: 8_500_000,
  payable_paise: 6_850_000,
  deductible_paise: 200_000,
  rules_version: '2026.1',
  hard_rule_failures: [],
  missing_documents: [],
  lines: [
    line('Front bumper', 'PLASTIC', 20_000, 0.5),
    line('Headlamp assembly', 'GLASS', 15_000, 0),
    line('Bonnet', 'METAL', 30_000, 0.15),
    line('Labour', 'LABOUR', 20_000, 0),
  ],
}

const total = (label: RegExp) => screen.getByText(label, { selector: 'dt' }).nextElementSibling

describe('PayoutBreakdown', () => {
  it('renders every line and the totals', () => {
    render(
      <TooltipProvider>
        <PayoutBreakdown decision={golden} />
      </TooltipProvider>,
    )
    expect(screen.getByText('Front bumper')).toBeInTheDocument()
    expect(total(/^Total of items/)).toHaveTextContent('₹85,000')
    expect(total(/^Less depreciation/)).toHaveTextContent('₹14,500')
    expect(total(/^Less deductible/)).toHaveTextContent('₹2,000')
    expect(total(/^Payable/)).toHaveTextContent('₹68,500')
  })
})
