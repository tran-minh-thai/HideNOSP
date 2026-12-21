// SPDX-License-Identifier: MIT
package hidenosp.baseline;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.hide.HideProblem;
import hidenosp.hide.Sanitization;
import hidenosp.io.ZipfGenerator;
import hidenosp.metrics.Metrics;
import hidenosp.util.Deadline;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The examples of Zhao, Chen and Zhang (2025), worked by hand from the paper's definitions, and the hiding guarantee on
 * generated data.
 *
 * <p>Example 1 of the paper prints M_S^W = {{1,2,4},{1,2,5},{2,5,6}} for W = GAACCT and S = {GA.g{1,2}.C, A.g{2,3}.CT}.
 * Example 2 (W = TGCTACTAACTA, tau = 3, L = 3, S = {GC.g{1,2}.CT, C.g{2,4}.AC}) prints two sanitized strings,
 * Y1 = TGCTA#TAACTA and Y2 = T#CTACTA#CTA, without saying which algorithm produces them; it states that both hide S, that
 * CTA is the only frequent length-3 substring, that Y1 makes CTA lost and Y2 does not. The paper writes that Y1 lowers the
 * frequency of CTA "from 3 to 1"; counted on the printed Y1 it is 2 (CTA at 3 and 10 remain), which is still below tau.
 * The outputs of FPH, DBPH and SSPH on Example 2 are not printed; the expected values below are worked by hand.
 */
class Zhao2025Test {

    private static int[] text(String s) {
        int[] w = new int[s.length()];
        for (int i = 0; i < s.length(); i++) {
            w[i] = s.charAt(i) == '#' ? EventSequence.MASK : s.charAt(i);
        }
        return w;
    }

    private static int[] codes(String s) {
        return text(s);
    }

    private static List<List<Integer>> asLists(List<int[]> sets) {
        List<List<Integer>> out = new ArrayList<>();
        for (int[] s : sets) {
            List<Integer> l = new ArrayList<>();
            for (int p : s) {
                l.add(p + 1);   // 1-based, as printed in the paper
            }
            out.add(l);
        }
        return out;
    }

    private static final List<Zhao2025.Vlg> EXAMPLE2 = List.of(
            Zhao2025.Vlg.of(new int[][] {codes("GC"), codes("CT")}, new int[][] {{1, 2}}),
            Zhao2025.Vlg.of(new int[][] {codes("C"), codes("AC")}, new int[][] {{2, 4}}));

    private static int frequency(int[] w, String x) {
        int[] p = codes(x);
        int n = 0;
        for (int j = 0; j + p.length <= w.length; j++) {
            boolean same = true;
            for (int i = 0; i < p.length; i++) {
                same &= w[j + i] == p[i];
            }
            n += same ? 1 : 0;
        }
        return n;
    }

    @Test
    @DisplayName("Example 1: the matching sets printed in the paper")
    void example1() {
        List<Zhao2025.Vlg> s = List.of(
                Zhao2025.Vlg.of(new int[][] {codes("GA"), codes("C")}, new int[][] {{1, 2}}),
                Zhao2025.Vlg.of(new int[][] {codes("A"), codes("CT")}, new int[][] {{2, 3}}));
        List<int[]> sets = Zhao2025.matchingSets(text("GAACCT"), s, new long[] {1000});
        assertEquals(Set.of(List.of(1, 2, 4), List.of(1, 2, 5), List.of(2, 5, 6)), new HashSet<>(asLists(sets)));
        assertEquals(3, sets.size());
    }

