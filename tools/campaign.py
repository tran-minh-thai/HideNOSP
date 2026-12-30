# SPDX-License-Identifier: MIT
"""Run every experiment of the paper on one measuring machine, cell by cell, and resume after a stop.

    python tools/campaign.py plan  --machine=NAME [--generation=G] [--batch=B]
    python tools/campaign.py lock  --machine=NAME [--generation=G]
    python tools/campaign.py run   --machine=NAME [--generation=G] --batch=B [--branch=campaign-NAME]
                                   [--report-ps1=PATH --status-project=HideNOSP] [--retry-failed]
    python tools/campaign.py orphans --machine=NAME [--delete]
    python tools/campaign.py --self-test

A campaign is the ordered list of batches below. Each batch is a list of cells, one call of
tools/run.py each, with the options that name the cell. The cells come from the locked tables of
config/ through tools/sc3_commands.py, never from a hand-written list.

    sc1             SC1 --trials=1500 --seed=2026
    sc2             SC2 on every row of both group tables (pool and repeated profiles)
    sc3-s1 .. s20   SC3 method batch of the main group, |S| = 1, 5, 10, 20 (preregistration 14)
    sc3-degenerate  SC3 |S| = 1 on the degenerate group (preregistration 16)
    sc3-refine      SC3 cut-hide-refine, |S| = 5, 10, 20 (preregistration 17, secondary)
    sc3lb           SC3LB lower bounds on the cells of sc3-s1 .. s20
    sc3opt          SC3OPT exact optimum of instances of 8 and 16 sequences, |S| = 5, 10, 20
    sc3-pareto      SC3 --methods=none --pareto=true, |S| = 1 (heap -Xmx32g)

Generation 2 (preregistration section 19), run with --generation=2:

    sc3lost         SC3LOST, exact Lost optimum on windows of real sequences, cells of sc3-s1 (19.2)
    sc3-stop        SC3 --methods=occurrence,hha-stop on the cells of sc3-s1 .. s20 (19.1)
    sc3cert         SC3CERT, certified lower bound on the optimum Lost, cells of sc3-s1 (20.2)
    sc6             SC6 running time, cells of sc3-s1 and sc3-s10, one set per stratum (19.3, 20.1)

Generation 3 (preregistration section 21), run with --generation=3: the invariant batches again with the
corrected S-plus (option closure=necessary, FrequentPatterns.Closure), because the methods read S-plus as
well as the measures. Each g3- batch is its batch of generation 1 or 2, cell for cell, with that option
added, so a file of the earlier rule (no closure option) never counts as one of its cells. A cell is matched on the
"# closure" header line of the file (no line: the earlier rule), and a cell of generation 1 or 2 of these scenarios
runs with --closure=subsequence, so that it reproduces the files of the earlier rule:

    g3-sc3-s1 .. g3-sc3-s20, g3-sc3-degenerate, g3-sc3-refine, g3-sc3-stop, g3-sc3lost, g3-sc3cert, g3-sc3opt

Generation 4 (preregistration section 22), run with --generation=4: HIDE-SEQ and gaps with g- > 0, closure rule
necessary.

    g4-sc1gap        SC1GAP, the exact program for g- > 0 against exhaustive search, 3000 trials
    g4-sc2gap        SC2 at [1,2] and [1,3] for every (dataset, sigma) of both group tables
    g4-sc4-s1        SC4 (HIDE-SEQ) on the cells of sc3-s1 and sc3-degenerate, r = 2
    g4-sc4-s5        SC4 on the cells of sc3-s5, r = 2
    g4-sc4lost       SC4LOST on the cells of sc3-s1, r = 1
    g4-gap-s1 .. s20, g4-gap-degenerate
                     SC3 on the main (and degenerate) rows of the g- > 0 group tables
                     config/configuration_groups_gap.tsv and config/configuration_groups_gap_repeated.tsv
    g4-sc6           SC6 running time again, the batch sc6 cell for cell with closure=necessary, so that the
                     timed runs and the comparison tables follow one rule of S-plus

Generation 5 (preregistration section 22.7), run with --generation=5: the batch g4-sc4-s5 again, cell for cell,
after the fix of CUT-HIDE under HIDE-SEQ with several patterns. Only that batch runs the changed code.

    g5-sc4-s5        SC4 on the cells of sc3-s5, r = 2 (the cells of g4-sc4-s5)

Generation 6 (preregistration section 22.8), run with --generation=6: the batch g5-sc4-s5 again, cell for cell,
after CUT-HIDE under HIDE-SEQ with several patterns scores a position by the exact drop it causes. Only that batch
runs the changed code.

    g6-sc4-s5        SC4 on the cells of sc3-s5, r = 2 (the cells of g4-sc4-s5 and g5-sc4-s5)

Generation 7 (preregistration section 23), run with --generation=7: the experiments reopened after the reviews, each
under a scenario prefix of its own so that no table of SC3 or SC4 reads its rows.

    g7-sens-uniform    lot A: SC3SENS cut-hide-uniform on the cells of sc3-s1
    g7-rep-sc2         lot C: SC2REP on the rows of the replication group tables (reproduces the locked tables)
    g7-rep-s1 .. s20, g7-rep-degenerate, g7-rep-stop
                       lot C: SC3REP on the main (and degenerate) rows of the replication group tables
    g7-seq3-s1, g7-seq3-s5
                       lot G: SC4R at r = 3 on the cells of g4-sc4-s1 and g4-sc4-s5
    g7-rob-s1 .. s20   lot F: SC3ROB (CUT-HIDE and the four baselines) on the cells of sc3-s1 .. s20
    g7-sens-constants  lot B: SC3SENS, cut-hide-rw-ls and eight one-constant variants, cells of sc3-s1
    g7-sens-epsilon    lot B: SC3SENS, cut-hide-rw-ls at epsilon 0.25 and 1.0, cells of sc3-s1

Generation 8 (preregistration sections 23.9 and 23.10), run with --generation=8: after the HIDE-DB greedy of CUT-HIDE
scores by the exact drop, the repeated-item cells, cell for cell, of every batch whose CUT-HIDE rows come from that
greedy (their earlier files move to results-invariant/superseded/g8-hidedb-exactdrop/ first); and SC3WIDE.

    g8-sc3-s5 .. s20, g8-sc3-refine, g8-sc3opt, g8-gap-s5 .. s20, g8-sc6 (|S| = 10), g8-rob-s5 .. s20, g8-rep-s5, s10
                       the repeated-item cells of g3-sc3-*, g3-sc3-refine, g3-sc3opt, g4-gap-*, g4-sc6, g7-rob-*, g7-rep-*
    g8-wide-2x, g8-wide-inf
                       SC3WIDE on the cells of sc3-s1, every method hiding under [g-, 2 g+] or [g-, infinity]
    g8-sens-tau        lot B extended (preregistration section 23.11): SC3SENS, cut-hide-rw-ls with the divisor of tau
                       at 16, 64 and 10^9 (tau = 1), cells of sc3-s1; the method keeps the divisor 4

Generation 9 (second revision), run with --generation=9: the experiment groups of the revision. The map from the
groups as the paper names them to these batches is doc/EXPERIMENT_GROUPS.md.

    g9-steps-s1, g9-steps-s10   SC6STEPS on the cells of sc6 (|S| = 1 and 10): time per step and peak heap of every
                                method; at |S| = 1 also CUT-HIDE with 5, 10 and 25 local-search passes (0 is cut-hide-rw,
                                50 is cut-hide-rw-ls)
    g9-steps-new                SC6STEPS on the event logs added in the revision (config/configuration_groups_new*.tsv)
    g9-steps-seq1               SC6STEPS under HIDE-SEQ with r = 1: CUT-HIDE and FPH, DBPH, SSPH (Zhao et al. 2025)
    g9-syn                      SC6SYN, the scaling sweep on Zipf synthetic data, one parameter at a time
    g9-expose-s1 .. s20, g9-expose-new, g9-expose-medical
                                EXPOSE: the published sequence-count methods run as written, exposure by sup_NO
    g9-gaps-g, -2x, -4x, -inf   SC3GAPS on the cells of sc3-s1, hiding under [g-, G], G = g+ (control), 2 g+, 4 g+, inf
    g9-seq1-s1, -s5, -new       SC4Z: HIDE-SEQ with r = 1, CUT-HIDE against FPH, DBPH, SSPH
    g9-ilpinst                  ILPINST: small instances cut from the cells of sc3-s1 (|S| = 1 and 5)
    g9-ilpgap                   ILPGAP: the exact optimum of each instance by the CP-SAT program of tools/ilp_gap.py,
                                600 s per instance; a Python cell that reads the ILPINST file of the same cell.
                                Every shape is solved; a further mask (k = 1, 2) only after a proven optimum at
                                k = 0 (rule of tools/ilp_gap.py), and an instance not closed keeps its status and bound

Generation 10 (preregistration sections 25 to 27), after generation 9 on the same machine:

    g10-steps                   every timed cell of g9-steps-s1, g9-steps-s10, g9-steps-new, g9-steps-seq1 and g9-syn,
                                again, with --weights=holders: CUT-HIDE as changed in preregistration sections 27 and
                                28 (same masks and Lost, less work); the g9 files are in results/superseded/
    g10-sc6                     the cells of g4-sc6 (SC6) again, for the same reason

    g10-rep                     the repetition sweep (preregistration section 26): planted synthetic databases,
                                c = 1, 2, 3, 4, 6 copies per sequence, g+ = 1 and 3; EXPOSE and SC3 on the planted
                                sensitive patterns
    g10-del                     SC5 on the cells of g9-gaps-g (options as there, without hideGmax): the masked events
                                deleted instead of masked, F_sigma mined again, Ghost and hiding failure per method

Generation 11 (preregistration section 32), run with --generation=11: the cells of g9-seq1-new that generation 9 had
not finished, on the code of generation 9 with time-limit checks added to FPH, DBPH and SSPH of Zhao et al. (only
src/main/java/hidenosp/baseline/Zhao2025.java differs). Without those checks SSPH ran past the limit of 1800 s per
method and set, up to about 24,000 s on one set.

    g11-seq1-new                the cells of g9-seq1-new, cell for cell; a cell with a complete file of this machine,
                                from either generation, is done, so only the unfinished ones run

Generation 12 (preregistration section 33), run with --generation=12: the cells of g9-ilpinst and g9-ilpgap with the
exhaustive search of ILPINST stopped after 600 s per instance (--exactTimeLimit=600). Without that limit cell 27 of
g9-ilpinst ran for more than a day on one instance. Only src/main/java/hidenosp/exp/IlpInstances.java differs from
generation 11. The option is part of the cell, so a file of generation 9 never makes a cell of generation 12 done.

    g12-ilpinst                 the cells of g9-ilpinst, cell for cell, plus exactTimeLimit=600
    g12-ilpgap                  the cells of g9-ilpgap, cell for cell, plus exactTimeLimit=600; each solves the
                                instances of the g12-ilpinst cell of the same options

Generation 13 (preregistration section 36), run with --generation=13: the running time under HIDE-SEQ with r = 1 and
five sensitive patterns, on the cells whose counts tools/seq_minimum.py reads. CUT-HIDE gives each sequence a set of
masks of least size there (preregistration section 35), and no timed row existed for several patterns with r = 1.

    g13-steps-seq5              SC6STEPS with r = 1 on the five-pattern cells of g9-seq1-s5 and g9-seq1-new: cut-hide,
                                cut-hide-seq-greedy (the earlier rule), fph and dbph
    g13-steps-seq5-ssph         the same cells with ssph alone; DROPPED before any of its cells ran (preregistration section 37),
                                kept here as the record of what was planned

Generation 14 (preregistration section 40), run with --generation=14: the running time of CUT-HIDE without F_sigma(D)
and of the release without mask symbols, each in one session with the methods that read no F_sigma(D) either.

    g14-steps-s1                SC6STEPS on the cells of g10-del (HIDE-DB, one pattern): CUT-HIDE with and without
                                F_sigma(D), hha and dbsh, each keeping the symbols and each deleting the events
    g14-steps-s5                the same methods on the cells of g3-sc3-s5 (five patterns)
    g14-steps-s10               the cells of g3-sc3-s10 (ten patterns, the second size of the timing table): the four
                                methods that keep the symbols

A cell is done when results-invariant/ holds a complete file of its scenario whose run stamp names
THIS machine and whose options line names the cell (SC1 writes no options line: scenario, machine and
seed). Files of other machines never count, so a new machine reruns everything. A cell whose run
failed is recorded in results-invariant/campaign_<machine>/cells.tsv and is not retried unless
--retry-failed is given; a failure is a result too, and retrying it on every resume would spend the
machine on the same failure again.

After each cell the new result files, the cell's console log (with the repository root and the home
folder replaced by <repository> and <home>) and the ledger are committed, and the commit is pushed to
the campaign branch. A failed push only warns; the commit leaves with the next push. With
--report-ps1, one status line per cell goes to the run-status channel through its report.ps1.

lock writes results-invariant/campaign_<machine>/ENV_LOCK.json: the machine, the JDK (runtime version
and vendor) and the tree hashes of src/ and pom.xml. run refuses when any of them differs from the
lock, so one campaign never mixes two JDKs or two versions of the measured code.

A later generation runs batches that need code written after the first lock. It has its own folder
results-invariant/campaign_<machine>_g<G>/ (lock, ledger, logs), and its lock is written only when the
machine, the host name and the JDK (runtime version and vendor) equal those of the generation before:
only the measured code may differ. Every batch belongs to exactly one generation, and run refuses a
batch under another generation, so old cells are never rerun with new code by mistake.

Exit status: 0 when the batch ran (failed cells are reported, not fatal), 1 on a refused lock or a
bad argument, 2 when the self-test fails.
"""
import csv
import datetime
import io
import json
import os
import platform
import re
from collections import defaultdict
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Instance files carry window contents in one field, far beyond the default limit of 131072 characters.
# 2**31 - 1 is the largest value a C long accepts on every platform (Windows included).
csv.field_size_limit(2**31 - 1)

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
import run as run_tool  # noqa: E402
import sc3_commands as sc3  # noqa: E402

HEAP = "-Xmx8g"
PARETO_HEAP = "-Xmx32g"          # preregistration section 18; the method batches keep -Xmx8g
OPT_SIZES = "8,16"
# Generation 3: the batches whose methods or measures read S-plus, rerun with the corrected rule.
CLOSURE_BATCHES = ("sc3-s1", "sc3-s5", "sc3-s10", "sc3-s20", "sc3-degenerate", "sc3-refine", "sc3-stop",
                   "sc3lost", "sc3cert", "sc3opt")
CLOSURE_OPTION = ("closure", "necessary")
# The scenarios whose methods or measures read S-plus. A cell of theirs without a closure option is a cell of the
# earlier rule: it runs with --closure=subsequence and is done only by a file whose "# closure" header line is
# subsequence or absent (files written before the rule existed carry no such line).
CLOSURE_SCENARIOS = ("SC3", "SC3LOST", "SC3CERT", "SC3OPT", "SC6", "SC4", "SC4LOST",
                     "SC3SENS", "SC3ROB", "SC3REP", "SC4R", "SC3WIDE", "SC6STEPS", "SC6SYN", "EXPOSE", "SC3GAPS",
                     "SC4Z", "ILPINST", "SC5")
