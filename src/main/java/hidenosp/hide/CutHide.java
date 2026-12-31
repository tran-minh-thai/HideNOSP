// SPDX-License-Identifier: MIT
package hidenosp.hide;

import hidenosp.baseline.HidingMethod;
import hidenosp.core.EventSequence;
import hidenosp.core.Nettree;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.index.NettreeCutIndex;
import hidenosp.index.PrefixTrie;
import hidenosp.util.Deadline;
import hidenosp.util.PhaseClock;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/**
 * CUT-HIDE, run on the Nettree cut index.
 *
 * <p>The eight steps of CUT-HIDE map onto this class as follows.
 *
 * <ol>
 *   <li>Build NT(P, S) for every sensitive pattern and every sequence that carries it:
 *       {@link NettreeCutIndex#add}.</li>
 *   <li>Max flow with unit node capacities, giving F_S: {@link hidenosp.core.flow.NettreeFlow}.</li>
 *   <li>Vital positions of the near-threshold patterns B_eps, by L5.</li>
 *   <li>Position weights w(i), from {@link NettreeCutIndex#positionWeights(double[])}.</li>
 *   <li>Per-sequence cost curves c_S(k): {@link CostCurve}.</li>
 *   <li>Allocation across sequences for HIDE-DB: {@link Allocation}; fixed counts for HIDE-SEQ.</li>
 *   <li>Several sensitive patterns: the greedy ratio rule, with an exact integer program left to
 *       {@link hidenosp.baseline.IlpExact} for the small instances.</li>
 *   <li>Post-condition check: recompute sup_NO of every sensitive pattern on D-prime, so that HF is
 *       zero by construction.</li>
 * </ol>
 *
 * <p>With one sensitive pattern, steps 5 and 6 are exact for any mu(P) whenever an exact program
 * applies ({@link ExactCurve}): theorem P8 ({@link FrontierDp}) when g- = 0, the program of its
 * corollary ({@link WindowDp}) when g- &gt; 0 and g+ is finite; the allocation minimises the masks
 * and then the weight. Otherwise (g- &gt; 0 with g+ unbounded, or a state too large) they are exact
 * for distinct items only (P1, P2, P6(b)), the lambda sweep brackets the weight, and a
 * repeated-item pattern gets the cut of P3. With several patterns the problem is
 * NP-hard (L4a) and this class runs the greedy of step 7.
 *
 * <p>{@link #deleting} selects the release without mask symbols: the events of R are deleted, the sequences
 * close up, and every sensitive pattern is below the threshold in the shortened sequences.
 */
public final class CutHide implements HidingMethod {

    private final CutHideConfig config;
    private List<Pattern> nearThreshold = Collections.emptyList();
    private double[] nearThresholdFactor = new double[0];
    private double[][] explicitWeights;
    private boolean weightsInEverySequence;
    private boolean fullBand;
    private boolean deleting;
    /** The band filter of the last problem; one immutable value, so an instance shared by threads stays safe. */
    private volatile BandFilter bandFilter;

    private record BandFilter(HideProblem problem, int[] kept, PrefixTrie trie) {
    }

    private long perSequenceNodes = OccurrenceHittingSet.NODE_LIMIT;
    private int perSequenceOccurrences = OccurrenceHittingSet.OCCURRENCE_LIMIT;

    public CutHide(CutHideConfig config) {
        this.config = config;
    }

    /**
     * Other limits for the search of the per-sequence minimum ({@link OccurrenceHittingSet}): nodes per run and
     * occurrences listed per sequence. The experiments keep the defaults.
     */
    public CutHide withPerSequenceLimits(long nodes, int occurrences) {
        this.perSequenceNodes = nodes;
        this.perSequenceOccurrences = occurrences;
        return this;
    }

    @Override
    public String name() {
        return "CUT-HIDE " + config + (perSequenceNodes == OccurrenceHittingSet.NODE_LIMIT
                && perSequenceOccurrences == OccurrenceHittingSet.OCCURRENCE_LIMIT ? ""
                : " per-sequence limits " + perSequenceNodes + " nodes, " + perSequenceOccurrences + " occurrences")
                + (deleting ? " deleting" : "");
    }

    /**
     * The release without mask symbols. The positions of the returned sanitization are the events to delete
     * ({@link SequenceDatabase#delete}): no sensitive pattern reaches the threshold in the shortened sequences, where
     * the gaps are counted over the events that stay. With g- = 0 an occurrence that survives the masking of a set
     * survives its deletion, so the same set also hides when it is masked, and the least number of deletions is at
     * least the least number of masks. One sensitive pattern is exact ({@link FrontierDp#solveDeleting} in every
     * sequence, then the allocation); several use {@link DeletionGreedy}. Defined for g- = 0.
     */
    public CutHide deleting() {
        this.deleting = true;
        return this;
    }

    /**
     * Supplies B_eps and its weight factors for step 4. The caller computes
     * factor[Q] = 1 / (sup_NO(Q, D) - sigma + 1) from F_sigma(D), so the index stays free of any
     * database-level bookkeeping. Without this call every position weighs the same, which is the
     * uniform variant of SC7.
     */
    public CutHide withNearThreshold(List<Pattern> patterns, double[] factor) {
        if (patterns.size() != factor.length) {
            throw new IllegalArgumentException("one factor per near-threshold pattern is required");
        }
        this.nearThreshold = List.copyOf(patterns);
        this.nearThresholdFactor = factor.clone();
        return this;
    }

    /**
     * CUT-HIDE for a computed B_eps: the selector for an empty band. With no pattern in B_eps every
     * vital-node weight is zero ({@link hidenosp.index.NettreeCutIndex#positionWeights} sums the
     * factors of the band patterns only), so the weighted configuration would compute exactly what
     * the uniform-weight configuration computes. {@link #run} refuses that case because it cannot
     * tell an empty band from a band nobody supplied; here the band is known to have been computed,
     * so an empty band returns the uniform-weight configuration, whose name in the method column
     * says so, and a non-empty band returns the given configuration with the band.
     */
    public static CutHide forBand(CutHideConfig config, List<Pattern> band, double[] factor) {
        if (band.isEmpty()) {
            return new CutHide(config.withWeighting(CutHideConfig.Weighting.UNIFORM));
        }
        return new CutHide(config).withNearThreshold(band, factor);
    }

