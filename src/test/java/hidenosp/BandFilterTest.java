// SPDX-License-Identifier: MIT
package hidenosp;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.hide.AdaptiveCutHide;
import hidenosp.hide.CutHide;
import hidenosp.hide.CutHideConfig;
import hidenosp.hide.HideProblem;
import hidenosp.hide.Sanitization;
import hidenosp.index.PrefixTrie;
import hidenosp.metrics.FrequentPatterns;
import hidenosp.metrics.Metrics;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The two exact shortcuts of the index: band and watched patterns that share no item with a sensitive
 * pattern are left out, and in each sequence the patterns that do not occur there are found over a trie
 * of prefixes ({@link PrefixTrie}) and left out. Against the references that index every pattern
 * ({@link CutHide#withFullBand}, {@link AdaptiveCutHide#withFullIndex}), the masked positions, the Pareto
 * vertices, Lost per iteration and the chosen iteration must be equal, element by element.
 *
 * <p>Every comparison counts the instances where a shortcut had something to leave out, and requires
 * some; otherwise an equality would be vacuous.
 */
class BandFilterTest {

    private static SequenceDatabase randomDatabase(Random random, int alphabet) {
        int sequences = 6 + random.nextInt(7);
        List<EventSequence> list = new ArrayList<>();
        for (int s = 0; s < sequences; s++) {
            int[] events = new int[4 + random.nextInt(11)];
            for (int i = 0; i < events.length; i++) {
                events[i] = random.nextInt(alphabet);
            }
            list.add(new EventSequence(s, events));
        }
        return new SequenceDatabase(list);
    }

    private static GapConstraint randomGap(Random random) {
        return switch (random.nextInt(5)) {
            case 0 -> GapConstraint.unbounded(0);
            case 1 -> GapConstraint.of(1, 2 + random.nextInt(2));
            default -> GapConstraint.of(0, 1 + random.nextInt(3));
        };
    }

    private static Pattern randomPattern(Random random, int alphabet, int maxLength) {
        int[] items = new int[1 + random.nextInt(maxLength)];
        for (int j = 0; j < items.length; j++) {
            items[j] = random.nextInt(alphabet);
        }
        return new Pattern(items);
    }

    @Test
    @DisplayName("the prefix trie says a pattern occurs exactly when sup_NO > 0")
    void trieAgreesWithSupport() {
        Random random = new Random(20261207);
        int occurring = 0;
        int absent = 0;
        int masked = 0;
        for (int trial = 0; trial < 400; trial++) {
            int alphabet = 2 + random.nextInt(6);
            int[] events = new int[1 + random.nextInt(20)];
            for (int i = 0; i < events.length; i++) {
                events[i] = random.nextInt(alphabet);
            }
            EventSequence sequence = new EventSequence(0, events);
            if (random.nextBoolean()) {
                List<Integer> positions = new ArrayList<>();
                for (int i = 0; i < events.length; i++) {
                    if (random.nextInt(4) == 0) {
                        positions.add(i);
                    }
                }
                if (!positions.isEmpty()) {
                    sequence = sequence.mask(positions);
                    masked++;
                }
            }
            GapConstraint gap = randomGap(random);
            List<Pattern> patterns = new ArrayList<>();
            int count = 1 + random.nextInt(30);
            for (int k = 0; k < count; k++) {
                Pattern p = randomPattern(random, alphabet, 4);
                patterns.add(p);
                if (random.nextInt(3) == 0) {
                    patterns.add(p.extend(random.nextInt(alphabet)));
                }
            }
            boolean[] occurs = new PrefixTrie(patterns).occurring(sequence, gap);
            for (int k = 0; k < patterns.size(); k++) {
                boolean expected = SupportNO.of(patterns.get(k), sequence, gap) > 0;
                assertEquals(expected, occurs[k], patterns.get(k) + " in " + sequence + " gap " + gap);
                if (expected) {
                    occurring++;
                } else {
                    absent++;
                }
            }
        }
        System.out.printf("Prefix trie: %d patterns that occur, %d that do not, %d masked sequences%n",
                occurring, absent, masked);
        assertTrue(occurring >= 500 && absent >= 500, "too few cases on one side: " + occurring + ", " + absent);
    }

    private record Instance(HideProblem problem, List<Pattern> band, double[] factor, Map<Pattern, Long> watched,
                            Metrics.Context context, int sigma) {
    }

    /** A random instance with {@code patterns} sensitive patterns and a non-empty B_eps. */
    private static Instance draw(Random random, int patterns, HideProblem.Mode mode) {
        for (int trial = 0; trial < 20_000; trial++) {
            int alphabet = 4 + random.nextInt(4);
            SequenceDatabase db = randomDatabase(random, alphabet);
            GapConstraint gap = randomGap(random);
            List<Pattern> sensitive = new ArrayList<>();
            long smallest = Long.MAX_VALUE;
            for (int k = 0; k < patterns; k++) {
                Pattern p = randomPattern(random, alphabet, 3);
                if (p.length() < 2 || sensitive.contains(p)) {
                    break;
                }
                sensitive.add(p);
                smallest = Math.min(smallest, SupportNO.of(p, db, gap));
            }
            if (sensitive.size() != patterns || smallest < 3) {
                continue;
            }
            int sigma = (int) Math.max(2, smallest - 1 - random.nextInt(2));
            int threshold = mode == HideProblem.Mode.HIDE_DB ? sigma : 2;
            HideProblem problem = new HideProblem(db, sensitive, gap, mode, threshold, 0.5, 3, sigma);
            Metrics.Context context = Metrics.Context.of(db, gap, 3, sigma);
            Set<Pattern> closure = problem.closureOf(context.frequent().keySet());
            List<Pattern> band = FrequentPatterns.nearThreshold(context.frequent(), sigma, 0.5, closure);
            if (band.isEmpty()) {
                continue;
            }
            Map<Pattern, Long> watched = new LinkedHashMap<>();
            for (Map.Entry<Pattern, Long> e : context.frequent().entrySet()) {
                if (!closure.contains(e.getKey())) {
                    watched.put(e.getKey(), e.getValue());
                }
            }
            return new Instance(problem, band, FrequentPatterns.weightFactors(band, context.frequent(), sigma),
                    watched, context, sigma);
        }
        throw new IllegalStateException("no instance drawn");
    }

    private static boolean disjointFromAll(Pattern q, List<Pattern> sensitive) {
        Set<Integer> items = new HashSet<>();
        for (Pattern p : sensitive) {
            for (int item : p.items()) {
                items.add(item);
            }
        }
        for (int item : q.items()) {
            if (items.contains(item)) {
                return false;
            }
        }
        return true;
    }

    /** True when some band pattern sharing an item with the sensitive set is absent from some sequence. */
    private static boolean someAbsent(List<Pattern> patterns, Instance x) {
        for (Pattern q : patterns) {
            if (disjointFromAll(q, x.problem().sensitive())) {
                continue;
            }
            for (EventSequence s : x.problem().database().sequences()) {
                if (SupportNO.of(q, s, x.problem().gap()) == 0) {
                    return true;
                }
            }
        }
        return false;
    }

    @Test
    @DisplayName("CUT-HIDE, one pattern: the filtered band gives the same masks and Pareto vertices")
    void singlePatternFilteredBand() {
        Random random = new Random(7122026);
        int instances = 0;
        int disjoint = 0;
        int absent = 0;
        int decided = 0;
        for (; instances < 150; instances++) {
            Instance x = draw(random, 1, HideProblem.Mode.HIDE_DB);
            if (x.band().stream().anyMatch(q -> disjointFromAll(q, x.problem().sensitive()))) {
                disjoint++;
            }
            if (someAbsent(x.band(), x)) {
                absent++;
            }
            String where = x.problem().sensitive() + " in " + x.problem().database().sequences() + " gap "
                    + x.problem().gap() + " sigma " + x.sigma();
            for (CutHideConfig config : List.of(CutHideConfig.standard(),
                    CutHideConfig.standard().withCurves(CutHideConfig.Curves.LAMBDA_SWEEP))) {
                Sanitization fast = CutHide.forBand(config, x.band(), x.factor()).run(x.problem());
                Sanitization reference = CutHide.forBand(config, x.band(), x.factor()).withFullBand()
                        .withWeightsInEverySequence().run(x.problem());
                assertEquals(reference.masked(), fast.masked(), config + ", " + where);
            }
            List<CutHide.ParetoVertex> fastFront = CutHide.forBand(CutHideConfig.standard(), x.band(), x.factor())
                    .paretoFront(x.problem());
            List<CutHide.ParetoVertex> referenceFront = CutHide.forBand(CutHideConfig.standard(), x.band(),
                    x.factor()).withFullBand().withWeightsInEverySequence().paretoFront(x.problem());
            assertEquals(referenceFront.size(), fastFront.size(), "Pareto vertices, " + where);
            for (int v = 0; v < fastFront.size(); v++) {
                assertEquals(referenceFront.get(v).masks(), fastFront.get(v).masks(), where);
                assertEquals(referenceFront.get(v).weight(), fastFront.get(v).weight(), where);
                assertEquals(referenceFront.get(v).sanitization().masked(),
                        fastFront.get(v).sanitization().masked(), where);
            }
            Sanitization uniform = new CutHide(CutHideConfig.uniformWeights()).run(x.problem());
            if (!uniform.masked().equals(referenceFront.get(0).sanitization().masked())) {
                decided++;
            }
        }
        System.out.printf("Filtered band, one pattern: %d instances; a band pattern sharing no item with P in %d, "
                + "a kept band pattern absent from a sequence in %d; weights decided against uniform in %d%n",
                instances, disjoint, absent, decided);
        assertTrue(disjoint >= 20 && absent >= 20 && decided >= 10,
                "too few instances exercise the shortcuts: " + disjoint + ", " + absent + ", " + decided);
    }

    @Test
    @DisplayName("CUT-HIDE, two patterns: the filtered band gives the same masks under HIDE-DB and HIDE-SEQ")
    void twoPatternsFilteredBand() {
        Random random = new Random(12720261);
        int instances = 0;
        int disjoint = 0;
        int absent = 0;
        for (HideProblem.Mode mode : HideProblem.Mode.values()) {
            for (int k = 0; k < 80; k++, instances++) {
                Instance x = draw(random, 2, mode);
                if (x.band().stream().anyMatch(q -> disjointFromAll(q, x.problem().sensitive()))) {
                    disjoint++;
                }
                if (someAbsent(x.band(), x)) {
                    absent++;
                }
                Sanitization fast = CutHide.forBand(CutHideConfig.standard(), x.band(), x.factor()).run(x.problem());
                Sanitization reference = CutHide.forBand(CutHideConfig.standard(), x.band(), x.factor())
                        .withFullBand().run(x.problem());
                assertEquals(reference.masked(), fast.masked(), mode + ", " + x.problem().sensitive() + " in "
                        + x.problem().database().sequences() + " gap " + x.problem().gap());
            }
        }
        System.out.printf("Filtered band, two patterns: %d instances; a band pattern sharing no item with the "
                + "sensitive set in %d, a kept band pattern absent from a sequence in %d%n", instances, disjoint, absent);
        assertTrue(disjoint >= 10 && absent >= 20, "too few instances exercise the shortcuts: " + disjoint + ", "
                + absent);
    }

    @Test
    @DisplayName("adaptive weight: the filtered index gives the same iterations, local search and result")
    void adaptiveFilteredIndex() {
        Random random = new Random(26120207);
        int instances = 0;
        int disjoint = 0;
        int searched = 0;
        int improved = 0;
        for (; instances < 120; instances++) {
            Instance x = draw(random, 1, HideProblem.Mode.HIDE_DB);
            if (x.watched().keySet().stream().anyMatch(q -> disjointFromAll(q, x.problem().sensitive()))) {
                disjoint++;
            }
            boolean withSearch = instances % 2 == 1;
            Metrics.Context.Session session = x.context().session(x.problem());
            AdaptiveCutHide fast = new AdaptiveCutHide(x.band(), x.factor(), x.watched(), x.sigma(),
                    AdaptiveCutHide.DEFAULT_ITERATIONS, session::drops);
            AdaptiveCutHide reference = new AdaptiveCutHide(x.band(), x.factor(), x.watched(), x.sigma(),
                    AdaptiveCutHide.DEFAULT_ITERATIONS, session::drops).withFullIndex().withSeparateWeightPass();
            if (withSearch) {
                fast.withLocalSearch(5, 3);
                reference.withLocalSearch(5, 3);
                searched++;
            }
            String where = x.problem().sensitive() + " in " + x.problem().database().sequences() + " gap "
                    + x.problem().gap() + " sigma " + x.sigma();
            Sanitization a = fast.run(x.problem());
            Sanitization b = reference.run(x.problem());
            assertEquals(b.masked(), a.masked(), where);
            assertArrayEquals(reference.lostPerIteration(), fast.lostPerIteration(), where);
            assertEquals(reference.chosenIteration(), fast.chosenIteration(), where);
            int[] lost = reference.lostPerIteration();
            if (reference.chosenIteration() > 0 || (withSearch && reference.searchResult().lost() < lost[0])) {
                improved++;
            }
        }
        System.out.printf("Filtered index: %d instances (%d with local search); a watched pattern sharing no item "
                + "with P in %d; the iterations or the search improved on iteration 0 in %d%n",
                instances, searched, disjoint, improved);
        assertTrue(disjoint >= 30 && improved >= 5, "too few instances exercise the shortcut: " + disjoint + ", "
                + improved);
    }
}
