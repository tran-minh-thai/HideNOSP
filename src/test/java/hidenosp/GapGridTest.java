// SPDX-License-Identifier: MIT
package hidenosp;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.SequenceDatabase;
import hidenosp.exp.Sc3MainComparison;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;

/** The constraints SC3GAPS checks between the declared gap and the hiding one, and the deletion of masked events. */
class GapGridTest {

    private static List<String> grid(GapConstraint gap, GapConstraint hide) {
        List<String> out = new ArrayList<>();
        for (GapConstraint c : Sc3MainComparison.gapGrid(gap, hide)) {
            out.add(c.toString());
        }
        return out;
    }

    @Test
    @DisplayName("grid {g+, 2g+, 4g+} up to G, then G; {0, 1, 2} when g+ = 0")
    void grid() {
        assertEquals(List.of("[0,1]"), grid(GapConstraint.of(0, 1), GapConstraint.of(0, 1)));
        assertEquals(List.of("[0,1]", "[0,2]"), grid(GapConstraint.of(0, 1), GapConstraint.of(0, 2)));
        assertEquals(List.of("[0,1]", "[0,2]", "[0,4]"), grid(GapConstraint.of(0, 1), GapConstraint.of(0, 4)));
        assertEquals(List.of("[0,3]", "[0,6]", "[0,12]", "[0,inf]"),
                grid(GapConstraint.of(0, 3), GapConstraint.unbounded(0)));
        assertEquals(List.of("[0,0]", "[0,1]", "[0,2]"), grid(GapConstraint.of(0, 0), GapConstraint.of(0, 2)));
        assertEquals(List.of("[0,10]", "[0,20]", "[0,40]"), grid(GapConstraint.of(0, 10), GapConstraint.of(0, 40)));
        assertEquals(List.of("[1,2]", "[1,4]", "[1,5]"), grid(GapConstraint.of(1, 2), GapConstraint.of(1, 5)));
    }

    @Test
    @DisplayName("deleting the masked events closes the sequence up and keeps its id")
    void deletion() {
        int m = EventSequence.MASK;
        SequenceDatabase d = new SequenceDatabase(List.of(new EventSequence(7, new int[] {1, m, 2, m, m, 3}),
                new EventSequence(9, new int[] {m}), new EventSequence(11, new int[] {4, 5})));
        SequenceDatabase out = Sc3MainComparison.deleteMasked(d);
        assertEquals(3, out.size());
        assertArrayEquals(new int[] {1, 2, 3}, out.get(0).events());
        assertEquals(7, out.get(0).id());
        assertArrayEquals(new int[] {}, out.get(1).events());
        assertArrayEquals(new int[] {4, 5}, out.get(2).events());
    }
}
