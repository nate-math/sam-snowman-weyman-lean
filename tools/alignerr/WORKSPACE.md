# Littlewood complexes in Lean

Use Python 3.11 or newer on x86-64 Linux. Run these commands from the
extracted folder. No package installation or network connection is needed.

```sh
python3 offline.py check
python3 offline.py lean Research.lean
```

Edit `lean/Research.lean` or add files below `lean/`. Pass their paths relative
to that directory, e.g. `python3 offline.py lean Research/Example.lean`.
The launcher checks local imports recursively and discards temporary outputs.
The check command verifies the bundled dependencies and papers, then compiles
the original project targets. It leaves edits to your sources intact.

## References

- [Homology of Littlewood complexes](references/1209.3509v2.pdf),
  Steven V Sam, Andrew Snowden and Jerzy Weyman,
  [arXiv:1209.3509v2](https://arxiv.org/abs/1209.3509v2).
  The orthogonal case is in Section 4, including Theorem 4.4.
- [Stability patterns in representation theory](references/1302.5859v2.pdf),
  Steven V Sam and Andrew Snowden,
  [arXiv:1302.5859v2](https://arxiv.org/abs/1302.5859v2).
  Background on stable representations and specialization.
- [Quotients of representation rings](references/1101.5887v1.pdf),
  Hans Wenzl. See §1.4 for the orthogonal modification rule and Theorem 1.9
  for the specialization used at the end of the orthogonal proof.
- [Littlewood complexes and analogues of determinantal varieties](references/1303.0546v3.pdf),
  Steven V Sam and Jerzy Weyman. Related applications of the complexes.

For the orthogonal case, Sam–Snowden–Weyman cite Roger Howe, *Perspectives
on invariant theory*, Proposition 3.6.3 for the zeroth homology, and
T. Józefiak, P. Pragacz and J. Weyman,
*Resolutions of determinantal varieties and tensor complexes*, §3 for
determinantal resolutions. Neither work is bundled.

## Offline limits

Use Lean 4.36.0 module syntax. Start files with `module` and mark declarations
`public` when other files need them. See `bundle.json` for the preloaded
imports and `vendor/modules` for their compiled dependencies, including the
Lean core modules these imports use. You can read
additional sources in `vendor/sources`, but only compiled imports are available.
Use specific imports. The entire `import Mathlib`, private dependency imports,
Lake, native linking and editor server support require a full installation.

The dependency licenses are included with their sources. The papers retain
their original authorship and terms.
