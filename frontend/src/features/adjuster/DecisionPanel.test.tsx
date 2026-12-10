import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { ClaimAdjusterView } from '@/api/types'

import { DecisionPanel } from './DecisionPanel'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const claim = {
  id: 1,
  claim_number: 'CLM-2026-00001',
  status: 'UNDER_REVIEW',
  version: 3,
  claimed_paise: 7_000_000,
  decision: { payable_paise: 6_850_000 },
  ai_recommendation: { recommendation: 'PARTIAL', reason: '' },
} as ClaimAdjusterView

function setup() {
  const fetchSpy = vi.fn()
  vi.stubGlobal('fetch', fetchSpy)
  render(
    <QueryClientProvider client={new QueryClient()}>
      <DecisionPanel claim={claim} onReload={() => {}} />
    </QueryClientProvider>,
  )
  return { user: userEvent.setup(), fetchSpy }
}

describe('DecisionPanel validation', () => {
  it('requires a reason before saving', async () => {
    const { user, fetchSpy } = setup()
    await user.click(screen.getByRole('button', { name: /^Approve ₹/ }))
    expect(await screen.findByText('Give a reason of at least 10 characters.')).toBeInTheDocument()
    expect(fetchSpy).not.toHaveBeenCalled()
  })

  it('rejects a partial amount above the claimed amount', async () => {
    const { user, fetchSpy } = setup()
    await user.click(screen.getByRole('tab', { name: 'Partial' }))
    const amount = screen.getByLabelText('Approved amount (₹)')
    await user.clear(amount)
    await user.type(amount, '70001')
    await user.type(screen.getByLabelText('Reason'), 'Checked the invoice with the garage')
    await user.click(screen.getByRole('button', { name: /^Approve ₹/ }))
    expect(await screen.findByText(/Cannot be more than the claimed/)).toBeInTheDocument()
    expect(fetchSpy).not.toHaveBeenCalled()
  })

  it('warns when the decision overrides the AI recommendation', async () => {
    const { user } = setup()
    expect(screen.queryByText(/recorded as an override/)).not.toBeInTheDocument()
    await user.click(screen.getByRole('tab', { name: 'Approve' }))
    expect(screen.getByRole('button', { name: 'Approve ₹70,000' })).toBeInTheDocument()
    expect(screen.getByText(/recorded as an override/)).toBeInTheDocument()
  })
})
