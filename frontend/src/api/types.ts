import type { components } from './schema'

type S = components['schemas']

export type User = S['UserOut']
export type Policy = S['PolicyOut']
export type ClaimStatus = S['ClaimStatus']
export type ClaimType = S['ClaimType']
export type Cause = S['Cause']
export type DocType = S['DocType']
export type PartCategory = S['PartCategory']
export type LineItemIn = S['LineItemIn']
export type Decision = S['DecisionOut']
export type Counterfactual = S['Counterfactual']
export type DocumentOut = S['DocumentOut']
export type ClaimCustomerView = S['ClaimCustomerView']
export type ClaimAdjusterView = S['ClaimAdjusterView']
export type ClaimListItem = S['ClaimListItem']
export type AdjusterClaimListItem = S['AdjusterClaimListItem']
export type ClaimEvent = S['EventOut']
export type ConsistencyCheck = S['ConsistencyCheck']
export type EstimateRequest = S['EstimateRequest']
export type EstimateResponse = S['EstimateResponse']
export type ClaimCreate = S['ClaimCreate']
export type ClaimUpdate = S['ClaimUpdate']
export type DecisionRequest = S['DecisionRequest']
export type RequestInfoRequest = S['RequestInfoRequest']
export type Explanation = S['ExplanationOut']
export type Summary = S['SummaryOut']
export type Analytics = S['AnalyticsSummary']
export type Token = S['TokenResponse']

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}
