// SPDX-License-Identifier: MIT
package hidenosp.baseline;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.hide.HideProblem;
import hidenosp.hide.Sanitization;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The published methods, run with the count they were written for (sequences that contain the pattern), stop
 * once fewer than sigma sequences contain each sensitive pattern. A sequence that contains the pattern several
 * times still counts once, so the non-overlapping support of the released database can stay at or above sigma:
 * the pattern is hidden by the method's own count and exposed under the count of this paper.
 *
 * <p>Instance: P = a b, gap [0, 3], sigma = 3; three sequences each with two disjoint occurrences of P
 * (a b a b). The sequence count is 3 and the non-overlapping support 6. Any method that stops at a sequence count
 * of 2 leaves at least two sequences untouched, hence a non-overlapping support of at least 4.
 */
class SequenceCountExposureTest {

    private static final int A = 1;
    private static final int B = 2;

    private static final GapConstraint GAP = new GapConstraint(0, 3);
    private static final Pattern P = new Pattern(new int[] {A, B});
    private static final int SIGMA = 3;

    private static SequenceDatabase database() {
        return new SequenceDatabase(List.of(new EventSequence(0, new int[] {A, B, A, B}),
                new EventSequence(1, new int[] {A, B, A, B}), new EventSequence(2, new int[] {A, B, A, B})));
    }

    private static long sequenceCount(SequenceDatabase d) {
        long n = 0;
        for (int f : SupportNO.perSequence(P, d, GAP)) {
            n += f > 0 ? 1 : 0;
        }
        return n;
    }

    private static void check(String name, HidingMethod method, boolean exposedExpected) {
        SequenceDatabase d = database();
        assertEquals(3, sequenceCount(d), "sequence count before");
        assertEquals(6, SupportNO.of(P, d, GAP), "non-overlapping support before");
        HideProblem problem = new HideProblem(d, List.of(P), GAP, HideProblem.Mode.HIDE_DB, SIGMA, 0.5, 2);
        Sanitization result = method.run(problem);
        SequenceDatabase after = result.sanitized();
        long seq = sequenceCount(after);
        long no = SupportNO.of(P, after, GAP);
        assertTrue(seq < SIGMA, name + ": hidden by its own count, sequence count " + seq);
        assertEquals(exposedExpected, no >= SIGMA, name + ": non-overlapping support " + no + " after "
                + result.maskCount() + " masks");
    }

    @Test
    @DisplayName("HHA, DBSH and SBSH with the sequence count hide P by that count and leave it exposed")
    void publishedMethodsLeaveThePatternExposed() {
        check("hha", new Hha(Hha.Delta.PATH_COUNTS, SupportCount.SEQUENCE_COUNT), true);
        check("dbsh", new Dbsh(SupportCount.SEQUENCE_COUNT), true);
        check("sbsh r=1", new Sbsh(1, SupportCount.SEQUENCE_COUNT).withNonSensitiveFrequent(Map.of()), true);
        check("sbsh r=2", new Sbsh(2, SupportCount.SEQUENCE_COUNT).withNonSensitiveFrequent(Map.of()), true);
    }

    @Test
    @DisplayName("the same methods with the non-overlapping count bring P below sigma")
    void adaptedMethodsHideIt() {
        check("hha adapted", new Hha(Hha.Delta.PATH_COUNTS, SupportCount.NON_OVERLAPPING), false);
        check("dbsh adapted", new Dbsh(SupportCount.NON_OVERLAPPING), false);
    }
}
