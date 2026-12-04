// SPDX-License-Identifier: MIT
package hidenosp.io;

import hidenosp.core.EventSequence;
import hidenosp.core.SequenceDatabase;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.SplittableRandom;

/**
 * Synthetic event sequences whose items follow a Zipf law: item k of {0, ..., |I| - 1} is drawn with probability
 * proportional to 1 / (k + 1)^s, independently at every position. A larger exponent s concentrates the events on few
 * items, so a pattern repeats more inside one sequence (the repetition ratio rho_rep grows); a larger alphabet spreads
 * them. Every sequence has the same length. The output depends only on the five parameters, through a
 * {@link SplittableRandom} seeded with {@code seed}, and {@link #sha256} fingerprints it.
 */
public final class ZipfGenerator {

    private ZipfGenerator() {
    }

    /** The cumulative distribution of the Zipf law over {@code items} items with exponent {@code s}. */
    static double[] cumulative(int items, double s) {
        double[] cdf = new double[items];
        double sum = 0;
        for (int k = 0; k < items; k++) {
            sum += 1.0 / Math.pow(k + 1, s);
            cdf[k] = sum;
        }
        for (int k = 0; k < items; k++) {
            cdf[k] /= sum;
        }
        cdf[items - 1] = 1.0;
        return cdf;
    }

    /** The smallest k with cdf[k] >= u. */
    static int draw(double[] cdf, double u) {
        int lo = 0;
        int hi = cdf.length - 1;
        while (lo < hi) {
            int mid = (lo + hi) >>> 1;
            if (cdf[mid] >= u) {
                hi = mid;
            } else {
                lo = mid + 1;
            }
        }
        return lo;
    }

    public static SequenceDatabase generate(int sequences, int length, int items, double s, long seed) {
        if (sequences < 1 || length < 1 || items < 1 || s < 0) {
            throw new IllegalArgumentException("need sequences, length, items >= 1 and s >= 0; got " + sequences + ", "
                    + length + ", " + items + ", " + s);
        }
        double[] cdf = cumulative(items, s);
        SplittableRandom random = new SplittableRandom(seed);
        List<EventSequence> out = new ArrayList<>(sequences);
        for (int q = 0; q < sequences; q++) {
            int[] events = new int[length];
            for (int i = 0; i < length; i++) {
                events[i] = draw(cdf, random.nextDouble());
            }
            out.add(new EventSequence(q, events));
        }
        return new SequenceDatabase(out);
    }

    /** SHA-256 of the database written as SPMF text (items separated by " -1 ", each sequence closed by " -2"). */
    public static String sha256(SequenceDatabase database) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            StringBuilder line = new StringBuilder();
            for (EventSequence sequence : database.sequences()) {
                line.setLength(0);
                for (int e : sequence.events()) {
                    line.append(e).append(" -1 ");
                }
                line.append("-2\n");
                digest.update(line.toString().getBytes(java.nio.charset.StandardCharsets.US_ASCII));
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
