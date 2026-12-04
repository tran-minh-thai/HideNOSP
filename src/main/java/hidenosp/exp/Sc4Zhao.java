// SPDX-License-Identifier: MIT
package hidenosp.exp;

import hidenosp.hide.HideProblem;
import hidenosp.io.ResultSink;
import hidenosp.util.Cli;

/**
 * SC4Z: the comparison of SC4 (HIDE-SEQ) with the per-sequence methods of Zhao, Chen and Zhang (2025) (keys
 * {@code fph}, {@code dbph}, {@code ssph}, {@code ssph-watched}), which remove every occurrence, so r = 1. Same
 * computation as SC4; its own file prefix keeps these rows out of the tables of SC4 and SC4R.
 */
public final class Sc4Zhao implements Scenario {

    @Override
    public String id() {
        return "SC4Z";
    }

    @Override
    public String title() {
        return "the comparison under HIDE-SEQ with r = 1 against the methods of Zhao, Chen and Zhang (2025)";
    }

    @Override
    public String[] options() {
        return new Sc4PerSequenceLimit().options();
    }

    @Override
    public void run(ResultSink sink, Cli options) {
        Sc3MainComparison.runComparison(id(), sink, options, HideProblem.Mode.HIDE_SEQ, false);
    }
}
