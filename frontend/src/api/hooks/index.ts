import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { api } from '../client'
import type {
  Analytics,
  ClaimAdjusterView,
  ClaimCreate,
  ClaimCustomerView,
  ClaimEvent,
  ClaimUpdate,
  DecisionRequest,
  DocType,
  DocumentOut,
  EstimateRequest,
  EstimateResponse,
  Explanation,
  Page,
  Policy,
  RequestInfoRequest,
  Summary,
} from '../types'

export const isProcessing = (status: string) => status === 'SUBMITTED' || status === 'AI_PROCESSING'

export function usePolicies() {
  return useQuery({
    queryKey: ['policies'],
    queryFn: () => api.get<Page<Policy>>('/policies', { page_size: 100 }),
  })
}

export interface ClaimFilters {
  status?: string
  type?: string
  risk?: string
  q?: string
  sort?: string
  page?: number
  page_size?: number
}

export function useClaims<T>(filters: ClaimFilters) {
  return useQuery({
    queryKey: ['claims', filters],
    queryFn: () => api.get<Page<T>>('/claims', { ...filters }),
    placeholderData: keepPreviousData,
  })
}

export function useClaim<T extends ClaimCustomerView>(id: number | null) {
  return useQuery({
    queryKey: ['claim', id],
    queryFn: () => api.get<T>(`/claims/${id}`),
    enabled: id !== null,
    // Poll while AI work is running.
    refetchInterval: (query) => {
      const claim = query.state.data
      if (!claim) return false
      const busy = isProcessing(claim.status) || claim.documents.some((d) => d.extraction_status === 'PENDING')
      return busy ? 2000 : false
    },
  })
}

export function useEvents(id: number, version: number) {
  return useQuery({
    queryKey: ['events', id, version],
    queryFn: () => api.get<ClaimEvent[]>(`/claims/${id}/events`),
    placeholderData: keepPreviousData,
  })
}

export function useExplanation(id: number, version: number, enabled: boolean) {
  return useQuery({
    queryKey: ['explanation', id, version],
    queryFn: () => api.get<Explanation>(`/claims/${id}/explanation`, { lang: 'en' }),
    enabled,
  })
}

export function useSummary(id: number, version: number) {
  return useQuery({
    queryKey: ['summary', id, version],
    queryFn: () => api.get<Summary>(`/adjuster/claims/${id}/summary`),
  })
}

export function useAnalytics() {
  return useQuery({ queryKey: ['analytics'], queryFn: () => api.get<Analytics>('/analytics/summary') })
}

export function useEstimate(request: EstimateRequest | null) {
  return useQuery({
    queryKey: ['estimate', request],
    queryFn: () => api.post<EstimateResponse>('/estimate', request),
    enabled: request !== null,
    placeholderData: keepPreviousData,
  })
}

/** Writes the returned claim to the cache and refreshes everything derived from it. */
function useClaimMutation<TInput, TClaim extends ClaimCustomerView>(
  mutationFn: (input: TInput) => Promise<TClaim>,
  // Shown from here so it survives the calling component unmounting.
  success?: string,
) {
  const client = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: (claim) => {
      if (success) toast.success(success)
      client.setQueryData(['claim', claim.id], claim)
      void client.invalidateQueries({ queryKey: ['claims'] })
      void client.invalidateQueries({ queryKey: ['events', claim.id] })
      void client.invalidateQueries({ queryKey: ['analytics'] })
    },
  })
}

export function useCreateClaim() {
  return useClaimMutation((body: ClaimCreate) => api.post<ClaimCustomerView>('/claims', body))
}

export function useUpdateClaim(id: number) {
  return useClaimMutation((body: ClaimUpdate) => api.patch<ClaimCustomerView>(`/claims/${id}`, body))
}

export function useSubmitClaim(id: number) {
  return useClaimMutation(
    () => api.post<ClaimCustomerView>(`/claims/${id}/submit`),
    "We've received your claim",
  )
}

export function useUploadDocument(claimId: number) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ docType, file }: { docType: DocType; file: File }) => {
      const form = new FormData()
      form.set('doc_type', docType)
      form.set('file', file)
      return api.upload<DocumentOut>(`/claims/${claimId}/documents`, form)
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ['claim', claimId] }),
  })
}

export function useDecision(id: number) {
  return useClaimMutation((body: DecisionRequest) =>
    api.post<ClaimAdjusterView>(`/adjuster/claims/${id}/decision`, body),
  )
}

export function useRequestInfo(id: number) {
  return useClaimMutation((body: RequestInfoRequest) =>
    api.post<ClaimAdjusterView>(`/adjuster/claims/${id}/request-info`, body),
  )
}

export function useSettle(id: number) {
  return useClaimMutation((version: number) =>
    api.post<ClaimAdjusterView>(`/adjuster/claims/${id}/settle`, { version }),
  )
}