    @Test
    @DisplayName("Example 2: matching sets, the two printed strings, and FPH, DBPH, SSPH worked by hand")
    void example2() {
        int[] w = text("TGCTACTAACTA");
        // By hand: GC at 2-3 then CT at 6-7 (gap of length 2); C at 6 then AC at 9-10 (gap of length 2).
        assertEquals(Set.of(List.of(2, 3, 6, 7), List.of(6, 9, 10)),
                new HashSet<>(asLists(Zhao2025.matchingSets(w, EXAMPLE2, new long[] {1000}))));
        // The printed strings hide S; CTA keeps frequency 3 in Y2 and drops below tau = 3 in Y1.
        int[] y1 = text("TGCTA#TAACTA");
        int[] y2 = text("T#CTACTA#CTA");
        assertEquals(0, Zhao2025.matchingSets(y1, EXAMPLE2, new long[] {1000}).size());
        assertEquals(0, Zhao2025.matchingSets(y2, EXAMPLE2, new long[] {1000}).size());
        assertEquals(3, frequency(w, "CTA"));
        assertEquals(2, frequency(y1, "CTA"));
        assertEquals(3, frequency(y2, "CTA"));
        // FPH masks where an occurrence ends: 7, then 10 (C at 6 is still intact, AC at 9-10 completes P2).
        assertEquals(List.of(6, 9), Zhao2025.fph(w, EXAMPLE2));
        // DBPH: position 6 lies in both matching sets, so one mask gives Y1.
        assertEquals(List.of(5), Zhao2025.dbph(w.length, Zhao2025.matchingSets(w, EXAMPLE2, new long[] {1000})));
        // A tie in count, which the paper leaves to its heap, goes to the earliest position.
        assertEquals(List.of(0, 2), Zhao2025.dbph(4, List.of(new int[] {0, 1}, new int[] {2, 3})));
    }

    @Test
    @DisplayName("FPH: a masked position no longer serves another pattern's occurrence")
    void fphMaskBlocksLaterOccurrences() {
        // S = {AB, BC}, W = ABC: AB ends at 2 and is masked there (A B -> A #); BC would need the B at 2, now masked.
        List<Zhao2025.Vlg> s = List.of(Zhao2025.Vlg.of(new int[][] {codes("AB")}, new int[0][]),
                Zhao2025.Vlg.of(new int[][] {codes("BC")}, new int[0][]));
        assertEquals(List.of(1), Zhao2025.fph(text("ABC"), s));
    }

    private static List<Long> ssphOnString(int[] w, int tau) {
        int[][] events = {w.clone()};
        List<List<int[]>> sets = List.of(Zhao2025.matchingSets(w, EXAMPLE2, new long[] {1000}));
        return Zhao2025.ssph(events, sets, c -> new Zhao2025.Substrings(events, 3, tau, c));
    }

    @Test
    @DisplayName("Example 2 under SSPH: tau = 3 gives no frequent substring above tau; tau = 2 yields Y2")
    void example2Ssph() {
        int[] w = text("TGCTACTAACTA");
        // tau = 3: CTA has frequency 3, not above tau, so dm = 0 everywhere and ties go to the earliest positions,
        // 2 (covers the first set) and then 6 (earliest of 6, 9, 10): T#CTA#TAACTA.
        List<Long> at3 = ssphOnString(w, 3);
        assertEquals(List.of(1, 5), at3.stream().map(k -> Zhao2025.positionOf(k)).toList());
        // tau = 2: dm = 1 at the positions inside an occurrence of CTA (3, 6, 7, 10 among the candidates), 0 at 2 and 9;
        // SSPH masks 2 and then 9, which is the printed Y2.
        List<Long> at2 = ssphOnString(w, 2);
        assertEquals(List.of(1, 8), at2.stream().map(k -> Zhao2025.positionOf(k)).toList());
    }

    @Test
    @DisplayName("every variant removes every occurrence of every sensitive pattern on generated data")
    void hidesEveryOccurrence() {
        SequenceDatabase db = ZipfGenerator.generate(150, 30, 6, 1.0, 5);
        GapConstraint gap = new GapConstraint(0, 2);
        List<Pattern> sensitive = List.of(new Pattern(new int[] {0, 1}), new Pattern(new int[] {2, 2, 0}));
        Metrics.Context context = Metrics.Context.of(db, gap, 3, 40);
        HideProblem problem = new HideProblem(db, sensitive, gap, HideProblem.Mode.HIDE_SEQ, 1, 0.5, 3, 40);
        Map<Pattern, Long> watched = new LinkedHashMap<>(context.frequent());
        watched.keySet().removeAll(problem.closureOf(context.frequent().keySet()));
        int checked = 0;
        for (Zhao2025.Variant v : Zhao2025.Variant.values()) {
            Sanitization result = new Zhao2025(v).withWatched(watched).run(problem);
            SequenceDatabase after = result.sanitized();
            for (Pattern p : sensitive) {
                assertTrue(SupportNO.of(p, db, gap) > 0);
                assertEquals(0, SupportNO.of(p, after, gap), v + " leaves " + p);
                checked++;
            }
            assertTrue(result.maskCount() > 0);
        }
        assertEquals(8, checked);
        assertThrows(IllegalArgumentException.class, () -> new Zhao2025(Zhao2025.Variant.FPH)
                .run(new HideProblem(db, sensitive, gap, HideProblem.Mode.HIDE_DB, 40, 0.5, 3, 40)));
    }

