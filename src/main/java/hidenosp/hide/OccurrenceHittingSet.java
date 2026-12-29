// SPDX-License-Identifier: MIT
package hidenosp.hide;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Nettree;
import hidenosp.core.Pattern;
import hidenosp.util.Deadline;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;

/**
 * The least masking of several patterns in one sequence when no occurrence may remain, which is HIDE-SEQ with
 * r = 1: sup_NO(P, S) &lt; 1 exactly when P has no occurrence in S, and a mask removes the occurrences through its
 * position and no other. The masking sets are therefore the hitting sets of the occurrences, and the answer is a
 * hitting set of least size and, among those, of least total position weight.
 *
 * <p>The occurrences are the source-to-sink paths of the Nettrees, sorted by their last position. The search always
 * takes the first occurrence that is not hit yet, o, and branches on its positions: one of them is in every hitting
 * set. Three facts keep it short.
 * <ol>
 *   <li><b>State.</b> Every mask chosen so far lies at or before the last position h of o, and every occurrence not
 *       hit yet starts after h - W, where W is the largest span of an occurrence. So the occurrences still to hit
 *       depend only on o and on the masks among the W positions ending at h. Two branches that agree there have
 *       the same completions; a table keyed by (o, those masks) stores a lower bound on the cost of completing the
 *       state, and a branch that cannot beat the best solution through its state is cut. With a gap [g-, g+] and
 *       patterns of at most m items W is at most (m - 1)(g+ + 1) + 1, so there are at most n 2^(W-1) states.</li>
 *   <li><b>Packing bound.</b> Occurrences that are not hit and share no position need one mask each. They are
 *       collected greedily in the order of the last position, starting with o, among those ending within W positions
 *       of h. Behind each one collected, a table computed once gives a number of pairwise disjoint occurrences that
 *       start later; the largest total over the prefixes of the collection is the bound, and the collection stops
 *       as soon as the bound cuts the state.</li>
 *   <li><b>Start.</b> The search starts from the hitting set of the rule "most occurrences not hit yet, then the
 *       lowest weight", made minimal under inclusion.</li>
 * </ol>
 *
 * <p>The search runs twice: first for the least number of masks alone, then, with that number proven, for the least
 * weight among the sets of that size. Each run stops after a fixed number of nodes, so the result is the same on
 * every machine. A run that stops leaves the best set found, and the result says which of the two minima is
 * proven. The weights are rounded to multiples of 2^-20 and summed as integers, so equal sums compare equal.
 *
 * <p>With r &gt; 1 an occurrence may remain and the masking sets are not hitting sets; the caller uses this class
 * for r = 1 only.
 */
public final class OccurrenceHittingSet {

    /** Nodes of one search run in one sequence. */
    public static final long NODE_LIMIT = 200_000;

    /** Occurrences of one sequence above which the class does not search. */
    public static final int OCCURRENCE_LIMIT = 2_000_000;

    private static final double WEIGHT_UNIT = 1 << 20;

    /**
     * @param positions the positions to mask, in increasing order; null when the occurrences were not enumerated
     * @param enumerated false when the sequence has more than the limit of occurrences
     * @param minimumProven true when no hitting set has fewer positions
     * @param weightProven true when, in addition, no hitting set of that size has a lower weight
     * @param occurrences the number of occurrences of the sequence
     * @param nodes the nodes of both runs
     */
    public record Solution(int[] positions, boolean enumerated, boolean minimumProven, boolean weightProven,
                           int occurrences, long nodes) {
    }

    private final int n;
    private final int[][] sets;
    private final int[] last;
    private final int span;
    private final long[] weight;
    private final int[] tail;
    private final boolean[] in;
    private final int[] used;
    private int stamp;
    private final int[] stack;

    private boolean countOnly;
    private long limit;
    private long nodes;
    private boolean stopped;
    private int bestCount;
    private long bestWeight;
    private int[] best;
    private final HashMap<Key, int[]> countBound = new HashMap<>();
    private final HashMap<Key, long[]> pairBound = new HashMap<>();

