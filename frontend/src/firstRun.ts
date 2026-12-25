const MODEL_REVIEW_KEY = 'valmarana.initial-model-review.v1'
let reviewedInSession = false

export function hasReviewedModels(): boolean {
  if (reviewedInSession) return true
  try {
    return localStorage.getItem(MODEL_REVIEW_KEY) === 'complete'
  } catch {
    return false
  }
}

export function markModelsReviewed(): void {
  reviewedInSession = true
  try {
    localStorage.setItem(MODEL_REVIEW_KEY, 'complete')
  } catch {
    // A browser profile that blocks storage can still finish this session.
  }
}
