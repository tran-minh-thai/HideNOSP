// SPDX-License-Identifier: MIT
package hidenosp;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.hide.ExactCurve;
import hidenosp.hide.FrontierDp;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The exact program at the edge of the maximum gap. Two consecutive nodes of an occurrence may be
 * g+ + 1 positions apart (g+ events between them) but not g+ + 2. The program stores, per level,
 * the distance back to the latest reachable node, ages it by the distance to the next position that
 * carries an item of P, accepts a node when that distance is at most g+ + 1, and only then lets a
 * distance above g+ expire. A program that merged "g+ + 1 back" with "expired" would lose the
 * occurrences whose step is exactly g+ + 1.
 *
 * <p>The instances are built so that consecutive items of the pattern sit g+ + 1 or g+ + 2
 * positions apart, separated by filler events that are not in the pattern (positions the program
 * skips). The reference is written from the definition alone, independently of
 * {@link GapConstraint#lastNext} and of the flow: an occurrence is a tuple of increasing positions
 * whose consecutive differences are at most g+ + 1; sup_NO is the largest set of occurrences that
 * share no position at the same level, found by exhaustive search; the least masking tries every
 * subset of positions.
 */
class FrontierDpBoundaryTest {

    /** Filler event: never an item of the generated patterns. */
    private static final int FILLER = 9;

    /** Counts of one run of the check for one g+. */
    record Result(int gmax, int instances, int targets, int mismatches, int stepAtEdge,
                  int edgeDecides, int beyondEdgeDecides, int largestStates, String firstMismatch) {
    }

    // ---------------------------------------------------------------- reference, from the definition

    /** Every occurrence of the pattern, consecutive positions at most gmax + 1 apart. */
    static List<int[]> occurrences(int[] items, int[] events, int gmax) {
        List<int[]> out = new ArrayList<>();
        extend(items, events, gmax, 0, -1, new int[items.length], out);
        return out;
    }

    private static void extend(int[] items, int[] events, int gmax, int level, int previous,
                               int[] current, List<int[]> out) {
        if (level == items.length) {
            out.add(current.clone());
            return;
        }
        for (int i = previous + 1; i < events.length; i++) {
            if (level > 0 && i - previous > gmax + 1) {
                break;
            }
            if (events[i] == items[level]) {
                current[level] = i;
                extend(items, events, gmax, level + 1, i, current, out);
            }
        }
    }

    /** sup_NO by exhaustive search over sets of occurrences sharing no position at one level. */
    static int supNO(int[] items, int[] events, int gmax) {
        List<int[]> all = occurrences(items, events, gmax);
        return pack(all, 0, new ArrayList<>(), 0);
    }

    private static int pack(List<int[]> all, int index, List<int[]> chosen, int best) {
        if (chosen.size() + all.size() - index <= best) {
            return best;
        }
        if (index == all.size()) {
            return Math.max(best, chosen.size());
        }
        int[] candidate = all.get(index);
        boolean free = true;
        for (int[] c : chosen) {
            for (int j = 0; j < c.length && free; j++) {
                if (c[j] == candidate[j]) {
                    free = false;
                }
            }
            if (!free) {
                break;
            }
        }
        if (free) {
            chosen.add(candidate);
            best = pack(all, index + 1, chosen, best);
            chosen.remove(chosen.size() - 1);
        }
        return pack(all, index + 1, chosen, best);
    }

    private static int[] masked(int[] events, int subset) {
        int[] out = events.clone();
        for (int i = 0; i < out.length; i++) {
            if ((subset & (1 << i)) != 0) {
                out[i] = EventSequence.MASK;
            }
        }
        return out;
    }

    /** {least masks[t], least weight at that size[t]} for t = 0 .. F, over every position subset. */
    static long[][] bySubsets(int[] items, int[] events, int gmax, long[] w, int f) {
        long[] masks = new long[f + 1];
        long[] weight = new long[f + 1];
        Arrays.fill(masks, Long.MAX_VALUE);
        Arrays.fill(weight, Long.MAX_VALUE);
        int n = events.length;
        for (int subset = 0; subset < (1 << n); subset++) {
            int size = Integer.bitCount(subset);
            long sum = 0;
            for (int i = 0; i < n; i++) {
                if ((subset & (1 << i)) != 0) {
                    sum += w[i];
                }
            }
            int support = supNO(items, masked(events, subset), gmax);
            // A subset reaching support s reaches every t >= s.
            for (int t = support; t <= f; t++) {
                if (size < masks[t] || (size == masks[t] && sum < weight[t])) {
                    masks[t] = size;
                    weight[t] = sum;
                }
            }
        }
        return new long[][] {masks, weight};
    }

    // ---------------------------------------------------------------- instances at the edge

    /**
     * A pattern over up to three items (repeats allowed) and a sequence whose pattern-carrying
     * positions are mostly g+ + 1 or g+ + 2 apart, at most {@code maxLength} positions.
     */
    static int[][] instance(Random random, int gmax, int maxLength) {
        int alphabet = 1 + random.nextInt(3);
        int m = 2 + random.nextInt(3);
        int[] items = new int[m];
        for (int j = 0; j < m; j++) {
            items[j] = random.nextInt(alphabet);
        }
        List<Integer> events = new ArrayList<>();
        for (int k = random.nextInt(2); k > 0; k--) {
            events.add(FILLER);
        }
        while (true) {
            // Mostly the next item of the pattern, so that occurrences form across the edge.
            int item = random.nextInt(4) == 0 ? random.nextInt(alphabet) : items[random.nextInt(m)];
            if (events.size() + 1 > maxLength) {
                break;
            }
            events.add(item);
            // g+ fillers give a step of g+ + 1, g+ + 1 fillers a step of g+ + 2; g+ - 1 and the
            // random draw give steps that leave a node exactly g+ back after the next position.
            int u = random.nextInt(20);
            int fill = u < 6 ? gmax : u < 12 ? gmax + 1 : u < 15 ? Math.max(0, gmax - 1)
                    : random.nextInt(gmax + 3);
            if (events.size() + fill + 1 > maxLength) {
                break;
            }
            for (int k = 0; k < fill; k++) {
                events.add(FILLER);
            }
        }
        int[] seq = new int[events.size()];
        for (int i = 0; i < seq.length; i++) {
            seq[i] = events.get(i);
        }
        return new int[][] {items, seq};
    }

    /** True when some occurrence has a step of exactly gmax + 1 positions. */
    private static boolean usesEdgeStep(int[] items, int[] events, int gmax) {
        for (int[] o : occurrences(items, events, gmax)) {
            for (int j = 1; j < o.length; j++) {
                if (o[j] - o[j - 1] == gmax + 1) {
                    return true;
                }
            }
        }
        return false;
    }

    // ---------------------------------------------------------------- the check

    static Result check(int gmax, int count, long seed, int maxLength) {
        Random random = new Random(seed);
        GapConstraint gap = new GapConstraint(0, gmax);
        int targets = 0;
        int mismatches = 0;
        int stepAtEdge = 0;
        int edgeDecides = 0;
        int beyondEdgeDecides = 0;
        int largest = 0;
        String first = "";
        for (int trial = 0; trial < count; trial++) {
            int[][] inst = instance(random, gmax, maxLength);
            int[] items = inst[0];
            int[] events = inst[1];
            long[] w = new long[events.length];
            for (int i = 0; i < w.length; i++) {
                w[i] = random.nextInt(10);
            }
            int f = supNO(items, events, gmax);
            if (usesEdgeStep(items, events, gmax)) {
                stepAtEdge++;
            }
            // The edge decides when allowing one position less changes sup_NO; one position more
            // decides when allowing it changes sup_NO.
            if (gmax > 0 ? supNO(items, events, gmax - 1) != f : supNO(items, events, -1) != f) {
                edgeDecides++;
            }
            if (supNO(items, events, gmax + 1) != f) {
                beyondEdgeDecides++;
            }
            long[][] expected = bySubsets(items, events, gmax, w, f);
            String where = Arrays.toString(items) + " in " + Arrays.toString(events) + " g+ " + gmax;
            FrontierDp.Curve curve;
            try {
                curve = ExactCurve.solve(new Pattern(items), new EventSequence(trial, events), gap, w);
            } catch (IllegalStateException e) {
                // The program's own consistency check fired: a failure, not a pass.
                mismatches++;
                first = first.isEmpty() ? "program refused: " + e.getMessage() + ", " + where : first;
                continue;
            }
            largest = Math.max(largest, curve.states());
            if (curve.supNO() != f) {
                mismatches++;
                first = first.isEmpty() ? "sup_NO " + curve.supNO() + " vs " + f + ", " + where : first;
                continue;
            }
            for (int t = 0; t <= f; t++) {
                targets++;
                boolean ok = curve.masks()[t] == expected[0][t] && curve.weight()[t] == expected[1][t];
                int subset = 0;
                for (int i : curve.positions()[t]) {
                    subset |= 1 << i;
                }
                ok &= curve.positions()[t].length == curve.masks()[t]
                        && supNO(items, masked(events, subset), gmax) <= t;
                if (!ok) {
                    mismatches++;
                    if (first.isEmpty()) {
                        first = "t " + t + ": program (" + curve.masks()[t] + ", " + curve.weight()[t]
                                + ") vs subsets (" + expected[0][t] + ", " + expected[1][t] + "), " + where;
                    }
                }
            }
        }
        return new Result(gmax, count, targets, mismatches, stepAtEdge, edgeDecides, beyondEdgeDecides,
                largest, first);
    }

    static String report(Result r) {
        return String.format("g+ = %d: %d instances, %d targets, %d mismatches; an occurrence steps exactly "
                        + "g+ + 1 in %d, sup_NO changes with g+ - 1 in %d and with g+ + 1 in %d; largest "
                        + "state count %d%s", r.gmax(), r.instances(), r.targets(), r.mismatches(),
                r.stepAtEdge(), r.edgeDecides(), r.beyondEdgeDecides(), r.largestStates(),
                r.firstMismatch().isEmpty() ? "" : "; first mismatch: " + r.firstMismatch());
    }

    @Test
    @DisplayName("steps of exactly g+ + 1 are kept and g+ + 2 refused, against the definition, g+ = 0..3")
    void edgeOfTheMaximumGap() {
        for (int gmax = 0; gmax <= 3; gmax++) {
            Result r = check(gmax, 1000, 2026L + gmax, 12);
            System.out.println(report(r));
            assertEquals(0, r.mismatches(), report(r));
            // The check must have met the cases it exists for.
            assertEquals(1000, r.instances());
            assertTrue(r.stepAtEdge() >= 150, "instances with a step of exactly g+ + 1: " + r.stepAtEdge());
            assertTrue(r.edgeDecides() >= 150, "instances where the step g+ + 1 decides: " + r.edgeDecides());
            assertTrue(r.beyondEdgeDecides() >= 150, "instances where a step g+ + 2 would count: "
                    + r.beyondEdgeDecides());
        }
    }

    /** Runs the check without JUnit; arguments: instances per g+ (default 1000), seed base (2026). */
    public static void main(String[] args) {
        int count = args.length > 0 ? Integer.parseInt(args[0]) : 1000;
        long seed = args.length > 1 ? Long.parseLong(args[1]) : 2026L;
        int bad = 0;
        for (int gmax = 0; gmax <= 3; gmax++) {
            Result r = check(gmax, count, seed + gmax, 12);
            System.out.println(report(r));
            bad += r.mismatches();
        }
        System.exit(bad == 0 ? 0 : 1);
    }
}
