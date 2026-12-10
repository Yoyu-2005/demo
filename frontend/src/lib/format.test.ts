import { describe, expect, it } from 'vitest'

import { formatDate, formatINR } from './format'

describe('formatINR', () => {
  it('uses lakh grouping without decimals for whole rupees', () => {
    expect(formatINR(60_000_000)).toBe('₹6,00,000')
    expect(formatINR(6_850_000)).toBe('₹68,500')
  })

  it('shows paise only when present', () => {
    expect(formatINR(12_345)).toBe('₹123.45')
    expect(formatINR(0)).toBe('₹0')
  })
})

describe('formatDate', () => {
  it('formats a calendar date', () => {
    expect(formatDate('2026-03-05')).toBe('5 Mar 2026')
    expect(formatDate('2026-09-30')).toBe('30 Sep 2026')
  })

  it('formats a timestamp', () => {
    expect(formatDate('2026-03-05T12:00:00Z')).toBe('5 Mar 2026')
  })

  it('returns unparseable input unchanged', () => {
    expect(formatDate('soon')).toBe('soon')
  })
})
