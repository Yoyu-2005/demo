import { CheckCircle2 } from 'lucide-react'
import { useState } from 'react'
import { Link, Navigate, useSearchParams } from 'react-router-dom'
import { toast } from 'sonner'

import { useClaim, useEstimate, usePolicies, useUpdateClaim } from '@/api/hooks'
import type { ClaimCustomerView, DocType, EstimateRequest, LineItemIn } from '@/api/types'
import { CardSkeleton } from '@/components/CardSkeleton'
import { EmptyState } from '@/components/EmptyState'
import { ErrorState } from '@/components/ErrorState'
import { Money } from '@/components/Money'
import { PageHeader } from '@/components/PageHeader'
import { PayoutBreakdown } from '@/components/PayoutBreakdown'
import { Section } from '@/components/Section'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Label } from '@/components/ui/label'
import { extractedOf, latestOfType, type InvoiceFields } from '@/lib/documents'
import { formatDate, formatINR } from '@/lib/format'
import { docLabel, humanize, TYPE_LABELS } from '@/lib/labels'
import { cn } from '@/lib/utils'

import { DocumentUploads } from './DocumentUploads'
import { IncidentStep } from './IncidentStep'
import { SubmitButton } from './SubmitButton'

const STEPS = ['Incident', 'Documents', 'Review', 'Submitted']

function Progress({ step }: { step: number }) {
  return (
    <ol className="mb-6 flex gap-2" aria-label="Progress">
      {STEPS.map((name, index) => (
        <li
          key={name}
          aria-current={step === index + 1 ? 'step' : undefined}
          className={cn(
            'flex-1 border-t-4 pt-2 text-xs sm:text-sm',
            index < step ? 'border-primary font-medium' : 'border-slate-200 text-muted-foreground',
          )}
        >
          {index + 1}. {name}
        </li>
      ))}
    </ol>
  )
}

/** The documents this claim needs come from the rules engine, not from the UI. */
function useRequirements(claim: ClaimCustomerView) {
  const request: EstimateRequest = {
    policy_id: claim.policy.id,
    type: claim.type as EstimateRequest['type'],
    cause: claim.cause as EstimateRequest['cause'],
    incident_date: claim.incident_date,
    claimed_paise: claim.claimed_paise,
    line_items: claim.line_items.map((line) => ({
      description: line.description,
      category: line.category as LineItemIn['category'],
      amount_paise: line.amount_paise,
    })),
  }
  return useEstimate(request)
}

function InvoiceSync({ claim }: { claim: ClaimCustomerView }) {
  const update = useUpdateClaim(claim.id)
  const invoice = latestOfType(claim.documents, 'REPAIR_INVOICE')
  const fields = invoice ? (extractedOf(invoice).fields as InvoiceFields | undefined) : undefined
  if (!fields?.total_paise || !fields.line_items?.length || fields.total_paise === claim.claimed_paise) return null
  const { line_items, total_paise } = fields
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
      <p>
        Your invoice says <strong>{formatINR(total_paise)}</strong>, but you entered{' '}
        <strong>{formatINR(claim.claimed_paise)}</strong>.
      </p>
      <Button
        variant="outline"
        size="sm"
        disabled={update.isPending}
        onClick={() =>
          update.mutate(
            { line_items, claimed_paise: total_paise },
            { onSuccess: () => toast.success('Amounts updated from your invoice') },
          )
        }
      >
        Use invoice amounts
      </Button>
    </div>
  )
}

function DocumentsStep({
  claim,
  onBack,
  onNext,
}: {
  claim: ClaimCustomerView
  onBack: () => void
  onNext: () => void
}) {
  const [confirmed, setConfirmed] = useState(false)
  const requirements = useRequirements(claim)
  if (requirements.isError) {
    return <ErrorState message={requirements.error.message} onRetry={() => void requirements.refetch()} />
  }
  if (!requirements.data) return <CardSkeleton />
  const required = requirements.data.decision.missing_documents as DocType[]
  const types = [...new Set([...required, ...(claim.documents.map((d) => d.doc_type) as DocType[])])]
  const missing = required.filter((type) => !latestOfType(claim.documents, type))
  const reading = claim.documents.some((d) => d.extraction_status === 'PENDING')
  const needsConfirm = claim.documents.length > 0

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        Upload what applies. We read each file and show you what we found — please check it.
      </p>
      <DocumentUploads claim={claim} types={types} />
      <InvoiceSync claim={claim} />
      {missing.length > 0 && (
        <p className="text-sm text-amber-800">
          Still needed: {missing.map(docLabel).join(', ')}. You can submit without them, but we will ask for them
          before deciding.
        </p>
      )}
      {needsConfirm && (
        <div className="flex items-center gap-2">
          <Checkbox id="confirm" checked={confirmed} onCheckedChange={(value) => setConfirmed(value === true)} />
          <Label htmlFor="confirm">I have checked the details read from my documents</Label>
        </div>
      )}
      <div className="flex justify-between">
        <Button variant="outline" onClick={onBack}>
          Back
        </Button>
        <Button disabled={reading || (needsConfirm && !confirmed)} onClick={onNext}>
          {reading ? 'Reading your documents…' : 'Review claim'}
        </Button>
      </div>
    </div>
  )
}

