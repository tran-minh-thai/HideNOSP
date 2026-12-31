# Locked before running SC3

Rule 2.4.7: the practical-effect threshold and the tests must be locked **before** SC3 runs.
This file is that lock.

**Status: LOCKED, 2026-09-12.** The commit that recorded this file is the evidence of the date. From
here on, changing any number below must be a separate commit stating the reason, and a change made
after seeing SC3 results must be declared in the paper.

The data behind the values are the SC1 and SC2 files of `results-invariant/`, run independently of SC3.

**Provenance.** The values below were drafted by the proposer and approved by the author. The
proposer **had seen** the direction of one exploratory SC3 run on substitute synthetic data
(`results-probe/`), so every threshold is anchored to the scale of the data (the size of `F_σ`, the
gaps in the distribution of ρ_rep), not to the distance observed between methods. The three numbers
that could be most affected if this introduced a bias are δ_L and the two equivalence margins of §3;
they are marked separately.

---

## 1. Scope

**The main scope of the paper is μ(P) = 1**, that is, sensitive patterns without repeated items. In
that scope, P1, P2, P6(b) and the exact solution all hold.

Patterns with repeated items (μ(P) ≥ 2) are reported in a separate section, using bound P3 and the
exact solver on small instances, and the hardness is stated as an open question.

The limitations section must state the following numbers, measured at ℓ_max = 4, medians:

| Dataset | ρ_rep μ(P) = 1 | ρ_rep μ(P) ≥ 2 | Difference |
|---|---|---|---|
| dna_mt745584 | 0.845 | 0.878 | 0.033 |
| msnbc | 0.218 | 0.364 | 0.146 |
| fifa | 0.008 | 0.952 | 0.944 |

Reading the table: on **all three** datasets the repeated-item class has the higher repetition rate.
What justifies keeping the scope at μ(P) = 1 is **not** that the class without repeated items repeats
more, but that on the strongest main-group dataset (dna) the two classes are **nearly equal**: 0.845
against 0.878, a difference of 0.033. So there, narrowing the scope to μ(P) = 1 loses almost nothing.
On MSNBC the cost is larger (difference 0.146), and on FIFA the whole repetition rate sits in the
repeated-item class (0.952 against 0.008) — but FIFA is the degenerate control, so this does not change
the conclusion.

> **Correction.** The first version of this file said "on the genome dataset MT745584 it is the other
> way round (0.806 against 0.773)", i.e. the class without repeated items repeats more. That number was
> measured at ℓ_max = 3 and as a **mean**; measured again at the locked ℓ_max = 4 and as a **median**, the
> direction reverses. The conclusion to keep μ(P) = 1 is unchanged, but the justification changes from
> "higher" to "nearly equal", and the limitations section must follow the table above, not the old sentence.

Node weights when μ(P) ≥ 2: every node of a position gets the weight of that position. This is an
**implementation choice**, not a consequence of any proposition, because P1 and P2 do not apply there.

---

## 2. Hypotheses

### H2

Over the instances (dataset, σ, sensitive set), the median of the difference
`Lost_rel(baseline) − Lost_rel(CUT-HIDE)` exceeds the practical threshold δ_L.

**Quantity.** `Lost_rel = Lost / |F_σ(D) \ 𝒮⁺|`; the denominator is the number of non-sensitive
frequent patterns before sanitisation, i.e. the SC3 column `frequent_before` minus the size of the
closure 𝒮⁺.

| Item | Locked value |
|---|---|
| **δ_L** | **0.02** (two percentage points) |
| Unit of replication | one instance = the triple (dataset, σ, sensitive set) |
| Test | Wilcoxon signed-rank, one-sided |
| Multiple-testing correction | Holm over the **4** tier (b) baselines |
| Effect size | rank-biserial = (W⁺ − W⁻)/(W⁺ + W⁻) |
| Significance level | α = 0.05 |

**Why a relative quantity.** The measured |F_σ| spans more than an order of magnitude, from 51 (dna
σ=2500) to 672 (msnbc σ=1000). A single absolute δ_L would be strict on small datasets and lax on
large ones, mixing two scales in one Wilcoxon test. The median absolute difference is reported
**alongside** in the same table.

**Why 0.02.** One percentage point on dna (|F| ≈ 51) is less than half a pattern, so any difference,
even of one pattern, would exceed the threshold and δ_L would have no effect. 0.02 corresponds to about
one pattern on dna and 6.5 patterns on msnbc σ=2000.

Σ|S| and |R|\* are **not** used as the denominator: Σ|S| is the denominator of DistR, |R|\* is the bound
on the number of masks.

### H3

The ratio `r = |R| / |R|*` of the tier (b) baselines is above 1 on the main group, and near 1 on the
degenerate group.

| Item | Locked value |
|---|---|
| "above 1" | r ≥ **1.10** |
| "near 1" | r ≤ **1.05** |
| region 1.05 < r < 1.10 | no conclusion |

**Anticipating a negative result.** In the exploratory run every method gave r = 1.000, i.e. no
baseline used extra masks. If that repeats on real data, H3 **cannot be rejected**, and it is a
negative result to be reported under rule 3.4.9, not an error.

### Baseline family for Holm

The family consists of **four** tier (b) baselines: HHA, DBSH, SBSH-r1, SBSH-rmax.

Tier (a) — occurrence-counting heuristics, HH, HR, RH, RR — is reported **descriptively**, not tested:
these exist to show that the problem does not solve itself (§11.3), not to test hypotheses.

If SBSH cannot be checked against Algorithms 2 and 3 of [R3], SBSH is dropped from the table, the family
has **two** members, and this line must be changed **before** running.

---

## 3. Data groups

The thresholds apply to a **configuration**, the triple (dataset, σ, [g⁻,g⁺]) — **not** to a dataset.
Reason: on msnbc σ=2000, changing the gap from [0,1] to [0,10] drops β from 0.432 to 0.043; β is a
property of the configuration, not of the dataset.

Summary statistic within a configuration: the **median** ρ_rep (and median β) over the sampled
sensitive patterns. Not the mean, because the distribution is skewed: msnbc [0,3] σ=2000 spans
0.106–0.575.

| Group | Condition |
|---|---|
| Main group | ρ_rep ≥ **0.20** |
| Intermediate group | **0.05 < ρ_rep < 0.20** |
| Degenerate control | ρ_rep ≤ **0.05** |
| Gap constraint effective | β ≥ **0.20** |
| Degenerate-constraint control | β ≤ **0.05** |

**The intermediate group is not used to test H2 or H3.** It only illustrates that ρ_rep and β are two
independent quantities: bible and leviathan have ρ_rep around 0.15 but β up to 0.50–0.61.

**Why 0.05 and 0.20.** The median ρ_rep of 25 configurations, measured at ℓ_max = 4 and sorted in
increasing order, shows two clear **sparse gaps**:

- from 0.010 (fifa) it jumps to 0.120 (bible) — a gap of width 0.110, with the threshold **0.05** inside;
- from 0.181 (msnbc σ=1000) it jumps to 0.265 (msnbc σ=2000) — a gap of width 0.084, with the threshold
  **0.20** inside.

The thresholds sit in sparse regions, so the grouping is insensitive to shifts of a few percent.

> **Note on the remeasurement.** These two thresholds were locked from measurements at ℓ_max = 3.
> After the protocol locked ℓ_max = 4, all of SC2 was rerun and both thresholds **still lie in the
> sparse gaps**, so they were not changed. This was a remeasurement to check, not a reselection after
> seeing results.

> **Superseded by section 10 (2026-09-25).** The summary statistic and the grouping table below are
> medians over the **sampled SC2 patterns**, including patterns with repeated items. From 2026-09-25
> the groups are computed over **patterns without repeated items** (section 10); the table below is kept
> as history and is no longer the locked table.

**Grouping derived from the measured data:**

Applied to **configurations** (25 configurations, ℓ_max = 4, medians):

| Group | Configurations | Members |
|---|---|---|
| Main | 12 | dna in all 6 configurations; msnbc at σ ∈ {2000, 5000} |
| Intermediate | 7 | **msnbc σ=1000** (all three gaps), bible, leviathan |
| Degenerate | 6 | sign, bms1, fifa |

**An important point that arises from applying the thresholds per configuration:** msnbc at σ = 1000
has a median ρ_rep of 0.172–0.181, i.e. **below** 0.20, so those three configurations belong to the
intermediate group, not to the main group. MSNBC is a main-group dataset only from σ = 2000 upward. If
the thresholds were applied per "dataset" instead of per "configuration", this detail would vanish —
which is exactly why the configuration is locked as the unit.

Moreover, every configuration with gap [0,10] has β ≤ 0.085 (dna σ=4000 has β = 0.044), i.e. it belongs
to the **degenerate-constraint control** even though ρ_rep is very high. These configurations show that
the gap constraint loses its effect when widened; they are not used as evidence for the contribution
about the constraint.

This grouping is locked here and is **not changed** after seeing SC3 results (rule 2.3.10). A dataset
added after the lock date must be grouped with exactly the two thresholds above, before SC3 runs on it.

---

## 4. "No difference" conclusions

To conclude that two methods do not differ, use the confidence interval of the difference together with
a pre-locked equivalence margin, not "p > 0.05".

| Quantity | Equivalence margin |
|---|---|
| Lost_rel | ± **0.02** (exactly δ_L) |
| SupDist | ± **0.01** |

The equivalence margin is set equal to the effect threshold so as not to create a wide region where a
result is neither different nor equivalent.

**The least grounded number in this file is ±0.01 for SupDist.** It is a convention, not yet anchored to
a measured spread. The valid way to replace it with a grounded number is to run **one** single method
on many sensitive sets and measure the spread of SupDist across sets — this does not reveal the direction
of any comparison between methods. A replacement must be a separate commit, before SC3.

---

## 5. Computation conventions

### Wilcoxon

| Item | Locked convention |
|---|---|
| Difference exactly 0 | **Pratt**: kept when ranking, not dropped |
| Tied ranks | average rank |
| Effect size | rank-biserial |

Lost is a small integer, so there will be many pairs with zero difference. The original Wilcoxon
discards them, losing the information "the two methods are equal" and inflating the effect size.

### Pairing for H2

Each method runs **until HF = 0**, with |R| of its own choosing. Two reporting modes are kept apart:

1. Instances where every method uses the **same** |R|: these go into the Wilcoxon test for H2.
2. Instances where a baseline uses **more**: reported separately as pairs (|R|, Lost), **not** tested.
   The conclusion there is stronger and needs no statistics.

Comparing Lost at two different |R| compares two different things; forcing a baseline to stop at |R|\*
leaves it not yet done hiding, so its Lost cannot be compared either.

### Excluding instances

| Situation | Handling |
|---|---|
| A method leaves HF > 0 | drop the pair from Wilcoxon, count and report separately |
| Time limit exceeded | drop the pair, record code OT, report the count |
| Out of memory | drop the pair, record code OOM, report the count |
| Share of excluded instances > **10%** | **no conclusion** on H2, and say why |

Assigning a penalty value to a case with HF > 0 would be fabricating data, so it is not done.

### Randomised methods

HH, HR, RH, RR and the genetic algorithm: run **10 times** with seeds **2026 to 2035**, and take the
**median** Lost and |R| as the value of that method on that instance.

This is a machine-invariant quantity, so the repetition table of §11.6 does not apply — that table is for
timing. The observed variation of RR is large (|R| = 31 and 151 on two sensitive sets of the same
configuration), so one run is not enough.

---

## 6. What does NOT need testing

- **HF.** Zero by design with CUT-HIDE (step 8 re-checks after every run). Stated once, not put in the
  comparison table (rule 2.4.2).
- **Ghost of masking.** Zero by P5(a). This is a consequence of a theorem, not measured as a finding
  (rule 1.2.2). Only the deletion branch of SC5 reports Ghost.
- **\|R\| of the exact methods.** Equal to \|R\|\* by P1. A difference here is an implementation error,
  not a result.

---

## 7. Fixed run order

1. SC1 must be green (0 mismatches) before any other scenario. **Done**, 1,500 instances, 0 mismatches.
2. SC2 runs before SC3 and decides the grouping. **Done**, 16 configurations; grouping in §3.
3. SC3, SC4, SC5, SC7, SC8: machine-invariant numbers.
4. SC6 runs last, on the declared measuring machine, with `--machine=<machine name>`.

Before the first SC3 run whose numbers go into the paper, three technical tasks recorded in
`config/protocol.yaml` must be done: attach `HIDENOSP_REVISION` to the run identifier, raise ℓ_max to 4,
and check that B_ε is non-empty in every configuration.

---

## 8. Handling a negative result

If the vital-node weights do not improve Lost (the risk anticipated in §12), report the negative result
meeting the three conditions of rule 3.4.9. The theoretical contribution (the problem, the index, P1–P7)
does not depend on the direction of this result.

Likewise for H3: see the anticipation in §2.

---

## 9. Addendum of 2026-09-25 — how sensitive sets are sampled (before any SC3 run for the paper)

**Reason for the addendum.** `protocol.yaml` row 1 locks five percentiles of sup_NO, 4 sets per
percentile, but the code before this date did **not** do that: it shuffled the candidate pool for each
set independently, so sets could repeat. Measured on real data
(`results-probe/sbsh_feasibility_and_sampling_20260925.md`): on the genome dataset, 20 sets per cell gave
only 1 to 14 distinct sets depending on the configuration, because the candidate pool had only 4 to 23
patterns. Counting repeated sets as separate units would inflate the sample size of the Wilcoxon test.

**Timing.** No SC3 run for the paper has taken place. The SC3 runs so far were all exploratory: on
synthetic data before the lock date, and three feasibility probes on 2026-09-25 (DBSH and SBSH on the
genome dataset and MSNBC), of which only the HF column was read.

**Locked rule**, now implemented in `hidenosp.exp.SensitiveSampling` (test: `SensitiveSamplingTest`):

1. The candidate pool is the patterns of F_σ of length 2 to 4 without repeated items (scope μ(P) = 1 of §1).
2. The pool is sorted by increasing sup_NO (ties by pattern order) and cut into five equal strata by
   rank, centred at p10, p30, p50, p70, p90.
3. Each stratum gives at most **4 distinct sets** of size |𝒮|, drawn from that stratum alone with seed
   2026 (one generator per stratum, derived from the seed). A stratum with fewer patterns than |𝒮| gives
   no set; a stratum with fewer than 4 combinations gives all of them.
4. **A set is never repeated to reach 20.** A cell (configuration, |𝒮|) that yields fewer than 20 sets
   still runs with the sets it has; that number is written at the top of the result file and must appear
   in the paper's table. A cell that yields no set does not exist and does not run; the paper states why
   (the size of the candidate pool).
5. The unit of replication of H2 is still (dataset, σ, gap, sensitive set), and now every unit is
   distinct. A set that could not be drawn is not an "excluded instance" of §5 and does not count toward
   the 10% threshold.

The command-line option changes accordingly: `--sensitiveSets` is removed, replaced by
`--setsPerStratum` (default 4).

**Unchanged:** δ_L, the four-member Holm family, the grouping thresholds, the equivalence margins.

---

## 10. Addendum of 2026-09-25 — data groups computed on patterns without repeated items (before any SC3 run for the paper)

**Decision of the author**, after measuring three new process event logs: the median ρ_rep and β of a
configuration are taken over **patterns without repeated items**, not over every pattern SC2 draws.

**Reason.** SC3 hides only patterns without repeated items (sections 1 and 9), so the groups must
describe exactly that kind of pattern. The median over all patterns mixes in patterns with repeated
items, and on some datasets the two kinds differ sharply: BPI 2013 at [0,1] σ=1000 has a median of 0.254
over all patterns but 0.021 over patterns without repeated items
(`results-probe/SC2_20260925-122652-529`). The old rule put that configuration into the main group
because of patterns that SC3 never hides. The new rule is less favourable to the paper, so it is not a
choice made after looking in order to gain.

**Locked rule**, implemented in `tools/thong_ke.py` and SC2 (`--profile=pool`):

1. For each configuration (dataset, σ, [g⁻,g⁺]), the median ρ_rep and median β are taken over the
   **whole** candidate pool of section 9 — every pattern of F_σ of length 2 to 4 without repeated items —
   not over a subsample. SC2 run with `--profile=pool` writes exactly that pool; an SC2 file of a
   subsample is not used for grouping.
2. The thresholds stay as in section 3: main group ρ_rep ≥ 0.20; degenerate ≤ 0.05; β ≥ 0.20 effective,
   ≤ 0.05 degenerate.
3. The group table of each configuration is generated **once** from the official SC2 runs on the
   measuring machine (`python tools/thong_ke.py --sc2 results-invariant --write-groups`) into
   `config/nhom_cau_hinh.tsv`, and committing that file is the lock. The analysis compares each
   configuration with the table; a mismatch stops it. The table replaces the numbers 12/7/6 of section 3.
4. **H2 is tested on the main group.** Section 3 already says "the intermediate group is not used to test
   H2 or H3", and the design (§8.4) keeps the degenerate group outside the group that demonstrates the
   contribution; the analysis code before this date pooled every configuration into H2, contrary to both.
   Now only main-group rows enter Wilcoxon; the other groups are reported descriptively. This carries out
   what was already locked; it is not a new decision.

**Timing.** No SC3 run for the paper has taken place; no official SC2 file in whole-pool mode exists yet.

**Unchanged:** δ_L, the four-member Holm family, the thresholds, the equivalence margins, the sampling of
section 9.

---

## 11. Addendum of 2026-09-26 — the scope of patterns with repeated items (before any SC3 run for the paper in this scope)

**Decision of the author** (2026-09-26): approve as a whole the proposal drafted on 2026-09-25 — open the
scope to patterns with repeated items; the method of the H2-R test is `cut-hide`; the protein file SDB4
enters the test, SDB1 is only reported; and the Pareto front of CUT-HIDE is reported as a descriptive
analysis (point 6 below).

**Provenance.** Before this section was written, its proposer **had seen** the exploratory runs on the
development machine: `results-probe/repeated_item_exactness_probe_20260925.txt` (the exact solution
against the cut solution on patterns with repeated items) and
`results-probe/repeated_item_scope_probe_20260925.md` (data groups over the pool of patterns with
repeated items; SC3 with repeated items on five configurations, seven methods). Direction seen: every
CUT-HIDE variant loses fewer patterns than the three baselines; `cut-hide` loses more patterns than the
λ-sweep variant in four of five configurations. This section therefore sets **no** directional hypothesis
between the variants of CUT-HIDE, and the method of H2-R is chosen by the objective of the problem
(\|R\| first), not by the numbers seen. **No** Pareto-front number existed when this section was written.

1. **Scope.** Sensitive patterns with repeated items (μ(P) ≥ 2), of length 2 to 4, in F_σ, with g⁻ = 0
   (every configuration of the protocol). There, Theorem P8 of the design gives the exact minimum number
   of masks, so \|R\|* and the ratio \|R\|/\|R\|* mean the same as in the main scope. The main scope
   (μ(P) = 1, section 1) is unchanged.
2. **Data groups.** As in section 10, over the pool of patterns with repeated items (SC2
   `--profile=repeated`), with the same thresholds as section 3. A separate group table
   `config/nhom_cau_hinh_lap_muc.tsv`, generated once from the official SC2 run on the measuring machine;
   committing it is the lock.
3. **Sampling sensitive sets.** As in section 9, over the pool of patterns with repeated items (SC3
   `--patternKind=repeated`).
4. **H2-R.** As H2 (section 2): on the main group **of the repeated-item scope**, the median difference
   Lost_rel(baseline) − Lost_rel(`cut-hide`) > δ_L — *changed in section 12 (2026-09-26): the method
   under test is `cut-hide-rw-ls`*; the same four-member Holm family (HHA, DBSH, SBSH-r1, SBSH-rmax), the
   same α = 0.05, δ_L = 0.02, one-sided Wilcoxon, rank-biserial. Tested **separately**, rows not pooled
   with H2. The rows of the two scopes are separated by **the items of the sensitive patterns themselves**
   in each SC3 row, not by file name or option.
5. **Protein files.** SDB4 (`protein_sdb4`) enters H2 and H2-R; SDB1 (`protein_sdb1`) is only reported
   descriptively, in no Wilcoxon test, because the two files share 64–75% of their sequences.
6. **Pareto front (descriptive, not tested).** For each one-pattern sensitive set, in both scopes, compute
   **exactly** the vertices of the convex Pareto front between \|R\| and the surrogate weight w(R) of
   CUT-HIDE (Proposition P10 of the design, the same weights as `cut-hide`), and for each vertex: \|R\|, w,
   Lost_rel, SupDist. Report: the number of vertices; the range of \|R\|/\|R\|* and of Lost_rel on the
   front; for each baseline of the Holm family, the share of sets where some vertex dominates it (no worse
   in both \|R\| and Lost_rel, strictly better in at least one). No vertex replaces `cut-hide` in H2 or H2-R.
7. **Extension of section 6.** \|R\| = \|R\|* of `cut-hide` in the repeated-item scope is a consequence of
   Theorem P8: reported as an implementation check, not tested. The ratio
   \|R\|(`cut-hide-sweep`)/\|R\|* — the cost of not having P8 — is reported descriptively per configuration.

**Unchanged:** all of sections 1–10.

---

## 12. Addendum of 2026-09-26 — the method under test of H2 and H2-R (before any SC3 run for the paper)

**Decision of the author** (2026-09-26): option (A) — the method under test of H2 (section 2) and H2-R
(section 11, point 4) changes from `cut-hide` to `cut-hide-rw-ls`, which adds adaptive surrogate weights
and a local search under the rescue condition (Lemma L9 of design v0.9).

**Reason.** Design v0.9 proves (Proposition P11, a reduction from MAX-CUT) that choosing a minimum mask set
that loses the fewest patterns is NP-hard even for one sensitive pattern of two distinct items, so no fixed
weight that adds up over positions can track the number of lost patterns exactly; the cause is the pairwise
interaction of masks. `cut-hide` uses exactly such a fixed weight. `cut-hide-rw-ls` uses the actual drops of
the previous solution to recompute the weights, then changes the mask set one or two sequences at a time,
with the number of lost patterns computed exactly.