    @Test
    @DisplayName("every variant reaches a time-limit check, and a limit that is not reached changes no mask")
    void timeLimit() {
        SequenceDatabase db = ZipfGenerator.generate(150, 30, 6, 1.0, 5);
        GapConstraint gap = new GapConstraint(0, 2);
        List<Pattern> sensitive = List.of(new Pattern(new int[] {0, 1}), new Pattern(new int[] {2, 2, 0}));
        Metrics.Context context = Metrics.Context.of(db, gap, 3, 40);
        HideProblem problem = new HideProblem(db, sensitive, gap, HideProblem.Mode.HIDE_SEQ, 1, 0.5, 3, 40);
        Map<Pattern, Long> watched = new LinkedHashMap<>(context.frequent());
        watched.keySet().removeAll(problem.closureOf(context.frequent().keySet()));
        int checked = 0;
        for (Zhao2025.Variant v : Zhao2025.Variant.values()) {
            Map<Integer, Set<Integer>> free = new Zhao2025(v).withWatched(watched).run(problem).masked();
            Map<Integer, Set<Integer>> limited = Deadline.within(3600,
                    () -> new Zhao2025(v).withWatched(watched).run(problem)).masked();
            assertEquals(free, limited, v + ": a limit that is not reached must not change a mask");
            assertThrows(Deadline.Exceeded.class,
                    () -> Deadline.within(1e-12, () -> new Zhao2025(v).withWatched(watched).run(problem)),
                    v + " must reach a check");
            checked++;
        }
        assertEquals(Zhao2025.Variant.values().length, checked);
        assertEquals(4, checked, "fph, dbph, ssph and ssph-watched");

        // The checks inside SSPH itself, apart from the one that guards the matching sets: its utility model, and its
        // greedy loop run with a utility that holds no check.
        int[][] events = new int[db.size()][];
        List<List<int[]>> sets = new ArrayList<>();
        List<Zhao2025.Vlg> patterns = new ArrayList<>();
        for (Pattern p : sensitive) {
            patterns.add(Zhao2025.Vlg.of(p, gap));
        }
        for (int s = 0; s < db.size(); s++) {
            events[s] = db.get(s).events().clone();
            sets.add(Zhao2025.matchingSets(events[s], patterns, new long[] {Zhao2025.MAX_MATCHING_SETS}));
        }
        Set<Long> candidates = new HashSet<>();
        for (int s = 0; s < sets.size(); s++) {
            for (int[] set : sets.get(s)) {
                for (int e : set) {
                    candidates.add(Zhao2025.key(s, e));
                }
            }
        }
        assertTrue(candidates.size() > 1, "the greedy loop has positions to choose from");
        assertThrows(Deadline.Exceeded.class,
                () -> Deadline.within(1e-12, () -> new Zhao2025.Substrings(events, 3, 40, candidates)),
                "the substring model of SSPH must reach a check");
        Zhao2025.Utility silent = new Zhao2025.Utility() {
            @Override
            public double dm(long index) {
                return 0;
            }

            @Override
            public Set<Long> mask(int sequence, int position) {
                return Set.of();
            }
        };
        assertTrue(!Zhao2025.ssph(events, sets, c -> silent).isEmpty(), "without a limit the greedy loop masks");
        assertThrows(Deadline.Exceeded.class,
                () -> Deadline.within(1e-12, () -> Zhao2025.ssph(events, sets, c -> silent)),
                "the greedy loop of SSPH must reach a check");
    }

    // ---------------------------------------------------------------- SSPH against a recomputation from scratch