function ReviewStep({
  claim,
  onBack,
}: {
  claim: ClaimCustomerView
  onBack: () => void
}) {
  const requirements = useRequirements(claim)
  const decision = requirements.data?.decision
  return (
    <div className="space-y-4">
      <Section title="Your claim">
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          {[
            ['Car', `${claim.policy.make_model} · ${claim.policy.vehicle_reg}`],
            ['Type', `${TYPE_LABELS[claim.type as keyof typeof TYPE_LABELS]} — ${humanize(claim.cause)}`],
            ['Date of incident', formatDate(claim.incident_date)],
            ['Documents', claim.documents.map((d) => docLabel(d.doc_type)).join(', ') || 'None yet'],
            ['What happened', claim.description],
          ].map(([term, value]) => (
            <div key={term}>
              <dt className="text-muted-foreground">{term}</dt>
              <dd className="break-words">{value}</dd>
            </div>
          ))}
        </dl>
      </Section>
      <Section title="Expected payout" description="Final once your claim has been checked.">
        {requirements.isError ? (
          <ErrorState message={requirements.error.message} onRetry={() => void requirements.refetch()} />
        ) : !decision ? (
          <CardSkeleton />
        ) : (
          <>
            <p className="mb-4 text-3xl font-semibold">
              <Money paise={decision.payable_paise} />
            </p>
            <PayoutBreakdown
              decision={{
                ...decision,
                missing_documents: decision.missing_documents.filter((type) => !latestOfType(claim.documents, type)),
              }}
            />
          </>
        )}
      </Section>
      <div className="flex justify-between">
        <Button variant="outline" onClick={onBack}>
          Back
        </Button>
        <SubmitButton claimId={claim.id} label="Submit claim" />
      </div>
    </div>
  )
}

function SubmittedStep({ claim }: { claim: ClaimCustomerView }) {
  return (
    <div className="mx-auto max-w-lg space-y-4 rounded-xl border bg-card p-8 text-center" role="status">
      <CheckCircle2 className="mx-auto size-10 text-success" aria-hidden="true" />
      <h2 className="text-xl font-semibold">We've received your claim</h2>
      <p className="text-2xl font-semibold">{claim.claim_number}</p>
      <ol className="space-y-1 text-sm text-muted-foreground">
        <li>1. We check your documents against your policy.</li>
        <li>2. Small, complete claims can be approved automatically.</li>
        <li>3. Otherwise a claims adjuster decides, and you can follow it online.</li>
      </ol>
      <Button asChild>
        <Link to={`/claims/${claim.id}`}>Track my claim</Link>
      </Button>
    </div>
  )
}

function Wizard({ claimId }: { claimId: number | null }) {
  const [, setParams] = useSearchParams()
  const [step, setStep] = useState(1)
  const policies = usePolicies()
  const claim = useClaim(claimId)

  const error = policies.error ?? claim.error
  if (error) {
    return (
      <ErrorState
        message={error.message}
        onRetry={() => {
          void policies.refetch()
          if (claimId !== null) void claim.refetch()
        }}
      />
    )
  }
  if (!policies.data || (claimId !== null && !claim.data)) return <CardSkeleton rows={6} />
  const data = claim.data ?? null
  const editable = !data || data.status === 'DRAFT' || data.status === 'NEEDS_INFO'
  if (data && !editable && step < 3) return <Navigate to={`/claims/${data.id}`} replace />
  // Later steps need a saved claim; once it leaves DRAFT the wizard is finished.
  const current = !data ? 1 : editable ? Math.min(step, 3) : 4
  if (policies.data.items.length === 0) {
    return <EmptyState icon={CheckCircle2} message="You need a policy before you can file a claim." />
  }

  return (
    <>
      <Progress step={current} />
      {current === 1 && (
        <IncidentStep
          policies={policies.data.items}
          claim={data}
          onSaved={(saved) => {
            setParams({ claim: String(saved.id) }, { replace: true, state: { wizard: true } })
            setStep(2)
          }}
        />
      )}
      {current === 2 && data && <DocumentsStep claim={data} onBack={() => setStep(1)} onNext={() => setStep(3)} />}
      {current === 3 && data && <ReviewStep claim={data} onBack={() => setStep(2)} />}
      {current === 4 && data && <SubmittedStep claim={data} />}
    </>
  )
}

export function NewClaimPage() {
  const [params] = useSearchParams()
  const id = Number(params.get('claim')) || null
  return (
    <>
      <PageHeader title="File a claim" description="See your expected payout as you go." />
      <Wizard claimId={id} />
    </>
  )
}