EARLIER_RULE = "subsequence"
HEADER_RULE = "# closure "
BATCHES = ("sc1", "sc2", "sc3-s1", "sc3-s5", "sc3-s10", "sc3-s20", "sc3-degenerate", "sc3-refine",
           "sc3lb", "sc3opt", "sc3-pareto", "sc3-stop", "sc3lost", "sc3cert", "sc6")
# The generation a batch belongs to (preregistration section 19 opened the second).
GENERATION = {b: "1" for b in BATCHES}
GENERATION.update({"sc3-stop": "2", "sc3lost": "2", "sc3cert": "2", "sc6": "2"})
BATCHES = BATCHES + tuple("g3-" + b for b in CLOSURE_BATCHES)
GENERATION.update({"g3-" + b: "3" for b in CLOSURE_BATCHES})
# Generation 4 (preregistration section 22): HIDE-SEQ and gaps with g- > 0, closure rule necessary.
NEW_GAPS = (("1", "2"), ("1", "3"))
SEQ_METHODS = "cut-hide-rw-ls,cut-hide-rw,cut-hide,hha,hha-emb,dbsh,sbsh-r1,sbsh-rmax,occurrence"
# The scope fixed by the author (preregistration section 22): the comparison at r = 2, the small instances at r = 1.
LIMITS = ("2",)
SMALL_LIMITS = ("1",)
G4_BATCHES = ("g4-sc1gap", "g4-sc2gap", "g4-sc4-s1", "g4-sc4-s5", "g4-sc4lost",
              "g4-gap-s1", "g4-gap-s5", "g4-gap-s10", "g4-gap-s20", "g4-gap-degenerate", "g4-sc6")
BATCHES = BATCHES + G4_BATCHES
GENERATION.update({b: "4" for b in G4_BATCHES})
# Generation 5 (preregistration section 22.7): the only batch whose code changed with the fix of CUT-HIDE under
# HIDE-SEQ with several patterns. Its result files of generation 4 moved to results-invariant/superseded/.
G5_BATCHES = ("g5-sc4-s5",)
# A later batch that reruns an earlier one cell for cell, after a fix of the code that batch runs: later -> earlier.
RERUNS = {"g5-sc4-s5": "g4-sc4-s5"}
BATCHES = BATCHES + G5_BATCHES
GENERATION.update({b: "5" for b in G5_BATCHES})
# Generation 6 (preregistration section 22.8): the same batch after the per-sequence greedy of CUT-HIDE scores a position
# by its exact drop. Its result files of generation 5 moved to results-invariant/superseded/g5-sc4-s5/.
G6_BATCHES = ("g6-sc4-s5",)
RERUNS["g6-sc4-s5"] = "g5-sc4-s5"
BATCHES = BATCHES + G6_BATCHES
GENERATION.update({b: "6" for b in G6_BATCHES})
# Generation 7 (preregistration section 23): the experiments reopened after the reviews, lots A, B, C, F and G. Each
# writes under a scenario prefix of its own (SC3SENS, SC3ROB, SC2REP, SC3REP, SC4R), so that no table of SC3 or SC4
# reads its rows.
UNIFORM = "cut-hide-uniform"     # lot A: the minimum solution with uniform weights
# Lot B: one constant of CUT-HIDE at half and twice its value, the others at their defaults; the plain key is the
# control, whose rows must equal those of SC3.
CONSTANTS = ",".join(["cut-hide-rw-ls"] + ["cut-hide-rw-ls@%s" % v for v in (
    "krw3", "krw12", "tau2", "tau8", "passes25", "passes100", "recv15", "recv60")])
EPSILONS = ("0.25", "1.0")       # lot B: epsilon at half and twice 0.5
ROB_METHODS = "cut-hide-rw-ls,hha,dbsh,sbsh-r1,sbsh-rmax"   # lot F: CUT-HIDE and the four baselines
OTHER_LIMITS = ("3",)            # lot G
REP_TABLES = (("config/configuration_groups_rep.tsv", "distinct"),
              ("config/configuration_groups_rep_repeated.tsv", "repeated"))   # lot C, written from SC2REP
G7_BATCHES = ("g7-sens-uniform", "g7-rep-sc2", "g7-rep-s1", "g7-rep-s5", "g7-rep-s10", "g7-rep-s20",
              "g7-rep-degenerate", "g7-rep-stop", "g7-seq3-s1", "g7-seq3-s5", "g7-rob-s1", "g7-rob-s5",
              "g7-rob-s10", "g7-rob-s20", "g7-sens-constants", "g7-sens-epsilon")
BATCHES = BATCHES + G7_BATCHES
GENERATION.update({b: "7" for b in G7_BATCHES})
# Generation 8 (preregistration sections 23.9 and 23.10): the repeated-item cells, cell for cell, of every batch whose
# CUT-HIDE rows come from the HIDE-DB greedy for several patterns, after that greedy scores by the exact drop (their earlier
# files move to results-invariant/superseded/g8-hidedb-exactdrop/ first); and SC3WIDE, hiding under a wider constraint.
G8_SOURCES = {"g8-sc3-s5": "g3-sc3-s5", "g8-sc3-s10": "g3-sc3-s10", "g8-sc3-s20": "g3-sc3-s20",
              "g8-sc3-refine": "g3-sc3-refine", "g8-sc3opt": "g3-sc3opt", "g8-gap-s5": "g4-gap-s5",
              "g8-gap-s10": "g4-gap-s10", "g8-gap-s20": "g4-gap-s20", "g8-sc6": "g4-sc6", "g8-rob-s5": "g7-rob-s5",
              "g8-rob-s10": "g7-rob-s10", "g8-rob-s20": "g7-rob-s20", "g8-rep-s5": "g7-rep-s5", "g8-rep-s10": "g7-rep-s10"}
WIDE = (("g8-wide-2x", "2x"), ("g8-wide-inf", "inf"))
# Lot B extended (preregistration section 23.11): the divisor d of tau = max(1, m / d) beyond 2, 4 and 8; 10^9 gives tau = 1.
TAU_GRID = ",".join("cut-hide-rw-ls@tau%s" % v for v in ("16", "64", "1000000000"))
G8_BATCHES = tuple(G8_SOURCES) + tuple(b for b, _ in WIDE) + ("g8-sens-tau",)
BATCHES = BATCHES + G8_BATCHES
GENERATION.update({b: "8" for b in G8_BATCHES})
RERUNS.update(G8_SOURCES)
# Generation 9 (second revision): the experiment groups of the revision, each under a scenario of its own.
STEP_METHODS = "cut-hide,cut-hide-rw,cut-hide-rw-ls,hha,dbsh,sbsh-r1,sbsh-rmax"
PASS_CAPS = ("5", "10", "25")    # local-search passes; 0 is cut-hide-rw and 50 is cut-hide-rw-ls
STEP_METHODS_S1 = ("cut-hide,cut-hide-rw," + ",".join("cut-hide-rw-ls@passes" + p for p in PASS_CAPS)
                   + ",cut-hide-rw-ls,hha,dbsh,sbsh-r1,sbsh-rmax")
ZHAO_METHODS = "cut-hide-rw-ls,cut-hide,fph,dbph,ssph,ssph-watched"
# The batches g9-seq1-s5 and g9-seq1-new leave out ssph-watched (preregistration, section 30): it is not an algorithm of
# Zhao et al. and took 89% of the time of g9-seq1-s1. A result file run with ZHAO_METHODS also counts for these cells.
ZHAO_METHODS_NO_WATCHED = "cut-hide-rw-ls,cut-hide,fph,dbph,ssph"
EXPOSE_METHODS = "hha-original,dbsh-original,sbsh-original-r1,sbsh-original-rmax"
GAPS_METHODS = "cut-hide,cut-hide-rw-ls,hha,dbsh,sbsh-r1,sbsh-rmax"
GAP_WIDTHS = (("g9-gaps-g", 1), ("g9-gaps-2x", 2), ("g9-gaps-4x", 4), ("g9-gaps-inf", 0))   # 0: infinity
NEW_TABLES = (("config/configuration_groups_new.tsv", "distinct"),
              ("config/configuration_groups_new_repeated.tsv", "repeated"))
# The medical scenario on the Foursquare check-ins: the health-care venue categories of the New York file, read from its
# item labels (Drugstore / Pharmacy = 75, Medical Center = 141; Medical School = 142 is a school and has 53 check-ins).
MEDICAL_ITEMS = "75,141"
MEDICAL_DATASET = "datasets/foursquare_nyc.txt"
MEDICAL_SIGMA = "400"
SYN_BASE = (("sequences", "10000"), ("length", "50"), ("items", "50"), ("zipf", "1.0"), ("gmax", "2"),
            ("sensitiveSize", "5"))
SYN_SWEEP = (("sequences", ("1000", "100000")), ("length", ("20", "100", "200")),
             ("sensitiveSize", ("1", "10", "20", "50")), ("gmax", ("1", "4", "8")), ("items", ("10", "200")),
             ("zipf", ("0.5", "1.5")))
ILP_SETS = "1"                   # the first set of each stratum, as SC6
ILP_SHAPES = (("window", "15,30,60"), ("carrying", "5,10"), ("without", "5,10"), ("sensitiveSize", "1,5"),
              ("exact", "true"))
# Every shape of ILP_SHAPES is solved, window 60 with five sensitive patterns included: it closes in seconds on some
# datasets and not within the limit on others, and a solve stopped by the limit is reported with its bound.
ILP_SOLVER = (("timeLimit", "600"), ("workers", "8"), ("extra", "0,1,2"))
G9_BATCHES = ("g9-steps-s1", "g9-steps-s10", "g9-steps-new", "g9-steps-seq1", "g9-syn",
              "g9-expose-s1", "g9-expose-s5", "g9-expose-s10", "g9-expose-s20", "g9-expose-new", "g9-expose-medical",
              "g9-gaps-g", "g9-gaps-2x", "g9-gaps-4x", "g9-gaps-inf", "g9-seq1-s1", "g9-seq1-s5", "g9-seq1-new",
              "g9-ilpinst", "g9-ilpgap")
NEW_TABLE_BATCHES = ("g9-steps-new", "g9-expose-new", "g9-seq1-new")
BATCHES = BATCHES + G9_BATCHES
GENERATION.update({b: "9" for b in G9_BATCHES})
# Generation 10 (preregistration section 25): lots decided after generation 9 had started.
G10_BATCHES = ("g10-steps", "g10-sc6", "g10-rep", "g10-del")
# g10-steps: every timed cell of generation 9 (SC6STEPS and SC6SYN), with one or several sensitive patterns. The code of
# CUT-HIDE changed after they were measured (preregistration sections 27 and 28: the weight step restricted to the
# sequences holding the sensitive pattern, iteration 0 of the adaptive weight read off its index, and the band and
# watched patterns that cannot weigh on a maskable position left out of the index), so their times no longer describe
# the code. Run again whole, every method, so that all methods of a cell share a session. The g9 files moved to
# results/superseded/g10-cut-hide-retimed/.
# g10-sc6: the cells of g4-sc6 (SC6, the earlier timing table), again for the same reason; the g4-sc6 and g8-sc6 files
# moved to the same folder.
STEP_RETIMED = ("g9-steps-s1", "g9-steps-s10", "g9-steps-new", "g9-steps-seq1", "g9-syn")
WEIGHT_OPTION = ("weights", "holders")
REP_COPIES = ("1", "2", "3", "4", "6")
REP_DATASET = "planted-N2000-L60-I200-s1.0-K10-f0.03-c%s"
BATCHES = BATCHES + G10_BATCHES
GENERATION.update({b: "10" for b in G10_BATCHES})
RERUNS["g10-sc6"] = "g4-sc6"
# Generation 11 (preregistration section 32): the unfinished cells of g9-seq1-new with time-limit checks in the methods of
# Zhao et al. Its lock follows the lock of generation 10, whose file this branch carries; only the measured code differs.
G11_BATCHES = ("g11-seq1-new",)
BATCHES = BATCHES + G11_BATCHES
GENERATION.update({b: "11" for b in G11_BATCHES})
RERUNS["g11-seq1-new"] = "g9-seq1-new"
NEW_TABLE_BATCHES = NEW_TABLE_BATCHES + G11_BATCHES
# Generation 12 (preregistration section 33): ILPINST and ILPGAP with the exhaustive search stopped at a time limit per
# instance. Its lock follows the lock of generation 11, whose file this branch carries; only the measured code differs.
EXACT_LIMIT = ("exactTimeLimit", "600")
G12_BATCHES = ("g12-ilpinst", "g12-ilpgap")
BATCHES = BATCHES + G12_BATCHES
GENERATION.update({b: "12" for b in G12_BATCHES})
# Generation 13 (preregistration section 36): the timed lot of HIDE-SEQ with r = 1 and five sensitive patterns. Its lock
# follows the lock of generation 12; only the measured code differs.
SEQ5_METHODS = "cut-hide,cut-hide-seq-greedy,fph,dbph"
SEQ5_SSPH = "ssph"
G13_BATCHES = ("g13-steps-seq5", "g13-steps-seq5-ssph")
BATCHES = BATCHES + G13_BATCHES
GENERATION.update({b: "13" for b in G13_BATCHES})
# Generation 14 (preregistration section 40): the timed lots of CUT-HIDE without F_sigma(D) and of the release without
# mask symbols. SBSH in the repeated form is not timed: it mines F_sigma(D) again before every later round.
KEEPING_S1 = "cut-hide-rw-ls,cut-hide-uniform,hha,dbsh"
KEEPING = "cut-hide,cut-hide-uniform,hha,dbsh"
DELETING = "cut-hide-deleting,cut-hide-uniform-deleting,hha-deleting,dbsh-deleting"
G14_LOTS = {"g14-steps-s1": (1, KEEPING_S1 + "," + DELETING), "g14-steps-s5": (5, KEEPING + "," + DELETING),
            "g14-steps-s10": (10, KEEPING)}
G14_BATCHES = tuple(G14_LOTS)
BATCHES = BATCHES + G14_BATCHES
GENERATION.update({b: "14" for b in G14_BATCHES})
# What a later generation must share with the one before: only the measured code may differ.
CARRIED_KEYS = ("machine", "hostname", "java_runtime_version", "java_vendor")
LOCKED_KEYS = ("machine", "hostname", "java_runtime_version", "java_vendor", "source_tree", "pom")
LEDGER_COLUMNS = ("time_utc", "batch", "cell", "exit", "outcome", "result_files", "log", "path_replacements")
SC2_TABLES = (("config/configuration_groups.tsv", "pool"),
              ("config/configuration_groups_repeated.tsv", "repeated"))
# The run stamp of RunId, as tools/check_results.py reads it: time _ machine _ revision _ s<seed>.
STAMP = re.compile(r"^# run (\d{8}-\d{6}(?:-\d{3})?)_([^_]+)_(.+)_s(-?\d+)$")
CELL_KEYS = ("dataset", "format", "sigma", "gmin", "gmax", "maxPatternLength", "setsPerStratum",
             "sensitiveSize", "patternKind")


# ---------------------------------------------------------------- the plan

