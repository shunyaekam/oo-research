import Mathlib.Analysis.Normed.Operator.ContinuousLinearMap
import Mathlib.Analysis.Complex.Basic

/- A bounded spectral projection is zero if it annihilates a spanning family
whose linear span is dense. The projection property is not needed here. -/
namespace OOResearch.YangMills

theorem zero_iff_probe_zero {H I : Type*} [NormedAddCommGroup H] [NormedSpace ℂ H]
    (word : I → H) (P : H →L[ℂ] H)
    (dense : Dense (Submodule.span ℂ (Set.range word) : Set H)) :
    P = 0 ↔ ∀ i, P (word i) = 0 := by
  constructor
  · rintro rfl i
    rfl
  · intro onWord
    have span_ker : Submodule.span ℂ (Set.range word) ≤ LinearMap.ker P.toLinearMap := by
      apply Submodule.span_le.mpr
      rintro _ ⟨i, rfl⟩
      exact onWord i
    apply ContinuousLinearMap.ext
    intro x
    have closed : IsClosed {v : H | P v = 0} := isClosed_eq P.continuous continuous_const
    exact (closure_minimal (fun _ hv => span_ker hv) closed) (dense x)

#print axioms zero_iff_probe_zero
end OOResearch.YangMills
