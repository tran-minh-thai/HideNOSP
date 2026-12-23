// SPDX-License-Identifier: MIT
package hidenosp.exp;

import hidenosp.baseline.HidingMethod;
import hidenosp.baseline.IlpExact;
import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.hide.HideProblem;
import hidenosp.hide.Sanitization;
import hidenosp.io.CsvWriter;
import hidenosp.io.DatasetReader;
import hidenosp.io.ResultSink;
import hidenosp.metrics.FrequentPatterns;
import hidenosp.metrics.Metrics;
import hidenosp.util.Cli;
import hidenosp.util.Deadline;

import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.StringJoiner;
import java.util.TreeMap;

/**
 * ILPINST: small instances cut from real data, written out for the integer program of {@code tools/ilp_gap.py},
 * with what every method and (when asked) the exhaustive search find on them.
 *
 * <p>The instances are those of SC3LOST, generalised in two directions. The window length ({@code --window}) and the
 * number of windows ({@code --carrying} windows with an occurrence, {@code --without} windows without) are options; and
 * the sensitive set may hold several patterns ({@code --sensitiveSize}). Each of these options takes a list, so one run
 * mines F_sigma(D) once for the whole grid: every size, then every window length, then every (carrying, without) pair
 * taken position by position. With one pattern the windows are cut by
 * {@link Sc3LostOptimum#cut}, so an instance with the options of SC3LOST is the SC3LOST instance itself. With several,
 * {@link #cutAny} cuts them the same way, a window "carrying" when one of the patterns occurs in it; the threshold of the
 * instance is sigma_I = max(2, min over the patterns present of sup_NO(P, I) - drop + 1): a pattern whose support is
 * below sigma_I is already hidden, and the instance is kept when at least two patterns reach sigma_I. Under HIDE-SEQ ({@code --mode=seq}) the hiding constraint is sup_NO(P, S) &lt; r in every window,
 * for every r of {@code --rs}, as in SC4LOST; sigma_I then only defines F_sigma_I(I).
 *
 * <p>Two files. ILPINST: one row per instance, with the windows, the sensitive patterns, the watched patterns (F of the
 * instance minus the closure of the sensitive set, the patterns Lost counts) with their supports, and the exhaustive
 * result ({@link IlpExact#solveExactly}: |R|* and the least Lost among the minimum hiding sets) or why it was not run.
 * ILPINSTM: one row per instance and method, with the method's masks, |R| and Lost by the evaluator of SC3.
 *
 * <p>The exhaustive search has no bound on its running time other than its size limits, and on some instances that
 * pass them it does not end in a day. {@code --exactTimeLimit} (seconds, 0 for none, the default) stops it on one
 * instance after that much wall-clock time, through the checks of {@link Deadline}; the instance keeps its row, with
 * the exact columns empty and exact_status naming the limit, and the methods still run on it.
 *
 * <p>Encodings, chosen so that no cell holds a comma: a window is its items separated by spaces, windows are separated
 * by {@code |}; patterns likewise with {@code ;} between patterns; supports separated by {@code ;}; masks are
 * {@code window:position} pairs separated by spaces.
 */
public final class IlpInstances implements Scenario {

    static final String DEFAULT_METHODS = "cut-hide,cut-hide-rw,cut-hide-rw-ls,hha,dbsh,sbsh-r1,sbsh-rmax";

    @Override
    public String id() {
        return "ILPINST";
    }

    @Override
    public String title() {
        return "small instances cut from real data for the integer program, with every method's result";
    }

    @Override
    public String[] options() {
        return new String[] {"dataset", "format", "gmin", "gmax", "sigma", "maxPatternLength", "epsilon",
            "setsPerStratum", "sensitiveSize", "seed", "patternKind", "window", "carrying", "without", "drops",
            "instanceSeed", "methods", "closure", "mode", "rs", "exact", "exactTimeLimit"};
    }

