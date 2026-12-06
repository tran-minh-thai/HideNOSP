// SPDX-License-Identifier: MIT
package hidenosp.exp;

import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.io.CsvWriter;
import hidenosp.io.ResultSink;
import hidenosp.io.ZipfGenerator;
import hidenosp.metrics.FrequentPatterns;
import hidenosp.util.Cli;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * SC6SYN: running time per step and peak heap (as SC6STEPS) on synthetic data from {@link ZipfGenerator}, one cell per
 * point of the scaling sweep.
 *
 * <p>Parameters: --sequences N, --length L, --items |I|, --zipf s, --gmax g+ (g- = 0), --sensitiveSize |H|, the seed.
 * The threshold follows the sigma rule of the protocol for the replication datasets: the smallest multiple of 100 with
 * |F_sigma| at most 700, found by searching over the multiples of 100 (|F_sigma| does not grow with sigma); the rule
 * holds when that |F_sigma| is also at least 50, and the data file says whether it holds. Choosing sigma and
 * profiling the data are outside every clock.
 *
 * <p>Besides the timed file, an invariant file SC6SYNDATA_<stamp>.csv records the configuration: the SHA-256 of the
 * generated data, sigma, |F_sigma|, whether the rule holds, the sizes of the two pools of sensitive candidates (patterns
 * of length 2 to 4 without and with a repeated item) and the median repetition ratio rho_rep = 1 - sup_seq / sup_NO over
 * each pool.
 */
public final class Sc6Synthetic implements Scenario {

    static final int MIN_F = 50;
    static final int MAX_F = 700;

    @Override
    public String id() {
        return "SC6SYN";
    }

    @Override
    public String title() {
        return "running time per step and peak heap on Zipf synthetic data, one point of the scaling sweep";
    }

    @Override
    public String[] options() {
        return new String[] {"sequences", "length", "items", "zipf", "gmax", "maxPatternLength", "epsilon",
            "setsPerStratum", "sensitiveSize", "seed", "patternKind", "methods", "timeLimit", "repeats", "closure",
            "weights"};
    }

    /**
     * The smallest multiple of 100 whose |F_sigma| is at most {@code maxF}; {@code frequent[0]} receives its F. The search
     * starts from the largest power-of-two multiple of 100 not above the number of events and halves while |F_sigma|
     * stays at most maxF, so that the mining at a low threshold (many patterns, slow) is done at most a few times; then
     * it bisects between the last threshold above maxF and the first one at or below it.
     */
    static int sigmaByRule(SequenceDatabase database, GapConstraint gap, int maxLength, int maxF,
                           Map<Pattern, Long>[] frequent) {
        long events = Math.max(100, database.totalLength());
        int hi = Integer.highestOneBit((int) Math.min(Integer.MAX_VALUE / 100, events / 100));
        Map<Pattern, Long> atHi = FrequentPatterns.mine(database, gap, maxLength, 100L * hi);
        if (atHi.size() > maxF) {
            throw new IllegalStateException("|F_sigma| = " + atHi.size() + " > " + maxF + " even at sigma = " + 100L * hi);
        }
        int lo = 0;          // |F| > maxF at 100 * lo, or lo = 0
        while (hi > 1) {
            Map<Pattern, Long> f = FrequentPatterns.mine(database, gap, maxLength, 100L * (hi / 2));
            if (f.size() > maxF) {
                lo = hi / 2;
                break;
            }
            hi /= 2;
            atHi = f;
        }
        while (hi - lo > 1) {
            int mid = (lo + hi) >>> 1;
            Map<Pattern, Long> f = FrequentPatterns.mine(database, gap, maxLength, 100L * mid);
            if (f.size() <= maxF) {
                hi = mid;
                atHi = f;
            } else {
                lo = mid;
            }
        }
        frequent[0] = atHi;
        return 100 * hi;
    }

