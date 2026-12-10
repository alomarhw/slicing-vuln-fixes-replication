# Pinned srcSlice and srcML

The results were computed with these two builds. Each is a public upstream commit plus one patch in this directory.

| Tool | Upstream base commit | Patch | Version string |
|---|---|---|---|
| srcSlice | `srcML/srcSlice` `ce86ef8be96f8be1cb32c031842bf5ba7e125105`, submodules `srcML/srcSAX` `daf85a8bfd84`, `srcML/srcSAXEventDispatch` `6b2eae32d252` | `srcSlice-f25dc5f.patch` | `srcSlice 1.1.0` |
| srcML (CLI and libsrcml) | `srcML/srcML` `b711de323d98b0cb8fbba0df3b2b55b99e07aed5` (branch `develop`) | `srcML-d6ea83d53.patch` | `srcml 1.1.0` |

The srcSlice patch fixes call-site, scoping and output bugs and records uses inside subscripts. The srcML patch fixes a
use-after-free on `__attribute__` inside parentheses. `build_tools.sh` checks out both bases, applies the patches,
and builds srcSlice. Build srcML from the patched tree with its own instructions (`BUILD.md` in that repository).

What depends on which tool:
- srcSlice: only the forward-slice check of RQ1 (`rq1_slice_direction.py`, Table IV) and the srcSlice arm of the
  earlier fix-signature analysis (`augmented_study.py`, `rq2_aug`, not reported in the RENE paper).
- srcML: the abstract features phi used by RQ2 (Table VI) and by the fix-matching analysis (`rene/reanalysis/a4_*`, `a8_*`).

Checks done with these builds (2026-12-10):
- srcSlice rebuilt from the base commit plus the patch gives a `results/rq1_slice_direction.json` byte-identical to the
  shipped one.
- `augmented_study.py` rerun: every RQ3 detection number is unchanged (one p-value differs in the 16th digit).
- `rene/reanalysis/a4_rq2_cve_split.py` and `a8_rq2_mcc_ci.py` reproduce their shipped outputs byte for byte.

The September results of the earlier version used an older srcSlice build that no longer exists. Against it, the
forward-slice row changes from 338 pairs, 0.586 vs. 0.862, to 333 pairs, 0.652 vs. 0.857 (our slice is still better,
p < 1e-12), and the srcSlice arm of `rq2_aug` uses 318 instead of 316 pairs. The shipped files are the pinned-build results.
