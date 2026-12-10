import { zodResolver } from '@hookform/resolvers/zod'
import { Calculator, Plus, Trash2 } from 'lucide-react'
import { Controller, useFieldArray, useForm, useWatch } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { useCreateClaim, useEstimate, useUpdateClaim } from '@/api/hooks'
import type { ClaimCustomerView, EstimateRequest, LineItemIn, Policy } from '@/api/types'
import { CardSkeleton } from '@/components/CardSkeleton'
import { CounterfactualList } from '@/components/CounterfactualCard'
import { EmptyState } from '@/components/EmptyState'
import { ErrorState } from '@/components/ErrorState'
import { Field } from '@/components/Field'
import { Money } from '@/components/Money'
import { PayoutBreakdown } from '@/components/PayoutBreakdown'
import { Section } from '@/components/Section'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { fieldAria } from '@/lib/aria'
import { todayISO } from '@/lib/format'
import { CATEGORIES, CAUSES_BY_TYPE, humanize, TYPE_LABELS } from '@/lib/labels'
import { useDebounced } from '@/lib/useDebounced'

import { stepOneSchema, toLineItem, type StepOneValues } from './schema'

const CATEGORY_HINT = 'Plastic, metal, glass and so on decide how much depreciation applies.'

function buildRequest(values: StepOneValues, policy: Policy | undefined): EstimateRequest | null {
  const parsed = z
    .object({ policy_id: z.string().min(1), cause: z.string().min(1), incident_date: z.iso.date() })
    .safeParse(values)
  if (!parsed.success || !policy || values.incident_date > todayISO()) return null
  const theft = values.type === 'THEFT'
  const lines: LineItemIn[] = theft
    ? []
    : values.items
        .filter((item) => Number(item.amount) > 0 && Number(item.amount) <= 100_000_000)
        .map((item) => toLineItem({ ...item, description: item.description.trim() || 'Item' }))
  if (!theft && lines.length === 0) return null
  return {
    policy_id: policy.id,
    type: values.type,
    cause: values.cause as EstimateRequest['cause'],
    incident_date: values.incident_date,
    line_items: lines,
    claimed_paise: theft ? policy.idv_paise : lines.reduce((sum, line) => sum + line.amount_paise, 0),
  }
}

function Preview({ request }: { request: EstimateRequest | null }) {
  const estimate = useEstimate(request)
  if (!request) {
    return <EmptyState icon={Calculator} message="Add the incident details and a rough amount to see your payout." />
  }
  if (estimate.isError) {
    return <ErrorState message={estimate.error.message} onRetry={() => void estimate.refetch()} />
  }
  if (!estimate.data) return <CardSkeleton rows={5} />
  // The preview knows nothing about uploads, so documents are listed in the next step instead.
  const { decision, counterfactuals } = estimate.data
  return (
    <div className="space-y-4">
      <Section title="Estimated payout" description="A preview only. Nothing is filed yet.">
        <p className="text-3xl font-semibold" aria-live="polite">
          <Money paise={decision.payable_paise} />
        </p>
        <p className="mb-4 text-sm text-muted-foreground">
          of <Money paise={decision.claimed_paise} /> claimed
        </p>
        <PayoutBreakdown decision={{ ...decision, missing_documents: [] }} />
      </Section>
      {counterfactuals.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-base font-semibold">What would change this</h2>
          <CounterfactualList items={counterfactuals} />
        </section>
      )}
    </div>
  )
}