def sc2_cells(root):
    cells = []
    for name, profile in SC2_TABLES:
        kind = "distinct" if profile == "pool" else "repeated"
        for group in sc3.GROUPS:
            for c in sc3.read_table(root / name, kind, group):
                cells.append({"dataset": c["dataset"], "format": "SPMF", "sigma": c["sigma"], "gmin": c["gmin"],
                              "gmax": c["gmax"], "maxPatternLength": "4", "profile": profile})
    return cells


def gap_sc2_cells(root):
    """SC2 at every new gap, for every (dataset, sigma) of the two locked group tables (preregistration section 22.3)."""
    cells = []
    for name, profile in SC2_TABLES:
        kind = "distinct" if profile == "pool" else "repeated"
        pairs = []
        for group in sc3.GROUPS:
            for c in sc3.read_table(root / name, kind, group):
                if (c["dataset"], c["sigma"]) not in pairs:
                    pairs.append((c["dataset"], c["sigma"]))
        pairs.sort(key=lambda d: (d[0], int(d[1])))
        for gmin, gmax in NEW_GAPS:
            for dataset, sigma in pairs:
                cells.append({"dataset": dataset, "format": "SPMF", "sigma": sigma, "gmin": gmin, "gmax": gmax,
                              "maxPatternLength": "4", "profile": profile})
    return cells


def seq_cell(c, r):
    """The SC4 (HIDE-SEQ) cell of an SC3 cell at the per-sequence limit r (preregistration section 22.2)."""
    options = {k: c[k] for k in sc3.IDENTITY if k not in ("pareto", "methods")}
    options.update({"methods": SEQ_METHODS, "r": r})
    return cell("SC4", options, extra=[CLOSURE_OPTION])


def gap_tables(root):
    for name, _ in sc3.GAP_TABLES:
        if not (root / name).is_file():
            raise ValueError("%s is missing: the g- > 0 cells come from the group tables of preregistration section 22.3, "
                             "written from the SC2 files of batch g4-sc2gap and locked by commit"
                             % Path(name).as_posix())
    return sc3.GAP_TABLES


def cell(scenario, options, heap=HEAP, extra=()):
    """One run: scenario, ordered options (name -> value), JVM heap."""
    return {"scenario": scenario, "options": list(options.items()) + list(extra), "heap": heap}


def rep_tables(root):
    for name, _ in REP_TABLES:
        if not (root / name).is_file():
            raise ValueError("%s is missing: the cells of lot C come from the group tables of preregistration section 23, "
                             "written from the SC2REP files and locked by commit" % Path(name).as_posix())
    return REP_TABLES


def g7_cells(root, batch):
    """The cells of generation 7 (preregistration section 23), or None for a batch of another generation."""
    def sc3_like(scenario, c, methods, extra=()):
        options = {k: c[k] for k in sc3.IDENTITY}
        options["methods"] = methods
        return cell(scenario, options, extra=[("epsilon", "0.5")] + list(extra) + [CLOSURE_OPTION])
    if batch == "g7-sens-uniform":
        return [sc3_like("SC3SENS", c, UNIFORM) for c in sc3.planned(root, 1)]
    if batch == "g7-sens-constants":
        return [sc3_like("SC3SENS", c, CONSTANTS) for c in sc3.planned(root, 1)]
    if batch == "g7-sens-epsilon":
        out = []
        for c in sc3.planned(root, 1):
            for eps in EPSILONS:
                options = {k: c[k] for k in sc3.IDENTITY}
                options["methods"] = "cut-hide-rw-ls"
                out.append(cell("SC3SENS", options, extra=[("epsilon", eps), CLOSURE_OPTION]))
        return out
    match = re.fullmatch(r"g7-rob-s(\d+)", batch)
    if match:
        return [sc3_like("SC3ROB", c, ROB_METHODS) for c in sc3.planned(root, int(match.group(1)))]
    if batch in ("g7-seq3-s1", "g7-seq3-s5"):
        source = (sc3.planned(root, 1) + sc3.planned(root, 1, group="degenerate")) if batch == "g7-seq3-s1" \
            else sc3.planned(root, 5)
        out = []
        for c in source:
            for r in OTHER_LIMITS:
                options = {k: c[k] for k in sc3.IDENTITY if k not in ("pareto", "methods")}
                options.update({"methods": SEQ_METHODS, "r": r})
                out.append(cell("SC4R", options, extra=[CLOSURE_OPTION]))
        return out
    if batch == "g7-rep-sc2":
        cells = []
        for name, kind in rep_tables(root):
            profile = "pool" if kind == "distinct" else "repeated"
            for group in sc3.GROUPS:
                for c in sc3.read_table(root / name, kind, group):
                    cells.append(cell("SC2REP", {"dataset": c["dataset"], "format": "SPMF", "sigma": c["sigma"],
                                                 "gmin": c["gmin"], "gmax": c["gmax"], "maxPatternLength": "4",
                                                 "profile": profile}))
        return cells
    match = re.fullmatch(r"g7-rep-s(\d+)", batch)
    if match:
        return [cell("SC3REP", {k: c[k] for k in sc3.IDENTITY}, extra=[CLOSURE_OPTION])
                for c in sc3.planned(root, int(match.group(1)), tables=rep_tables(root))]
    if batch == "g7-rep-degenerate":
        return [cell("SC3REP", {k: c[k] for k in sc3.IDENTITY}, extra=[CLOSURE_OPTION])
                for c in sc3.planned(root, 1, group="degenerate", tables=rep_tables(root))]
    if batch == "g7-rep-stop":
        return [cell("SC3REP", {k: c[k] for k in sc3.IDENTITY}, extra=[CLOSURE_OPTION]) for size in (1, 5, 10, 20)
                for c in sc3.planned(root, size, stop=True, tables=rep_tables(root))]
    return None


def g8_cells(root, batch):
    """The cells of generation 8 (preregistration sections 23.9, 23.10), or None for a batch of another generation."""
    if batch in G8_SOURCES:
        cells = [c for c in batch_cells(root, G8_SOURCES[batch]) if dict(c["options"]).get("patternKind") == "repeated"]
        if batch == "g8-sc6":
            cells = [c for c in cells if dict(c["options"]).get("sensitiveSize") == "10"]
        return cells
    for name, width in WIDE:
        if batch == name:
            out = []
            for c in sc3.planned(root, 1):
                options = {k: c[k] for k in sc3.IDENTITY}
                options["methods"] = ROB_METHODS
                hide = "inf" if width == "inf" else str(2 * int(c["gmax"]))
                out.append(cell("SC3WIDE", options, extra=[("epsilon", "0.5"), ("hideGmax", hide), CLOSURE_OPTION]))
            return out
    if batch == "g8-sens-tau":
        out = []
        for c in sc3.planned(root, 1):
            options = {k: c[k] for k in sc3.IDENTITY}
            options["methods"] = TAU_GRID
            out.append(cell("SC3SENS", options, extra=[("epsilon", "0.5"), CLOSURE_OPTION]))
        return out
    return None


def new_tables(root):
    for name, _ in NEW_TABLES:
        if not (root / name).is_file():
            raise ValueError("%s is missing: the cells of the event logs added in the revision come from the group tables "
                             "written from the SC2NEW files (tools/preregistered_analysis.py --write-new-groups) and "
                             "locked by commit" % Path(name).as_posix())
    return NEW_TABLES


def new_cells(root, size):
    """The cells of the event logs added in the revision at one size: every group, since there are only four logs."""
    out = []
    for group in sc3.GROUPS:
        out.extend(sc3.planned(root, size, group=group, tables=new_tables(root)))
    return out


def steps_cell(c, methods, extra=()):
    options = {k: c[k] for k in CELL_KEYS}
    return cell("SC6STEPS", options, extra=[("methods", methods), ("timeLimit", "1800"), ("repeats", "3")]
                + list(extra) + [CLOSURE_OPTION])


def expose_cell(c):
    return cell("EXPOSE", {k: c[k] for k in CELL_KEYS},
                extra=[("methods", EXPOSE_METHODS), ("timeLimit", "1800"), CLOSURE_OPTION])


def zhao_cell(c, methods=ZHAO_METHODS):
    options = {k: c[k] for k in sc3.IDENTITY if k not in ("pareto", "methods")}
    options.update({"methods": methods, "r": "1"})
    return cell("SC4Z", options, extra=[CLOSURE_OPTION])


def ilp_options(c):
    options = {k: c[k] for k in CELL_KEYS if k not in ("sensitiveSize", "setsPerStratum")}
    options["setsPerStratum"] = ILP_SETS
    return options


def hide_width(gmax, factor):
    """G of SC3GAPS: factor x g+, infinity for factor 0; at g+ = 0 the grid is 0, 1, 2, infinity."""
    if factor == 0:
        return "inf"
    g = int(gmax)
    return str(factor * g) if g > 0 else str({1: 0, 2: 1, 4: 2}[factor])


def g9_cells(root, batch):
    """The cells of generation 9 (second revision), or None for a batch of another generation."""
    if batch == "g9-steps-s1":
        return [steps_cell(c, STEP_METHODS_S1) for c in sc3.planned(root, 1)]
    if batch == "g9-steps-s10":
        return [steps_cell(c, STEP_METHODS) for c in sc3.planned(root, 10)]
    if batch == "g9-steps-new":
        return ([steps_cell(c, STEP_METHODS_S1) for c in new_cells(root, 1)]
                + [steps_cell(c, STEP_METHODS) for c in new_cells(root, 10)])
    if batch == "g9-steps-seq1":
        return [steps_cell(c, ZHAO_METHODS, extra=[("r", "1")]) for c in sc3.planned(root, 1)]
    if batch == "g9-syn":
        points = [dict(SYN_BASE)]
        for name, values in SYN_SWEEP:
            for v in values:
                points.append(dict(dict(SYN_BASE), **{name: v}))
        return [cell("SC6SYN", p, extra=[("methods", STEP_METHODS), ("timeLimit", "1800"), ("repeats", "3"),
                                         CLOSURE_OPTION]) for p in points]
    match = re.fullmatch(r"g9-expose-s(\d+)", batch)
    if match:
        return [expose_cell(c) for c in sc3.planned(root, int(match.group(1)))]
    if batch == "g9-expose-new":
        return [expose_cell(c) for size in (1, 5) for c in new_cells(root, size)]
    if batch == "g9-expose-medical":
        return [cell("EXPOSE", {"dataset": MEDICAL_DATASET, "format": "SPMF", "sigma": MEDICAL_SIGMA, "gmin": "0",
                                "gmax": g, "maxPatternLength": "3"},
                     extra=[("sensitiveItems", MEDICAL_ITEMS), ("methods", EXPOSE_METHODS + ",cut-hide-rw-ls"),
                            ("timeLimit", "1800"), CLOSURE_OPTION]) for g in ("1", "3")]
    for name, factor in GAP_WIDTHS:
        if batch == name:
            out = []
            for c in sc3.planned(root, 1):
                options = {k: c[k] for k in sc3.IDENTITY}
                options["methods"] = GAPS_METHODS
                out.append(cell("SC3GAPS", options, extra=[("epsilon", "0.5"), ("hideGmax", hide_width(c["gmax"], factor)),
                                                           CLOSURE_OPTION]))
            return out
    if batch == "g9-seq1-s1":
        return [zhao_cell(c) for c in sc3.planned(root, 1)]
    if batch == "g9-seq1-s5":
        return [zhao_cell(c, ZHAO_METHODS_NO_WATCHED) for c in sc3.planned(root, 5)]
    if batch == "g9-seq1-new":
        return [zhao_cell(c, ZHAO_METHODS_NO_WATCHED) for size in (1, 5) for c in new_cells(root, size)]
    if batch == "g9-ilpinst":
        return [cell("ILPINST", ilp_options(c), extra=list(ILP_SHAPES) + [CLOSURE_OPTION]) for c in sc3.planned(root, 1)]
    if batch == "g9-ilpgap":
        return [cell("ILPGAP", ilp_options(c), extra=list(ILP_SHAPES) + [CLOSURE_OPTION] + list(ILP_SOLVER))
                for c in sc3.planned(root, 1)]
    return None


def g10_cells(root, batch):
    """The cells of generation 10 (preregistration section 25), or None for a batch of another generation."""
    if batch == "g10-steps":
        return [dict(c, options=c["options"] + [WEIGHT_OPTION]) for b in STEP_RETIMED for c in g9_cells(root, b)]
    if batch == "g10-sc6":
        return batch_cells(root, "g4-sc6")
    if batch == "g10-rep":
        out = []
        for g in ("1", "3"):
            for c in REP_COPIES:
                base = {"dataset": REP_DATASET % c, "format": "SPMF", "sigma": "40", "gmin": "0", "gmax": g,
                        "maxPatternLength": "4", "setsPerStratum": "4", "sensitiveSize": "1", "patternKind": "distinct",
                        "sensitivePool": "planted"}
                out.append(cell("EXPOSE", base, extra=[("methods", EXPOSE_METHODS), ("timeLimit", "1800"),
                                                       CLOSURE_OPTION]))
                out.append(cell("SC3", dict(base, pareto="false", methods=GAPS_METHODS),
                                extra=[("timeLimit", "1800"), ("epsilon", "0.5"), CLOSURE_OPTION]))
        return out
    if batch == "g10-del":
        # The same draws and method runs as the control of SC3GAPS (G = g+): its main file and its deleted-support rows
        # are what the correctness checks of preregistration section 25 compare SC5 with.
        return [cell("SC5", {k: v for k, v in c["options"] if k != "hideGmax"}) for c in g9_cells(root, "g9-gaps-g")]
    return None


def seq5_cells(root):
    """The five-pattern cells of the group tables, earlier logs then the logs added in the revision."""
    return list(sc3.planned(root, 5)) + new_cells(root, 5)


def ilp_source(c):
    """The ILPINST cell whose instances an ILPGAP cell solves."""
    solver = {k for k, _ in ILP_SOLVER}
    return dict(c, scenario="ILPINST", options=[kv for kv in c["options"] if kv[0] not in solver])


