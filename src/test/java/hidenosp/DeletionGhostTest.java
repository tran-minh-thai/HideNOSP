// SPDX-License-Identifier: MIT
package hidenosp;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.exp.Sc3MainComparison;
import hidenosp.hide.HideProblem;
import hidenosp.hide.Sanitization;
import hidenosp.metrics.FrequentPatterns;
import hidenosp.metrics.Metrics;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The deletion arm of SC5: delete the masked events, mine F_sigma again, count Ghost and the hiding failure. Checked
 * against a hand-worked example and against the definition on random databases (deleted database built a second way,
 * F_sigma mined there, ghosts and hiding failure counted from it).
 */
class DeletionGhostTest {

    private static final int A = 0;
    private static final int B = 1;
    private static final int X = 2;

    private static SequenceDatabase copies(int n, int... events) {
        List<EventSequence> out = new ArrayList<>();
        for (int s = 0; s < n; s++) {
            out.add(new EventSequence(s, events.clone()));
        }
        return new SequenceDatabase(out);
    }

    @Test
    @DisplayName("hand example: deleting x from a x b creates the ghost ab and re-exposes the sensitive ab")
    void handExample() {
        // Three copies of a x b, adjacent events only (g- = g+ = 0), sigma 2. ab does not occur in D. The sensitive set
        // is {ax, ab}: ax has support 3, ab has support 0. Masking x hides ax and leaves ab at 0 (hiding failure 0).
        // Deleting x leaves three copies of a b: ab now has support 3, so it is a ghost (frequent after, not before)
        // and the sensitive ab is frequent again: hiding failure 1/2.
        SequenceDatabase d = copies(3, A, X, B);
        GapConstraint gap = GapConstraint.of(0, 0);
        HideProblem problem = new HideProblem(d, List.of(new Pattern(A, X), new Pattern(A, B)), gap,
                HideProblem.Mode.HIDE_DB, 2, 0.5, 2);
        Sanitization s = new Sanitization(d);
        for (int i = 0; i < 3; i++) {
            s.mask(i, 1);
        }
        Metrics.Context context = Metrics.Context.of(d, gap, 2, 2);
        Metrics.Row masked = context.evaluateMasking(problem, s);
        Metrics.Row deleted = context.evaluateDeletion(problem, s);
        assertEquals(0.0, masked.hidingFailure());
        assertEquals(0, masked.ghost());
        assertEquals(1, deleted.ghost(), "the one ghost is ab");
        assertEquals(0.5, deleted.hidingFailure(), 1e-12);
        assertEquals(3, deleted.frequentAfter(), "a, b, ab");
    }

    @Test
    @DisplayName("random databases: Ghost and hiding failure of the deletion arm equal their definition")
    void randomAgainstDefinition() {
        Random random = new Random(2026);
        int withGhost = 0;
        int unboundedCases = 0;
        int cases = 0;
        for (int t = 0; t < 120; t++) {
            List<EventSequence> seqs = new ArrayList<>();
            for (int s = 0; s < 10; s++) {
                int[] e = new int[12];
                for (int i = 0; i < e.length; i++) {
                    e[i] = random.nextInt(4);
                }
                seqs.add(new EventSequence(s, e));
            }
            SequenceDatabase d = new SequenceDatabase(seqs);
            boolean unbounded = t % 3 == 0;
            GapConstraint gap = unbounded ? GapConstraint.unbounded(0) : GapConstraint.of(0, 1 + t % 2);
            int sigma = 4;
            Map<Pattern, Long> before = FrequentPatterns.mine(d, gap, 3, sigma);
            List<Pattern> sensitive = new ArrayList<>(before.keySet()).subList(0, 1);
            HideProblem problem = new HideProblem(d, sensitive, gap, HideProblem.Mode.HIDE_DB, sigma, 0.5, 3);
            Sanitization s = new Sanitization(d);
            for (int i = 0; i < d.size(); i++) {
                for (int p = 0; p < 12; p++) {
                    if (random.nextInt(5) == 0) {
                        s.mask(i, p);
                    }
                }
            }
            // The deleted database a second way: drop the mask symbol from the masked database.
            SequenceDatabase second = Sc3MainComparison.deleteMasked(s.sanitized());
            SequenceDatabase first = d.delete(s.masked());
            for (int i = 0; i < d.size(); i++) {
                assertArrayEquals(second.sequences().get(i).events(), first.sequences().get(i).events());
            }
            Map<Pattern, Long> after = FrequentPatterns.mine(second, gap, 3, sigma);
            int ghosts = 0;
            for (Pattern q : after.keySet()) {
                ghosts += before.containsKey(q) ? 0 : 1;
            }
            int exposed = 0;
            for (Pattern p : sensitive) {
                exposed += SupportNO.of(p, second, gap) >= sigma ? 1 : 0;
            }
            Metrics.Row row = Metrics.Context.of(d, gap, 3, sigma).evaluateDeletion(problem, s);
            assertEquals(ghosts, row.ghost(), "case " + t);
            assertEquals((double) exposed / sensitive.size(), row.hidingFailure(), 1e-12, "case " + t);
            assertEquals(after.size(), row.frequentAfter(), "case " + t);
            if (unbounded) {
                // With g+ infinite the deleted sequence is a subsequence: no occurrence is created (P5(b)).
                assertEquals(0, row.ghost(), "case " + t + ": ghost under an unbounded gap");
                unboundedCases++;
            }
            withGhost += row.ghost() > 0 ? 1 : 0;
            cases++;
        }
        // The check is not vacuous: some finite-gap cases do create ghosts, and some cases are unbounded.
        assertTrue(withGhost > 0, "no case created a ghost, so the comparison tested nothing");
        assertTrue(unboundedCases > 0);
        System.out.printf("deletion arm: %d cases, %d with a ghost, %d under an unbounded gap%n", cases, withGhost,
                unboundedCases);
    }
}
