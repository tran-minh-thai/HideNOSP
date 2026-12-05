// SPDX-License-Identifier: MIT
package hidenosp;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.io.DatasetReader;
import hidenosp.io.PlantedGenerator;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The planted generator: one background, one set of planted patterns in one set of sequences at every level c, and
 * exactly c non-overlapping copies per planted sequence, so that the measured repetition ratio is 1 - 1/c.
 */
class PlantedGeneratorTest {

    private static final String BASE = "planted-N600-L60-I200-s1.0-K10-f0.05-c";

    private static SequenceDatabase load(String name) {
        return DatasetReader.open(name, DatasetReader.Format.SPMF).database();
    }

    @Test
    @DisplayName("a name is one database; another c is another database with the same patterns")
    void deterministic() {
        String a = DatasetReader.open(BASE + "3", DatasetReader.Format.SPMF).source();
        String b = DatasetReader.open(BASE + "3", DatasetReader.Format.SPMF).source();
        String c = DatasetReader.open(BASE + "4", DatasetReader.Format.SPMF).source();
        assertEquals(a, b);
        assertNotEquals(a, c);
        assertEquals(PlantedGenerator.patterns(PlantedGenerator.parse(BASE + "1")),
                PlantedGenerator.patterns(PlantedGenerator.parse(BASE + "6")));
        assertNull(PlantedGenerator.parse("zipf-N600-L60-I200-s1.0"));
    }

    @Test
    @DisplayName("planted patterns: three distinct middle-rank items each, all different")
    void patterns() {
        List<Pattern> planted = PlantedGenerator.patterns(PlantedGenerator.parse(BASE + "2"));
        assertEquals(10, planted.size());
        assertEquals(10, new HashSet<>(planted).size());
        for (Pattern p : planted) {
            int[] items = p.items();
            assertEquals(3, items.length);
            assertEquals(3, Arrays.stream(items).distinct().count());
            for (int x : items) {
                assertTrue(x >= 50 && x < 150, "item " + x + " outside ranks [50, 150)");
            }
        }
    }

    @Test
    @DisplayName("every planted sequence holds exactly c copies; repetition ratio 1 - 1/c; other sequences untouched")
    void repetitionLevel() {
        SequenceDatabase background = load("zipf-N600-L60-I200-s1.0");
        List<Pattern> planted = PlantedGenerator.patterns(PlantedGenerator.parse(BASE + "1"));
        int checked = 0;
        java.util.Map<Pattern, Set<Integer>> firstHolders = new java.util.HashMap<>();
        for (int c : new int[] {1, 2, 3, 4, 6}) {
            SequenceDatabase d = load(BASE + c);
            Set<Integer> touched = new HashSet<>();
            for (GapConstraint gap : List.of(GapConstraint.of(0, 0), GapConstraint.of(0, 3))) {
                for (Pattern p : planted) {
                    int[] per = SupportNO.perSequence(p, d, gap);
                    int holding = 0;
                    long total = 0;
                    for (int q = 0; q < per.length; q++) {
                        if (per[q] > 0) {
                            holding++;
                            total += per[q];
                            touched.add(q);
                        }
                    }
                    // Background occurrences of a three-item middle-rank pattern are possible but rare: none here.
                    assertEquals(30, holding, "c = " + c + ", " + p + ", " + gap + ": sequences holding the pattern");
                    assertEquals(30L * c, total, "c = " + c + ", " + p + ", " + gap + ": sup_NO");
                    Set<Integer> holders = new HashSet<>();
                    for (int q = 0; q < per.length; q++) {
                        if (per[q] > 0) {
                            holders.add(q);
                        }
                    }
                    // The same sequences at every level: only the number of copies moves.
                    assertEquals(firstHolders.computeIfAbsent(p, k -> holders), holders, "c = " + c + ", " + p);
                    double rho = 1.0 - (double) holding / total;
                    assertEquals(1.0 - 1.0 / c, rho, 1e-12);
                    checked++;
                }
            }
            assertEquals(300, touched.size(), "the ten support sets are disjoint");
            for (int q = 0; q < d.size(); q++) {
                if (!touched.contains(q)) {
                    assertArrayEquals(background.sequences().get(q).events(), d.sequences().get(q).events(),
                            "c = " + c + ": sequence " + q + " holds no planted pattern and must be the background");
                }
            }
        }
        assertEquals(5 * 2 * 10, checked);
    }

    @Test
    @DisplayName("parameters that cannot hold c separate copies or K disjoint support sets are refused")
    void refused() {
        assertThrows(IllegalArgumentException.class, () -> load("planted-N600-L60-I200-s1.0-K10-f0.05-c21"));
        assertThrows(IllegalArgumentException.class, () -> load("planted-N600-L60-I200-s1.0-K30-f0.05-c2"));
        assertThrows(IllegalArgumentException.class, () -> load("planted-N600-L60-I10-s1.0-K10-f0.05-c2"));
        assertThrows(IllegalArgumentException.class, () -> load("planted-N600-L60-I200-s1.0-K10-f5-c2"));
    }
}