def batch_cells(root, batch):
    if batch.startswith("g10-"):
        cells = g10_cells(root, batch)
        if cells is not None:
            return cells
    if batch == "g11-seq1-new":
        return batch_cells(root, "g9-seq1-new")
    if batch in G13_BATCHES:
        methods = SEQ5_SSPH if batch.endswith("-ssph") else SEQ5_METHODS
        return [steps_cell(c, methods, extra=[("r", "1"), WEIGHT_OPTION]) for c in seq5_cells(root)]
    if batch in G14_LOTS:
        size, methods = G14_LOTS[batch]
        return [steps_cell(c, methods, extra=[WEIGHT_OPTION]) for c in sc3.planned(root, size)]
    if batch == "g12-ilpinst":
        return [cell("ILPINST", ilp_options(c), extra=list(ILP_SHAPES) + [CLOSURE_OPTION, EXACT_LIMIT])
                for c in sc3.planned(root, 1)]
    if batch == "g12-ilpgap":
        return [cell("ILPGAP", ilp_options(c), extra=list(ILP_SHAPES) + [CLOSURE_OPTION, EXACT_LIMIT] + list(ILP_SOLVER))
                for c in sc3.planned(root, 1)]
    if batch.startswith("g9-"):
        cells = g9_cells(root, batch)
        if cells is not None:
            return cells
    if batch.startswith("g8-"):
        cells = g8_cells(root, batch)
        if cells is not None:
            return cells
    if batch.startswith("g7-"):
        cells = g7_cells(root, batch)
        if cells is not None:
            return cells
    if batch.startswith("g3-") and batch[3:] in CLOSURE_BATCHES:
        return [dict(c, options=c["options"] + [CLOSURE_OPTION]) for c in batch_cells(root, batch[3:])]
    if batch in ("g5-sc4-s5", "g6-sc4-s5"):
        return batch_cells(root, "g4-sc4-s5")
    if batch == "g4-sc6":
        return [dict(c, options=c["options"] + [CLOSURE_OPTION]) for c in batch_cells(root, "sc6")]
    if batch == "g4-sc1gap":
        return [cell("SC1GAP", {"trials": "3000", "seed": "2026"})]
    if batch == "g4-sc2gap":
        return [cell("SC2", c) for c in gap_sc2_cells(root)]
    if batch == "g4-sc4-s1":
        return [seq_cell(c, r) for c in sc3.planned(root, 1) + sc3.planned(root, 1, group="degenerate")
                for r in LIMITS]
    if batch == "g4-sc4-s5":
        return [seq_cell(c, r) for c in sc3.planned(root, 5) for r in LIMITS]
    if batch == "g4-sc4lost":
        return [cell("SC4LOST", {k: c[k] for k in CELL_KEYS if k != "sensitiveSize"},
                     extra=[("rs", ",".join(SMALL_LIMITS)), CLOSURE_OPTION]) for c in sc3.planned(root, 1)]
    match = re.fullmatch(r"g4-gap-s(\d+)", batch)
    if match:
        return [cell("SC3", {k: c[k] for k in sc3.IDENTITY}, extra=[CLOSURE_OPTION])
                for c in sc3.planned(root, int(match.group(1)), tables=gap_tables(root))]
    if batch == "g4-gap-degenerate":
        return [cell("SC3", {k: c[k] for k in sc3.IDENTITY}, extra=[CLOSURE_OPTION])
                for c in sc3.planned(root, 1, group="degenerate", tables=gap_tables(root))]
    if batch == "sc1":
        return [cell("SC1", {"trials": "1500", "seed": "2026"})]
    if batch == "sc2":
        return [cell("SC2", c) for c in sc2_cells(root)]
    match = re.fullmatch(r"sc3-s(\d+)", batch)
    if match:
        return [cell("SC3", {k: c[k] for k in sc3.IDENTITY}) for c in sc3.planned(root, int(match.group(1)))]
    if batch == "sc3-degenerate":
        return [cell("SC3", {k: c[k] for k in sc3.IDENTITY}) for c in sc3.planned(root, 1, group="degenerate")]
    if batch == "sc3-refine":
        return [cell("SC3", {k: c[k] for k in sc3.IDENTITY}) for size in (5, 10, 20)
                for c in sc3.planned(root, size, refine=True)]
    if batch == "sc3lb":
        return [cell("SC3LB", {k: c[k] for k in CELL_KEYS}) for size in (1, 5, 10, 20)
                for c in sc3.planned(root, size)]
    if batch == "sc3opt":
        return [cell("SC3OPT", {k: c[k] for k in CELL_KEYS}, extra=[("sequencesPerInstance", OPT_SIZES)])
                for size in (5, 10, 20) for c in sc3.planned(root, size)]
    if batch == "sc3-stop":
        return [cell("SC3", {k: c[k] for k in sc3.IDENTITY}) for size in (1, 5, 10, 20)
                for c in sc3.planned(root, size, stop=True)]
    if batch == "sc3lost":
        return [cell("SC3LOST", {k: c[k] for k in CELL_KEYS if k != "sensitiveSize"}) for c in sc3.planned(root, 1)]
    if batch == "sc3cert":
        return [cell("SC3CERT", {k: c[k] for k in CELL_KEYS if k != "sensitiveSize"}) for c in sc3.planned(root, 1)]
    if batch == "sc6":
        return [cell("SC6", {k: c[k] for k in CELL_KEYS}, extra=[("timeLimit", "1800"), ("warmups", "1")])
                for size in (1, 10) for c in sc3.planned(root, size)]
    if batch == "sc3-pareto":
        return [cell("SC3", {k: c[k] for k in sc3.IDENTITY}, heap=PARETO_HEAP) for c in sc3.planned(root, 1, front=True)]
    raise ValueError("unknown batch %s; batches: %s" % (batch, ", ".join(BATCHES)))


def label(c):
    o = dict(c["options"])
    if c["scenario"] in ("SC1", "SC1GAP"):
        return "%s trials=%s" % (c["scenario"], o["trials"])
    if c["scenario"] == "SC6SYN":
        return "SC6SYN N=%s L=%s I=%s s=%s g+=%s H=%s" % (o["sequences"], o["length"], o["items"], o["zipf"], o["gmax"],
                                                          o["sensitiveSize"]) + (
            " weights=" + o["weights"] if "weights" in o else "")
    # A planted synthetic name is not a file: its dots belong to the parameters (s1.0, f0.03), so it is kept whole.
    name = o["dataset"] if o["dataset"].startswith("planted-") else Path(o["dataset"]).stem
    parts = [c["scenario"], name, "[%s,%s]" % (o["gmin"], o["gmax"]), "sigma=%s" % o["sigma"]]
    for key, name in (("profile", ""), ("patternKind", ""), ("sensitiveSize", "S="), ("r", "r="), ("rs", "rs="),
                      ("sensitiveItems", "items="), ("window", "w="), ("carrying", "k1="),
                      ("methods", ""), ("epsilon", "eps="), ("hideGmax", "hide="), ("closure", "closure="),
                      ("sensitivePool", "pool="), ("weights", "weights="),
                      ("exactTimeLimit", "exact<=")):
        if key in o:
            value = o[key]
            if key == "methods":
                value = {"none": "pareto", sc3.REFINE: "refine", sc3.STOP: "stop", UNIFORM: "uniform",
                         CONSTANTS: "constants", ROB_METHODS: "robust",
                         TAU_GRID: "tau-grid", STEP_METHODS: "steps", STEP_METHODS_S1: "steps-passes",
                         ZHAO_METHODS: "zhao", ZHAO_METHODS_NO_WATCHED: "zhao-no-watched", EXPOSE_METHODS: "original",
                         SEQ5_METHODS: "seq-minimum", SEQ5_SSPH: "ssph",
                         KEEPING: "keeping", KEEPING_S1 + "," + DELETING: "keeping+deleting",
                         KEEPING + "," + DELETING: "keeping+deleting",
                         EXPOSE_METHODS + ",cut-hide-rw-ls": "original+cut-hide", GAPS_METHODS: "gaps"}.get(value, "methods")
            parts.append(name + value)
    return " ".join(parts)


# ---------------------------------------------------------------- what is done

def result_files(root, machine):
    """Complete files of results-invariant/ and results/ stamped with this machine: (path, scenario, options)."""
    out = []
    for tree in ("results-invariant", "results"):
        directory = root / tree
        if not directory.is_dir():
            continue
        for path in sorted(directory.iterdir()):
            if not (path.is_file() and path.name.endswith(".csv")):
                continue
            stamp, scenario, options, rule = None, None, None, EARLIER_RULE
            with io.open(path, encoding="utf-8", newline="") as handle:
                for line in handle:
                    line = line.rstrip("\r\n")
                    if not line.startswith("#"):
                        break
                    if line.startswith("# run "):
                        stamp = line[len("# run "):]
                    elif line.startswith("# scenario "):
                        scenario = line[len("# scenario "):].strip()
                    elif line.startswith("# options ") and options is None:
                        options = sc3.parse_options(line)
                    elif line.startswith(HEADER_RULE):
                        rule = line[len(HEADER_RULE):].strip()
            match = STAMP.match("# run " + stamp) if stamp else None
            if options is not None:
                options = dict(options, **{HEADER_RULE: rule})
            if match and match.group(2) == machine:
                out.append((path, scenario, options, match.group(4)))
    return out


def wanted_rule(c):
    """The closure rule a cell asks for: its closure option, or the earlier rule; None when the scenario has none."""
    if c["scenario"] not in CLOSURE_SCENARIOS:
        return None
    return dict(c["options"]).get("closure", EARLIER_RULE)


# Options that make a run cover only part of its cell (a filter or a cap on the instances solved): a file carrying one
# the cell does not name is never the cell's file, although is_done otherwise ignores options the cell leaves out.
PARTIAL_OPTIONS = ("where", "skip", "limit")
# Options that name a variant of the code: a file run with one never counts as a cell that does not ask for it.
VARIANT_OPTIONS = ("weights",)


def is_done(c, files):
    wanted = dict(c["options"])
    rule = wanted_rule(c)
    for path, scenario, options, seed in files:
        if scenario != c["scenario"]:
            continue
        if options is None:
            # SC1 writes no options line: scenario, machine and seed name the run.
            if c["scenario"] == "SC1" and seed == wanted.get("seed"):
                return path
            continue
        if rule is not None and options.get(HEADER_RULE, EARLIER_RULE) != rule:
            continue
        if c["scenario"] not in ("SC1", "SC1GAP") and not sc3.same_epsilon(wanted, options):
            continue
        if any(k in options and k not in wanted for k in PARTIAL_OPTIONS + VARIANT_OPTIONS):
            continue
        same = True
        for key, value in wanted.items():
            given = options.get(key)
            if key == "dataset" and given is not None:
                given = given.replace("\\", "/")
            if (key == "methods" and c["scenario"] == "SC4Z" and given is not None
                    and set(value.split(",")) <= set(given.split(","))):
                continue    # an SC4Z file that ran every method the cell asks for, and more, holds the cell's rows
            if given != value:
                same = False
                break
        if same:
            return path
    return None


def campaign_dir(root, machine, generation="1"):
    """results-invariant/campaign_<machine> for the first generation, campaign_<machine>_g<G> after."""
    return root / "results-invariant" / ("campaign_" + machine + ("" if generation == "1" else "_g" + generation))


def ledger_path(root, machine, generation="1"):
    return campaign_dir(root, machine, generation) / "cells.tsv"


def read_ledger(root, machine, generation="1"):
    path = ledger_path(root, machine, generation)
    if not path.is_file():
        return []
    with io.open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def failed_cells(root, machine, generation="1"):
    rows = read_ledger(root, machine, generation)
    last = {}
    for r in rows:
        last[(r["batch"], r["cell"])] = r["outcome"]
    return {k for k, v in last.items() if v == "failed"}


def stamped_machine(path):
    """The machine field of the run stamp in the header of a result file, or None."""
    try:
        with io.open(path, encoding="utf-8", newline="") as handle:
            for line in handle:
                line = line.rstrip("\r\n")
                if not line.startswith("#"):
                    return None
                match = STAMP.match(line)
                if match:
                    return match.group(2)
    except OSError:
        return None
    return None


def ledger_rows_of_every_generation(root, machine):
    """Every ledger row of this machine: the campaign directory of each generation has its own ledger."""
    base = root / "results-invariant"
    if not base.is_dir():
        return []
    out = []
    for directory in sorted(base.glob("campaign_" + machine)) + sorted(base.glob("campaign_" + machine + "_g*")):
        path = directory / "cells.tsv"
        if path.is_file():
            with io.open(path, encoding="utf-8", newline="") as handle:
                out.extend(csv.DictReader(handle, delimiter="\t"))
    return out


def orphan_files(root, machine):
    """Result files of this machine that git does not track and that no ledger row names.

    A run killed after CsvWriter has renamed its .partial file, but before the ledger row and the
    commit, leaves a COMPLETE result file behind. No later cell commits it, because do_run commits
    only the files that appeared while it ran that cell; and the campaign reads the file as a cell
    already done, so the cell never runs again. The measurement then has no exit code, no console log
    and no ledger row, and it never reaches the campaign branch. A tracked file is never reported,
    however old and whatever ledger it belongs to: git carries it, so every reader can find it.
    """
    named = set()
    for row in ledger_rows_of_every_generation(root, machine):
        named.update((row.get("result_files") or "").split())
    listing = git_out(root, "status", "--porcelain", "--untracked-files=all", "--",
                      "results", "results-invariant")
    out = []
    for line in (listing or "").splitlines():
        if not line.startswith("?? "):
            continue
        path = root / line[3:].strip().strip('"')
        if path.suffix != ".csv" or not path.is_file() or path.name in named:
            continue
        if stamped_machine(path) != machine:
            continue
        out.append(path)
    return sorted(out)


def orphan_cell(root, machine, path):
    """(batch, cell) that this one file would mark done, so the reader knows which measurement is loose."""
    files = [f for f in result_files(root, machine) if f[0] == path]
    if not files:
        return None
    for batch in BATCHES:
        try:
            cells = batch_cells(root, batch)
        except ValueError:
            continue
        for c in cells:
            if is_done(c, files):
                return batch, label(c)
    return None


def do_orphans(root, machine, delete=False):
    out = orphan_files(root, machine)
    if not out:
        print("no untracked result file of %s is missing a ledger row" % machine)
        return 0
    for path in out:
        where = orphan_cell(root, machine, path)
        print("%s: %s" % (path.relative_to(root).as_posix(),
                          "would mark cell %s of %s done" % (where[1], where[0]) if where
                          else "no planned cell matches its options"))
    if not delete:
        print("%d file(s) hold a measurement with no record. With --delete they are removed, and the"
              " batch then runs those cells again, with a log and a ledger row." % len(out))
        return 1
    for path in out:
        path.unlink()
        print("deleted %s" % path.relative_to(root).as_posix())
    return 0


def status(root, machine, batch):
    files = result_files(root, machine)
    failed = failed_cells(root, machine, GENERATION[batch])
    cells = batch_cells(root, batch)
    done = [c for c in cells if is_done(c, files)]
    gave_up = [c for c in cells if not is_done(c, files) and (batch, label(c)) in failed]
    return cells, done, gave_up


# ---------------------------------------------------------------- environment lock

def java_properties(java):
    out = subprocess.run([java, "-XshowSettings:properties", "-version"], capture_output=True, text=True)
    text = (out.stderr or "") + (out.stdout or "")
    props = dict(re.findall(r"^\s*([\w.]+) = (.*)$", text, re.M))
    return {k: v.strip() for k, v in props.items()}


def hostname():
    return os.environ.get("COMPUTERNAME") or platform.node().split(".")[0]


