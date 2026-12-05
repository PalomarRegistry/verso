module

public import ModuleImportLevel.Basic

/-!
# Module import level

This Challenge is a module, and it imports another module of its own package.
-/

@[expose] public section

namespace ModuleImportLevel

/-- Twice a successor, from the imported definition. -/
def twiceSucc (n : Nat) : Nat := double (n + 1)

/-- Twice a successor is even. -/
theorem twiceSucc_even (n : Nat) : twiceSucc n % 2 = 0 := by
  sorry

end ModuleImportLevel

end