    /** dm of a position from the current (masked) events, recomputed from the definition at every step. */
    private static double dmFromScratch(int[][] w, long key, int length, int tau, Map<Pattern, Long> watched,
                                        GapConstraint gap, boolean onWatched) {
        int s = Zhao2025.sequenceOf(key);
        int e = Zhao2025.positionOf(key);
        double sum = 0;
        if (!onWatched) {
            Map<List<Integer>, Integer> freq = new java.util.HashMap<>();
            for (int[] x : w) {
                for (int j = 0; j + length <= x.length; j++) {
                    List<Integer> sub = new ArrayList<>();
                    boolean clean = true;
                    for (int i = j; i < j + length; i++) {
                        sub.add(x[i]);
                        clean &= x[i] != EventSequence.MASK;
                    }
                    if (clean) {
                        freq.merge(sub, 1, Integer::sum);
                    }
                }
            }
            java.util.TreeSet<List<Integer>> covering = new java.util.TreeSet<>((a, b) -> {
                for (int i = 0; i < a.size(); i++) {
                    int c = Integer.compare(a.get(i), b.get(i));
                    if (c != 0) {
                        return c;
                    }
                }
                return 0;
            });
            for (int j = Math.max(0, e - length + 1); j <= Math.min(e, w[s].length - length); j++) {
                List<Integer> sub = new ArrayList<>();
                for (int i = j; i < j + length; i++) {
                    sub.add(w[s][i]);
                }
                if (freq.containsKey(sub)) {
                    covering.add(sub);
                }
            }
            for (List<Integer> x : covering) {
                if (freq.get(x) > tau) {
                    sum += 1.0 / (freq.get(x) - tau);
                }
            }
            return sum;
        }
        SequenceDatabase now = database(w);
        for (Pattern q : new java.util.TreeMap<>(watched).keySet()) {
            long support = SupportNO.of(q, now, gap);
            hidenosp.core.Nettree tree = hidenosp.core.Nettree.build(q, now.get(s), gap);
            boolean onPath = false;
            int n = tree.nodeCount();
            boolean[] fw = new boolean[n];
            boolean[] bw = new boolean[n];
            for (int v = 0; v < n; v++) {
                fw[v] = tree.isSource(v);
                for (int u : tree.in(v)) {
                    fw[v] |= fw[u];
                }
            }
            for (int v = n - 1; v >= 0; v--) {
                bw[v] = tree.isSink(v);
                for (int u : tree.out(v)) {
                    bw[v] |= bw[u];
                }
                onPath |= fw[v] && bw[v] && tree.position(v) == e;
            }
            if (onPath && support > tau) {
                sum += 1.0 / (support - tau);
            }
        }
        return sum;
    }

    private static SequenceDatabase database(int[][] w) {
        List<EventSequence> seqs = new ArrayList<>();
        for (int s = 0; s < w.length; s++) {
            seqs.add(new EventSequence(s, w[s].clone()));
        }
        return new SequenceDatabase(seqs);
    }

    /** SSPH with every dm recomputed from scratch: the masked keys in order. */
    private static List<Long> ssphFromScratch(int[][] original, List<List<int[]>> sets, int length, int tau,
                                              Map<Pattern, Long> watched, GapConstraint gap, boolean onWatched) {
        int[][] w = new int[original.length][];
        for (int s = 0; s < w.length; s++) {
            w[s] = original[s].clone();
        }
        List<long[]> all = new ArrayList<>();
        for (int s = 0; s < sets.size(); s++) {
            for (int[] set : sets.get(s)) {
                long[] k = new long[set.length];
                for (int i = 0; i < set.length; i++) {
                    k[i] = Zhao2025.key(s, set[i]);
                }
                all.add(k);
            }
        }
        boolean[] covered = new boolean[all.size()];
        List<Long> out = new ArrayList<>();
        while (true) {
            Set<Long> candidates = new java.util.TreeSet<>();
            for (int i = 0; i < all.size(); i++) {
                if (!covered[i]) {
                    for (long k : all.get(i)) {
                        candidates.add(k);
                    }
                }
            }
            if (candidates.isEmpty()) {
                return out;
            }
            long best = -1;
            double bestDm = Double.POSITIVE_INFINITY;
            for (long k : candidates) {
                double d = dmFromScratch(w, k, length, tau, watched, gap, onWatched);
                if (d < bestDm) {
                    bestDm = d;
                    best = k;
                }
            }
            out.add(best);
            w[Zhao2025.sequenceOf(best)][Zhao2025.positionOf(best)] = EventSequence.MASK;
            for (int i = 0; i < all.size(); i++) {
                for (long k : all.get(i)) {
                    covered[i] |= k == best;
                }
            }
        }
    }

