// SPDX-License-Identifier: MIT
package hidenosp.exp;

import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.hide.HideProblem;
import hidenosp.hide.Sanitization;
import hidenosp.metrics.FrequentPatterns;
import hidenosp.metrics.Metrics;
import hidenosp.io.CsvWriter;
import hidenosp.io.ResultSink;
import hidenosp.util.Cli;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * The sensitive patterns that contain a listed item, hidden under HIDE-SEQ: every sequence must hold each of them
 * fewer than r times (preregistration section 41). One row per method and pattern gives the largest support of the
 * pattern in one sequence and the number of sequences at or above r, before and after, next to the masks and Lost of
 * the method. The set is that of {@link Sc9Exposure} with the same items, so sigma only defines F_sigma(D) here.
 */
public final class Sc9PerUserLimit implements Scenario {

    @Override
    public String id() {
        return "EXPOSESEQ";
    }

    @Override
    public String title() {
        return "patterns with a listed item under HIDE-SEQ: the largest support in one sequence before and after";
    }

    @Override
    public String[] options() {
        return new String[] {"dataset", "format", "gmin", "gmax", "sigma", "r", "maxPatternLength", "epsilon", "seed",
                "methods", "sensitiveItems", "closure"};
    }

    /** {the largest support of p in one sequence, the number of sequences at or above r}. */
    static int[] perSequence(Pattern p, SequenceDatabase database, GapConstraint gap, int r) {
        int most = 0;
        int reached = 0;
        for (int support : SupportNO.perSequence(p, database, gap)) {
            most = Math.max(most, support);
            reached += support >= r ? 1 : 0;
        }
        return new int[] {most, reached};
    }

    @Override
    public void run(ResultSink sink, Cli options) {
        GapConstraint gap = new GapConstraint(options.getInt("gmin", 0), options.getInt("gmax", 1));
        int sigma = options.getInt("sigma", 400);
        int r = options.getInt("r", 0);
        if (r < 1) {
            throw new IllegalArgumentException("HIDE-SEQ needs the per-sequence limit --r, at least 1");
        }
        if (options.get("sensitiveItems", "").isEmpty()) {
            throw new IllegalArgumentException("--sensitiveItems names the items whose patterns are hidden");
        }
        int maxPatternLength = options.getInt("maxPatternLength", 3);
        double epsilon = options.getDouble("epsilon", 0.5);
        long seed = options.getLong("seed", 2026);
        FrequentPatterns.Closure closure = FrequentPatterns.Closure.parse(options.get("closure", "necessary"));
        SequenceDatabase database = Sc3MainComparison.load(options, seed);
        Metrics.Context context = Metrics.Context.of(database, gap, maxPatternLength, sigma);
        Map<Pattern, Long> frequent = context.frequent();
        List<List<Pattern>> sets = Sc9Exposure.sets(options, frequent, new ArrayList<>());
        if (sets.isEmpty()) {
            throw new IllegalStateException("no frequent pattern contains one of the items");
        }
        List<Pattern> sensitive = sets.get(0);
        HideProblem problem = new HideProblem(database, sensitive, gap, HideProblem.Mode.HIDE_SEQ, r, epsilon,
                maxPatternLength, sigma).withClosure(closure);
        String[] header = {"dataset", "gap", "sigma", "r", "sensitive_set", "method_key", "pattern", "max_before",
                "sequences_at_r_before", "max_after", "sequences_at_r_after", "mask_count", "lost",
                "nonsensitive_before"};
        try (CsvWriter writer = sink.open(ResultSink.Kind.INVARIANT, id(), header, new String[] {
                "options " + options.all(), "closure " + closure.label(), "mode HIDE_SEQ r=" + r})) {
            for (String raw : options.get("methods", "cut-hide,hha,dbsh").split(",")) {
                String name = raw.trim().toLowerCase(Locale.ROOT);
                Sanitization result = Sc3MainComparison.create(name, problem, frequent, sigma, epsilon, seed, context)
                        .run(problem);
                SequenceDatabase after = result.sanitized();
                Metrics.Row row = context.evaluateMasking(problem, result);
                for (Pattern p : sensitive) {
                    int[] was = perSequence(p, database, gap, r);
                    int[] is = perSequence(p, after, gap, r);
                    if (is[1] != 0) {
                        throw new IllegalStateException(name + " leaves " + p + " at r = " + r + " in " + is[1]
                                + " sequences");
                    }
                    writer.writeRow(Sc3MainComparison.describe(options), gap.toString(), Integer.toString(sigma),
                            Integer.toString(r), sensitive.toString(), name, p.toString(), Integer.toString(was[0]),
                            Integer.toString(was[1]), Integer.toString(is[0]), Integer.toString(is[1]),
                            Integer.toString(result.maskCount()), Integer.toString(row.lost()),
                            Integer.toString(row.nonSensitiveBefore()));
                }
                System.out.printf("%-10s |R| %d  Lost %d of %d%n", name, result.maskCount(), row.lost(),
                        row.nonSensitiveBefore());
            }
            writer.complete();
        }
    }
}