    private OccurrenceHittingSet(int n, int[][] sets, long[] weight) {
        this.n = n;
        this.sets = sets;
        this.weight = weight;
        this.last = new int[sets.length];
        int widest = 1;
        for (int k = 0; k < sets.length; k++) {
            last[k] = sets[k][sets[k].length - 1];
            widest = Math.max(widest, last[k] - sets[k][0] + 1);
        }
        this.span = widest;
        this.in = new boolean[n];
        this.used = new int[n];
        this.stack = new int[n + 1];
        this.tail = chainAfter();
    }

    public static Solution solve(EventSequence sequence, List<Pattern> patterns, GapConstraint gap, double[] weights) {
        return solve(sequence, patterns, gap, weights, NODE_LIMIT, OCCURRENCE_LIMIT);
    }

    public static Solution solve(EventSequence sequence, List<Pattern> patterns, GapConstraint gap, double[] weights,
                                 long nodeLimit, int occurrenceLimit) {
        int[][] sets = occurrences(sequence, patterns, gap, occurrenceLimit);
        if (sets == null) {
            return new Solution(null, false, false, false, -1, 0);
        }
        if (sets.length == 0) {
            return new Solution(new int[0], true, true, true, 0, 0);
        }
        long[] weight = new long[sequence.length()];
        for (int i = 0; i < weight.length; i++) {
            double w = weights == null ? 0 : weights[i];
            if (!(w >= 0) || Double.isInfinite(w)) {
                throw new IllegalArgumentException("position weight " + w + " at " + i);
            }
            weight[i] = Math.round(w * WEIGHT_UNIT);
        }
        OccurrenceHittingSet search = new OccurrenceHittingSet(sequence.length(), sets, weight);
        search.start();
        search.limit = nodeLimit;
        search.countOnly = true;
        search.run();
        boolean minimumProven = !search.stopped;
        boolean weightProven = false;
        long nodes = search.nodes;
        if (minimumProven) {
            search.countOnly = false;
            search.run();
            weightProven = !search.stopped;
            nodes += search.nodes;
        }
        int[] positions = search.best.clone();
        Arrays.sort(positions);
        return new Solution(positions, true, minimumProven, weightProven, sets.length, nodes);
    }

    // ------------------------------------------------------------------ occurrences

    /** The occurrences as increasing position arrays, sorted by last position; null above the limit. */
    static int[][] occurrences(EventSequence sequence, List<Pattern> patterns, GapConstraint gap, int limit) {
        List<int[]> out = new ArrayList<>();
        for (Pattern p : patterns) {
            Nettree tree = Nettree.build(p, sequence, gap);
            int[] path = new int[p.length()];
            for (int v = 0; v < tree.nodeCount(); v++) {
                if (tree.level(v) == 0 && !extend(tree, v, path, out, limit)) {
                    return null;
                }
            }
        }
        int[][] sets = out.toArray(new int[0][]);
        Arrays.sort(sets, OccurrenceHittingSet::order);
        int kept = 0;
        for (int k = 0; k < sets.length; k++) {
            if (kept == 0 || order(sets[kept - 1], sets[k]) != 0) {
                sets[kept++] = sets[k];
            }
        }
        return kept == sets.length ? sets : Arrays.copyOf(sets, kept);
    }

    private static boolean extend(Nettree tree, int v, int[] path, List<int[]> out, int limit) {
        int level = tree.level(v);
        path[level] = tree.position(v);
        if (level == path.length - 1) {
            if (out.size() >= limit) {
                return false;
            }
            if ((out.size() & 4095) == 0) {
                Deadline.check();
            }
            out.add(path.clone());
            return true;
        }
        for (int u : tree.out(v)) {
            if (!extend(tree, u, path, out, limit)) {
                return false;
            }
        }
        return true;
    }

    /** By last position, then the later first position, then the positions and the length. */
    private static int order(int[] a, int[] b) {
        int byLast = Integer.compare(a[a.length - 1], b[b.length - 1]);
        if (byLast != 0) {
            return byLast;
        }
        int byFirst = Integer.compare(b[0], a[0]);
        if (byFirst != 0) {
            return byFirst;
        }
        for (int i = 0; i < Math.min(a.length, b.length); i++) {
            if (a[i] != b[i]) {
                return Integer.compare(a[i], b[i]);
            }
        }
        return Integer.compare(a.length, b.length);
    }

    // ------------------------------------------------------------------ bounds