**Definition of `cut-hide-rw-ls`** (code: `hidenosp.hide.AdaptiveCutHide` with `withLocalSearch`,
`hidenosp.hide.MaskLocalSearch`; SC3 key `cut-hide-rw-ls`):
1. *One sensitive pattern* (\|𝒮\| = 1; HIDE-DB; g⁻ = 0 in every configuration):
   - round 0 is exactly `cut-hide` (the weights of §9.2 step 4 on B_ε with ε = 0.5; the exact solution of P8);
   - rounds 1 to 5: w(i) = Σ c_Q over the Q ∈ F_σ \ 𝒮⁺ for which i is vital, with c_Q = 1/m_Q + s(1 − s)/τ_Q,
     s = 1/(1 + exp(−(d_Q − m_Q + ½)/τ_Q)), τ_Q = max(1, m_Q/4), m_Q = sup_NO(Q, D) − σ + 1, d_Q the exact
     drop of Q under the solution of the previous round; solve P8 again with the earlier number of masks.
     Keep the solution with the smallest Lost over the six rounds (ties: the earliest round);
   - local search from that solution (Algorithm LS of the design): one-sequence moves and allocation moves,
     at most 50 passes, the 30 cheapest receiving sequences; drop every move that Lemma L9 proves cannot
     lower Lost.
2. *Several sensitive patterns* (\|𝒮\| ∈ {5, 10, 20}): the greedy of §9.2 step 7, **unchanged** — identical
   to `cut-hide`, because the adaptive weights and the local search rest on the exact one-pattern solution
   of P8. The `method` column of the SC3 row states the branch that ran.

**Parameters locked, not tuned after seeing numbers:** six rounds (round 0 included); the formulas of c_Q and
τ_Q as above; 50 passes; 30 receiving sequences; ε = 0.5 as in `config/protocol.yaml`. The code keeps them in
`AdaptiveCutHide.DEFAULT_ITERATIONS`, `MaskLocalSearch.DEFAULT_PASSES`, `MaskLocalSearch.DEFAULT_RECEIVERS`.

**Proven properties, reported as implementation checks (section 6), not tested:** on every one-pattern
instance, \|R\|(`cut-hide-rw-ls`) = \|R\|* and Lost(`cut-hide-rw-ls`) ≤ Lost(`cut-hide`): round 0 is
`cut-hide`, and every later step is accepted only when Lost drops. Hence on **every** instance the difference
Lost_rel(baseline) − Lost_rel(method under test) is no smaller than the difference computed with `cut-hide`.
The change of method is a weak dominance by construction, not a choice between two peer methods based on
numbers.

**Provenance.** Before this section was written, its proposer **had seen** the exploratory runs on the
development machine on exactly the eight configurations × 20 sets of the Pareto-front probe (genome [0,3]
σ=2500 and protein SDB4 [0,3] σ=500 in both scopes, MSNBC [0,1] σ=2000 in both scopes, Sepsis [0,1] σ=300 and
BPI 2013 [0,1] σ=500 in the repeated-item scope), and 480 small instances cut from those datasets:
`results-probe/surrogate_candidates_probe_20260926.txt`, `lost_small_exact_probe_20260926.txt`,
`lost_local_search_probe_20260926.txt`, `pareto_exceptions_rw_probe_20260926.txt`. Direction seen: the new
method loses fewer patterns than `cut-hide` on part of the sets and more on none (as the construction
guarantees). The six rounds, the formula of τ_Q and the 30 receiving sequences were set when each probe was
written, before running it. **Two things were decided after seeing probe numbers**, declared here: (a) adding
allocation moves to the local search, after seeing the version with one-sequence moves only on small
instances; (b) the number of passes, 50 (the small-instance probe used 40, the full-data probe 50). The L9
filter does not change which move is chosen (proved in Lemma L9, checked in `MaskLocalSearchTest`).

**Additional reporting (descriptive, not tested):** `cut-hide` and `cut-hide-rw` run in the same SC3 run as
two ablation variants; a descriptive table of Lost_rel of the three variants and of the number of sets where
each step (adaptive weights, local search) lowers Lost. SC6 times both `cut-hide` and `cut-hide-rw-ls` on the
measuring machine.

**Timing.** No official SC3 run has taken place. Every number seen is exploratory, on the development machine.

**Unchanged:** δ_L, α, one-sided Wilcoxon with Pratt, the four-member Holm family, the sampling (section 9),
the data groups (sections 10 and 11), the equivalence margins, section 11 point 5; section 11 point 6 (the
Pareto front) is still computed with the weights of `cut-hide` and is still a descriptive analysis.

---

## 13. Editorial note of 2026-09-26 — file renames, no rule changed

The source code moved entirely to English, so three names mentioned in sections 10 and 11 change as follows:

| Name in sections 10 and 11 | Name from 2026-09-26 |
|---|---|
| `tools/thong_ke.py` | `tools/preregistered_analysis.py` |
| `config/nhom_cau_hinh.tsv` | `config/configuration_groups.tsv` |
| `config/nhom_cau_hinh_lap_muc.tsv` | `config/configuration_groups_repeated.tsv` |

The command that generates the group table in section 10 point 3 is now
`python tools/preregistered_analysis.py --sc2 results-invariant --write-groups`. The group labels written in
the two tables are also in English: for ρ_rep, `main`, `intermediate`, `degenerate`; for β, `effective`,
`between`, `degenerate`. When this note was written no group table had been generated, so no locked table
had to be rewritten.

**Unchanged:** all of sections 1–12; every threshold, test, pairing and sampling rule.

---

## 14. Addendum of 2026-10-02 — scope, methods, time limit and order of the official SC3 batch (before any SC3 run for the paper)

**Decision of the author** (2026-10-02), chosen among the options the proposer put forward:

1. **Scope of the run: the main group only.** The official SC3 runs on every row `group = main` of the two
   locked tables, `config/configuration_groups.tsv` (main scope, `--patternKind=distinct`) and
   `config/configuration_groups_repeated.tsv` (repeated-item scope, `--patternKind=repeated`).
   Configurations of the intermediate and degenerate groups do **not** run SC3 in this batch. H2 and H2-R are
   tested only on the main group anyway (section 10 point 4, section 11 point 4), so this changes no test; it
   drops the descriptive reporting of the other groups mentioned in section 10 point 4. If those groups run
   later, they remain descriptive only. `protein_sdb1` belongs to the main group, runs, and is still only
   reported (section 11 point 5).

   > **Correction of 2026-10-04, after the method batch with \|𝒮\| = 1 had run.** The sentence "this changes
   > no test" above is **wrong**: H3 (section 2) needs the degenerate group as well ("near 1 on the degenerate
   > group"). Running only the main group, the second half of H3 **cannot be tested**; the analysis now says
   > so. H2 and H2-R are indeed unchanged. Running the degenerate group, or declaring that H3 tests only its
   > first half, is a decision left open to the author.
2. **Methods: the set of H2.** Seven keys: `cut-hide-rw-ls` (the method under test, section 12); `cut-hide-rw`
   and `cut-hide` (the two ablation variants, section 12); `hha`, `dbsh`, `sbsh-r1`, `sbsh-rmax` (the Holm
   family, section 2). No method is randomised, so the ten-seed convention of section 5 does not apply to
   this batch.
3. **Time limit: 1,800 seconds** of wall-clock time for **one method on one sensitive set**
   (`--timeLimit=1800`), counted from calling the method until it returns its solution; evaluating the
   solution and the Pareto front (section 11 point 6) are not counted. Over the limit: the row carries
   `status = OT` and every result column is left empty; out of memory: `status = OOM`. A method that
   finishes leaves `status` empty. Handling follows the table "Excluding instances" of section 5, unchanged:
   drop the pair, count, report; above 10%, no conclusion. The memory cap of every SC3 command is `-Xmx8g`.
   Implementation: cooperative checks (`hidenosp.util.Deadline`) when building a Nettree, when masking a
   position, in each maximum-flow phase, at each position of the exact dynamic program and in each pass of the
   local search; test `Sc3TimeLimitTest`.
4. **Order: \|𝒮\| = 1 first**, in both scopes, together with the Pareto front (section 11 point 6); then
   \|𝒮\| = 5, 10, 20. The timing of the \|𝒮\| = 1 batch is used to schedule the later batches. No parameter
   locked in this section or in section 12 is changed after seeing the results of the \|𝒮\| = 1 batch.

   > **Correction of the same day (2026-10-02), before any official SC3 run — decision of the author.** The
   > Pareto front **is split into a batch of its own**, not run together with the methods. Measured reason: a
   > trial run of all 54 main-group cells of \|𝒮\| = 1 on the development machine (one set per stratum;
   > `results-probe/sc3_dry_run_all_cells_probe_20261002.txt`) showed that building the Pareto front takes
   > 88–95% of the time of a cell — MSNBC [0,3] σ=5000 main scope: 2,005 seconds for five sets, of which the
   > seven methods took only 110 seconds; one front has up to 1,145 vertices — and that part is not under the
   > time limit of point 3. The method batch runs `--pareto=false`; the Pareto-front batch runs
   > `--methods=none --pareto=true` on the same cells with the same sampling (section 9), hence the same
   > sensitive sets. The content of section 11 point 6 is unchanged; only when it runs changes. Generators:
   > `tools/sc3_commands.py` (method batch) and `tools/sc3_commands.py --pareto` (Pareto-front batch). Order:
   > the method batch with \|𝒮\| = 1 first, then the Pareto-front batch or \|𝒮\| = 5, 10, 20 depending on
   > machine time.

The command of each cell is generated by `tools/sc3_commands.py` from the two group tables, not copied by hand;
that tool skips cells that already have a result file and lists SC3 files that match no cell.

**Consequence for machine invariance.** Rows without `OT` or `OOM` are still machine-invariant quantities.
**The set of `OT` rows depends on the machine**, and the set of `OOM` rows depends on the memory cap. Therefore
the official SC3 run is made on the measuring machine declared in row 5 of `config/protocol.yaml`, with
`--machine` of that machine, and the counts of `OT`/`OOM` cases are reported with the machine name and the
memory cap.

**Provenance.** When this section was written, the proposer had seen, besides the probes listed in section 12,
two probes on the development machine: `results-probe/sc3_time_limit_stop_probe_20261002.txt` (a limit of 2
seconds on MSNBC [0,10]: every method stopped less than 0.05 seconds after the deadline) and
`results-probe/sc3_heavy_cells_timing_probe_20261002.txt` (seven main-group configurations chosen as heavy
cases: the three largest pools of patterns with repeated items, the two largest pools of patterns without
repeated items, genome [0,10] σ=2500 with repeated items and MSNBC [0,10] σ=5000 without repeated items; five
sets per configuration, a limit of 600 seconds: no row `OT`; the longest 42.7 seconds for one method on one
set, by `cut-hide-rw-ls` on MSNBC [0,10] σ=1000 in the repeated-item scope). Both probes printed the Lost of
the methods on the sets they ran; the direction seen matches section 12. The value of 1,800 seconds was set
**before** the second probe and not changed after it. No official SC3 run has taken place.

**Unchanged:** all of sections 1–13.

---

## 15. Addendum of 2026-10-07 — fix of an implementation error of step 7 with patterns with repeated items (before any official SC3 result with \|𝒮\| > 1)

**Incident.** The method batch with \|𝒮\| = 5 on the measuring machine (code `8f8c601`, the same code as
`5627876`) stopped on 10 cells with the message "no position lowers a sensitive support any further, yet the
database threshold is still exceeded". Rerun with exactly that code on the development machine with key
`cut-hide`: exactly 10 of 34 cells stopped, all 10 in the repeated-item scope.

**Cause.** The greedy of §9.2 step 7 (several patterns, HIDE-DB) recorded the drop of each mask as 1 for every
pattern for which that position is vital. That is right when μ(P) = 1. With patterns with repeated items, a
position carries several Nettree nodes, so masking it can lower sup_NO by more than 1. The need ledger was
therefore higher than the actual support: the algorithm kept masking patterns that were already hidden, and
stopped when nothing was left to lower. In the repeated-item cells where it did not stop, it **masked more
than needed without saying so**.

**Fix (commit `dcb0f17`, speed-up in `a8b1bad`).** The need ledger subtracts the **actual drop** of each mask,
read from the maximum flow of the index that step 7 already builds for that sequence; it no longer subtracts
the "vital" mark of the candidate. The position-selection rule of step 7 (the ratio of the total drop to
1 + w(i), ordered by the vital mark) is **unchanged**. With an exact ledger, step 7 always stops with HF = 0
after at most Σ need rounds: a pattern that still needs lowering has sup_NO > 0 in some sequence, and by L0
(Menger on the Nettree) every node of a minimum vertex cut there is vital, so that sequence always has a
candidate.

**Measured consequences** (every number is exploratory on the development machine, key `cut-hide`, the same
commands as the official batch):
- \|𝒮\| = 1: unchanged; the one-pattern branch (the exact solution of P8) does not use step 7. The official
  results of section 14 stand.
- \|𝒮\| = 5, main scope: 14 cells, 257 rows, **0** rows different from the old code.
- \|𝒮\| = 5, repeated-item scope: 34/34 cells run (old code 24/34); on the 10 cells the old code ran, 177 rows
  change |R| or Lost, the fix uses fewer masks in all 177, and Lost does not increase in 176.
- \|𝒮\| = 5, 10, 20: 34/34, 27/27, 21/21 cells run; the two ways of obtaining the actual drop (recomputing
  sup_NO, and reading it from the flow of the index) give the same 1,579/1,579 rows. Record:
  `results-probe/sc3_several_patterns_ledger_probe_20261007.txt`.
- Test `CutHideSeveralPatternsTest`: 2,289 random instances, 2,107 with patterns with repeated items, every
  pattern hidden by definition; the old code fails this test with exactly the message of the measuring machine.

**Consequence for the batch.** Every SC3 file with \|𝒮\| = 5 produced by code `8f8c601` is discarded (none had
been committed) and rerun with the fixed code. No official result with \|𝒮\| > 1 existed before this section.

**Provenance.** The proposer had seen the official \|𝒮\| = 1 results (section 14) and the reruns above (key
`cut-hide` only, no baseline), and no official result with \|𝒮\| > 1. The change fixes a ledger error; it does
not choose between options.

**Unchanged:** all of sections 1–14.

---

## 16. Addendum of 2026-10-12 — running the degenerate group for the second half of H3 (before any SC3 run on this group)

**Decision of the author** (2026-10-12): run SC3 \|𝒮\| = 1, method batch, on **every row `group = degenerate`**
of the two locked tables — 16 configurations in the main scope and 1 in the repeated-item scope. The same seven
methods, the same 1,800-second limit, the same `-Xmx8g`, the same sampling (section 9), the same measuring
machine. Command: `tools/sc3_commands.py --group=degenerate`.

**Test.** H3 (section 2) as locked: the second half, "r near 1 on the degenerate group" (r ≤ 1.05), for the four
tier (b) baselines, in the main scope. The repeated-item cell is only descriptive (section 11 point 7). Rows of
the degenerate group do **not** enter H2, H2-R, the table of pairs (|R|, Lost) or the equivalence test (section
10 point 4); the analysis filters by group in all four places (the filter in the equivalence part was added on
2026-10-12, before any degenerate row existed, with the test `test_equivalence_on_main_group_only`). The
intermediate group still does not run: no hypothesis uses it.

**Provenance.** The proposer had seen the first half of H3 on the main group (the four baselines "near 1" in the
main scope, the correction note of section 14) and the trial run on the development machine below; no official
number of the degenerate group had been seen. The run completes the test locked in section 2; it is not chosen
by numbers.

**Trial run** (exploratory on the development machine,
`results-probe/sc3_degenerate_dry_run_probe_20261012.txt`): 17/17 cells run, 0 errors, 0 rows OT; the longest
method took 49.9 seconds on one set; the total time of the cells was 8350 seconds.

**Unchanged:** all of sections 1–15.

---

## 17. Addendum of 2026-10-12 — secondary analysis: the refinement of solutions for several patterns (AFTER the official results with \|𝒮\| > 1 had been seen)

**Decision of the author** (2026-10-12): the refinement of Proposition P15 (design §8.1) is measured on the
measuring machine as a **secondary, descriptive analysis**. The method under test of H2 and H2-R is
**unchanged**: still `cut-hide-rw-ls` as in section 12, which for \|𝒮\| > 1 is the greedy of §9.2 step 7.

**Why the method under test does not change.** This section is written **after** the official H2 and H2-R
results with \|𝒮\| = 1, 5, 10, 20 had been seen (`results-invariant/sc3_all_sizes_analysis_20261012.txt`): the
main scope does not reject the null hypothesis against any baseline; the repeated-item scope rejects it against
`hha` (Holm p 0.0058), and does not reject it against `dbsh` (Holm p 0.083) or the two SBSH variants. The
refinement lowers \|R\|, so it changes the very set of instances that enter Wilcoxon (section 5: only pairs with
the same \|R\|), and changes Lost on many sets. Bringing it into H2 now would change the outcome after seeing
the numbers. The H2 and H2-R results already reported stand, and are the only test results.

**Definition of `cut-hide-refine`** (SC3 key; code `CutHideConfig.withRefineSeveral()`, commit `22db94c`): for
\|𝒮\| > 1, the step-7 greedy of `cut-hide`, then REFINE of P15: (i) replace the part of the solution on each
one-pattern component of the shared-item graph with the exact one-pattern solution (P1 when μ(P) = 1, P8 when
g⁻ = 0) when that solution uses strictly fewer masks; (ii) reverse-delete each mask whose removal leaves every
pattern hidden. For \|𝒮\| = 1 this key is `cut-hide`, so this batch does not run \|𝒮\| = 1.

**Proven properties, reported as implementation checks (section 6), not tested:** on every set,
\|R\|(`cut-hide-refine`) ≤ \|R\|(`cut-hide`) and the mask set is inclusion-minimal; when step (i) replaces
nothing, Lost does not increase. Step (i) **may** increase Lost; the number of such sets is reported.

**Run.** Every main-group cell with \|𝒮\| = 5, 10, 20 (34 + 27 + 21 cells), **one** method
`--methods=cut-hide-refine`, every other parameter as in section 14 (1,800 seconds, `-Xmx8g`, the sampling of
section 9, the measuring machine of `config/protocol.yaml`, the locked JDK). The baselines are not rerun: their
rows in the official batch are machine-invariant quantities (section 14) and are paired by sensitive set. The
commands are generated by `tools/sc3_commands.py --refine --size=5|10|20`; that tool treats a file as belonging
to this batch when `methods=cut-hide-refine`, and does not confuse it with the method batch (the tool's own
self-test, with fault injection).

**Analysis, descriptive only.** `tools/preregistered_analysis.py` **does not read** the files of this batch (it
lists their names and writes "SECONDARY (section 17)"; test `test_refinement_batch_is_not_read`; the H2/H2-R/H3
report on the official data is byte-identical before and after this rule was added). Reported: (a) \|R\|
against the conflict bound LB_U (Proposition P14(e), `tools/lower_bound_table.py`), the median and the number of
sets that reach the bound; (b) the number of sets where `hha` uses fewer masks; (c) the change of Lost against
`cut-hide-rw-ls`: the number of sets that increase, that decrease, the median; (d) the number of `OT`/`OOM`
cases. No sentence of the paper presents the numbers of this batch as a test of H2.

**Reported alongside, descriptive: the optimum on small instances.** `SC3OPT` (commit `66a6fee`) builds, for each
SC3 sensitive set, instances of 8 and 16 real sequences (or contiguous windows of real sequences), solves them to
optimality with `SequenceSplitExact`, and compares the bound, the optimum, the greedy and the refinement. Results
in `results-invariant/sc3_reduced_optimum_20261012.txt` (machine-invariant, run on the development machine). The
small instances have their own thresholds and contain only short sequences or contiguous windows, so they only
describe how the distance to the bound splits; they do not replace the numbers on the full data.

**Provenance.** When writing this section, the proposer had seen: the official H2, H2-R, H3 results at every
size; the lower-bound table (`results-invariant/sc3_lower_bounds_20261012.txt`); the exploratory
`cut-hide-refine` run on every cell with \|𝒮\| > 1 on the development machine
(`results-probe/sc3_refine_several_probe_20261012.txt`: 1,579/1,579 sets, median \|R\|/LB_U lower by
0.000–0.006 in the main scope and by 0.06–0.09 in the repeated-item scope; the number of sets where `hha` uses
fewer masks went from 57 to 3); and the `SC3OPT` results above. The definition of REFINE was written and tested
(`RefineSeveralTest`) before the exploratory run; none of its parameters was tuned after seeing numbers.

**Unchanged:** all of sections 1–16.

---

## 18. Addendum of 2026-11-01 — change of measuring machine, full rerun, and the memory cap of the Pareto-front batch

**Decision of the author** (2026-11-01):

1. **The measuring machine of the project changes to a Dell XPS with 64 GB (Windows 11).** Every number in the
   paper comes from this machine. The machine name, processor, memory and JDK are written by that machine itself
   into `results-invariant/campaign_<machine name>/ENV_LOCK.json` at the first step of the run, and at the top of
   every result file; row 5 of `config/protocol.yaml` is filled from that file. The JDK stays exactly that of the
   old machine: Eclipse Temurin 25.0.4.1+1.
2. **Full rerun on the new machine**, in this order: SC1; SC2 on the 81 configurations of the two group tables;
   the SC3 method batch of the main group with \|𝒮\| = 1, 5, 10, 20 (section 14); the degenerate group (section
   16); the refinement batch (section 17, secondary analysis); SC3LB; SC3OPT (instances of 8 and 16 sequences);
   the Pareto-front batch. The list of cells is generated by `tools/campaign.py` from the locked tables, with the
   generators of section 14.
3. **The Pareto-front batch runs with `-Xmx32g`.** Every other batch keeps `-Xmx8g` as in section 14 point 3. The
   Pareto-front batch is a descriptive analysis (section 11 point 6), run separately with `--methods=none`, so its
   cap changes no method row. Measured reason: an exploratory cell ran out of memory at 6 GB. No official
   Pareto-front number exists yet.

**Machine invariance is the reproduction check.** Section 14 stated that rows without `OT` or `OOM` are
machine-invariant quantities. Therefore every count column of such a row on the new machine must **equal** the
corresponding row of DESKTOP-L8A6EPO; a difference is an error and must be explained before the numbers of the new
machine are used. The set of `OT` rows may differ (it depends on the machine) and is reported with the machine
name. SC2 on the new machine reproduces the group tables: the tables regenerated from SC2 of the new machine must
equal the two locked tables; a difference is reported, and the locked tables are **not** changed.

**One machine per analysis.** `tools/preregistered_analysis.py` refuses when the SC3 files come from more than one
machine and no `--machine` is given (test `test_one_machine_per_analysis`, with fault injection), and reads only
the files of the named machine. The files of DESKTOP-L8A6EPO stay in the repository as a record and as the
reproduction check; they do not enter the paper's tables.

