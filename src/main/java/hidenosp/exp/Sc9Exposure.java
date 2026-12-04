// SPDX-License-Identifier: MIT
package hidenosp.exp;

import hidenosp.baseline.HidingMethod;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.hide.HideProblem;
import hidenosp.hide.Sanitization;
import hidenosp.io.CsvWriter;
import hidenosp.io.ResultSink;
import hidenosp.metrics.FrequentPatterns;
import hidenosp.metrics.Metrics;
import hidenosp.util.Cli;
import hidenosp.util.Deadline;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * EXPOSE: what the sequence-hiding methods of the literature leave exposed when supports count non-overlapping
 * occurrences. The methods run as published (keys {@code hha-original}, {@code dbsh-original},
 * {@code sbsh-original-r1}, {@code sbsh-original-rmax}): they count the sequences that contain a pattern and stop once
 * every sensitive pattern is contained in fewer than sigma sequences. Each sensitive pattern is then measured on the
 * released database by its non-overlapping support under the declared gap; it is exposed when that support is still at
 * least sigma. CUT-HIDE runs on the same set for comparison.
 *
 * <p>The sensitive sets are those of SC3 for the same options (same sampling, same seed). With
 * {@code --sensitiveItems=a,b,...} the run instead hides one set: every pattern of F_sigma(D) (lengths up to
 * maxPatternLength) that contains at least one of these items.
 *
 * <p>One row per sensitive set, method and sensitive pattern: the supports before and after, under both counts, whether
 * the method hid the pattern by its own count, and whether the pattern is exposed. The row of method {@code none}
 * carries the supports of the original database, from which the amplification sup_NO / sup_seq is read.
 */
public final class Sc9Exposure implements Scenario {

    static final String DEFAULT_METHODS = "hha-original,dbsh-original,sbsh-original-r1,sbsh-original-rmax";

    @Override
    public String id() {
        return "EXPOSE";
    }

    @Override
    public String title() {
        return "patterns left exposed under non-overlapping support by the published sequence-hiding methods";
    }

    @Override
    public String[] options() {
        List<String> names = new ArrayList<>(List.of(new Sc3MainComparison().options()));
        names.add("sensitiveItems");
        return names.toArray(new String[0]);
    }

    private static long total(Pattern p, SequenceDatabase database, GapConstraint gap) {
        long sum = 0;
        for (int f : SupportNO.perSequence(p, database, gap)) {
            sum += f;
        }
        return sum;
    }

    /** The sets to hide: SC3's draws, or the one set of patterns containing a listed item. */
    static List<List<Pattern>> sets(Cli options, Map<Pattern, Long> frequent, List<String> strata) {
        List<List<Pattern>> out = new ArrayList<>();
        String items = options.get("sensitiveItems", "");
        if (!items.isEmpty()) {
            Set<Integer> wanted = new HashSet<>();
            for (String s : items.split(",")) {
                wanted.add(Integer.parseInt(s.trim()));
            }
            List<Pattern> chosen = new ArrayList<>();
            for (Pattern p : frequent.keySet()) {
                for (int item : p.items()) {
                    if (wanted.contains(item)) {
                        chosen.add(p);
                        break;
                    }
                }
            }
            System.out.printf("sensitive items %s: %d patterns of F_sigma(D) contain one%n", wanted, chosen.size());
            if (!chosen.isEmpty()) {
                out.add(chosen);
                strata.add("items");
            }
            return out;
        }
        SensitiveSampling.Result sampling = SensitiveSampling.draw(frequent, options.getInt("sensitiveSize", 1),
                options.getInt("setsPerStratum", 4), options.getLong("seed", 2026),
                options.get("patternKind", "distinct").equals("repeated"));
        System.out.println(sampling.describe());
        for (SensitiveSampling.Draw d : sampling.draws()) {
            out.add(d.patterns());
            strata.add("p" + d.percentile());
        }
        return out;
    }