    /** The median of rho_rep = 1 - sup_seq / sup_NO over the patterns, or NaN for none. */
    static double medianRepetition(List<Pattern> patterns, SequenceDatabase database, GapConstraint gap) {
        List<Double> values = new ArrayList<>();
        for (Pattern p : patterns) {
            long no = 0;
            long seq = 0;
            for (int f : SupportNO.perSequence(p, database, gap)) {
                no += f;
                seq += f > 0 ? 1 : 0;
            }
            if (no > 0) {
                values.add(1.0 - (double) seq / no);
            }
        }
        if (values.isEmpty()) {
            return Double.NaN;
        }
        Collections.sort(values);
        int n = values.size();
        return n % 2 == 1 ? values.get(n / 2) : (values.get(n / 2 - 1) + values.get(n / 2)) / 2;
    }

    @Override
    public void run(ResultSink sink, Cli options) {
        int sequences = options.getInt("sequences", 10000);
        int length = options.getInt("length", 50);
        int items = options.getInt("items", 50);
        double zipf = options.getDouble("zipf", 1.0);
        long seed = options.getLong("seed", 2026);
        int maxPatternLength = options.getInt("maxPatternLength", 4);
        GapConstraint gap = new GapConstraint(0, options.getInt("gmax", 2));
        SequenceDatabase database = ZipfGenerator.generate(sequences, length, items, zipf, seed);
        String digest = ZipfGenerator.sha256(database);
        String label = String.format(Locale.ROOT, "zipf N=%d L=%d I=%d s=%s", sequences, length, items,
                Double.toString(zipf));
        @SuppressWarnings("unchecked")
        Map<Pattern, Long>[] holder = new Map[1];
        int sigma = sigmaByRule(database, gap, maxPatternLength, MAX_F, holder);
        Map<Pattern, Long> frequent = holder[0];
        boolean ruleHolds = frequent.size() >= MIN_F;
        List<Pattern> distinct = SensitiveSampling.pool(frequent);
        List<Pattern> repeated = SensitiveSampling.repeatedPool(frequent);
        double rhoDistinct = medianRepetition(distinct, database, gap);
        double rhoRepeated = medianRepetition(repeated, database, gap);
        String[] header = {"dataset", "sequences", "length", "items", "zipf", "gap", "data_sha256", "sigma",
            "frequent", "rule_holds", "pool_distinct", "pool_repeated", "rho_rep_median_distinct",
            "rho_rep_median_repeated"};
        String[] lines = {"options " + options.all(), "sigma rule: the smallest multiple of 100 with |F_sigma| <= "
                + MAX_F + "; the rule holds when |F_sigma| >= " + MIN_F};
        try (CsvWriter writer = sink.open(ResultSink.Kind.INVARIANT, id() + "DATA", header, lines)) {
            writer.writeRow(label, Integer.toString(sequences), Integer.toString(length), Integer.toString(items),
                    Double.toString(zipf), gap.toString(), digest, Integer.toString(sigma),
                    Integer.toString(frequent.size()), Boolean.toString(ruleHolds), Integer.toString(distinct.size()),
                    Integer.toString(repeated.size()), String.format(Locale.ROOT, "%.6f", rhoDistinct),
                    String.format(Locale.ROOT, "%.6f", rhoRepeated));
            writer.complete();
        }
        System.out.printf("%s gap %s: sigma %d, |F_sigma| %d (rule %s), pools %d / %d, median rho_rep %.4f / %.4f%n",
                label, gap, sigma, frequent.size(), ruleHolds ? "holds" : "NOT met", distinct.size(), repeated.size(),
                rhoDistinct, rhoRepeated);
        Sc6Steps.measure(sink, id(), options, database, label, sigma, new String[] {
            "data: " + label + ", seed " + seed + ", sha256 " + digest, "sigma " + sigma + " by the rule ("
                    + (ruleHolds ? "holds" : "not met: |F_sigma| " + frequent.size() + " < " + MIN_F) + ")"});
    }
}
