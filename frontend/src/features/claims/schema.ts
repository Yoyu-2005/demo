import { z } from 'zod'

import type { LineItemIn } from '@/api/types'
import { todayISO } from '@/lib/format'
import { CATEGORIES } from '@/lib/labels'

const item = z.object({
  description: z.string(),
  category: z.enum(CATEGORIES as [LineItemIn['category'], ...LineItemIn['category'][]]),
  amount: z.string(),
})

export const stepOneSchema = z
  .object({
    policy_id: z.string().min(1, 'Choose which car this is about.'),
    type: z.enum(['ACCIDENT', 'THEFT', 'NATURAL_CALAMITY']),
    cause: z.string().min(1, 'Choose what happened.'),
    incident_date: z
      .string()
      .min(1, 'Enter the date it happened.')
      .refine((value) => value <= todayISO(), 'The date cannot be in the future.'),
    description: z
      .string()
      .trim()
      .min(10, 'Tell us a little more (at least 10 characters).')
      .max(2000, 'Keep it under 2000 characters.'),
    items: z.array(item),
  })
  .superRefine((value, context) => {
    // Theft is claimed at the insured value, so there are no repair items.
    if (value.type === 'THEFT') return
    value.items.forEach((row, index) => {
      if (!row.description.trim() || row.description.length > 200) {
        context.addIssue({ code: 'custom', path: ['items', index, 'description'], message: 'Name this item.' })
      }
      const amount = Number(row.amount)
      if (!(amount > 0) || amount > 100_000_000) {
        context.addIssue({ code: 'custom', path: ['items', index, 'amount'], message: 'Enter an amount.' })
      }
    })
  })

export type StepOneValues = z.infer<typeof stepOneSchema>

export const toLineItem = (row: StepOneValues['items'][number]): LineItemIn => ({
  description: row.description.trim(),
  category: row.category,
  amount_paise: Math.round(Number(row.amount) * 100),
})
