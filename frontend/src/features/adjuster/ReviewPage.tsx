import { ArrowLeft, CircleCheck, CircleX, FileText, TriangleAlert } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'

import { useClaim, useEvents, useSummary } from '@/api/hooks'
import type { ClaimAdjusterView, ConsistencyCheck } from '@/api/types'
import { CardSkeleton } from '@/components/CardSkeleton'
import { DocumentViewer } from '@/components/DocumentViewer'
import { EmptyState } from '@/components/EmptyState'
import { ErrorState } from '@/components/ErrorState'
import { ExtractedFields } from '@/components/ExtractedFields'
import { PageHeader } from '@/components/PageHeader'
import { PayoutBreakdown } from '@/components/PayoutBreakdown'
import { RiskBadge } from '@/components/RiskBadge'
import { Section } from '@/components/Section'
import { SlaCountdown } from '@/components/Sla'
import { StatusBadge } from '@/components/StatusBadge'
import { Timeline } from '@/components/Timeline'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { formatDate, formatINR } from '@/lib/format'
import { docLabel, humanize, TYPE_LABELS } from '@/lib/labels'

import { DecisionPanel } from './DecisionPanel'

function mismatchesFor(checks: ConsistencyCheck[], documentId: number) {
  return Object.fromEntries(
    checks
      .filter((check) => check.document_id === documentId && check.status !== 'PASS')
      .map((check) => [check.field, { source: check.source_a, value: check.value_a ?? 'not found' }]),
  )
}

function DocumentPane({ claim }: { claim: ClaimAdjusterView }) {
  const documents = claim.documents
  if (documents.length === 0) return <EmptyState icon={FileText} message="No documents were uploaded." />
  // Open on the first document with a problem.
  const flagged = documents.find((d) => Object.keys(mismatchesFor(claim.consistency, d.id)).length > 0)
  return (
    <Section title="Documents">
      <Tabs defaultValue={String((flagged ?? documents[0]).id)}>
        <div className="overflow-x-auto overflow-y-hidden pb-1">
          <TabsList aria-label="Documents">
            {documents.map((document) => {
              const issues = Object.keys(mismatchesFor(claim.consistency, document.id)).length
              return (
                <TabsTrigger key={document.id} value={String(document.id)}>
                  {docLabel(document.doc_type)}
                  {issues > 0 && <span className="font-semibold text-rose-700">({issues} to check)</span>}
                </TabsTrigger>
              )
            })}
          </TabsList>
        </div>
        {documents.map((document) => (
          <TabsContent key={document.id} value={String(document.id)} className="space-y-4 pt-3">
            <ExtractedFields document={document} mismatches={mismatchesFor(claim.consistency, document.id)} />
            <DocumentViewer document={document} />
          </TabsContent>
        ))}
      </Tabs>
    </Section>
  )
}

function AiSummary({ claim }: { claim: ClaimAdjusterView }) {
  const summary = useSummary(claim.id, claim.version)
  return (
    <Section title="AI summary">
      {summary.isError ? (
        <ErrorState message={summary.error.message} onRetry={() => void summary.refetch()} />
      ) : !summary.data ? (
        <p className="animate-pulse text-sm text-muted-foreground" role="status">
          Summarising the claim…
        </p>
      ) : (
        <p className="text-sm whitespace-pre-line">{summary.data.summary}</p>
      )}
      {(summary.data?.ai_fallback_used || claim.ai_fallback_used) && (
        <p className="mt-2 text-xs text-amber-800">AI assist unavailable — please verify fields.</p>
      )}
    </Section>
  )
}

const CHECK_ICONS = {
  PASS: <CircleCheck className="size-4 shrink-0 text-success" aria-hidden="true" />,
  WARN: <TriangleAlert className="size-4 shrink-0 text-warning" aria-hidden="true" />,
  FAIL: <CircleX className="size-4 shrink-0 text-destructive" aria-hidden="true" />,
}

function Checks({ checks }: { checks: ConsistencyCheck[] }) {
  if (checks.length === 0) return <p className="text-sm text-muted-foreground">No checks have run.</p>
  const order = { FAIL: 0, WARN: 1, PASS: 2 }
  return (
    <ul className="space-y-2">
      {[...checks]
        .sort((a, b) => order[a.status as keyof typeof order] - order[b.status as keyof typeof order])
        .map((check) => (
          <li key={`${check.check}-${check.source_b}`} className="flex gap-2 text-sm">
            {CHECK_ICONS[check.status as keyof typeof CHECK_ICONS]}
            <div>
              <p>
                <span className="font-semibold">{check.status}</span> · {humanize(check.check)} — {check.message}
              </p>
              {check.status !== 'PASS' && (
                <p className="text-xs">
                  {docLabel(check.source_a)}:{' '}
                  <mark className="rounded bg-slate-100 px-1 font-semibold">{check.value_a ?? '—'}</mark> vs{' '}
                  {docLabel(check.source_b).toLowerCase()}:{' '}
                  <mark className="rounded bg-rose-100 px-1 font-semibold text-rose-900">{check.value_b ?? '—'}</mark>
                </p>
              )}
            </div>
          </li>
        ))}
    </ul>
  )
}

