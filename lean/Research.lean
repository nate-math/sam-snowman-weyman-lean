import Mathlib.Tactic.Ring

namespace Research

theorem square_succ (n : ℕ) : (n + 1)^2 = n^2 + 2 * n + 1 := by
  ring

end Research
