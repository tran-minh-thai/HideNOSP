// SPDX-License-Identifier: MIT
package hidenosp.exp;

import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.baseline.HidingMethod;
import hidenosp.hide.AdaptiveCutHide;
import hidenosp.hide.CutHide;
import hidenosp.hide.HideProblem;
import hidenosp.hide.Sanitization;
import hidenosp.io.CsvWriter;
import hidenosp.io.DatasetReader;
import hidenosp.io.ResultSink;
import hidenosp.metrics.FrequentPatterns;
import hidenosp.metrics.Metrics;
import hidenosp.util.Cli;
import hidenosp.util.Deadline;
import hidenosp.util.MemoryProbe;
import hidenosp.util.PhaseClock;

import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryType;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * SC6STEPS: where the running time of a method goes, and its peak heap, on the sets of SC6 (the first set drawn in
 * each stratum).
 *
 * <p>Per cell, F_sigma(D) is mined once, timed, with the peak heap of the mining. Then for each kept set and each
 * method: one warm-up run (discarded), then {@code repeats} instrumented runs. In an instrumented run the time of each
 * named step of the method is measured inside the run ({@link PhaseClock}, exclusive time: a step nested in another
 * is not counted twice), so the steps of one row come from one run, never from subtracting two runs. The steps of
 * CUT-HIDE: {@code weights} (position weights from B_eps), {@code exact-curve} (the exact program in every sequence,
 * stage i), {@code allocate} (the allocation across sequences, stage ii), {@code index} (the Nettree indices of the
 * adaptive stage and of the rule for several patterns), {@code adaptive-weights}, {@code lost-evaluation} (Lost of
 * the candidates of the adaptive stage), {@code local-search} (stage iii), {@code multi-pattern-greedy} (the rule for
 * several patterns), {@code per-sequence-minimum} (under HIDE-SEQ with r = 1 and several patterns: listing the
 * occurrences of a sequence and searching its set of masks of least size; the greedy rule run beside a search that
 * stopped at its limit stays in {@code multi-pattern-greedy}), {@code band-index} (under HIDE-SEQ with several
 * patterns: the band patterns added to the index of a sequence that needs a mask; {@code index} is then the filter
 * and the sensitive patterns, {@code weights} the position weights read off the index), {@code verify} (the support
 * check on the output). {@code other} is the time of the run outside
 * every named step, building the method included. A baseline has no named step: its whole time is {@code other}.
 *
 * <p>Peak heap: before each instrumented run a full collection is requested and the heap in use is read
 * ({@code heap_before_mb}); during the run the heap in use is sampled every 5 ms ({@code peak_heap_sampled_mb}, a lower
 * bound of the true peak) and the peaks of the heap pools are reset before and read after
 * ({@code peak_heap_pools_mb}, the sum of the pool peaks, an upper bound since pools peak at different moments).
 * The rows go to results/: they depend on the machine.
 */
public final class Sc6Steps implements Scenario {

    static final String DEFAULT_METHODS =
            "cut-hide,cut-hide-rw,cut-hide-rw-ls,hha,dbsh,sbsh-r1,sbsh-rmax";

    @Override
    public String id() {
        return "SC6STEPS";
    }

    @Override
    public String title() {
        return "running time per step of each method and its peak heap, one set per stratum";
    }

    @Override
    public String[] options() {
        return new String[] {"dataset", "format", "gmin", "gmax", "sigma", "maxPatternLength", "epsilon",
            "setsPerStratum", "sensitiveSize", "seed", "patternKind", "methods", "timeLimit", "repeats", "closure", "r",
            "weights"};
    }

