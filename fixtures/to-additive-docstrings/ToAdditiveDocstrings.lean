import Mathlib.Algebra.Group.Defs

/-!
# Constants that `to_additive` defines

Each declaration below makes `to_additive` define a further constant. Every docstring must stay
with its own constant.
-/

namespace ToAdditiveDocstrings

variable {M : Type*}

/-- The square of an element, written multiplicatively. -/
@[to_additive twice /-- Twice an element, written additively. -/]
def square [Mul M] (a : M) : M := a * a

/-- The cube of an element, written multiplicatively. -/
@[to_additive /-- Three times an element, written additively. -/]
def mulCube [Mul M] (a : M) : M := a * a * a

/-- An element multiplied by itself on the left. -/
@[to_additive addLeftSelf]
def mulLeftSelf [Mul M] (a : M) : M := a * a

/-- An element times one. -/
@[to_additive]
def mulOne' [MulOneClass M] (a : M) : M := a * 1

/-- The square of an element unfolds to a product. -/
@[to_additive (attr := simp) /-- Twice an element unfolds to a sum. -/]
theorem square_def [Mul M] (a : M) : square a = a * a := rfl

end ToAdditiveDocstrings
