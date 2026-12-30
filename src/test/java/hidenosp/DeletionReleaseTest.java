// SPDX-License-Identifier: MIT
package hidenosp;

import hidenosp.baseline.Dbsh;
import hidenosp.baseline.Hha;
import hidenosp.baseline.HideDeleteRepeat;
import hidenosp.core.BruteForce;
import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.hide.CutHide;
import hidenosp.hide.CutHideConfig;
import hidenosp.hide.FrontierDp;
import hidenosp.hide.HideProblem;
import hidenosp.hide.Sanitization;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The release without mask symbols against its definition: the least number of deleted events, and the least weight
 * among the sets of that size, by trying every subset of positions; the relation to masking; the greedy for several
 * patterns; and the baselines repeated on what the deletion left.
 */
class DeletionReleaseTest {

    private static final FrontierDp.Order FEWEST = new FrontierDp.Order(0, 1);

    private static GapConstraint gap(Random random) {
        int g = random.nextInt(5);
        return g == 4 ? GapConstraint.unbounded(0) : GapConstraint.of(0, g);
    }

    private static EventSequence sequence(Random random, int id, int length, int alphabet) {
        int[] events = new int[length];
        for (int i = 0; i < length; i++) {
            events[i] = random.nextInt(alphabet);
        }
        return new EventSequence(id, events);
    }

    private static Pattern pattern(Random random, int alphabet, int longest) {
        int[] items = new int[1 + random.nextInt(longest)];
        for (int i = 0; i < items.length; i++) {
            items[i] = random.nextInt(alphabet);
        }
        return new Pattern(items);
    }

