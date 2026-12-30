// SPDX-License-Identifier: MIT
package hidenosp.baseline;

import hidenosp.core.Pattern;
import hidenosp.core.SequenceDatabase;
import hidenosp.core.SupportNO;
import hidenosp.hide.HideProblem;
import hidenosp.hide.Sanitization;
import hidenosp.util.Deadline;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * A masking method made to give a release without mask symbols: mask the patterns that are at or above the threshold,
 * delete the masked events, count again on the shortened sequences, and repeat until none is. The method itself is
 * unchanged; it is only run again on what the deletion left. This is the plain way to use a published masking rule for
 * a release that shows no symbol, and the arm the deletion mode of CUT-HIDE is compared with. HIDE-DB only.
 */
public final class HideDeleteRepeat implements HidingMethod {

    /** Builds the masking method for the problem of one round; {@code round} counts from 0. */
    public interface Factory {
        HidingMethod of(HideProblem problem, int round);
    }

    private final Factory factory;
    private final String name;
    private int rounds;

    public HideDeleteRepeat(String name, Factory factory) {
        this.name = name;
        this.factory = factory;
    }

    @Override
    public String name() {
        return name + " deleting, repeated";
    }

    /** Rounds of the last run. */
    public int rounds() {
        return rounds;
    }

    @Override
    public Sanitization run(HideProblem problem) {
        if (!problem.isDatabaseMode()) {
            throw new IllegalArgumentException("the repeated release is defined for HIDE-DB");
        }
        SequenceDatabase current = problem.database();
        int[][] origin = new int[current.size()][];
        for (int s = 0; s < origin.length; s++) {
            origin[s] = new int[current.get(s).length()];
            for (int i = 0; i < origin[s].length; i++) {
                origin[s][i] = i;
            }
        }
        Sanitization result = new Sanitization(problem.database()).method(name());
        for (rounds = 0; ; rounds++) {
            Deadline.check();
            List<Pattern> open = new ArrayList<>();
            for (Pattern p : problem.sensitive()) {
                if (SupportNO.of(p, current, problem.gap()) >= problem.threshold()) {
                    open.add(p);
                }
            }
            if (open.isEmpty()) {
                return result;
            }
            HideProblem round = new HideProblem(current, open, problem.gap(), problem.mode(), problem.threshold(),
                    problem.epsilon(), problem.maxPatternLength(), problem.frequentThreshold())
                    .withClosure(problem.closure());
            Sanitization step = factory.of(round, rounds).run(round);
            if (step.maskCount() == 0) {
                throw new IllegalStateException(name + " placed no mask although a pattern is at the threshold");
            }
            for (Map.Entry<Integer, Set<Integer>> e : step.masked().entrySet()) {
                int s = e.getKey();
                for (int i : e.getValue()) {
                    result.mask(s, origin[s][i]);
                }
                int[] kept = new int[origin[s].length - e.getValue().size()];
                int k = 0;
                for (int i = 0; i < origin[s].length; i++) {
                    if (!e.getValue().contains(i)) {
                        kept[k++] = origin[s][i];
                    }
                }
                origin[s] = kept;
            }
            current = current.delete(step.masked());
        }
    }
}