    /**
     * Sets the position weight of every position of every sequence directly, in place of the
     * weights of step 4: for tests against an exhaustive search, and for studies of the weights.
     */
    public CutHide withExplicitWeights(double[][] weights) {
        this.explicitWeights = weights;
        return this;
    }

    /**
     * Computes the position weights in every sequence, as before the weights were restricted to the
     * sequences that hold the sensitive pattern. The masks, their positions and the weight of the
     * solution do not change (masks go only to positions of an occurrence of the sensitive pattern,
     * so the weights of a sequence without one are never read); this reference exists so that the
     * tests can check that, and so that the cost of the restriction can be measured.
     */
    public CutHide withWeightsInEverySequence() {
        this.weightsInEverySequence = true;
        return this;
    }

    /**
     * Indexes every pattern of B_eps in every sequence whose weights are computed, as before two exact
     * shortcuts were added. By default a band pattern Q is left out of the weight computation (i) when Q
     * shares no item with any sensitive pattern, because its vital positions carry items of Q and a mask
     * goes only to a position carrying an item of a sensitive pattern, so the weights it adds are never
     * read; (ii) when Q has a zero factor, which {@link NettreeCutIndex#positionWeights} skips anyway; and
     * (iii) in a sequence where Q does not occur ({@link PrefixTrie}), where it has no vital position. The
     * remaining patterns are added in the order of B_eps, so every weight that is read is the same double.
     * This reference exists so that the tests can check that, and so that the saving can be measured.
     */
    public CutHide withFullBand() {
        this.fullBand = true;
        return this;
    }

    /**
     * The band patterns that can put weight on a position a mask may take, for this problem: those with a
     * non-zero factor that share an item with a sensitive pattern, in the order of B_eps, and their trie.
     */
    private BandFilter bandFilter(HideProblem problem) {
        BandFilter cached = bandFilter;
        if (cached != null && cached.problem() == problem) {
            return cached;
        }
        Set<Integer> items = new java.util.HashSet<>();
        for (Pattern p : problem.sensitive()) {
            for (int item : p.items()) {
                items.add(item);
            }
        }
        List<Integer> kept = new ArrayList<>();
        List<Pattern> keptPatterns = new ArrayList<>();
        for (int k = 0; k < nearThreshold.size(); k++) {
            if (nearThresholdFactor[k] == 0) {
                continue;
            }
            for (int item : nearThreshold.get(k).items()) {
                if (items.contains(item)) {
                    kept.add(k);
                    keptPatterns.add(nearThreshold.get(k));
                    break;
                }
            }
        }
        BandFilter made = new BandFilter(problem, kept.stream().mapToInt(Integer::intValue).toArray(),
                new PrefixTrie(keptPatterns));
        bandFilter = made;
        return made;
    }

    /**
     * The band patterns to index in this sequence, as indices into B_eps in its order: all of them under
     * {@link #withFullBand}, otherwise the kept ones that occur in the sequence.
     */
    private int[] bandToIndex(HideProblem problem, EventSequence sequence) {
        if (fullBand) {
            int[] all = new int[nearThreshold.size()];
            for (int k = 0; k < all.length; k++) {
                all[k] = k;
            }
            return all;
        }
        BandFilter f = bandFilter(problem);
        boolean[] occurs = f.trie().occurring(sequence, problem.gap());
        int[] out = new int[f.kept().length];
        int count = 0;
        for (int j = 0; j < out.length; j++) {
            if (occurs[j]) {
                out[count++] = f.kept()[j];
            }
        }
        return Arrays.copyOf(out, count);
    }

    /** Runs CUT-HIDE and returns R together with the sanitized database. */
    @Override
    public Sanitization run(HideProblem problem) {
        requireNonEmptyBand(problem);
        if (deleting && (problem.gap().gmin() != 0 || config.curves() == CutHideConfig.Curves.LAMBDA_SWEEP)) {
            throw new IllegalArgumentException("the release without mask symbols needs g- = 0 and the exact curves, got "
                    + problem.gap() + " and " + config.curves());
        }
        Sanitization result = new Sanitization(problem.database()).method("CUT-HIDE " + config
                + (deleting ? " deleting" : ""));
        if (problem.sensitive().size() == 1) {
            runSinglePattern(problem, problem.sensitive().get(0), result);
        } else if (deleting) {
            PhaseClock.enter("multi-pattern-greedy");
            try {
                new DeletionGreedy(problem, s -> positionWeights(problem, problem.database().get(s), s)).run(result);
            } finally {
                PhaseClock.exit();
            }
        } else {
            runMultiPattern(problem, result);
        }
        if (config.verifyPostcondition()) {
            PhaseClock.enter("verify");
            try {
                if (deleting) {
                    verifyReleased(problem, problem.database().delete(result.masked()));
                } else if (problem.sensitive().size() > 1 && !problem.isDatabaseMode()) {
                    verifySequences(problem, result);
                } else {
                    verify(problem, result);
                }
            } finally {
                PhaseClock.exit();
            }
        }
        return result;
    }

    /**
     * Refuses to run the weighted variant with an empty B_eps.
     *
     * <p>Without this, an empty band would make every position weigh zero and CUT-HIDE would
     * quietly become the uniform-weight variant of SC7 — that is, the method under test would
     * silently turn into the method it is being compared against, and nothing in the output would
     * say so. The band really can come out empty: at epsilon = 0.10 it does on the genome at
     * sigma = 1000, which is why {@code config/protocol.yaml} locks epsilon = 0.5 together with
     * this check.
     */
    private void requireNonEmptyBand(HideProblem problem) {
        if (config.weighting() != CutHideConfig.Weighting.VITAL_NODE || !nearThreshold.isEmpty()) {
            return;
        }
        throw new IllegalStateException("B_eps is empty for this configuration ("
                + problem + ", epsilon = " + problem.epsilon() + "), so the vital-node weights "
                + "would all be zero and this run would silently be the uniform-weight variant. "
                + "Raise epsilon, lower sigma, or select the uniform variant on purpose.");
    }

