// SPDX-License-Identifier: MIT
package hidenosp.baseline;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Nettree;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.hide.HideProblem;
import hidenosp.hide.Sanitization;
import hidenosp.util.Deadline;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

/**
 * The three sanitization algorithms of Zhao, Chen and Zhang, "Hiding Patterns With Gaps in Sequential Data",
 * Concurrency and Computation: Practice and Experience 37 (2025) e70187: FPH (their Algorithm 3), DBPH (Algorithm 4)
 * and SSPH (Algorithm 5). They hide every occurrence of every sensitive pattern, which is HIDE-SEQ with r = 1.
 *
 * <p>A sensitive pattern of this paper is the VLG pattern whose subpatterns are its single items, with the gap
 * g{g-, g+} between consecutive items ({@link Vlg#of}); the general VLG patterns of their examples, with subpatterns of
 * several symbols, are expressed with the gap g{0, 0} inside a subpattern ({@link Vlg#of(int[][], int[][])}). An
 * occurrence's matching set is the set of positions of its items (their Definition 2); a gap may hold any symbol,
 * the mask included, as in their definition of a gap as an arbitrary string.
 *
 * <ul>
 *   <li>FPH scans left to right and, at each position t where an occurrence of a sensitive pattern ends in the current
 *       string, replaces the symbol at t (the last symbol of the last subpattern) by the mask.</li>
 *   <li>DBPH builds every matching set, then repeatedly masks the position contained in the most matching sets not yet
 *       covered (their arg max of count[e]) until every set is covered. Ties, which the paper leaves to its heap, go to
 *       the earliest position.</li>
 *   <li>SSPH builds the same sets and repeatedly masks, among the positions that still cover an uncovered set, the one
 *       with the least deviation metric dm(e) = sum over X in F_e of 1 / (Freq(X) - tau), F_e being the length-L
 *       substrings containing e whose frequency exceeds tau (strictly: a substring at tau contributes nothing). Their
 *       experiments sanitize one string, MSNBC included as one concatenated string; here the database is that string
 *       with a separator between sequences (no substring and no occurrence crosses it), Freq counts the occurrences of a
 *       substring over all sequences, overlapping ones included, tau is the frequency threshold sigma of the problem and
 *       L is the longest pattern length of the problem. After each mask the frequencies and dm are updated (their steps
 *       8-10). Ties go to the earliest sequence, then the earliest position.</li>
 * </ul>
 *
 * <p>{@code ssph-watched} is not an algorithm of the paper: it runs SSPH with F_e made of the patterns that Lost counts in
 * this paper (the watched non-sensitive patterns of F_sigma, with sup_NO in place of Freq, and "X contains e" read as "the
 * Nettree of the pattern has a node at e on a full path"). It separates the effect of SSPH's selection rule from that
 * of its utility model, which counts contiguous substrings.
 *
 * <p>The time limit of a run ({@link Deadline}) is checked once per sequence while FPH scans, the matching sets are
 * built and DBPH masks, at each step of the greedy loops of DBPH and SSPH, and while SSPH builds and updates its
 * deviation metric. A check only throws once the limit is over, so a run that finishes masks the same positions.
 */
public final class Zhao2025 implements HidingMethod {

    /** A run that would build more matching sets than this refuses the instance instead of running out of memory. */
    public static final long MAX_MATCHING_SETS = 20_000_000L;

    public enum Variant {
        FPH("fph"), DBPH("dbph"), SSPH("ssph"), SSPH_WATCHED("ssph-watched");

        private final String key;

        Variant(String key) {
            this.key = key;
        }

        public String key() {
            return key;
        }
    }

    /**
     * A VLG pattern with single-symbol elements: {@code items[k]}, and between items k and k+1 a gap of
     * {@code gapMin[k]} to {@code gapMax[k]} symbols.
     */
    public record Vlg(int[] items, int[] gapMin, int[] gapMax) {

        public static Vlg of(Pattern p, GapConstraint gap) {
            int m = p.length();
            int[] lo = new int[Math.max(0, m - 1)];
            int[] hi = new int[Math.max(0, m - 1)];
            Arrays.fill(lo, gap.gmin());
            Arrays.fill(hi, gap.isUnbounded() ? Integer.MAX_VALUE / 4 : gap.gmax());
            return new Vlg(p.items(), lo, hi);
        }

