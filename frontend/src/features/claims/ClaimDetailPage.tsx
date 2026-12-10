import { FileText, Loader2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { isProcessing, useClaim, useEvents, useExplanation } from '@/api/hooks'
import type { ClaimCustomerView, DocType, DocumentOut } from '@/api/types'
import { CardSkeleton } from '@/components/CardSkeleton'
import { CounterfactualList } from '@/components/CounterfactualCard'
import { DocumentViewer } from '@/components/DocumentViewer'
import { EmptyState } from '@/components/EmptyState'
import { ErrorState } from '@/components/ErrorState'
import { Money } from '@/components/Money'
import { PageHeader } from '@/components/PageHeader'
import { PayoutBreakdown } from '@/components/PayoutBreakdown'
import { Section } from '@/components/Section'
import { SlaCountdown } from '@/components/Sla'
import { StatusBadge } from '@/components/StatusBadge'
import { Timeline } from '@/components/Timeline'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { formatDate, formatDateTime } from '@/lib/format'
import { latestOfType } from '@/lib/documents'
import { docLabel, TYPE_LABELS } from '@/lib/labels'

import { DocumentUploads } from './DocumentUploads'
import { SubmitButton } from './SubmitButton'

const FINAL = ['AUTO_APPROVED', 'APPROVED', 'PARTIALLY_APPROVED', 'SETTLED', 'REJECTED']

function NeedsInfo({ claim }: { claim: ClaimCustomerView }) {
  const types = (
    claim.requested_documents?.types.length
      ? claim.requested_documents.types
      : (claim.decision?.missing_documents ?? [])
  ) as DocType[]
  const reading = claim.documents.some((d) => d.extraction_status === 'PENDING')
  const missing = types.filter((type) => !latestOfType(claim.documents, type))
  return (
    <section className="mb-6 space-y-4 rounded-xl border-2 border-amber-300 bg-amber-50 p-5">
      <div>
        <h2 className="text-lg font-semibold">We need a little more from you</h2>
        {claim.requested_documents?.message && <p className="text-sm">{claim.requested_documents.message}</p>}
        {claim.verification_notes.map((note) => (
          <p key={note} className="text-sm">
            {note}
          </p>
        ))}
        {claim.sla_due_at && (
          <p className="mt-1 text-sm">
            Please reply by {formatDate(claim.sla_due_at)} (<SlaCountdown due={claim.sla_due_at} />)
          </p>
        )}
      </div>
      {types.length > 0 && <DocumentUploads claim={claim} types={types} />}
      <div className="flex flex-wrap gap-2">
        <SubmitButton claimId={claim.id} label="Resubmit claim" disabled={reading || missing.length > 0} />
        <Button variant="outline" asChild>
          <Link to={`/claims/new?claim=${claim.id}`}>Edit claim details</Link>
        </Button>
      </div>
    </section>
  )
}

function Explanation({ claim }: { claim: ClaimCustomerView }) {
  const explanation = useExplanation(claim.id, claim.version, !!claim.decision)
  if (!claim.decision) return null
  return (
    <Section title="In plain words">
      {explanation.isError ? (
        <ErrorState message={explanation.error.message} onRetry={() => void explanation.refetch()} />
      ) : !explanation.data ? (
        <p className="animate-pulse text-sm text-muted-foreground" role="status">
          Writing your explanation…
        </p>
      ) : (
        <>
          <p className="text-sm whitespace-pre-line">{explanation.data.text}</p>
          {explanation.data.ai_fallback_used && (
            <p className="mt-2 text-xs text-muted-foreground">AI assist was unavailable; this is our standard summary.</p>
          )}
        </>
      )}
    </Section>
  )
}

function Documents({ documents }: { documents: DocumentOut[] }) {
  if (documents.length === 0) return <EmptyState icon={FileText} message="No documents uploaded yet." />
  return (
    <ul className="divide-y">
      {documents.map((document) => (
        <li key={document.id} className="flex items-center justify-between gap-3 py-2">
          <div className="min-w-0">
            <p className="text-sm font-medium">{docLabel(document.doc_type)}</p>
            <p className="truncate text-xs text-muted-foreground">
              {document.original_filename} · {formatDateTime(document.created_at)}
            </p>
          </div>
          <Dialog>
            <DialogTrigger asChild>
              <Button variant="outline" size="sm" aria-label={`View ${docLabel(document.doc_type)}`}>
                View
              </Button>
            </DialogTrigger>
            <DialogContent className="sm:max-w-2xl">
              <DialogTitle>{docLabel(document.doc_type)}</DialogTitle>
              <DialogDescription>{document.original_filename}</DialogDescription>
              <DocumentViewer document={document} />
            </DialogContent>
          </Dialog>
        </li>
      ))}
    </ul>
  )
}

function History({ claim }: { claim: ClaimCustomerView }) {
  const events = useEvents(claim.id, claim.version)
  if (events.isError) return <ErrorState message={events.error.message} onRetry={() => void events.refetch()} />
  if (!events.data) return <CardSkeleton />
  if (events.data.length === 0) return <p className="text-sm text-muted-foreground">Nothing has happened yet.</p>
  return <Timeline events={events.data} />
}

function Detail({ claim }: { claim: ClaimCustomerView }) {
  const [mountedStatus] = useState(claim.status)
  const final = FINAL.includes(claim.status)
  const { decision } = claim
  const payable = claim.status === 'REJECTED' ? 0 : (claim.payable_paise ?? decision?.payable_paise)
  return (
    <>
      <PageHeader
        title={
          <>
            {claim.claim_number} <StatusBadge status={claim.status} />
          </>
        }
        description={`${TYPE_LABELS[claim.type as keyof typeof TYPE_LABELS]} · ${claim.policy.make_model} ${claim.policy.vehicle_reg} · ${formatDate(claim.incident_date)}`}
        actions={
          claim.status === 'DRAFT' && (
            <Button asChild>
              <Link to={`/claims/new?claim=${claim.id}`}>Continue your claim</Link>
            </Button>
          )
        }
      />

      <p className="sr-only" aria-live="polite">
        {claim.status !== mountedStatus && `Claim status is now ${claim.status.replaceAll('_', ' ')}`}
      </p>
      {isProcessing(claim.status) && (
        <div className="mb-6 flex items-center gap-3 rounded-xl border border-sky-200 bg-sky-50 p-4 text-sm" role="status">
          <Loader2 className="size-5 animate-spin text-info" aria-hidden="true" />
          Reading your documents and checking your claim. This page updates by itself.
        </div>
      )}
      {claim.status === 'NEEDS_INFO' && <NeedsInfo claim={claim} />}

      <div className="mb-6 grid gap-4 rounded-xl border bg-card p-5 shadow-sm sm:grid-cols-3">
        <div>
          <p className="text-sm text-muted-foreground">{final ? 'Payable' : 'Estimated payout'}</p>
          <p className="text-3xl font-semibold">
            <Money paise={payable} />
          </p>
        </div>
        <div>
          <p className="text-sm text-muted-foreground">Claimed</p>
          <p className="text-3xl font-semibold text-slate-600">
            <Money paise={claim.claimed_paise} />
          </p>
        </div>
        {claim.status === 'UNDER_REVIEW' && claim.sla_due_at && (
          <div>
            <p className="text-sm text-muted-foreground">Decision expected by</p>
            <p className="font-semibold">{formatDateTime(claim.sla_due_at)}</p>
            <p className="text-sm">
              <SlaCountdown due={claim.sla_due_at} />
            </p>
          </div>
        )}
      </div>

      <div className="grid items-start gap-6 lg:grid-cols-[1fr_20rem]">
        <div className="min-w-0 space-y-6">
          {/* A request for information already shows its message in the action panel. */}
          {claim.decision_reason && claim.status !== 'NEEDS_INFO' && (
            <Section title="Note from your claims adjuster">
              <p className="text-sm">{claim.decision_reason}</p>
            </Section>
          )}
          {claim.status !== 'NEEDS_INFO' && claim.verification_notes.length > 0 && !final && (
            <Section title="Being checked">
              {claim.verification_notes.map((note) => (
                <p key={note} className="text-sm">
                  {note}
                </p>
              ))}
            </Section>
          )}
          <Section title="Payout breakdown">
            {decision ? (
              <>
                <PayoutBreakdown decision={decision} />
                {final && payable != null && payable !== decision.payable_paise && (
                  <p className="mt-3 rounded-lg bg-indigo-50 p-3 text-sm">
                    The rules worked out <Money paise={decision.payable_paise} />. Your claims adjuster decided on{' '}
                    <strong>
                      <Money paise={payable} />
                    </strong>
                    .
                  </p>
                )}
              </>
            ) : (
              <p className="text-sm text-muted-foreground">The breakdown appears once your claim has been checked.</p>
            )}
          </Section>
          {claim.counterfactuals.length > 0 && (
            <section className="space-y-3">
              <h2 className="text-base font-semibold">What would change this</h2>
              <CounterfactualList items={claim.counterfactuals} />
            </section>
          )}
          <Explanation claim={claim} />
          <Section title="Documents">
            <Documents documents={claim.documents} />
          </Section>
        </div>
        <Section title="Timeline">
          <History claim={claim} />
        </Section>
      </div>
    </>
  )
}

export function ClaimDetailPage() {
  const id = Number(useParams().id)
  const claim = useClaim(id)
  if (claim.isError) return <ErrorState message={claim.error.message} onRetry={() => void claim.refetch()} />
  if (!claim.data) return <CardSkeleton rows={8} />
  return <Detail key={claim.data.id} claim={claim.data} />
}