    /**
     * tail[x + 1]: a number of pairwise disjoint occurrences that start after position x. The first family is the
     * largest set of occurrences that follow one another without overlap (each starts after the previous one ends);
     * taking the one that ends first is optimal for intervals.
     */
    private int[] chainAfter() {
        int[] earliestEnd = new int[n + 1];
        Arrays.fill(earliestEnd, Integer.MAX_VALUE);
        for (int k = 0; k < sets.length; k++) {
            int first = sets[k][0];
            earliestEnd[first] = Math.min(earliestEnd[first], last[k]);
        }
        int[] chain = new int[n + 1];
        int best = Integer.MAX_VALUE;
        for (int x = n - 1; x >= -1; x--) {
            // best: the earliest end among the occurrences starting after x
            chain[x + 1] = best == Integer.MAX_VALUE ? 0 : 1 + chain[best + 1];
            if (x >= 0) {
                best = Math.min(best, earliestEnd[x]);
            }
        }
        // A second family for the same purpose: occurrences that share no position, collected greedily from the right
        // (latest first position first). Those of the family that start after x are still pairwise disjoint, so their
        // number is a valid count too; with wide gaps occurrences interleave and this family is the larger one.
        Integer[] byFirst = new Integer[sets.length];
        for (int k = 0; k < sets.length; k++) {
            byFirst[k] = k;
        }
        Arrays.sort(byFirst, (a, b) -> sets[a][0] != sets[b][0] ? Integer.compare(sets[b][0], sets[a][0])
                : last[a] != last[b] ? Integer.compare(last[a], last[b]) : Integer.compare(a, b));
        boolean[] taken = new boolean[n];
        int[] startingAt = new int[n];
        for (int k : byFirst) {
            boolean free = true;
            for (int e : sets[k]) {
                if (taken[e]) {
                    free = false;
                    break;
                }
            }
            if (free) {
                for (int e : sets[k]) {
                    taken[e] = true;
                }
                startingAt[sets[k][0]]++;
            }
        }
        int disjoint = 0;
        for (int x = n - 1; x >= -1; x--) {
            chain[x + 1] = Math.max(chain[x + 1], disjoint);
            if (x >= 0) {
                disjoint += startingAt[x];
            }
        }
        return chain;
    }

    /**
     * A number of masks every completion needs, given that occurrence k is the first one not hit. Every prefix of the
     * collection gives a valid number (what is collected so far plus the table behind its last occurrence); the
     * largest is returned, and the scan stops as soon as {@code enough} is reached.
     */
    private int packing(int k, int enough) {
        stamp++;
        for (int e : sets[k]) {
            used[e] = stamp;
        }
        int horizon = last[k] + span - 1;
        int picked = 1;
        int bound = 1 + tail[last[k] + 1];
        for (int j = k + 1; j < sets.length && bound < enough; j++) {
            if (last[j] > horizon) {
                break;
            }
            boolean free = true;
            for (int e : sets[j]) {
                if (in[e] || used[e] == stamp) {
                    free = false;
                    break;
                }
            }
            if (free) {
                for (int e : sets[j]) {
                    used[e] = stamp;
                }
                picked++;
                bound = Math.max(bound, picked + tail[last[j] + 1]);
            }
        }
        return bound;
    }

    // ------------------------------------------------------------------ start

    /** The rule "most occurrences not hit yet, then the lowest weight, then the lowest position", made minimal. */
    private void start() {
        int[] degree = new int[n];
        for (int[] set : sets) {
            for (int e : set) {
                degree[e]++;
            }
        }
        int[][] containing = new int[n][];
        for (int e = 0; e < n; e++) {
            containing[e] = new int[degree[e]];
        }
        int[] fill = new int[n];
        for (int k = 0; k < sets.length; k++) {
            for (int e : sets[k]) {
                containing[e][fill[e]++] = k;
            }
        }
        int[] hits = new int[sets.length];
        int open = sets.length;
        List<Integer> chosen = new ArrayList<>();
        while (open > 0) {
            Deadline.check();
            int target = -1;
            for (int e = 0; e < n; e++) {
                if (degree[e] > 0 && (target < 0 || degree[e] > degree[target]
                        || (degree[e] == degree[target] && weight[e] < weight[target]))) {
                    target = e;
                }
            }
            chosen.add(target);
            for (int k : containing[target]) {
                if (hits[k]++ == 0) {
                    open--;
                    for (int e : sets[k]) {
                        degree[e]--;
                    }
                }
            }
        }
        List<Integer> kept = new ArrayList<>();
        for (int i = chosen.size() - 1; i >= 0; i--) {
            int e = chosen.get(i);
            boolean needed = false;
            for (int k : containing[e]) {
                if (hits[k] == 1) {
                    needed = true;
                    break;
                }
            }
            if (needed) {
                kept.add(e);
            } else {
                for (int k : containing[e]) {
                    hits[k]--;
                }
            }
        }
        best = new int[kept.size()];
        bestCount = kept.size();
        bestWeight = 0;
        for (int i = 0; i < best.length; i++) {
            best[i] = kept.get(i);
            bestWeight += weight[best[i]];
        }
    }

