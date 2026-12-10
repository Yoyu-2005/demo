import type { DocumentOut, LineItemIn } from '@/api/types'

export interface InvoiceFields {
  line_items?: LineItemIn[]
  total_paise?: number
}

interface Extracted {
  fields?: Record<string, unknown>
  confidence?: Record<string, number>
}

export const extractedOf = (document: DocumentOut) => (document.extracted ?? {}) as Extracted

export const latestOfType = (documents: DocumentOut[], type: string) =>
  documents.filter((d) => d.doc_type === type).sort((a, b) => b.id - a.id)[0]