    /**
     * One sensitive pattern. With mu(P) = 1 the number of masks is forced by P1, so the work is
     * only to choose where they go: the cost curves of P6 per sequence, then the allocation of P7.
     * With g- = 0 the exact curves of P8 replace both, for any mu(P).
     */
    private void runSinglePattern(HideProblem problem, Pattern pattern, Sanitization result) {
        if (config.curves() != CutHideConfig.Curves.LAMBDA_SWEEP && ExactCurve.applies(problem.gap(), pattern)) {
            runSinglePatternExact(problem, pattern, result);
            return;
        }
        int n = problem.database().size();
        int[] supports = SupportNO.perSequence(pattern, problem.database(), problem.gap());

        List<CostCurve> curves = new ArrayList<>(n);
        for (int s = 0; s < n; s++) {
            EventSequence sequence = problem.database().get(s);
            Nettree nettree = Nettree.build(pattern, sequence, problem.gap());
            double[] weights = supports[s] == 0 && !weightsInEverySequence
                    ? new double[sequence.length()] : positionWeights(problem, sequence, s);
            curves.add(CostCurve.build(nettree, weights, config.refineLambda()));
        }

        int[] counts = plan(problem, supports, curves);
        for (int s = 0; s < n; s++) {
            if (counts[s] == 0) {
                continue;
            }
            CostCurve curve = curves.get(s);
            result.recordCertification(curve.isCertified(counts[s]));
            for (int position : curve.positions(counts[s])) {
                result.mask(s, position);
            }
        }
    }

    /**
     * One sensitive pattern with g- = 0: the exact curve of theorem P8 in every sequence, then the
     * remaining support per sequence (forced r - 1 for HIDE-SEQ, allocated for HIDE-DB), then the
     * positions the curve stores for that support.
     */
    private void runSinglePatternExact(HideProblem problem, Pattern pattern, Sanitization result) {
        if (config.allocation() != CutHideConfig.AllocationRule.DYNAMIC_PROGRAM) {
            throw new IllegalArgumentException("the exact curves of P8 are allocated by a dynamic "
                    + "program only; " + config.allocation() + " is defined for the lambda-sweep "
                    + "curves, so select Curves.LAMBDA_SWEEP for that variant");
        }
        FrontierDp.Order order = config.curves() == CutHideConfig.Curves.FRONTIER_DP_WEIGHT_FIRST
                ? new FrontierDp.Order(1, 0) : new FrontierDp.Order(0, 1);
        Solved solved = solveOrdered(problem, pattern, scaledWeights(problem, pattern), order);
        for (int s = 0; s < solved.positions().length; s++) {
            if (solved.positions()[s].length == 0) {
                continue;
            }
            result.recordCertification(true);
            for (int position : solved.positions()[s]) {
                result.mask(s, position);
            }
        }
    }

    /** A solution of one sensitive pattern: its masks, its weight, the positions per sequence. */
    private record Solved(int masks, long weight, int[][] positions) {
    }

    /** One vertex of the convex Pareto front of proposition P10, with its sanitization. */
    public record ParetoVertex(int masks, long weight, Sanitization sanitization) {
    }

    /**
     * The vertices of the convex Pareto front between |R| and the surrogate weight w(R), exactly
     * (proposition P10), for one sensitive pattern with g- = 0, in the weights of this
     * configuration. Sorted by masks: the first vertex is the solution with the fewest masks and
     * then the least weight (the standard CUT-HIDE), the last the solution with the least weight
     * and then the fewest masks. Weights are in the scaled unit of {@link CostCurve#SCALE}.
     */
    public List<ParetoVertex> paretoFront(HideProblem problem) {
        if (problem.sensitive().size() != 1
                || !ExactCurve.applies(problem.gap(), problem.sensitive().get(0))) {
            throw new IllegalArgumentException("the exact Pareto front needs one sensitive pattern "
                    + "and an exact program for its gap; got " + problem.sensitive().size() + " patterns, gap "
                    + problem.gap());
        }
        requireNonEmptyBand(problem);
        Pattern pattern = problem.sensitive().get(0);
        long[][] scaled = scaledWeights(problem, pattern);
        FrontierDp.Curve[] fewest = curves(problem, pattern, scaled, new FrontierDp.Order(0, 1), null);
        FrontierDp.Curve[] lightest = curves(problem, pattern, scaled, new FrontierDp.Order(1, 0), null);
        // A sequence whose two extreme curves agree at every target has, at every target, one
        // point that is best in masks and in weight at once: it is optimal for every order, so
        // its curve is reused for every order below instead of being solved again.
        FrontierDp.Curve[] fixed = new FrontierDp.Curve[fewest.length];
        for (int s = 0; s < fewest.length; s++) {
            if (Arrays.equals(fewest[s].masks(), lightest[s].masks())
                    && Arrays.equals(fewest[s].weight(), lightest[s].weight())) {
                fixed[s] = fewest[s];
            }
        }
        Solved left = allocate(problem, fewest, new FrontierDp.Order(0, 1));
        Solved right = allocate(problem, lightest, new FrontierDp.Order(1, 0));
        List<Solved> vertices = new ArrayList<>();
        vertices.add(left);
        if (right.masks() != left.masks() || right.weight() != left.weight()) {
            between(problem, pattern, scaled, fixed, left, right, vertices);
            vertices.add(right);
        }
        List<ParetoVertex> out = new ArrayList<>(vertices.size());
        for (Solved v : vertices) {
            Sanitization sanitization = new Sanitization(problem.database())
                    .method("CUT-HIDE Pareto vertex " + config);
            for (int s = 0; s < v.positions().length; s++) {
                for (int position : v.positions()[s]) {
                    sanitization.mask(s, position);
                }
            }
            if (sanitization.maskCount() != v.masks()) {
                throw new IllegalStateException("a Pareto vertex claims " + v.masks()
                        + " masks but holds " + sanitization.maskCount());
            }
            if (config.verifyPostcondition()) {
                verify(problem, sanitization);
            }
            out.add(new ParetoVertex(v.masks(), v.weight(), sanitization));
        }
        return out;
    }