**Provenance.** When writing this section, the proposer had seen every official result of DESKTOP-L8A6EPO (H2,
H2-R, the first half of H3, the table of pairs), the lower-bound table, the SC3OPT results and the exploratory
`cut-hide-refine` run; no official number of the degenerate group or of the Pareto front had been seen. Changing
the machine and rerunning is a decision about the environment, not a choice by numbers: every parameter of
sections 1–17 is unchanged.

**Unchanged:** all of sections 1–17.

---

## 19. Addendum of 2026-11-06 — competitors that stop at the threshold, the exact Lost optimum on small instances, and running time (AFTER every official result of sections 14–18 had been seen)

**Decision of the author** (2026-11-06): three additions, each run on the measuring machine of section 18 with the
locked environment (the JDK of row 5, `-Xmx8g`, 1,800 seconds per method and set, the sampling of section 9).

**Why.** (a) The tier (b) baselines sanitize every sequence they select until **no matching is left** (HHA,
Algorithm 1 of [R20]; DBSH and SBSH of [R3] likewise work sequence by sequence), while HIDE-DB only asks the
non-overlapping support to fall below σ. The regime "the baseline uses more masks", which holds on most instances of
H2 and H2-R, may therefore come from the stricter problem these baselines solve rather than from how well they solve
it. Competitors that stop as soon as the threshold is met answer that question. (b) H2 compares Lost only at equal
\|R\|, so it cannot say how far any method is from the Lost optimum; on small instances the optimum can be computed
exactly. (c) No running time has been measured.

**What does not change.** H2, H2-R and H3, their tests and their reported results stand as the only results of
sections 2–18. No sentence of the paper presents H4 (below) as a correction or a rescue of H2.

### 19.1 H4 — competitors that stop at the threshold

**Methods** (SC3 keys).

- `occurrence`: tier (a) of section 2 — mask the position lying on the most occurrences of the sensitive patterns
  that still need a drop, take the sequences in their natural order, and stop when every sensitive support is below
  σ (`hidenosp.baseline.OccurrenceCountHeuristic`, unchanged).
- `hha-stop`: HHA with one change, the stopping rule. The sequences carrying a sensitive pattern are taken in the
  order of HHA (ascending size of the matching set, ties to the lower index), and in each sequence the position on
  the most matchings of the patterns that still need a drop is masked (the local rule of HHA, ties to the leftmost),
  until every sensitive pattern has a database support below σ; then the method stops. Under HIDE-SEQ HHA already
  stops at r, so `hha-stop` equals `hha` there. The name describes the behaviour; it is not a published variant.

**Cells.** The 136 main-group cells of section 14 (\|𝒮\| = 1, 5, 10, 20; both scopes), one SC3 batch
`--methods=occurrence,hha-stop`, every other parameter as in section 14. The rows of `cut-hide-rw-ls` are those of
the official method batch, paired by sensitive set (machine-invariant rows, as in section 17).

**H4a (masks).** For each competitor c and each scope, r_c = \|R\|(c) / \|R\|(`cut-hide-rw-ls`) per instance, over
the main-group instances without `protein_sdb1`; verdict on the median with the thresholds of H3: ≥ 1.10 "more
masks", ≤ 1.05 "the same number of masks", in between no conclusion. Reported with it: the number of instances where
c uses fewer masks than `cut-hide-rw-ls`.

**H4b (Lost at equal masks).** The procedure of H2 (sections 2, 4 and 5: one-sided Wilcoxon signed-rank with Pratt's
treatment of zeros on the difference of Lost_rel, δ_L = 0.02, α = 0.05, rank-biserial, the exclusion rules, the
equivalence margins, the table of pairs (\|R\|, Lost)), with the family {`occurrence`, `hha-stop`} and Holm over
these two, separately in the main scope (H4b) and in the repeated-item scope (H4b-R).

### 19.2 SC3LOST — the exact Lost optimum on small instances (descriptive)

**Instances.** For each sensitive set of SC3 with \|𝒮\| = 1 in a main-group cell of either scope (the same pool,
strata and seed as section 9, so rows join SC3 rows on the set; `protein_sdb1` is reported only), an instance
keeps the pattern P and the gap and takes ten windows of W = 15 consecutive events of real sequences, from the
sequences of the dataset in a seeded random order: five windows that contain an occurrence of P (the window starts
at a seeded random offset among the offsets whose window contains one) and five windows from sequences in which P
does not occur. A sequence shorter than W is taken whole. For each requested drop r ∈ {2, 3, 4}, the threshold of
the instance is σ_I = sup_NO(P, I) − r + 1; when σ_I < 2 the instance is skipped and counted. F_{σ_I}(I) is mined
with l_max = 4.

**Optimum.** `exact-minR-minLost` (`hidenosp.baseline.IlpExact` with the side-effect objective): every hiding set of
the least size \|R\|* is enumerated and the least Lost among them, OPT_Lost, is taken, together with the greatest
Lost among them. An instance with more than 64 candidate positions, more than 12 masks or at least 20,000 minimum
hiding sets is refused by the class and counted by reason.

**Methods.** `cut-hide`, `cut-hide-rw`, `cut-hide-rw-ls`, `hha`, `dbsh`, `sbsh-r1`, `sbsh-rmax`, `occurrence`,
`hha-stop`.

**Reported, per scope and method.** The number of instances (and the skipped ones by reason); the share with
\|R\| = \|R\|*; among those, the share with Lost = OPT_Lost, the sum and the median of Lost − OPT_Lost, and the
position of Lost in the range from OPT_Lost to the greatest Lost of a minimum hiding set; for a method with
\|R\| > \|R\|*, the count and whether the lexicographic optimum is no worse in both \|R\| and Lost.
**Implementation checks** (stop the analysis when broken): every method hides; \|R\| ≥ \|R\|* for every method;
\|R\| = \|R\|* for the three CUT-HIDE keys; OPT_Lost ≤ Lost for every method with \|R\| = \|R\|*.

> **Correction of 2026-11-06, AFTER the 54 SC3LOST cells of ADMIN-PC (generation 2) had been seen.** The check
> "every method hides" stopped the analysis on 32 instances (96 rows), all of the repeated scope of the tested
> datasets, in 11 cells: the three CUT-HIDE keys refused to run because B_eps was empty (no frequent pattern
> outside the closure of P within epsilon of the instance threshold). The refusal is the guard of protocol row 2,
> written so that a band nobody supplied cannot turn CUT-HIDE silently into its uniform-weight variant. On all 32
> instances every minimum hiding set has Lost = 0 (OPT_Lost = greatest Lost = 0, measured). The competitors ran
> there; they reach \|R\|* on 7 to 21 of the 32.
>
> **Decision of the author: a selector, not an exclusion.** When the band has been computed and is empty, CUT-HIDE
> runs the uniform-weight configuration (`CutHide.forBand`; the adaptive keys start their iteration 0 from it).
> This is exact, not a substitute: with an empty band every vital-node weight is zero
> (`NettreeCutIndex.positionWeights` sums the factors of band patterns only), so the weighted configuration would
> compute the same masks; a test compares the two on 20 seeded instances. The method column of such a row names
> the uniform weighting (`CutHide[UNIFORM, ...]`, or "B_eps empty, iteration 0 with uniform weights" for the
> adaptive keys), so the selection is never silent, and `tools/lost_optimum_table.py` counts these rows per key.
> A band nobody supplied is still refused. Prediction written before the rerun: on the 32 instances every CUT-HIDE
> key reaches \|R\|* with Lost = OPT_Lost = 0, and every other row of the 54 cells is unchanged. The 54 cells are
> rerun with the selector; the counts are machine-invariant, and the rerun is compared row by row with ADMIN-PC.
>
> **Same correction for the small instances of SC3CERT (section 20.2), written before that rerun.** The 53 SC3CERT
> files of ADMIN-PC available when this was written hold 3,332 rows: 833 full-data rows, none refused, and 2,499
> small-instance rows, 29 of them refused because B_eps was empty (10 files). The full-data rows stay as measured.
> The small part of the 54 cells is rerun with the selector and `--parts=small`, which writes the small rows alone
> with the same sets and instances. Prediction: every refused row now carries \|R\|, Lost and B with no status, its
> instance is one of the 32 instances above, Lost = B = OPT_Lost = 0 there (so the row is certified), and every
> other small row equals the ADMIN-PC row column by column. The table takes the full-data rows from ADMIN-PC and
> the small rows from the rerun, joined with the SC3LOST rerun.

### 19.3 SC6, reduced — running time

**Cells.** The main-group cells of section 14 with \|𝒮\| ∈ {1, 10}, both scopes; in each cell the first set drawn
in each stratum (at most five sets). The subset is fixed by this rule, not by any measured time.

**Methods.** The nine of 19.2.

**What is inside the clock** (one row per method, as the protocol requires):

| method | timed | not timed |
|---|---|---|
| `cut-hide`, `cut-hide-rw`, `cut-hide-rw-ls` | mining F_σ(D) with l_max = 4, the near-threshold band and the weights, the evaluator the adaptive weight reads, the method | reading the file, drawing the set, evaluating the output |
| `hha`, `hha-stop`, `dbsh`, `sbsh-r1`, `sbsh-rmax`, `occurrence` | everything the method computes from the database | the same |

**Measurement.** `hidenosp.util.Timing.measure`: one warm-up run (protocol row 9, locked here to 1), one run that
sets the number of repetitions (discarded), then the repetitions of protocol row 8; wall-clock time by
`System.nanoTime` (mean and standard deviation) is the reported quantity; the processor time of the thread is
recorded beside it and read only where a run lasts well above the 15.625 ms step of the Windows thread clock. A
single run above 1,800 seconds is `OT`.

**Index cost.** For each instance: the time to build `NettreeCutIndex` for the sensitive pattern, and the time to
apply the masks of the `cut-hide` solution one by one with the incremental update against rebuilding the index after
each mask, under the same repetition rule.

**Memory is not reported** (protocol row 6 stays unlocked): heap sampling every 50 ms cannot catch the peak of a run
shorter than a second, and the resident set needs a wrapper that does not exist.

The rows are machine-dependent and go to `results/`, from the measuring machine only.

### 19.4 Provenance

When writing this section, the proposer had seen every official result of sections 14–18 on ADMIN-PC (H2, H2-R,
both halves of H3, the table of pairs, the lower bounds, SC3OPT, the refinement, the Pareto fronts) and the
exploratory small-instance runs of 2026-09-26 (`results-probe/lost_small_exact_probe_20260926.txt`, CUT-HIDE stages
against an exhaustive optimum on 480 windows; the harness of those runs is not in the repository and cannot be
traced back, and the construction of 19.2 is written anew without claiming to reproduce it). `occurrence` had run
only in exploratory counts of the design document; `hha-stop` had never run; no running time had been measured.

**Unchanged:** all of sections 1–18.

---

## 20. Addendum of 2026-11-06 — amendment of 19.3 before any time was measured, and the certified Lost bound

**Decision of the author** (2026-11-06): (a) amend the clock of 19.3; (b) implement and measure the certified lower
bound on the optimum Lost of proposition P12 of the design (the paper states it as a contribution). Both run in a
third generation of the campaign (same machine and JDK as generations 1 and 2; only the measured code differs).

> **Correction (2026-11-06, before any lock of generation 2 existed).** Both run in the **second** generation, with
> the batches of section 19, not in a third one: when this section was written no batch of generation 2 had run and
> its lock did not exist, so one lock covers the code of sections 19 and 20 and the measuring machine needs one
> paste. The campaign tool places `sc3lost`, `sc3-stop`, `sc3cert` and `sc6` in generation 2. Nothing else of this
> section changes.

### 20.1 Amendment of 19.3: mining F_σ(D) is timed once per cell, on a row of its own

**Why.** 19.3 put the mining of F_σ(D) inside the clock of every method that reads it, on every timed call. A
feasibility run on the development machine (no time recorded, only where the time goes: three samples of the
stack, all inside `FrequentPatterns.mine`) showed that this repeats the most expensive step at least 125 times per
cell (five methods, five sets, at least five calls each), against once per cell in SC3; on the heaviest cells this
is hundreds of machine hours. F_σ(D) depends on the database, the gap, σ and l_max only, not on the sensitive set:
it is a preprocessing of the database that every hiding request on it shares.

**New rule.** Per cell, one row `mine-frequent` times the mining of F_σ(D) (same `Timing.measure`, one warm-up,
protocol row 8). Every method row then times the method only: F_σ(D) is mined once outside the clocks and handed to
every method (to the five that read it, and to the four that ignore it); each timed call builds a fresh evaluator on
it, so no cache carries over between repetitions. The tables print the method time and, beside the five methods that
read F_σ(D) (the three CUT-HIDE keys and the two SBSH keys), the mining time of the cell; the two are never added into
one number presented as measured. Everything else of 19.3 is unchanged.

### 20.2 The certified lower bound on the optimum Lost (P12)

**Definition** (design P12, one sensitive pattern P, HIDE-DB, g⁻ = 0). For a reference minimum hiding set R₀ and each
non-sensitive frequent pattern Q outside the closure that is lost under R₀: in every sequence S carrying P, take one
minimum cut C_S of the Nettree of Q in S (the source side of the residual graph of `NettreeFlow`), weigh each position
by the number of nodes of C_S on it, and compute LB_Q, the least total weight of a minimum hiding set, with the exact
program of theorem P8 (`CutHide` with these explicit weights). With m_Q = sup_NO(Q, D) − σ + 1, Q is lost in every
minimum hiding set when LB_Q ≥ m_Q. The bound is B = the number of such Q. A pattern not lost under R₀ cannot be lost
in every minimum set, so B does not depend on the choice of R₀ beyond the patterns it examines; B ≤ OPT_Lost holds for
every R₀. R₀ is the solution of `cut-hide-rw-ls`.

**Where it is measured** (scenario SC3CERT, one run per main-group cell with |𝒮| = 1, both scopes; 54 cells):
- on the full data, for every SC3 set: Lost of `cut-hide-rw-ls` (which must equal the official SC3 row), B, the number
  of patterns examined, and whether Lost = B (the solution is then **certified optimal**);
- on the small instances of 19.2 (rebuilt with the same seeds, joined with the SC3LOST rows on set and drop): B against
  OPT_Lost.

**Reported, descriptive.** Per scope: the share of full-data sets certified optimal, the median of Lost − B; on the
small instances the share with B = OPT_Lost and the median of OPT_Lost − B. **Implementation checks** (stop the
analysis): B ≤ OPT_Lost on every small instance; B ≤ Lost on every set; the Lost of the rerun equals the SC3 row.

**Provenance.** When writing this section, the proposer had seen every official result of sections 14–18, the
exploratory runs of 19.2 (implementation checks and skip reasons only) and the exploratory runs of P12 of 2026-09-26
(`results-probe/lost_lower_bound_probe_20260926.txt`: on 160 full-data sets the bound certified few sets with Lost > 0;
on small instances it counted about half of the patterns lost in every minimum set). No official number of the bound
or of any running time exists.

**Unchanged:** all of sections 1–19 apart from the clock of 19.3, amended in 20.1.

## 21. Addendum of 2026-11-08 — the closure S⁺ corrected, and the invariant batches rerun (added after the main comparison)

**Decision of the author** (2026-11-08): correct the definition of 𝒮⁺, apply it to the methods as well as to the
measures, and rerun every invariant batch that reads 𝒮⁺, on the measuring machine of generations 1 and 2, with the
same JDK and the same heap (`-Xmx8g`). This section was written after every result of sections 14–20 had been seen.

**What was wrong.** Sections 2 and 14–20 count Lost and SupDist on F_σ(D) \ 𝒮⁺, with 𝒮⁺ the sensitive patterns and
every frequent pattern that contains one of them **as a subsequence** (protocol row `S_plus_relation` before
2026-11-08). The stated reason, that hiding P hides its super-patterns, holds only for a super-pattern that contains P
as a block of consecutive items when g⁺ is finite. Counterexample: D = {ab, accb}, σ = 1, gap [0,1]; masking the a of
ab hides ab, and acb keeps its occurrence (0, 1, 3) in accb. Every gap of the paper is finite. The methods read 𝒮⁺ too:
the near-threshold band B_ε of CUT-HIDE and its weights, the watched patterns of the adaptive weight and the local
search, the side-effect counts of SBSH, the side-effect objective of the exact method and the certified bound.

**Corrected rule** (`FrequentPatterns.Closure.NECESSARY`, carried by `HideProblem`). Under HIDE-DB with a hiding
threshold no larger than the σ of F_σ(D), 𝒮⁺ is the sensitive patterns and every frequent pattern that contains one of
them as a block (as a subsequence when g⁺ is unbounded): such a Q has sup_NO(Q) ≤ sup_NO(P) < σ under every hiding
set. Under HIDE-SEQ, 𝒮⁺ is the sensitive patterns alone. The test `ClosureRuleTest` checks the counterexample by hand
and the statement itself on 400 random databases (every pattern of the corrected 𝒮⁺ hidden by random hiding sets;
some patterns of the earlier 𝒮⁺ left frequent), and catches each of five injected faults.

**Generation 3 of the campaign** (`tools/campaign.py`, batches `g3-*`): the cells of `sc3-s1` … `sc3-s20`,
`sc3-degenerate`, `sc3-refine`, `sc3-stop`, `sc3lost`, `sc3cert` and `sc3opt`, cell for cell, with the option
`closure=necessary`. Every result file writes the line `# closure <rule>`; a file without it was written under the
subsequence rule. Each SC3 row also carries `lost_subseq`, `lost_rel_subseq`, `sup_dist_subseq` and
`nonsensitive_before_subseq`: the measures of the same solution under the earlier rule.

**Also corrected:** the column `frequent_after` (frequent patterns left after the sanitization) counted the frequent
super-patterns of 𝒮⁺ as kept; it now counts their real losses. No table reads it.

**Not rerun:**
- SC1, SC2 and SC3LB do not read 𝒮⁺. Their files stand.
- The Pareto-front batch is no longer reported.
- SC6 (running time). Its methods read 𝒮⁺ as an input, so its rows keep the earlier rule. Their check against SC3
  (equal |R| and Lost) is made against the SC3 files of the earlier rule. The paper states that the timing was
  measured with the earlier 𝒮⁺.
  **Amended 2026-11-10 (22.6):** SC6 is measured again under the corrected rule, as a batch of generation 4.

**Checks before the lock of generation 3** (development machine, results not reported):
- the current code with `closure=subsequence` reproduces every common column of 14 stored files: five SC3 method
  cells (455 rows), one refinement cell (20), two stop-at-threshold cells (36), two SC3LOST files (162), two SC3CERT
  files, and two SC3OPT files (38);
- the three SC3CERT rows that differ are the small instances that generation 2 refused with an empty B_ε, now solved
  by the selector of commit 2f09296 (section 19.2 correction);
- with `closure=necessary`, every instance whose 𝒮⁺ is the same under both rules (175 of 175 rows of two cells)
  reproduces its stored row;
- the side-column denominators equal the stored denominators, and the new denominators equal the stored ones plus
  the measured number of patterns that leave 𝒮⁺.

**Provenance.** Before writing this section the proposer had measured, from the stored files and without masks,
the following.
- How many patterns leave 𝒮⁺ per instance.
- Bounds on the effect for H2 and H2-R (not for H3 or H4). No rejection of H2 or H2-R can change. Two
  equivalence verdicts of H2-R can change (DBSH, SBSH-r1).
- That the instances where CUT-HIDE and a baseline of the Holm family use the same |R| all have |𝒮| = 1.

These bounds assume the earlier solutions. The methods now read the corrected 𝒮⁺, so solutions can change, and no
number of generation 3 exists.

**Unchanged:** every hypothesis, threshold, test, margin, exclusion rule and group table of sections 1–20. The
analysis reads the files of generation 3 for every invariant number; files of the two rules are never mixed in one
table.

---

## 22. Added after the main comparison (2026-11-08) — HIDE-SEQ and g⁻ > 0 (written 2026-11-09, before any of these runs)

**Decision of the author** (2026-11-08): widen the experiments instead of narrowing the claims, by running HIDE-SEQ
and gaps with g⁻ > 0. Everything below was fixed after every result of sections 14–21 had been seen (see
Provenance), and before any run of this section. The paper states it as "fixed after the main comparison". No result
of SC1 to SC3 is rerun or changed by this section.

**Scope fixed by the author** (2026-11-09), chosen among three options with their estimated machine time: HIDE-SEQ at
r = 2 only, the small HIDE-SEQ instances at r = 1 only, and g⁻ > 0 in full (22.2, 22.3). This is the last experimental
batch of the paper: nothing is added after it, whatever its results. r = 1 and r = 3 of the comparison and r = 2 and
r = 3 of the small instances do not run (22.4).

### 22.1 What the code adds

- **The exact program for g⁻ > 0** (`hidenosp.hide.WindowDp`, the dynamic program of the corollary of Theorem 2): the
  state is, per level j < m, the set of positions among the g⁺ + 1 latest that carry a reachable node of level j
  outside the cut, (m − 1)(g⁺ + 1) bits in all, at most 62; g⁺ must be finite. `hidenosp.hide.ExactCurve` calls the
  program of Theorem 2 when g⁻ = 0, exactly as before, and this one when g⁻ > 0. CUT-HIDE (stages i–iii), the data
  profile (|R|* of a repeated-item pattern) and the local search go through it.
- **HIDE-SEQ in the three stages of CUT-HIDE.** Stage (i): the fixed allocation t_S = r − 1. Stage (ii): the six
  reweighting rounds of (13) with that allocation. Stage (iii): one-sequence moves only (an allocation move does not
  exist under a per-sequence limit). Several patterns: the greedy rule (15) in every sequence, until every sensitive
  pattern is below r in every sequence.