def ram_bytes():
    try:
        if os.name == "nt":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                            ("avail", ctypes.c_ulonglong), ("page_total", ctypes.c_ulonglong),
                            ("page_avail", ctypes.c_ulonglong), ("virtual_total", ctypes.c_ulonglong),
                            ("virtual_avail", ctypes.c_ulonglong), ("extended", ctypes.c_ulonglong)]
            s = Status()
            s.length = ctypes.sizeof(Status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
            return str(s.total)
        if platform.system() == "Darwin":
            return subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout.strip()
        with open("/proc/meminfo", encoding="utf-8") as f:
            return str(int(f.readline().split()[1]) * 1024)
    except (OSError, ValueError, AttributeError) as e:
        return "not reported: %s" % e


def git_out(root, *args):
    out = subprocess.run(["git", "-C", str(root)] + list(args), capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else None


def environment(root, machine):
    props = java_properties(run_tool.java_executable())
    mvn = "mvn.cmd" if os.name == "nt" else "mvn"
    try:
        maven = subprocess.run([mvn, "-v"], capture_output=True, text=True).stdout.strip().splitlines()[0]
    except (FileNotFoundError, IndexError):
        maven = "not found"
    return {
        "machine": machine, "hostname": hostname(), "os": platform.platform(), "architecture": platform.machine(),
        "cpu": run_tool.cpu_model(), "logical_processors": str(os.cpu_count()), "ram_bytes": ram_bytes(),
        "java_runtime_version": props.get("java.runtime.version", "unknown"),
        "java_vendor": props.get("java.vendor", "unknown"), "java_vm": props.get("java.vm.name", "unknown"),
        "maven": maven, "python": platform.python_version(),
        "source_tree": git_out(root, "rev-parse", "HEAD:src") or "unknown",
        "pom": git_out(root, "rev-parse", "HEAD:pom.xml") or "unknown",
        "commit": git_out(root, "rev-parse", "HEAD") or "unknown",
    }


def lock_path(root, machine, generation="1"):
    return campaign_dir(root, machine, generation) / "ENV_LOCK.json"


def lock_differences(lock, now):
    return ["%s: locked %r, now %r" % (k, lock.get(k), now.get(k)) for k in LOCKED_KEYS if lock.get(k) != now.get(k)]


def do_lock(root, machine, env=None, generation="1"):
    env = env or environment(root, machine)
    path = lock_path(root, machine, generation)
    if generation != "1" and not path.is_file():
        previous = lock_path(root, machine, str(int(generation) - 1))
        if not previous.is_file():
            print("REFUSED: generation %s needs the lock of generation %d first: %s"
                  % (generation, int(generation) - 1, previous.relative_to(root).as_posix()))
            return 1
        before = json.loads(previous.read_text(encoding="utf-8"))
        moved = ["%s: generation %d has %r, now %r" % (k, int(generation) - 1, before.get(k), env.get(k))
                 for k in CARRIED_KEYS if before.get(k) != env.get(k)]
        if moved:
            print("REFUSED: a new generation may change the measured code only:")
            for d in moved:
                print("  " + d)
            return 1
        env = dict(env, previous_lock=previous.relative_to(root).as_posix(),
                   previous_source_tree=before.get("source_tree", "unknown"))
    if path.is_file():
        lock = json.loads(path.read_text(encoding="utf-8"))
        diff = lock_differences(lock, env)
        if diff:
            print("REFUSED: %s exists with another environment:" % path.relative_to(root).as_posix())
            for d in diff:
                print("  " + d)
            return 1
        print("lock: %s matches this environment" % path.relative_to(root).as_posix())
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with io.open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(env, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print("lock: wrote %s" % path.relative_to(root).as_posix())
    for k in sorted(env):
        print("  %-22s %s" % (k, env[k]))
    return 0


# ---------------------------------------------------------------- running one cell

def sanitize(text, root):
    """Replace the repository root and the home folder by placeholders; return (text, count)."""
    count = 0
    targets = []
    for base, mark in ((root, "<repository>"), (Path.home(), "<home>")):
        native = str(base)
        for form in {native, native.replace("\\", "/"), native.replace("/", "\\")}:
            targets.append((form, mark))
    for form, mark in sorted(targets, key=lambda t: -len(t[0])):
        if not form:
            continue
        pattern = re.compile(re.escape(form), re.I if os.name == "nt" else 0)
        text, n = pattern.subn(mark, text)
        count += n
    return text, count


def ilpgap_command(root, machine, c, source):
    """The command that solves the instances of an ILPGAP cell, read from the ILPINST file source."""
    o = dict(c["options"])
    return [sys.executable, str(root / "tools" / "ilp_gap.py"),
            "--instances=" + Path(source).relative_to(root).as_posix(), "--machine=" + machine,
            "--timeLimit=" + o["timeLimit"], "--workers=" + o["workers"], "--extra=" + o["extra"]] + (
                ["--skip=" + o["skip"]] if o.get("skip") else [])


def real_runner(root, machine, c):
    if c["scenario"] == "ILPGAP":
        source = is_done(ilp_source(c), result_files(root, machine))
        if source is None:
            return 1, "no ILPINST file of %s for this cell: run batch g9-ilpinst first\n" % machine
        command = ilpgap_command(root, machine, c, source)
    else:
        command = [sys.executable, str(root / "tools" / "run.py"), "--jvm=" + c["heap"], c["scenario"],
                   "--machine=" + machine] + ["--%s=%s" % kv for kv in c["options"]]
    if wanted_rule(c) == EARLIER_RULE and "closure" not in dict(c["options"]):
        command.append("--closure=" + EARLIER_RULE)
    process = subprocess.Popen(command, cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, encoding="utf-8", errors="replace")
    lines = []
    for line in process.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        lines.append(line)
    return process.wait(), "".join(lines)


def top_level(root):
    out = set()
    for tree in ("results-invariant", "results"):
        directory = root / tree
        if directory.is_dir():
            out |= {p for p in directory.iterdir() if p.is_file()}
    return out


def git_commit_push(root, paths, message, branch):
    rel = [p.relative_to(root).as_posix() for p in paths]
    out = subprocess.run(["git", "-C", str(root), "add", "--"] + rel, capture_output=True, text=True)
    if out.returncode != 0:
        return "git add failed: " + out.stderr.strip()
    staged = subprocess.run(["git", "-C", str(root), "diff", "--cached", "--quiet"])
    if staged.returncode == 0:
        return "nothing to commit"
    out = subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", message], capture_output=True, text=True)
    if out.returncode != 0:
        return "git commit failed: " + (out.stderr or out.stdout).strip()
    if not branch:
        return "committed"
    out = subprocess.run(["git", "-C", str(root), "push", "-q", "origin", "HEAD:refs/heads/" + branch],
                         capture_output=True, text=True)
    if out.returncode != 0:
        return "committed, push failed (leaves with the next push): " + out.stderr.strip().replace("\n", " ")
    return "pushed"


def report(ps1, project, message):
    if not ps1:
        return
    shell = "powershell" if os.name == "nt" else "pwsh"
    text = message.replace("'", "")
    command = ". '%s'; $StatusProject = '%s'; Report '%s'" % (ps1, project, text)
    try:
        subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command], timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        print("WARNING: status line not sent (%s): %s" % (e, text), flush=True)


def append_ledger(root, machine, row, generation="1"):
    path = ledger_path(root, machine, generation)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.is_file()
    with io.open(path, "a", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        if new:
            writer.writerow(LEDGER_COLUMNS)
        writer.writerow([row[k] for k in LEDGER_COLUMNS])


def do_run(root, machine, batch, branch=None, ps1=None, project="HideNOSP", retry_failed=False,
           runner=real_runner, env=None):
    generation = GENERATION[batch]
    path = lock_path(root, machine, generation)
    if not path.is_file():
        print("REFUSED: no environment lock at %s; run 'python tools/campaign.py lock --machine=%s%s' first"
              % (path.relative_to(root).as_posix(), machine,
                 "" if generation == "1" else " --generation=" + generation))
        return 1
    diff = lock_differences(json.loads(path.read_text(encoding="utf-8")), env or environment(root, machine))
    if diff:
        print("REFUSED: this environment differs from %s:" % path.relative_to(root).as_posix())
        for d in diff:
            print("  " + d)
        report(ps1, project, "%s: REFUSED, environment differs from the lock (%s)" % (batch, "; ".join(diff)))
        return 1
    stale = [p for tree in ("results-invariant", "results") if (root / tree).is_dir()
             for p in (root / tree).iterdir() if p.name.endswith(".partial")]
    for p in stale:
        p.unlink()
    if stale:
        report(ps1, project, "%s: removed %d .partial file(s) of a run stopped before" % (batch, len(stale)))
    loose = orphan_files(root, machine)
    if loose:
        report(ps1, project, "%s: %d untracked result file(s) with no ledger row: %s"
               % (batch, len(loose), ", ".join(p.name for p in loose)))
        print("WARNING: %d result file(s) of %s are untracked and have no ledger row, so they hold a"
              " measurement with no record and the cells they cover will not run. See"
              " 'python tools/campaign.py orphans --machine=%s'." % (len(loose), machine, machine))
    cells, done, gave_up = status(root, machine, batch)
    todo = [c for c in cells if c not in done and (retry_failed or c not in gave_up)]
    report(ps1, project, "%s: start, %d cells, %d done, %d failed before%s, %d to run"
           % (batch, len(cells), len(done), len(gave_up), " (retried)" if retry_failed else "", len(todo)))
    ran = failed = 0
    for index, c in enumerate(todo, 1):
        name = label(c)
        before = top_level(root)
        start = datetime.datetime.now(datetime.timezone.utc)
        code, console = runner(root, machine, c)
        seconds = (datetime.datetime.now(datetime.timezone.utc) - start).total_seconds()
        after = top_level(root)
        new = sorted(after - before)
        partial = [p for p in new if p.name.endswith(".partial")]
        for p in partial:
            p.unlink()
        new = [p for p in new if not p.name.endswith(".partial")]
        complete = is_done(c, result_files(root, machine)) is not None
        outcome = "done" if code == 0 and complete else "failed"
        ran += 1
        failed += outcome == "failed"
        logdir = campaign_dir(root, machine, generation) / "logs" / batch
        logdir.mkdir(parents=True, exist_ok=True)
        log = logdir / ("%s_%s.log" % (start.strftime("%Y%m%d-%H%M%S"), re.sub(r"[^A-Za-z0-9.=-]+", "_", name)))
        text, replaced = sanitize(console, root)
        header = "# cell %s\n# machine %s\n# exit %d after %.0f s; outcome %s; removed .partial: %d\n" % (
            name, machine, code, seconds, outcome, len(partial))
        log.write_text(header + text, encoding="utf-8", newline="\n")
        append_ledger(root, machine, {"time_utc": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "batch": batch, "cell": name,
                                      "exit": str(code), "outcome": outcome,
                                      "result_files": " ".join(p.name for p in new),
                                      "log": log.relative_to(root).as_posix(), "path_replacements": str(replaced)},
                      generation)
        git = git_commit_push(root, new + [log, ledger_path(root, machine, generation)],
                              "Results %s on %s: %s (%s)" % (batch, machine, name, outcome), branch)
        report(ps1, project, "%s %d/%d %s: exit %d, %s, %.0f s, %s" % (batch, index, len(todo), name, code, outcome,
                                                                       seconds, git))
    cells, done, gave_up = status(root, machine, batch)
    report(ps1, project, "%s: finished, %d of %d cells done, %d failed (ran %d now)"
           % (batch, len(done), len(cells), len(gave_up), ran))
    return 0


def do_plan(root, machine, batches):
    total = 0
    for b in batches:
        cells, done, gave_up = status(root, machine, b)
        todo = len(cells) - len(done) - len(gave_up)
        total += todo
        print("%-15s %4d cells  %4d done  %3d failed  %4d to run  heap %s"
              % (b, len(cells), len(done), len(gave_up), todo, cells[0]["heap"] if cells else "-"))
    print("%d cells to run on %s" % (total, machine))
    return 0


# ---------------------------------------------------------------- command line

def main(argv):
    if argv[:1] == ["--self-test"]:
        return self_test()
    if not argv or argv[0] not in ("plan", "lock", "run", "orphans"):
        print(__doc__)
        return 1
    action, args = argv[0], dict(a[2:].split("=", 1) if "=" in a else (a[2:], "true") for a in argv[1:])
    machine = args.get("machine")
    if not machine or "_" in machine:
        print("--machine=NAME is required and may not contain '_' (it is a field of the run stamp)")
        return 1
    if action in ("lock", "run") and machine != hostname():
        print("REFUSED: --machine=%s but this machine is %s (COMPUTERNAME / host name). The label must be the"
              " machine that runs." % (machine, hostname()))
        return 1
    generation = args.get("generation", "1")
    if generation not in set(GENERATION.values()):
        print("--generation is one of: %s" % ", ".join(sorted(set(GENERATION.values()))))
        return 1
    own = [b for b in BATCHES if GENERATION[b] == generation]
    if action == "plan":
        return do_plan(REPO, machine, [args["batch"]] if "batch" in args else own)
    if action == "lock":
        return do_lock(REPO, machine, generation=generation)
    if action == "orphans":
        return do_orphans(REPO, machine, delete="delete" in args)
    batch = args.get("batch")
    if batch not in BATCHES:
        print("--batch is one of: %s" % ", ".join(BATCHES))
        return 1
    if GENERATION[batch] != generation:
        print("REFUSED: batch %s belongs to generation %s; this command names generation %s"
              % (batch, GENERATION[batch], generation))
        return 1
    return do_run(REPO, machine, batch, branch=args.get("branch"), ps1=args.get("report-ps1"),
                  project=args.get("status-project", "HideNOSP"), retry_failed="retry-failed" in args)


# ---------------------------------------------------------------- self-test

def self_test():
    checks, failures = 0, []

    def check(name, ok, detail=""):
        nonlocal checks
        checks += 1
        print("%-70s %s  %s" % (name, "ok" if ok else "FAILED", detail))
        if not ok:
            failures.append(name)

    # 1. The plan of the real repository: the number of cells of each batch.
    expected = {"sc1": 1, "sc2": 81, "sc3-s1": 54, "sc3-s5": 34, "sc3-s10": 27, "sc3-s20": 21, "sc3-degenerate": 17,
                "sc3-refine": 82, "sc3lb": 136, "sc3opt": 82, "sc3-pareto": 54, "sc3-stop": 136, "sc3lost": 54, "sc3cert": 54,
                "sc6": 81}
    expected.update({"g3-" + b: expected[b] for b in CLOSURE_BATCHES})
    expected.update({"g4-sc1gap": 1, "g4-sc2gap": 72, "g4-sc4-s1": 54 + 17, "g4-sc4-s5": 34,
                     "g4-sc4lost": 54, "g4-sc6": expected["sc6"], "g5-sc4-s5": 34,
                     "g6-sc4-s5": 34})
    expected.update({"g8-sc3-s5": 20, "g8-sc3-s10": 18, "g8-sc3-s20": 14, "g8-sc3-refine": 52, "g8-sc3opt": 52, "g8-gap-s5": 12,
                     "g8-gap-s10": 10, "g8-gap-s20": 5, "g8-sc6": 18, "g8-rob-s5": 20, "g8-rob-s10": 18, "g8-rob-s20": 14,
                     "g8-wide-2x": 54, "g8-wide-inf": 54, "g8-sens-tau": 54})
    expected.update({"g7-sens-uniform": 54, "g7-sens-constants": 54, "g7-sens-epsilon": 2 * 54, "g7-rob-s1": 54,
                     "g7-rob-s5": 34, "g7-rob-s10": 27, "g7-rob-s20": 21, "g7-seq3-s1": 54 + 17, "g7-seq3-s5": 34})
    expected.update({"g9-steps-s1": 54, "g9-steps-s10": 27, "g9-steps-seq1": 54, "g9-syn": 17, "g9-expose-s1": 54,
                     "g9-expose-s5": 34, "g9-expose-s10": 27, "g9-expose-s20": 21, "g9-expose-medical": 2,
                     "g9-gaps-g": 54, "g9-gaps-2x": 54, "g9-gaps-4x": 54, "g9-gaps-inf": 54, "g9-seq1-s1": 54,
                     "g9-seq1-s5": 34, "g9-ilpinst": 54, "g9-ilpgap": 54, "g10-del": 54, "g10-rep": 20,
                     "g10-steps": 180, "g10-sc6": 81, "g12-ilpinst": 54, "g12-ilpgap": 54,
                     "g13-steps-seq5": 48, "g13-steps-seq5-ssph": 48, "g14-steps-s1": 54, "g14-steps-s5": 34,
                     "g14-steps-s10": 27})
    gap_batches = [b for b in G4_BATCHES if b.startswith("g4-gap-")]
    tables_present = all((REPO / name).is_file() for name, _ in sc3.GAP_TABLES)
    rep_batches = [b for b in G7_BATCHES if b.startswith("g7-rep-")] + ["g8-rep-s5", "g8-rep-s10"]
    rep_present = all((REPO / name).is_file() for name, _ in REP_TABLES)
    plannable = [b for b in BATCHES if (tables_present or b not in gap_batches) and (rep_present or b not in rep_batches)]
    for b in BATCHES:
        if b in rep_batches:
            if not rep_present:
                try:
                    batch_cells(REPO, b)
                    refused = False
                except ValueError as e:
                    refused = "is missing" in str(e)
                check("without the lot C group tables, %s refuses with the missing table named" % b, refused)
            else:
                cells = batch_cells(REPO, b)
                check("plan of %s comes from the lot C tables, under SC2REP or SC3REP" % b,
                      all(c["scenario"] in ("SC2REP", "SC3REP") for c in cells), str(len(cells)))
            continue
        if b in gap_batches and not tables_present:
            try:
                batch_cells(REPO, b)
                refused = False
            except ValueError as e:
                refused = "is missing" in str(e)
            check("without the g- > 0 group tables, %s refuses with the missing table named" % b, refused)
            continue
        if b in NEW_TABLE_BATCHES and not all((REPO / name).is_file() for name, _ in NEW_TABLES):
            try:
                batch_cells(REPO, b)
                refused = False
            except ValueError as e:
                refused = "is missing" in str(e)
            check("without the group tables of the new event logs, %s refuses with the missing table named" % b, refused)
            continue
        n = len(batch_cells(REPO, b))
        if b in gap_batches or b in NEW_TABLE_BATCHES:
            check("plan of %s comes from its group tables and is not empty" % b, n > 0, str(n))
            continue
        check("plan of %s has %d cells" % (b, expected[b]), n == expected[b], str(n))
    seq = batch_cells(REPO, "g4-sc4-s1")
    base_cells = [c for c in batch_cells(REPO, "sc3-s1") + batch_cells(REPO, "sc3-degenerate")]
    check("every g4-sc4-s1 cell is an SC3 cell of sc3-s1 or sc3-degenerate at r = 2, under HIDE-SEQ",
          len(seq) == len(LIMITS) * len(base_cells) and all(
              s["scenario"] == "SC4" and dict(s["options"])["r"] == r and dict(s["options"])["closure"] == "necessary"
              and all(dict(s["options"])[k] == v for k, v in c["options"] if k not in ("pareto", "methods"))
              for i, c in enumerate(base_cells)
              for r, s in zip(LIMITS, seq[len(LIMITS) * i:len(LIMITS) * (i + 1)])))
    check("only the Pareto batch runs at -Xmx32g",
          {b for b in plannable if any(c["heap"] == PARETO_HEAP for c in batch_cells(REPO, b))} == {"sc3-pareto"})
    # A label names a cell in the ledger of its generation, so it must be unique within a generation. Across
    # generations a label repeats only where a later generation reruns a batch on purpose (RERUNS); any other
    # repetition is a cell planned twice by mistake.
    by_generation = defaultdict(list)
    for b in plannable:
        by_generation[GENERATION[b]] += [label(c) for c in batch_cells(REPO, b)]
    within = {g: len(v) - len(set(v)) for g, v in sorted(by_generation.items())}
    check("cell labels are unique within each generation", not any(within.values()), str(within))
    declared = {label(c) for later in RERUNS for c in batch_cells(REPO, later)}
    owners = defaultdict(set)
    for b in plannable:
        for c in batch_cells(REPO, b):
            owners[label(c)].add(b)
    undeclared = sorted(k for k, v in owners.items() if len(v) > 1 and not (
        k in declared and all(b in RERUNS or b in RERUNS.values() for b in v)))
    check("across generations a label repeats only in a declared rerun", not undeclared,
          "%d repeated labels, %d of them declared reruns" % (sum(1 for v in owners.values() if len(v) > 1), len(declared)))
    same = all(len(batch_cells(REPO, "g3-" + b)) == len(batch_cells(REPO, b)) and all(
        g["scenario"] == c["scenario"] and g["heap"] == c["heap"] and g["options"] == c["options"] + [CLOSURE_OPTION]
        for g, c in zip(batch_cells(REPO, "g3-" + b), batch_cells(REPO, b))) for b in CLOSURE_BATCHES)
    check("every g3 batch is its base batch, cell for cell, plus closure=necessary", same)
    timed, earlier = batch_cells(REPO, "g4-sc6"), batch_cells(REPO, "sc6")
    check("g4-sc6 is the batch sc6, cell for cell, plus closure=necessary",
          len(timed) == len(earlier) and all(
              g["scenario"] == "SC6" and g["heap"] == c["heap"] and g["options"] == c["options"] + [CLOSURE_OPTION]
              for g, c in zip(timed, earlier)), "%d cells" % len(timed))
    timed_file = [(Path("results/old.csv"), "SC6", dict(earlier[0]["options"]), "2026")]
    check("an SC6 file of the earlier rule does not count as a g4-sc6 cell",
          not is_done(timed[0], timed_file) and is_done(earlier[0], timed_file))
    check("g5-sc4-s5 is the batch g4-sc4-s5, cell for cell",
          batch_cells(REPO, "g5-sc4-s5") == batch_cells(REPO, "g4-sc4-s5"), "%d cells" % len(batch_cells(REPO, "g5-sc4-s5")))
    check("the g5 batches belong to generation 5 and nothing else does",
          {b for b in BATCHES if GENERATION[b] == "5"} == set(G5_BATCHES))
    check("g6-sc4-s5 is the batch g4-sc4-s5, cell for cell",
          batch_cells(REPO, "g6-sc4-s5") == batch_cells(REPO, "g4-sc4-s5"), "%d cells" % len(batch_cells(REPO, "g6-sc4-s5")))
    check("the g6 batches belong to generation 6 and nothing else does",
          {b for b in BATCHES if GENERATION[b] == "6"} == set(G6_BATCHES))
    # Generation 7 (preregistration section 23): every cell is an existing cell under its own scenario prefix.
    def identity(c, drop=()):
        return [(k, v) for k, v in c["options"] if k in sc3.IDENTITY and k not in ("methods",) + tuple(drop)]
    base = {s: batch_cells(REPO, "sc3-s%d" % s) for s in (1, 5, 10, 20)}
    for b, scenario, size, methods in (("g7-sens-uniform", "SC3SENS", 1, UNIFORM),
                                       ("g7-sens-constants", "SC3SENS", 1, CONSTANTS),
                                       ("g7-rob-s1", "SC3ROB", 1, ROB_METHODS), ("g7-rob-s5", "SC3ROB", 5, ROB_METHODS),
                                       ("g7-rob-s10", "SC3ROB", 10, ROB_METHODS),
                                       ("g7-rob-s20", "SC3ROB", 20, ROB_METHODS)):
        cells = batch_cells(REPO, b)
        check("%s is the batch sc3-s%d cell for cell, under %s with methods %s, epsilon 0.5" % (b, size, scenario,
              "uniform" if methods == UNIFORM else ("constants" if methods == CONSTANTS else "robust")),
              len(cells) == len(base[size]) and all(
                  g["scenario"] == scenario and identity(g) == identity(c) and dict(g["options"])["methods"] == methods
                  and dict(g["options"])["epsilon"] == "0.5" and dict(g["options"])["closure"] == "necessary"
                  for g, c in zip(cells, base[size])))
    eps = batch_cells(REPO, "g7-sens-epsilon")
    check("g7-sens-epsilon is every sc3-s1 cell at epsilon 0.25 and 1.0",
          [dict(c["options"])["epsilon"] for c in eps] == list(EPSILONS) * len(base[1]) and all(
              identity(eps[2 * i]) == identity(c) == identity(eps[2 * i + 1]) for i, c in enumerate(base[1])))
    seq3 = batch_cells(REPO, "g7-seq3-s1") + batch_cells(REPO, "g7-seq3-s5")
    seq2 = batch_cells(REPO, "g4-sc4-s1") + batch_cells(REPO, "g4-sc4-s5")
    check("the g7-seq3 batches are the g4-sc4 batches cell for cell, under SC4R at r = 3",
          len(seq3) == len(seq2) and all(
              s3["scenario"] == "SC4R" and [kv for kv in s3["options"] if kv[0] != "r"] ==
              [kv for kv in s2["options"] if kv[0] != "r"] and dict(s3["options"])["r"] == "3" for s3, s2 in zip(seq3, seq2)))
    # Generation 8 (preregistration 23.9, 23.10).
    for later, earlier in G8_SOURCES.items():
        if later in rep_batches and not rep_present:
            continue
        mine, theirs = batch_cells(REPO, later), batch_cells(REPO, earlier)
        wanted = [c for c in theirs if dict(c["options"]).get("patternKind") == "repeated"
                  and (later != "g8-sc6" or dict(c["options"]).get("sensitiveSize") == "10")]
        check("%s is the repeated-item cells of %s, cell for cell" % (later, earlier),
              mine == wanted and len(mine) > 0 and all(dict(c["options"])["patternKind"] == "repeated" for c in mine),
              "%d of %d cells" % (len(mine), len(theirs)))
    for name, width in WIDE:
        cells = batch_cells(REPO, name)
        check("%s is every sc3-s1 cell under SC3WIDE, hiding under %s" % (name, "2 g+" if width == "2x" else "infinity"),
              len(cells) == len(base[1]) and all(
                  w["scenario"] == "SC3WIDE" and identity(w) == identity(c) and dict(w["options"])["methods"] == ROB_METHODS
                  and dict(w["options"])["hideGmax"] == ("inf" if width == "inf" else str(2 * int(dict(c["options"])["gmax"])))
                  for w, c in zip(cells, base[1])))
    tau, constants = batch_cells(REPO, "g8-sens-tau"), batch_cells(REPO, "g7-sens-constants")
    check("g8-sens-tau is every cell of g7-sens-constants with the tau grid as its only methods",
          len(tau) == len(constants) == 54 and all(
              [kv for kv in a["options"] if kv[0] != "methods"] == [kv for kv in b["options"] if kv[0] != "methods"]
              and dict(a["options"])["methods"] == TAU_GRID for a, b in zip(tau, constants)))
    fake = [(Path("SC3SENS_x.csv"), "SC3SENS", dict(dict(constants[0]["options"]), **{HEADER_RULE: "necessary"}), "2026")]
    check("a file of g7-sens-constants does not count as a cell of g8-sens-tau",
          is_done(constants[0], fake) is not None and is_done(tau[0], fake) is None)
    check("the g8 batches belong to generation 8 and nothing else does",
          {b for b in BATCHES if GENERATION[b] == "8"} == set(G8_BATCHES))
    check("the g9 batches belong to generation 9 and nothing else does",
          {b for b in BATCHES if GENERATION[b] == "9"} == set(G9_BATCHES))
    check("the g10 batches belong to generation 10 and nothing else does",
          {b for b in BATCHES if GENERATION[b] == "10"} == set(G10_BATCHES))
    rep = batch_cells(REPO, "g10-rep")
    check("g10-rep: EXPOSE and SC3 at each c and g+, the planted pool, one database name per c",
          [(r["scenario"], dict(r["options"])["dataset"][-2:], dict(r["options"])["gmax"]) for r in rep]
          == [(s, "c" + c, g) for g in ("1", "3") for c in REP_COPIES for s in ("EXPOSE", "SC3")]
          and all(dict(r["options"])["sensitivePool"] == "planted" and dict(r["options"])["sigma"] == "40" for r in rep),
          str(len(rep)))
    dele, ctrl = batch_cells(REPO, "g10-del"), batch_cells(REPO, "g9-gaps-g")
    check("g10-del is g9-gaps-g cell for cell under SC5, without hideGmax and nothing else changed",
          len(dele) == len(ctrl) == 54 and all(
              d["scenario"] == "SC5" and d["options"] == [kv for kv in c["options"] if kv[0] != "hideGmax"]
              and d["heap"] == c["heap"] for d, c in zip(dele, ctrl)), str(len(dele)))
    retimed = batch_cells(REPO, "g10-steps")
    sources = [c for b in STEP_RETIMED for c in batch_cells(REPO, b)]
    check("g10-steps is every timed g9 cell (SC6STEPS and SC6SYN), with --weights=holders added and nothing else",
          len(retimed) == len(sources) == 180 and {c["scenario"] for c in sources} == {"SC6STEPS", "SC6SYN"} and all(
              r["scenario"] == s["scenario"] and r["options"] == s["options"] + [WEIGHT_OPTION] and r["heap"] == s["heap"]
              for r, s in zip(retimed, sources)), str(len(retimed)))
    old_file = [(Path("SC6STEPS_x.csv"), "SC6STEPS", dict(dict(sources[0]["options"]), **{HEADER_RULE: "necessary"}),
                 "2026")]
    new_file = [(Path("SC6STEPS_y.csv"), "SC6STEPS", dict(dict(retimed[0]["options"]), **{HEADER_RULE: "necessary"}),
                 "2026")]
    check("a g9 timed file does not count as its g10-steps cell, and a g10-steps file does not count as the g9 cell",
          is_done(sources[0], old_file) is not None and is_done(retimed[0], old_file) is None
          and is_done(retimed[0], new_file) is not None and is_done(sources[0], new_file) is None)
    check("g10-sc6 is g4-sc6 cell for cell", batch_cells(REPO, "g10-sc6") == batch_cells(REPO, "g4-sc6")
          and len(batch_cells(REPO, "g10-sc6")) == 81, str(len(batch_cells(REPO, "g10-sc6"))))
    check("g11-seq1-new alone belongs to generation 11 and is a declared rerun of g9-seq1-new",
          {b for b in BATCHES if GENERATION[b] == "11"} == {"g11-seq1-new"}
          and RERUNS.get("g11-seq1-new") == "g9-seq1-new")
    check("g12-ilpinst and g12-ilpgap alone belong to generation 12",
          {b for b in BATCHES if GENERATION[b] == "12"} == set(G12_BATCHES))
    check("the two lots of generation 13 alone belong to it",
          {b for b in BATCHES if GENERATION[b] == "13"} == set(G13_BATCHES))
    seq5, seq5_ssph = batch_cells(REPO, "g13-steps-seq5"), batch_cells(REPO, "g13-steps-seq5-ssph")
    counted = [c for b in ("g9-seq1-s5", "g9-seq1-new") for c in batch_cells(REPO, b)
               if dict(c["options"])["sensitiveSize"] == "5"]
    shared = [k for k in CELL_KEYS if k in dict(counted[0]["options"])]
    check("g13-steps-seq5 times the five-pattern cells of g9-seq1-s5 and g9-seq1-new, cell for cell, with r = 1",
          len(seq5) == len(counted) == 48 and len(shared) >= 9
          and all(c["scenario"] == "SC6STEPS" and dict(c["options"])["r"] == "1"
                  and dict(c["options"])["methods"] == SEQ5_METHODS and dict(c["options"])["repeats"] == "3"
                  and dict(c["options"])["timeLimit"] == "1800" and dict(c["options"])["weights"] == "holders"
                  and dict(c["options"])["closure"] == "necessary" and c["heap"] == HEAP
                  and all(dict(c["options"])[k] == dict(z["options"])[k] for k in shared)
                  for c, z in zip(seq5, counted)), "%d cells, %d shared keys" % (len(seq5), len(shared)))
    check("g13-steps-seq5-ssph is the same cells with ssph alone, and a file of one lot never makes a cell of the "
          "other done",
          len(seq5_ssph) == 48 and all(
              [kv for kv in a["options"] if kv[0] != "methods"] == [kv for kv in b["options"] if kv[0] != "methods"]
              and dict(b["options"])["methods"] == SEQ5_SSPH for a, b in zip(seq5, seq5_ssph))
          and all(is_done(b, [(Path("results/SC6STEPS_x.csv"), "SC6STEPS",
                               dict(dict(a["options"]), machine="XPS", **{HEADER_RULE: "necessary"}), "2026")]) is None
                  and is_done(a, [(Path("results/SC6STEPS_x.csv"), "SC6STEPS",
                                   dict(dict(a["options"]), machine="XPS", **{HEADER_RULE: "necessary"}), "2026")]) is not None
                  for a, b in zip(seq5, seq5_ssph)))
    check("the single-pattern timed cells with r = 1 (g9-steps-seq1) share no cell with generation 13",
          not any(is_done(c, [(Path("results/SC6STEPS_x.csv"), "SC6STEPS",
                               dict(dict(o["options"]), machine="XPS", **{HEADER_RULE: "necessary"}), "2026")]) is not None
                  for c in seq5 for o in batch_cells(REPO, "g9-steps-seq1")))
    check("the labels of the two lots of generation 13 differ",
          label(seq5[0]) != label(seq5_ssph[0]) and "seq-minimum" in label(seq5[0]) and " ssph " in label(seq5_ssph[0]) + " ",
          label(seq5[0]) + " | " + label(seq5_ssph[0]))
    check("the three lots of generation 14 alone belong to it",
          {b for b in BATCHES if GENERATION[b] == "14"} == set(G14_BATCHES))
    for b, source in (("g14-steps-s1", "g10-del"), ("g14-steps-s5", "g3-sc3-s5"), ("g14-steps-s10", "g3-sc3-s10")):
        lot, base = batch_cells(REPO, b), batch_cells(REPO, source)
        shared = [k for k in CELL_KEYS if k in dict(base[0]["options"])]
        size, methods = G14_LOTS[b]
        check("%s times the cells of %s, cell for cell, under HIDE-DB, three timed runs" % (b, source),
              len(lot) == len(base) and len(shared) >= 9 and all(
                  c["scenario"] == "SC6STEPS" and "r" not in dict(c["options"]) and c["heap"] == HEAP
                  and dict(c["options"])["methods"] == methods and dict(c["options"])["repeats"] == "3"
                  and dict(c["options"])["timeLimit"] == "1800" and dict(c["options"])["weights"] == "holders"
                  and dict(c["options"])["closure"] == "necessary" and dict(c["options"])["sensitiveSize"] == str(size)
                  and all(dict(c["options"])[k] == dict(z["options"])[k] for k in shared)
                  for c, z in zip(lot, base)), "%d cells, %d shared keys" % (len(lot), len(shared)))
    check("no timed file of generations 10 and 13 makes a cell of generation 14 done, and the other way round",
          not any(is_done(a, [(Path("results/SC6STEPS_x.csv"), "SC6STEPS",
                               dict(dict(z["options"]), machine="XPS", **{HEADER_RULE: "necessary"}), "2026")]) is not None
                  for new in G14_BATCHES for old in ("g10-steps", "g13-steps-seq5")
                  for c in batch_cells(REPO, new) for z in batch_cells(REPO, old) if z["scenario"] == "SC6STEPS"
                  for a, z in ((c, z), (z, c))))
    for later, earlier in (("g12-ilpinst", "g9-ilpinst"), ("g12-ilpgap", "g9-ilpgap")):
        new, old = batch_cells(REPO, later), batch_cells(REPO, earlier)
        check("%s is %s cell for cell plus exactTimeLimit=600, and a file of %s does not make its cell done"
              % (later, earlier, earlier),
              len(new) == len(old) == 54 and all(
                  n["scenario"] == o["scenario"] and n["heap"] == o["heap"]
                  and dict(n["options"]) == dict(dict(o["options"]), exactTimeLimit="600")
                  and is_done(n, [(Path("results-invariant/x.csv"), o["scenario"],
                                   dict(dict(o["options"]), machine="XPS", **{HEADER_RULE: "necessary"}), "2026")]) is None
                  and is_done(n, [(Path("results-invariant/x.csv"), n["scenario"],
                                   dict(dict(n["options"]), machine="XPS", **{HEADER_RULE: "necessary"}), "2026")])
                  is not None for n, o in zip(new, old)), "%d and %d cells" % (len(new), len(old)))
    gap12, inst12 = batch_cells(REPO, "g12-ilpgap"), batch_cells(REPO, "g12-ilpinst")
    check("each g12-ilpgap cell reads the g12-ilpinst cell of the same options, not the g9 one",
          [ilp_source(c) for c in gap12] == [dict(c, heap=g["heap"]) for c, g in zip(inst12, gap12)]
          and all("exact<=600" in label(c) for c in gap12 + inst12)
          and not any("exact<=" in label(c) for c in batch_cells(REPO, "g9-ilpinst")))
    sc6 = batch_cells(REPO, "sc6")
    steps = batch_cells(REPO, "g9-steps-s1") + batch_cells(REPO, "g9-steps-s10")
    check("g9-steps-s1 and g9-steps-s10 are the cells of sc6, cell for cell, under SC6STEPS",
          len(steps) == len(sc6) and all(
              s["scenario"] == "SC6STEPS" and all(dict(s["options"])[k] == dict(c["options"])[k] for k in CELL_KEYS)
              and dict(s["options"])["closure"] == "necessary" for s, c in zip(steps, sc6)), str(len(steps)))
    check("the pass caps run at |S| = 1 only, between cut-hide-rw and cut-hide-rw-ls",
          all(dict(c["options"])["methods"] == STEP_METHODS_S1 for c in batch_cells(REPO, "g9-steps-s1"))
          and all(dict(c["options"])["methods"] == STEP_METHODS for c in batch_cells(REPO, "g9-steps-s10"))
          and STEP_METHODS_S1.index("cut-hide-rw,") < STEP_METHODS_S1.index("@passes5")
          < STEP_METHODS_S1.index("@passes10") < STEP_METHODS_S1.index("@passes25")
          < STEP_METHODS_S1.index(",cut-hide-rw-ls,hha"))
    seq1 = batch_cells(REPO, "g9-steps-seq1")
    check("g9-steps-seq1 times the methods of Zhao et al. under HIDE-SEQ with r = 1 on the sc3-s1 cells",
          len(seq1) == 54 and all(dict(c["options"])["r"] == "1" and dict(c["options"])["methods"] == ZHAO_METHODS
                                  for c in seq1))
    seq_full = batch_cells(REPO, "g9-seq1-s1")
    seq_lite = batch_cells(REPO, "g9-seq1-s5") + batch_cells(REPO, "g9-seq1-new")
    check("g9-seq1-s1 keeps ssph-watched; g9-seq1-s5 and g9-seq1-new leave it out and keep the other five methods",
          len(seq_full) == 54 and all(dict(c["options"])["methods"] == ZHAO_METHODS for c in seq_full)
          and len(seq_lite) == 64 and all(dict(c["options"])["methods"] == ZHAO_METHODS_NO_WATCHED for c in seq_lite),
          "%d and %d cells" % (len(seq_full), len(seq_lite)))
    lite = seq_lite[0]
    lite_options = dict(dict(lite["options"]), machine="XPS", **{HEADER_RULE: "necessary"})
    full_file = [(Path("results-invariant/SC4Z_x.csv"), "SC4Z", dict(lite_options, methods=ZHAO_METHODS), "2026")]
    lite_file = [(Path("results-invariant/SC4Z_x.csv"), "SC4Z", lite_options, "2026")]
    less_file = [(Path("results-invariant/SC4Z_x.csv"), "SC4Z",
                  dict(lite_options, methods="cut-hide-rw-ls,cut-hide,fph,dbph"), "2026")]
    full_cell = dict(lite, options=[(k, ZHAO_METHODS if k == "methods" else v) for k, v in lite["options"]])
    other_file = [(Path("results-invariant/SC4Z_x.csv"), "SC4Z", dict(lite_options, methods=ZHAO_METHODS,
                                                                       sigma="1"), "2026")]
    gaps_file = [(Path("results-invariant/SC3GAPS_x.csv"), "SC3GAPS", dict(lite_options, methods=ZHAO_METHODS), "2026")]
    check("an SC4Z file with every method of the cell and more is done; one with fewer, another sigma or another "
          "scenario is not; a file without ssph-watched is not done for a cell that asks for it",
          is_done(lite, full_file) is not None and is_done(lite, lite_file) is not None
          and is_done(lite, less_file) is None and is_done(lite, other_file) is None
          and is_done(dict(lite, scenario="SC3GAPS"), gaps_file) is None
          and is_done(full_cell, lite_file) is None and is_done(full_cell, full_file) is not None)
    check("the label names the cells without ssph-watched apart", label(lite).endswith("zhao-no-watched closure=necessary")
          and " zhao " in label(full_cell) + " ", label(lite))
    g11 = batch_cells(REPO, "g11-seq1-new")
    g9_new = batch_cells(REPO, "g9-seq1-new")
    check("g11-seq1-new is g9-seq1-new cell for cell, so a file of generation 9 makes its cell done",
          g11 == g9_new and len(g11) == 30 and all(is_done(c, [(Path("results-invariant/SC4Z_x.csv"), "SC4Z",
              dict(dict(c["options"]), machine="XPS", **{HEADER_RULE: "necessary"}), "2026")]) is not None for c in g11),
          "%d and %d cells" % (len(g11), len(g9_new)))
    syn = batch_cells(REPO, "g9-syn")
    moved = [sum(1 for k, v in SYN_BASE if dict(c["options"])[k] != v) for c in syn]
    check("g9-syn is the base point and one parameter moved at a time, 17 distinct points",
          moved.count(0) == 1 and moved.count(1) == 16 and len({label(c) for c in syn}) == 17, str(moved))
    gap_ok = True
    for name, factor in GAP_WIDTHS:
        for g, c in zip(batch_cells(REPO, name), batch_cells(REPO, "sc3-s1")):
            o = dict(g["options"])
            want = "inf" if factor == 0 else str(factor * int(o["gmax"]))
            gap_ok &= (g["scenario"] == "SC3GAPS" and o["hideGmax"] == want and o["methods"] == GAPS_METHODS
                       and all(o[k] == v for k, v in c["options"] if k != "methods"))
    check("g9-gaps-* hide every sc3-s1 cell under G = g+, 2 g+, 4 g+ and infinity", gap_ok)
    check("at g+ = 0 the grid of G is 0, 1, 2, infinity",
          [hide_width("0", f) for _, f in GAP_WIDTHS] == ["0", "1", "2", "inf"]
          and [hide_width("3", f) for _, f in GAP_WIDTHS] == ["3", "6", "12", "inf"])
    inst, gaps9 = batch_cells(REPO, "g9-ilpinst"), batch_cells(REPO, "g9-ilpgap")
    check("each ILPGAP cell reads the ILPINST cell of the same options",
          len(inst) == len(gaps9) == 54 and all(ilp_source(g) == i for g, i in zip(gaps9, inst)))
    o = dict(inst[0]["options"])
    inst_file = [(Path("results-invariant/ILPINST_x.csv"), "ILPINST", dict(o, machine="XPS",
                                                                           **{HEADER_RULE: "necessary"}), "2026")]
    gap_file = [(Path("results/ILPGAP_x.csv"), "ILPGAP", dict(o, instances="results-invariant/ILPINST_x.csv",
                                                              timeLimit="600", workers="8", extra="0,1,2"), "2026")]
    check("an ILPINST file is done for its cell and not for the ILPGAP cell; the ILPGAP file is",
          is_done(inst[0], inst_file) is not None and is_done(gaps9[0], inst_file) is None
          and is_done(gaps9[0], gap_file) is not None
          and is_done(gaps9[0], [(gap_file[0][0], "ILPGAP", dict(gap_file[0][2], timeLimit="60"), "2026")]) is None
          and all(is_done(gaps9[0], [(gap_file[0][0], "ILPGAP", dict(gap_file[0][2], **{k: v}), "2026")]) is None
                  for k, v in (("skip", "window=60;sensitive_size=5"), ("where", "window=15"), ("limit", "3"))))
    command = ilpgap_command(REPO, "XPS", gaps9[0], REPO / "results-invariant" / "ILPINST_x.csv")
    check("the ILPGAP command solves every shape (no --skip), k = 0 first",
          not any(a.startswith("--skip") for a in command) and "--extra=0,1,2" in command
          and "--instances=results-invariant/ILPINST_x.csv" in command and "--timeLimit=600" in command)
    medical = batch_cells(REPO, "g9-expose-medical")
    check("the medical scenario hides every pattern of F_sigma with item 75 or 141 on the Foursquare check-ins",
          [dict(c["options"])["sensitiveItems"] for c in medical] == ["75,141", "75,141"]
          and all(dict(c["options"])["dataset"] == MEDICAL_DATASET for c in medical))
    empty = Path(tempfile.mkdtemp(prefix="campaign-new"))
    try:
        new_tables(empty)
        refused = False
    except ValueError as e:
        refused = "is missing" in str(e)
    finally:
        shutil.rmtree(empty, ignore_errors=True)
    check("without the group tables of the new event logs the new-log batches are refused", refused)
    check("the g7 batches belong to generation 7 and nothing else does",
          {b for b in BATCHES if GENERATION[b] == "7"} == set(G7_BATCHES))
    # Epsilon names a cell: a file at 0.25 does not stand for the cell at 1.0 or at the default, and an SC3 file
    # without the option still stands for its cell (it ran at 0.5).
    c25, c10 = eps[0], eps[1]
    f25 = [(Path("results-invariant/x.csv"), "SC3SENS", dict(dict(c25["options"]), **{HEADER_RULE: "necessary"}), "2026")]
    check("an SC3SENS file at epsilon 0.25 is done for its cell and for no other epsilon",
          is_done(c25, f25) and not is_done(c10, f25)
          and not is_done(batch_cells(REPO, "g7-sens-constants")[0], [(f25[0][0], "SC3SENS", dict(
              dict(batch_cells(REPO, "g7-sens-constants")[0]["options"]), epsilon="0.25", **{HEADER_RULE: "necessary"}),
              "2026")]))
    old = batch_cells(REPO, "g3-sc3-s1")[0]
    old_file = [(Path("results-invariant/y.csv"), "SC3", dict(dict(old["options"]), **{HEADER_RULE: "necessary"}), "2026")]
    check("an SC3 file without epsilon is still done for its cell", bool(is_done(old, old_file)))
    check("an SC3 file at epsilon 0.25 is not done for the SC3 cell at the default",
          not is_done(old, [(old_file[0][0], "SC3", dict(old_file[0][2], epsilon="0.25"), "2026")]))
    check("the g3 batches belong to generation 3 and nothing else does",
          {b for b in BATCHES if GENERATION[b] == "3"} == {"g3-" + b for b in CLOSURE_BATCHES})
    check("the g4 batches belong to generation 4 and nothing else does",
          {b for b in BATCHES if GENERATION[b] == "4"} == set(G4_BATCHES))
    base = batch_cells(REPO, "sc3-s1")[0]
    g3 = batch_cells(REPO, "g3-sc3-s1")[0]
    old_file = [(Path("old.csv"), "SC3", dict(base["options"]), "2026")]
    new_file = [(Path("new.csv"), "SC3", dict(g3["options"], **{HEADER_RULE: "necessary"}), "2026")]
    other_rule = [(Path("sub.csv"), "SC3", dict(base["options"], closure="subsequence", **{HEADER_RULE: "subsequence"}),
                   "2026")]
    check("a file of the earlier rule does not count as a g3 cell, and the g3 file does",
          is_done(g3, old_file) is None and is_done(g3, new_file) is not None and is_done(g3, other_rule) is None)
    check("a g3 file does not count as its base cell, and a file of the earlier rule does",
          is_done(base, new_file) is None and is_done(base, old_file) is not None and is_done(base, other_rule) is not None)
    check("a base cell of a closure scenario runs with --closure=subsequence, a g3 cell with its own option",
          wanted_rule(base) == "subsequence" and wanted_rule(g3) == "necessary"
          and wanted_rule(batch_cells(REPO, "sc2")[0]) is None)
    official = [(p, s, o, seed) for p, s, o, seed in result_files(REPO, "DESKTOP-L8A6EPO") if s == "SC3"]
    covered = sum(1 for b in ("sc3-s1", "sc3-s5", "sc3-s10", "sc3-s20")
                  for c in batch_cells(REPO, b) if is_done(c, official))
    check("the official SC3 files of the old machine cover its 136 method cells", covered == 136, str(covered))

    # 2. A small repository with a bare remote: resume, other machines, failures, pushes, the lock.
    tmp = Path(tempfile.mkdtemp(prefix="campaign"))
    try:
        root, remote = tmp / "repo", tmp / "remote.git"
        shutil.copytree(REPO / "config", root / "config")
        (root / "tools").mkdir()
        (root / "results-invariant").mkdir()
        (root / "results").mkdir()
        (root / "src").mkdir()
        (root / "src" / "A.java").write_text("class A {}\n", encoding="utf-8")
        (root / "pom.xml").write_text("<project/>\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
        for k, v in (("user.name", "test"), ("user.email", "test@example.org")):
            subprocess.run(["git", "-C", str(root), "config", k, v], check=True)
        subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "start"], check=True)
        subprocess.run(["git", "-C", str(root), "remote", "add", "origin", str(remote)], check=True)
        env = {"machine": "XPS", "hostname": "XPS", "java_runtime_version": "25.0.4.1+1",
               "java_vendor": "Eclipse Adoptium", "source_tree": git_out(root, "rev-parse", "HEAD:src"),
               "pom": git_out(root, "rev-parse", "HEAD:pom.xml")}
        calls = []
        fail_label = label(batch_cells(root, "sc3-degenerate")[2])

        def fake(root_, machine, c):
            calls.append(label(c))
            o = dict(c["options"])
            stamp = "20261101-000000-%03d_%s_abc_s2026" % (len(calls), machine)
            path = root_ / "results-invariant" / ("%s_%s.csv" % (c["scenario"], stamp))
            if label(c) == fail_label:
                (root_ / "results-invariant" / (path.name + ".partial")).write_text("# run x\n", encoding="utf-8")
                return 1, "java.lang.OutOfMemoryError in %s\n" % root_
            body = "# run %s\n# scenario %s\n" % (stamp, c["scenario"])
            if c["scenario"] != "SC1":
                body += "# options {machine=%s, %s}\n" % (machine, ", ".join("%s=%s" % kv for kv in o.items()))
            path.write_text(body + "dataset,status\nx,\n", encoding="utf-8")
            return 0, "wrote %s\n" % path

        check("run without a lock is refused", do_run(root, "XPS", "sc1", runner=fake, env=env) == 1 and not calls)
        do_lock(root, "XPS", env=env)
        changed = dict(env, java_runtime_version="25.0.5+8")
        check("run with another JDK than the lock is refused",
              do_run(root, "XPS", "sc1", runner=fake, env=changed) == 1 and not calls)
        check("lock with another JDK is refused", do_lock(root, "XPS", env=changed) == 1)
        do_run(root, "XPS", "sc1", branch="campaign-xps", runner=fake, env=env)
        do_run(root, "XPS", "sc3-degenerate", branch="campaign-xps", runner=fake, env=env)
        first = len(calls)
        check("first pass runs 1 + 17 cells", first == 18, str(first))
        do_run(root, "XPS", "sc3-degenerate", branch="campaign-xps", runner=fake, env=env)
        check("second pass runs nothing (16 done, 1 failed and not retried)", len(calls) == first, str(len(calls) - first))
        do_run(root, "XPS", "sc3-degenerate", branch="campaign-xps", runner=fake, env=env, retry_failed=True)
        check("--retry-failed reruns exactly the failed cell", calls[first:] == [fail_label], str(calls[first:]))
        partials = [p.name for p in (root / "results-invariant").iterdir() if p.name.endswith(".partial")]
        check("no .partial file is left", not partials, str(partials))
        ledger = read_ledger(root, "XPS")
        check("ledger records 19 runs, 2 failed", len(ledger) == 19 and sum(r["outcome"] == "failed" for r in ledger) == 2,
              "%d rows" % len(ledger))
        logs = list((root / "results-invariant" / "campaign_XPS" / "logs").rglob("*.log"))
        leaked = [p.name for p in logs if str(root) in p.read_text(encoding="utf-8")]
        check("19 logs, none holding the repository path", len(logs) == 19 and not leaked, "%d logs, %s" % (len(logs), leaked))
        check("the failed cell's log replaced the path", any(r["outcome"] == "failed" and r["path_replacements"] == "1"
                                                            for r in ledger))
        pushed = subprocess.run(["git", "--git-dir", str(remote), "log", "--oneline", "campaign-xps"],
                                capture_output=True, text=True).stdout.strip().splitlines()
        check("every cell is a commit on the campaign branch of the remote", len(pushed) == 19 + 1, str(len(pushed)))
        dirty = subprocess.run(["git", "-C", str(root), "status", "--porcelain"], capture_output=True, text=True).stdout
        check("nothing is left uncommitted", dirty.strip() == "" or all(l.endswith("ENV_LOCK.json") or "campaign_XPS/" in l
                                                                    for l in dirty.splitlines()), dirty.strip())

        # Files of another machine and files of another batch never count as done.
        other = batch_cells(root, "sc3-s1")[0]
        o = dict(other["options"])
        line = "# options {machine=OLD, %s}\n" % ", ".join("%s=%s" % kv for kv in o.items())
        (root / "results-invariant" / "SC3_20261001-000000-000_OLD_abc_s2026.csv").write_text(
            "# run 20261001-000000-000_OLD_abc_s2026\n# scenario SC3\n" + line + "a\n", encoding="utf-8")
        _, done_old, _ = status(root, "XPS", "sc3-s1")
        check("a file of another machine does not mark a cell done", not done_old, str(len(done_old)))
        refine_line = line.replace("methods=" + o["methods"], "methods=" + sc3.REFINE)
        (root / "results-invariant" / "SC3_20261001-000000-001_XPS_abc_s2026.csv").write_text(
            "# run 20261001-000000-001_XPS_abc_s2026\n# scenario SC3\n" + refine_line + "a\n", encoding="utf-8")
        _, done_ref, _ = status(root, "XPS", "sc3-s1")
        check("a refinement file does not mark a method cell done", not done_ref, str(len(done_ref)))

        # An orphan result file: untracked, and no ledger row names it. The two files just written are
        # untracked, one of OLD and one of XPS, so only the XPS one may be reported.
        loose = orphan_files(root, "XPS")
        check("an untracked result file with no ledger row is reported, one of another machine is not",
              [q.name for q in loose] == ["SC3_20261001-000000-001_XPS_abc_s2026.csv"],
              str([q.name for q in loose]))
        no_cell = root / "results-invariant" / "SC3_20261001-000000-001_XPS_abc_s2026.csv"
        check("an orphan whose options match no planned cell says so",
              orphan_cell(root, "XPS", no_cell) is None)
        subprocess.run(["git", "-C", str(root), "add", "--", "results-invariant/" + no_cell.name], check=True)
        subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "a result file with no ledger row"], check=True)
        check("a tracked result file with no ledger row is not an orphan",
              [q.name for q in orphan_files(root, "XPS")] == [], str([q.name for q in orphan_files(root, "XPS")]))
        # A file the ledger names but git stopped tracking (its commit failed) has a record: not an orphan.
        named_row = next(r for r in read_ledger(root, "XPS") if r["result_files"])
        named_file = named_row["result_files"].split()[0]
        subprocess.run(["git", "-C", str(root), "rm", "-q", "--cached", "--",
                        "results-invariant/" + named_file], check=True)
        check("an untracked file that a ledger row names is not an orphan",
              named_file not in [q.name for q in orphan_files(root, "XPS")], named_file)
        subprocess.run(["git", "-C", str(root), "add", "--", "results-invariant/" + named_file], check=True)
        check("putting it back in the index makes it tracked again, so still not an orphan",
              named_file not in [q.name for q in orphan_files(root, "XPS")], named_file)
        victim = batch_cells(root, "sc3-s5")[0]
        check("the cell of the orphan to come is not done yet", not status(root, "XPS", "sc3-s5")[1])
        (root / "results-invariant" / "SC3_20261001-000000-002_XPS_abc_s2026.csv").write_text(
            "# run 20261001-000000-002_XPS_abc_s2026\n# scenario SC3\n"
            + "# options {machine=XPS, %s}\n" % ", ".join("%s=%s" % kv for kv in dict(victim["options"]).items())
            + "a\n", encoding="utf-8")
        loose = orphan_files(root, "XPS")
        check("an orphan hides its cell from the batch, and is reported with that cell",
              len(loose) == 1 and len(status(root, "XPS", "sc3-s5")[1]) == 1
              and orphan_cell(root, "XPS", loose[0]) == ("sc3-s5", label(victim)),
              "%d orphan(s), %d done" % (len(loose), len(status(root, "XPS", "sc3-s5")[1])))
        check("orphans without --delete refuses and keeps the file",
              do_orphans(root, "XPS") == 1 and loose[0].is_file())
        check("orphans --delete removes it and the cell returns to the batch",
              do_orphans(root, "XPS", delete=True) == 0 and not loose[0].is_file()
              and not status(root, "XPS", "sc3-s5")[1] and orphan_files(root, "XPS") == [])
        bad = subprocess.run(["git", "-C", str(root), "remote", "set-url", "origin", str(tmp / "missing.git")])
        before = len(calls)
        do_run(root, "XPS", "sc3-s1", branch="campaign-xps", runner=lambda r, m, c: (fake(r, m, c) if len(calls) - before < 2
                                                                                   else (calls.append("stop"), (9, ""))[1]),
               env=env)
        rows = read_ledger(root, "XPS")
        check("a failed push does not stop the batch", sum(1 for r in rows if r["batch"] == "sc3-s1") == 54 and bad.returncode == 0,
              str(sum(1 for r in rows if r["batch"] == "sc3-s1")))
        check("sanitize replaces the home folder", sanitize("x %s y" % Path.home(), root) == ("x <home> y", 1))

        # 3. A second generation: its own lock, carried from the first, and its own batches only.
        subprocess.run(["git", "-C", str(root), "remote", "set-url", "origin", str(remote)], check=True)
        (root / "src" / "B.java").write_text("class B {}\n", encoding="utf-8")
        new_code = dict(env, source_tree="changed")
        before = len(calls)
        check("a first-generation batch is refused under new code",
              do_run(root, "XPS", "sc1", runner=fake, env=new_code) == 1 and len(calls) == before)
        check("a second-generation batch needs the second lock",
              do_run(root, "XPS", "sc3-stop", runner=fake, env=new_code) == 1 and len(calls) == before)
        check("the second lock refuses another JDK",
              do_lock(root, "XPS", env=dict(new_code, java_runtime_version="25.0.5+8"), generation="2") == 1
              and not lock_path(root, "XPS", "2").is_file())
        check("the second lock refuses another host name",
              do_lock(root, "XPS", env=dict(new_code, hostname="OTHER"), generation="2") == 1)
        check("the third lock needs the second", do_lock(root, "XPS", env=new_code, generation="3") == 1)
        check("the second lock is written when only the code differs",
              do_lock(root, "XPS", env=new_code, generation="2") == 0 and lock_path(root, "XPS", "2").is_file())
        second = json.loads(lock_path(root, "XPS", "2").read_text(encoding="utf-8"))
        check("the second lock names the first", second.get("previous_source_tree") == env["source_tree"]
              and second.get("previous_lock", "").endswith("campaign_XPS/ENV_LOCK.json"), str(second))
        stop_cells = batch_cells(root, "sc3-stop")
        do_run(root, "XPS", "sc3-stop", branch="campaign-xps", runner=lambda r, m, c: (fake(r, m, c)
               if len(calls) - before < 3 else (calls.append("stop"), (9, ""))[1]), env=new_code)
        check("a second-generation batch writes its own ledger",
              len(read_ledger(root, "XPS", "2")) == len(stop_cells) and len(read_ledger(root, "XPS")) == len(rows),
              "%d and %d rows" % (len(read_ledger(root, "XPS", "2")), len(read_ledger(root, "XPS"))))
        check("its logs go to its own folder",
              len(list((root / "results-invariant" / "campaign_XPS_g2" / "logs").rglob("*.log"))) == len(stop_cells))
        _, done_stop, _ = status(root, "XPS", "sc3-stop")
        _, done_s1, _ = status(root, "XPS", "sc3-s1")
        check("a stop file marks its stop cell only", len(done_stop) == 3 and len(done_s1) == 2,
              "%d stop, %d methods" % (len(done_stop), len(done_s1)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("%d checks, %d failed" % (checks, len(failures)))
    return 2 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
