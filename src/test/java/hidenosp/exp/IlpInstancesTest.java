// SPDX-License-Identifier: MIT
package hidenosp.exp;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.io.ZipfGenerator;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class IlpInstancesTest {

    @Test
    @DisplayName("with one pattern the windows are those of SC3LOST, for several patterns, gaps and window lengths")
    void onePatternCutsAsSc3Lost() {
        SequenceDatabase database = ZipfGenerator.generate(300, 40, 8, 1.0, 7);
        int compared = 0;
        for (int[] items : new int[][] {{0, 1}, {1, 1}, {2, 0, 3}}) {
            Pattern p = new Pattern(items);
            for (GapConstraint gap : List.of(new GapConstraint(0, 1), new GapConstraint(0, 3))) {
                for (int window : new int[] {15, 30, 60}) {
                    List<EventSequence> a = new ArrayList<>();
                    List<EventSequence> b = new ArrayList<>();
                    int fa = Sc3LostOptimum.cut(database, p, gap, window, 5, 5, new Random(11), a);
                    int fb = IlpInstances.cutAny(database, List.of(p), gap, window, 5, 5, new Random(11), b);
                    assertEquals(fa, fb);
                    assertEquals(a.size(), b.size());
                    for (int i = 0; i < a.size(); i++) {
                        assertArrayEquals(a.get(i).events(), b.get(i).events());
                    }
                    compared += a.size();
                }
            }
        }
        assertTrue(compared > 100, "windows compared: " + compared);
    }

    @Test
    @DisplayName("with several patterns a carrying window holds an occurrence of one of them")
    void severalPatternsCarry() {
        SequenceDatabase database = ZipfGenerator.generate(300, 40, 8, 1.0, 7);
        List<Pattern> set = List.of(new Pattern(new int[] {0, 1}), new Pattern(new int[] {2, 3}));
        GapConstraint gap = new GapConstraint(0, 1);
        List<EventSequence> out = new ArrayList<>();
        int found = IlpInstances.cutAny(database, set, gap, 15, 5, 5, new Random(3), out);
        assertEquals(5, found);
        for (int i = 0; i < found; i++) {
            long occ = 0;
            for (Pattern p : set) {
                occ += hidenosp.core.SupportNO.of(p, out.get(i), gap);
            }
            assertTrue(occ > 0, "window " + i + " carries no occurrence");
        }
        for (int i = found; i < out.size(); i++) {
            assertEquals(15, Math.min(15, out.get(i).length()));
        }
    }
}
