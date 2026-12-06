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
import hidenosp.metrics.FrequentPatterns;
import hidenosp.metrics.Metrics;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The two shortcuts of the weight step change no output. (1) CUT-HIDE computes position weights only
 * in the sequences that hold the sensitive pattern; the reference computes them in every sequence.
 * (2) The adaptive weight reads the weights of iteration 0 off the vital positions it indexes anyway;
 * the reference runs a separate weight pass. On random databases where some sequences do not hold
 * the sensitive pattern, the masked positions, the Pareto vertices, Lost per iteration and the chosen
 * iteration must be equal, element by element.
 *
 * <p>The comparison is not empty only if the weights decide something: the test counts the instances
 * where the weighted solution differs from the uniform-weight one, and requires some.
 */
class WeightRestrictionTest {

    private record Instance(HideProblem problem, Metrics.Context context, int sigma) {
    }

    /** A random instance where at least one sequence holds no occurrence of the sensitive pattern. */
    private static Instance draw(Random random) {
        for (int trial = 0; trial < 10_000; trial++) {
            int alphabet = 3 + random.nextInt(4);
            int sequences = 6 + random.nextInt(7);
            List<EventSequence> list = new ArrayList<>();
            for (int s = 0; s < sequences; s++) {
                int[] events = new int[4 + random.nextInt(9)];
                for (int i = 0; i < events.length; i++) {
                    events[i] = random.nextInt(alphabet);
                }
                list.add(new EventSequence(s, events));
            }
            SequenceDatabase db = new SequenceDatabase(list);
            GapConstraint gap = random.nextInt(5) == 0 ? GapConstraint.unbounded(0)
                    : GapConstraint.of(0, 1 + random.nextInt(3));
            int[] items = new int[2 + random.nextInt(2)];
            for (int j = 0; j < items.length; j++) {
                items[j] = random.nextInt(alphabet);
            }
            Pattern p = new Pattern(items);
            long support = SupportNO.of(p, db, gap);
            int holders = 0;
            for (EventSequence s : list) {
                if (SupportNO.of(p, s, gap) > 0) {
                    holders++;
                }
            }
            if (support < 3 || holders == sequences) {
                continue;
            }
            int sigma = (int) Math.max(2, support - 1 - random.nextInt(3));
            HideProblem problem = new HideProblem(db, List.of(p), gap, HideProblem.Mode.HIDE_DB, sigma, 0.5, 3);
            Metrics.Context context = Metrics.Context.of(db, gap, 3, sigma);
            Set<Pattern> closure = problem.closureOf(context.frequent().keySet());
            if (FrequentPatterns.nearThreshold(context.frequent(), sigma, 0.5, closure).isEmpty()) {
                continue;
            }
            return new Instance(problem, context, sigma);
        }
        throw new IllegalStateException("no instance drawn");
    }

    private static List<Pattern> band(Instance x) {
        Set<Pattern> closure = x.problem().closureOf(x.context().frequent().keySet());
        return FrequentPatterns.nearThreshold(x.context().frequent(), x.sigma(), 0.5, closure);
    }

    private static Map<Pattern, Long> watched(Instance x) {
        Set<Pattern> closure = x.problem().closureOf(x.context().frequent().keySet());
        Map<Pattern, Long> watched = new LinkedHashMap<>();
        for (Map.Entry<Pattern, Long> e : x.context().frequent().entrySet()) {
            if (!closure.contains(e.getKey())) {
                watched.put(e.getKey(), e.getValue());
            }
        }
        return watched;
    }

