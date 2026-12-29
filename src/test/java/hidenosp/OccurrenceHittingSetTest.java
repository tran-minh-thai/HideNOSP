// SPDX-License-Identifier: MIT
package hidenosp;

import hidenosp.core.BruteForce;
import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.hide.CutHide;
import hidenosp.hide.CutHideConfig;
import hidenosp.hide.HideProblem;
import hidenosp.hide.OccurrenceHittingSet;
import hidenosp.hide.Sanitization;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.Set;
import java.util.TreeSet;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The per-sequence minimum of HIDE-SEQ with r = 1 against an exhaustive search written from the definition: the
 * occurrences come from {@link BruteForce#occurrences}, which does not build a Nettree, every subset of positions is
 * tried, and the answer of the class is checked once more by sup_NO on the masked sequence.
 */
class OccurrenceHittingSetTest {

    /** A random instance: one sequence, a few patterns, a gap and position weights that are multiples of 1/4. */
    private record Instance(EventSequence sequence, List<Pattern> patterns, GapConstraint gap, double[] weights) {
        static Instance random(Random random, int maxLength) {
            int alphabet = 2 + random.nextInt(3);
            int length = 6 + random.nextInt(maxLength - 5);
            int[] events = new int[length];
            for (int i = 0; i < length; i++) {
                events[i] = random.nextInt(alphabet);
            }
            List<Pattern> patterns = new ArrayList<>();
            int count = 1 + random.nextInt(4);
            for (int k = 0; k < count; k++) {
                int[] items = new int[2 + random.nextInt(3)];
                for (int j = 0; j < items.length; j++) {
                    items[j] = random.nextInt(alphabet);
                }
                Pattern p = new Pattern(items);
                if (!patterns.contains(p)) {
                    patterns.add(p);
                }
            }
            int gmin = random.nextInt(2);
            GapConstraint gap = random.nextInt(6) == 0 ? GapConstraint.unbounded(gmin)
                    : GapConstraint.of(gmin, gmin + random.nextInt(4));
            double[] weights = new double[length];
            if (random.nextInt(4) != 0) {
                for (int i = 0; i < length; i++) {
                    weights[i] = random.nextInt(9) / 4.0;
                }
            }
            return new Instance(new EventSequence(0, events), patterns, gap, weights);
        }

        /** {least size, least weight at that size} over all subsets of positions that meet every occurrence. */
        double[] exhaustive() {
            List<Long> occurrences = new ArrayList<>();
            for (Pattern p : patterns) {
                for (int[] o : BruteForce.occurrences(p, sequence, gap)) {
                    long bits = 0;
                    for (int i : o) {
                        bits |= 1L << i;
                    }
                    occurrences.add(bits);
                }
            }
            int n = sequence.length();
            int bestSize = Integer.MAX_VALUE;
            double bestWeight = 0;
            subsets:
            for (long subset = 0; subset < (1L << n); subset++) {
                int size = Long.bitCount(subset);
                if (size > bestSize) {
                    continue;
                }
                for (long o : occurrences) {
                    if ((o & subset) == 0) {
                        continue subsets;
                    }
                }
                double weight = 0;
                for (int i = 0; i < n; i++) {
                    if ((subset >> i & 1) == 1) {
                        weight += weights[i];
                    }
                }
                if (size < bestSize || weight < bestWeight) {
                    bestSize = size;
                    bestWeight = weight;
                }
            }
            return new double[] {bestSize, bestWeight};
        }

        boolean hidden(int[] positions) {
            Set<Integer> masks = new TreeSet<>();
            for (int i : positions) {
                masks.add(i);
            }
            EventSequence after = masks.isEmpty() ? sequence : sequence.mask(masks);
            for (Pattern p : patterns) {
                if (SupportNO.of(p, after, gap) >= 1) {
                    return false;
                }
            }
            return true;
        }

        double weightOf(int[] positions) {
            double total = 0;
            for (int i : positions) {
                total += weights[i];
            }
            return total;
        }

        @Override
        public String toString() {
            return patterns + " in " + sequence + " gap " + gap + " weights " + java.util.Arrays.toString(weights);
        }
    }

    @Test
    @DisplayName("least number of masks and least weight at that number equal the exhaustive search")
    void minimumAgainstExhaustiveSearch() {
        Random random = new Random(20261229L);
        int instances = 0;
        int withTwoOrMore = 0;
        int weighted = 0;
        int wideGap = 0;
        int largest = 0;
        for (int trial = 0; trial < 1500; trial++) {
            Instance instance = Instance.random(random, 15);
            double[] expected = instance.exhaustive();
            OccurrenceHittingSet.Solution solution = OccurrenceHittingSet.solve(instance.sequence(),
                    instance.patterns(), instance.gap(), instance.weights());
            String where = instance.toString();
            assertTrue(solution.enumerated(), where);
            assertTrue(solution.minimumProven() && solution.weightProven(), "both minima proven, " + where);
            assertTrue(instance.hidden(solution.positions()), "no occurrence left, " + where);
            assertEquals((int) expected[0], solution.positions().length, "number of masks, " + where);
            assertEquals(expected[1], instance.weightOf(solution.positions()), 1e-9, "weight, " + where);
            for (int i = 1; i < solution.positions().length; i++) {
                assertTrue(solution.positions()[i - 1] < solution.positions()[i], "increasing positions, " + where);
            }
            instances++;
            withTwoOrMore += expected[0] >= 2 ? 1 : 0;
            weighted += expected[1] > 0 ? 1 : 0;
            wideGap += instance.gap().isUnbounded() ? 1 : 0;
            largest = Math.max(largest, (int) expected[0]);
        }
        System.out.printf("per-sequence minimum: %d instances, %d with two or more masks (largest %d), %d with a "
                + "positive least weight, %d with an unbounded gap%n", instances, withTwoOrMore, largest, weighted,
                wideGap);
        assertEquals(1500, instances);
        assertTrue(withTwoOrMore >= 700, "instances with two or more masks: " + withTwoOrMore);
        assertTrue(weighted >= 500, "instances with a positive least weight: " + weighted);
        assertTrue(wideGap >= 150, "instances with an unbounded gap: " + wideGap);
        assertTrue(largest >= 5, "largest minimum: " + largest);
    }

    @Test
    @DisplayName("a search stopped at its node limit still hides, is never below the minimum, and says it is not proven")
    void stoppedSearch() {
        Random random = new Random(7L);
        int stoppedFirst = 0;
        int stoppedSecond = 0;
        int above = 0;
        for (int trial = 0; trial < 600; trial++) {
            Instance instance = Instance.random(random, 15);
            double[] expected = instance.exhaustive();
            if (expected[0] == 0) {
                continue;
            }
            String where = instance.toString();
            OccurrenceHittingSet.Solution none = OccurrenceHittingSet.solve(instance.sequence(), instance.patterns(),
                    instance.gap(), instance.weights(), 0, OccurrenceHittingSet.OCCURRENCE_LIMIT);
            assertFalse(none.minimumProven() || none.weightProven(), "nothing proven without a node, " + where);
            assertTrue(instance.hidden(none.positions()), "the start hides, " + where);
            assertTrue(none.positions().length >= expected[0], "the start is no smaller than the minimum, " + where);
            above += none.positions().length > expected[0] ? 1 : 0;
            stoppedFirst++;
            for (int position : none.positions()) {
                int[] without = java.util.Arrays.stream(none.positions()).filter(i -> i != position).toArray();
                assertFalse(instance.hidden(without), "the start is minimal under inclusion, " + where);
            }
            // The full first run, then one node for the second: the number is proven, the weight is not claimed.
            OccurrenceHittingSet.Solution full = OccurrenceHittingSet.solve(instance.sequence(), instance.patterns(),
                    instance.gap(), instance.weights());
            if (full.nodes() > 2) {
                OccurrenceHittingSet.Solution few = OccurrenceHittingSet.solve(instance.sequence(), instance.patterns(),
                        instance.gap(), instance.weights(), 1, OccurrenceHittingSet.OCCURRENCE_LIMIT);
                assertTrue(instance.hidden(few.positions()), where);
                if (few.minimumProven()) {
                    assertEquals((int) expected[0], few.positions().length, "a proven number is the minimum, " + where);
                }
                if (few.weightProven()) {
                    assertEquals(expected[1], instance.weightOf(few.positions()), 1e-9, where);
                }
                stoppedSecond += few.minimumProven() && few.weightProven() ? 0 : 1;
            }
        }
        System.out.printf("stopped search: %d instances without a node (%d above the minimum), %d stopped after one node%n",
                stoppedFirst, above, stoppedSecond);
        assertTrue(stoppedFirst >= 400, "instances: " + stoppedFirst);
        assertTrue(above >= 5, "instances whose start is above the minimum: " + above);
        assertTrue(stoppedSecond >= 100, "instances stopped after one node: " + stoppedSecond);
    }

    @Test
    @DisplayName("a sequence with more occurrences than the limit is refused, not searched")
    void occurrenceLimit() {
        EventSequence sequence = new EventSequence(0, new int[] {1, 2, 1, 2, 1, 2});
        List<Pattern> patterns = List.of(new Pattern(1, 2));
        GapConstraint gap = GapConstraint.of(0, 3);
        int occurrences = BruteForce.occurrences(patterns.get(0), sequence, gap).size();
        assertEquals(5, occurrences); // (0,1) (0,3) (2,3) (2,5) (4,5)
        OccurrenceHittingSet.Solution refused = OccurrenceHittingSet.solve(sequence, patterns, gap, null,
                OccurrenceHittingSet.NODE_LIMIT, occurrences - 1);
        assertFalse(refused.enumerated());
        assertNull(refused.positions());
        assertFalse(refused.minimumProven());
        OccurrenceHittingSet.Solution accepted = OccurrenceHittingSet.solve(sequence, patterns, gap, null,
                OccurrenceHittingSet.NODE_LIMIT, occurrences);
        assertTrue(accepted.enumerated());
        assertEquals(occurrences, accepted.occurrences());
        assertEquals(3, accepted.positions().length);
    }

    @Test
    @DisplayName("two masks where the greedy rule of step 7 uses three")
    void sequenceWhereTheGreedyRulePaysOneMore() {
        // The patterns (4,1) and (1,4) with gap [0,1]: the two positions holding 4 meet all four occurrences.
        EventSequence sequence = new EventSequence(0, new int[] {1, 8, 4, 2, 1, 4, 1, 3, 6});
        List<Pattern> patterns = List.of(new Pattern(4, 1), new Pattern(1, 4));
        OccurrenceHittingSet.Solution solution = OccurrenceHittingSet.solve(sequence, patterns, GapConstraint.of(0, 1),
                new double[] {0, 0, 1, 0, 0, 1, 0, 0, 0});
        assertTrue(solution.minimumProven() && solution.weightProven());
        assertArrayEquals(new int[] {2, 5}, solution.positions());
    }

    @Test
    @DisplayName("the subsequence filter: true exactly when the pattern occurs under the unbounded gap, so never false "
            + "where it occurs under a gap constraint")
    void subsequenceFilter() {
        Random random = new Random(20261231L);
        int occurring = 0;
        int subsequenceOnly = 0;
        int neither = 0;
        int masked = 0;
        for (int trial = 0; trial < 4000; trial++) {
            Instance instance = Instance.random(random, 14);
            EventSequence sequence = instance.sequence();
            if (random.nextBoolean()) {
                Set<Integer> positions = new TreeSet<>();
                for (int i = 0; i < sequence.length(); i++) {
                    if (random.nextInt(4) == 0) {
                        positions.add(i);
                    }
                }
                sequence = sequence.mask(positions);
                masked++;
            }
            for (Pattern p : instance.patterns()) {
                boolean filter = CutHide.isSubsequence(p, sequence);
                String where = p + " in " + sequence + " gap " + instance.gap();
                assertEquals(SupportNO.of(p, sequence, GapConstraint.unbounded(0)) > 0, filter, where);
                boolean occurs = SupportNO.of(p, sequence, instance.gap()) > 0;
                assertTrue(filter || !occurs, where);
                if (occurs) {
                    occurring++;
                } else if (filter) {
                    subsequenceOnly++;
                } else {
                    neither++;
                }
            }
        }
        assertTrue(occurring > 500 && subsequenceOnly > 200 && neither > 500 && masked > 1000,
                occurring + " occurring, " + subsequenceOnly + " subsequence only, " + neither + " neither, " + masked + " masked");
        System.out.println("subsequence filter: " + occurring + " patterns occurring under their gap, " + subsequenceOnly
                + " subsequences without an occurrence, " + neither + " not a subsequence; " + masked + " sequences with masks");
    }

    @Test
    @DisplayName("CUT-HIDE under HIDE-SEQ with r = 1 and a band: among the sets of least size, one of least weight, the "
            + "weights recomputed from their definition")
    void bandWeightsDecideAmongMinimumSets() {
        Random random = new Random(20270101L);
        int instances = 0;
        int sequences = 0;
        int decided = 0;
        for (int trial = 0; trial < 6000 && instances < 300; trial++) {
            int alphabet = 3 + random.nextInt(2);
            List<EventSequence> list = new ArrayList<>();
            int count = 2 + random.nextInt(3);
            for (int s = 0; s < count; s++) {
                int[] events = new int[5 + random.nextInt(6)];
                for (int i = 0; i < events.length; i++) {
                    events[i] = random.nextInt(alphabet);
                }
                list.add(new EventSequence(s, events));
            }
            SequenceDatabase db = new SequenceDatabase(list);
            GapConstraint gap = GapConstraint.of(0, 1 + random.nextInt(3));
            List<Pattern> sensitive = new ArrayList<>();
            List<Pattern> band = new ArrayList<>();
            for (int k = 0; k < 7; k++) {
                int[] items = new int[2 + random.nextInt(2)];
                for (int j = 0; j < items.length; j++) {
                    items[j] = random.nextInt(alphabet);
                }
                Pattern p = new Pattern(items);
                if (sensitive.contains(p) || band.contains(p) || SupportNO.of(p, db, gap) == 0) {
                    continue;
                }
                if (sensitive.size() < 2 || (k < 3 && sensitive.size() < 3)) {
                    sensitive.add(p);
                } else {
                    band.add(p);
                }
            }
            if (sensitive.size() < 2 || band.isEmpty()) {
                continue;
            }
            instances++;
            double[] factor = new double[band.size()];
            for (int j = 0; j < factor.length; j++) {
                factor[j] = (1 + random.nextInt(4)) / 4.0;
            }
            String where = sensitive + " band " + band + " in " + list + " gap " + gap;
            HideProblem problem = new HideProblem(db, sensitive, gap, HideProblem.Mode.HIDE_SEQ, 1, 0.5, 3, 2);
            Sanitization out = CutHide.forBand(CutHideConfig.standard(), band, factor).run(problem);
            for (int s = 0; s < db.size(); s++) {
                EventSequence sequence = db.get(s);
                int n = sequence.length();
                // The weight of a position, from the definition: the factors of the band patterns whose support in
                // the sequence falls when that position alone is masked.
                double[] w = new double[n];
                for (int j = 0; j < band.size(); j++) {
                    int before = SupportNO.of(band.get(j), sequence, gap);
                    for (int i = 0; i < n; i++) {
                        if (SupportNO.of(band.get(j), sequence.mask(i), gap) < before) {
                            w[i] += factor[j];
                        }
                    }
                }
                int least = Integer.MAX_VALUE;
                double lightest = 0;
                double heaviest = 0;
                for (int subset = 0; subset < (1 << n); subset++) {
                    int size = Integer.bitCount(subset);
                    if (size > least) {
                        continue;
                    }
                    Set<Integer> positions = new TreeSet<>();
                    double weight = 0;
                    for (int i = 0; i < n; i++) {
                        if ((subset >> i & 1) != 0) {
                            positions.add(i);
                            weight += w[i];
                        }
                    }
                    EventSequence masked = sequence.mask(positions);
                    boolean hides = true;
                    for (Pattern p : sensitive) {
                        hides &= SupportNO.of(p, masked, gap) == 0;
                    }
                    if (!hides) {
                        continue;
                    }
                    if (size < least) {
                        least = size;
                        lightest = weight;
                        heaviest = weight;
                    } else {
                        lightest = Math.min(lightest, weight);
                        heaviest = Math.max(heaviest, weight);
                    }
                }
                Set<Integer> chosen = out.masked().getOrDefault(s, Set.of());
                double weight = 0;
                for (int i : chosen) {
                    weight += w[i];
                }
                assertEquals(least, chosen.size(), "masks in sequence " + s + ": " + where);
                assertEquals(lightest, weight, 1e-9, "weight in sequence " + s + ": " + where);
                sequences++;
                if (heaviest > lightest) {
                    decided++;
                }
            }
        }
        assertTrue(instances == 300 && decided > 100, instances + " instances, " + decided + " sequences decided by weight");
        System.out.println("band weights: " + instances + " databases, " + sequences + " sequences at the least size and "
                + "the least weight; the weight decides among sets of least size in " + decided);
    }

    @Test
    @DisplayName("CUT-HIDE under HIDE-SEQ with r = 1: every sequence at its minimum; r = 2 and one pattern unchanged")
    void insideCutHide() {
        Random random = new Random(20261230L);
        int instances = 0;
        int fewer = 0;
        int sequencesChecked = 0;
        int unchangedChecked = 0;
        for (int trial = 0; trial < 3000 && instances < 300; trial++) {
            int alphabet = 3 + random.nextInt(3);
            List<EventSequence> list = new ArrayList<>();
            int count = 2 + random.nextInt(4);
            for (int s = 0; s < count; s++) {
                int[] events = new int[5 + random.nextInt(9)];
                for (int i = 0; i < events.length; i++) {
                    events[i] = random.nextInt(alphabet);
                }
                list.add(new EventSequence(s, events));
            }
            SequenceDatabase db = new SequenceDatabase(list);
            GapConstraint gap = GapConstraint.of(0, 1 + random.nextInt(3));
            List<Pattern> sensitive = new ArrayList<>();
            int patterns = 2 + random.nextInt(3);
            for (int k = 0; k < patterns; k++) {
                int[] items = new int[2 + random.nextInt(2)];
                for (int j = 0; j < items.length; j++) {
                    items[j] = random.nextInt(alphabet);
                }
                Pattern p = new Pattern(items);
                if (!sensitive.contains(p) && SupportNO.of(p, db, gap) > 0) {
                    sensitive.add(p);
                }
            }
            if (sensitive.size() < 2) {
                continue;
            }
            instances++;
            String where = sensitive + " in " + list + " gap " + gap;
            HideProblem one = new HideProblem(db, sensitive, gap, HideProblem.Mode.HIDE_SEQ, 1, 0.5, 3, 2);
            Sanitization minimum = new CutHide(CutHideConfig.uniformWeights()).run(one);
            Sanitization greedy = new CutHide(CutHideConfig.uniformWeights().withGreedyPerSequence()).run(one);
            int needing = 0;
            for (int s = 0; s < db.size(); s++) {
                Instance instance = new Instance(db.get(s), sensitive, gap, new double[db.get(s).length()]);
                int least = (int) instance.exhaustive()[0];
                int[] positions = minimum.maskedIn(s).stream().mapToInt(Integer::intValue).toArray();
                assertTrue(instance.hidden(positions), "sequence " + s + " hidden, " + where);
                assertEquals(least, positions.length, "sequence " + s + " at its minimum, " + where);
                assertTrue(positions.length <= greedy.maskedIn(s).size(), "no more than the greedy rule, " + where);
                needing += least > 0 ? 1 : 0;
                sequencesChecked++;
            }
            assertEquals(needing, minimum.totalPairs(), "one certificate per sequence that needs a mask, " + where);
            assertEquals(needing, minimum.certifiedPairs(), "every such sequence proven, " + where);
            fewer += minimum.maskCount() < greedy.maskCount() ? 1 : 0;

            // Outside r = 1 with several patterns the configuration changes nothing.
            HideProblem two = new HideProblem(db, sensitive, gap, HideProblem.Mode.HIDE_SEQ, 2, 0.5, 3, 2);
            assertEquals(new CutHide(CutHideConfig.uniformWeights().withGreedyPerSequence()).run(two).masked(),
                    new CutHide(CutHideConfig.uniformWeights()).run(two).masked(), "r = 2 unchanged, " + where);
            HideProblem single = new HideProblem(db, List.of(sensitive.get(0)), gap, HideProblem.Mode.HIDE_SEQ, 1,
                    0.5, 3, 2);
            assertEquals(new CutHide(CutHideConfig.uniformWeights().withGreedyPerSequence()).run(single).masked(),
                    new CutHide(CutHideConfig.uniformWeights()).run(single).masked(), "one pattern unchanged, " + where);
            unchangedChecked += 2;
        }
        System.out.printf("inside CUT-HIDE: %d instances, %d sequences at their minimum, fewer masks than the greedy "
                + "rule on %d, %d unchanged-path comparisons%n", instances, sequencesChecked, fewer, unchangedChecked);
        assertTrue(instances >= 250, "instances: " + instances);
        assertTrue(fewer >= 5, "instances with fewer masks than the greedy rule: " + fewer);
    }

    /**
     * A search stopped before its first node leaves the start, which can be larger than what the greedy rule of
     * CUT-HIDE gives: the smaller of the two is kept in every sequence, and the sequence is not certified. With no
     * occurrence listed the greedy rule runs alone.
     */
    @Test
    void stoppedSearchInsideCutHide() {
        Random random = new Random(20261231L);
        int instances = 0;
        int sequences = 0;
        int greedySmaller = 0;
        int startSmaller = 0;
        int aboveMinimum = 0;
        for (int trial = 0; trial < 60000 && instances < 4000; trial++) {
            int alphabet = 2 + random.nextInt(3);
            List<EventSequence> list = new ArrayList<>();
            int count = 1 + random.nextInt(3);
            for (int s = 0; s < count; s++) {
                int[] events = new int[8 + random.nextInt(9)];
                for (int i = 0; i < events.length; i++) {
                    events[i] = random.nextInt(alphabet);
                }
                list.add(new EventSequence(s, events));
            }
            SequenceDatabase db = new SequenceDatabase(list);
            GapConstraint gap = GapConstraint.of(0, 1 + random.nextInt(4));
            List<Pattern> sensitive = new ArrayList<>();
            int patterns = 2 + random.nextInt(3);
            for (int k = 0; k < patterns; k++) {
                int[] items = new int[2 + random.nextInt(3)];
                for (int j = 0; j < items.length; j++) {
                    items[j] = random.nextInt(alphabet);
                }
                Pattern p = new Pattern(items);
                if (!sensitive.contains(p) && SupportNO.of(p, db, gap) > 0) {
                    sensitive.add(p);
                }
            }
            if (sensitive.size() < 2) {
                continue;
            }
            instances++;
            String where = sensitive + " in " + list + " gap " + gap;
            HideProblem one = new HideProblem(db, sensitive, gap, HideProblem.Mode.HIDE_SEQ, 1, 0.5, 3, 2);
            Sanitization greedy = new CutHide(CutHideConfig.uniformWeights().withGreedyPerSequence()).run(one);
            Sanitization stopped = new CutHide(CutHideConfig.uniformWeights())
                    .withPerSequenceLimits(0, OccurrenceHittingSet.OCCURRENCE_LIMIT).run(one);
            Sanitization full = new CutHide(CutHideConfig.uniformWeights()).run(one);
            int needing = 0;
            int proven = 0;
            for (int s = 0; s < db.size(); s++) {
                EventSequence sequence = db.get(s);
                OccurrenceHittingSet.Solution start = OccurrenceHittingSet.solve(sequence, sensitive, gap,
                        new double[sequence.length()], 0, OccurrenceHittingSet.OCCURRENCE_LIMIT);
                if (start.occurrences() == 0) {
                    assertTrue(stopped.maskedIn(s).isEmpty(), "no mask where nothing occurs, " + where);
                    continue;
                }
                needing++;
                proven += start.minimumProven() ? 1 : 0;
                int fromStart = start.positions().length;
                int fromGreedy = greedy.maskedIn(s).size();
                int kept = stopped.maskedIn(s).size();
                Instance instance = new Instance(sequence, sensitive, gap, new double[sequence.length()]);
                assertTrue(instance.hidden(stopped.maskedIn(s).stream().mapToInt(Integer::intValue).toArray()),
                        "sequence " + s + " hidden, " + where);
                assertEquals(start.minimumProven() ? fromStart : Math.min(fromStart, fromGreedy), kept,
                        "sequence " + s + " keeps the smaller set, " + where);
                if (!start.minimumProven() && fromGreedy < fromStart) {
                    assertEquals(greedy.maskedIn(s), stopped.maskedIn(s), "the greedy set itself, " + where);
                    greedySmaller++;
                }
                startSmaller += fromStart < fromGreedy ? 1 : 0;
                aboveMinimum += kept > full.maskedIn(s).size() ? 1 : 0;
                sequences++;
            }
            assertEquals(needing, stopped.totalPairs(), "one certificate entry per sequence that needs a mask, " + where);
            assertEquals(proven, stopped.certifiedPairs(), "certified only where the start is proven least, " + where);

            Sanitization unlisted = new CutHide(CutHideConfig.uniformWeights())
                    .withPerSequenceLimits(OccurrenceHittingSet.NODE_LIMIT, 0).run(one);
            assertEquals(greedy.masked(), unlisted.masked(), "the greedy rule alone when nothing is listed, " + where);
            assertEquals(0, unlisted.certifiedPairs(), "nothing certified when nothing is listed, " + where);
        }
        System.out.printf("stopped search inside CUT-HIDE: %d instances, %d sequences, greedy set smaller than the start "
                + "on %d, start smaller on %d, kept set above the minimum on %d%n", instances, sequences, greedySmaller,
                startSmaller, aboveMinimum);
        assertTrue(instances >= 3000, "instances: " + instances);
        assertTrue(greedySmaller >= 5, "sequences where the greedy set is the smaller one: " + greedySmaller);
        assertTrue(startSmaller >= 5, "sequences where the start is the smaller one: " + startSmaller);
    }
}
