import { zodResolver } from '@hookform/resolvers/zod'
import { TriangleAlert } from 'lucide-react'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { toast } from 'sonner'

import { ApiError } from '@/api/client'
import { useDecision, useRequestInfo, useSettle } from '@/api/hooks'
import type { ClaimAdjusterView, DocType } from '@/api/types'
import { Field } from '@/components/Field'
import { Section } from '@/components/Section'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Textarea } from '@/components/ui/textarea'
import { fieldAria } from '@/lib/aria'
import { formatINR } from '@/lib/format'
import { DOC_LABELS } from '@/lib/labels'

import { decisionSchema, type DecisionMode, type DecisionValues } from './decisionSchema'

const MODES: Record<DecisionMode, string> = {
  APPROVE: 'Approve',
  PARTIAL: 'Partial',
  REJECT: 'Reject',
  INFO: 'Request info',
}

const SETTLEABLE = ['APPROVED', 'PARTIALLY_APPROVED', 'AUTO_APPROVED']

function Form({ claim, onError }: { claim: ClaimAdjusterView; onError: (error: unknown) => void }) {
  const recommendation = claim.ai_recommendation?.recommendation
  // Start on what the AI suggests, so an override is always a deliberate choice.
  const [mode, setMode] = useState<DecisionMode>((recommendation as DecisionMode | undefined) ?? 'APPROVE')
  const [documents, setDocuments] = useState<DocType[]>([])
  const [documentError, setDocumentError] = useState('')
  const [confirmReject, setConfirmReject] = useState<DecisionValues | null>(null)
  const decide = useDecision(claim.id)
  const requestInfo = useRequestInfo(claim.id)
  const enginePayable = claim.decision?.payable_paise ?? 0
  const {
    register,
    control,
    handleSubmit,
    clearErrors,
    formState: { errors },
  } = useForm<DecisionValues>({
    resolver: zodResolver(decisionSchema(mode, claim.claimed_paise)),
    mode: 'onTouched',
    defaultValues: { reason: '', amount: String(enginePayable / 100) },
  })
  const amount = useWatch({ control, name: 'amount' })
  const partial = Math.round(Number(amount) * 100)
  // Mirrors the server: another decision type, or a different partial amount, is an override.
  const overriding =
    mode !== 'INFO' &&
    !!recommendation &&
    (recommendation !== mode || (mode === 'PARTIAL' && partial > 0 && partial !== enginePayable))
  const pending = decide.isPending || requestInfo.isPending

  const send = (values: DecisionValues) =>
    decide.mutate(
      {
        decision: mode as 'APPROVE' | 'PARTIAL' | 'REJECT',
        reason: values.reason.trim(),
        approved_paise: mode === 'PARTIAL' ? Math.round(Number(values.amount) * 100) : null,
        version: claim.version,
      },
      { onSuccess: () => toast.success('Decision saved'), onError },
    )

  const submit = handleSubmit((values) => {
    if (mode === 'INFO') {
      if (documents.length === 0) return setDocumentError('Choose at least one document.')
      return requestInfo.mutate(
        { documents_needed: documents, message: values.reason.trim(), version: claim.version },
        { onSuccess: () => toast.success('Request sent to the customer'), onError },
      )
    }
    if (mode === 'REJECT') return setConfirmReject(values)
    send(values)
  })

  const action = {
    // APPROVE pays the claim in full (DECISIONS.md #17).
    APPROVE: `Approve ${formatINR(claim.claimed_paise)}`,
    PARTIAL: partial > 0 ? `Approve ${formatINR(partial)}` : 'Approve part',
    REJECT: 'Reject claim',
    INFO: 'Send request',
  }[mode]

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      <Tabs
        value={mode}
        onValueChange={(value) => {
          setMode(value as DecisionMode)
          clearErrors()
        }}
      >
        <TabsList aria-label="Decision" className="w-full">
          {Object.entries(MODES).map(([key, label]) => (
            <TabsTrigger key={key} value={key}>
              {label}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      {mode === 'APPROVE' && <p className="text-sm text-muted-foreground">Pays the full claimed amount.</p>}
      {mode === 'PARTIAL' && (
        <Field
          id="amount"
          label="Approved amount (₹)"
          hint={`Rules engine: ${formatINR(enginePayable)} · claimed ${formatINR(claim.claimed_paise)}`}
          error={errors.amount?.message}
        >
          <Input id="amount" inputMode="decimal" {...fieldAria('amount', errors.amount?.message)} {...register('amount')} />
        </Field>
      )}
      {mode === 'INFO' && (
        <fieldset className="space-y-2">
          <legend className="mb-1 text-sm font-medium">Documents needed</legend>
          {Object.entries(DOC_LABELS).map(([type, label]) => (
            <div key={type} className="flex items-center gap-2">
              <Checkbox
                id={`need-${type}`}
                checked={documents.includes(type as DocType)}
                onCheckedChange={(checked) => {
                  setDocumentError('')
                  setDocuments((current) =>
                    checked === true ? [...current, type as DocType] : current.filter((d) => d !== type),
                  )
                }}
              />
              <Label htmlFor={`need-${type}`}>{label}</Label>
            </div>
          ))}
          {documentError && <p className="text-xs text-destructive">{documentError}</p>}
        </fieldset>
      )}
      <Field
        id="reason"
        label={mode === 'INFO' ? 'Message to the customer' : 'Reason'}
        hint={mode === 'INFO' ? 'The customer will see this.' : 'The customer will see this. At least 10 characters.'}
        error={errors.reason?.message}
      >
        <Textarea id="reason" {...fieldAria('reason', errors.reason?.message)} {...register('reason')} />
      </Field>
      {overriding && (
        <p className="flex gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900" role="status">
          <TriangleAlert className="size-4 shrink-0" aria-hidden="true" />
          This differs from the AI recommendation and will be recorded as an override.
        </p>
      )}
      <Button type="submit" className="w-full" variant={mode === 'REJECT' ? 'destructive' : 'default'} disabled={pending}>
        {pending ? 'Saving…' : action}
      </Button>

      <AlertDialog open={confirmReject !== null} onOpenChange={(open) => !open && setConfirmReject(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Reject {claim.claim_number}?</AlertDialogTitle>
            <AlertDialogDescription>The customer will see your reason. This cannot be undone.</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction onClick={() => confirmReject && send(confirmReject)}>Reject claim</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </form>
  )
}

export function DecisionPanel({ claim, onReload }: { claim: ClaimAdjusterView; onReload: () => void }) {
  const [conflict, setConflict] = useState('')
  const settle = useSettle(claim.id)
  const onError = (error: unknown) => {
    if (error instanceof ApiError && error.status === 409) setConflict(error.message)
  }

  return (
    <Section title="Decision">
      {conflict && (
        <div role="alert" className="mb-4 space-y-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm">
          <p className="font-medium">This claim was updated by someone else — reload.</p>
          <p>{conflict}</p>
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setConflict('')
              onReload()
            }}
          >
            Reload claim
          </Button>
        </div>
      )}
      {claim.status === 'UNDER_REVIEW' ? (
        <Form claim={claim} onError={onError} />
      ) : SETTLEABLE.includes(claim.status) ? (
        <div className="space-y-3">
          <p className="text-sm">Approved for {formatINR(claim.payable_paise ?? 0)}. Mark it once the money is paid.</p>
          <Button
            className="w-full"
            disabled={settle.isPending}
            onClick={() =>
              settle.mutate(claim.version, { onSuccess: () => toast.success('Claim marked as settled'), onError })
            }
          >
            {settle.isPending ? 'Saving…' : 'Mark as settled'}
          </Button>
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">No decision is needed at this stage.</p>
      )}
      {claim.decision_reason && (
        <p className="mt-3 text-sm">
          <span className="text-muted-foreground">Recorded reason: </span>
          {claim.decision_reason}
          {claim.ai_overridden && <span className="block text-amber-800">Overrode the AI recommendation.</span>}
        </p>
      )}
    </Section>
  )
}
