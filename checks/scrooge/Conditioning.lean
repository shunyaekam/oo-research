import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Data.Real.Basic
import Mathlib.Tactic.Linarith

namespace BoundaryIsolation

/-- If the mean leakage from one pure ray is at most 1/16, outcomes
    whose overlap with that ray is below 1/2 have total mass at most 1/8. -/
theorem bad_outcome_mass {ι : Type*} (outcomes : Finset ι) (p leak : ι → ℝ)
    (hp : ∀ i ∈ outcomes, 0 ≤ p i) (hl : ∀ i ∈ outcomes, 0 ≤ leak i)
    (budget : ∑ i ∈ outcomes, p i * leak i ≤ 1 / 16) :
    (∑ i ∈ outcomes, (if 1 / 2 < leak i then p i else 0)) ≤ 1 / 8 := by
  have h : (∑ i ∈ outcomes, (if 1 / 2 < leak i then p i else 0)) ≤
      ∑ i ∈ outcomes, (p i * leak i + p i * leak i) := by
    apply Finset.sum_le_sum
    intro i hi
    split_ifs with hbig
    · nlinarith [mul_nonneg (hp i hi) (le_of_lt (sub_pos.mpr hbig))]
    · nlinarith [mul_nonneg (hp i hi) (hl i hi)]
  rw [Finset.sum_add_distrib] at h
  linarith

/-- Once a patch size is chosen, a positive failure floor is incompatible
    with a size-uniform upper bound that can become arbitrarily small. -/
theorem no_uniform_tail (failure upper : ℕ → ℝ) (floor : ℝ)
    (positive : 0 < floor) (minSize : ℕ)
    (lower : ∀ L ≥ minSize, floor ≤ failure L)
    (vanishes : ∀ δ : ℝ, 0 < δ → ∃ L ≥ minSize, upper L < δ) :
    ¬ ∀ L ≥ minSize, failure L ≤ upper L := by
  intro claimed
  obtain ⟨L, hL, small⟩ := vanishes floor positive
  exact (not_lt_of_ge ((lower L hL).trans (claimed L hL))) small

#print axioms bad_outcome_mass
#print axioms no_uniform_tail
end BoundaryIsolation