    /**
     * Proposition P10(b): the vertices strictly between two adjacent known vertices, found along
     * the normal of the segment that joins them, added in the order of increasing masks.
     */
    private void between(HideProblem problem, Pattern pattern, long[][] scaled,
                         FrontierDp.Curve[] fixed, Solved y1, Solved y2, List<Solved> out) {
        long a = y2.masks() - y1.masks();
        long b = y1.weight() - y2.weight();
        if (a <= 0 || b <= 0) {
            throw new IllegalStateException("adjacent vertices must trade masks for weight: ("
                    + y1.masks() + ", " + y1.weight() + ") and (" + y2.masks() + ", " + y2.weight()
                    + ")");
        }
        FrontierDp.Order normal = new FrontierDp.Order(a, b);
        Solved y = allocate(problem, curves(problem, pattern, scaled, normal, fixed), normal);
        if (normal.scalar(y.masks(), y.weight()) >= normal.scalar(y1.masks(), y1.weight())) {
            return;
        }
        between(problem, pattern, scaled, fixed, y1, y, out);
        out.add(y);
        between(problem, pattern, scaled, fixed, y, y2, out);
    }

    /**
     * The position weights of every sequence, in the scaled unit of {@link CostCurve#SCALE}. Only the
     * sequences that hold an occurrence of {@code pattern} get computed weights: a mask goes only to a
     * position of an occurrence of the sensitive pattern, so the weights of any other sequence are
     * never read, and they are left at zero (the exact curve of such a sequence has sup_NO = 0 and no
     * mask whatever its weights). {@link #withWeightsInEverySequence} computes them everywhere.
     */
    private long[][] scaledWeights(HideProblem problem, Pattern pattern) {
        PhaseClock.enter("weights");
        try {
            return scaledWeightsTimed(problem, pattern);
        } finally {
            PhaseClock.exit();
        }
    }

    private long[][] scaledWeightsTimed(HideProblem problem, Pattern pattern) {
        int n = problem.database().size();
        long[][] scaled = new long[n][];
        for (int s = 0; s < n; s++) {
            EventSequence sequence = problem.database().get(s);
            if (!weightsInEverySequence && SupportNO.of(pattern, sequence, problem.gap()) == 0) {
                scaled[s] = new long[sequence.length()];
                continue;
            }
            double[] weights = positionWeights(problem, sequence, s);
            scaled[s] = new long[weights.length];
            for (int i = 0; i < weights.length; i++) {
                scaled[s][i] = Math.round(weights[i] * CostCurve.SCALE);
            }
        }
        return scaled;
    }

    /**
     * One sensitive pattern with g- = 0 under a lexicographic order of (masks, weight): the exact
     * curve of theorem P8 in every sequence, then the remaining support per sequence (forced
     * r - 1 for HIDE-SEQ, allocated for HIDE-DB), then the positions the curves store for it.
     */
    private Solved solveOrdered(HideProblem problem, Pattern pattern, long[][] scaled,
                                FrontierDp.Order order) {
        return allocate(problem, curves(problem, pattern, scaled, order, null), order);
    }

    /** The curve of every sequence under the order; a non-null {@code fixed[s]} is reused. */
    private FrontierDp.Curve[] curves(HideProblem problem, Pattern pattern, long[][] scaled,
                                      FrontierDp.Order order, FrontierDp.Curve[] fixed) {
        int n = problem.database().size();
        FrontierDp.Curve[] curves = new FrontierDp.Curve[n];
        PhaseClock.enter("exact-curve");
        try {
            for (int s = 0; s < n; s++) {
                curves[s] = fixed != null && fixed[s] != null ? fixed[s]
                        : deleting ? FrontierDp.solveDeleting(pattern, problem.database().get(s), problem.gap(),
                        scaled[s], order) : ExactCurve.solve(pattern, problem.database().get(s), problem.gap(),
                        scaled[s], order);
            }
        } finally {
            PhaseClock.exit();
        }
        return curves;
    }

    /** The remaining support per sequence under the order, and the positions the curves store. */
    private Solved allocate(HideProblem problem, FrontierDp.Curve[] curves, FrontierDp.Order order) {
        PhaseClock.enter("allocate");
        try {
            return allocateTimed(problem, curves, order);
        } finally {
            PhaseClock.exit();
        }
    }

    private Solved allocateTimed(HideProblem problem, FrontierDp.Curve[] curves, FrontierDp.Order order) {
        int n = curves.length;
        long total = 0;
        for (FrontierDp.Curve c : curves) {
            total += c.supNO();
        }
        int[] remaining = new int[n];
        for (int s = 0; s < n; s++) {
            remaining[s] = curves[s].supNO();
        }
        if (!problem.isDatabaseMode()) {
            for (int s = 0; s < n; s++) {
                remaining[s] = Math.min(curves[s].supNO(), problem.threshold() - 1);
            }
        } else {
            long needed = total - problem.threshold() + 1;
            if (needed > 0) {
                List<Integer> carrying = new ArrayList<>();
                for (int s = 0; s < n; s++) {
                    if (curves[s].supNO() > 0) {
                        carrying.add(s);
                    }
                }
                int[][] masks = new int[carrying.size()][];
                long[][] weight = new long[carrying.size()][];
                for (int c = 0; c < carrying.size(); c++) {
                    masks[c] = curves[carrying.get(c)].masks();
                    weight[c] = curves[carrying.get(c)].weight();
                }
                int[] chosen = Allocation.solveExact(masks, weight, (int) needed, order);
                for (int c = 0; c < carrying.size(); c++) {
                    remaining[carrying.get(c)] = chosen[c];
                }
            }
        }
        int totalMasks = 0;
        long totalWeight = 0;
        int[][] positions = new int[n][];
        for (int s = 0; s < n; s++) {
            if (remaining[s] >= curves[s].supNO()) {
                positions[s] = new int[0];
                continue;
            }
            positions[s] = curves[s].positions()[remaining[s]];
            totalMasks += curves[s].masks()[remaining[s]];
            totalWeight += curves[s].weight()[remaining[s]];
        }
        return new Solved(totalMasks, totalWeight, positions);
    }

    /** The masks per sequence: the allocation of P7 for HIDE-DB, the forced counts for HIDE-SEQ. */
    private int[] plan(HideProblem problem, int[] supports, List<CostCurve> curves) {
        int n = supports.length;
        int[] counts = new int[n];
        if (!problem.isDatabaseMode()) {
            for (int s = 0; s < n; s++) {
                counts[s] = Math.max(0, supports[s] - problem.threshold() + 1);
            }
            return counts;
        }
        long total = 0;
        for (int f : supports) {
            total += f;
        }
        long needed = total - problem.threshold() + 1;
        if (needed <= 0) {
            return counts;
        }
        Allocation.Result allocation = config.allocation() == CutHideConfig.AllocationRule.DYNAMIC_PROGRAM
                ? Allocation.solve(curves, (int) needed)
                : Allocation.greedy(curves, (int) needed);
        return allocation.counts();
    }

