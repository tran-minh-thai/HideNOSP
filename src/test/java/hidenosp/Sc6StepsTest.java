// SPDX-License-Identifier: MIT
package hidenosp;

import hidenosp.exp.Sc3MainComparison;
import hidenosp.exp.Sc4PerSequenceLimit;
import hidenosp.exp.Sc6Steps;
import hidenosp.exp.Scenario;
import hidenosp.io.ResultSink;
import hidenosp.io.RunId;
import hidenosp.util.Cli;
import hidenosp.util.PhaseClock;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * SC6STEPS: the instrumented runs are the runs of SC3 (same |R| and Lost per set and method), no step of a run is
 * negative, CUT-HIDE reports the steps it has (exact program and allocation; local search for the full method;
 * the rule for several patterns with two sensitive patterns), and the heap readings are ordered.
 */
class Sc6StepsTest {

    private static Path data() throws IOException {
        Path data = Files.createTempFile("sc6steps", ".txt");
        Random random = new Random(5);
        StringBuilder text = new StringBuilder();
        for (int s = 0; s < 50; s++) {
            int length = 10 + random.nextInt(30);
            StringBuilder line = new StringBuilder();
            for (int i = 0; i < length; i++) {
                line.append(i == 0 ? "" : " ").append(random.nextInt(6));
            }
            text.append(line).append('\n');
        }
        Files.writeString(data, text, StandardCharsets.UTF_8);
        return data;
    }

    @Test
    @DisplayName("steps add up to the total, the runs are those of SC3, CUT-HIDE names its stages")
    void stepsOfOneRun() throws IOException {
        Path data = data();
        for (String size : new String[] {"1", "2"}) {
            List<String> common = new ArrayList<>(List.of("--dataset=" + data, "--format=PLAIN", "--sigma=25",
                    "--gmin=0", "--gmax=2", "--maxPatternLength=3", "--setsPerStratum=1", "--seed=2026",
                    "--patternKind=distinct", "--sensitiveSize=" + size,
                    "--methods=cut-hide,cut-hide-rw-ls,hha,sbsh-r1"));
            List<Map<String, String>> sc3 = run(new Sc3MainComparison(), common, "dev", "results-probe");
            common.add("--repeats=2");
            List<Map<String, String>> steps = run(new Sc6Steps(), common, "TESTBOX", "results");
            Map<String, String> sc3Masks = new HashMap<>();
            for (Map<String, String> r : sc3) {
                sc3Masks.put(r.get("sensitive_set") + "|" + r.get("method_key"), r.get("mask_count") + "/" + r.get("lost"));
            }
            Map<String, Double> sum = new LinkedHashMap<>();
            Map<String, Double> total = new HashMap<>();
            Map<String, Set<String>> named = new HashMap<>();
            int compared = 0;
            for (Map<String, String> r : steps) {
                if (r.get("method_key").equals("mine-frequent")) {
                    continue;
                }
                assertEquals("", r.get("status"), r.toString());
                String run = r.get("sensitive_set") + "|" + r.get("method_key") + "|" + r.get("repetition");
                sum.merge(run, Double.parseDouble(r.get("wall_ms")), Double::sum);
                total.put(run, Double.parseDouble(r.get("total_ms")));
                named.computeIfAbsent(r.get("method_key"), k -> new HashSet<>()).add(r.get("step"));
                assertTrue(Double.parseDouble(r.get("wall_ms")) >= -0.001, "no negative step: " + r);
                double before = Double.parseDouble(r.get("heap_before_mb"));
                double sampled = Double.parseDouble(r.get("peak_heap_sampled_mb"));
                double pools = Double.parseDouble(r.get("peak_heap_pools_mb"));
                assertTrue(before <= sampled + 0.05 && sampled <= pools + 0.05, "heap order: " + r);
                if (r.get("step").equals("other") && r.get("repetition").equals("1")) {
                    String key = r.get("sensitive_set") + "|" + r.get("method_key");
                    assertEquals(sc3Masks.get(key), r.get("mask_count") + "/" + r.get("lost"), key);
                    compared++;
                }
            }
            assertTrue(compared >= 4, "compared " + compared);
            // "other" is the total minus the named steps, so the rows add up by construction; what can fail is a named
            // step counted twice (nested steps not exclusive), which makes "other" negative (checked above).
            if (size.equals("1")) {
                assertTrue(named.get("cut-hide").containsAll(Set.of("exact-curve", "allocate", "weights")),
                        named.get("cut-hide").toString());
                assertTrue(named.get("cut-hide-rw-ls").containsAll(Set.of("local-search", "adaptive-weights",
                        "lost-evaluation")), named.get("cut-hide-rw-ls").toString());
            } else {
                assertTrue(named.get("cut-hide").contains("multi-pattern-greedy"), named.get("cut-hide").toString());
            }
            assertEquals(Set.of("other"), named.get("hha"));
        }
    }

