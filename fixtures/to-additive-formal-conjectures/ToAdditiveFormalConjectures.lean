module

public import Mathlib.Algebra.Group.Pointwise.Set.Basic
public import Mathlib.Data.Finset.Card

/-!
# A Challenge in the style of formal-conjectures

The attribute on `IsProductFree` defines `IsSumFree` with its own docstring.
-/

@[expose] public section

section AdditiveDefs

open scoped Pointwise

/-- A set S is product-free if S * S is disjoint from S. -/
@[to_additive IsSumFree /--
A set A is sum-free if A + A is disjoint from A.
-/]
def IsProductFree {M : Type*} [Mul M] (S : Set M) : Prop := Disjoint (S * S) S

end AdditiveDefs

section APDefs

variable {α : Type*} [AddCommMonoid α]

/-- A finite set is an arithmetic progression with first term a and difference d. -/
def Set.IsAPWith (s : Finset α) (a d : α) : Prop :=
  ∀ x ∈ s, ∃ n : ℕ, n < s.card ∧ x = a + n • d

/-- A finite set is an arithmetic progression. -/
def Set.IsAP (s : Finset α) : Prop :=
  ∃ a d : α, Set.IsAPWith s a d

end APDefs

namespace ToAdditiveFormalConjectures

/-- Every set of positive integers has a sum-free subset of at least a third of its size. -/
theorem sumFree_subset (A : Finset ℤ) (h_positive : ∀ a ∈ A, 0 < a) :
    ∃ B ⊆ A, IsSumFree (B : Set ℤ) ∧ A.card ≤ 3 * B.card := by
  sorry

end ToAdditiveFormalConjectures

end
