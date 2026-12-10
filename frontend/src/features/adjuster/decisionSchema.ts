import { z } from 'zod'

import { formatINR } from '@/lib/format'

export type DecisionMode = 'APPROVE' | 'PARTIAL' | 'REJECT' | 'INFO'

export interface DecisionValues {
  reason: string
  amount: string
}

export const decisionSchema = (mode: DecisionMode, claimedPaise: number) =>
  z.object({
    reason: z
      .string()
      .trim()
      .min(10, 'Give a reason of at least 10 characters.')
      .max(2000, 'Keep it under 2000 characters.'),
    amount: z.string().superRefine((value, context) => {
      if (mode !== 'PARTIAL') return
      const paise = Math.round(Number(value) * 100)
      if (!(paise > 0)) context.addIssue({ code: 'custom', message: 'Enter an amount above zero.' })
      else if (paise > claimedPaise) {
        context.addIssue({ code: 'custom', message: `Cannot be more than the claimed ${formatINR(claimedPaise)}.` })
      }
    }),
  })