    @Test
    @DisplayName("CUT-HIDE: weights only in the sequences holding P give the same masks and Pareto vertices")
    void cutHideWeightsOnlyWhereMasksGo() {
        Random random = new Random(20261206);
        int instances = 0;
        int decided = 0;
        for (; instances < 150; instances++) {
            Instance x = draw(random);
            List<Pattern> band = band(x);
            double[] factor = FrequentPatterns.weightFactors(band, x.context().frequent(), x.sigma());
            String where = x.problem().sensitive() + " in " + x.problem().database().sequences() + " gap "
                    + x.problem().gap() + " sigma " + x.sigma();
            for (CutHideConfig config : List.of(CutHideConfig.standard(),
                    CutHideConfig.standard().withCurves(CutHideConfig.Curves.LAMBDA_SWEEP))) {
                Sanitization fast = CutHide.forBand(config, band, factor).run(x.problem());
                Sanitization reference = CutHide.forBand(config, band, factor).withWeightsInEverySequence()
                        .run(x.problem());
                assertEquals(reference.masked(), fast.masked(), config + ", " + where);
            }
            List<CutHide.ParetoVertex> fastFront = CutHide.forBand(CutHideConfig.standard(), band, factor)
                    .paretoFront(x.problem());
            List<CutHide.ParetoVertex> referenceFront = CutHide.forBand(CutHideConfig.standard(), band, factor)
                    .withWeightsInEverySequence().paretoFront(x.problem());
            assertEquals(referenceFront.size(), fastFront.size(), "Pareto vertices, " + where);
            for (int v = 0; v < fastFront.size(); v++) {
                assertEquals(referenceFront.get(v).masks(), fastFront.get(v).masks(), where);
                assertEquals(referenceFront.get(v).weight(), fastFront.get(v).weight(), where);
                assertEquals(referenceFront.get(v).sanitization().masked(),
                        fastFront.get(v).sanitization().masked(), where);
            }
            Sanitization uniform = new CutHide(CutHideConfig.uniformWeights()).run(x.problem());
            if (!uniform.masked().equals(referenceFrontFirst(referenceFront))) {
                decided++;
            }
        }
        System.out.printf("Weights only where masks go: %d instances, each with a sequence that does not hold P; "
                + "the weights changed the solution against uniform weights in %d%n", instances, decided);
        assertTrue(decided >= 10, "the weights decide too few solutions for the comparison to mean anything: " + decided);
    }

    private static Map<Integer, Set<Integer>> referenceFrontFirst(List<CutHide.ParetoVertex> front) {
        return front.get(0).sanitization().masked();
    }

    @Test
    @DisplayName("adaptive weight: iteration 0 read off the index gives the same iterations and result")
    void adaptiveSharedWeightPass() {
        Random random = new Random(61220260);
        int instances = 0;
        int shared = 0;
        int searched = 0;
        int decided = 0;
        for (; instances < 120; instances++) {
            Instance x = draw(random);
            List<Pattern> band = band(x);
            double[] factor = FrequentPatterns.weightFactors(band, x.context().frequent(), x.sigma());
            Map<Pattern, Long> watched = watched(x);
            if (watched.keySet().containsAll(band)) {
                shared++;
            }
            String where = x.problem().sensitive() + " in " + x.problem().database().sequences() + " gap "
                    + x.problem().gap() + " sigma " + x.sigma();
            boolean withSearch = instances % 2 == 1;
            Metrics.Context.Session session = x.context().session(x.problem());
            AdaptiveCutHide fast = new AdaptiveCutHide(band, factor, watched, x.sigma(),
                    AdaptiveCutHide.DEFAULT_ITERATIONS, session::drops);
            AdaptiveCutHide reference = new AdaptiveCutHide(band, factor, watched, x.sigma(),
                    AdaptiveCutHide.DEFAULT_ITERATIONS, session::drops).withSeparateWeightPass();
            if (withSearch) {
                fast.withLocalSearch(5, 3);
                reference.withLocalSearch(5, 3);
                searched++;
            }
            Sanitization a = fast.run(x.problem());
            Sanitization b = reference.run(x.problem());
            assertEquals(b.masked(), a.masked(), where);
            assertArrayEquals(reference.lostPerIteration(), fast.lostPerIteration(), where);
            assertEquals(reference.chosenIteration(), fast.chosenIteration(), where);
            Sanitization uniform = new CutHide(CutHideConfig.uniformWeights()).run(x.problem());
            Sanitization standard = CutHide.forBand(CutHideConfig.standard(), band, factor).run(x.problem());
            if (!uniform.masked().equals(standard.masked())) {
                decided++;
            }
        }
        System.out.printf("Shared weight pass: %d instances (%d with local search), B_eps inside the watched "
                + "patterns in %d; iteration 0 differs from uniform weights in %d%n", instances, searched, shared, decided);
        assertEquals(instances, shared, "the shared pass was not taken on every instance");
        assertTrue(decided >= 10, "iteration 0 is decided by its weights too rarely: " + decided);
    }
}
