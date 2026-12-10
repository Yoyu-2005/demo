import type { Cause, ClaimStatus, ClaimType, DocType, PartCategory } from '@/api/types'

/** "AUTO_APPROVED" -> "Auto approved". */
export function humanize(value: string): string {
  const text = value.replaceAll('_', ' ').toLowerCase()
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export const STATUS_LABELS: Record<ClaimStatus, string> = {
  DRAFT: 'Draft',
  SUBMITTED: 'Received',
  AI_PROCESSING: 'Checking documents',
  AUTO_APPROVED: 'Auto-approved',
  NEEDS_INFO: 'Needs info',
  UNDER_REVIEW: 'Under review',
  APPROVED: 'Approved',
  PARTIALLY_APPROVED: 'Partially approved',
  REJECTED: 'Rejected',
  SETTLED: 'Settled',
}

export const TYPE_LABELS: Record<ClaimType, string> = {
  ACCIDENT: 'Accident',
  THEFT: 'Theft',
  NATURAL_CALAMITY: 'Natural calamity',
}

export const CAUSES_BY_TYPE: Record<ClaimType, Cause[]> = {
  ACCIDENT: [
    'COLLISION',
    'SKID_OR_ROLLOVER',
    'FALLING_OBJECT',
    'VANDALISM',
    'FIRE',
    'DRUNK_DRIVING',
    'NO_VALID_LICENCE',
    'COMMERCIAL_USE',
    'RACING',
  ],
  THEFT: ['THEFT'],
  NATURAL_CALAMITY: ['FLOOD', 'CYCLONE', 'EARTHQUAKE', 'FALLING_OBJECT'],
}

export const DOC_LABELS: Record<DocType, string> = {
  REPAIR_INVOICE: 'Repair invoice',
  DRIVING_LICENCE: 'Driving licence',
  FIR: 'FIR (police report)',
  RC: 'Registration certificate (RC)',
}

/** For mid-sentence use, where lower-casing would mangle "FIR" and "RC". */
export const DOC_SHORT: Record<DocType, string> = {
  REPAIR_INVOICE: 'repair invoice',
  DRIVING_LICENCE: 'driving licence',
  FIR: 'FIR',
  RC: 'RC',
}

export const docLabel = (type: string) => DOC_LABELS[type as DocType] ?? humanize(type)

export const CATEGORIES: PartCategory[] = ['PLASTIC', 'RUBBER', 'NYLON', 'FIBREGLASS', 'GLASS', 'METAL', 'LABOUR']