    /**
     * Several sensitive patterns, step 7: repeatedly mask the position with the largest ratio of
     * total drop in sensitive support to 1 + w(i), recomputing after each mask on the index. The
     * problem is NP-hard by L4a, so this is a heuristic and SC3 measures its distance to the exact
     * integer program on the small instances.
     */
    private void runMultiPattern(HideProblem problem, Sanitization result) {
        PhaseClock.enter("multi-pattern-greedy");
        try {
            if (problem.isDatabaseMode()) {
                runMultiPatternDatabase(problem, result);
            } else {
                runMultiPatternPerSequence(problem, result);
            }
        } finally {
            PhaseClock.exit();
        }
    }

    /**
     * The best position of one sequence together with what masking it would buy. {@code drop}
     * marks the patterns the position is vital for and is what step 7 ranks by; {@code exactDrop}
     * is the drop in sup_NO that masking it really causes, which is what the ledger subtracts. The
     * two agree when mu(P) = 1; with repeated items one position carries several nodes and its
     * mask can lower a support by more than one.
     */
    private record Candidate(int sequence, int position, double weight, int[] drop,
                             int[] exactDrop) {

        double ratio(long[] needed) {
            int gain = 0;
            for (int p = 0; p < drop.length; p++) {
                if (needed[p] > 0) {
                    gain += drop[p];
                }
            }
            return gain / (1 + weight);
        }
    }

    /**
     * HIDE-DB with several sensitive patterns: step 7 of CUT-HIDE, run over the whole database.
     *
     * <p>The database threshold couples the sequences. A mask placed anywhere counts against the
     * same global gap, so the choice cannot be made one sequence at a time; doing that over-masks,
     * because each sequence would drive its own support down without knowing what the others
     * already removed. Each round therefore takes the position with the largest ratio of total drop
     * in sensitive support to 1 + w(i) across all of D, then recomputes.
     *
     * <p>Only the sequence just masked changes, so only its candidate is rebuilt and the rest are
     * reused. They do have to be dropped when a pattern becomes satisfied, because the best position
     * inside a sequence depends on which patterns still count — though not on how much they still
     * need, so that happens at most once per sensitive pattern.
     *
     * <p>The weights w(i) are computed once per sequence, on the unmasked sequence. Step 4 describes
     * them that way, and the design doc already declares the weight an approximation because the
     * effect of several masks does not add up.
     *
     * <p>This is a heuristic: the problem is NP-hard by L4a. SC3 measures its distance to the exact
     * solver on the small instances.
     */
    private void runMultiPatternDatabase(HideProblem problem, Sanitization result) {
        int patternCount = problem.sensitive().size();
        int sequenceCount = problem.database().size();

        long[] needed = new long[patternCount];
        for (int p = 0; p < patternCount; p++) {
            long total = SupportNO.of(problem.sensitive().get(p), problem.database(), problem.gap());
            needed[p] = Math.max(0, total - problem.threshold() + 1);
        }
        if (allSatisfied(needed)) {
            return;
        }

        List<Integer> carrying = new ArrayList<>();
        for (int s = 0; s < sequenceCount; s++) {
            for (Pattern p : problem.sensitive()) {
                if (SupportNO.of(p, problem.database().get(s), problem.gap()) > 0) {
                    carrying.add(s);
                    break;
                }
            }
        }

        Map<Integer, Set<Integer>> masked = new HashMap<>();
        Map<Integer, double[]> weights = new HashMap<>();
        List<int[]> order = new ArrayList<>();
        Candidate[] best = new Candidate[sequenceCount];
        for (int s : carrying) {
            best[s] = bestInSequence(problem, s, masked, weights, needed);
        }
        boolean[] satisfied = satisfiedFlags(needed);

        while (!allSatisfied(needed)) {
            Candidate pick = null;
            double pickRatio = 0;
            for (int s : carrying) {
                Candidate c = best[s];
                if (c == null) {
                    continue;
                }
                double ratio = c.ratio(needed);
                if (ratio > pickRatio) {
                    pickRatio = ratio;
                    pick = c;
                }
            }
            if (pick == null) {
                // Cannot happen while the ledger is exact: a pattern that still counts has a
                // positive support in some sequence, and by L0 (Menger on the Nettree) any node of
                // a least vertex cut there is vital, so that sequence offers a position.
                throw new IllegalStateException("no position lowers a sensitive support any "
                        + "further, yet the database threshold is still exceeded: still needed "
                        + Arrays.toString(needed) + ", threshold " + problem.threshold());
            }
            // The ledger subtracts the exact drop, not the vital marks: with repeated items one
            // position can carry several nodes, and counting one per vital position would leave the
            // ledger above the true support, so the greedy would mask patterns already hidden.
            int[] drop = pick.exactDrop();
            masked.computeIfAbsent(pick.sequence(), k -> new TreeSet<>()).add(pick.position());
            result.mask(pick.sequence(), pick.position());
            order.add(new int[] {pick.sequence(), pick.position()});
            for (int p = 0; p < patternCount; p++) {
                needed[p] = Math.max(0, needed[p] - drop[p]);
            }
            best[pick.sequence()] = bestInSequence(problem, pick.sequence(), masked, weights, needed);

            boolean[] now = satisfiedFlags(needed);
            if (!Arrays.equals(satisfied, now)) {
                // The set of patterns that still count changed, so every cached choice may be stale.
                satisfied = now;
                for (int s : carrying) {
                    if (s != pick.sequence()) {
                        best[s] = bestInSequence(problem, s, masked, weights, needed);
                    }
                }
            }
        }
        if (config.refineSeveral()) {
            refineSeveral(problem, result, order);
        }
    }

    /**
     * The refinement on a feasible solution of another method: the same procedure as after the greedy of this class, with
     * the masks visited in reverse of the order in which that method chose them.
     */
    public void refine(HideProblem problem, Sanitization solution) {
        if (!problem.isDatabaseMode() || problem.sensitive().size() < 2) {
            throw new IllegalArgumentException("the refinement is defined for HIDE-DB with several sensitive patterns");
        }
        refineSeveral(problem, solution, solution.order());
        verify(problem, solution);
    }