    /** The heap pools whose peaks are summed. */
    private static List<MemoryPoolMXBean> heapPools() {
        List<MemoryPoolMXBean> out = new ArrayList<>();
        for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
            if (pool.getType() == MemoryType.HEAP) {
                out.add(pool);
            }
        }
        return out;
    }

    private static long heapInUseAfterCollection() {
        for (int k = 0; k < 2; k++) {
            System.gc();
        }
        return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
    }

    /** One instrumented run: the steps in nanoseconds, the total, the three heap readings, the output. */
    record Run(Map<String, Long> steps, long totalNanos, long heapBefore, long peakSampled, long peakPools,
               Sanitization output) {
    }

    static <T extends Sanitization> Run instrumented(java.util.function.Supplier<T> work) {
        List<MemoryPoolMXBean> pools = heapPools();
        long before = heapInUseAfterCollection();
        for (MemoryPoolMXBean pool : pools) {
            pool.resetPeakUsage();
        }
        Sanitization out;
        Map<String, Long> steps;
        long started;
        long total;
        try (MemoryProbe probe = new MemoryProbe(5)) {
            PhaseClock.start();
            started = System.nanoTime();
            try {
                out = work.get();
            } finally {
                total = System.nanoTime() - started;
                steps = PhaseClock.stop();
            }
            long peakPools = 0;
            for (MemoryPoolMXBean pool : pools) {
                peakPools += pool.getPeakUsage().getUsed();
            }
            return new Run(steps, total, before, Math.max(probe.peakHeapBytes(), before), peakPools, out);
        }
    }

    private static String mb(double bytes) {
        return String.format(Locale.ROOT, "%.1f", bytes / (1024.0 * 1024.0));
    }

    private static String ms(double nanos) {
        return String.format(Locale.ROOT, "%.3f", nanos / 1e6);
    }

    @Override
    public void run(ResultSink sink, Cli options) {
        String dataset = options.get("dataset", "");
        if (dataset.isEmpty()) {
            throw new IllegalArgumentException("--dataset is required");
        }
        DatasetReader.Format format = DatasetReader.Format
                .valueOf(options.get("format", "PLAIN").toUpperCase(Locale.ROOT));
        SequenceDatabase database = DatasetReader.read(Paths.get(dataset), format).database();
        measure(sink, id(), options, database, dataset, options.getInt("sigma", 20), new String[0]);
    }

    /** The reference weight computation of a CUT-HIDE method; any other method is returned as it is. */
    static HidingMethod weightsInEverySequence(HidingMethod method) {
        if (method instanceof CutHide cutHide) {
            return cutHide.withWeightsInEverySequence();
        }
        if (method instanceof AdaptiveCutHide adaptive) {
            return adaptive.withSeparateWeightPass();
        }
        return method;
    }

    /**
     * The measurement of one cell on a database already in memory: the dataset column carries {@code label}, the
     * threshold is {@code sigma}, {@code extra} lines go to the header. SC6SYN calls it on generated data.
     */
    static void measure(ResultSink sink, String id, Cli options, SequenceDatabase database, String dataset,
                        int sigma, String[] extra) {
        FrequentPatterns.Closure closureRule = FrequentPatterns.Closure.parse(options.get("closure", "necessary"));
        GapConstraint gap = new GapConstraint(options.getInt("gmin", 0), options.getInt("gmax", 3));
        int maxPatternLength = options.getInt("maxPatternLength", 4);
        double epsilon = options.getDouble("epsilon", 0.5);
        int perStratum = options.getInt("setsPerStratum", 4);
        int sensitiveSize = options.getInt("sensitiveSize", 1);
        long seed = options.getLong("seed", 2026);
        String patternKind = options.get("patternKind", "distinct");
        String[] methods = options.get("methods", DEFAULT_METHODS).split(",");
        double timeLimit = options.getDouble("timeLimit", 1800);
        int repeats = options.getInt("repeats", 3);
        // --weights=holders (default): CUT-HIDE computes position weights only in the sequences that hold the sensitive
        // pattern, and the adaptive weight reads those of iteration 0 off its own index. --weights=every: the reference
        // that computes them in every sequence in a pass of their own. Masks and Lost are the same; only the time differs.
        String weights = options.get("weights", "holders");
        if (!weights.equals("holders") && !weights.equals("every")) {
            throw new IllegalArgumentException("--weights is holders or every, got " + weights);
        }
        boolean everySequence = weights.equals("every");
        // --r=k: HIDE-SEQ with at most k - 1 occurrences per sequence (the methods of Zhao2025 need r = 1); absent: HIDE-DB.
        int perSequence = options.getInt("r", 0);
        HideProblem.Mode mode = perSequence > 0 ? HideProblem.Mode.HIDE_SEQ : HideProblem.Mode.HIDE_DB;
        if (repeats < 1) {
            throw new IllegalArgumentException("--repeats must be at least 1");
        }
        String[] header = {"dataset", "shape", "gap", "sigma", "pattern_kind", "sensitive_size", "sensitive_set",
            "stratum", "method_key", "repetition", "step", "wall_ms", "total_ms", "heap_before_mb",
            "peak_heap_sampled_mb", "peak_heap_pools_mb", "mask_count", "lost", "status"};
        // The mining: one warm-up, then instrumented runs like the methods.
        FrequentPatterns.mine(database, gap, maxPatternLength, sigma);
        Map<Pattern, Long> frequent = null;
        List<Run> miningRuns = new ArrayList<>();
        for (int k = 0; k < repeats; k++) {
            final Map<Pattern, Long>[] holder = new Map[1];
            Run r = instrumented(() -> {
                holder[0] = FrequentPatterns.mine(database, gap, maxPatternLength, sigma);
                return null;
            });
            frequent = holder[0];
            miningRuns.add(r);
        }
        Metrics.Context full = Metrics.Context.withFrequent(database, gap, maxPatternLength, sigma, frequent);
        SensitiveSampling.Result sampling = SensitiveSampling.draw(frequent, sensitiveSize, perStratum, seed,
                patternKind.equals("repeated"));
        System.out.println(sampling.describe());
        Map<Integer, SensitiveSampling.Draw> firstOfStratum = new LinkedHashMap<>();
        for (SensitiveSampling.Draw draw : sampling.draws()) {
            firstOfStratum.putIfAbsent(draw.percentile(), draw);
        }
        String shape = database.size() + " sequences, " + database.totalLength() + " events";
        List<String> lines = new ArrayList<>(List.of("options " + options.all(), sampling.describe(),
            "sets: the first set drawn in each stratum (" + firstOfStratum.size() + " of " + sampling.draws().size()
                    + ")", "closure " + closureRule.label(),
            "heap: sampled every 5 ms (lower bound) and sum of the pool peaks (upper bound); "
                    + heapPools().size() + " heap pools",
            "mode " + mode + (perSequence > 0 ? ", r = " + perSequence : "")));
        lines.addAll(List.of(extra));
        String[] provenance = lines.toArray(new String[0]);
        final Map<Pattern, Long> mined = frequent;
        try (CsvWriter writer = sink.open(ResultSink.Kind.TIMED, id, header, provenance)) {
            for (int k = 0; k < miningRuns.size(); k++) {
                Run r = miningRuns.get(k);
                writer.writeRow(dataset, shape, gap.toString(), Integer.toString(sigma), patternKind,
                        Integer.toString(sensitiveSize), "", "", "mine-frequent", Integer.toString(k + 1), "total",
                        ms(r.totalNanos()), ms(r.totalNanos()), mb(r.heapBefore()), mb(r.peakSampled()),
                        mb(r.peakPools()), "", "", "");
            }
            System.out.printf("mining F_sigma(D): %d patterns, %.1f ms%n", mined.size(),
                    miningRuns.get(miningRuns.size() - 1).totalNanos() / 1e6);
            for (SensitiveSampling.Draw draw : firstOfStratum.values()) {
                List<Pattern> sensitive = draw.patterns();
                HideProblem problem = new HideProblem(database, sensitive, gap, mode,
                        perSequence > 0 ? perSequence : sigma, epsilon, maxPatternLength, sigma).withClosure(closureRule);
                String stratum = "p" + draw.percentile();
                for (String raw : methods) {
                    String key = raw.trim().toLowerCase(Locale.ROOT);
                    java.util.function.Supplier<Sanitization> work = () -> Deadline.within(timeLimit, () -> {
                        Metrics.Context context = Metrics.Context.withFrequent(database, gap, maxPatternLength,
                                sigma, mined);
                        HidingMethod method = Sc3MainComparison.create(key, problem, mined, sigma, epsilon, seed,
                                context);
                        return (everySequence ? weightsInEverySequence(method) : method).run(problem);
                    });
                    String status = "";
                    List<Run> runs = new ArrayList<>();
                    try {
                        work.get();
                        for (int k = 0; k < repeats; k++) {
                            runs.add(instrumented(work));
                        }
                    } catch (Deadline.Exceeded e) {
                        status = "OT";
                    } catch (OutOfMemoryError e) {
                        status = "OOM";
                    } catch (RuntimeException e) {
                        status = "method failed: " + String.valueOf(e.getMessage()).replace(',', ';');
                    }
                    if (runs.isEmpty()) {
                        writer.writeRow(dataset, shape, gap.toString(), Integer.toString(sigma), patternKind,
                                Integer.toString(sensitiveSize), sensitive.toString(), stratum, key, "", "", "", "",
                                "", "", "", "", "", status);
                        System.out.printf("%s %-28s %s%n", stratum, key, status);
                        continue;
                    }
                    Metrics.Row measured = full.evaluateMasking(problem, runs.get(runs.size() - 1).output());
                    for (int k = 0; k < runs.size(); k++) {
                        Run r = runs.get(k);
                        long named = 0;
                        List<Map.Entry<String, Long>> steps = new ArrayList<>(r.steps().entrySet());
                        for (Map.Entry<String, Long> e : steps) {
                            named += e.getValue();
                        }
                        steps.add(Map.entry("other", r.totalNanos() - named));
                        for (Map.Entry<String, Long> e : steps) {
                            writer.writeRow(dataset, shape, gap.toString(), Integer.toString(sigma), patternKind,
                                    Integer.toString(sensitiveSize), sensitive.toString(), stratum, key,
                                    Integer.toString(k + 1), e.getKey(), ms(e.getValue()), ms(r.totalNanos()),
                                    mb(r.heapBefore()), mb(r.peakSampled()), mb(r.peakPools()),
                                    Integer.toString(measured.maskCount()), Integer.toString(measured.lost()),
                                    measured.hidingFailure() > 0 ? "does not hide" : status);
                        }
                    }
                    Run last = runs.get(runs.size() - 1);
                    System.out.printf("%s %-28s %10.1f ms  peak heap %s MB (sampled) %s MB (pools)  steps %s%n",
                            stratum, key, last.totalNanos() / 1e6, mb(last.peakSampled()), mb(last.peakPools()),
                            last.steps().keySet());
                }
            }
            writer.complete();
        }
    }
}
