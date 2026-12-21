import Lean

open Lean

-- Lake's setup-file lists package artifacts but leaves out the toolchain.
-- Ask Lean for the transitive imports of the preloads and tracked sources.
def main (files : List String) : IO Unit := do
  initSearchPath (← findSysroot)
  let mut imports := #[]
  for file in files do
    let (deps, _, messages) ← Elab.parseImports (← IO.FS.readFile file) file
    if messages.hasErrors then
      throw <| IO.userError s!"Cannot read imports of {file}"
    for dep in deps do
      -- Local modules are supplied as source and their headers are read separately.
      unless ← (modToFilePath "." dep.module "lean").pathExists do
        imports := imports.push dep
  let env ← importModules imports {} (level := .exported)
  for name in env.allImportedModuleNames do
    IO.println name