    /**
     * The several-pattern refinement of proposition P15, on a solution that hides every pattern.
     *
     * <p>First, every component of the shared-item graph that holds a single pattern P: its masks
     * are those whose item belongs to P (proposition P14(a)), and they are replaced by the exact
     * single-pattern solution of P when that uses fewer masks. Second, the reverse delete: masks
     * are visited in reverse order of choice (the replacing masks last) and a mask is removed when
     * every pattern stays hidden without it. Removing a mask never lowers a support (P5(a)), so
     * the delete lowers |R| and never raises Lost; the result is minimal under inclusion.
     */
    private void refineSeveral(HideProblem problem, Sanitization result, List<int[]> order) {
        List<Pattern> sensitive = problem.sensitive();
        SequenceDatabase database = problem.database();
        int n = sensitive.size();
        int[] component = SharedItems.components(sensitive);
        int[] size = new int[n];
        for (int k = 0; k < n; k++) {
            size[component[k]]++;
        }
        List<int[]> appended = new ArrayList<>();
        int replaced = 0;
        for (int k = 0; k < n; k++) {
            if (size[component[k]] != 1) {
                continue;
            }
            Pattern p = sensitive.get(k);
            List<int[]> part = new ArrayList<>();
            for (Map.Entry<Integer, Set<Integer>> e : result.masked().entrySet()) {
                int[] events = database.get(e.getKey()).events();
                for (int position : e.getValue()) {
                    if (p.contains(events[position])) {
                        part.add(new int[] {e.getKey(), position});
                    }
                }
            }
            HideProblem single = problem.withSensitive(List.of(p));
            Sanitization exact = new Sanitization(database);
            runSinglePattern(single, p, exact);
            if (exact.maskCount() < part.size()) {
                for (int[] m : part) {
                    result.unmask(m[0], m[1]);
                }
                for (Map.Entry<Integer, Set<Integer>> e : exact.masked().entrySet()) {
                    for (int position : e.getValue()) {
                        result.mask(e.getKey(), position);
                        appended.add(new int[] {e.getKey(), position});
                    }
                }
                replaced++;
            }
        }

        long[] total = new long[n];
        SequenceDatabase current = result.sanitized();
        for (int k = 0; k < n; k++) {
            total[k] = SupportNO.of(sensitive.get(k), current, problem.gap());
        }
        List<int[]> visit = new ArrayList<>();
        for (int i = order.size() - 1; i >= 0; i--) {
            visit.add(order.get(i));
        }
        for (int i = appended.size() - 1; i >= 0; i--) {
            visit.add(appended.get(i));
        }
        int removed = 0;
        for (int[] m : visit) {
            Deadline.check();
            int s = m[0];
            int position = m[1];
            Set<Integer> here = result.maskedIn(s);
            if (!here.contains(position)) {
                continue;
            }
            EventSequence original = database.get(s);
            EventSequence before = original.mask(here);
            Set<Integer> without = new TreeSet<>(here);
            without.remove(position);
            EventSequence after = original.mask(without);
            int item = original.events()[position];
            long[] changed = new long[n];
            boolean hidden = true;
            for (int k = 0; k < n && hidden; k++) {
                Pattern p = sensitive.get(k);
                if (!p.contains(item)) {
                    continue;
                }
                long rise = SupportNO.of(p, after, problem.gap()) - SupportNO.of(p, before, problem.gap());
                changed[k] = rise;
                hidden = total[k] + rise < problem.threshold();
            }
            if (hidden) {
                result.unmask(s, position);
                for (int k = 0; k < n; k++) {
                    total[k] += changed[k];
                }
                removed++;
            }
        }
        result.recordRefinement(replaced, removed);
    }

    /** Rebuilds one sequence's index over its current mask and returns its best position. */
    private Candidate bestInSequence(HideProblem problem, int sequenceIndex,
                                     Map<Integer, Set<Integer>> masked,
                                     Map<Integer, double[]> weights, long[] needed) {
        EventSequence original = problem.database().get(sequenceIndex);
        Set<Integer> here = masked.getOrDefault(sequenceIndex, Set.of());
        EventSequence sequence = here.isEmpty() ? original : original.mask(here);
        NettreeCutIndex index = new NettreeCutIndex(sequence, problem.gap());
        for (Pattern p : problem.sensitive()) {
            index.add(p, true);
        }
        double[] w = weights.computeIfAbsent(sequenceIndex,
                k -> positionWeights(problem, original, k));

        int patternCount = problem.sensitive().size();
        int[][] dropAt = new int[original.length()][];
        for (int p = 0; p < patternCount; p++) {
            if (needed[p] == 0) {
                continue;
            }
            for (int position : index.vitalPositions(p)) {
                if (dropAt[position] == null) {
                    dropAt[position] = new int[patternCount];
                }
                dropAt[position][p] = 1;
            }
        }

        if (config.exactDropDatabase()) {
            // Score by the exact drop of each pattern still needed when position i is masked on top of the masks of
            // this sequence, capped at what the pattern still needs; the candidates stay the positions with a vital
            // node, as under HIDE-SEQ. With distinct items the drop at a vital position is 1, so nothing changes.
            int[] events = original.events();
            for (int i = 0; i < original.length(); i++) {
                if (dropAt[i] == null || here.contains(i)) {
                    continue;
                }
                List<Integer> plus = new ArrayList<>(here);
                plus.add(i);
                EventSequence after = original.mask(plus);
                int[] exact = new int[patternCount];
                for (int p = 0; p < patternCount; p++) {
                    Pattern pattern = problem.sensitive().get(p);
                    if (needed[p] == 0 || !pattern.contains(events[i])) {
                        continue;
                    }
                    long d = index.supNO(p) - SupportNO.of(pattern, after, problem.gap());
                    exact[p] = (int) Math.min(d, needed[p]);
                }
                dropAt[i] = exact;
            }
        }
        Candidate best = null;
        double bestRatio = 0;
        for (int i = 0; i < original.length(); i++) {
            if (dropAt[i] == null || here.contains(i)) {
                continue;
            }
            Candidate candidate = new Candidate(sequenceIndex, i, w[i], dropAt[i], null);
            double ratio = candidate.ratio(needed);
            if (ratio > bestRatio) {
                bestRatio = ratio;
                best = candidate;
            }
        }
        if (best == null) {
            return null;
        }
        // The index is not used again, so masking the chosen position on it is free; its flow
        // repair returns the exact drop of every pattern (remark O1 for several nodes).
        return new Candidate(best.sequence(), best.position(), best.weight(), best.drop(),
                index.maskPosition(best.position()));
    }

