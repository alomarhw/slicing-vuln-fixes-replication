# Does Slicing Focus Vulnerability Analysis? A Negative Result on Real C/C++ Vulnerability Fixes

Replication package for the ICPC 2027 RENE paper of this title (Hakam Alomari and Rosie Xin, Miami University).
Every number in the paper comes from a JSON file in this repository written by a script in it. The table below
gives the script and the file, with the JSON key, for each table, figure and number in the text.

## Layout

- `rene/` the analyses added for the RENE paper: `reanalysis/` (RQ1a checks, RQ2 bounds, MVP check, duplicates),
  `line_length/` and `linevul/` (RQ1b), `llm/` (RQ1c, with the model answers), `slice_audit/` (Section VI),
  `figures/` (Figs. 1, 3, 4). Each script writes to `out/` next to it, or to a JSON next to it.
- Root `*.py` and `results/` the scripts and outputs of the earlier version, which the RENE scripts import and read.
- `tools/` the pinned srcSlice and srcML builds (public upstream commits plus a patch each, see `tools/README.md`).
- `data/` BigVul's test split from Hugging Face (`bstee615/bigvul`), verified by SHA-256 in `fetch_data.py`.

## Reproduce the RENE results

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
tools/build_tools.sh                 # pinned srcSlice; build srcML from the patched tree it prepares
.venv/bin/python3 fetch_data.py      # verifies the data and derives data/bigvul_full/test.jsonl
.venv/bin/python3 rene/run_rene.py   # every CPU step of rene/, in order (about 10 minutes)
git status                           # lists any output that differs from the shipped one
```

Three steps need more than a CPU, so `run_rene.py` skips them and uses their shipped outputs.
- `rene/llm/m1_post_cutoff.py` mines fixes committed since July 1, 2026 from local clones of 33 C projects
  (`CVE_REPOS`, `CVE_REPOS_NEW`); its output is `rene/llm/out/post_cutoff_pairs.json.gz`.
- `rene/llm/m3_requests.py` and `m4_batch.py` send the 3,224 requests to Claude Sonnet 5.5 and Claude Haiku 5.5
  through the Message Batches API (`pip install anthropic==0.105.2`, `ANTHROPIC_API_KEY`; about US$5). The answers
  are in `rene/llm/out/results_msgbatch_*.jsonl`.
- `rene/linevul/l2_score.py` scores the post-2020 fixes with the published LineVul checkpoint
  (`12heads_linevul_model.bin` from the LineVul README, SHA-256
  `1b18ff8e75af787520a00139bd86e70d02eb448c716290ee7b2cb20bda61a67b`, placed in `linevul_dl/ckpt/`;
  torch 2.2.2, transformers 5.12.1). Its output is `rene/linevul/out/linevul_scores.json`.

`rene/slice_audit/audit_tcpdump.py TCPDUMP_DIR` repeats the Section VI measurement on the tcpdump 4.99.7 release.

We checked on 2026-12-10 that `run_rene.py`, `rq1_slice_direction.py`, `augmented_study.py`, and the pinned
srcSlice build reproduce the shipped outputs (`tools/README.md` gives the details).

## Paper element -> script -> result file

### Fix sets (Table II, Section IV-A)

| Paper element | Script | Result file (key) |
|---|---|---|
| BigVul test split: 760 with deleted lines, 714 with a sink, 479 CVEs | `rene/reanalysis/a1_narrow_sinks.py` | `a1` (`n_deletion_pairs`, `results.all_sinks.matched_vs_vm_exact_size.n`, `.n_cves`) |
| Post-2020 fixes: 369 with deleted lines, 368 with a sink; ten projects; since 2020-01-01 | `rq1_recent_cves.py`; `rene/reanalysis/a5_recent_equal_size.py` | `results/rq1_recent_cves.json` (`n_deletion_pairs`, `repos`, `since`); `rene/reanalysis/out/a5_recent_equal_size.json` (`of`, `n_pairs`) |
| Post-cutoff fixes: 403, 315 CVEs, 16 projects; 33 projects searched; since 2026-07-01; 1,000-line cap, 5 per commit, Linux 1 per commit and 200 in all | `rene/llm/m1_post_cutoff.py`, `rene/llm/m2_build.py` | `rene/llm/out/post_cutoff_counts.json` (`since`, `by_repo` = 33 keys); `rene/llm/out/llm_build_summary.json` (`items`, `cves`, `by_repo` = 16 keys, `by_repo.linux`=200, `excluded_over_1000_lines`); caps = constants `PER_COMMIT, LINUX_MAX, MAX_LINES` in `m2_build.py` |
| Earlier sample: first 400 fixes of first 20,000 rows, 281 with a sink | `rene/reanalysis/a1_narrow_sinks.py` | `rene/reanalysis/out/a1_summary_main.json` (`n_qualifying_pairs`, `results.all_sinks.matched_vs_vm_exact_size.n`); `results/augmented_results.json` (`n_rows`) |
| Detection set: 2,500 functions, 1 in 5 vulnerable | `augmented_study.py` | `results/augmented_results.json` (`rq3_aug.n_total`, `rq3_aug.n_positive`) |
| 5,000 bootstrap resamples | constants `NBOOT`/`NB` in `a1_narrow_sinks.py`, `a6_table1_matched.py`, `ll_check.py`, `l3_compare.py`, `m5_score.py` | (no output key) |
| 70 library functions kept by normalization; 2,000 TF-IDF features; 30x5 CV | `rq3_normalized_tokens.py` (`LIBRARY`, len 70) | `results/rq3_normalized_tokens.json` (`protocol`) |

### RQ1a coverage

| Paper element | Script | Result file (key) |
|---|---|---|
| Table III, both columns (Cov., RSR, Delta, 95% CI, verdict); abstract/intro/RQ1 callout 82% / 57%; text "20 to 25 points", "about a quarter larger", "4 points larger, 5 points more", 89% / 91% | `rene/reanalysis/a6_table1_matched.py` | `rene/reanalysis/out/a6_table1_matched.json` (`full_split_matched.regions.<slice,random_lines,random_window,tail,window,vm,vm_all>.{cov,rsr,diff,ci95_cve,verdict}`; same under `post2020_matched`) |
| Fig. 1 (overview bars + slice lead with 95% CI) | `rene/figures/make_fig_overview.py` (reads a6 only) | `rene/reanalysis/out/a6_table1_matched.json` (as above) |
| Table IV, BigVul CVE clusters / commit clusters | `a1_narrow_sinks.py` | `a1` (`results.all_sinks.matched_vs_vm_exact_size.{mean_diff,ci95_cve,ci95_commit,verdict}`) |
| Table IV, project clusters | `a6_table1_matched.py` | `a6` (`full_split_matched.regions.vm.ci95_project`) |
| Table IV, earlier sample (281) | `a1_narrow_sinks.py` | `rene/reanalysis/out/a1_summary_main.json` (`results.all_sinks.matched_vs_vm_exact_size.{n,mean_diff,ci95_cve}`) |
| Table IV, post-2020 (368) | `a6_table1_matched.py` / `a5_recent_equal_size.py` | `a6` (`post2020_matched.regions.vm`) = `a5_recent_equal_size.json` (`slice_vs_vm`) |
| Table IV, finer statement units; Sec. VII "0.02 ahead" | `rene/reanalysis/a7_granularity.py` | `rene/reanalysis/out/a7_granularity.json` (`fine.{n,diff,ci95}`) |
| Table IV, Joern vs ours (158, 0.782 vs 0.774, p=0.71); Sec. VII "Joern keeps 89% / ours keeps 84%", "about half" parsed | `joern_validation/compare.py` | `results/joern_validation.json` (`summary.n_compared`, `summary.rq1_on_same_functions.{joern.coverage,ours.coverage,p_ours_vs_joern_cov}`, `summary.agreement.precision_mean`, `.recall_mean`, `summary.n_joern_methods`/`n_functions_exported` = 168/294) |
| Table IV, forward slice (srcSlice) vs ours (pinned rerun: 333, 0.652 vs 0.857, p<1e-12) | `rq1_slice_direction.py` | `results/rq1_slice_direction.json` (`full_population.forward.{n,mean_coverage}`, `full_population.backward.mean_coverage`, `full_population.forward_vs_backward_coverage_p` = 4.48e-13) |
| Table IV, memory / library-call / sparsest quartile (cut, full); text 62% / 18%, 43% / 35%, 60% / 50% | `a1_narrow_sinks.py` | `a1` (`results.memory.matched_vs_vm_exact_size`, `results.api.matched_vs_vm_exact_size`, `results.all_sinks.sparse_vs_vm_size_matched`, `results.all_sinks.sparse_vs_vm`, `results.{memory,api}.match_rate`, `...matched_vs_vm_exact_size.{slice_rsr,slice_cov}`) |
| Table IV last row and text: 88% / 11% / <1% of 760 | `rq1_dependence_depth.py` | `results/rq1_dependence_depth.json` (`full_population.strata.{0,1,2,>=3}.share_of_covered_lines`) |

### RQ1b reading order

| Paper element | Script | Result file (key) |
|---|---|---|
| Fig. 4 (a) and (b) curves | `rene/figures/make_fig_effort.py` | `rene/figures/fig_effort_rene_data.json` (`"(a) BigVul test split, 760 fixes"`, `"(b) Fixes since 2020, 369 fixes"`, per-order lists indexed by `ks`) |
| Text: Top-3 45% / 27% / 44%, Top-1 25% vs 16%, IFA 16.0 vs 21.1, CI -9.7 to -1.3, "5 fewer lines"; post-2020 longest-first 0.59 | `rene/line_length/ll_check.py` | `rene/line_length/ll_summary.json` (`full_split.orders.{sp_slice,top_down,longest_first}.{top1,top3,ifa}`, `full_split.diffs_longest_minus.sp_slice.ifa.{mean,ci95}`, `recent_2020.orders.longest_first.top10`) |
| LineVul: Top-1 17% vs 9%, Top-10 0.56 vs 0.54, IFA 75.1 vs 70.2, both inconclusive, 2 of 369 flagged, 69% truncated | `rene/linevul/l3_compare.py` (inputs from `l1_prepare.py`, `l2_score.py`) | `rene/linevul/out/linevul_summary.json` (`orders.{linevul,sp_whole}.{top1,top10,ifa}`, `primary.{top10,ifa}.verdict`, `linevul_predicted_vulnerable`, `share_truncated`) |
| LineVul inside window: 183 fixes, Top-10 0.83 vs 0.77 | `rene/linevul/l4_posthoc.py` | `rene/linevul/out/linevul_posthoc.json` (`n_inside_window`, `inside_window.{linevul,sp_whole}.top10`) |

### RQ1c LLMs

| Paper element | Script | Result file (key) |
|---|---|---|
| Table V (Top-5, Delta [95% CI], verdict, IFA, both models); text 61% / 54%, "neither by more than 0.01", IFA lower by 3 and 6, VM "within one line", no Top-1/Top-10 comparison favors a view | `rene/llm/m5_score.py` | `rene/llm/out/llm_scores.json` (`<sonnet,haiku>.means.<whole,slice,vm,window>.{top5,ifa}`, `<model>.comparisons.slice_vs_<whole,vm,window>.<top5,top1,top10,ifa>.{mean_diff,ci95,verdict}`) |
| 3,224 answers, no refusals | `rene/llm/m4_batch.py` (paid; not rerun) / `m5_score.py` | `rene/llm/out/batches.json` (`[*].n_requests` = 160 + 3064); `llm_scores.json` (`<model>.status.<view>.ok` = 403 each) |
| Model answers | `m4_batch.py` | `rene/llm/out/results_msgbatch_*.jsonl` |
| Text: slice and whole function within 0.02 on the 200 Linux fixes and on the other 203 | `rene/llm/m6_linux_split.py` | `rene/llm/out/llm_linux_split.json` (`<model>.<linux,other>.top5_slice_minus_whole`) |

### RQ2 detection

| Paper element | Script | Result file (key) |
|---|---|---|
| Table VI rows 1-2, 5-7 (F1, PR-AUC, Prec., Rec.), F1 SD ~0.03 | `augmented_study.py` | `results/augmented_results.json` (`rq3_aug.representations.<WHOLE_TEXT,SLICE_TEXT,AUG_WHOLE,AUG_SLICE,AUG_VARMENTION>.{f1,pr_auc,precision,recall,f1_std}`) |
| Table VI rows 3-4 (normalized) | `rq3_normalized_tokens.py` | `results/rq3_normalized_tokens.json` (`representations.<WHOLE_TEXT_NORM,SLICE_TEXT_NORM>.{f1,pr_auc}`) |
| Table VI CodeBERT row; text F1 0.504 | `rq3_codebert_repeated.py` | `results/rq3_codebert_repeated.json` (`f1,pr_auc,precision,recall`) |
| Table VII, both columns; text "0.05 to 0.07", "between -0.04 and +0.02", "at most about 0.03", "up to 0.045"; abstract/callout 0.03 | `rene/reanalysis/a2_rq3_equivalence.py` (reads `augmented_results.json`, `rq3_grouped_cv.json`, `rq3_normalized_tokens.json`) | `rene/reanalysis/out/a2_rq3_summary.json` (`"random folds"` / `"CVE-grouped folds"` -> `phi slice vs plain slice`, `phi whole vs whole text`, `phi slice vs normalized slice text`, `phi slice vs phi var-mention (scope)`, `phi whole vs phi slice (scope)`, `plain slice vs whole text` -> `{mean_diff,ci95}`); 0.067 / 0.053 from `rq3_normalized_tokens.json` (`tests.*_NORM_vs_*_TEXT.mean_diff`) |
| Text: abstracted reps differ by at most 0.014 | `augmented_study.py`, `rq3_normalized_tokens.py` | max-min of `AUG_*`, `*_NORM` f1 = 0.41936 - 0.40514 |
| Text: p_Holm = 0.011 | `augmented_study.py` | `augmented_results.json` (`rq3_aug.statistics.aug_slice_vs_slice_text.nb_p_holm` = 0.01134) |
| Project-grouped folds: same direction, wider bounds (about 0.07; slice benefit below about 0.04) | `rq3_grouped_cv.py project`, then `rene/reanalysis/a2_rq3_equivalence.py` | `results/rq3_grouped_cv_project.json`; `rene/reanalysis/out/a2_rq3_summary.json` (`"project-grouped folds"`) |
| 1,377 Joern-parsed functions, all p > 0.64 | `joern_validation_rq3/rq3_joern_scope.py` | `results/rq3_joern_scope.json` (`n_functions`, `tests.*.nb_p`) |

### Motivating example, implications, threats

| Paper element | Script | Result file (key) |
|---|---|---|
| Fig. 2 (a)-(c) and Sec. II-C: sinks 3,4,6,7 with reasons, line 5 by control, no data dependence, slice {3..7}, 5 of 9 lines, deleted {5,7}, added lines of (b), VM region = slice + header; Sec. IV phi of line 5 | `example_trace.py` | `results/example_trace.json` (`before.sinks`, `before.steps`, `before.slice`, `before.n`, `deleted_lines`, `added_lines`, `variable_mention_region`, `phi_line5`) |
| Fig. 3 (study design) | `rene/figures/fig_design.tex` (static TikZ, no data) | none |
| Sec. VI slice_audit on tcpdump 4.99.7: 1,244 functions, 68k lines, ~330 functions/s, 69% | `rene/slice_audit/audit_tcpdump.py` (runs `slice_audit.py` twice) | `rene/slice_audit/tcpdump_4.99.7_summary.json` (`runs[*].{functions,lines,functions_per_second,slice_share}`) |
| Sec. VII duplicates: 4 functions, 24 slices, one mixed-label group | `rene/reanalysis/a9_rq2_duplicates.py` | `rene/reanalysis/out/a9_rq2_duplicates.json` (`functions.items_in_duplicate_groups`, `slices.items_in_duplicate_groups`, `slices.conflicting_label_groups`) |
| Sec. VII MVP-style matching: MCC +0.06 [0.03, 0.09] | `rene/reanalysis/a8_rq2_mcc_ci.py` | `rene/reanalysis/out/a8_rq2_mcc_ci.json` (`arms.phi.best.{mean_mcc,pooled_ci95_shared_resample}`) |
| Sec. VII "half of the 403 fixes come from Linux" | `m2_build.py` | `llm_build_summary.json` (`by_repo.linux` = 200) |
| Sec. VII pinned srcSlice / srcML versions | `tools/build_tools.sh` | `tools/srcSlice-f25dc5f.patch`, `tools/srcML-d6ea83d53.patch` |

## Earlier version of the study

These are the scripts of the earlier version of the study, which the RENE analyses reuse. Its RQ3 (detection) is RQ2 of
the RENE paper, and its RQ2 (fix signatures) appears there only as the MVP-style check in Section VII.

### What the study asks

- **RQ1 (localization)**: how much of a real CVE fix does an intraprocedural backward slice
  from sinks cover, computed from `func_before` only? Compared with five region baselines,
  narrower sink sets, forward slicing (srcSlice), source-to-sink chops, and a Joern reference
  slicer; replicated on the full BigVul test split and on CVE fixes committed since 2020;
  plus inspection-effort metrics for reading orders.
- **RQ2 (fix signatures)**: do abstract srcML feature deltas discriminate fixes better than
  srcSlice's per-variable (forward-slice) profile? Replicated on the full test split.
- **RQ3 (detection)**: does abstract structural content improve lightweight detection, and
  does the slice's scope matter once content is held fixed? Repeated 30x5-fold CV with
  Nadeau-Bengio corrected tests and Holm correction; CVE-grouped sensitivity check; frozen
  CodeBERT under the same protocol.

No patches are generated anywhere.

### Environment

- Python 3.12 (tested on macOS 15, Intel Xeon W-2140B desktop; CodeBERT on the Metal (MPS) GPU backend or CPU).
- Two virtual environments, because `torch==2.2.2` needs `numpy<2` while the rest needs
  `numpy>=2`: `requirements.txt` (main) and `requirements-codebert.txt` (CodeBERT scripts).
- External tools on `PATH`: `srcml` 1.1.0 (https://www.srcml.org) and `srcslice`
  (https://github.com/srcML/srcSlice), used for the RQ2 coarse arm and the forward slices. Use the pinned builds in
  `tools/`; the shipped outputs were regenerated with them (`tools/README.md`).
  The tree-sitter C grammar is installed from `requirements.txt` (tree-sitter 0.25.2,
  tree-sitter-c 0.24.2).
- Optional: Joern 4.0.635 (slicer validation) and local clones of ten C projects (recent-CVE
  replication); see below.

### Reproduce

```bash
./reproduce.sh          # creates both venvs, then runs run_all.py
```

`run_all.py` runs every step in order and stops on the first failure; its docstring lists each
script, its output, and its venv. Its first step, `fetch_data.py`, verifies the two shipped data
files by SHA-256 and re-fetches only a missing or altered one:

| File | Content | Source |
|---|---|---|
| `data/bigvul/sample.jsonl` | first 20,000 rows of the BigVul test split (main study) | HuggingFace `bstee615/bigvul`, split `test` |
| `data/bigvul_full/test.parquet` | full 33,050-row test split (full-population checks) | HuggingFace parquet export of the same split |

Every CPU step reproduces the shipped `results/*.json` exactly from a fresh clone. Most steps take
seconds to a few minutes; `augmented_study.py` (RQ2/RQ3 core) takes longest among them. Fine-tuning
CodeBERT is by far the slowest step and needs a GPU (we used the Metal backend).

### Paper table -> script -> result file

| Paper element | Script | Result file |
|---|---|---|
| RQ1 coverage and strata (baseline table, left) | `consolidated_study.py`, `rq1_baselines.py` | `study_results.json`, `rq1_baselines.json` |
| RQ1 full population (baseline table, right) | `rq1_full_population.py` | `rq1_full_population.json` |
| RQ1 sink selectivity (region-map figure, a), timing | `rq1_selective_sinks.py` | `rq1_selective_sinks.json` |
| RQ1 slice direction (region-map figure, b) | `rq1_slice_direction.py` | `rq1_slice_direction.json` |
| RQ1 Joern validation | `joern_validation/` (see below) | `joern_validation.json` |
| RQ1 inspection effort (effort figure) | `rq1_inspection_effort.py` | `rq1_inspection_effort.json` |
| RQ1 recent CVE fixes (recent-fix table; effort figure, b) | `rq1_recent_cves.py REPO...` | `rq1_recent_cves.json`, `rq1_recent_cves_pairs.jsonl` |
| RQ1 sink fallback diagnostic | `analyze_sink_fallback.py` | `sink_fallback_analysis.json` |
| RQ2 delta rates, held-out matching, CWE breakdown | `augmented_study.py` | `augmented_results.json` (`rq2_aug`) |
| RQ2 full population | `rq2_full_population.py` | `rq2_full_population.json` |
| RQ3 detection and tests | `augmented_study.py` | `augmented_results.json` (`rq3_aug`) |
| RQ3 CVE- and project-grouped CV | `rq3_grouped_cv.py`, `rq3_grouped_cv.py project` | `rq3_grouped_cv.json`, `rq3_grouped_cv_project.json` |
| RQ3 SySeVR-style normalized tokens | `rq3_normalized_tokens.py` | `rq3_normalized_tokens.json` |
| RQ3 scope with Joern slices | `joern_validation_rq3/` (see below) | `rq3_joern_scope.json` |
| RQ1 sink density | `rq1_sink_density.py` | `rq1_sink_density.json` |
| RQ1 dependence depth of fix lines (depth table; recent fixes need the repositories) | `rq1_dependence_depth.py` | `rq1_dependence_depth.json` |
| RQ3 frozen CodeBERT, same protocol | `rq3_codebert_repeated.py embed` (codebert venv), then `probe` (main venv) | `rq3_codebert_repeated.json` |
| RQ3 context baselines | `baselines_sota.py`, `graph_model.py`, `finetune_codebert.py`, `fusion_study.py` (codebert venv) | `baselines_results.json`, `graph_results.json`, `finetuned_codebert_results.json`, `fusion_results.json` |
| Motivating-example figure (sinks, worklist order, slice, phi delta) | `example_trace.py` | `example_trace.json` |
| Pipeline figure | `make_fig1.py` (PDF/PNG need `cairosvg` and the cairo library) | `figures/method_diagram.pdf` |
| RQ1 region-map and effort figures | `make_rq1_figures.py` | `figures/fig_region_map.pdf`, `figures/fig_effort.pdf`, `results/figure_data.json` |

### Optional steps (external tools or data)

- **Joern validation**: `cd joern_validation; joern-parse src -o cpg.bin;
  joern --script backward_slice.sc --param cpgFile=cpg.bin --param outFile=joern_slices.jsonl;
  python compare.py`. `src/` holds the 294 RQ1 functions; `backward_slice.sc` seeds the same sink
  categories and follows Joern's reaching-definition and control-dependence edges.
  `joern_validation_rq3/` repeats this for the 2,500 RQ3 detection functions (`src/d*.c`), then
  `python joern_validation_rq3/rq3_joern_scope.py` compares phi over Joern's slice, our slice,
  and the variable-mention region.
- **Recent CVE fixes**: clone curl, FFmpeg, ImageMagick, libarchive, libtiff, libxml2,
  openjpeg, openssl, php-src, and tcpdump, then `python rq1_recent_cves.py <clone dirs>`.
  Fix commits are non-merge commits since 2020-01-01 citing a CVE id; test, fuzzing, vendored
  code, and release/library-update commits are skipped (see the script's docstring).

### Tool

`slice_audit.py PATH... [--features] [--show N] [--out report.jsonl]` emits, for every function
of a C code base, its sink lines, backward slice, sink-proximity reading order, and optionally the
abstract srcML features over the slice (about 330 functions/s without features on the machine above, `rene/slice_audit/audit_tcpdump.py`).

### Core modules

- `ast_slicer.py`: our tree-sitter backward slicer (Algorithm 1). It is **not** srcSlice, which
  computes forward slices per variable; srcSlice is used only for the RQ2 coarse profile and the
  forward-slice comparison.
- `augmented_study.py`: srcML feature extraction (`srcml_features`), representations, RQ2/RQ3.
- `proto_dualsig.py`: srcSlice wrapper and dual-signature matching.

### Support files and history

`rp_data_runtime.py` (dataset fetching), `rp_style.py` and `sitecustomize.py` (figure style),
and `rp_entry.py` (hard-exit wrapper for a PyArrow/OpenMP shutdown deadlock) support the
pipeline. `results/*.BROKEN_*`,
`*.INVALID_*`, and `*.bak_*` files are earlier runs kept for transparency and are not cited.

### Data

BigVul (https://huggingface.co/datasets/bstee615/bigvul): `data/bigvul/sample.jsonl` holds the
first 20,000 rows of the test split used by the main study.

### License

The code in this repository is released under the MIT License (`LICENSE`). The BigVul data files
in `data/` are redistributed from the HuggingFace dataset `bstee615/bigvul` and remain under their
original terms.
