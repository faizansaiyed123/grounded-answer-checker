export type ClaimStatus = 'supported' | 'contradicted' | 'unsupported'

export type Verdict =
  | 'grounded'
  | 'partially_grounded'
  | 'not_grounded'
  | 'unable_to_verify'

export interface Claim {
  id: string
  text: string
  status: ClaimStatus
  evidence?: string
}

export interface VerificationResult {
  id: string
  verdict: Verdict
  score: number
  claims: Claim[]
  createdAt: string
}