- **`hha-emb`**, the occurrence-count rule of Abul, Bonchi and Giannotti (TKDE 2010, p. 1713, "Maximum occurrence
  counts"): "the iteration in Sanitize(T, P^h) can be terminated whenever |M_T^{P^h}| ≤ ρ", with ρ = r − 1. Every
  sequence whose matching set (every embedding of every sensitive pattern) holds at least r embeddings is sanitized
  by the local rule of HHA. With several patterns the bound applies to the matching set of all of them together, as
  the paper states it.
- **Scenarios** (repository identifiers; the paper numbers its experiments separately): `SC4` (the comparison of SC3
  under HIDE-SEQ, option `--r`), `SC4LOST` (the exact Lost optimum of SC3LOST under HIDE-SEQ, option `--rs`), `SC1GAP`
  (implementation check of `WindowDp`). The SC3 scenario itself runs g⁻ > 0 through its existing options `gmin` and
  `gmax`.
- **Checks.** `WindowDpTest` (2,179 targets on 832 random instances with g⁻ ∈ {1, 2}, 504 with repeated items, 0
  mismatches against every subset of positions, weight as well as size; agreement with the program of Theorem 2 when
  g⁻ = 0); `CutHideExtendedScopeTest` (the three stages against every subset, HIDE-SEQ and HIDE-DB with g⁻ = 1:
  hiding, |R| = |R|*, Lost not rising across the stages, never below the optimum); `PerSequenceBaselineTest` (the
  exact enumeration under HIDE-SEQ against every subset, the occurrence-count rule). Seven injected faults (three in
  the program, two in the HIDE-SEQ stages, two in the pruning of the exact enumeration) were each caught. With g⁻ = 0, four SC3 cells and one SC3LOST cell (206 rows) are identical, row for row and header for
  header, between the code before and after this section; a control run under the earlier closure rule differs.

### 22.2 HIDE-SEQ (`SC4`, `SC4LOST`)

**Cells.** The cells of `sc3-s1` and `sc3-degenerate` (|𝒮| = 1) and of `sc3-s5` (|𝒮| = 5): the same dataset, σ, gap,
scope, sampling (section 9: five strata, 4 sets per stratum, seed 2026), l_max = 4, closure rule `necessary`, at
r = 2. σ only defines F_σ(D) for Lost and SupDist. The intermediate group does not run, as in section 14.
An instance in which no sequence reaches r for any sensitive pattern needs no mask; it is written with the status
`no sequence reaches r` and counted apart, never as a tie.

**Methods.** `cut-hide-rw-ls` (the method under test), `cut-hide-rw` and `cut-hide` (its stages), the Holm family
`hha`, `dbsh`, `sbsh-r1`, `sbsh-rmax` under HIDE-SEQ (each reads sup_NO per sequence and masks), `occurrence`
(descriptive), `hha-emb` (H5a only, descriptive otherwise). Time limit 1,800 s per method and set, `-Xmx8g`, the
exclusion rules of section 5.

**H5a (masks).** For each baseline and for `hha-emb`, the median over the main-group instances with |𝒮| = 1 (without
`protein_sdb1`) of |R| / |R|*_SEQ, with |R|*_SEQ = Σ_S OPT_S(r − 1) exact (Theorem 1 for distinct items, Theorem 2(b)
or its corollary otherwise); verdict on the median with the thresholds of H3 (≥ 1.10 more masks, ≤ 1.05 the same, in
between no conclusion), no test, as H4a.

**H5b (Lost at equal masks).** The procedure of H2 (sections 2, 4, 5: one-sided Wilcoxon signed-rank with Pratt's
treatment of zeros on the difference of Lost_rel, δ_L = 0.02, α = 0.05, Holm over the four baselines, rank-biserial on
the raw differences, the equivalence margins ±0.02 for Lost_rel and ±0.01 for SupDist, the table of pairs (|R|,
Lost)), on the main-group instances at equal |R|, **separately for |𝒮| = 1 and |𝒮| = 5**: two families of four tests.
The result is written
"the null of H5b is rejected" or "is not rejected", per baseline and family. Sensitivity analysis: the dataset as the
unit, as for H2 (median difference over the equal-count instances of each dataset, one-sided sign test over the
datasets).

**Small instances (`SC4LOST`).** The cells of `sc3-s1`; the windows, strata, seeds and the instance threshold
σ_I = sup_NO(P, I) − drop + 1 (drop ∈ {2, 3, 4}) of SC3LOST, so F_σI(I) is the one of SC3LOST; the hiding constraint
sup_NO(P, S) < r in every window, r = 1. Every minimum hiding set is enumerated (the exact class, with the
per-sequence bounds of 22.1); reported: instances solved, instances where each method reaches |R|*_SEQ, reaches the
optimum Lost, and the total excess. Descriptive.

### 22.3 g⁻ > 0 (`SC2`, `SC3`, `SC1GAP`)

**Gaps.** [1,2] and [1,3]. [2,4] runs only if the author adds it after the estimate of running time; it is not run by
default.

**Groups.** SC2 `--profile=pool` and `--profile=repeated` on the 12 datasets and every σ of row 1 of the protocol table,
at each new gap; the groups follow section 3 and section 10 with the same thresholds (ρ_rep ≥ 0.20 main, ≤ 0.05
degenerate, β ≥ 0.20 effective). The two tables are written by the analysis tool from the SC2 files and locked by
commit before any SC3 run at g⁻ > 0.

> **Locked 2026-11-09, commit `0c83332`** (`tools/preregistered_analysis.py --write-gap-groups`, from 71 SC2 files of the
> development machine; SC2 measures properties of the data only, as the tables of section 10 were). Main scope: 37
> configurations, 14 in the main group, 13 degenerate. Repeated-item scope: 34 configurations, 31 main, 1 degenerate.
> fifa [1,2] σ = 3000 has no distinct-item candidate of length 2–4 in F_σ: the configuration has nothing to hide and
> does not exist in the main scope. The tables of g⁻ = 0 are unchanged and still validate (42 and 39 configurations).
> Cells: 47, 23, 17 and 11 at |𝒮| = 1, 5, 10, 20 and 13 degenerate-group cells. The batch `g4-sc2gap` reruns these SC2
> cells on the measuring machine, and the analysis compares its groups with the locked tables.

**Cells and methods.** The main-group rows of the new tables at |𝒮| ∈ {1, 5, 10, 20} in both scopes, and the
degenerate-group rows at |𝒮| = 1, exactly as sections 14 and 16: the seven methods of section 14, 1,800 s, `-Xmx8g`,
closure rule `necessary`.

**H6.** H2, H2-R and H3 repeated at g⁻ > 0 with the same thresholds, tests and margins, reported separately for
|𝒮| = 1 and for several patterns. For distinct items, |R|* comes from Theorem 1 (the flow), independent of the program
CUT-HIDE runs; every row of CUT-HIDE must mask exactly |R|*, and the count of rows compared is reported.

**SC1GAP.** 3,000 random instances (sequence length 6–11, m = 2–4, g⁻ ∈ {1, 2}, g⁺ ≤ 4, alphabets of 2 or 3 items):
OPT(t) of the program against exhaustive search over subsets with exhaustive packing, every t; the number of
instances, targets and mismatches is reported per gap and per kind of pattern.

### 22.4 Where this differs from the request of 2026-11-08

1. `hha-emb` with several patterns bounds the matching set of all sensitive patterns together, as the paper states,
   not each pattern.
2. Only r = 2 runs for the comparison and only r = 1 for the small instances. Measured reason (probe on the
   development machine, three configurations, |𝒮| = 1, not reported): at r = 2 the methods stand as at g⁻ = 0, so
   r = 1 and r = 3 would repeat the picture at three times the machine time (35–46 hours for r ∈ {1, 2, 3} against
   12–15 hours for r = 2); on the windows of 15 events of the small instances most instances need no mask at r ≥ 2
   (protein_sdb4: 45 of 60 at r = 2, 54 of 60 at r = 3), so only r = 1 gives instances to solve.
3. The HIDE-SEQ cells are those of SC3 (main and degenerate groups at |𝒮| = 1, main at |𝒮| = 5), so every instance is
   paired with its SC3 instance; the intermediate group does not run.
4. Running time of HIDE-SEQ and of g⁻ > 0 is not measured by these batches: SC4 and SC3 write machine-invariant rows
   only. A timed run needs SC6 extended to these problems, which is not done; the author decides whether to add it.

### 22.5 Provenance

Before writing this section the proposer had seen every result of sections 14–21 and, from generation 3, the SC3LOST,
SC3OPT and SC3CERT files and 24 of the 34 cells of `g3-sc3-s5`. Of the new problems the proposer had seen only: the
tests of 22.1, one SC4 cell (sepsis [0,1] σ = 300, r = 2, one set per stratum) and one SC1GAP run on the development
machine, and the running-time probe used for the estimate. None of these is reported.

The hypotheses H5a, H5b and H6 were written before the Lost and |R| of the probe were read. The scope above was fixed
after they were read: on 264 pairs (instance × baseline) under HIDE-SEQ and 168 pairs at [1,3], no baseline used no
more masks and lost no more patterns than `cut-hide-rw-ls` with one of the two strictly smaller (corrected 2026-11-09:
an earlier version of this sentence gave 166 pairs, a hand count from a table that left out three of the baselines); under HIDE-SEQ the median |R| / |R|* of HHA and of the
occurrence heuristic was 1.000–1.024, so H5a may not hold for them. Neither the hypotheses nor their thresholds were
changed after reading these numbers.

### 22.6 Running time under the corrected 𝒮⁺ (decision of the author, 2026-11-10, before any of these runs)

**Decision.** The reduced SC6 of 19.3, as amended by 20.1, is measured again under the corrected rule of section 21,
as the batch `g4-sc6` of this generation. This replaces the last item of "Not rerun" in section 21. Generation 4 stays
the last experimental batch; this batch is part of it.

**Why.** The comparison tables now come from the files of the corrected rule. The timed methods read 𝒮⁺ (19.3), and
Lost is counted on F_σ(D) \ 𝒮⁺, so a timed run of the earlier rule is no longer the run of the table row beside it:
of the 3,528 timed rows of the earlier rule, joined with the SC3 rows of the corrected rule on the same machine,
2,764 carry the same |R| and Lost and 764 do not (89 of the 392 timed sets, 43 of the 81 cells). With the batch
measured again, every table of the paper follows one rule and the check of 19.3 (equal |R| and Lost in the timed run
and in the SC3 row) is made against the files the tables read.

**What runs.** The batch `sc6`, cell for cell (81 cells), with the option `closure=necessary` and nothing else
changed: the same cells, the same sets (the first set drawn in each stratum), the nine methods, one warm-up run, the
same time limit, the same clock (19.3, 20.1), the same measuring machine, JDK and heap (`-Xmx8g`) as generations 1 to
3. The whole batch runs again, also the methods that do not read 𝒮⁺, so that the timing table comes from one batch.

**What is reported.** Exactly what 19.3 and 20.1 report, read from the files of the corrected rule. The timing files
of the earlier rule stay in `results/`; no table of the paper reads them. No hypothesis is attached to running time,
as in 19.3. Running time of HIDE-SEQ and of g⁻ > 0 is still not measured (22.4, item 4).

**Provenance.** Written after every running time of the earlier rule had been seen. Before the lock of this batch one
cell (sepsis [0,1] σ = 300, repeated items, |𝒮| = 1) was run on the development machine under the corrected rule,
written outside the repository, to check the join only: its 45 timed rows carry the |R| and Lost of the SC3 rows of
the corrected rule (45 of 45), and 9 of the 45 differ from the SC3 rows of the earlier rule. Its times are not
reported.

### 22.7 CUT-HIDE under HIDE-SEQ with several patterns: a fix, and one batch run again (decision of the author, 2026-11-14, before any run of generation 5)

**Decision.** The defect below is fixed and the batch `g4-sc4-s5` runs again, cell for cell, as the batch `g5-sc4-s5`
of a fifth generation. This corrects the method under test; it adds no experiment. Every other result stands.

**What was wrong.** Under HIDE-SEQ with several sensitive patterns, CUT-HIDE runs one greedy loop per sequence. It
scored a candidate position by its drop in sensitive support summed over every sensitive pattern, including the
patterns already below the limit r in that sequence. The loop over the whole database under HIDE-DB counts only the
patterns still needed, as its own documentation states. Counting a pattern already below r can lead the loop to a
position that leaves the remaining patterns above r, so it spends masks for nothing.

**How it was found.** The analysis of `g4-sc4-s5`: on the main group without `protein_sdb1`, CUT-HIDE used more
masks than HHA on 152 of 177 distinct-item instances and on 334 of 365 repeated-item instances, against 0 of 177 and
25 of 365 under HIDE-DB on the same cells. With one sensitive pattern the defect cannot act (while a mask is needed
the pattern is the only one), and CUT-HIDE masked exactly |R|*_SEQ on every one-pattern instance (442 and 540).

**The fix** (commit `5eb2bf2c`): the per-sequence loop counts only the patterns still at or above r in the sequence.
Two tests fail on the code before the fix and pass after it: a hand-built sequence where the earlier scoring masks a
position of a pattern already below r (two masks for a need of one), and a bound over 400 random instances: the loop
places at most the summed need, sum over S and P of max(0, sup_NO(P, S) - r + 1).

**Why only this batch.** The changed method has one caller, the per-sequence loop for several patterns, reached only
under HIDE-SEQ with two or more sensitive patterns; in this campaign that is `g4-sc4-s5` alone. On the development
machine, with the fix, two one-pattern HIDE-SEQ cells and two five-pattern HIDE-DB cells give the same rows as the
measured files (360 of 360 and 56 of 56 method rows, on masks, Lost, Lost_rel, SupDist, HF and |R|*).

**What runs and what is reported.** `g5-sc4-s5`: the 34 cells of `g4-sc4-s5`, the same options, sets, methods, time
limit, machine, JDK and heap, under its own environment lock. H5b at |S| = 5 and the table of pairs at |S| = 5 are
read from these files. The 34 files of `g4-sc4-s5` move to `results-invariant/superseded/g4-sc4-s5/`, kept and read
by no analysis tool; their ledger rows stay in the ledger of generation 4.

**Provenance.** Written after the results of `g4-sc4-s5` had been read, and after a probe of the fix on the
development machine, with the fix outside the repository: nine of the 34 cells, CUT-HIDE and HHA only, 148
instances. In the probe HHA gave the masks and Lost of the measured files on 148 of 148 instances, so the probe drew
the same sets; CUT-HIDE used more masks than HHA on 1 of 63 distinct-item instances after the fix against 54 before,
and on 40 of 85 repeated-item instances against 82. None of these probe numbers is reported. H5a, H5b and H6, their
thresholds and their tests are unchanged.

**Unchanged:** all of sections 1–21.

### 22.8 CUT-HIDE under HIDE-SEQ with several patterns: scoring by the exact drop, and the same batch run again (decision of the author, 2026-11-15, before any run of generation 6)

**Decision.** The per-sequence greedy of CUT-HIDE scores a candidate position by the exact drop it causes, and the batch
`g5-sc4-s5` runs again, cell for cell, as the batch `g6-sc4-s5` of a sixth generation. This changes the method under
test in one case; it adds no experiment. Every other result stands.

**What changes.** Under HIDE-SEQ with several sensitive patterns, CUT-HIDE runs one greedy loop per sequence. A
candidate is a position vital for a pattern still at or above r in that sequence. It was scored by the number of such
patterns, divided by 1 + w(i). It is now scored by the exact drop of those patterns when the position is masked on top
of the masks already placed, each pattern capped at what it still needs (sup_NO - r + 1), divided by 1 + w(i). The
candidates, the weights, the tie rule (the lowest position) and the stopping rule are unchanged.

**Why.** A position of a repeated item can carry several nodes of one pattern in its Nettree, so one mask can lower
that support by more than one; the count of vital patterns gives such a position the same score as a position that
lowers it by one. Under HIDE-SEQ with five repeated-item patterns, CUT-HIDE used more masks than HHA on 190 of 365
main-group instances in generation 5. Two probes on the development machine, both outside the repository, read the
cause: uniform weights did not lower that count, and the exact-drop score did (journal entries 111 and 115).

**The change** (`CutHide.exactDropPerPosition`, called by `runMultiPatternPerSequence`): a new test fails on the
code before it and passes after it. On a a a a with gap [0, 0] and r = 2, the pattern <a,a> has support 3; masking
the second position lowers it to 1, masking the first to 2, and every position is vital, so the earlier score masks
the first position and needs two masks, the new one masks the second and needs one. The test that bounds the masks by
the summed need over 400 random instances still passes, as do the other 125 tests.

**Why only this batch.** The changed method has one caller, the per-sequence loop for several patterns, reached only
under HIDE-SEQ with two or more sensitive patterns; in this campaign that is `g5-sc4-s5` alone. On the development
machine, the repository code with the change gives the rows of the probe on five cells of the batch (204 of 204 rows
of the three CUT-HIDE keys, on masks, Lost, Lost_rel, SupDist, DR and HF).

**What runs and what is reported.** `g6-sc4-s5`: the 34 cells of `g5-sc4-s5`, the same options, sets, methods, time
limit, machine, JDK and heap, under its own environment lock. H5b at |S| = 5 and the table of pairs at |S| = 5 are
read from these files. The 34 files of `g5-sc4-s5` move to `results-invariant/superseded/g5-sc4-s5/`, kept and read
by no analysis tool; their ledger rows stay in the ledger of generation 5.

**Provenance.** Written after the results of `g5-sc4-s5` had been read, and after the two probes named above, run on
all 34 cells of the batch with CUT-HIDE (both scores) and HHA only. The probe numbers are not reported. H5a, H5b and
H6, their thresholds and their tests are unchanged.

**Unchanged:** all of sections 1–21, and sections 22.1 to 22.7 except that the batch read for |S| = 5 under HIDE-SEQ is
now `g6-sc4-s5`.

## 23. Addendum of 2026-11-16 — experiments reopened after the reviews: lots A to G (written before any of these runs)

**Decision of the author** (2026-11-15, scope fixed 2026-11-16): seven additions, lots A to G, run as generation 7 of
`tools/campaign.py` on the measuring machine of section 18 with the locked environment (JDK 25.0.4.1, `-Xmx8g`,
1,800 seconds per method and set, the sampling of section 9, closure rule necessary). The analyses D and E read
result files that exist already and run on any machine.

**What does not change.** CUT-HIDE, every baseline, every hypothesis of sections 2–22, their tests, thresholds and
reported results. No file of SC1–SC6 is rerun, moved or rewritten. Each new lot writes under a scenario prefix of its
own (`SC3SENS`, `SC3ROB`, `SC2REP`, `SC3REP`, `SC4R`), which no reader of the earlier tables reads, so no earlier number
can change through these runs.

**What the code adds** (no change of a default; section 23.8 gives the checks).

- `AdaptiveCutHide.withTauDivisor(d)`: the width τ_Q = max(1, m_Q / d); the method keeps d = 4, written `m_Q / 4.0`
  instead of `0.25 * m_Q`, which gives the same doubles (division by a power of two is exact).
- Method keys `cut-hide-rw-ls@<constant><value>` (SC3 factory): `cut-hide-rw-ls` with one constant changed: `krw`
  the number of adaptive iterations (default 6), `tau` the divisor d (default 4), `passes` and `recv` the two limits of
  the local search (defaults 50 and 30). A malformed key is refused.
- The scenarios `SC3SENS` and `SC3REP` (the comparison of SC3 under their own prefix), `SC3ROB` (the comparison of
  SC3 and the supports of lot F in `SC3ROBSUP_<stamp>.csv`), `SC4R` (the comparison of SC4 under its own prefix) and
  `SC2REP` (SC2 under its own prefix).
- Epsilon names a cell: `tools/sc3_commands.py` and `tools/campaign.py` compare the option, a file or cell without it
  meaning 0.5, so every earlier file still matches its cell.

### 23.1 Lot A — the contribution of each stage on the full data (secondary, tested)

**Runs.** `g7-sens-uniform`: the 54 cells of `sc3-s1` (\|𝒮\| = 1, main group, both scopes, g⁻ = 0), `SC3SENS`
with the method `cut-hide-uniform`, epsilon 0.5: the minimum solution with every weight 0 (same exact curves and
allocation as CUT-HIDE, `CutHideConfig.uniformWeights()`). The rows of CH-FW (`cut-hide`), CH-AW (`cut-hide-rw`) and
CUT-HIDE (`cut-hide-rw-ls`) are those of `g3-sc3-s1`, paired by dataset, gap, σ and sensitive set.

**Check.** Every method of the four uses \|R\| = \|R\|* on every instance; an instance where one does not is an
implementation error and stops the analysis.

**Test.** Instances of the main group without `protein_sdb1`; an instance with a status or HF > 0 in one of the four
rows is excluded and counted. For each of three pairs, d = Lost_rel(first) − Lost_rel(second): uniform − CH-FW,
CH-FW − CH-AW, CH-AW − CUT-HIDE. H₀: the median of d is at most 0; one-sided Wilcoxon signed-rank with Pratt's
treatment of zeros, α = 0.05, Holm over the three pairs, separately per scope. Reported with each: n, the numbers of
d > 0, d = 0, d < 0, the median of d, the rank-biserial on the raw differences, and the medians of SupDist of the four
methods. No running time (the files are invariant ones).

### 23.2 Lot B — sensitivity of the constants (descriptive, no test)

**Runs.** `g7-sens-constants`: the 54 cells of `sc3-s1`, `SC3SENS`, epsilon 0.5, the keys `cut-hide-rw-ls` (the
control) and `cut-hide-rw-ls@` `krw3`, `krw12`, `tau2`, `tau8`, `passes25`, `passes100`, `recv15`, `recv60`.
`g7-sens-epsilon`: the same 54 cells at epsilon 0.25 and 1.0, key `cut-hide-rw-ls`.

**Check.** The control rows equal the `cut-hide-rw-ls` rows of `g3-sc3-s1` on every column of the file; one
difference stops the analysis.

**Reported**, per scope and per changed value: the median and quartiles of Lost_rel of CUT-HIDE, the number of
instances whose Lost differs from that at the default (more, fewer), the number whose \|R\| differs, and at epsilon
0.25 the number of instances whose band B_ε is empty (the method name says so). The instances are those of lot A. No
running time.

### 23.3 Lot C — replication on a dataset not used before (tested, reported apart)

**Dataset.** BIKE (`datasets/bike.txt`, SPMF `BIKE.txt`, already in `datasets/provenance.tsv` with its SHA-256),
chosen by the author on 2026-11-16 among the SPMF candidates, before any method ran on it. The other candidates were
left out on measured grounds: BMSWebView2 and Kosarak have almost no sequence that repeats an item, so ρ_rep = 0
(degenerate group) and no repeated-item candidate; E-Shop has itemsets at every position, outside the model of a
sequence of single events.

**σ rule.** The smallest multiple of 100 with \|F_σ\| in [50, 700] at both [0,1] and [0,3] (SIGMA scan): σ = 200
(σ = 100 gives 754 and 1,227 patterns). One σ, the two gaps [0,1] and [0,3], both scopes.

**Groups.** `SC2REP` (both profiles) at σ = 200 and both gaps; the groups of section 10 are written by
`tools/preregistered_analysis.py --write-rep-groups` into `config/configuration_groups_rep.tsv` and
`config/configuration_groups_rep_repeated.tsv` and locked by commit before any `SC3REP` run. The measuring machine runs
`SC2REP` again (`g7-rep-sc2`); its rows must equal those of the locked tables.

**Runs.** Under `SC3REP`, every batch of SC3 that its groups call for, with the options of section 14: the method
batch at \|𝒮\| = 1, 5, 10, 20 on the main group (`g7-rep-s1` … `s20`), the degenerate group at \|𝒮\| = 1
(`g7-rep-degenerate`), and the stopping rivals on the main group (`g7-rep-stop`). The intermediate group is not run,
as in SC3.

**Tests.** H2, H2-R, H3, H4a and H4b (and their -R forms) exactly as stated in sections 2–5, 16 and 19.1, on the
`SC3REP` rows only, never pooled with SC3, reported next to the results of SC3. The dataset-level sensitivity
analysis is not run on the union (the author's decision of 2026-11-16, after the arithmetic of the attainable
p-values); the per-dataset table of lot E includes BIKE.

**Smallest testable n** (new rule, for every Wilcoxon test of this section; written as "pending confirmation by the
author before any `SC3REP` file is read", and confirmed by the author on 2026-11-16, when no `SC3REP` or `SC2REP` file of
the measuring machine existed yet). A test is run only when the smallest p-value it can return on its n differences, with the
same number of zeros, is at most the first level of its Holm family (α divided by the size of the family); otherwise
it is reported as "not testable" with its n. With no zeros that is n ≥ 7 for a family of four, n ≥ 6 for a family of
two, n ≥ 5 for a single test.

### 23.4 Lot D — Lost without the equal-mask filter (fixed after the main comparison)

**Instances.** Every main-group instance of SC3 (both scopes, \|𝒮\| = 1 to 20 pooled, `protein_sdb1` left out), and
of `SC3REP`, with the exclusion rules of section 5 applied to the pair.

**Test.** For each baseline b, d = Lost_rel(b) − Lost_rel(CUT-HIDE) on every instance, whatever the two mask counts.
H₀: the median of d is at most −δ_L, δ_L = 0.02 (non-inferiority of CUT-HIDE); one-sided Wilcoxon signed-rank with
Pratt's treatment of zeros on d + δ_L, α = 0.05, Holm over the four baselines, separately per scope, and for `SC3REP`
apart. Reported with it: the cross table of the instances where CUT-HIDE uses fewer, the same or more masks than b,
by whether it loses fewer, the same or more patterns; and the same test per size of 𝒮, descriptive.

**Status.** On the SC3 rows this analysis is fixed after the results of SC3 had been read, like the sensitivity
analysis of section 19; on `SC3REP` it is fixed before.

### 23.5 Lot E — intervals and the dependence between instances (from existing files)

- A 95% percentile bootstrap interval for every median that gives a verdict: the ratios of H3 (main and degenerate
  groups, both scopes), H4a, H5a and the H3 part of H6. The bootstrap resamples instances with replacement within
  each dataset (strata = datasets), 10,000 resamples, seed 2026.
- Per dataset: the median difference of Lost_rel of H2 and H2-R (equal-count instances) and the median ratio of H3,
  with n, BIKE included.
- The rank-biserial on the raw differences, added as a column next to the one of section 2 (on the differences minus
  δ_L), which stays.
- The ratio of H4a by size of 𝒮 (1, 5, 10, 20), next to the pooled verdict, which stays.
- The number of tests and of equivalence verdicts of the paper, per Holm family.

### 23.6 Lot F — robustness under wider gap constraints (descriptive, no test)

**Runs.** `g7-rob-s1` … `s20`: the 136 main-group cells of `sc3-s1` … `sc3-s20`, `SC3ROB`, the methods
`cut-hide-rw-ls`, `hha`, `dbsh`, `sbsh-r1`, `sbsh-rmax`. For every sensitive pattern P, set and method, the file
`SC3ROBSUP` holds sup_NO(P) on the database before and after masking under [g⁻, g⁺] and under [g⁻, g⁺ + 1],
[g⁻, 2g⁺] and [g⁻, ∞], a constraint equal to an earlier one left out (at [0,1], g⁺ + 1 = 2g⁺ = 2).

**Check.** The comparison rows of `SC3ROB` equal those of SC3 on every column (the methods are deterministic); one
difference stops the analysis.

**Reported**, per method, scope and constraint: the share and number of sensitive patterns whose support after
masking is at least σ.

### 23.7 Lot G — HIDE-SEQ at r = 3 (tested, reported apart)

**Runs.** `g7-seq3-s1` and `g7-seq3-s5`: the 105 cells of `g4-sc4-s1` and `g4-sc4-s5`, `SC4R` at r = 3, every other
option as at r = 2. A probe on the development machine counted the instances in which some sequence reaches r = 3
(a data property, section 22.2): almost every main-group instance does, so the stopping condition of the request
("too few instances: report and stop") does not apply.

**Tests.** H5a and H5b (and -R) as in section 22.2, on the `SC4R` rows, separately at \|𝒮\| = 1 and 5, reported next
to r = 2. The exact Lost optimum on small instances (SC4LOST) is not run again.

### 23.8 Checks of the new code (before generation 7)

On the development machine, on the cell sepsis, [0,1], σ = 300, repeated-item scope, \|𝒮\| = 1, against the files
of the measuring machine: the `SC3SENS` rows of `cut-hide-rw-ls` and of the keys `@krw6`, `@tau4`, `@passes50`,
`@recv30` equal the `cut-hide-rw-ls` rows of SC3 (100 of 100 rows, every column but the key); the `SC3ROB` rows
equal the SC3 rows (100 of 100); the `SC4R` rows at r = 2 equal the SC4 rows (180 of 180); `cut-hide-uniform` is
at \|R\|* on 20 of 20 sets; `@tau8` changes one set. A new test (`ReopenedScenariosTest`) checks the constraints of
lot F, the defaults against the plain key, the refusal of malformed keys, and the rows of `SC3ROB`; injecting a
divisor that ignores its parameter, and a constraint list without its duplicate rule, each makes it fail.

**Provenance.** Written after every result of sections 14–22 had been read, after two probes of data properties
(the groups of the candidate datasets, the instances reaching r = 3) and after the checks above. No method result of
the new lots has been seen.

**Unchanged:** all of sections 1–22 (section 23.9 below changes CUT-HIDE under HIDE-DB with several patterns).

### 23.9 CUT-HIDE under HIDE-DB with several patterns: scoring by the exact drop, and the batches it touches run again (decision of the author, 2026-11-18, before any run of generation 8)

**Decision.** The step-7 greedy of CUT-HIDE under HIDE-DB scores a candidate position by the exact drop it causes, as
the greedy of HIDE-SEQ has done since section 22.8. Every batch whose CUT-HIDE rows come from that greedy with
repeated-item sensitive patterns runs again as generation 8. This changes the method under test; it adds no hypothesis.

**What changes** (`CutHide.bestInSequence`, `CutHideConfig.standard()`). A candidate is a position that carries a vital
node of a sensitive pattern still needed (unchanged). Its score was the number of such patterns, divided by 1 + w(i).
It is now the sum over those patterns of min(exact drop of the pattern when the position is masked on top of the masks
already placed in the sequence, what the pattern still needs over the database), divided by 1 + w(i). The weights, the
tie rule, the ledger (which already subtracted the exact drop) and the stopping rule are unchanged. The key
`cut-hide-count` keeps the earlier score and reproduces the earlier rows.

**Why.** On BIKE (lot C), OCC used fewer masks than CUT-HIDE on 20 of 20 sets of five repeated-item patterns. Reading the
code found the cause section 22.8 had fixed under HIDE-SEQ only: a position of a repeated item can lower a support by
more than one, and the count of vital patterns does not see it.

**Probe** (journal entries 128 and 129, hypotheses written before the run; development machine, 24 cells; numbers not
reported): P1, the rows of distinct-item cells are unchanged (23 of 23 instances); P2, OCC fewer masks than CUT-HIDE on
BIKE, five patterns, 20 to 2 (threshold of success at most 10); P3, the same on the repeated-item cells of SC3 at five
patterns, 103 of 365 to 13 (threshold at most 52). All three held. Masks fell on 352 of 365 instances (median ratio
0.87); Lost_rel rose on 180, fell on 103, with median change 0 and largest rise 0.104.

**Checks of the change.** On sepsis [0,1], repeated items, five patterns: `cut-hide` gives the probe rows and
`cut-hide-count` the rows of ADMIN-PC, 5 of 5 sets each; the two differ on 5 of 5. A test checks that the rows of
distinct-item sets are those of `cut-hide-count`. Java tests 132 of 132.

**Why these batches.** The changed score is read only by the HIDE-DB greedy for two or more sensitive patterns, and it
changes nothing when every pattern has distinct items (a mask at a vital position then lowers each support by one). The
batches of generation 8 are therefore the repeated-item cells, at |𝒮| = 5, 10, 20, of: the method batches of SC3
(`g3-sc3-s5` … `s20`), the refinement batch (`g3-sc3-refine`), the reduced-optimum batch (`g3-sc3opt`), the g⁻ > 0
batches (`g4-gap-s5` … `s20`), the timed batch at |𝒮| = 10 (`g4-sc6`), lot F (`g7-rob-s5` … `s20`) and lot C
(`g7-rep-s5`, `g7-rep-s10`), each cell for cell with the same options. Their earlier files move to
`results-invariant/superseded/g8-hidedb-exactdrop/` (and `results/superseded/…` for the timed files) before the run, kept
and read by no tool. The stop-at-threshold rivals, the lower bounds, every cell with one sensitive pattern, every
distinct-item cell and every HIDE-SEQ cell stand.

**What is reported.** H2-R, H4b-R, the tables of pairs and the ratio to the lower bound at |𝒮| > 1, H6-R, the refinement,
the reduced optimum, the running time at |𝒮| = 10, lots C, D, E and F are read from the files of generation 8 where it
reran them. Their thresholds and tests are unchanged.

### 23.10 Lever 1 of lot F: hiding under a wider gap constraint (decision of the author, 2026-11-18, before any run)

**Why.** Lot F found that after CUT-HIDE, 71–100% of the sensitive patterns are frequent again once the miner widens g⁺
by one step: CUT-HIDE stops exactly at σ − 1. The non-overlapping support does not decrease when g⁺ grows (every
occurrence under [g⁻, g⁺] is one under [g⁻, g′⁺] for g′⁺ ≥ g⁺, so a largest family of disjoint occurrences can only grow),
hence a set hidden under a wider constraint is hidden under every narrower one.

**Runs.** `g8-wide-2x` and `g8-wide-inf`: the 54 cells of `sc3-s1` (|𝒮| = 1), scenario `SC3WIDE`, methods
`cut-hide-rw-ls`, `hha`, `dbsh`, `sbsh-r1`, `sbsh-rmax`, epsilon 0.5, every method hiding under [g⁻, 2g⁺] and under
[g⁻, ∞] (`--hideGmax`). Lost, SupDist and HF are counted under the gap of the run, as in SC3; |R|* (min_masks) is the
optimum under the hiding constraint. A method left with a sensitive support at or above σ under the hiding constraint
gets the status "not hidden at the hiding gap".

**Checks.** CUT-HIDE is at |R|* under the hiding constraint on every instance (an instance where it is not stops the
analysis); every row has HF = 0 under the gap of the run.

**Reported, descriptive, no test**, per scope, hiding constraint and method, on the instances of lot A: the median and
quartiles of |R| under the hiding constraint over |R| of the same method in SC3; the median change of Lost_rel against
SC3; the table of pairs (|R|, Lost) of CUT-HIDE against each baseline under the same hiding constraint.

**Unchanged:** all of sections 1–22 and 23.1–23.8.

### 23.11 Lot B extended: the divisor of tau beyond 8 (decision of the author, 2026-11-19, before any run of generation 8)

**Why.** In lot B (section 23.2), the divisor d of tau = max(1, m_Q / d) at 2 raised Lost and at 8 lowered it against the
default 4, with |R| unchanged everywhere. A probe on the development machine, on 37 of the 54 cells of lot B
(`doc` folder of the project, not in this repository), gave a minimum between d = 8 and d = 16 and a worse Lost for
tau = 1. The probe decides nothing: this section fixes what the measuring machine runs and what is reported.

**The method does not change.** CUT-HIDE keeps d = 4 in every hypothesis of sections 12–23. This lot is descriptive; no
value of d is chosen from it.

**Runs.** `g8-sens-tau`: the 54 cells of `sc3-s1`, scenario `SC3SENS`, methods `cut-hide-rw-ls@tau16`,
`cut-hide-rw-ls@tau64`, `cut-hide-rw-ls@tau1000000000` (d = 10^9 gives tau = 1 for every margin below 10^9), epsilon 0.5,
closure rule necessary. The rows at d = 2, 4 and 8 are those of lot B.

**Checks.** |R| equals that of d = 4 on every instance (a difference stops the analysis).

**Reported, descriptive, no test**, per scope, on the instances of lot A, for d = 2, 4, 8, 16, 64 and tau = 1: the total
Lost, the median and quartiles of Lost_rel, and the number of instances with fewer and with more lost patterns than at
d = 4.

**Expected from the probe, written before the run:** in both scopes, the total Lost at d = 16 is at most that at d = 4, and
the total Lost at tau = 1 is at least that at d = 8. If the measuring machine contradicts either, that is the result.

**Unchanged:** all of sections 1–22 and 23.1–23.10.


## 24. Addendum of 2026-12-05 — generation 9: the revision experiments, grouped by objective (written while generation 9 runs, before any of its files was read)

**Status.** The environment lock of generation 9 was written on the measuring machine at 2026-12-05 07:58 and its first
cell finished at 07:58:37. When this section was committed, no file of generation 9 had been fetched to or read on the
development machine (the campaign branch `campaign-admin-pc-g9` was not fetched). Probes on the development machine were
read before: two EXPOSE and one EXPOSEX file (`results-probe/EXPOSE*_20261204-*`, two cells), the ILPINST and ILPGAP probe
files of 2026-12-04 and 2026-12-05, and a Zipf probe of the repetition ratio (outside the repository). They decide
nothing below. The analyses on files that existed before 2026-12-04 (the dominance analysis and the leave-one-dataset-out
analysis of 24.4) are fixed **after** those results had been read, and are reported with that status.

**Groups.** Each quantity is tested and reported in exactly one group; another group may use it as an axis of a figure
only. The assignment of every number and table is `config/experiment_groups.tsv`, checked by `tools/check_groups.py`.
Correctness is a set of checks with no research question; a failed check stops the analysis it guards.

**Batches of generation 9** (`tools/campaign.py`): `g9-steps-s1`, `-s10`, `-new`, `g9-steps-seq1`, `g9-syn` (SC6STEPS,
SC6SYN; machine-dependent); `g9-expose-s1`, `-s5`, `-s10`, `-s20`, `-new`, `-medical` (EXPOSE, EXPOSEX); `g9-gaps-g`, `-2x`,
`-4x`, `-inf` (SC3GAPS, SC3GAPSX); `g9-seq1-s1`, `-s5`, `-new` (SC4Z); `g9-ilpinst` (ILPINST, ILPINSTM); `g9-ilpgap`
(ILPGAP: every shape solved, 600 s per instance, k > 0 solved only after a proven optimum at k = 0; decision of the
author, 2026-12-05).

### 24.1 Correctness (checks)

- EXPOSEX: every row of a published method with an empty status has `still_seq_frequent` = 0 (the method hides by its own
  count, as published).
- EXPOSE: on every row, `sup_no_after` ≤ `sup_no_after_gplus1` ≤ `sup_no_after_2gplus` ≤ `sup_no_after_inf`.
- SC3GAPSX: a sensitive pattern hidden under [g⁻, G] has support below σ under every constraint of the grid contained in
  [g⁻, G]; the number of comparisons is reported with the number of violations.
- SC3GAPS and SC4Z: Ghost = 0 and HF = 0 on every method row (masks kept).
- ILPGAP: support mismatches 0 and method Lost mismatches 0; at k = 0, agreement with the exhaustive search on every
  instance where both finished; every proven-optimal solution re-evaluated by the maximum-flow evaluator, hidden, with
  Lost equal to the objective.
- Excluded instances (time limit, method failure) are counted per batch and method and reported.

### 24.2 Group 1 — exposure (descriptive, no test)

From EXPOSE (the methods of the literature as published: `hha-original`, `dbsh-original`, `sbsh-original-r1`,
`sbsh-original-rmax`), per method, scope and size of 𝒮:

- the share of sensitive patterns exposed (sup_NO after masking ≥ σ under the declared gap), with a 95% percentile
  bootstrap interval (instances resampled within datasets, 10,000 resamples, seed 2026);
- the threshold curve: the share with sup_NO after masking ≥ c·σ, c ∈ {1, 1.25, 1.5, 2, 3, 4};
- the amplification sup_NO / sup_seq of each sensitive pattern on the original database (rows of method `none`): median
  and quartiles per dataset and scope;
- the share exposed under the recipient's wider gaps G = g⁺ + 1, 2g⁺, ∞, for the published methods (EXPOSE) and, from
  lot F (section 23.6), for the adapted methods and CUT-HIDE;
- from SC3GAPSX, the share of sensitive patterns at or above σ once the masked events are deleted instead of masked,
  under the gap of the run and under G;
- the scenario on the Foursquare check-ins (`g9-expose-medical`): every pattern of F_σ with item 75 or 141, the number
  exposed by each published method at g⁺ = 1 and 3.

### 24.3 Group 2 — number of masks (descriptive for the new lots)

The mask parts of H3, H4a, H5a and H6, the ratio to LB_U and the exact optimum on small instances are unchanged
(sections 2–23). New, descriptive:

- SC3GAPS: per method, scope and G ∈ {2g⁺, 4g⁺, ∞}, the median and quartiles of |R| under [g⁻, G] over |R| under the
  declared gap (`g9-gaps-g` is the control);
- SC4Z: per scope and size of 𝒮, |R| of FPH, DBPH, SSPH against CUT-HIDE: instances with fewer, the same and more masks;
- ILPGAP: on instances with several sensitive patterns where min |R| is proven optimal, |R| of every method over the
  optimum (median, maximum, share at the optimum); the number of instances where min |R| is not proven optimal.

### 24.4 Group 3 — Lost

- **Main analysis (status: fixed after the results of SC3 had been read).** For every baseline b and every instance of
  SC3 (main group, both scopes, every size of 𝒮), the pair (|R|, Lost) of CUT-HIDE against that of b: CUT-HIDE
  dominates (no worse on both, better on one), is dominated, equal, or incomparable. Counts per scope and size. The
  equal-mask tests of H2, H2-R, H4b, H4b-R stay as they are and are reported as the secondary analysis.
- **Per dataset and leave one dataset out (status: fixed after the results had been read).** For H2, H2-R, H4b, H4b-R
  and lot D: the share of instances entering each test and the effect per dataset; then each test again with one dataset
  left out, reporting the range of the Holm-adjusted p-values and whether any verdict changes.
- **SC4Z, tested.** For each of FPH, DBPH, SSPH and SSPH-watched, d = Lost_rel(b) − Lost_rel(CUT-HIDE) on every instance;
  non-inferiority of CUT-HIDE as lot D (δ_L = 0.02, one-sided Wilcoxon signed-rank with Pratt's zeros on d + δ_L,
  α = 0.05, Holm over the four keys), per scope, sizes pooled, the datasets added in the revision reported apart; with the
  dominance table above.
- **SC3GAPS, descriptive.** Lost under the gap of the run and Lost under [g⁻, G], per method and G; the pairs (|R|, Lost)
  of CUT-HIDE against each baseline under the same G.
- **ILPGAP, descriptive.** On instances where the least Lost at |R|* is proven optimal: Lost of each method minus the
  optimum (distribution, share at the optimum); the least Lost at |R|* + 1 and |R|* + 2 on the instances where those
  solves are proven optimal, and the number not solved by the rule of k > 0.
- **Case on the sepsis log, descriptive.** The sensitive set: the first set drawn (stratum order) of the sepsis cell of
  `sc3-s5` at the smallest σ of that dataset. Listed: the sensitive patterns, and the patterns of F_σ lost by CUT-HIDE and
  by each baseline. The set is fixed by this rule, not by its result.

### 24.5 Group 4 — cost (descriptive)

- SC6STEPS: per method and step, the median wall time over the repetitions; the share of each step in the time of
  CUT-HIDE; peak heap (sampled lower bound and pool upper bound); for the local-search caps 0, 5, 10, 25, 50, time against
  Lost (Lost as an axis only, its comparison stays in group 3).
- SC6SYN: time and peak heap against each swept parameter, one at a time; whether the σ rule holds at each point.
- ILPGAP: the solver time per shape; the number of instances stopped by the 600 s limit.

### 24.6 Not part of generation 9

A sweep of the repetition ratio on a fixed database (the Zipf exponent does not control the repetition ratio under the
σ rule: probe of 2026-12-04), random masking as a baseline, and Ghost after deleting the masked events. If any of these is
run later it gets a section of its own before its run.

**Unchanged:** all of sections 1–23.

## 25. Addendum of 2026-12-05 — Ghost after deleting the masked events (lot SC5, after generation 9)

**Decision.** The author decided on 2026-12-05 to measure Ghost after deletion (item of 24.6). This section is written
before any cell of the lot runs on the measuring machine.

**What was seen before this section.** To check the implementation, one cell was run on the development machine
(sepsis, g = [0, 3], σ = 300, 5 sensitive sets of one pattern instead of 20, the six methods below; probe file outside the
repository). Its numbers were read: after deletion, CUT-HIDE had hiding failure 1 on 4 of the 5 sets, Ghost from 0 to 5
and Lost from 0 to 11; the baselines had Ghost from 0 to 23. Nothing below was chosen from them, and they are not
reported.

**Implementation.** `Sc5DeletionGhosts` runs the comparison of SC3 with the options of the cell and, per method and
sensitive set, deletes the masked events (the sequences close up), mines F_σ again on the result under the gap of the
run, and writes `SC5DEL`: hiding failure, Lost and Ghost of the deleted database next to hiding failure and Lost of the
masked one. Checked by `DeletionGhostTest` (a hand-worked example and 120 random databases against the definition; three
planted faults, each caught).

**Cells (batch `g10-del`).** The 54 cells of `g9-gaps-g` with the same options except `hideGmax`: the cells of `sc3-s1`,
one sensitive pattern, 20 sets per cell where the pool allows, methods CUT-HIDE (greedy and adaptive weight with local
search), HHA, DBSH, SBSH-r1, SBSH-rmax, ε = 0.5, the time limit 1,800 s per method and set, closure `necessary`. The
quantities do not depend on the machine.

**Correctness (checks).**
- `hf_masked` = 0 on every row with an empty status.
- The main file of SC5 equals the main file of the `g9-gaps-g` cell with the same options, row for row, on every column
  but the run header (the same draws and the same method runs).
- For every (cell, set, method), `hf_deleted` equals the share of sensitive patterns whose support after deletion under
  the gap of the run, in SC3GAPSX of the same `g9-gaps-g` cell, is at least σ (two implementations of the deletion).
- The number of comparisons is reported with every check; rows with status OT or OOM are excluded and counted per
  method and dataset.

**Group 3 — Lost (descriptive, no test).** Per method, scope (distinct, repeated) and g⁺:
- the share of instances with Ghost > 0 after deletion, and the median, upper quartile and maximum of Ghost and of
  Ghost / |F_σ(D)|;
- Lost after deletion against Lost with the masks kept: instances with more, equal and fewer lost patterns.

Ghost with the masks kept is zero by construction (P5(a)) and is part of the correctness checks, not a result. The share
of sensitive patterns frequent again after deletion is reported in group 1 from SC3GAPSX (24.2); SC5 is not a second
source for it.

**Unchanged:** all of sections 1–24.

## 26. Addendum of 2026-12-05 — the repetition ratio swept on one fixed database (lot g10-rep, after generation 9)

**Decision.** The author decided on 2026-12-05 to sweep the repetition ratio on a fixed database (item of 24.6). The
Zipf exponent does not control it (probe of 2026-12-04), so the sweep uses a generator that plants it. This section is
written before any masking method has run on the generated data.

**What was seen before this section.** Properties of the generated data only (development machine, outside the
repository): for the parameters below, at g⁺ = 1 and 3 and c = 1, 2, 3, 4, 6, all ten planted patterns are in F_σ; their
measured repetition ratio 1 − sup_seq / sup_NO equals 1 − 1/c for every pattern; |F_σ| moves by at most 2% (g⁺ = 1,
1,789 to 1,818 patterns) and 6% (g⁺ = 3, 7,176 to 7,570) across c. No masking method was run on these databases.

**Data (generated, declared as such).** `PlantedGenerator` (`planted-N2000-L60-I200-s1.0-K10-f0.03-c{c}`): the Zipf
background of `zipf-N2000-L60-I200-s1.0`; ten patterns of three distinct items of middle Zipf rank, each planted in its own
fixed set of 60 sequences (30% of the sequences hold one planted pattern); in each such sequence the pattern is written c
times, as consecutive events, in c disjoint segments. Only c changes between the five databases. Checked by
`PlantedGeneratorTest` (exactly c copies per planted sequence, the same sequences and patterns at every c, untouched
sequences equal to the background; three planted faults, each caught). The role of these databases is to isolate the
repetition ratio; they are not evidence of performance on real data, and the paper says so.

**Cells (batch `g10-rep`, 20 cells).** c ∈ {1, 2, 3, 4, 6} × g⁺ ∈ {1, 3}, g⁻ = 0, σ = 40, l_max = 4, distinct items, one
sensitive pattern per set drawn from the planted patterns only (`--sensitivePool=planted`; ten sets per cell, each
planted pattern once), closure `necessary`, time limit 1,800 s per method and set. Per cell, EXPOSE with the published
methods (HHA, DBSH, SBSH-r1, SBSH-rmax as written) and the comparison of SC3 with CUT-HIDE (greedy and adaptive weight
with local search), adapted HHA, DBSH, SBSH-r1, SBSH-rmax, ε = 0.5. The quantities do not depend on the machine.

**Correctness (checks).**
- On the original databases, every sensitive pattern has sup_NO / sup_seq = c (rows of method `none` of EXPOSE).
- At c = 1, sup_NO = sup_seq for the planted patterns, so a published method that hides by its own count leaves every
  sensitive pattern below σ: the exposure share is 0 at c = 1. A non-zero share there is a failed check, not a result.
- HF = 0 and Ghost = 0 on every SC3 row with an empty status; EXPOSEX `still_seq_frequent` = 0 as in 24.1.
- Ten sets drawn per cell; rows with status OT or OOM excluded and counted.

**Group 1 — exposure (descriptive).** Per published method, g⁺ and c: the share of the ten sensitive patterns with sup_NO
after masking ≥ σ, and the threshold curve at c′·σ, c′ ∈ {1, 1.25, 1.5, 2, 3, 4}, as in 24.2. Reported as a curve over
the measured repetition ratio. Expectation stated before the run: the share does not decrease as c grows.

**Group 2 — number of masks (descriptive).** Per method, g⁺ and c: median and range of |R| / |R|* over the ten sets.
Expectation: CUT-HIDE at |R|* at every c (one pattern of distinct items), and the ratio of each adapted method not
decreasing as c grows.

**Group 3 — Lost (descriptive).** Per baseline, g⁺ and c: Lost_rel(baseline) − Lost_rel(CUT-HIDE), median and range, and
the dominance counts of 24.4 (CUT-HIDE dominates, is dominated, equal, incomparable). Expectation: the difference does not
decrease as c grows.

The expectations are reported as met or not met per method and g⁺, with the numbers; with ten sets per cell no test is
run.

**Unchanged:** all of sections 1–25.

## 27. Addendum of 2026-12-06 — the weight step of CUT-HIDE restricted to the sequences that hold the sensitive pattern (lot g10-steps, after generation 9)

**What was seen before this section.** On 2026-12-06 the timed files of generation 9 then on the campaign branch were
fetched to the development machine and read: 108 SC6STEPS files of `g9-steps-s1`, `g9-steps-s10` and `g9-steps-new`
(the first 21 of its 28 cells). The share of each step in the time of CUT-HIDE was computed from them, and
`tools/holder_share.py` measured, per sensitive set with one pattern (333 sets), the share of the events held by the
sequences that contain an occurrence of the sensitive pattern. The decision below follows from those two numbers; they
are disclosed here and are not results of this lot.

**What changed in the code.** Two changes, neither of which changes an output:
- `CutHide` computes the position weights only in the sequences that hold an occurrence of the sensitive pattern. A mask
  goes only to a position of such an occurrence, so the weights of any other sequence are never read.
- `AdaptiveCutHide` reads the weights of iteration 0 off the vital positions it indexes anyway (every watched pattern,
  in every sequence that holds the sensitive pattern; B_eps is a subset of the watched patterns), summed in the order of
  B_eps, instead of computing them in a pass of their own.
The reference computation stays available (`--weights=every` of SC6STEPS and SC6SYN). Checks:
- `WeightRestrictionTest`: 150 random databases for CUT-HIDE (both curve types and the Pareto front) and 120 for the
  adaptive weight (60 with local search), each with a sequence that does not hold the sensitive pattern. The masked
  positions, the Pareto vertices, Lost per iteration and the chosen iteration are equal, element by element. The weights
  decide the solution in 116 and 92 of them (it differs from the uniform-weight one), so the comparison is not empty.
  Three planted faults (a holding sequence skipped, the first or the last pattern of B_eps left out) are each caught.
- SC3 on real cells with the code before (commit cab06c2b) and after the change, compared row by row with
  `tools/compare_invariant.py`: sepsis σ = 300, road_fines σ = 100 and msnbc σ = 5000, g = [0, 1], repeated items,
  20 sets, CUT-HIDE greedy, adaptive weight, adaptive weight with local search: 60 of 60 rows identical in each. The six
  files are in `results-probe/` (stamp cab06c2bb665 for the code before, cab06c2bb665-dirty for the code after).

**Consequence.** The timed rows of CUT-HIDE with one sensitive pattern in generation 9 measure the earlier code.
Several sensitive patterns go through the greedy for several patterns, which is unchanged, so the rows of
`g9-steps-s10` and the cells of `g9-syn` with more than one sensitive pattern stay. Every count of generation 9 (masks,
Lost, and every machine-independent file) stays.

**Cells (batch `g10-steps`, 125 cells).** Every timed cell of generation 9 with one sensitive pattern, with its options
as there and `--weights=holders` added: the 54 cells of `g9-steps-s1`, the 16 cells of `g9-steps-new` with one sensitive
pattern, the 54 cells of `g9-steps-seq1` (HIDE-SEQ with r = 1) and the one cell of `g9-syn` with one sensitive pattern.
Each cell runs again whole, every method included, so that the methods compared in a cell are timed in one session; the
other methods take a small part of the time of a cell. Runs first in generation 10, before the machine-independent lots.

**Correctness (checks).** `tools/compare_step_counts.py`: on every set and method, mask_count and lost of the g10-steps
rows equal those of the generation 9 rows of the same cell, exactly; the number of keys compared is reported.

**Group 4 — cost (descriptive).** The analyses of 24.5 for one sensitive pattern read the g10-steps files; for several
sensitive patterns they read generation 9. Expectation stated before the run: the share of the weight step in the time
of CUT-HIDE falls most where the sequences that hold the sensitive pattern carry a small share of the events. From the
step shares and holder shares of generation 9, under the assumption that the weight step costs in proportion to the
events it visits, the time of CUT-HIDE with the adaptive weight and local search falls by a factor of about 1.2 at the
median over the sets, about 4.8 on road_fines, 3.1 on hospital_billing and 1.0 on the genome (dna). The second change
saves more where the index is large. Reported as met or not, per dataset, with the numbers; the comparison with
generation 9 crosses two sessions and is descriptive only.

**Unchanged:** all of sections 1–26.

## 28. Addendum of 2026-12-06 — the index of CUT-HIDE restricted to patterns that can weigh on a maskable position; every timed cell measured again (lots g10-steps and g10-sc6)

**What was seen before this section.** Besides what section 27 lists: the interleaved probes of
`results-probe/weight-step-ab-20261206/` (development machine, method time of SC3 on road_fines, hospital_billing, msnbc,
bible and dna_mt745584) and round 1 of an interleaved probe of the code of section 27 against the code below on seven
datasets (road_fines, hospital_billing, msnbc, bible, sepsis, protein_sdb1, bpi2013). No file of generation 9 or 10
was read for this section beyond those of section 27.

**What changed in the code** (commit 029dcccf). Two shortcuts, neither of which changes an output:
- A band pattern (CUT-HIDE) or a watched pattern (the index of the adaptive weight) that shares no item with a
  sensitive pattern is left out. Its vital positions carry its own items, and a mask goes only to a position carrying an
  item of a sensitive pattern; masking replaces an event without moving the others, so such a pattern never loses
  support and the weights it would add are never read. Band patterns with a zero factor are left out as well, as the
  weight sum skips them anyway.
- In each sequence, the patterns that do not occur there are found over a trie of their prefixes (`PrefixTrie`): the
  positions that end a path of a prefix are the same for every pattern starting with that prefix, and once they are
  empty the whole subtree is skipped. A pattern that does not occur has no vital position.
The remaining patterns are added in their original order, so every weight that is read is the same double. The
references stay available (`CutHide.withFullBand`, `AdaptiveCutHide.withFullIndex`). Checks, `BandFilterTest`:
- the trie against sup_NO on 400 random sequences (half of them partly masked): 2 990 patterns that occur and 5 042
  that do not, all agreeing;
- CUT-HIDE with one sensitive pattern on 150 random databases (both curve types and the Pareto front), with two
  sensitive patterns on 160 (HIDE-DB and HIDE-SEQ), and the adaptive weight on 120 (60 with local search): masked
  positions, Pareto vertices, Lost per iteration and the chosen iteration equal, element by element. A band pattern
  sharing no item with the sensitive set occurs in 131 and 100 of the CUT-HIDE instances, a kept band pattern absent from
  some sequence in 148 and 160, a watched pattern sharing no item with P in 120 adaptive instances, so the comparisons
  are not empty;
- five planted faults (the item filter inverted in CUT-HIDE and in the adaptive index, the last kept pattern dropped,
  the gap test of the trie off by one, the trie stopping one level early) are each caught.

**Consequence.** Unlike the changes of section 27, these also change the work of CUT-HIDE with several sensitive
patterns (the greedy reads the position weights of the band). So every timed row of CUT-HIDE measured so far describes
earlier code: all timed cells of generation 9 and the SC6 cells of generations 4 and 8. Every count (masks, Lost, the
counts of SC6, and every machine-independent file) stays. The run of generation 9 was stopped during `g9-steps-seq1`
(4 of its 54 cells done); `g9-steps-seq1` and `g9-syn` are not run in generation 9 any more.

**Cells.** This section replaces the cell list of section 27:
- `g10-steps`, 180 cells: every cell of `g9-steps-s1` (54), `g9-steps-s10` (27), `g9-steps-new` (28), `g9-steps-seq1`
  (54) and `g9-syn` (17), with options as there and `--weights=holders` added;
- `g10-sc6`, 81 cells: the cells of `g4-sc6` (SC6, closure necessary), options as there.
Each cell runs again whole, every method included, so that the methods compared in a cell are timed in one session.
The superseded files moved to `results/superseded/g10-cut-hide-retimed/` (275 result files and one report). Order on
the measuring machine: `g10-steps`, `g10-sc6`; then the machine-independent lots of generation 9 still to run, on the
code of generation 9; then `g10-rep` and `g10-del`.

**Expectation stated before the run** (descriptive, as in section 27): CUT-HIDE is faster than in the superseded files on
every dataset, most on datasets where few band and watched patterns share an item with the sensitive pattern or occur in
the sequences that hold it (in the probe: protein_sdb1 and bpi2013), least on datasets whose sequences hold most of the
alphabet. The comparison with the superseded files crosses sessions and code and is descriptive only; the comparisons of
methods use the g10 files alone.

**Correctness (checks).** `tools/compare_step_counts.py` on every g10-steps file against the superseded g9 file of the
same cell, and the same comparison for the count columns of the g10-sc6 files (the SC6 reader of that tool is written
before any g10-sc6 file is read): mask counts and Lost equal on every key; the
number of keys compared is reported, and a cell of g9-steps-seq1 or g9-syn with no superseded file is compared against
nothing and said so.

**Unchanged:** all of sections 1–26; section 27 except its cell list and its statement that several sensitive patterns
are unaffected.

## 29. Addendum of 2026-12-15 — batch g9-gaps-inf dropped (decision of the author, before its results were read)

**What changes.** Batch `g9-gaps-inf` (SC3GAPS and SC3GAPSX, every method hiding under [g⁻, ∞]) is not run. It was
stopped on the measuring machine after 2 of its 54 cells; the files of those 2 cells are not read by any analysis. Of
these cells only the running time printed on the status channel was seen, no result column.

**Why.** No reviewer comment and no related work asks for hiding under an unbounded gap. The recipient's unbounded gap is
still measured where the reviewers asked for it: EXPOSE reports the support after masking under G = ∞
(`sup_no_after_inf`, section 24.2). Hiding under [g⁻, ∞], with |R| and Lost under the gap of the run, is already reported
from `g8-wide-inf` (SC3WIDE, the same 54 cells of `sc3-s1`, section 23.10). The batch cost several hours per cell on the
protein datasets at gap [0, 3] in `g9-gaps-4x`, and grows with G.

**Sections changed.**
- 24.1: the monotone check of SC3GAPSX runs over the batches `g9-gaps-2x` and `g9-gaps-4x`.
- 24.2: the share frequent again after deletion (SC3GAPSX) is reported for G = 2g⁺ and 4g⁺.
- 24.3: SC3GAPS is reported for G ∈ {2g⁺, 4g⁺}; `g9-gaps-g` stays the control.
- 24.4: SC3GAPS, descriptive, for G ∈ {2g⁺, 4g⁺}.

**Unchanged:** all of sections 1–28 apart from the lists above; the batch definition in `tools/campaign.py` stays, so
the files already written can still be traced.

## 30. Addendum of 2026-12-18 — ssph-watched left out of batches g9-seq1-s5 and g9-seq1-new (decision of the author)

**What changes.** The cells of `g9-seq1-s5` and `g9-seq1-new` (SC4Z) run CUT-HIDE (`cut-hide-rw-ls`, `cut-hide`) and FPH,
DBPH, SSPH of Zhao et al. (2025); they no longer run `ssph-watched`. `g9-seq1-s1` keeps all six methods. The change is
in `tools/campaign.py` only: the measured code (`src`, `pom.xml`, bound by the lock of generation 9) is unchanged. The
cells of `g9-seq1-s5` finished before the change ran `ssph-watched` as well; a file that ran every method a cell asks for
counts as that cell, and its rows of `ssph-watched` are not read by any analysis. Of those rows only the running time
and the status (8 of 14 sets at the 1800 s limit on msnbc [0,1], sigma = 5000) were seen, no result column.

**Why.** `ssph-watched` is not an algorithm of Zhao et al.: it runs SSPH with the utility model of this paper, to
separate the effect of SSPH's selection rule from that of its utility model. No reviewer comment asks for it; the
reviewers ask for FPH, DBPH and SSPH. It took 51.2 of the 57.3 hours of `g9-seq1-s1` (89%; the other five methods 4.7
hours), and reached the 1800 s limit on 45 of its 853 sets there. With five sensitive patterns it ran about 4.5 times
longer per cell, which put `g9-seq1-s5` at several days. The comparison with five sensitive patterns itself stays: Zhao
et al. vary the number of sensitive patterns, and with more than one pattern CUT-HIDE has no minimality guarantee.

**Sections changed.**
- 24.3: SC4Z, |R| of FPH, DBPH, SSPH against CUT-HIDE per scope and size of 𝒮, as before; `ssph-watched` is not part of
  that list.
- 24.4: SC4Z, tested. FPH, DBPH and SSPH as before (every instance, sizes pooled, the datasets added in the revision
  reported apart). The test of `ssph-watched` uses the instances of `g9-seq1-s1` only (|𝒮| = 1, the datasets of the main
  comparison). Holm stays over the four keys.

**Unchanged:** all of sections 1–29 apart from the lists above; the definitions of both batches stay traceable in the
history of `tools/campaign.py`.

## 31. Addendum of 2026-12-19 — the time limit applied to SSPH at analysis time (decision of the author)

**What was found.** The limit of section 14 point 3 is checked cooperatively (`hidenosp.util.Deadline`): a method is
stopped only when it reaches a check. The checks sit in the Nettree, the max flow, the exact programs, the local search
and the indexes. FPH, DBPH and SSPH of `hidenosp.baseline.Zhao2025` reach none of them, apart from `ssph-watched`, which
builds Nettrees. So SSPH was never stopped at 1,800 s. Of the 98 SC4Z cell logs on branch `campaign-admin-pc-g9` read on
2026-12-19 (9,232 method-set lines), SSPH ran past 1,800 s on 4 sets, all in one cell of `g9-seq1-new`
(hospital_billing, gap [0,1], sigma = 600, distinct patterns, |𝒮| = 1; 4,496.5, 2,429.1, 3,673.8 and 3,849.8 s), and
those rows carry an empty status. FPH and DBPH took at most 0.3 s on any set; no CUT-HIDE line passed 1,800 s.

**Correction of 2026-12-21.** The count above is incomplete: the scan of 2026-12-19 saw only 183 sets of `g9-seq1-new`.
Read again on 2026-12-21, the 112 SC4Z cell logs on branch `campaign-admin-pc-g9` hold 6,680 FPH, DBPH and SSPH
method-set lines. SSPH ran past 1,800 s on 15 of the 451 sets of `g9-seq1-new`, in 6 cells, all with distinct patterns:
hospital_billing gap [0,1] |𝒮| = 1 (4 sets) and |𝒮| = 5 (4 sets, up to 24,436.6 s), hospital_billing gap [0,3] |𝒮| = 1
(2), bpi2017 gap [0,1] |𝒮| = 1 (2), road_fines gap [0,1] |𝒮| = 1 (2) and road_fines gap [0,3] |𝒮| = 1 (1). It did so on
0 of 853 sets of `g9-seq1-s1` and 0 of 642 of `g9-seq1-s5`. FPH and DBPH took at most 0.3 s on any set; CUT-HIDE took at
most 162.1 s. The rule below applies to every row and is unchanged.

**What changes.** The measured code stays as locked for generation 9. In every SC4Z analysis, a row of FPH, DBPH or SSPH
whose time in the cell log exceeds the limit of the run (`timeLimit` of the file's options line) is treated as `OT`:
its result columns are not read, and it is handled as section 5 and section 14 point 3 say (drop the pair, count,
report). The time is the one the log prints for that method and set: `Sc3MainComparison` takes it from calling the
method until it returns, before the solution is evaluated, which is the span section 14 point 3 limits. The analysis
refuses a file whose cell log is missing, or whose log lacks a time for a row it would read.

**Why.** Every method is held to the same limit. Keeping these rows would give SSPH time no other method is allowed.

**Unchanged:** all of sections 1–30.

## 32. Addendum of 2026-12-21 — time-limit checks in FPH, DBPH and SSPH; the unfinished cells of g9-seq1-new move to generation 11 (decision of the author)

**What was found after section 31.** With five sensitive patterns the cost of SSPH past the limit grew: the cell
hospital_billing, gap [0,1], sigma = 600, distinct patterns, |𝒮| = 5, took 91,752 s, of which SSPH took 91,506 s, and
four of its sets 22,529, 19,091, 24,165 and 24,437 s. Section 31 drops exactly those rows, so the machine spent the
time on rows no analysis reads. Five such cells of `g9-seq1-new` were left.

**What changes.**
- `hidenosp.baseline.Zhao2025` calls `Deadline.check()` once per sequence while FPH scans, the matching sets are built
  and DBPH masks, at each step of the greedy loops of DBPH and SSPH, and while SSPH builds and updates its deviation
  metric. No other class changes. A check only throws once the limit is over, so a run that finishes masks the same
  positions.
- Batch `g11-seq1-new` of generation 11 is `g9-seq1-new` cell for cell. A cell with a complete result file of the
  machine from generation 9 is done, so only the cells generation 9 had not finished run, on the code of generation 9
  (tree `15f73a91`) with the checks above. Its lock follows the lock of generation 10 (same machine, host name and JDK);
  the code it runs descends from generation 9, not 10, so CUT-HIDE in these cells is the CUT-HIDE of the other 24
  cells. `g9-seq1-new` runs no further cell.
- Over the limit, a row of FPH, DBPH or SSPH now carries `status = OT` in the file, as every other method does. Section
  31 still applies to the cells of generation 9, which have no such status.

**Evidence that nothing else moves (2026-12-21, development machine, probe).**
- Compiled without debug information, 134 of 136 classes are identical byte for byte; the two that differ are
  `Zhao2025` and `Zhao2025$Substrings`, the two classes edited.
- Two SC4Z cells run with the old and the new code (protein_sdb1 and foursquare_nyc, gap [0,3], sigma = 400, distinct
  patterns, |𝒮| = 5, the five methods, limit 1,800 s): result rows identical, 100 rows each, 20 of them SSPH.
- With a limit of 0.02 s on the protein cell, the old code let SSPH run past the limit on 10 of 20 sets with an empty
  status; the new code gives `OT` on 20 of 20.
- A unit test fails when the checks are missing: on the old code (FPH reaches no check), with the checks of the SSPH
  model removed, and with the checks of the SSPH greedy loop removed.

**Unchanged:** all of sections 1–31.

## 33. Addendum of 2026-12-23 — a time limit of 600 s on the exhaustive search of ILPINST; ILPINST and ILPGAP move to generation 12 (decision of the author)

**What was found.** Cell 27 of `g9-ilpinst` (dna_mt745584, gap [0,3], sigma = 2,500, repeated items) ran for more than
21 hours on the measuring machine without finishing, while cells 1–26 took 13 to 2,910 s. A probe of the same cell on the
development machine placed every stack sample (10 of 10, over 18 minutes) inside the exhaustive search
(`IlpExact.search`). That search has no time limit: it is bounded only by 64 candidate positions, 12 masks and 20,000
optimal sets.

**What changes.**
- `hidenosp.exp.IlpInstances` takes `--exactTimeLimit` (seconds; 0, the default, means none). The exhaustive search of
  one instance runs under `Deadline.within` and stops at the checks already placed in building a Nettree and in each
  phase of a max flow. An instance stopped there keeps its row: the exact columns are empty and `exact_status` reads
  `time limit: stopped after 600.0 s`. The methods run on it as before, so no ILPINSTM row depends on the limit. No
  other class changes.
- 600 s is the limit per instance that ILPGAP already gives the integer program. The limit is wall-clock time, so which
  instances stop depends on the machine; the count is reported for the measuring machine. In the analysis an instance
  stopped at the limit has no exhaustive optimum and is counted apart, as a refused instance is; ILPGAP still solves it.
- Generation 12. Batch `g12-ilpinst` is `g9-ilpinst` cell for cell plus `exactTimeLimit=600`; batch `g12-ilpgap` is
  `g9-ilpgap` cell for cell plus the same option, and solves the instances of the `g12-ilpinst` cell with the same
  options. The option is part of the cell, so all 54 cells run, the 26 finished in generation 9 included, and every
  ILPINST row comes from one code. The files of generation 9 for cells 1–26 stay in the repository and are compared row
  by row with those of generation 12 at analysis time. `g9-ilpinst` and `g9-ilpgap` run no further cell. The lock of
  generation 12 follows the lock of generation 11 (same machine, host name and JDK); the code is that of generation 11
  with the change above.

**Evidence that nothing else moves (2026-12-23, development machine, probe).**
- Compiled without debug information, 135 of 136 classes are identical byte for byte to generation 11; the one that
  differs is `IlpInstances`, the class edited.
- Cell 21 (dna_mt745584, gap [0,3], sigma = 2,500, distinct items): 144 instance rows and 1,008 method rows are the same
  with the old code, with the new code under a limit of 600 s, and in the file of the measuring machine from generation
  9 (the dataset path aside).
- Cell 27 under a limit of 30 s finishes: 180 instances, 21 solved, 150 refused, 9 stopped at the limit, all nine with
  five sensitive patterns. Its first 83 rows equal the 83 rows the run without a limit had written.
- A unit test fails when the limit is not caught, when it is ignored, when the methods are put under it, and when a
  stopped search is reported as refused.

**Unchanged:** all of sections 1–32.

## 34. Addendum of 2026-12-29 — batch g10-sc6 dropped; the timing table is read from g10-steps (decision of the author, before any of its cells ran)

**What changes.** Batch `g10-sc6` (SC6, 81 cells, section 28) is not run. None of its cells had started when this was
decided. The running times of the paper are read from the SC6STEPS files of `g10-steps`.

**Why.** The batch repeats measurements that `g10-steps` already holds, on the same machine, JDK, heap and code. Section 28
registered both batches because the code change had superseded the files of both; that one covers the other was not
checked then. It is checked now (`results-probe/timing-lot-overlap-20261229/`), against the superseded SC6 files, which
have the cells and sets of `g10-sc6`: all 81 cells and all 392 instances are in `g10-steps`, for the three CUT-HIDE
methods, HHA, DBSH and both SBSH, with equal |R| and Lost on 392 of 392 instances per method, and the mining of F_σ(D)
is timed in all 81 cells.

**What is no longer measured under the current code:** the running time of `occurrence` and `hha-stop`, and the index cost of
19.3 (build, incremental update, rebuild after each mask). The version of the paper submitted before the change of code
reports them (two rows of the timing table and one sentence); the revised version does not report a time for them. The
mask counts and Lost of `occurrence` and `hha-stop` come from SC3 and stay.

**How the times are measured.** As SC6STEPS measures them (24.5): one warm-up run, then three runs, of which the median is
reported; a full collection is requested before each run and the heap in use is sampled every 5 ms during it. The
total of a run is reported in the timing table, its steps in the breakdown. SC6 instead took the mean of at least three
repetitions, without heap sampling. For the methods whose code did not change, the median time per instance is 1.05 to 1.11
times as long under SC6STEPS as in the superseded SC6 files. Every method of a cell is measured under the same protocol in
one session, and methods are compared within `g10-steps` only.

**Sections changed.**
- 19.3, 20.1 and 22.6: their reported times come from `g10-steps`; no row of SC6 enters the paper.
- 28: the cell list is `g10-steps` alone; the check of the count columns of the g10-sc6 files falls away.

**What was seen before this section.** Times of `g10-steps`, among them those of the comparison above.

**Note of 2026-12-29, after the run.** The measuring machine was running an earlier command block that still listed the
batch, so 6 of its 81 cells ran before the run was stopped by hand. Their files are in
`results/superseded/g10-sc6-dropped/` and are not read; the decision above stands.

**Unchanged:** all of sections 1–33 apart from the lists above; the batch definition in `tools/campaign.py` stays.

## 35. Addendum of 2026-12-29 — under HIDE-SEQ with r = 1 and several sensitive patterns CUT-HIDE gives each sequence a set of masks of least size (decision of the author, before any official row of the new rule)

**What was found.** In the official five-pattern cells of SC4Z (HIDE-SEQ, r = 1; 48 cells, 910 instances with a row of both
methods) DBPH of Zhao et al. uses fewer masks than CUT-HIDE on 196 of 417 instances with distinct items and on 407 of 493
with repeated items. Two probes on the development machine looked for the cause
(`results-probe/seq-refine-20261229/`, hypotheses written there before each run).
- Deleting redundant masks inside each sequence after the greedy rule does not close the gap: on the 34 cells of
  `g9-seq1-s5` DBPH still uses fewer masks on 139 of 257 and 263 of 385 instances (before: 157 and 320). The hypothesis
  of that probe, at most 5 %, is refuted.
- The number of masks of the greedy rule is above the least possible number in many sequences. A search for the least
  number per sequence, run on eight of those cells, uses at most as many masks as DBPH on 143 of 143 sensitive sets.

**The object.** Under HIDE-SEQ the sequences are independent. With r = 1 a pattern P is hidden in a sequence S exactly
when sup_NO(P, S) = 0, that is, when no occurrence of P under the gap constraint is left in S. A set of positions is
therefore feasible for S exactly when it meets every occurrence of every sensitive pattern in S, and the least number of
masks of an instance is the sum over its sequences of the least size of such a set. For r >= 2 this does not hold (a
pattern may keep occurrences), and nothing changes there.

**What changes.**
- New class `hidenosp.hide.OccurrenceHittingSet`. For one sequence it lists the occurrences of the sensitive patterns
  (the source-to-sink paths of their Nettrees), sorted by last position, and searches for a set of positions that meets
  them all, of least size and, among those, of least total position weight (the weights CUT-HIDE gives the positions of
  the unmasked sequence, in multiples of 2^-20). The search branches on the positions of the first occurrence not yet
  met. A state is that occurrence together with the masks among the W positions that end at its last position, W being
  the largest span of an occurrence; what the rest of the sequence needs depends on the state alone, so a table keeps a
  lower bound per state, and there are at most n * 2^(W-1) states for a sequence of length n. A second bound counts
  occurrences that are not met and share no position. The search starts from a greedy set made minimal under inclusion.
- Two limits make the result independent of the machine: 200,000 nodes per run of the search (one run for the size, one
  for the weight) and 2,000,000 occurrences listed per sequence. A sequence whose search ends within the limit has a
  set of proven least size. Where the search stops at the limit, the greedy rule of CUT-HIDE (22.8) also runs on the
  sequence and the smaller of the two sets is kept, the searched one on a tie. Where the occurrences exceed the limit,
  the greedy rule runs alone. So no sequence gets more masks than under the earlier rule.
- `CutHideConfig` gains the component `minimumPerSequence`, on in the standard configuration; it acts only under
  HIDE-SEQ with r = 1 and at least two sensitive patterns. The method key `cut-hide` (and `cut-hide-rw-ls`, which is
  `cut-hide` with several patterns) therefore changes in exactly those cells. The new key `cut-hide-seq-greedy` is the
  earlier rule, kept to reproduce the earlier rows.
- The columns `certified_pairs` and `total_pairs` of a row of `cut-hide` in those cells count the sequences whose number
  of masks is proven least and the sequences that need a mask.
- Three more keys exist for analysis: `cut-hide-seq-greedy` (above), and `cut-hide-seq-n20k` and `cut-hide-seq-n2m`,
  which are `cut-hide` with 20,000 and 2,000,000 nodes per run in place of 200,000.

**Where the limits come from.** 200,000 nodes is the limit of the diagnostic search of the second probe, set before
that search had produced a number; 2,000,000 occurrences is far above what was counted in five of the probe cells (at
most 6,687 occurrences in one sequence). Neither was tuned on a result.

**What does not change.** HIDE-DB; HIDE-SEQ with r >= 2; HIDE-SEQ with one sensitive pattern; every baseline. Of the
official files, the 48 five-pattern files of SC4Z are the only ones whose rows of `cut-hide` and `cut-hide-rw-ls` come
from the changed routine: the other HIDE-SEQ files with r = 1 (70 of SC4Z, 54 of SC4LOST, 54 of SC6STEPS) have one
sensitive pattern, and SC4 and SC4R use r = 2 and r = 3. No timed row changes, and no number of the manuscript is read
from the 48 files yet.

**Evidence before the official run (2026-12-29, development machine).**
- Compiled without debug information, 138 of the 141 classes of the last commit are identical byte for byte; the three
  that differ are `CutHide`, `CutHideConfig` and `Sc3MainComparison`, the classes edited (`Sanitization`, where only a
  comment changed, is among the identical ones). `OccurrenceHittingSet` adds three class files.
- `OccurrenceHittingSetTest`: the search equals an exhaustive search over all subsets of positions on 1,500 random
  instances in number of masks and in weight (704 with two or more masks, 253 with an unbounded gap); a search stopped
  at 0 or 1 node still returns a feasible set that is minimal under inclusion; inside CUT-HIDE every sequence of 300
  random databases is at its exhaustive minimum and certified, r = 2 and one pattern give the same masks as before; with
  the search stopped, 7,983 sequences of 4,000 databases keep the smaller of the searched and the greedy set (the greedy
  one on 247, the searched one on 1,287), and with no occurrence listed the result is the greedy rule's. 18 of 18
  faults injected into the search and into its use are caught. The whole suite: 174 tests, no failure.
- Probe on eight five-pattern cells (143 instances; `results-probe/seq-minimum-20261229/`, counts only). The rows of
  `cut-hide-seq-greedy` equal the official rows of `cut-hide` in every count column on 143 of 143 instances. The new
  rule uses fewer masks than the earlier rule on 129 instances and never more; at most the masks of DBPH on 143 of 143
  (fewer on 121; the earlier rule: 28 of 143), of FPH on 143 of 143 and of SSPH on 143 of 143. Its Lost is at most that
  of DBPH on 132 instances and at most that of the earlier rule on 104. Sequences proven least: 510,804 of 512,299;
  all of them in six cells, 145,817 of 145,875 on msnbc with gap [0,10], and 8,523 of 9,960 on dna_mt745584 with gap
  [0,10], where 5 of the 20 sensitive sets have every sequence proven and the lowest set has 78 of 498.

**Hypotheses for the official run, written before it.**
- H35.1 (follows from the construction, checked as an implementation check): on every instance `cut-hide` uses at most
  as many masks as `cut-hide-seq-greedy`, and at most as many as every other method wherever every sequence is proven.
- H35.2: `cut-hide` uses at most as many masks as DBPH on every instance of the 48 cells.
- H35.3: at least 99 % of the sequences that need a mask are proven least in every cell with g+ <= 3, and at least
  80 % in every cell.
- H35.4: the Lost of `cut-hide` is at most that of DBPH on at least 85 % of the instances. No dominance in Lost is
  claimed: the rule minimises the number of masks first and the position weight second.
Each is reported with its counts whichever way it turns out; an instance against H35.2 is listed with its share of
sequences proven.

**The official run.** `python tools/seq_minimum.py run --machine=dev`: each of the 48 five-pattern cells of
`g9-seq1-s5` and `g9-seq1-new`, with its options unchanged and the methods `cut-hide,cut-hide-seq-greedy`. The rows are
counts that do not depend on the machine (the search is limited by nodes; the time limit of 1,800 s per method and
instance is far above the minutes a cell takes), so the cells run on the development machine, under the same JDK
(25.0.4.1+1, Temurin) as the measuring machine. `python tools/seq_minimum.py check` then compares the new files with
the official ones instance by instance and stops on the first failed comparison: the earlier rule reproduced, H35.1,
and the counts of H35.2 to H35.4. For the paper, the rows of `cut-hide` of these cells are read from the new files and
the rows of FPH, DBPH and SSPH from the files of generations 9 and 11, which stay in place.

**Sensitivity to the node limit.** After the run, every cell in which fewer than 99.9 % of the sequences are proven
runs once more with `cut-hide-seq-n20k` and `cut-hide-seq-n2m`; the share proven and the number of masks are reported
at the three limits.

**Sections changed.**
- 22.8: under HIDE-SEQ with r = 1 and several patterns its greedy rule no longer decides alone; it runs where the
  search stops early or the occurrences are too many to list. For r >= 2 it stands as written.
- 24 (analysis of SC4Z, descriptive counts and the tested difference in Lost): on the five-pattern cells the CUT-HIDE
  side of every comparison is the new `cut-hide` row. The same counts are given for `cut-hide-seq-greedy`, so the
  effect of the change is visible next to the comparison with FPH, DBPH and SSPH. The one-pattern cells are read as
  before.

**What was seen before this section.** The official SC4Z rows of generations 9 and 11 (the counts under "What was
found") and the probes named above. No official row of the new rule exists.

**Unchanged:** all of sections 1–34 apart from the two above.

## 36. Addendum of 2026-12-29 — the running time under HIDE-SEQ with r = 1 and five sensitive patterns (generation 13; decision of the author, before any timed row of these cells)

**Why.** Every timed row under HIDE-SEQ with r = 1 has one sensitive pattern (the cells of `g9-steps-seq1`, measured
in `g10-steps`). Section 35 changed the rule of CUT-HIDE exactly where several patterns meet r = 1, and the 48
five-pattern cells whose counts it reads have never been timed. The paper is to report the running time of CUT-HIDE
there beside FPH, DBPH and SSPH, so these cells are timed once, on the measuring machine.

**The lots (generation 13 of `tools/campaign.py`).**
- `g13-steps-seq5`: SC6STEPS on the 48 five-pattern cells of `g9-seq1-s5` and `g9-seq1-new`, cell for cell, with
  `r=1`, the methods `cut-hide,cut-hide-seq-greedy,fph,dbph`, `timeLimit=1800`, `repeats=3`, `weights=holders`,
  `closure=necessary`, heap `-Xmx8g`: the options of the single-pattern timed cells.
- `g13-steps-seq5-ssph`: the same cells with `ssph` alone.

As everywhere in SC6STEPS, a cell times the first sensitive set drawn in each stratum (238 of the 910 sets of the 48
cells), and per method and set one warm-up run is discarded and three instrumented runs are kept.

SSPH has a lot of its own because it is by far the slowest method: read off the console seconds of the count runs, it
would take about 21 of the roughly 30 hours of the two lots, and 10 of the 238 sets would stop at the limit. In its
own lot it can run last and the first lot ends without waiting for it. The cost: within a cell, the times of SSPH and
of CUT-HIDE come from two JVM sessions of the same locked environment, while FPH and DBPH share the session of
CUT-HIDE. Both lots time the mining of F_sigma(D) of every cell with the same code (rows `mine-frequent`), so the
ratio of the two mining times of a cell measures the drift between its two sessions; it is reported per cell, and a
comparison with SSPH in a cell whose drift exceeds 10 % is marked.

**What changes in the code.** One named step: in `CutHide`, listing the occurrences of a sequence and searching its
set of masks of least size is timed as `per-sequence-minimum`. Before, that time was part of `multi-pattern-greedy`,
which now holds the greedy rule alone (run beside a search that stopped at its limit, or alone).

A probe of the steps (one cell at a time, scratch machine label, not a measurement) showed where the time of the new
rule goes: on seven of eight cells the index took 62 to 76 % of it and the search 3 to 25 %; only on dna_mt745584
with gap [0,10] did the search dominate (93 %). The index was built over the sensitive patterns and the band patterns
for every sequence, before knowing whether the sequence needs a mask. Three changes remove work whose result was never
read, under HIDE-SEQ with several patterns and any r:
- a sequence in which no sensitive pattern is a subsequence, the gaps ignored, has no occurrence under any gap
  constraint; it is passed after one scan per pattern, without an index;
- the band patterns, which only weigh positions, are added to the index after the sensitive patterns have shown that
  the sequence needs a mask, in the same order as before, so the index of such a sequence is the one built before;
- the check of the output computes the support of a sensitive pattern only in the sequences of which it is still a
  subsequence; elsewhere the support is zero. The check stays complete: every pattern in every sequence.

No output changes: the same masks in every sequence. This is checked three ways. Two tests were added: the filter
against the support under the unbounded gap on random sequences with and without masks, and, on 300 random databases
with a band, the masks of every sequence against an exhaustive search (least size, then least weight, the weights
recomputed from their definition by masking one position at a time); seven faults injected into the changed lines are
each caught. The 48 cells of section 35 were run again on the changed code and every count column of every row
compared with the official files: 1,820 of 1,820 rows equal (910 sets, the new and the earlier rule); the 68
five-pattern cells with per-sequence limits 2 and 3 (`g6-sc4-s5`, `g7-seq3-s5`) likewise, for the three CUT-HIDE
variants: 3,852 of 3,852 rows equal; a count shifted by one is reported as a difference. These reruns were made on the
development machine as a check and their files are not kept as results. Compiled without debug information, 143 of
the 144 classes are identical to those of the commit of the count run, and `CutHide` is the one that differs; the
suite passes (176 tests). The steps `band-index` and `weights` are timed apart from `index`.

No timed row exists for this path: before generation 13 only count scenarios ran several patterns under a
per-sequence limit, so no measured time is affected.

**What is inside the clock** (read from `Sc6Steps`, `Sc3MainComparison.create`, `CutHide` and `Zhao2025`).

| | `cut-hide`, `cut-hide-seq-greedy` | `fph`, `dbph` | `ssph` |
|---|---|---|---|
| reading the dataset, drawing the sensitive sets, building the problem | outside | outside | outside |
| mining F_sigma(D) | outside; taken as input | not used | not used |
| building the method from its key | inside: the closure, the band B_eps and its weight factors, from F_sigma(D) | inside (nothing to compute) | inside (nothing to compute) |
| the run on the database | inside: per sequence the subsequence filter and the index over the sensitive patterns, for a sequence that needs a mask the band patterns and the position weights, the search (`cut-hide` only), the greedy rule | inside: the matching sets and the choice of masks | inside: the matching sets, the counts of the frequent substrings it protects, the choice of masks |
| check of the output | inside: the support of every sensitive pattern recomputed (step `verify`) | none | none |
| Lost and the other measures of the output | outside | outside | outside |

Nothing is kept from one run to the next: each run builds its method anew, and neither the database nor the problem
caches a value. A method that stops at the limit in its warm-up run gets one row with status `OT`.

CUT-HIDE is the only method that takes F_sigma(D) as input, and SC6STEPS mines it outside the clock. Every comparison
of running times is therefore given in two readings: the time of the method alone, and, for CUT-HIDE, that time plus
the median mining time of the cell. The second reading is the one unfavourable to CUT-HIDE and is given first. The
check of the output is inside the clock for CUT-HIDE alone and stays there; its share is visible as step `verify`.

**Implementation check, before any time is read.** `python tools/seq_minimum.py timed`: each timed set is the first
set its stratum has in the count file of the cell; the repetitions of a method agree; the number of masks and Lost of
every timed method and set equal those of its count row (`cut-hide` and `cut-hide-seq-greedy` in the count files of
section 35, FPH, DBPH and SSPH in the files of generations 9 and 11). A disagreement stops the analysis: the code that
was timed would not be the code that was counted. On one cell run as a trial under a scratch machine label, 25 of 25
pairs agreed, and a shifted count was caught.

**What the timed rows are expected to show, written before the run.** The only times seen so far are console seconds
of count runs (0.1 s resolution, several cells at a time on the development machine for the new rule): they are not
measurements.
- H36.1: FPH and DBPH are faster than CUT-HIDE on every set. (Console seconds of the official count runs, earlier
  rule: CUT-HIDE above both on 238 of 238 sets; FPH and DBPH take milliseconds.)
- H36.2: against SSPH no direction is expected. With the earlier rule CUT-HIDE was below SSPH on 128 of the 238 sets
  and SSPH stopped at the limit on 10. The count of sets on which CUT-HIDE is faster is reported in both readings, with
  the sets on which SSPH stops listed apart.
- H36.3: the new rule is faster than the earlier rule in at least half of the cells with g+ <= 3 (median over the sets
  of a cell of the ratio of the per-set medians), and slower in the cells with g+ = 10. In the probe of section 35 it
  was faster in six of eight cells, equal on msnbc with gap [0,10] and about four times slower on dna_mt745584 with
  gap [0,10].
- H36.4: where the new rule is slower than the earlier rule, step `per-sequence-minimum` takes more than half of its
  time.
Each is reported with its counts whichever way it turns out.

**Analysis.** Per method and set, the median of the three instrumented runs; a ratio is given with the two times it
divides. Per cell, the median over its sets. The paper states the running time of CUT-HIDE on these cells with its
range, the two readings against FPH, DBPH and SSPH, and the change against the earlier rule; the peak heap is read
from the same rows. A set on which a method stops at the limit or runs out of memory is counted and named, never
dropped.

**Environment.** Generation 13 follows the lock of generation 12 on the same machine: JDK 25.0.4.1+1 (Temurin), only
the measured code differs. The lots run one after the other, nothing else on the machine.

**What was seen before this section.** The count rows of section 35 as far as its official run had gone, the console
seconds named above, and one trial cell under a scratch machine label, whose times are not used. No timed row of these
cells on the measuring machine exists.

**Unchanged:** all of sections 1–35.

## 37. Addendum of 2026-12-30 — the timed lot of SSPH is dropped (decision of the author, before any of its rows exists)

`g13-steps-seq5-ssph` of section 36 is not run. The first lot, `g13-steps-seq5`, is unchanged and runs to its end.

**Why.** The lot was planned wider than the paper needs. No statement of the paper rests on the running time of SSPH
with five sensitive patterns:
- its masks and Lost on these cells are counted (877 of the 910 sets, those on which it ends);
- its running time is measured with one sensitive pattern under the same limit r = 1, on the same machine (54 cells,
  257 sets), and is reported from there in the two readings of section 36. Time of the method alone: CUT-HIDE is
  faster on 173 of the 257 sets. With the median mining time of the cell added to CUT-HIDE: on 85 of the 257;
- with five patterns the first lot times FPH and DBPH, the two fast methods, which is the comparison unfavourable to
  CUT-HIDE.
The lot would take about 21 hours of the measuring machine.

**What follows.**
- H36.2 is not tested. The paper makes no claim about the running time of SSPH with five patterns, in either
  direction, and says that SSPH is timed with one pattern only.
- The two readings of section 36 with five patterns are given against FPH and DBPH.
- If the lot starts before it is stopped by hand, the cells it completes are kept as files, named as rows of a dropped
  lot, and used for no statement. (Added after the stop, the same day: it was stopped in its first cell; no cell
  completed.)

**What was seen before this section.** The timed rows of the first 26 cells of the first lot (none of SSPH), the count
rows of section 35, and the one-pattern times named above. No timed row of SSPH with five patterns exists.

**Unchanged:** all of sections 1–36 except what is named here.

## 38. Addendum of 2026-12-30 — CUT-HIDE without the frequent patterns (decision of the author, before any official row of the new cells)

**Why.** CUT-HIDE is the one compared method that takes F_sigma(D) as input besides the two rivals built on it, and
mining it takes longer than hiding. Hiding does not need it: whether a pattern is hidden depends on the sensitive
patterns, the threshold and the gap constraint. F_sigma(D) enters only the position weights, which choose among
solutions by the non-sensitive patterns they lose. The paper is to say what the mining step buys, and to give a mode
without it for a data holder whose sensitive patterns are fixed by a policy and who has not mined the data.

**The method.** The existing key `cut-hide-uniform` (`CutHideConfig.uniformWeights()`): the same index over the
sensitive patterns, the same exact curves, allocation, greedy rule and per-sequence minimum, every weight zero, no
later stage. No Java file changes.

**Runs** (`tools/no_mining.py`, counts, development machine, one row per sensitive set, the sets of the official
comparison):
- HIDE-DB with 5, 10 and 20 patterns: the 34, 27 and 21 cells of `g3-sc3-s5`, `-s10`, `-s20`;
- HIDE-SEQ with r = 1: the 70 one-pattern and 48 five-pattern cells of `g9-seq1-s1`, `-s5` and `-new`;
- HIDE-DB with one pattern is not run again: its rows are those of `g7-sens-uniform`.
Reference rows: CUT-HIDE (`cut-hide-rw-ls`) and the baselines from generation 8 where it ran the cell again, else from
generation 3; under HIDE-SEQ, FPH, DBPH and SSPH from generations 9 and 11, and with five patterns `cut-hide` from the
count files of section 35.

**Analysis.** `tools/no_mining.py report`: per block, against CUT-HIDE with F_sigma(D) and against each other method,
the totals of masks and of Lost on the sets both finish, and the numbers of sets with fewer, as many and more. No test
is added. Checks that stop it: other sensitive sets, another number of frequent patterns, a set that is not hidden, a
row that used weights, and two numbers of masks that are both proven least and differ.

**Expected, written before the runs.**
- H38.1: under HIDE-SEQ with r = 1 the number of masks equals that of CUT-HIDE with F_sigma(D) on every set on which
  every sequence is proven in both runs (it must, the weights only break ties; a difference is a defect).
- H38.2: in every block the total of Lost is higher without F_sigma(D), and more sets lose more than lose fewer.
- H38.3: under HIDE-DB with several patterns the total of masks is not higher without F_sigma(D): the greedy score
  then has nothing to trade masks for.
- H38.4: under HIDE-DB with several patterns it uses fewer masks than HHA and than DBSH on at least 90 % of the sets.
- Against the Lost of FPH and DBPH under HIDE-SEQ no direction is expected.
Each is reported with its counts whichever way it turns out.

**Time.** The running time of this mode is to be measured on the measuring machine in the next timed batch. Until then
the paper gives no number for it. Subtracting steps of a timed run of CUT-HIDE is not a measurement of this mode.

**What was seen before this section.** The one-pattern rows of `g7-sens-uniform` (853 sets: masks equal on 853, Lost
9,343 against 4,299), and a probe of 13 cells with five patterns in a scratch clone, whose files are not kept:
HIDE-SEQ, 128 sets, masks 537,653 in both runs, Lost 7,611 against 5,920 (DBPH 7,697, FPH 6,820); HIDE-DB, 85 sets,
masks 108,604 against 110,094, Lost 1,447 against 789, fewer masks than HHA and DBSH on 85 of 85. The expectations
above were written after it.

**Unchanged:** all of sections 1–37.

## 39. Addendum of 2026-12-30 — the release without mask symbols (decision of the author, before any official row)

**Why.** Every result so far keeps the mask symbol in the released sequence. A data holder may not want to publish it,
since it shows where something was removed. Deleting the masked events afterwards does not work: the sequences close up,
events come nearer to one another, and the rows of SC5 (batch `g10-del`) show that most patterns hidden by
masks is frequent again. The paper is to give CUT-HIDE a mode that hides when the events are deleted.

**The problem.** Find the least set R of events such that every sensitive pattern has sup_NO below sigma in the
sequences without R, the gaps being counted over the events that stay. Here g- = 0.

**The method** (`cut-hide-deleting`; `cut-hide-uniform-deleting` without F_sigma(D)).
- One pattern, any number of repeated items: the dynamic program of CUT-HIDE with one transition changed. A masked event
  still counts in the distance back to the latest reachable node of a level, a deleted one does not. The state space and
  the allocation across sequences are unchanged. The number of deleted events is the least possible.
- Several patterns: the greedy of CUT-HIDE with the gain of an event measured on the sequence with the event gone
  (`DeletionGreedy`); a heuristic, as the greedy for masks is.
- With g- = 0 an occurrence that survives masking R survives deleting R, so a set that hides when deleted hides when
  masked, and the least number of deletions is at least the least number of masks. It can be more: a, b under [0,0] in
  a, a, b, b needs one mask and two deletions.

**The baselines** (`hha-deleting`, `dbsh-deleting`, `sbsh-r1-deleting`, `sbsh-rmax-deleting`). None of the papers defines
a release without symbols. Each method is run unchanged, its masked events are deleted, and it is run again on the
shortened sequences until no sensitive pattern is at sigma (`HideDeleteRepeat`). The names say what is run; they are not
methods of those papers.

**Runs** (`tools/deletion_release.py`, counts, development machine, four sets per stratum): the 54 one-pattern cells of
`g10-del` and the 34 five-pattern cells of `g3-sc3-s5`, scenario SC5. Lot `main` first, lot `sbsh` after it, because
SBSH needs F_sigma mined again before every round. Reference for the symbols kept: the official rows of CUT-HIDE.

**Analysis.** `report`: per number of patterns and kind of pattern, totals of deleted events, of Lost and of Ghost on the
sets both sides finish, and the sets with fewer, as many and more. Lost and Ghost are counted on F_sigma mined on the
released database. No test is added. The checks that stop it are listed in the tool.

**Expected, written before the runs.**
- H39.1: no released database of any arm holds a sensitive pattern at or above sigma (by construction).
- H39.2: with one pattern CUT-HIDE deletes no more events than any baseline on every set (it must; a set where it does is
  a defect) and fewer than HHA and than DBSH on at least 90 % of the sets.
- H39.3: with one pattern of distinct items the least number of deletions equals the least number of masks on at least
  95 % of the sets; with repeated items the total is between 5 % and 25 % higher.
- H39.4: with five patterns CUT-HIDE deletes fewer events than HHA and than DBSH on at least 95 % of the sets.
- H39.5: in total CUT-HIDE has fewer Lost and fewer Ghost than HHA and than DBSH, with one and with five patterns.
- H39.6: with five patterns the variant without F_sigma(D) deletes no more events in total and has more Lost.
Each is reported with its counts whichever way it turns out.

**What was seen before this section.** A probe in a scratch clone (75 cells, one set per stratum, 361 sets; its files
are not in this repository) with two heuristics in place of the exact program: totals of deleted events with one
repeated-item pattern 269,246 against 332,719 (DBSH) and 309,411 (HHA), 222,309 masks; with five repeated-item patterns
720,598 against 966,965 and 1,155,131. The exact program was compared with every subset on 194,365 small instances
(417,825 targets, no difference) and run on five cells, one set per stratum, next to the baselines.

**Time.** To be measured on the measuring machine in the next timed batch; until then the paper gives none.

**Unchanged:** all of sections 1-38.

## 40. Addendum of 2026-12-30 — the running time without the frequent patterns and without mask symbols (generation 14; decision of the author, before any timed row of these methods)

**Why.** The timing table compares CUT-HIDE, which reads F_sigma(D), with HHA and DBSH, which do not, and leaves the
mining outside the clock. That is favourable to CUT-HIDE. Two things follow.
- Every comparison of running times is given in two readings, the one with the mining time first: the median over the
  sets of the ratio taken on one set, with the median mining time of the cell added to each side that reads F_sigma(D),
  and the same ratio of the methods alone. Both come from the files of `g10-steps`. The ratio stated before, of the two
  medians of the table, is replaced by the second. No measurement is repeated for this.
- CUT-HIDE without F_sigma(D) (section 38) reads what HHA and DBSH read, so its time is compared with theirs directly.
  It has never been timed, nor has the release without mask symbols (section 39).

**The lots (generation 14 of `tools/campaign.py`, SC6STEPS, HIDE-DB, the options of the earlier timed cells: one
warm-up run, three timed runs, `timeLimit=1800`, `weights=holders`, `closure=necessary`, heap `-Xmx8g`, the first set of
each stratum).**
- `g14-steps-s1`: the 54 one-pattern cells of `g10-del`, with `cut-hide-rw-ls`, `cut-hide-uniform`, `hha`, `dbsh`,
  `cut-hide-deleting`, `cut-hide-uniform-deleting`, `hha-deleting`, `dbsh-deleting`.
- `g14-steps-s5`: the 34 five-pattern cells of `g3-sc3-s5`, the same with `cut-hide` for `cut-hide-rw-ls` (one method
  there).
- `g14-steps-s10`: the 27 ten-pattern cells of `g3-sc3-s10`, the four methods that keep the symbols. The deletion mode has
  no counts with ten patterns, so it is not timed there.
CUT-HIDE with F_sigma(D), HHA and DBSH run again so that every comparison is made inside one session.

**What is inside the clock.** As in section 36: reading the data, drawing the sets and mining F_sigma(D) are outside for
every method; building the method, the run and, for CUT-HIDE alone, the check of its output are inside. In the repeated
baselines every round is inside: the masking, the deletion and the count that decides whether another round is needed.
The measures of the output are outside for every method.

**What is not timed.** SBSH in the repeated form needs F_sigma mined again before every later round. Mining is by far
the longest step, so its time would be that of the miner of this repository, times the number of rounds, and the two
variants would add eight minings to every set for each later round (one warm-up and three timed runs each). The paper therefore states no running time of SBSH for a release
without symbols. HIDE-SEQ is not timed without F_sigma(D); there the reading with the mining time added is given.

**Checks before a time is read.** `python tools/timed_counts.py`: masks or deleted events, and Lost with the symbols
kept, of every timed method and set equal its count row. `python tools/timing_table.py` keeps these files in a block of
their own (`unmined`). The mining time of each cell is compared with that of the same cell in `g10-steps`; it measures
the drift between the two sessions, and a cell whose drift exceeds 10 % is named.

**Expected, written before the runs.**
- H40.1: with one pattern CUT-HIDE without F_sigma(D) takes less time than with it on at least 95 % of the sets.
- H40.2: it is still slower than HHA and than DBSH in the median of every group, one, five and ten patterns; with one
  pattern the median ratio to HHA is below 10.
- H40.3: with one pattern the release without symbols takes CUT-HIDE at most twice the time of the release with them,
  both without F_sigma(D), in the median.
- H40.4: `hha-deleting` and `dbsh-deleting` take longer than `hha` and `dbsh` on at least 95 % of the sets, and stay
  faster than `cut-hide-uniform-deleting` in the median of every group.
Each is reported with its counts whichever way it turns out.

**What was seen before this section.** All of `g10-steps`, where CUT-HIDE with the first stage alone, which still reads
F_sigma(D), has a median of 133 ms with one distinct-item pattern against 16.2 ms of HHA; and console seconds, to one
decimal, of the deletion methods in the count runs of section 39 (below 0.5 s for CUT-HIDE with one pattern in the five
cells looked at, up to 1.9 s with five). Two trial cells of dna_mt745584 (one and five patterns) under a scratch machine label, run after
the expectations were written to check that the lots run; their times are not used.

**Unchanged:** all of sections 1-39.

---

## 41. Addendum of 2026-12-31 — two counts asked for by a review of the manuscript, and the dominance by dataset (written before any row of the two counts exists)

**Why.** Three readings of the manuscript raised two questions that the results do not answer. The motivation speaks of one
person, while the check-in scenario of section 24.2 uses the threshold of the whole database only. And REFINE (section 17)
takes any feasible solution, so a fast rule followed by REFINE is a cheap alternative to CUT-HIDE that has not been measured.

**41.1. The check-ins with a limit per user.** Scenario `EXPOSESEQ`: the check-ins, `[0,1]`, sigma = 400, patterns of
length at most 3, the sensitive patterns those of section 24.2 (every frequent pattern with item 75 or 141), hidden under
HIDE-SEQ with r = 2. Methods: `cut-hide`; `hha` and `dbsh` alongside, for the record. Reported for CUT-HIDE: the number of
masks, Lost, and the largest support of the pattern [141, 141] in one sequence before and after. After is below 2 by the
definition of the problem; before and the number of masks are what the run finds.

**41.2. The rivals that stop at the threshold, refined.** Keys `occurrence-refine` and `hha-stop-refine` of SC3: the
solution of `occurrence` (OCC) or `hha-stop`, then the procedure of section 17 unchanged, the masks visited in reverse of
the order in which the rival chose them. Cells: the 82 cells of `sc3-refine`, |S| = 5, 10, 20 of the high-repetition group in
both scopes, same sets, 1,800 seconds, closure rule necessary. Compared on the same set with `cut-hide-refine` and with
`cut-hide`. Reported: the median over the sets of the ratio of |R| to that of `cut-hide-refine`, over all sets and per scope
and size; the sets on which the refined rival uses fewer and more masks; Lost_rel against that of `cut-hide-refine` and
against that of the rival without REFINE. The counts do not depend on the machine, so they run on the development machine;
no time is read from these runs.

**Rule fixed now.** If the median ratio over all sets of one of the two is at most 1.05 and the median of the paired
difference of Lost_rel to `cut-hide-refine` is not above zero, the statement that the greedy rule of CUT-HIDE is what saves
the masks is withdrawn and rewritten. In every case the two medians are stated in the paper.

**Expected.** The per-set reverse delete removes masks from both rivals. HHA-stop and OCC choose the sequences without
looking at how many supports one mask lowers, so the ratio is expected above 1.05 for both; no value is predicted.

**41.3. Dominance by dataset (after the results).** `tools/lost_robustness.py` splits the dominance counts of section 24.4
by dataset, and repeats them with one dataset left out at a time. The rows and the pooled counts had been seen when this
split was decided, so it is listed among the analyses fixed after the results.

**What was seen before this section.** Every result of sections 1 to 40, among them the rows of `occurrence`, `hha-stop`,
`cut-hide` and `cut-hide-refine` on the cells of 41.2, and the check-in rows under HIDE-DB. No row of `EXPOSESEQ`,
`occurrence-refine` or `hha-stop-refine` had been computed.

---

## 42. Addendum of 2026-12-31 — `protein_sdb1` leaves every comparison (decided after the results)

**What changes.** `protein_sdb1` shares 64-75 % of its sequences with `protein_sdb4`. Section 11, point 5, keeps it out of the
tests and reports it apart; section 19.2 repeats this for the small instances. Several descriptive counts added later still
pooled it: the integer program on small instances (one and five patterns), the ratio to the lower bound, HIDE-SEQ with r = 1,
the release without symbols, CUT-HIDE without F_sigma(D), REFINE and the two refined rivals, and the running times. It is now
left out of all of them (`tools/report_only.py`, applied by each table tool). It stays in the checks of correctness, in the
count of the rows that finished, and in the table of the datasets. No experiment is run again and no result file changes.

**Status.** Decided after every result had been seen, on a reading of the manuscript. The rule itself is the one of section 11.

**Direction, both ways.** Against CUT-HIDE: on small instances with five patterns its excess over the minimum rises from 10.6 %
to 13.7 % (distinct items) and from 22.5 % to 23.1 % (repeated items); the release without symbols takes it longer against
HHA and DBSH with one pattern. In favour of CUT-HIDE: the largest running-time ratios with mining fall (HHA from 323.3 to
291.6, DBSH from 365.1 to 328.9, SSPH from 10.8 to 5.8), and without mining CUT-HIDE is no longer slower than SSPH in both
scopes (medians 0.88 and 1.18 instead of 1.60 and 2.07). No order between methods that the paper states is reversed.

**Check.** The numbers were computed twice: by the filter, and by the unchanged readers on a copy of the result tree without
the files of `protein_sdb1`. The two agree on every value except the row counts and checks that keep the dataset.

**Unchanged:** every test, margin and threshold, and all of sections 1-41.

---

## 43. Addendum of 2026-12-31 — sensitivity of the verdicts to the thresholds (written before any of its numbers is computed)

**Why.** Three families of thresholds have no source to cite: 0.20 and 0.05 on the medians of rho_rep and beta (section 3),
1.10 and 1.05 on the ratio of masks (section 2, H3), and the margins delta_L = 0.02, +/-0.02 (Lost_rel) and +/-0.01
(SupDist) (sections 2 and 4). The reader has to know whether a verdict depends on them.

**Status.** Descriptive, and specified after every result was known. It replaces no test and changes no group, threshold,
margin or verdict that is reported. No experiment is run; only stored result files are read. Tool:
`tools/threshold_sensitivity.py`; values under the prefix `sens.` of `paper_numbers.json`. `protein_sdb1` and `bike` stay
out, as in the comparisons.

**43.1. The grid.** One threshold moves at a time, the others keep their value; the mask-ratio thresholds move as a pair.

| Threshold | Used | Replacements | Reported |
|---|---|---|---|
| high-repetition group, rho_rep >= | 0.20 | 0.15, 0.25, 0.30 | configurations that change group per scope; those that enter without a result file (counted, no share computed for them); on the new group: the smallest share of instances on which CUT-HIDE dominates over the six methods and the two scopes, the median ratio of masks to the minimum of the four baselines with one pattern per scope, the methods against which superiority is supported |
| low-repetition group, rho_rep <= | 0.05 | 0.03, 0.10 | configurations that change group; whether the median of every baseline still attains the minimum on the group |
| beta, effective and degenerate | 0.20, 0.05 | 0.15 and 0.25; 0.03 and 0.10 | configurations that change label; the verdicts on the number of masks that use the label and change |
| ratio of masks, more and the same | 1.10, 1.05 | 1.05, 1.15, 1.20; 1.02, 1.08; every pair with the upper above the lower | verdicts on a median that change; intervals that begin or cease to cross a threshold |
| superiority margin delta_L | 0.02 | 0.01, 0.03 | the methods against which superiority is supported, per scope, Holm as before |
| equivalence margins | 0.02, 0.01 | half, one and a half times | letters E, D, ? of the 24 of the pairs table that change |

**43.2. Definitions.** A verdict on a ratio is that of a median with a bootstrap interval in the table `ci` that the paper
judges; the verdict is "more", "the same" or "no conclusion" and it changes when the median falls in another of the three
zones for at least one pair. The interval is counted apart. Superiority is supported when H0 is rejected after Holm in the
family as in section 2, and section 5 on exclusions applies. The groups are read from the medians of the locked tables.

**43.3. Rule fixed now.** The manuscript gets no sentence on this sensitivity, and its abstract, highlights, cover letter and
conclusion are read again first, if one of these happens: (a) the smallest share of dominance falls below 90 % at a
replacement of the group threshold; (b) the list of methods against which superiority is supported changes at a replacement
of the group threshold or of delta_L; (c) a verdict on the ratio of masks with one pattern changes at a replacement of the
group threshold.

**What was seen before this section.** Every result of sections 1 to 42. From the published table one can already read that
the Holm-adjusted p of DBSH in the repeated-item scope is 0.075 at delta_L = 0.02 and that the lower ends of the intervals of
HHA, OCC and HHA-stop are at 0.026, so (b) is likely at 0.01 or at 0.03. The medians of rho_rep and beta are in the locked
tables; the changes of group that they imply had been read by eye. No number of 43.1 had been computed by a program.