function Risk({ claim }: { claim: ClaimAdjusterView }) {
  return (
    <div className="space-y-3">
      <RiskBadge level={claim.risk_level} score={claim.risk_score} />
      {claim.risk_breakdown.length === 0 && <p className="text-sm text-muted-foreground">No risk signals.</p>}
      {claim.risk_breakdown.map((signal, index) => (
        <div key={index}>
          <p className="flex justify-between gap-2 text-sm">
            <span>{signal.detail}</span>
            <span className="font-semibold">+{signal.points}</span>
          </p>
          <div className="h-1.5 rounded-full bg-slate-100" aria-hidden="true">
            <div className="h-full rounded-full bg-rose-500" style={{ width: `${Math.min(100, signal.points * 2)}%` }} />
          </div>
        </div>
      ))}
    </div>
  )
}

function History({ claim }: { claim: ClaimAdjusterView }) {
  const events = useEvents(claim.id, claim.version)
  if (events.isError) return <ErrorState message={events.error.message} onRetry={() => void events.refetch()} />
  return events.data ? <Timeline events={events.data} /> : <CardSkeleton />
}

export function ReviewPage() {
  const id = Number(useParams().id)
  const query = useClaim<ClaimAdjusterView>(id)
  if (query.isError) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  const claim = query.data
  if (!claim) return <CardSkeleton rows={8} />
  const recommendation = claim.ai_recommendation

  return (
    <>
      <PageHeader
        title={
          <>
            {claim.claim_number} <StatusBadge status={claim.status} />
            <RiskBadge level={claim.risk_level} score={claim.risk_score} />
          </>
        }
        description={`${claim.customer.name} · ${TYPE_LABELS[claim.type as keyof typeof TYPE_LABELS]} (${humanize(claim.cause)}) · ${claim.policy.make_model} ${claim.policy.vehicle_reg} · ${formatDate(claim.incident_date)} · claimed ${formatINR(claim.claimed_paise)}`}
        actions={
          <>
            {claim.status === 'UNDER_REVIEW' && <SlaCountdown due={claim.sla_due_at} />}
            {claim.status === 'UNDER_REVIEW' && (
              <Button
                variant="outline"
                onClick={() => document.getElementById('decision')?.scrollIntoView({ behavior: 'smooth' })}
              >
                Go to decision
              </Button>
            )}
            <Button variant="ghost" asChild>
              <Link to="/adjuster">
                <ArrowLeft aria-hidden="true" /> Queue
              </Link>
            </Button>
          </>
        }
      />
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <div className="min-w-0 space-y-6">
          <DocumentPane claim={claim} />
          <Section title="What the customer said">
            <p className="text-sm">{claim.description || 'No description given.'}</p>
          </Section>
          <Section title="Timeline">
            <History claim={claim} />
          </Section>
        </div>
        <div className="min-w-0 space-y-4 lg:sticky lg:top-4 lg:max-h-[calc(100vh-2rem)] lg:overflow-y-auto lg:pr-1">
          <AiSummary claim={claim} />
          <Section title="Document checks">
            <Checks checks={claim.consistency} />
          </Section>
          <Section title="Risk score">
            <Risk claim={claim} />
          </Section>
          <Section title="Rules engine" description={claim.rules_version ? `Version ${claim.rules_version}` : undefined}>
            {claim.decision ? (
              <PayoutBreakdown decision={claim.decision} />
            ) : (
              <p className="text-sm text-muted-foreground">Not calculated yet.</p>
            )}
          </Section>
          <Section title="AI recommendation">
            {recommendation ? (
              <>
                <p className="text-lg font-semibold">{humanize(recommendation.recommendation)}</p>
                <p className="text-sm">{recommendation.reason}</p>
              </>
            ) : (
              <p className="text-sm text-muted-foreground">No recommendation for this claim.</p>
            )}
          </Section>
          <div id="decision">
            <DecisionPanel key={claim.version} claim={claim} onReload={() => void query.refetch()} />
          </div>
        </div>
      </div>
    </>
  )
}
