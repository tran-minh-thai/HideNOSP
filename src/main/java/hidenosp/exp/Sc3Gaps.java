// SPDX-License-Identifier: MIT
package hidenosp.exp;

import hidenosp.hide.HideProblem;
import hidenosp.io.ResultSink;
import hidenosp.util.Cli;

import java.util.ArrayList;
import java.util.List;

/**
 * SC3GAPS: hiding under the widest gap that an attacker might use. Every method hides under [g-, G], G given by
 * --hideGmax (a number at least g+, or inf; G = g+ is the control); the comparison rows count Lost under the gap of the
 * run, as in SC3 and SC3WIDE. The second file, SC3GAPSX, adds per method and sensitive set: Lost counted under [g-, G];
 * the support of every sensitive pattern on the masked database under each constraint of
 * {@link Sc3MainComparison#gapGrid} (a pattern hidden under G must stay below sigma under every one of them, since the
 * non-overlapping support does not decrease when g+ grows); and its support once the masked events are deleted instead
 * of masked, under the gap of the run and under G.
 */
public final class Sc3Gaps implements Scenario {

    @Override
    public String id() {
        return "SC3GAPS";
    }

    @Override
    public String title() {
        return "hiding under a wider gap: mask cost, Lost under both gaps, monotonicity and deletion of the masked events";
    }

    @Override
    public String[] options() {
        List<String> names = new ArrayList<>(List.of(new Sc3MainComparison().options()));
        names.add("hideGmax");
        return names.toArray(new String[0]);
    }

    @Override
    public void run(ResultSink sink, Cli options) {
        if (options.get("hideGmax", "").isEmpty()) {
            throw new IllegalArgumentException("SC3GAPS needs --hideGmax (a number at least g+, or inf)");
        }
        Sc3MainComparison.runComparison(id(), sink, options, HideProblem.Mode.HIDE_DB, false, true);
    }
}