    private static boolean[] satisfiedFlags(long[] needed) {
        boolean[] flags = new boolean[needed.length];
        for (int p = 0; p < needed.length; p++) {
            flags[p] = needed[p] == 0;
        }
        return flags;
    }

    private static boolean allSatisfied(long[] needed) {
        for (long value : needed) {
            if (value > 0) {
                return false;
            }
        }
        return true;
    }

    /**
     * HIDE-SEQ with several patterns: the sequences are independent, so one loop each. With r = 1 and the
     * configuration's {@code minimumPerSequence}, a sequence gets a set of masks of least size, proven or, where the
     * search stops early, no larger than what the greedy rule gives. In the greedy rule a candidate is a
     * position vital for a pattern still at or above r; its score is the exact drop it causes, summed over
     * those patterns and capped per pattern at what the pattern still needs ({@link #exactDropPerPosition}),
     * divided by 1 + w(i). A position of a repeated item can carry several nodes of one pattern, so masking
     * it can lower that support by more than one; counting each vital pattern once would miss this.
     */
    private void runMultiPatternPerSequence(HideProblem problem, Sanitization result) {
        boolean minimum = config.minimumPerSequence() && problem.threshold() == 1;
        for (int s = 0; s < problem.database().size(); s++) {
            EventSequence sequence = problem.database().get(s);
            // The sensitive patterns alone decide whether the sequence needs a mask; the band patterns, which only
            // weigh the positions, are indexed for the sequences that do. A sequence in which no sensitive pattern is
            // even a subsequence has no occurrence under any gap constraint and is passed without an index.
            if (!someSensitiveSubsequence(problem, sequence)) {
                continue;
            }
            NettreeCutIndex index = sensitiveIndex(problem, sequence);
            if (!needsMask(index, problem)) {
                continue;
            }
            double[] factor = addBand(problem, sequence, index);
            int[] searched = null;
            if (minimum) {
                // With r = 1 no occurrence may remain: the sequence gets a hitting set of its occurrences of least
                // size and then of least weight, the weight being that of the unmasked sequence.
                double[] weights;
                PhaseClock.enter("weights");
                try {
                    weights = indexWeights(index, factor);
                } finally {
                    PhaseClock.exit();
                }
                OccurrenceHittingSet.Solution solution;
                PhaseClock.enter("per-sequence-minimum");
                try {
                    solution = OccurrenceHittingSet.solve(sequence, problem.sensitive(), problem.gap(), weights,
                            perSequenceNodes, perSequenceOccurrences);
                } finally {
                    PhaseClock.exit();
                }
                result.recordCertification(solution.minimumProven());
                if (solution.enumerated()) {
                    searched = solution.positions();
                }
                if (solution.minimumProven()) {
                    for (int position : searched) {
                        result.mask(s, position);
                    }
                    continue;
                }
            }
            // The greedy rule: alone when the minimum is not asked for or the sequence has too many occurrences to
            // list, and beside a search that stopped early, where the smaller of the two sets is kept (the searched
            // one on a tie), so no sequence gets more masks than the greedy rule gives it.
            List<Integer> greedy = greedyPerSequence(problem, sequence, index, factor, s);
            if (searched != null && searched.length <= greedy.size()) {
                for (int position : searched) {
                    result.mask(s, position);
                }
            } else {
                for (int position : greedy) {
                    result.mask(s, position);
                }
            }
        }
    }

    /** The masks the greedy rule of HIDE-SEQ gives one sequence, in the order chosen; the index is masked along. */
    private List<Integer> greedyPerSequence(HideProblem problem, EventSequence sequence, NettreeCutIndex index,
                                            double[] factor, int s) {
        List<Integer> chosen = new ArrayList<>();
        while (needsMask(index, problem)) {
            double[] weights = indexWeights(index, factor);
            double[] vital = sensitiveDropPerPosition(index, sequence.length(), problem.threshold());
            double[] drop = exactDropPerPosition(index, sequence, problem, vital);
            int target = -1;
            double bestRatio = 0;
            for (int i = 0; i < sequence.length(); i++) {
                if (index.isMasked(i) || drop[i] <= 0) {
                    continue;
                }
                double ratio = drop[i] / (1 + weights[i]);
                if (ratio > bestRatio) {
                    bestRatio = ratio;
                    target = i;
                }
            }
            if (target < 0) {
                throw new IllegalStateException("no position lowers a sensitive support in "
                        + "sequence " + s + ", yet the limit is still exceeded");
            }
            index.maskPosition(target);
            chosen.add(target);
        }
        return chosen;
    }

    /** True while some sensitive pattern still exceeds the per-sequence limit r of HIDE-SEQ. */
    private boolean needsMask(NettreeCutIndex index, HideProblem problem) {
        for (int id = 0; id < index.patternCount(); id++) {
            if (index.isSensitive(id) && index.supNO(id) >= problem.threshold()) {
                return true;
            }
        }
        return false;
    }

    /**
     * How much total sensitive support each position would remove, by L5: one pass over the vital
     * sets of the sensitive patterns, not one flow per candidate position. Only the patterns still at
     * or above the limit r in this sequence count, as in the database loop, where only a pattern that
     * is still needed counts ({@link Candidate#ratio}): a pattern already below r gains nothing from a
     * mask, and counting it would lead the greedy to positions that leave the remaining patterns above r.
     */
    private double[] sensitiveDropPerPosition(NettreeCutIndex index, int length, int threshold) {
        double[] drop = new double[length];
        for (int id = 0; id < index.patternCount(); id++) {
            if (!index.isSensitive(id) || index.supNO(id) < threshold) {
                continue;
            }
            for (int position : index.vitalPositions(id)) {
                drop[position] += 1;
            }
        }
        return drop;
    }