export function IncidentStep({
  policies,
  claim,
  onSaved,
}: {
  policies: Policy[]
  claim: ClaimCustomerView | null
  onSaved: (claim: ClaimCustomerView) => void
}) {
  const create = useCreateClaim()
  const update = useUpdateClaim(claim?.id ?? 0)
  const {
    register,
    control,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<StepOneValues>({
    resolver: zodResolver(stepOneSchema),
    mode: 'onTouched',
    defaultValues: {
      policy_id: String(claim?.policy.id ?? (policies.length === 1 ? policies[0].id : '')),
      type: (claim?.type as StepOneValues['type']) ?? 'ACCIDENT',
      cause: claim?.cause ?? 'COLLISION',
      incident_date: claim?.incident_date ?? '',
      description: claim?.description ?? '',
      items: claim?.line_items.length
        ? claim.line_items.map((line) => ({
            description: line.description,
            category: line.category as LineItemIn['category'],
            amount: String(line.amount_paise / 100),
          }))
        : [{ description: '', category: 'PLASTIC', amount: '' }],
    },
  })
  const { fields, append, remove } = useFieldArray({ control, name: 'items' })
  const values = useWatch({ control }) as StepOneValues
  const policy = policies.find((p) => String(p.id) === values.policy_id)
  // Serialised so the debounce only restarts when the request really changes.
  const serialised = JSON.stringify(buildRequest(values, policy))
  const request = JSON.parse(useDebounced(serialised, 500)) as EstimateRequest | null
  const theft = values.type === 'THEFT'

  const submit = handleSubmit(async (form) => {
    const lines = theft ? [] : form.items.map(toLineItem)
    const body = {
      type: form.type,
      cause: form.cause as EstimateRequest['cause'],
      incident_date: form.incident_date,
      description: form.description,
      line_items: lines,
      claimed_paise: theft ? policy!.idv_paise : lines.reduce((sum, line) => sum + line.amount_paise, 0),
    }
    try {
      const saved = claim
        ? await update.mutateAsync(body)
        : await create.mutateAsync({ ...body, policy_id: Number(form.policy_id) })
      toast.success(claim ? 'Changes saved' : `Draft ${saved.claim_number} saved`)
      onSaved(saved)
    } catch {
      // The error toast is shown globally; the form keeps what was typed.
    }
  })

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[1fr_26rem]">
      <form onSubmit={submit} noValidate className="space-y-4">
        <Section title="Policy and incident">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="policy" label="Policy" error={errors.policy_id?.message} className="sm:col-span-2">
              <Controller
                control={control}
                name="policy_id"
                render={({ field }) => (
                  <Select value={field.value} onValueChange={field.onChange} disabled={!!claim}>
                    <SelectTrigger id="policy" className="w-full" onBlur={field.onBlur}>
                      <SelectValue placeholder="Choose a car" />
                    </SelectTrigger>
                    <SelectContent>
                      {policies.map((p) => (
                        <SelectItem key={p.id} value={String(p.id)}>
                          {p.make_model} · {p.vehicle_reg}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
            </Field>
            <Field id="type" label="Claim type">
              <Controller
                control={control}
                name="type"
                render={({ field }) => (
                  <Select
                    value={field.value}
                    onValueChange={(next: StepOneValues['type']) => {
                      field.onChange(next)
                      setValue('cause', CAUSES_BY_TYPE[next][0])
                    }}
                  >
                    <SelectTrigger id="type" className="w-full">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {Object.entries(TYPE_LABELS).map(([key, label]) => (
                        <SelectItem key={key} value={key}>
                          {label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
            </Field>
            <Field id="cause" label="What happened" error={errors.cause?.message}>
              <Controller
                control={control}
                name="cause"
                render={({ field }) => (
                  <Select value={field.value} onValueChange={field.onChange}>
                    <SelectTrigger id="cause" className="w-full">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {CAUSES_BY_TYPE[values.type].map((cause) => (
                        <SelectItem key={cause} value={cause}>
                          {humanize(cause)}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
            </Field>
            <Field id="incident_date" label="Date of incident" error={errors.incident_date?.message}>
              <Input
                id="incident_date"
                type="date"
                max={todayISO()}
                {...fieldAria('incident_date', errors.incident_date?.message)}
                {...register('incident_date')}
              />
            </Field>
            <Field id="description" label="Describe it" error={errors.description?.message} className="sm:col-span-2">
              <Textarea
                id="description"
                placeholder="Where and how did it happen?"
                {...fieldAria('description', errors.description?.message)}
                {...register('description')}
              />
            </Field>
          </div>
        </Section>

        {theft ? (
          <Section title="Amount">
            <p className="text-sm">
              A theft claim is for the insured value of the car
              {policy && (
                <>
                  : <Money paise={policy.idv_paise} className="font-semibold" />
                </>
              )}
              .
            </p>
          </Section>
        ) : (
          <Section title="Damage and rough costs" description={CATEGORY_HINT}>
            <div className="space-y-4">
              {fields.map((row, index) => {
                const error = errors.items?.[index]
                return (
                  <fieldset key={row.id} className="grid items-start gap-2 sm:grid-cols-[1fr_9rem_8rem_auto]">
                    <legend className="sr-only">Item {index + 1}</legend>
                    <Field id={`item-${index}`} label="Part or work" error={error?.description?.message}>
                      <Input
                        id={`item-${index}`}
                        placeholder="e.g. Front bumper"
                        {...fieldAria(`item-${index}`, error?.description?.message)}
                        {...register(`items.${index}.description`)}
                      />
                    </Field>
                    <Field id={`category-${index}`} label="Material">
                      <Controller
                        control={control}
                        name={`items.${index}.category`}
                        render={({ field }) => (
                          <Select value={field.value} onValueChange={field.onChange}>
                            <SelectTrigger id={`category-${index}`} className="w-full">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              {CATEGORIES.map((category) => (
                                <SelectItem key={category} value={category}>
                                  {humanize(category)}
                                </SelectItem>
                              ))}
                            </SelectContent>
                          </Select>
                        )}
                      />
                    </Field>
                    <Field id={`amount-${index}`} label="Amount (₹)" error={error?.amount?.message}>
                      <Input
                        id={`amount-${index}`}
                        inputMode="decimal"
                        {...fieldAria(`amount-${index}`, error?.amount?.message)}
                        {...register(`items.${index}.amount`)}
                      />
                    </Field>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      className="sm:mt-5"
                      aria-label={`Remove item ${index + 1}`}
                      disabled={fields.length === 1}
                      onClick={() => remove(index)}
                    >
                      <Trash2 />
                    </Button>
                  </fieldset>
                )
              })}
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={fields.length >= 50}
                onClick={() => append({ description: '', category: 'PLASTIC', amount: '' })}
              >
                <Plus aria-hidden="true" /> Add item
              </Button>
            </div>
          </Section>
        )}
        <div className="flex justify-end">
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Saving…' : 'Continue to documents'}
          </Button>
        </div>
      </form>
      <aside aria-label="Payout preview" className="lg:sticky lg:top-4">
        <Preview request={request} />
      </aside>
    </div>
  )
}