    // ------------------------------------------------------------------ search

    private void run() {
        nodes = 0;
        stopped = false;
        Arrays.fill(in, false);
        search(0, 0, 0L, 0);
    }

    /** True when a solution of this cost would not replace the best one. */
    private boolean noBetter(long count, long w) {
        return countOnly ? count >= bestCount : count > bestCount || (count == bestCount && w >= bestWeight);
    }

    private void search(int from, int count, long w, int depth) {
        int k = firstNotHit(from);
        if (k < 0) {
            if (!noBetter(count, w)) {
                bestCount = count;
                bestWeight = w;
                best = Arrays.copyOf(stack, depth);
            }
            return;
        }
        if (++nodes > limit) {
            stopped = true;
            return;
        }
        if ((nodes & 1023) == 0) {
            Deadline.check();
        }
        Key key = key(k, depth);
        int[] fewest = countBound.get(key);
        if (fewest != null && noBetter(count + fewest[0], w)) {
            return;
        }
        if (!countOnly) {
            long[] pair = pairBound.get(key);
            if (pair != null && noBetter(count + pair[0], w + pair[1])) {
                return;
            }
        }
        // The bound that would cut this state: one mask fewer is enough when the weight alone already loses.
        int enough = bestCount - count + (countOnly || w >= bestWeight ? 0 : 1);
        if (noBetter(count + packing(k, enough), w)) {
            return;
        }
        int[] set = sets[k];
        for (int i = set.length - 1; i >= 0; i--) {
            int e = set[i];
            in[e] = true;
            stack[depth] = e;
            search(k + 1, count + 1, w + weight[e], depth + 1);
            in[e] = false;
            if (stopped) {
                return;
            }
        }
        // Every completion of this state was either tried or cut because it could not beat the best solution of
        // that moment, which was no better than the best one now: none costs less than (best - cost so far).
        if (countOnly) {
            int bound = bestCount - count;
            if (fewest == null || bound > fewest[0]) {
                countBound.put(key, new int[] {bound});
            }
        } else {
            long[] bound = {bestCount - count, bestWeight - w};
            long[] pair = pairBound.get(key);
            if (pair == null || bound[0] > pair[0] || (bound[0] == pair[0] && bound[1] > pair[1])) {
                pairBound.put(key, bound);
            }
        }
    }

    /** The first occurrence from index {@code from} on with no masked position, or -1. */
    private int firstNotHit(int from) {
        outer:
        for (int k = from; k < sets.length; k++) {
            for (int e : sets[k]) {
                if (in[e]) {
                    continue outer;
                }
            }
            return k;
        }
        return -1;
    }

    /** The state: occurrence k and the masks among the {@code span} positions ending at its last position. */
    private Key key(int k, int depth) {
        int high = last[k];
        long[] bits = new long[(span + 63) >>> 6];
        for (int i = 0; i < depth; i++) {
            int back = high - stack[i];
            if (back < span) {
                bits[back >>> 6] |= 1L << (back & 63);
            }
        }
        return new Key(k, bits);
    }

    private static final class Key {
        private final int occurrence;
        private final long[] bits;
        private final int hash;

        Key(int occurrence, long[] bits) {
            this.occurrence = occurrence;
            this.bits = bits;
            this.hash = 31 * occurrence + Arrays.hashCode(bits);
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof Key key && key.occurrence == occurrence && Arrays.equals(key.bits, bits);
        }

        @Override
        public int hashCode() {
            return hash;
        }
    }
}
