// SPDX-License-Identifier: MIT
package hidenosp.exp;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.io.ResultSink;
import hidenosp.io.RunId;
import hidenosp.io.ZipfGenerator;
import hidenosp.util.Cli;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class IlpInstancesTest {

    @Test
    @DisplayName("with one pattern the windows are those of SC3LOST, for several patterns, gaps and window lengths")
    void onePatternCutsAsSc3Lost() {
        SequenceDatabase database = ZipfGenerator.generate(300, 40, 8, 1.0, 7);
        int compared = 0;
        for (int[] items : new int[][] {{0, 1}, {1, 1}, {2, 0, 3}}) {
            Pattern p = new Pattern(items);
            for (GapConstraint gap : List.of(new GapConstraint(0, 1), new GapConstraint(0, 3))) {
                for (int window : new int[] {15, 30, 60}) {
                    List<EventSequence> a = new ArrayList<>();
                    List<EventSequence> b = new ArrayList<>();
                    int fa = Sc3LostOptimum.cut(database, p, gap, window, 5, 5, new Random(11), a);
                    int fb = IlpInstances.cutAny(database, List.of(p), gap, window, 5, 5, new Random(11), b);
                    assertEquals(fa, fb);
                    assertEquals(a.size(), b.size());
                    for (int i = 0; i < a.size(); i++) {
                        assertArrayEquals(a.get(i).events(), b.get(i).events());
                    }
                    compared += a.size();
                }
            }
        }
        assertTrue(compared > 100, "windows compared: " + compared);
    }

    @Test
    @DisplayName("with several patterns a carrying window holds an occurrence of one of them")
    void severalPatternsCarry() {
        SequenceDatabase database = ZipfGenerator.generate(300, 40, 8, 1.0, 7);
        List<Pattern> set = List.of(new Pattern(new int[] {0, 1}), new Pattern(new int[] {2, 3}));
        GapConstraint gap = new GapConstraint(0, 1);
        List<EventSequence> out = new ArrayList<>();
        int found = IlpInstances.cutAny(database, set, gap, 15, 5, 5, new Random(3), out);
        assertEquals(5, found);
        for (int i = 0; i < found; i++) {
            long occ = 0;
            for (Pattern p : set) {
                occ += hidenosp.core.SupportNO.of(p, out.get(i), gap);
            }
            assertTrue(occ > 0, "window " + i + " carries no occurrence");
        }
        for (int i = found; i < out.size(); i++) {
            assertEquals(15, Math.min(15, out.get(i).length()));
        }
    }

    /** The data lines of the ILPINST and ILPINSTM files of one run, comments left out. */
    private static Path data;

    /** One dataset file for every run, so that the dataset column is the same in all of them. */
    private static synchronized Path data() throws IOException {
        if (data != null) {
            return data;
        }
        SequenceDatabase database = ZipfGenerator.generate(300, 40, 8, 1.0, 7);
        List<String> lines = new ArrayList<>();
        for (int s = 0; s < database.size(); s++) {
            StringBuilder line = new StringBuilder();
            for (int e : database.get(s).events()) {
                line.append(line.length() == 0 ? "" : " ").append(e);
            }
            lines.add(line.toString());
        }
        data = Files.write(Files.createTempDirectory("ilpdata").resolve("zipf.txt"), lines);
        return data;
    }

    private static List<List<String>> run(String... extra) throws IOException {
        Path root = Files.createTempDirectory("ilpinst");
        List<String> args = new ArrayList<>(List.of("--dataset=" + data(), "--sigma=30", "--gmin=0",
                "--gmax=2", "--maxPatternLength=3", "--setsPerStratum=1", "--sensitiveSize=1,2", "--window=15",
                "--carrying=3", "--without=3", "--drops=2,3", "--exact=true", "--methods=cut-hide,hha"));
        args.addAll(List.of(extra));
        IlpInstances scenario = new IlpInstances();
        List<String> allowed = new ArrayList<>(List.of(scenario.options()));
        allowed.add("probe");
        scenario.run(new ResultSink(root, RunId.create(2026, "dev"), true),
                new Cli(args.toArray(new String[0]), allowed.toArray(new String[0])));
        List<List<String>> out = new ArrayList<>();
        for (String prefix : new String[] {"ILPINST_", "ILPINSTM_"}) {
            List<Path> csv;
            try (Stream<Path> s = Files.list(root.resolve("results-probe"))) {
                csv = s.filter(f -> f.getFileName().toString().startsWith(prefix)
                        && f.getFileName().toString().endsWith(".csv")).toList();
            }
            assertEquals(1, csv.size(), "one " + prefix + " file");
            out.add(Files.readAllLines(csv.get(0)).stream().filter(l -> !l.startsWith("#")).toList());
        }
        return out;
    }

    /** Splits one CSV line of CsvWriter: a cell with a comma or a quote is quoted, quotes doubled. */
    private static List<String> split(String line) {
        List<String> cells = new ArrayList<>();
        StringBuilder cell = new StringBuilder();
        boolean quoted = false;
        for (int i = 0; i < line.length(); i++) {
            char c = line.charAt(i);
            if (quoted) {
                if (c == '"' && i + 1 < line.length() && line.charAt(i + 1) == '"') {
                    cell.append('"');
                    i++;
                } else if (c == '"') {
                    quoted = false;
                } else {
                    cell.append(c);
                }
            } else if (c == '"') {
                quoted = true;
            } else if (c == ',') {
                cells.add(cell.toString());
                cell.setLength(0);
            } else {
                cell.append(c);
            }
        }
        cells.add(cell.toString());
        return cells;
    }

    private static int column(List<String> lines, String name) {
        return List.of(split(lines.get(0)).toArray(new String[0])).indexOf(name);
    }

    @Test
    @DisplayName("a time limit not reached changes no row; one already over stops every exhaustive search, not the methods")
    void exactTimeLimit() throws IOException {
        List<List<String>> none = run();
        List<List<String>> generous = run("--exactTimeLimit=3600");
        assertEquals(none, generous, "a limit that is not reached must not change a row");
        List<String> instances = none.get(0);
        int status = column(instances, "exact_status");
        int masks = column(instances, "exact_min_masks");
        int kept = column(instances, "status");
        int solved = 0;
        int attempted = 0;
        for (String line : instances.subList(1, instances.size())) {
            String[] cells = split(line).toArray(new String[0]);
            if (cells[kept].isEmpty()) {
                attempted++;
                solved += cells[masks].isEmpty() ? 0 : 1;
            }
        }
        assertTrue(solved > 0, "instances solved without a limit: " + solved + " of " + attempted);

        List<List<String>> over = run("--exactTimeLimit=1e-12");
        assertEquals(none.get(1), over.get(1), "the methods run on every instance, whatever the exhaustive search did");
        assertEquals(instances.size(), over.get(0).size(), "every instance keeps its row");
        int stopped = 0;
        for (int i = 1; i < instances.size(); i++) {
            String[] before = split(instances.get(i)).toArray(new String[0]);
            String[] after = split(over.get(0).get(i)).toArray(new String[0]);
            if (!before[kept].isEmpty()) {
                assertEquals(instances.get(i), over.get(0).get(i), "an instance not kept is not searched");
                continue;
            }
            assertTrue(after[status].startsWith("time limit: stopped after"), "row " + i + ": " + after[status]);
            assertTrue(after[masks].isEmpty(), "a stopped search leaves the exact columns empty: row " + i);
            for (int k = 0; k < status - 4; k++) {
                assertEquals(before[k], after[k], "row " + i + " column " + k + " does not depend on the search");
            }
            stopped++;
        }
        assertEquals(attempted, stopped, "every searched instance stops at a limit already over");
        assertFalse(stopped == 0, "no instance searched");
    }
}
