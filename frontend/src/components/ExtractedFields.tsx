import { Sparkles } from 'lucide-react'

import type { DocType, DocumentOut, LineItemIn } from '@/api/types'
import { extractedOf } from '@/lib/documents'
import { formatDate, formatINR } from '@/lib/format'
import { DOC_SHORT, humanize } from '@/lib/labels'
import { cn } from '@/lib/utils'

function show(key: string, value: unknown) {
  if (value === null || value === undefined || value === '') return 'Not found'
  if (Array.isArray(value)) {
    return (
      <ul>
        {(value as LineItemIn[]).map((item, index) => (
          <li key={index}>
            {item.description}: {formatINR(item.amount_paise)}
          </li>
        ))}
      </ul>
    )
  }
  if (key.endsWith('_paise')) return formatINR(Number(value))
  if (/^\d{4}-\d{2}-\d{2}$/.test(String(value))) return formatDate(String(value))
  return String(value)
}

/** `mismatches` maps a field name to the conflicting value found elsewhere. */
export function ExtractedFields({
  document,
  mismatches = {},
}: {
  document: DocumentOut
  mismatches?: Record<string, { source: string; value: string }>
}) {
  if (document.extraction_status === 'PENDING') {
    return (
      <p className="animate-pulse text-sm text-info" role="status">
        Reading your {DOC_SHORT[document.doc_type as DocType] ?? 'document'}…
      </p>
    )
  }
  const { fields, confidence } = extractedOf(document)
  if (document.extraction_status === 'FAILED' || !fields) {
    return <p className="text-sm text-amber-800">We could not read this file. Try uploading a clearer copy.</p>
  }
  return (
    <div className="space-y-2">
      {document.ai_fallback_used && (
        <p className="text-xs text-amber-800">AI assist was unavailable — please verify these fields.</p>
      )}
      <dl className="divide-y text-sm">
        {Object.entries(fields).map(([key, value]) => {
          const score = confidence?.[key]
          const mismatch = mismatches[key]
          return (
            <div
              key={key}
              className={cn('grid grid-cols-[9rem_1fr] gap-2 py-1.5', mismatch && 'rounded-lg bg-rose-50 px-2')}
            >
              <dt className="text-muted-foreground">{humanize(key.replace(/_paise$/, ''))}</dt>
              <dd className="min-w-0 break-words">
                <span className={cn(mismatch && 'font-semibold text-rose-800')}>{show(key, value)}</span>{' '}
                <span
                  className="inline-flex items-center gap-1 text-xs text-muted-foreground"
                  title="Read from the document by AI"
                >
                  <Sparkles className="size-3 text-primary" aria-label="Filled by AI" />
                  {score !== undefined && (score < 0.7 ? 'low confidence, please check' : `${Math.round(score * 100)}%`)}
                </span>
                {mismatch && (
                  <span className="block text-xs text-rose-800">
                    Does not match {mismatch.source}: <strong>{mismatch.value}</strong>
                  </span>
                )}
              </dd>
            </div>
          )
        })}
      </dl>
    </div>
  )
}