    @Test
    @DisplayName("with --r the runs are those of SC4 (HIDE-SEQ), so the per-sequence methods can be timed")
    void perSequenceRunsMatchSc4() throws IOException {
        Path data = data();
        List<String> common = new ArrayList<>(List.of("--dataset=" + data, "--format=PLAIN", "--sigma=25",
                "--gmin=0", "--gmax=2", "--maxPatternLength=3", "--setsPerStratum=1", "--seed=2026",
                "--patternKind=distinct", "--sensitiveSize=1", "--r=1",
                "--methods=cut-hide,fph,dbph,ssph,ssph-watched"));
        List<Map<String, String>> sc4 = run(new Sc4PerSequenceLimit(), common, "dev", "results-probe");
        common.add("--repeats=1");
        List<Map<String, String>> steps = run(new Sc6Steps(), common, "TESTBOX", "results");
        Map<String, String> sc4Masks = new HashMap<>();
        for (Map<String, String> r : sc4) {
            sc4Masks.put(r.get("sensitive_set") + "|" + r.get("method_key"), r.get("mask_count") + "/" + r.get("lost"));
        }
        int compared = 0;
        for (Map<String, String> r : steps) {
            if (r.get("method_key").equals("mine-frequent") || !r.get("step").equals("other")) {
                continue;
            }
            assertEquals("", r.get("status"), r.toString());
            String key = r.get("sensitive_set") + "|" + r.get("method_key");
            assertEquals(sc4Masks.get(key), r.get("mask_count") + "/" + r.get("lost"), key);
            compared++;
        }
        assertTrue(compared >= 5, "compared " + compared);
    }

    @Test
    @DisplayName("a nested step is not counted in the step around it")
    void nestedStepsAreExclusive() {
        PhaseClock.start();
        PhaseClock.enter("outer");
        spin(20);
        PhaseClock.enter("inner");
        spin(40);
        PhaseClock.exit();
        PhaseClock.exit();
        Map<String, Long> t = PhaseClock.stop();
        assertTrue(t.get("inner") >= 35_000_000L, t.toString());
        assertTrue(t.get("outer") < t.get("inner"), "outer holds only its own 20 ms: " + t);
        PhaseClock.enter("off");
        PhaseClock.exit();
        assertTrue(!PhaseClock.enabled());
    }

    @Test
    @DisplayName("--weights=every (weights in every sequence, separate pass) gives the masks and Lost of the default")
    void weightPassOptionChangesNoCount() throws IOException {
        Path data = data();
        List<String> common = new ArrayList<>(List.of("--dataset=" + data, "--format=PLAIN", "--sigma=25",
                "--gmin=0", "--gmax=2", "--maxPatternLength=3", "--setsPerStratum=1", "--seed=2026",
                "--patternKind=distinct", "--sensitiveSize=1", "--repeats=1",
                "--methods=cut-hide,cut-hide-rw,cut-hide-rw-ls,hha"));
        Map<String, String> counts = new HashMap<>();
        for (Map<String, String> r : run(new Sc6Steps(), common, "TESTBOX", "results")) {
            if (r.get("step").equals("other")) {
                counts.put(r.get("sensitive_set") + "|" + r.get("method_key"), r.get("mask_count") + "/" + r.get("lost"));
            }
        }
        List<String> every = new ArrayList<>(common);
        every.add("--weights=every");
        int compared = 0;
        for (Map<String, String> r : run(new Sc6Steps(), every, "TESTBOX", "results")) {
            if (r.get("step").equals("other")) {
                String key = r.get("sensitive_set") + "|" + r.get("method_key");
                assertEquals(counts.get(key), r.get("mask_count") + "/" + r.get("lost"), key);
                compared++;
            }
        }
        assertTrue(compared >= 4, "compared " + compared);
        List<String> wrong = new ArrayList<>(common);
        wrong.add("--weights=some");
        org.junit.jupiter.api.Assertions.assertThrows(IllegalArgumentException.class,
                () -> run(new Sc6Steps(), wrong, "TESTBOX", "results"));
    }

    private static void spin(long millis) {
        long end = System.nanoTime() + millis * 1_000_000L;
        while (System.nanoTime() < end) {
            Thread.onSpinWait();
        }
    }

    private static List<Map<String, String>> run(Scenario scenario, List<String> args, String machine, String tree)
            throws IOException {
        Path root = Files.createTempDirectory("sc6steps");
        List<String> allowed = new ArrayList<>(List.of(scenario.options()));
        allowed.add("probe");
        scenario.run(new ResultSink(root, RunId.create(2026, machine), machine.equals("dev")),
                new Cli(args.toArray(new String[0]), allowed.toArray(new String[0])));
        List<Path> csv;
        try (Stream<Path> s = Files.list(root.resolve(tree))) {
            csv = s.filter(p -> p.getFileName().toString().endsWith(".csv")).toList();
        }
        assertEquals(1, csv.size(), "one result file in " + tree);
        List<String> lines = new ArrayList<>();
        for (String line : Files.readAllLines(csv.get(0))) {
            if (!line.startsWith("#")) {
                lines.add(line);
            }
        }
        List<String> header = split(lines.get(0));
        List<Map<String, String>> rows = new ArrayList<>();
        for (String line : lines.subList(1, lines.size())) {
            List<String> cells = split(line);
            Map<String, String> row = new LinkedHashMap<>();
            for (int i = 0; i < header.size(); i++) {
                row.put(header.get(i), i < cells.size() ? cells.get(i) : "");
            }
            rows.add(row);
        }
        return rows;
    }

    private static List<String> split(String line) {
        List<String> out = new ArrayList<>();
        StringBuilder cell = new StringBuilder();
        boolean quoted = false;
        for (int i = 0; i < line.length(); i++) {
            char c = line.charAt(i);
            if (c == '"') {
                if (quoted && i + 1 < line.length() && line.charAt(i + 1) == '"') {
                    cell.append('"');
                    i++;
                } else {
                    quoted = !quoted;
                }
            } else if (c == ',' && !quoted) {
                out.add(cell.toString());
                cell.setLength(0);
            } else {
                cell.append(c);
            }
        }
        out.add(cell.toString());
        return out;
    }
}
