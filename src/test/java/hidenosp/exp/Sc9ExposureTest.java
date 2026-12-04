// SPDX-License-Identifier: MIT
package hidenosp.exp;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class Sc9ExposureTest {

    /** F_seq by brute force: every word over the alphabet up to maxLength, counted sequence by sequence. */
    private static Map<Pattern, Long> brute(SequenceDatabase database, GapConstraint gap, int maxLength, long min) {
        Map<Pattern, Long> out = new LinkedHashMap<>();
        List<int[]> words = new ArrayList<>();
        words.add(new int[0]);
        for (int length = 1; length <= maxLength; length++) {
            List<int[]> next = new ArrayList<>();
            for (int[] word : words) {
                for (int item : database.alphabet()) {
                    int[] w = Arrays.copyOf(word, word.length + 1);
                    w[word.length] = item;
                    next.add(w);
                    long count = Sc3MainComparison.sequenceSupport(new Pattern(w), database, gap);
                    if (count >= min) {
                        out.put(new Pattern(w), count);
                    }
                }
            }
            words = next;
        }
        return out;
    }

    @Test
    @DisplayName("the sequence-support miner equals the brute-force count on random databases and gaps")
    void minerMatchesBruteForce() {
        Random random = new Random(2026);
        int compared = 0;
        int nonEmpty = 0;
        for (int trial = 0; trial < 60; trial++) {
            List<EventSequence> sequences = new ArrayList<>();
            int count = 4 + random.nextInt(8);
            for (int s = 0; s < count; s++) {
                int[] events = new int[3 + random.nextInt(10)];
                for (int i = 0; i < events.length; i++) {
                    events[i] = 1 + random.nextInt(4);
                }
                sequences.add(new EventSequence(s, events));
            }
            SequenceDatabase database = new SequenceDatabase(sequences);
            int gmin = random.nextInt(2);
            GapConstraint gap = new GapConstraint(gmin, gmin + random.nextInt(3));
            long min = 1 + random.nextInt(count);
            Map<Pattern, Long> expected = brute(database, gap, 3, min);
            assertEquals(expected, Sc9Exposure.mineSequenceSupport(database, gap, 3, min), "trial " + trial);
            compared++;
            nonEmpty += expected.size() > 4 ? 1 : 0;
        }
        assertEquals(60, compared);
        assertTrue(nonEmpty >= 20, "trials with patterns beyond length 1: " + nonEmpty);
    }

    @Test
    @DisplayName("the recipient's wider gaps are g+ + 1, 2 g+ and infinity (1, 2, infinity at g+ = 0), and no wider gap"
            + " lowers the non-overlapping support")
    void widerGapsAndMonotoneSupport() {
        assertEquals("[[0,1], [0,2], [0,inf]]", Arrays.toString(Sc9Exposure.widerGaps(new GapConstraint(0, 0))));
        assertEquals("[[0,4], [0,6], [0,inf]]", Arrays.toString(Sc9Exposure.widerGaps(new GapConstraint(0, 3))));
        assertEquals("[[1,3], [1,4], [1,inf]]", Arrays.toString(Sc9Exposure.widerGaps(new GapConstraint(1, 2))));
        Random random = new Random(2027);
        int compared = 0;
        int raised = 0;
        for (int trial = 0; trial < 200; trial++) {
            List<EventSequence> sequences = new ArrayList<>();
            for (int s = 0; s < 3; s++) {
                int[] events = new int[4 + random.nextInt(12)];
                for (int i = 0; i < events.length; i++) {
                    events[i] = 1 + random.nextInt(3);
                }
                sequences.add(new EventSequence(s, events));
            }
            SequenceDatabase database = new SequenceDatabase(sequences);
            int gmin = random.nextInt(2);
            GapConstraint gap = new GapConstraint(gmin, gmin + random.nextInt(3));
            int[] word = new int[2 + random.nextInt(2)];
            for (int i = 0; i < word.length; i++) {
                word[i] = 1 + random.nextInt(3);
            }
            Pattern p = new Pattern(word);
            long declared = sum(SupportNO.perSequence(p, database, gap));
            long previous = declared;
            for (GapConstraint wide : Sc9Exposure.widerGaps(gap)) {
                long support = sum(SupportNO.perSequence(p, database, wide));
                assertTrue(support >= previous, "trial " + trial + " " + p + " " + gap + " -> " + wide);
                previous = support;
                compared++;
            }
            raised += previous > declared ? 1 : 0;
        }
        assertEquals(600, compared);
        assertTrue(raised >= 30, "trials where a wider gap raised the support: " + raised);
    }

    private static long sum(int[] values) {
        long total = 0;
        for (int v : values) {
            total += v;
        }
        return total;
    }
}