        /** P_1 . g{a_1, b_1} . P_2 ... P_m from its subpatterns and gaps ({@code gaps[k] = {a_k, b_k}}). */
        public static Vlg of(int[][] parts, int[][] gaps) {
            List<Integer> items = new ArrayList<>();
            List<Integer> lo = new ArrayList<>();
            List<Integer> hi = new ArrayList<>();
            for (int k = 0; k < parts.length; k++) {
                for (int i = 0; i < parts[k].length; i++) {
                    if (!items.isEmpty()) {
                        boolean between = i == 0;
                        lo.add(between ? gaps[k - 1][0] : 0);
                        hi.add(between ? gaps[k - 1][1] : 0);
                    }
                    items.add(parts[k][i]);
                }
            }
            return new Vlg(items.stream().mapToInt(Integer::intValue).toArray(),
                    lo.stream().mapToInt(Integer::intValue).toArray(), hi.stream().mapToInt(Integer::intValue).toArray());
        }

        int length() {
            return items.length;
        }
    }

    private final Variant variant;
    private Map<Pattern, Long> watched;

    public Zhao2025(Variant variant) {
        this.variant = variant;
    }

    /** The watched patterns with sup_NO, needed by {@code ssph-watched} only. */
    public Zhao2025 withWatched(Map<Pattern, Long> watched) {
        this.watched = watched;
        return this;
    }

    @Override
    public String name() {
        return variant.key();
    }

    // ------------------------------------------------------------ one string

    /** Positions masked by FPH in {@code w}, in the order it masks them. */
    public static List<Integer> fph(int[] w, List<Vlg> patterns) {
        int n = w.length;
        boolean[] masked = new boolean[n];
        // prefix[p][k][t + 1] = number of positions i <= t at which items 0..k of pattern p end an unmasked partial occurrence
        int[][][] prefix = new int[patterns.size()][][];
        for (int p = 0; p < patterns.size(); p++) {
            prefix[p] = new int[patterns.get(p).length()][n + 1];
        }
        List<Integer> out = new ArrayList<>();
        boolean[][] reach = new boolean[patterns.size()][];
        for (int t = 0; t < n; t++) {
            boolean complete = false;
            for (int p = 0; p < patterns.size(); p++) {
                Vlg v = patterns.get(p);
                reach[p] = new boolean[v.length()];
                for (int k = 0; k < v.length(); k++) {
                    if (w[t] != v.items()[k]) {
                        continue;
                    }
                    if (k == 0) {
                        reach[p][k] = true;
                    } else {
                        long lo = (long) t - v.gapMax()[k - 1] - 1;
                        long hi = (long) t - v.gapMin()[k - 1] - 1;
                        if (hi >= 0) {
                            int a = (int) Math.max(0, lo);
                            int b = (int) hi;
                            reach[p][k] = prefix[p][k - 1][b + 1] - prefix[p][k - 1][a] > 0;
                        }
                    }
                }
                complete |= reach[p][v.length() - 1];
            }
            if (complete) {
                masked[t] = true;
                out.add(t);
            }
            for (int p = 0; p < patterns.size(); p++) {
                for (int k = 0; k < patterns.get(p).length(); k++) {
                    prefix[p][k][t + 1] = prefix[p][k][t] + (!masked[t] && reach[p][k] ? 1 : 0);
                }
            }
        }
        return out;
    }

    /** Every distinct matching set of the patterns in {@code w}, as sorted position arrays (their M_S^W). */
    public static List<int[]> matchingSets(int[] w, List<Vlg> patterns, long[] budget) {
        Set<List<Integer>> seen = new LinkedHashSet<>();
        for (Vlg v : patterns) {
            int[] pos = new int[v.length()];
            for (int i = 0; i < w.length; i++) {
                if (w[i] == v.items()[0]) {
                    Deadline.check();
                    pos[0] = i;
                    extend(w, v, 1, pos, seen, budget);
                }
            }
        }
        List<int[]> out = new ArrayList<>(seen.size());
        for (List<Integer> s : seen) {
            out.add(s.stream().mapToInt(Integer::intValue).toArray());
        }
        return out;
    }

    private static void extend(int[] w, Vlg v, int k, int[] pos, Set<List<Integer>> seen, long[] budget) {
        if (k == v.length()) {
            if (--budget[0] < 0) {
                throw new IllegalStateException("more than " + MAX_MATCHING_SETS + " matching sets; the instance is refused");
            }
            List<Integer> set = new ArrayList<>(k);
            for (int p : pos) {
                set.add(p);
            }
            seen.add(set);
            return;
        }
        long from = (long) pos[k - 1] + v.gapMin()[k - 1] + 1;
        long to = Math.min((long) w.length - 1, (long) pos[k - 1] + v.gapMax()[k - 1] + 1);
        for (long i = from; i <= to; i++) {
            if (w[(int) i] == v.items()[k]) {
                pos[k] = (int) i;
                extend(w, v, k + 1, pos, seen, budget);
            }
        }
    }