    /**
     * {@link Sc3LostOptimum#cut} for a set of patterns: a sequence carries when one of them occurs in it, and a window of
     * a carrying sequence is kept among the offsets whose window contains an occurrence of one of them. With one pattern
     * it draws from {@code random} exactly as {@link Sc3LostOptimum#cut} does.
     */
    public static int cutAny(SequenceDatabase database, List<Pattern> patterns, GapConstraint gap, int window,
                             int carrying, int without, Random random, List<EventSequence> out) {
        List<Integer> order = new ArrayList<>();
        for (int s = 0; s < database.size(); s++) {
            order.add(s);
        }
        Collections.shuffle(order, random);
        List<int[]> with = new ArrayList<>();
        List<int[]> other = new ArrayList<>();
        for (int s : order) {
            if (with.size() == carrying && other.size() == without) {
                break;
            }
            EventSequence sequence = database.get(s);
            boolean occurs = occursAny(patterns, sequence, gap);
            if (occurs && with.size() < carrying) {
                int[] events = sequence.events();
                if (events.length <= window) {
                    with.add(events);
                    continue;
                }
                List<Integer> starts = new ArrayList<>();
                for (int o = 0; o + window <= events.length; o++) {
                    int[] part = Arrays.copyOfRange(events, o, o + window);
                    if (occursAny(patterns, new EventSequence(0, part), gap)) {
                        starts.add(o);
                    }
                }
                if (!starts.isEmpty()) {
                    int o = starts.get(random.nextInt(starts.size()));
                    with.add(Arrays.copyOfRange(events, o, o + window));
                }
            } else if (!occurs && other.size() < without) {
                int[] events = sequence.events();
                int o = events.length <= window ? 0 : random.nextInt(events.length - window + 1);
                other.add(Arrays.copyOfRange(events, o, Math.min(events.length, o + window)));
            }
        }
        for (int[] events : with) {
            out.add(new EventSequence(out.size(), events));
        }
        for (int[] events : other) {
            out.add(new EventSequence(out.size(), events));
        }
        return with.size();
    }

    private static boolean occursAny(List<Pattern> patterns, EventSequence sequence, GapConstraint gap) {
        for (Pattern p : patterns) {
            if (SupportNO.of(p, sequence, gap) > 0) {
                return true;
            }
        }
        return false;
    }

    static String windows(SequenceDatabase database) {
        StringJoiner all = new StringJoiner("|");
        for (int s = 0; s < database.size(); s++) {
            StringJoiner one = new StringJoiner(" ");
            for (int e : database.get(s).events()) {
                one.add(Integer.toString(e));
            }
            all.add(one.toString());
        }
        return all.toString();
    }

    static String patterns(List<Pattern> list) {
        StringJoiner all = new StringJoiner(";");
        for (Pattern p : list) {
            StringJoiner one = new StringJoiner(" ");
            for (int item : p.items()) {
                one.add(Integer.toString(item));
            }
            all.add(one.toString());
        }
        return all.toString();
    }

    static String masks(Sanitization sanitization) {
        StringJoiner all = new StringJoiner(" ");
        for (Map.Entry<Integer, Set<Integer>> e : new TreeMap<>(sanitization.masked()).entrySet()) {
            List<Integer> positions = new ArrayList<>(e.getValue());
            Collections.sort(positions);
            for (int p : positions) {
                all.add(e.getKey() + ":" + p);
            }
        }
        return all.toString();
    }