    @Test
    @DisplayName("SSPH's incremental updates give the masks of SSPH recomputed from scratch, for both utility models")
    void ssphUpdatesMatchRecomputation() {
        GapConstraint gap = new GapConstraint(0, 2);
        List<Zhao2025.Vlg> vlg = List.of(Zhao2025.Vlg.of(new Pattern(new int[] {0, 1}), gap),
                Zhao2025.Vlg.of(new Pattern(new int[] {2, 0}), gap));
        int compared = 0;
        int changedByUpdates = 0;
        for (int seed = 1; seed <= 12; seed++) {
            SequenceDatabase db = ZipfGenerator.generate(12, 14, 4, 0.8, seed);
            int[][] w = new int[db.size()][];
            for (int s = 0; s < w.length; s++) {
                w[s] = db.get(s).events().clone();
            }
            List<List<int[]>> sets = new ArrayList<>();
            for (int[] x : w) {
                sets.add(Zhao2025.matchingSets(x, vlg, new long[] {100000}));
            }
            int tau = 6;
            Metrics.Context context = Metrics.Context.of(db, gap, 2, tau);
            HideProblem problem = new HideProblem(db, List.of(new Pattern(new int[] {0, 1}), new Pattern(new int[] {2, 0})),
                    gap, HideProblem.Mode.HIDE_SEQ, 1, 0.5, 2, tau);
            Map<Pattern, Long> watched = new LinkedHashMap<>(context.frequent());
            watched.keySet().removeAll(problem.closureOf(context.frequent().keySet()));
            for (boolean onWatched : new boolean[] {false, true}) {
                int[][] copy = new int[w.length][];
                for (int s = 0; s < w.length; s++) {
                    copy[s] = w[s].clone();
                }
                List<Long> fast = onWatched
                        ? Zhao2025.ssph(copy, sets, c -> new Zhao2025.Watched(copy, gap, tau, watched, c))
                        : Zhao2025.ssph(copy, sets, c -> new Zhao2025.Substrings(copy, 2, tau, c));
                List<Long> slow = ssphFromScratch(w, sets, 2, tau, watched, gap, onWatched);
                assertEquals(slow, fast, "seed " + seed + (onWatched ? " watched" : " substrings"));
                // Same masks with dm frozen at its initial value? If so, this seed does not exercise the updates.
                List<Long> frozen = ssphFrozen(w, sets, 2, tau, watched, gap, onWatched);
                changedByUpdates += frozen.equals(slow) ? 0 : 1;
                compared++;
            }
        }
        assertEquals(24, compared);
        assertTrue(changedByUpdates >= 3, "only " + changedByUpdates + " runs depend on the updates");
    }

    /** SSPH with dm frozen at its value before the first mask: a run equal to it does not test the updates. */
    private static List<Long> ssphFrozen(int[][] w, List<List<int[]>> sets, int length, int tau,
                                         Map<Pattern, Long> watched, GapConstraint gap, boolean onWatched) {
        int[][] copy = new int[w.length][];
        for (int s = 0; s < w.length; s++) {
            copy[s] = w[s].clone();
        }
        return Zhao2025.ssph(copy, sets, c -> {
            Zhao2025.Utility real = onWatched ? new Zhao2025.Watched(copy, gap, tau, watched, c)
                    : new Zhao2025.Substrings(copy, length, tau, c);
            return new Zhao2025.Utility() {
                @Override
                public double dm(long index) {
                    return real.dm(index);
                }

                @Override
                public Set<Long> mask(int sequence, int position) {
                    return Set.of();
                }
            };
        });
    }
}
