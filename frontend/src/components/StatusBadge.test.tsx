import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'

import { StatusBadge } from './StatusBadge'

afterEach(cleanup)

describe('StatusBadge', () => {
  it('shows the status as text with its colour', () => {
    render(<StatusBadge status="PARTIALLY_APPROVED" />)
    expect(screen.getByText('Partially approved')).toHaveClass('text-teal-800')
  })

  it('falls back to readable text for an unknown status', () => {
    render(<StatusBadge status="ON_HOLD" />)
    expect(screen.getByText('On hold')).toBeInTheDocument()
  })
})