    private static List<Integer> subset(int bits, int n) {
        List<Integer> out = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            if ((bits >> i & 1) != 0) {
                out.add(i);
            }
        }
        return out;
    }

    private static List<Integer> asList(int[] positions) {
        List<Integer> out = new ArrayList<>();
        for (int p : positions) {
            out.add(p);
        }
        return out;
    }

    @Test
    @DisplayName("the deletion curve is the least size and then the least weight over every subset, support by definition")
    void exactAgainstEverySubset() {
        Random random = new Random(39);
        int compared = 0;
        int repeated = 0;
        int dearerThanMasking = 0;
        for (int round = 0; round < 1500; round++) {
            int n = 3 + random.nextInt(6);
            int alphabet = 2 + random.nextInt(2);
            EventSequence s = sequence(random, 0, n, alphabet);
            Pattern p = pattern(random, alphabet, 3);
            GapConstraint gap = gap(random);
            long[] weight = new long[n];
            for (int i = 0; i < n; i++) {
                weight[i] = random.nextInt(4);
            }
            FrontierDp.Curve curve = FrontierDp.solveDeleting(p, s, gap, weight, FEWEST);
            FrontierDp.Curve masking = FrontierDp.solve(p, s, gap, weight, FEWEST);
            int full = curve.supNO();
            assertEquals(BruteForce.supNO(p, s, gap), full);
            long[] size = new long[full + 1];
            long[] least = new long[full + 1];
            java.util.Arrays.fill(size, Long.MAX_VALUE);
            for (int bits = 0; bits < 1 << n; bits++) {
                List<Integer> gone = subset(bits, n);
                long w = gone.stream().mapToLong(i -> weight[i]).sum();
                for (int t = BruteForce.supNO(p, s.delete(gone), gap); t <= full; t++) {
                    if (gone.size() < size[t] || gone.size() == size[t] && w < least[t]) {
                        size[t] = gone.size();
                        least[t] = w;
                    }
                }
            }
            for (int t = 0; t <= full; t++) {
                String at = s + " " + p + " " + gap + " t=" + t;
                assertEquals(size[t], curve.masks()[t], at);
                assertEquals(least[t], curve.weight()[t], at);
                List<Integer> gone = asList(curve.positions()[t]);
                assertEquals(size[t], gone.size(), at);
                assertTrue(BruteForce.supNO(p, s.delete(gone), gap) <= t, at);
                // A set that hides once deleted also hides once masked, so deletion never needs fewer events.
                assertTrue(BruteForce.supNO(p, s.mask(gone), gap) <= t, at);
                assertTrue(curve.masks()[t] >= masking.masks()[t], at);
                dearerThanMasking += curve.masks()[t] > masking.masks()[t] ? 1 : 0;
                compared++;
            }
            repeated += p.length() > java.util.Arrays.stream(p.items()).distinct().count() ? 1 : 0;
        }
        assertTrue(compared > 2500 && repeated > 300 && dearerThanMasking > 20,
                compared + " targets, " + repeated + " repeated-item patterns, " + dearerThanMasking + " dearer");
    }

    @Test
    @DisplayName("deleting can need more events than masking: a, b under [0,0] in a, a, b, b")
    void strictExample() {
        EventSequence s = new EventSequence(0, new int[] {0, 0, 1, 1});
        Pattern p = new Pattern(new int[] {0, 1});
        GapConstraint gap = GapConstraint.of(0, 0);
        assertArrayEquals(new int[] {1, 0}, FrontierDp.solve(p, s, gap, null, FEWEST).masks());
        assertArrayEquals(new int[] {2, 0}, FrontierDp.solveDeleting(p, s, gap, null, FEWEST).masks());
        // The greedy passes the same plateau: no single deletion lowers the support.
        SequenceDatabase database = new SequenceDatabase(List.of(s));
        HideProblem two = new HideProblem(database, List.of(p, new Pattern(new int[] {0, 2})), gap,
                HideProblem.Mode.HIDE_DB, 1, 0.5, 3);
        assertEquals(2, new CutHide(CutHideConfig.uniformWeights()).deleting().run(two).maskCount());
    }

    @Test
    @DisplayName("an unbounded gap makes deletion and masking the same problem")
    void unboundedGap() {
        Random random = new Random(5);
        for (int round = 0; round < 300; round++) {
            EventSequence s = sequence(random, 0, 12, 3);
            Pattern p = pattern(random, 3, 3);
            FrontierDp.Curve a = FrontierDp.solveDeleting(p, s, GapConstraint.unbounded(0), null, FEWEST);
            assertArrayEquals(FrontierDp.solve(p, s, GapConstraint.unbounded(0), null, FEWEST).masks(), a.masks());
        }
    }

    @Test
    @DisplayName("HIDE-DB and HIDE-SEQ: the released database is hidden, and one pattern gets the least number of deletions")
    void databaseLevel() {
        Random random = new Random(11);
        int optimal = 0;
        int several = 0;
        for (int round = 0; round < 600; round++) {
            List<EventSequence> sequences = new ArrayList<>();
            int count = 2 + random.nextInt(2);
            for (int s = 0; s < count; s++) {
                sequences.add(sequence(random, s, 3 + random.nextInt(3), 3));
            }
            SequenceDatabase database = new SequenceDatabase(sequences);
            GapConstraint gap = gap(random);
            List<Pattern> sensitive = new ArrayList<>(List.of(pattern(random, 3, 3)));
            if (random.nextBoolean()) {
                Pattern other = pattern(random, 3, 3);
                if (!other.equals(sensitive.get(0))) {
                    sensitive.add(other);
                }
            }
            boolean perSequence = random.nextInt(3) == 0;
            int threshold = 1 + random.nextInt(2);
            HideProblem problem = new HideProblem(database, sensitive, gap,
                    perSequence ? HideProblem.Mode.HIDE_SEQ : HideProblem.Mode.HIDE_DB, threshold, 0.5, 3);
            Sanitization r = new CutHide(CutHideConfig.uniformWeights()).deleting().run(problem);
            assertTrue(hidden(problem, database.delete(r.masked())), "released: " + problem);
            assertTrue(hidden(problem, database.mask(r.masked())), "the same set masked: " + problem);
            if (perSequence) {
                continue;
            }
            int least = leastDeletions(problem);
            if (sensitive.size() == 1) {
                assertEquals(least, r.maskCount(), problem.toString());
                optimal++;
            } else {
                assertTrue(r.maskCount() >= least);
                several++;
            }
        }
        assertTrue(optimal > 100 && several > 100, optimal + " and " + several);
    }

    private static boolean hidden(HideProblem problem, SequenceDatabase released) {
        for (Pattern p : problem.sensitive()) {
            long total = 0;
            for (EventSequence s : released.sequences()) {
                int f = BruteForce.supNO(p, s, problem.gap());
                if (!problem.isDatabaseMode() && f >= problem.threshold()) {
                    return false;
                }
                total += f;
            }
            if (problem.isDatabaseMode() && total >= problem.threshold()) {
                return false;
            }
        }
        return true;
    }

    /** By every subset of the events of the whole database. */
    private static int leastDeletions(HideProblem problem) {
        List<int[]> all = new ArrayList<>();
        for (int s = 0; s < problem.database().size(); s++) {
            for (int i = 0; i < problem.database().get(s).length(); i++) {
                all.add(new int[] {s, i});
            }
        }
        int best = Integer.MAX_VALUE;
        for (int bits = 0; bits < 1 << all.size(); bits++) {
            if (Integer.bitCount(bits) >= best) {
                continue;
            }
            Sanitization r = new Sanitization(problem.database());
            for (int i : subset(bits, all.size())) {
                r.mask(all.get(i)[0], all.get(i)[1]);
            }
            SequenceDatabase released = problem.database().delete(r.masked());
            boolean hides = true;
            for (Pattern p : problem.sensitive()) {
                hides &= SupportNO.of(p, released, problem.gap()) < problem.threshold();
            }
            if (hides) {
                best = Integer.bitCount(bits);
            }
        }
        return best;
    }

    @Test
    @DisplayName("a baseline repeated on what the deletion left: hidden at the end, positions of the original database")
    void repeatedBaselines() {
        Random random = new Random(17);
        int rounds = 0;
        for (int k = 0; k < 200; k++) {
            List<EventSequence> sequences = new ArrayList<>();
            for (int s = 0; s < 4; s++) {
                sequences.add(sequence(random, s, 25, 3));
            }
            SequenceDatabase database = new SequenceDatabase(sequences);
            Pattern p = pattern(random, 3, 3);
            HideProblem problem = new HideProblem(database, List.of(p), GapConstraint.of(0, 1),
                    HideProblem.Mode.HIDE_DB, 3, 0.5, 3);
            int least = new CutHide(CutHideConfig.uniformWeights()).deleting().run(problem).maskCount();
            for (HideDeleteRepeat method : List.of(new HideDeleteRepeat("HHA", (q, r) -> new Hha()),
                    new HideDeleteRepeat("DBSH", (q, r) -> new Dbsh()))) {
                Sanitization r = method.run(problem);
                assertTrue(SupportNO.of(p, database.delete(r.masked()), problem.gap()) < 3);
                assertTrue(r.maskCount() >= least);
                rounds = Math.max(rounds, method.rounds());
            }
        }
        assertTrue(rounds >= 2, "no run needed a second round, so the repetition was not exercised");
    }

    @Test
    @DisplayName("refused: g- > 0, the lambda sweep, a sequence that already holds mask symbols")
    void refusals() {
        SequenceDatabase database = new SequenceDatabase(List.of(new EventSequence(0, new int[] {0, 2, 1})));
        Pattern p = new Pattern(new int[] {0, 1});
        HideProblem spaced = new HideProblem(database, List.of(p), GapConstraint.of(1, 2),
                HideProblem.Mode.HIDE_DB, 1, 0.5, 3);
        assertThrows(IllegalArgumentException.class,
                () -> new CutHide(CutHideConfig.uniformWeights()).deleting().run(spaced));
        HideProblem plain = new HideProblem(database, List.of(p), GapConstraint.of(0, 2),
                HideProblem.Mode.HIDE_DB, 1, 0.5, 3);
        assertThrows(IllegalArgumentException.class, () -> new CutHide(CutHideConfig.uniformWeights()
                .withCurves(CutHideConfig.Curves.LAMBDA_SWEEP)).deleting().run(plain));
        assertThrows(IllegalArgumentException.class, () -> FrontierDp.solveDeleting(p,
                new EventSequence(0, new int[] {0, EventSequence.MASK, 1}), GapConstraint.of(0, 2), null, FEWEST));
    }
}
