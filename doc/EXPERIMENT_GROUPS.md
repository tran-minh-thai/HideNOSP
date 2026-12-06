# Evaluation groups and the runs behind them

The paper presents its experiments by objective and never names a run code. There is one opening paragraph on
correctness (no research question) and four groups, each with one question and one measured quantity. A quantity is
tested and reported in one group only; another group may use it as the axis of a figure and points back.

Two files hold the mapping as data, and `tools/check_groups.py` checks both (exit 1 on an orphan, a key claimed by two
groups, or a setting name that carries a run code):

- `config/experiment_groups.tsv`: the group of every number and table that `tools/paper_numbers.py` writes;
- `config/run_groups.tsv`: run codes (scenario prefixes, hypotheses, work packages of the revision) to group, quantity
  and the setting name printed in the manuscript.

The analyses of generation 9 and their status (fixed before or after which results) are section 24 of
`config/preregistration.md`; the lots of generation 10 are section 25 onward.

| group | question | quantity (only here) | settings | methods | runs |
|---|---|---|---|---|---|
| correctness | none | agreement with exhaustive search; the dynamic-program state bound; hidden under G stays hidden under every narrower gap; HF = 0; Ghost = 0 with masks kept; excluded instances; each baseline on its own measure | small random instances | every method | SC1, SC1GAP, DPSTATES, EXPOSEX, SC3GAPSX (monotone check), ILPGAP (checks), SC5 (checks) |
| 1. exposure | When are hidden sensitive patterns frequent again in the released data? | share of sensitive patterns frequent again; amplification sup_NO / sup_seq | recipient counts sequences or non-overlapping occurrences (threshold curve over c·sigma); recipient gap equal to or wider than the declared one; masked events kept or deleted; Foursquare check-ins | published HHA, DBSH, SBSH; CUT-HIDE | EXPOSE, SC3ROB (lot F), SC3GAPSX (deletion) |
| 2. number of masks | How many masks does each method use against the optimum? | masks against the exact optimum, LB_U and the integer program | 1, 5, 10, 20 sensitive patterns; HIDE-DB or HIDE-SEQ; minimum gap 0 or positive; distinct or repeated items; repetition strata; G; BIKE | CUT-HIDE (greedy, refinement); adapted HHA, DBSH, SBSH; OCC; HHA-stop; FPH, DBPH, SSPH; integer program | SC3, SC3WIDE, SC3GAPS, SC3CERT, SC4, SC4R, SC4Z, ILPGAP |
| 3. Lost | At the optimal number of masks, how many non-sensitive patterns does each method lose, how far from the optimum, and what does each stage add? | Lost (main: dominance over all instances); SupDist; distance to the optimal Lost; Ghost after deleting the masked events | the settings of group 2; budgets |R|* + 0, 1, 2; stage contributions, uniform weights, constants; per dataset and leave one dataset out; sepsis case | as group 2 | SC3, SC3REP, SC3SENS, SC3WIDE, SC3GAPS, SC3LOST, SC4, SC4R, SC4LOST, SC4Z, ILPGAP, SC5 |
| 4. cost | How do time and memory of each step grow with the problem size? | time per step; peak heap; scaling; solver time | number of sequences, length, sensitive patterns up to 50, g+, G; synthetic and large data | CUT-HIDE and its stages; the baselines; integer program | SC6, SC6STEPS, SC6SYN, ILPGAP (time) |

Notes.

- The repetition strata (SC2), HIDE-SEQ (SC4, SC4R, SC4Z) and a positive minimum gap (H6) are settings inside groups 2
  and 3, not groups.
- A run that feeds several groups is split by quantity in the generated tables: SC3GAPS gives |R| under G to group 2 and
  Lost under G to group 3; SC3GAPSX gives the monotone check to correctness and the support after deletion to group 1;
  SC5 (generation 10, preregistration section 25) gives Ghost after deletion to group 3 and its hiding failure after
  deletion to correctness only, as a check against SC3GAPSX.
- The table `wide` of `tools/paper_numbers.py` still carries |R| and Lost together (group "mixed"); it is split before
  it enters the manuscript.
- Files of EXPOSE, SC3GAPS, SC4Z and ILPINST do not depend on the machine; files of SC6STEPS, SC6SYN and ILPGAP do
  (time, heap, solver time) and count only from the measuring machine.
- Group 4 reads the SC6STEPS and SC6SYN files of batch `g10-steps` and the SC6 files of batch `g10-sc6`
  (generation 10, preregistration sections 27 and 28): CUT-HIDE with the shortcuts of those sections, same masks and
  Lost. Every earlier timed file of these scenarios is in `results/superseded/g10-cut-hide-retimed/` and is not read.
