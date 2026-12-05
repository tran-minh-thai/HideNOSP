// SPDX-License-Identifier: MIT
package hidenosp.exp;

import hidenosp.hide.HideProblem;
import hidenosp.io.ResultSink;
import hidenosp.util.Cli;

/**
 * SC5: what deleting the masked events would do, on the cells of the main comparison.
 *
 * <p>Masking never raises sup_NO (P5(a)), so a masked database has no ghost pattern and keeps every sensitive pattern
 * below sigma. Deletion closes the sequences up, which brings events nearer to one another: once g+ is finite it can
 * create occurrences (P5(b)), so a pattern absent from F_sigma(D) can become frequent (a ghost) and a hidden sensitive
 * pattern can become frequent again. The lemma says this can happen, not how often on real data; this scenario measures
 * it. It runs the comparison of SC3 with the same options, so its main file repeats the masked rows of SC3, and writes
 * {@code SC5DEL_<stamp>.csv}: per method and sensitive set, hiding failure, Lost and Ghost of the deleted database, with
 * F_sigma mined again on it, next to the masked values.
 */
public final class Sc5DeletionGhosts implements Scenario {

    @Override
    public String id() {
        return "SC5";
    }

    @Override
    public String title() {
        return "deleting the masked events instead of masking them: ghost patterns and hiding failure";
    }

    @Override
    public String[] options() {
        return new Sc3MainComparison().options();
    }

    @Override
    public void run(ResultSink sink, Cli options) {
        Sc3MainComparison.runComparison(id(), sink, options, HideProblem.Mode.HIDE_DB, false, false, true);
    }
}