    @Override
    public void run(ResultSink sink, Cli options) {
        GapConstraint gap = new GapConstraint(options.getInt("gmin", 0), options.getInt("gmax", 3));
        int sigma = options.getInt("sigma", 20);
        int maxPatternLength = options.getInt("maxPatternLength", 3);
        double epsilon = options.getDouble("epsilon", 0.5);
        long seed = options.getLong("seed", 2026);
        double timeLimit = options.getDouble("timeLimit", 0);
        List<String> methods = List.of(options.get("methods", DEFAULT_METHODS).split(","));
        FrequentPatterns.Closure closure = FrequentPatterns.Closure.parse(options.get("closure", "necessary"));
        SequenceDatabase database = Sc3MainComparison.load(options, seed);
        Metrics.Context context = Metrics.Context.of(database, gap, maxPatternLength, sigma);
        Map<Pattern, Long> frequent = context.frequent();
        List<String> strata = new ArrayList<>();
        List<List<Pattern>> sets = sets(options, frequent, strata);
        if (sets.isEmpty()) {
            throw new IllegalStateException("no sensitive set in this configuration");
        }
        String dataset = Sc3MainComparison.describe(options);
        String[] header = {"dataset", "gap", "sigma", "sensitive_set", "stratum", "method_key", "pattern",
                "sup_no_before", "sup_seq_before", "sup_no_after", "sup_seq_after", "hidden_by_sequence_count",
                "exposed", "mask_count", "status"};
        try (CsvWriter writer = sink.open(ResultSink.Kind.INVARIANT, id(), header,
                new String[] {"options " + options.all(), "closure " + closure.label()})) {
            for (int index = 0; index < sets.size(); index++) {
                List<Pattern> sensitive = sets.get(index);
                HideProblem problem = new HideProblem(database, sensitive, gap, HideProblem.Mode.HIDE_DB, sigma,
                        epsilon, maxPatternLength, sigma).withClosure(closure);
                long[] noBefore = new long[sensitive.size()];
                long[] seqBefore = new long[sensitive.size()];
                for (int k = 0; k < sensitive.size(); k++) {
                    Pattern p = sensitive.get(k);
                    noBefore[k] = total(p, database, gap);
                    seqBefore[k] = Sc3MainComparison.sequenceSupport(p, database, gap);
                    writer.writeRow(dataset, gap.toString(), Integer.toString(sigma), sensitive.toString(),
                            strata.get(index), "none", p.toString(), Long.toString(noBefore[k]),
                            Long.toString(seqBefore[k]), "", "", "", "", "", "");
                }
                for (String raw : methods) {
                    String name = raw.trim().toLowerCase(Locale.ROOT);
                    HidingMethod method = Sc3MainComparison.create(name, problem, frequent, sigma, epsilon, seed,
                            context);
                    Sanitization sanitization = null;
                    String status = "";
                    long started = System.nanoTime();
                    try {
                        sanitization = Deadline.within(timeLimit, () -> method.run(problem));
                    } catch (Deadline.Exceeded e) {
                        status = "OT";
                    } catch (OutOfMemoryError e) {
                        status = "OOM";
                    }
                    int exposed = 0;
                    for (int k = 0; k < sensitive.size(); k++) {
                        Pattern p = sensitive.get(k);
                        if (sanitization == null) {
                            writer.writeRow(dataset, gap.toString(), Integer.toString(sigma), sensitive.toString(),
                                    strata.get(index), name, p.toString(), Long.toString(noBefore[k]),
                                    Long.toString(seqBefore[k]), "", "", "", "", "", status);
                            continue;
                        }
                        SequenceDatabase after = sanitization.sanitized();
                        long no = total(p, after, gap);
                        long seq = Sc3MainComparison.sequenceSupport(p, after, gap);
                        exposed += no >= sigma ? 1 : 0;
                        writer.writeRow(dataset, gap.toString(), Integer.toString(sigma), sensitive.toString(),
                                strata.get(index), name, p.toString(), Long.toString(noBefore[k]),
                                Long.toString(seqBefore[k]), Long.toString(no), Long.toString(seq),
                                seq < sigma ? "1" : "0", no >= sigma ? "1" : "0",
                                Integer.toString(sanitization.maskCount()), status);
                    }
                    System.out.printf("set %d  %-22s %s exposed %d of %d  %.1f s%n", index, name,
                            sanitization == null ? status : "|R| " + sanitization.maskCount(), exposed,
                            sensitive.size(), (System.nanoTime() - started) / 1e9);
                }
            }
            writer.complete();
        }
    }
}
