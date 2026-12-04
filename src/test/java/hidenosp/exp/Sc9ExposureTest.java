// SPDX-License-Identifier: MIT
package hidenosp.exp;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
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
}
