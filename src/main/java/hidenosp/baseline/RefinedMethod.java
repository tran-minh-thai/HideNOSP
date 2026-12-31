// SPDX-License-Identifier: MIT
package hidenosp.baseline;

import hidenosp.hide.CutHide;
import hidenosp.hide.HideProblem;
import hidenosp.hide.Sanitization;

/**
 * A method followed by the refinement CUT-HIDE offers for several sensitive patterns ({@link CutHide#refine}): the exact
 * solution of every one-pattern component when it is smaller, then the reverse delete. The refinement takes any feasible
 * solution, so it can follow a fast rule as well as the greedy of CUT-HIDE. One sensitive pattern is the method unchanged.
 */
public final class RefinedMethod implements HidingMethod {

    private final HidingMethod base;
    private final CutHide refiner;

    public RefinedMethod(HidingMethod base, CutHide refiner) {
        this.base = base;
        this.refiner = refiner;
    }

    @Override
    public String name() {
        return base.name() + " refined";
    }

    @Override
    public Sanitization run(HideProblem problem) {
        Sanitization result = base.run(problem);
        if (problem.sensitive().size() > 1) {
            refiner.refine(problem, result);
        }
        return result.method(name());
    }
}
