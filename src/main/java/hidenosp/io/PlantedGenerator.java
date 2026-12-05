// SPDX-License-Identifier: MIT
package hidenosp.io;

import hidenosp.core.EventSequence;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.SplittableRandom;
import java.util.regex.Matcher;

/**
 * Synthetic databases with a planted repetition level: the same background and the same planted patterns in the same
 * sequences, with only the number of occurrences per sequence changed.
 *
 * <p>The background is {@link ZipfGenerator} with the given (N, L, |I|, s) and {@link DatasetReader#SYNTHETIC_SEED}, so
 * it is the same database at every level. K patterns of three distinct items are drawn from the items of Zipf rank in
 * [|I|/4, 3|I|/4) (rare enough that the background almost never forms them, common enough to be ordinary items), and
 * pattern k is planted in a fixed set of round(f N) sequences, disjoint across patterns. Both draws depend on the seed
 * only, not on c. In each of its sequences a pattern is written c times, as three consecutive events (gap 0, so the
 * occurrence satisfies every [0, g+]), one occurrence in each of c equal segments of the sequence. The segments are
 * disjoint, so the c occurrences are non-overlapping, and a sequence holds exactly c copies of the first item of the
 * pattern from the planting: sup_seq of a planted pattern is f N and sup_NO is c f N, up to background occurrences, so its
 * repetition ratio 1 - sup_seq / sup_NO is 1 - 1/c. The written events overwrite background events, so the background
 * patterns change a little with c; the analysis measures sup_seq and sup_NO on the generated data and does not assume
 * them.
 *
 * <p>Name: planted-N{N}-L{L}-I{items}-s{exponent}-K{patterns}-f{fraction}-c{copies}, e.g.
 * planted-N2000-L60-I200-s1.0-K10-f0.03-c3.
 */
public final class PlantedGenerator {

    static final java.util.regex.Pattern NAME = java.util.regex.Pattern.compile(
            "planted-N(\\d+)-L(\\d+)-I(\\d+)-s(\\d+(?:\\.\\d+)?)-K(\\d+)-f(0?\\.\\d+)-c(\\d+)");

    /** The generator parameters of a name. */
    public record Spec(int sequences, int length, int items, double exponent, int patterns, double fraction,
                       int copies) {
        int perPattern() {
            return (int) Math.round(fraction * sequences);
        }
    }

    private PlantedGenerator() {
    }

    /** The parameters of a name, or null when the name is not a planted dataset. */
    public static Spec parse(String name) {
        Matcher m = NAME.matcher(name);
        if (!m.matches()) {
            return null;
        }
        return new Spec(Integer.parseInt(m.group(1)), Integer.parseInt(m.group(2)), Integer.parseInt(m.group(3)),
                Double.parseDouble(m.group(4)), Integer.parseInt(m.group(5)), Double.parseDouble(m.group(6)),
                Integer.parseInt(m.group(7)));
    }

    static void validate(Spec spec) {
        if (spec.items() < 12) {
            throw new IllegalArgumentException("need at least 12 items so that the middle ranks hold three distinct "
                    + "items, got " + spec.items());
        }
        if (spec.copies() < 1 || spec.length() / spec.copies() < 3) {
            throw new IllegalArgumentException("need c >= 1 and L / c >= 3 so that each copy has a segment of its own;"
                    + " got L = " + spec.length() + ", c = " + spec.copies());
        }
        int m = spec.perPattern();
        if (m < 1 || (long) m * spec.patterns() > spec.sequences()) {
            throw new IllegalArgumentException("need 1 <= round(f N) and K round(f N) <= N; got round(f N) = " + m
                    + ", K = " + spec.patterns() + ", N = " + spec.sequences());
        }
    }

    /** The K planted patterns, the same at every c. */
    public static List<Pattern> patterns(Spec spec) {
        validate(spec);
        SplittableRandom random = new SplittableRandom(DatasetReader.SYNTHETIC_SEED + 1);
        int from = spec.items() / 4;
        int width = 3 * spec.items() / 4 - from;
        List<Pattern> out = new ArrayList<>();
        Set<Pattern> seen = new HashSet<>();
        while (out.size() < spec.patterns()) {
            int a = from + random.nextInt(width);
            int b = from + random.nextInt(width);
            int c = from + random.nextInt(width);
            if (a == b || b == c || a == c) {
                continue;
            }
            Pattern p = new Pattern(a, b, c);
            if (seen.add(p)) {
                out.add(p);
            }
        }
        return out;
    }

    /** support[k]: the sequences pattern k is planted in, the same at every c. */
    static int[][] supports(Spec spec) {
        int n = spec.sequences();
        int[] order = new int[n];
        for (int i = 0; i < n; i++) {
            order[i] = i;
        }
        SplittableRandom random = new SplittableRandom(DatasetReader.SYNTHETIC_SEED + 2);
        for (int i = n - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            int t = order[i];
            order[i] = order[j];
            order[j] = t;
        }
        int m = spec.perPattern();
        int[][] out = new int[spec.patterns()][m];
        for (int k = 0; k < spec.patterns(); k++) {
            System.arraycopy(order, k * m, out[k], 0, m);
        }
        return out;
    }

    public static SequenceDatabase generate(Spec spec) {
        validate(spec);
        SequenceDatabase background = ZipfGenerator.generate(spec.sequences(), spec.length(), spec.items(),
                spec.exponent(), DatasetReader.SYNTHETIC_SEED);
        List<int[]> events = new ArrayList<>(spec.sequences());
        for (EventSequence s : background.sequences()) {
            events.add(s.events().clone());
        }
        List<Pattern> planted = patterns(spec);
        int[][] support = supports(spec);
        int c = spec.copies();
        int segment = spec.length() / c;
        SplittableRandom random = new SplittableRandom(DatasetReader.SYNTHETIC_SEED + 3 + 1_000_003L * c);
        for (int k = 0; k < planted.size(); k++) {
            int[] items = planted.get(k).items();
            for (int q : support[k]) {
                int[] e = events.get(q);
                for (int j = 0; j < c; j++) {
                    int start = j * segment + random.nextInt(segment - items.length + 1);
                    System.arraycopy(items, 0, e, start, items.length);
                }
            }
        }
        List<EventSequence> out = new ArrayList<>(spec.sequences());
        for (int q = 0; q < events.size(); q++) {
            out.add(new EventSequence(background.sequences().get(q).id(), events.get(q)));
        }
        return new SequenceDatabase(out);
    }
}