    /** Positions masked by DBPH for the matching sets of one string, in the order it masks them. */
    public static List<Integer> dbph(int n, List<int[]> sets) {
        int[] count = new int[n];
        List<List<Integer>> containing = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            containing.add(new ArrayList<>());
        }
        for (int s = 0; s < sets.size(); s++) {
            for (int e : sets.get(s)) {
                count[e]++;
                containing.get(e).add(s);
            }
        }
        boolean[] covered = new boolean[sets.size()];
        int uncovered = sets.size();
        List<Integer> out = new ArrayList<>();
        while (uncovered > 0) {
            Deadline.check();
            int best = -1;
            for (int e = 0; e < n; e++) {
                if (count[e] > 0 && (best < 0 || count[e] > count[best])) {
                    best = e;
                }
            }
            out.add(best);
            for (int s : containing.get(best)) {
                if (!covered[s]) {
                    covered[s] = true;
                    uncovered--;
                    for (int v : sets.get(s)) {
                        count[v]--;
                    }
                }
            }
        }
        return out;
    }

    // ------------------------------------------------------------ SSPH

    /** The utility model behind dm: what counts as a frequent pattern containing a position, and its frequency. */
    interface Utility {
        /** dm of a position of the candidate set, from the current frequencies. */
        double dm(long index);

        /** Masks the position; returns the candidate positions whose dm may have changed. */
        Set<Long> mask(int sequence, int position);
    }

    static long key(int sequence, int position) {
        return ((long) sequence << 32) | (position & 0xffffffffL);
    }

    static int sequenceOf(long key) {
        return (int) (key >>> 32);
    }

    static int positionOf(long key) {
        return (int) key;
    }

    /** Contiguous substrings of length L, Freq over every sequence (overlapping occurrences counted): the paper's model. */
    static final class Substrings implements Utility {
        private final int[][] events;
        private final int length;
        private final long tau;
        private final Map<List<Integer>, Integer> freq = new HashMap<>();
        private final Map<Long, TreeMap<List<Integer>, Integer>> cover = new HashMap<>();
        private final Map<List<Integer>, Set<Long>> holders = new HashMap<>();
        private final Set<Long> destroyed = new HashSet<>();
        private final Set<Long> candidates;

        Substrings(int[][] events, int length, long tau, Set<Long> candidates) {
            this.events = events;
            this.length = length;
            this.tau = tau;
            this.candidates = candidates;
            for (int[] w : events) {
                Deadline.check();
                for (int j = 0; j + length <= w.length; j++) {
                    freq.merge(window(w, j), 1, Integer::sum);
                }
            }
            for (long c : candidates) {
                Deadline.check();
                int s = sequenceOf(c);
                int e = positionOf(c);
                int[] w = events[s];
                for (int j = Math.max(0, e - length + 1); j <= Math.min(e, w.length - length); j++) {
                    List<Integer> x = window(w, j);
                    cover.computeIfAbsent(c, k -> new TreeMap<>(Zhao2025::compareLists)).merge(x, 1, Integer::sum);
                    holders.computeIfAbsent(x, k -> new HashSet<>()).add(c);
                }
            }
        }

        private List<Integer> window(int[] w, int j) {
            List<Integer> x = new ArrayList<>(length);
            for (int i = j; i < j + length; i++) {
                x.add(w[i]);
            }
            return x;
        }

        @Override
        public double dm(long index) {
            double sum = 0;
            TreeMap<List<Integer>, Integer> held = cover.get(index);
            if (held == null) {
                return 0;
            }
            for (List<Integer> x : held.keySet()) {
                int f = freq.get(x);
                if (f > tau) {
                    sum += 1.0 / (f - tau);
                }
            }
            return sum;
        }

        @Override
        public Set<Long> mask(int s, int e) {
            Set<Long> changed = new HashSet<>();
            int[] w = events[s];
            for (int j = Math.max(0, e - length + 1); j <= Math.min(e, w.length - length); j++) {
                if (!destroyed.add(key(s, j))) {
                    continue;
                }
                List<Integer> x = window(w, j);
                freq.merge(x, -1, Integer::sum);
                for (int i = j; i < j + length; i++) {
                    long c = key(s, i);
                    if (!candidates.contains(c)) {
                        continue;
                    }
                    TreeMap<List<Integer>, Integer> held = cover.get(c);
                    if (held.merge(x, -1, Integer::sum) == 0) {
                        held.remove(x);
                        holders.get(x).remove(c);
                    }
                    changed.add(c);
                }
                changed.addAll(holders.getOrDefault(x, Set.of()));
            }
            return changed;
        }
    }

    /** The watched patterns of F_sigma with sup_NO: the model of this paper's Lost ({@code ssph-watched}). */
    static final class Watched implements Utility {
        private final int[][] events;
        private final GapConstraint gap;
        private final long sigma;
        private final List<Pattern> patterns;
        private final long[] support;
        private final Map<Long, TreeSet<Integer>> cover = new HashMap<>();
        private final List<Set<Long>> holders = new ArrayList<>();
        private final Map<Integer, Set<Long>> candidatesBySequence = new HashMap<>();

        Watched(int[][] events, GapConstraint gap, long sigma, Map<Pattern, Long> watched, Set<Long> candidates) {
            this.events = events;
            this.gap = gap;
            this.sigma = sigma;
            this.patterns = new ArrayList<>(new TreeMap<>(watched).keySet());
            this.support = new long[patterns.size()];
            for (int q = 0; q < patterns.size(); q++) {
                support[q] = watched.get(patterns.get(q));
                holders.add(new HashSet<>());
            }
            for (long c : candidates) {
                candidatesBySequence.computeIfAbsent(sequenceOf(c), k -> new HashSet<>()).add(c);
                cover.put(c, new TreeSet<>());
            }
            for (Map.Entry<Integer, Set<Long>> e : candidatesBySequence.entrySet()) {
                Set<Integer> items = new HashSet<>();
                for (long c : e.getValue()) {
                    items.add(events[e.getKey()][positionOf(c)]);
                }
                for (int q = 0; q < patterns.size(); q++) {
                    if (shares(patterns.get(q), items)) {
                        refresh(q, e.getKey());
                    }
                }
            }
        }

        private static boolean shares(Pattern p, Set<Integer> items) {
            for (int item : p.items()) {
                if (items.contains(item)) {
                    return true;
                }
            }
            return false;
        }

        /** Recomputes, in one sequence, which candidate positions carry a full-path node of pattern q. */
        private void refresh(int q, int s) {
            Set<Long> here = candidatesBySequence.get(s);
            for (long c : here) {
                if (cover.get(c).remove(q)) {
                    holders.get(q).remove(c);
                }
            }
            Nettree tree = Nettree.build(patterns.get(q), new EventSequence(s, events[s]), gap);
            int n = tree.nodeCount();
            boolean[] forward = new boolean[n];
            boolean[] backward = new boolean[n];
            for (int v = 0; v < n; v++) {
                forward[v] = tree.isSource(v);
                for (int u : tree.in(v)) {
                    forward[v] |= forward[u];
                }
            }
            for (int v = n - 1; v >= 0; v--) {
                backward[v] = tree.isSink(v);
                for (int u : tree.out(v)) {
                    backward[v] |= backward[u];
                }
            }
            for (int v = 0; v < n; v++) {
                long c = key(s, tree.position(v));
                if (forward[v] && backward[v] && here.contains(c)) {
                    cover.get(c).add(q);
                    holders.get(q).add(c);
                }
            }
        }

        @Override
        public double dm(long index) {
            double sum = 0;
            for (int q : cover.get(index)) {
                if (support[q] > sigma) {
                    sum += 1.0 / (support[q] - sigma);
                }
            }
            return sum;
        }

        @Override
        public Set<Long> mask(int s, int e) {
            Set<Long> changed = new HashSet<>();
            List<Integer> touched = new ArrayList<>(cover.get(key(s, e)));
            EventSequence before = new EventSequence(s, events[s].clone());
            events[s][e] = EventSequence.MASK;
            EventSequence after = new EventSequence(s, events[s]);
            for (int q : touched) {
                support[q] -= SupportNO.of(patterns.get(q), before, gap) - SupportNO.of(patterns.get(q), after, gap);
                changed.addAll(holders.get(q));
                refresh(q, s);
                changed.addAll(holders.get(q));
            }
            changed.add(key(s, e));
            return changed;
        }
    }

    private static int compareLists(List<Integer> a, List<Integer> b) {
        for (int i = 0; i < Math.min(a.size(), b.size()); i++) {
            int c = Integer.compare(a.get(i), b.get(i));
            if (c != 0) {
                return c;
            }
        }
        return Integer.compare(a.size(), b.size());
    }

    /** SSPH over the database: the masked positions as keys, in the order it masks them. */
    static List<Long> ssph(int[][] events, List<List<int[]>> setsBySequence, java.util.function.Function<Set<Long>, Utility> make) {
        List<long[]> sets = new ArrayList<>();
        Map<Long, List<Integer>> containing = new HashMap<>();
        Map<Long, Integer> count = new HashMap<>();
        for (int s = 0; s < setsBySequence.size(); s++) {
            for (int[] set : setsBySequence.get(s)) {
                long[] keys = new long[set.length];
                for (int i = 0; i < set.length; i++) {
                    keys[i] = key(s, set[i]);
                    containing.computeIfAbsent(keys[i], k -> new ArrayList<>()).add(sets.size());
                    count.merge(keys[i], 1, Integer::sum);
                }
                sets.add(keys);
            }
        }
        Set<Long> candidates = new HashSet<>(count.keySet());
        Utility utility = make.apply(candidates);
        Map<Long, Double> dm = new HashMap<>();
        Comparator<Long> order = Comparator.<Long>comparingDouble(dm::get).thenComparingLong(k -> k);
        TreeSet<Long> heap = new TreeSet<>(order);
        for (long c : candidates) {
            Deadline.check();
            dm.put(c, utility.dm(c));
            heap.add(c);
        }
        boolean[] covered = new boolean[sets.size()];
        int uncovered = sets.size();
        List<Long> out = new ArrayList<>();
        while (uncovered > 0) {
            Deadline.check();
            long e = heap.pollFirst();
            out.add(e);
            for (long c : utility.mask(sequenceOf(e), positionOf(e))) {
                if (c != e && heap.remove(c)) {
                    Deadline.check();
                    dm.put(c, utility.dm(c));
                    heap.add(c);
                }
            }
            for (int s : containing.get(e)) {
                if (covered[s]) {
                    continue;
                }
                covered[s] = true;
                uncovered--;
                for (long v : sets.get(s)) {
                    if (count.merge(v, -1, Integer::sum) == 0) {
                        heap.remove(v);
                    }
                }
            }
        }
        return out;
    }

    // ------------------------------------------------------------ the database

    @Override
    public Sanitization run(HideProblem problem) {
        if (problem.mode() != HideProblem.Mode.HIDE_SEQ || problem.threshold() != 1) {
            throw new IllegalArgumentException(name() + " hides every occurrence: it is defined for HIDE-SEQ with r = 1");
        }
        SequenceDatabase database = problem.database();
        List<Vlg> patterns = new ArrayList<>();
        for (Pattern p : problem.sensitive()) {
            patterns.add(Vlg.of(p, problem.gap()));
        }
        Sanitization result = new Sanitization(database).method(name());
        int[][] events = new int[database.size()][];
        for (int s = 0; s < database.size(); s++) {
            events[s] = database.get(s).events().clone();
        }
        if (variant == Variant.FPH) {
            for (int s = 0; s < events.length; s++) {
                Deadline.check();
                for (int e : fph(events[s], patterns)) {
                    result.mask(s, e);
                }
            }
            return result;
        }
        long[] budget = {MAX_MATCHING_SETS};
        List<List<int[]>> sets = new ArrayList<>();
        for (int[] w : events) {
            Deadline.check();
            sets.add(matchingSets(w, patterns, budget));
        }
        if (variant == Variant.DBPH) {
            for (int s = 0; s < events.length; s++) {
                Deadline.check();
                for (int e : dbph(events[s].length, sets.get(s))) {
                    result.mask(s, e);
                }
            }
            return result;
        }
        long sigma = problem.frequentThreshold();
        List<Long> chosen;
        if (variant == Variant.SSPH) {
            int length = problem.maxPatternLength();
            chosen = ssph(events, sets, c -> new Substrings(events, length, sigma, c));
        } else {
            if (watched == null) {
                throw new IllegalStateException("ssph-watched needs the watched patterns (withWatched)");
            }
            chosen = ssph(events, sets, c -> new Watched(events, problem.gap(), sigma, watched, c));
        }
        for (long k : chosen) {
            result.mask(sequenceOf(k), positionOf(k));
        }
        return result;
    }
}
