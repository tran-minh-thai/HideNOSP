// SPDX-License-Identifier: MIT
package hidenosp.exp;

import hidenosp.io.ResultSink;
import hidenosp.util.Cli;

/**
 * SC2NEW: the data regime of SC2 for the four event logs added for the second revision (Hospital Billing, Road Traffic
 * Fines, BPI Challenge 2017, Foursquare NYC check-ins). Same computation as SC2; its own file prefix keeps these rows
 * out of the locked group tables of SC2 and SC2REP.
 */
public final class Sc2NewData implements Scenario {

    @Override
    public String id() {
        return "SC2NEW";
    }

    @Override
    public String title() {
        return "data regime of SC2 for the event logs added in the second revision";
    }

    @Override
    public String[] options() {
        return new Sc2DataRegime().options();
    }

    @Override
    public void run(ResultSink sink, Cli options) {
        new Sc2DataRegime().runAs(id(), sink, options);
    }
}
