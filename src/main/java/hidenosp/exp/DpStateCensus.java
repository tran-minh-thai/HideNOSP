// SPDX-License-Identifier: MIT
package hidenosp.exp;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.hide.ExactCurve;
import hidenosp.hide.FrontierDp;
import hidenosp.io.CsvWriter;
import hidenosp.io.DatasetReader;
import hidenosp.io.ResultSink;
import hidenosp.util.Cli;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * DPSTATES: the number of states the exact program holds on real data.
 *
 * <p>Reads a tab-separated list of (dataset, format, gap, pattern) quadruples, the sensitive patterns that
 * CUT-HIDE hid in the stored runs (written by {@code tools/dp_state_patterns.py}). For every quadruple
 * where an exact program applies ({@link ExactCurve#applies}), it solves every sequence of the full
 * dataset in which the pattern has sup_NO &gt; 0 and records the largest number of distinct states held
 * at one position ({@link FrontierDp.Curve#states()}), next to the bound of the program: (g+ + 2)^(m-1)
 * for g- = 0 and a finite g+ shorter than the sequence, 2^(m-1) when g+ is unbounded, and
 * 2^((m-1)(g+ + 1)) for the program of g- &gt; 0. The count depends on the pattern and the sequence only,
 * not on the position weights, so the program runs without weights.
 */
public final class DpStateCensus implements Scenario {

    @Override
    public String id() {
        return "DPSTATES";
    }

    @Override
    public String title() {
        return "largest number of states of the exact program on the sensitive patterns of the stored runs";
    }

    @Override
    public String[] options() {
        return new String[] {"patterns"};
    }

    private record Quad(String dataset, String format, String gap, String pattern) {
    }

    private static GapConstraint parseGap(String text) {
        String[] parts = text.replace("[", "").replace("]", "").split(",");
        int gmin = Integer.parseInt(parts[0].trim());
        String hi = parts[1].trim();
        return hi.equals("inf") ? GapConstraint.unbounded(gmin) : new GapConstraint(gmin, Integer.parseInt(hi));
    }

    private static Pattern parsePattern(String text) {
        String[] parts = text.trim().split("\\s+");
        int[] items = new int[parts.length];
        for (int j = 0; j < items.length; j++) {
            items[j] = Integer.parseInt(parts[j]);
        }
        return new Pattern(items);
    }

    /** The state bound of the program that runs, for the longest sequence of the dataset. */
    static double bound(GapConstraint gap, int m, int longest) {
        if (gap.gmin() == 0) {
            boolean unbounded = gap.isUnbounded() || gap.gmax() >= longest;
            return Math.pow(unbounded ? 2 : gap.gmax() + 2, Math.max(0, m - 1));
        }
        return Math.pow(2, (double) Math.max(0, m - 1) * (gap.gmax() + 1));
    }

    @Override
    public void run(ResultSink sink, Cli options) {
        String file = options.get("patterns", "");
        if (file.isEmpty()) {
            throw new IllegalArgumentException("--patterns=<tsv> is required");
        }
        List<String> lines;
        try {
            lines = Files.readAllLines(Paths.get(file), StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new UncheckedIOException("cannot read " + file, e);
        }
        Map<String, List<Quad>> byDataset = new LinkedHashMap<>();
        for (String line : lines.subList(1, lines.size())) {
            if (line.isBlank()) {
                continue;
            }
            String[] f = line.split("\t");
            Quad q = new Quad(f[0], f[1], f[2], f[3]);
            byDataset.computeIfAbsent(q.dataset() + "\t" + q.format(), k -> new ArrayList<>()).add(q);
        }
        String[] header = {"dataset", "gap", "pattern", "m", "program", "sequences_with_occurrence",
                "largest_sup_no", "max_states", "state_bound"};
        int quads = 0;
        int largest = 0;
        String where = "";
        try (CsvWriter writer = sink.open(ResultSink.Kind.INVARIANT, id(), header,
                new String[] {"options " + options.all()})) {
            for (Map.Entry<String, List<Quad>> group : byDataset.entrySet()) {
                String[] key = group.getKey().split("\t");
                SequenceDatabase database = DatasetReader.read(Paths.get(key[0]),
                        DatasetReader.Format.valueOf(key[1])).database();
                int longest = 0;
                for (EventSequence s : database.sequences()) {
                    longest = Math.max(longest, s.length());
                }
                int datasetLargest = 0;
                for (Quad q : group.getValue()) {
                    GapConstraint gap = parseGap(q.gap());
                    Pattern pattern = parsePattern(q.pattern());
                    if (!ExactCurve.applies(gap, pattern)) {
                        writer.writeRow(q.dataset(), q.gap(), q.pattern(), Integer.toString(pattern.length()),
                                "none", "", "", "", "");
                        continue;
                    }
                    int sequences = 0;
                    int supMax = 0;
                    int states = 0;
                    for (EventSequence s : database.sequences()) {
                        if (SupportNO.of(pattern, s, gap) == 0) {
                            continue;
                        }
                        FrontierDp.Curve curve = ExactCurve.solve(pattern, s, gap, null);
                        sequences++;
                        supMax = Math.max(supMax, curve.supNO());
                        states = Math.max(states, curve.states());
                    }
                    double b = bound(gap, pattern.length(), longest);
                    if (states > b) {
                        throw new IllegalStateException(states + " states exceed the bound " + b + " for "
                                + q);
                    }
                    writer.writeRow(q.dataset(), q.gap(), q.pattern(), Integer.toString(pattern.length()),
                            gap.gmin() == 0 ? "frontier" : "window", Integer.toString(sequences),
                            Integer.toString(supMax), Integer.toString(states), String.format("%.0f", b));
                    quads++;
                    datasetLargest = Math.max(datasetLargest, states);
                    if (states > largest) {
                        largest = states;
                        where = q.toString();
                    }
                }
                System.out.printf("%-32s %5d patterns, largest state count %d%n", key[0],
                        group.getValue().size(), datasetLargest);
            }
            writer.complete();
        }
        System.out.printf("%d quadruples solved; largest state count %d at %s%n", quads, largest, where);
    }
}
