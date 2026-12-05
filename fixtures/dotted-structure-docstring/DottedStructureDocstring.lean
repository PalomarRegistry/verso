/-!
# Structures with dotted names

Lean elaborates `structure A.B` with a binder for `B` that spans the source `A.B`.
-/

/-- A point whose name has a namespace prefix. -/
structure DottedStructureDocstring.Geometry.Point where
  /-- The horizontal coordinate of the point. -/
  x : Nat
  /-- The vertical coordinate of the point. -/
  y : Nat

/-- A relation that holds between each element and itself. -/
class DottedStructureDocstring.Algebra.IsReflexive (α : Type) (r : α → α → Prop) : Prop where
  /-- Every element is related to itself. -/
  refl : ∀ a, r a a

namespace DottedStructureDocstring

/-- A pair inside a namespace, with a dotted name of its own. -/
structure Inner.Pair where
  /-- The first component of the pair. -/
  fst : Nat
  snd : Nat

/-- The sum of the coordinates of a point. -/
def Geometry.Point.sum (p : Geometry.Point) : Nat := p.x + p.y

theorem Geometry.Point.sum_comm (p : Geometry.Point) : p.sum = p.y + p.x := by
  sorry

end DottedStructureDocstring