    /**
     * For every position with a positive vital count that is not yet masked: the exact drop of the patterns
     * still at or above r when the position is masked on top of the masks already placed in the sequence,
     * each pattern capped at what it still needs, sup_NO - r + 1. A pattern whose items do not include the
     * event at the position cannot lose support there and is skipped.
     */
    private double[] exactDropPerPosition(NettreeCutIndex index, EventSequence sequence, HideProblem problem,
                                          double[] vital) {
        int r = problem.threshold();
        List<Integer> masked = index.maskedPositions();
        double[] exact = new double[sequence.length()];
        int[] events = sequence.events();
        for (int i = 0; i < sequence.length(); i++) {
            if (vital[i] <= 0 || index.isMasked(i)) {
                continue;
            }
            List<Integer> plus = new ArrayList<>(masked);
            plus.add(i);
            EventSequence after = sequence.mask(plus);
            double gain = 0;
            for (int id = 0; id < index.patternCount(); id++) {
                if (!index.isSensitive(id) || index.supNO(id) < r) {
                    continue;
                }
                Pattern p = index.pattern(id);
                if (!p.contains(events[i])) {
                    continue;
                }
                int now = index.supNO(id);
                int d = now - SupportNO.of(p, after, problem.gap());
                gain += Math.min(d, now - r + 1);
            }
            exact[i] = gain;
        }
        return exact;
    }

    /**
     * True when some sensitive pattern is a subsequence of the sequence with the gaps ignored: a condition every
     * occurrence under a gap constraint meets, checked in one pass per pattern without building anything.
     */
    private static boolean someSensitiveSubsequence(HideProblem problem, EventSequence sequence) {
        PhaseClock.enter("index");
        try {
            for (Pattern p : problem.sensitive()) {
                if (isSubsequence(p, sequence)) {
                    return true;
                }
            }
            return false;
        } finally {
            PhaseClock.exit();
        }
    }

    /** True when the pattern is a subsequence of the unmasked events of the sequence, the gaps ignored. */
    public static boolean isSubsequence(Pattern p, EventSequence sequence) {
        int matched = 0;
        int m = p.length();
        for (int i = 0, n = sequence.length(); i < n && matched < m; i++) {
            int item = sequence.at(i);
            if (item != EventSequence.MASK && item == p.at(matched)) {
                matched++;
            }
        }
        return matched == m;
    }

    /**
     * The check of the output under HIDE-SEQ with several patterns: as {@link #verify}, with the support computed
     * only where the pattern is still a subsequence of the masked sequence; elsewhere it is zero.
     */
    private void verifySequences(HideProblem problem, Sanitization result) {
        var sanitized = problem.database().mask(result.masked());
        for (Pattern p : problem.sensitive()) {
            for (int s = 0; s < sanitized.size(); s++) {
                if (!isSubsequence(p, sanitized.get(s))) {
                    continue;
                }
                int support = SupportNO.of(p, sanitized.get(s), problem.gap());
                if (support >= problem.threshold()) {
                    throw new IllegalStateException("post-condition failed for " + p
                            + " in sequence " + s + ": sup_NO = " + support
                            + " >= r = " + problem.threshold());
                }
            }
        }
    }

    /** The index of one sequence over the sensitive patterns, in their order. */
    private NettreeCutIndex sensitiveIndex(HideProblem problem, EventSequence sequence) {
        PhaseClock.enter("index");
        try {
            NettreeCutIndex index = new NettreeCutIndex(sequence, problem.gap());
            for (Pattern p : problem.sensitive()) {
                index.add(p, true);
            }
            return index;
        } finally {
            PhaseClock.exit();
        }
    }

    /**
     * Adds the band patterns of {@link #bandToIndex} to an index that holds the sensitive patterns, and returns the
     * factor of every pattern of the index, zero for the sensitive ones. A band pattern left out keeps no vital
     * position on a position a mask may take, and masks only remove nodes, so it stays without one as the masks
     * accumulate.
     */
    private double[] addBand(HideProblem problem, EventSequence sequence, NettreeCutIndex index) {
        PhaseClock.enter("band-index");
        try {
            int[] band = bandToIndex(problem, sequence);
            double[] factor = new double[problem.sensitive().size() + band.length];
            for (int k : band) {
                factor[index.add(nearThreshold.get(k), false)] = nearThresholdFactor[k];
            }
            return factor;
        } finally {
            PhaseClock.exit();
        }
    }

    private double[] indexWeights(NettreeCutIndex index, double[] factor) {
        if (config.weighting() == CutHideConfig.Weighting.UNIFORM) {
            return new double[index.sequence().length()];
        }
        return index.positionWeights(factor);
    }

    /** Position weights for one sequence, built from a throw-away index over B_eps only. */
    private double[] positionWeights(HideProblem problem, EventSequence sequence, int sequenceIndex) {
        if (explicitWeights != null) {
            return explicitWeights[sequenceIndex];
        }
        if (config.weighting() == CutHideConfig.Weighting.UNIFORM) {
            return new double[sequence.length()];
        }
        NettreeCutIndex index = new NettreeCutIndex(sequence, problem.gap());
        int[] band = bandToIndex(problem, sequence);
        double[] factor = new double[band.length];
        for (int j = 0; j < band.length; j++) {
            index.add(nearThreshold.get(band[j]), false);
            factor[j] = nearThresholdFactor[band[j]];
        }
        return index.positionWeights(factor);
    }

    /**
     * Step 8: recompute sup_NO of every sensitive pattern on D-prime. HF is zero by design, so a
     * failure here is a bug, not a result; the scenarios report it as such.
     */
    private void verify(HideProblem problem, Sanitization result) {
        verifyReleased(problem, problem.database().mask(result.masked()));
    }

    private static void verifyReleased(HideProblem problem, SequenceDatabase sanitized) {
        for (Pattern p : problem.sensitive()) {
            if (problem.isDatabaseMode()) {
                long support = SupportNO.of(p, sanitized, problem.gap());
                if (support >= problem.threshold()) {
                    throw new IllegalStateException("post-condition failed for " + p
                            + ": sup_NO(P, D-prime) = " + support + " >= sigma = " + problem.threshold());
                }
            } else {
                for (int s = 0; s < sanitized.size(); s++) {
                    int support = SupportNO.of(p, sanitized.get(s), problem.gap());
                    if (support >= problem.threshold()) {
                        throw new IllegalStateException("post-condition failed for " + p
                                + " in sequence " + s + ": sup_NO = " + support
                                + " >= r = " + problem.threshold());
                    }
                }
            }
        }
    }
}