    @Override
    public void run(ResultSink sink, Cli options) {
        FrequentPatterns.Closure closureRule = FrequentPatterns.Closure.parse(options.get("closure", "necessary"));
        String dataset = options.get("dataset", "");
        if (dataset.isEmpty()) {
            throw new IllegalArgumentException("--dataset is required: the instances are cut from real sequences");
        }
        GapConstraint gap = new GapConstraint(options.getInt("gmin", 0), options.getInt("gmax", 3));
        int sigma = options.getInt("sigma", 20);
        int maxPatternLength = options.getInt("maxPatternLength", 4);
        double epsilon = options.getDouble("epsilon", 0.5);
        int perStratum = options.getInt("setsPerStratum", 4);
        int[] sizes = ints(options.get("sensitiveSize", "1"));
        long seed = options.getLong("seed", 2026);
        String patternKind = options.get("patternKind", "distinct");
        if (!patternKind.equals("distinct") && !patternKind.equals("repeated")) {
            throw new IllegalArgumentException("--patternKind is distinct or repeated, got " + patternKind);
        }
        int[] windowLengths = ints(options.get("window", "15"));
        int[] carryingCounts = ints(options.get("carrying", "5"));
        int[] withoutCounts = ints(options.get("without", "5"));
        if (carryingCounts.length != withoutCounts.length) {
            throw new IllegalArgumentException("--carrying and --without must list as many values: they go in pairs");
        }
        int[] drops = Arrays.stream(options.get("drops", "2,3,4").split(","))
                .map(String::trim).mapToInt(Integer::parseInt).toArray();
        String modeText = options.get("mode", "db");
        if (!modeText.equals("db") && !modeText.equals("seq")) {
            throw new IllegalArgumentException("--mode is db or seq, got " + modeText);
        }
        boolean perSequence = modeText.equals("seq");
        HideProblem.Mode mode = perSequence ? HideProblem.Mode.HIDE_SEQ : HideProblem.Mode.HIDE_DB;
        int[] limits = perSequence
                ? Arrays.stream(options.get("rs", "1").split(",")).map(String::trim)
                        .mapToInt(Integer::parseInt).toArray()
                : new int[] {0};
        long instanceSeed = options.getLong("instanceSeed", 20261106L);
        boolean exact = Boolean.parseBoolean(options.get("exact", "false"));
        double exactTimeLimit = options.getDouble("exactTimeLimit", 0);
        if (exactTimeLimit < 0) {
            throw new IllegalArgumentException("--exactTimeLimit is a number of seconds, 0 for none, got " + exactTimeLimit);
        }
        String[] methods = options.get("methods", DEFAULT_METHODS).split(",");
        DatasetReader.Format format = DatasetReader.Format
                .valueOf(options.get("format", "PLAIN").toUpperCase(Locale.ROOT));
        SequenceDatabase database = DatasetReader.read(Paths.get(dataset), format).database();
        Metrics.Context full = Metrics.Context.of(database, gap, maxPatternLength, sigma);
        List<SensitiveSampling.Result> samplings = new ArrayList<>();
        List<String> provenanceLines = new ArrayList<>(List.of("options " + options.all()));
        for (int size : sizes) {
            SensitiveSampling.Result sampling = SensitiveSampling.draw(full.frequent(), size, perStratum, seed,
                    patternKind.equals("repeated"));
            System.out.println(sampling.describe());
            samplings.add(sampling);
            provenanceLines.add(sampling.describe());
        }
        provenanceLines.add("closure " + closureRule.label());
        provenanceLines.add("mode " + mode);
        provenanceLines.add("exact time limit " + (exactTimeLimit > 0 ? exactTimeLimit + " s per instance" : "none"));

        String[] header = {"instance", "dataset", "gap", "sigma", "pattern_kind", "sensitive_size", "sensitive_set",
            "stratum", "window", "carrying", "without", "mode", "drop", "r", "instance_sigma", "carrying_found",
            "status", "windows", "sensitive", "watched", "watched_support", "exact_min_masks", "exact_best_lost",
            "exact_worst_lost", "exact_optimal_sets", "exact_status"};
        String[] methodHeader = {"instance", "method_key", "method", "mask_count", "lost", "masks", "status"};
        String[] provenance = provenanceLines.toArray(new String[0]);
        int instances = 0;
        int written = 0;
        int exactRun = 0;
        int exactStopped = 0;
        double exactLongest = 0;
        try (CsvWriter writer = sink.open(ResultSink.Kind.INVARIANT, id(), header, provenance);
             CsvWriter methodWriter = sink.open(ResultSink.Kind.INVARIANT, id() + "M", methodHeader, provenance)) {
          for (SensitiveSampling.Result sampling : samplings) {
           for (int window : windowLengths) {
            for (int pair = 0; pair < carryingCounts.length; pair++) {
             int carrying = carryingCounts[pair];
             int without = withoutCounts[pair];
             List<SensitiveSampling.Draw> draws = sampling.draws();
             for (int d = 0; d < draws.size(); d++) {
                List<Pattern> sensitive = draws.get(d).patterns();
                Random random = new Random(instanceSeed + 1_000_003L * d);
                List<EventSequence> cut = new ArrayList<>();
                int found = sensitive.size() == 1
                        ? Sc3LostOptimum.cut(database, sensitive.get(0), gap, window, carrying, without, random, cut)
                        : cutAny(database, sensitive, gap, window, carrying, without, random, cut);
                SequenceDatabase instance = new SequenceDatabase(cut);
                long least = Long.MAX_VALUE;
                long[] present = new long[sensitive.size()];
                for (int i = 0; i < sensitive.size(); i++) {
                    present[i] = SupportNO.of(sensitive.get(i), instance, gap);
                    if (present[i] > 0) {
                        least = Math.min(least, present[i]);
                    }
                }
                for (int r : drops) {
                    for (int limit : limits) {
                        String key = Integer.toString(instances++);
                        String[] row = new String[header.length];
                        Arrays.fill(row, "");
                        row[0] = key;
                        row[1] = dataset;
                        row[2] = gap.toString();
                        row[3] = Integer.toString(sigma);
                        row[4] = patternKind;
                        row[5] = Integer.toString(sensitive.size());
                        row[6] = sensitive.toString();
                        row[7] = "p" + draws.get(d).percentile();
                        row[8] = Integer.toString(window);
                        row[9] = Integer.toString(carrying);
                        row[10] = Integer.toString(without);
                        row[11] = modeText;
                        row[12] = Integer.toString(r);
                        row[13] = perSequence ? Integer.toString(limit) : "";
                        row[15] = Integer.toString(found);
                        if (found < carrying) {
                            row[16] = "fewer than " + carrying + " windows with an occurrence";
                            writer.writeRow(row);
                            continue;
                        }
                        // One pattern: sigma_I = sup - drop + 1, as SC3LOST. Several: the same from the least support
                        // present, but at least 2; a pattern below sigma_I is already hidden (masks only lower a
                        // support), and the instance is kept when at least two patterns still have to be hidden.
                        long instanceSigma = sensitive.size() == 1 ? least - r + 1 : Math.max(2, least - r + 1);
                        row[14] = Long.toString(instanceSigma);
                        if (instanceSigma < 2) {
                            row[16] = "threshold of the instance below 2";
                            writer.writeRow(row);
                            continue;
                        }
                        if (sensitive.size() > 1) {
                            int toHide = 0;
                            for (long support : present) {
                                if (support >= instanceSigma) {
                                    toHide++;
                                }
                            }
                            if (toHide < 2) {
                                row[16] = "fewer than two sensitive patterns reach the threshold";
                                writer.writeRow(row);
                                continue;
                            }
                        }
                        int threshold = perSequence ? limit : (int) instanceSigma;
                        if (perSequence && !reachesLimit(instance, sensitive, gap, limit)) {
                            row[16] = "no sequence reaches r";
                            writer.writeRow(row);
                            continue;
                        }
                        HideProblem problem = new HideProblem(instance, sensitive, gap, mode, threshold, epsilon,
                                maxPatternLength, (int) instanceSigma).withClosure(closureRule);
                        Metrics.Context context = Metrics.Context.of(instance, gap, maxPatternLength,
                                (int) instanceSigma);
                        Map<Pattern, Long> frequent = context.frequent();
                        Set<Pattern> closure = problem.closureOf(frequent.keySet());
                        List<Pattern> watched = new ArrayList<>();
                        StringJoiner supports = new StringJoiner(";");
                        for (Map.Entry<Pattern, Long> e : frequent.entrySet()) {
                            if (!closure.contains(e.getKey())) {
                                watched.add(e.getKey());
                                supports.add(Long.toString(e.getValue()));
                            }
                        }
                        row[17] = windows(instance);
                        row[18] = patterns(sensitive);
                        row[19] = patterns(watched);
                        row[20] = supports.toString();
                        if (exact) {
                            long started = System.nanoTime();
                            try {
                                IlpExact.Exact best = Deadline.within(exactTimeLimit,
                                        () -> IlpExact.withSideEffects(problem, frequent).solveExactly(problem));
                                int evaluated = context.evaluateMasking(problem, best.best()).lost();
                                if (evaluated != best.bestLost()) {
                                    row[25] = "check failed: evaluator " + evaluated + ", exact " + best.bestLost();
                                } else {
                                    row[21] = Integer.toString(best.minMasks());
                                    row[22] = Integer.toString(best.bestLost());
                                    row[23] = Integer.toString(best.worstLost());
                                    row[24] = Integer.toString(best.optimalSets());
                                }
                            } catch (Deadline.Exceeded e) {
                                row[25] = "time limit: stopped after " + exactTimeLimit + " s";
                                exactStopped++;
                            } catch (IllegalArgumentException | IllegalStateException e) {
                                row[25] = "refused: " + e.getMessage().replace(',', ';');
                            }
                            exactRun++;
                            exactLongest = Math.max(exactLongest, (System.nanoTime() - started) / 1e9);
                        } else {
                            row[25] = "not run";
                        }
                        writer.writeRow(row);
                        written++;
                        for (String raw : methods) {
                            String name = raw.trim().toLowerCase(Locale.ROOT);
                            HidingMethod method = Sc3MainComparison.create(name, problem, frequent,
                                    (int) instanceSigma, epsilon, seed, context);
                            Sanitization sanitization;
                            try {
                                sanitization = method.run(problem);
                            } catch (RuntimeException e) {
                                methodWriter.writeRow(key, name, method.name(), "", "", "",
                                        "method failed: " + String.valueOf(e.getMessage()).replace(',', ';'));
                                continue;
                            }
                            Metrics.Row measured = context.evaluateMasking(problem, sanitization);
                            methodWriter.writeRow(key, name, method.name(), Integer.toString(measured.maskCount()),
                                    Integer.toString(measured.lost()), masks(sanitization),
                                    measured.hidingFailure() > 0 ? "does not hide" : "");
                        }
                    }
                }
            }
            }
           }
          }
            writer.complete();
            methodWriter.complete();
        }
        System.out.printf("%d instances, %d written with their patterns%n", instances, written);
        if (exact) {
            // Printed, not written: the result tree of this scenario holds no times.
            System.out.printf(Locale.ROOT, "exhaustive search on %d instances, %d stopped at the time limit; longest %.1f s%n",
                    exactRun, exactStopped, exactLongest);
        }
    }

    private static int[] ints(String text) {
        return Arrays.stream(text.split(",")).map(String::trim).mapToInt(Integer::parseInt).toArray();
    }

    private static boolean reachesLimit(SequenceDatabase instance, List<Pattern> sensitive, GapConstraint gap, int r) {
        for (int s = 0; s < instance.size(); s++) {
            for (Pattern p : sensitive) {
                if (SupportNO.of(p, instance.get(s), gap) >= r) {
                    return true;
                }
            }
        }
        return false;
    }
}
