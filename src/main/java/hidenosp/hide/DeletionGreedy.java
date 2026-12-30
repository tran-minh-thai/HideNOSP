// SPDX-License-Identifier: MIT
package hidenosp.hide;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.core.SupportNO;
import hidenosp.index.NettreeCutIndex;
import hidenosp.util.Deadline;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.IntFunction;

/**
 * Several sensitive patterns, released without mask symbols (g- = 0): the greedy of step 7 with every support measured
 * on the sequence as it will be released.
 *
 * <p>One event is deleted per step. Deleting an event removes the occurrences through it and can create others, because
 * the events on its two sides come one step nearer, so the gain of a candidate is the support of the sequence before
 * the deletion minus the support after it, not the drop a mask would cause. The gain counts, for every pattern, the part
 * of the change that lies above the threshold: a pattern still to be hidden gains no more than it needs, and a pattern
 * already hidden costs what the change brings back above the threshold. The step takes the event with the largest gain
 * divided by 1 + w(i); when no event has a positive gain (the pattern a, b under [0,0] in a, a, b, b), the event with
 * the largest gain, the least weight breaking ties. A sequence is finite and every step shortens one, so the loop ends.
 *
 * <p>A deletion lowers a support by at most what a mask at the same event lowers it, since the surviving occurrences of
 * the masked sequence are occurrences of the shortened one. An event with no vital node of a pattern still to be hidden
 * is therefore no candidate: with distinct items its gain is at most zero.
 */
final class DeletionGreedy {

    private final HideProblem problem;
    private final List<Pattern> sensitive;
    private final GapConstraint gap;
    private final IntFunction<double[]> weightOf;
    private final boolean[] distinct;

    /** One sequence as it stands: the surviving events, their original positions and weights, the supports. */
    private static final class State {
        private final int sequence;
        private int[] events;
        private int[] origin;
        private double[] weight;
        private int[] support;
        private Step best;

        State(int sequence, EventSequence original, int[] support, double[] weight) {
            this.sequence = sequence;
            this.events = original.events().clone();
            this.origin = new int[events.length];
            for (int i = 0; i < origin.length; i++) {
                origin[i] = i;
            }
            this.weight = weight.clone();
            this.support = support;
        }

        void drop(int index, int[] after) {
            int rest = events.length - index - 1;
            int length = events.length - 1;
            System.arraycopy(events, index + 1, events, index, rest);
            System.arraycopy(origin, index + 1, origin, index, rest);
            System.arraycopy(weight, index + 1, weight, index, rest);
            events = Arrays.copyOf(events, length);
            origin = Arrays.copyOf(origin, length);
            weight = Arrays.copyOf(weight, length);
            support = after;
            best = null;
        }
    }

    /** The best deletion of one sequence: the index among its surviving events and the supports it leaves. */
    private record Step(int index, double key, double weight, int[] after) {
        boolean betterThan(Step other) {
            return other == null || key > other.key || key == other.key && weight < other.weight;
        }
    }

    DeletionGreedy(HideProblem problem, IntFunction<double[]> weightOf) {
        this.problem = problem;
        this.sensitive = problem.sensitive();
        this.gap = problem.gap();
        this.weightOf = weightOf;
        this.distinct = new boolean[sensitive.size()];
        for (int p = 0; p < distinct.length; p++) {
            distinct[p] = Arrays.stream(sensitive.get(p).items()).distinct().count() == sensitive.get(p).length();
        }
    }

    /** Adds the events to delete to the result, as positions of the original sequences. */
    void run(Sanitization result) {
        List<State> states = new ArrayList<>();
        for (int s = 0; s < problem.database().size(); s++) {
            EventSequence sequence = problem.database().get(s);
            int[] support = supports(sequence);
            if (Arrays.stream(support).allMatch(f -> f == 0)) {
                continue;
            }
            State state = new State(s, sequence, support, weightOf.apply(s));
            states.add(state);
        }
        if (problem.isDatabaseMode()) {
            solve(states, result);
        } else {
            for (State state : states) {
                solve(List.of(state), result);
            }
        }
    }

    /** Deletes events of the given sequences until the supports summed over them are all below the threshold. */
    private void solve(List<State> states, Sanitization result) {
        // excess[p] > 0: what pattern p still has to lose; excess[p] <= 0: minus the room it has left.
        long[] excess = new long[sensitive.size()];
        Arrays.fill(excess, 1L - problem.threshold());
        for (State state : states) {
            for (int p = 0; p < excess.length; p++) {
                excess[p] += state.support[p];
            }
        }
        while (Arrays.stream(excess).anyMatch(e -> e > 0)) {
            State pick = null;
            for (State state : states) {
                if (state.best == null && carriesOpen(state, excess)) {
                    Deadline.check();
                    state.best = bestStep(state, excess);
                }
                if (state.best != null && (pick == null || state.best.betterThan(pick.best))) {
                    pick = state;
                }
            }
            if (pick == null) {
                throw new IllegalStateException("a pattern is still at or above the threshold, yet no sequence holds it");
            }
            Step step = pick.best;
            result.mask(pick.sequence, pick.origin[step.index()]);
            boolean flipped = false;
            for (int p = 0; p < excess.length; p++) {
                boolean open = excess[p] > 0;
                excess[p] += step.after()[p] - pick.support[p];
                flipped |= open != excess[p] > 0;
            }
            pick.drop(step.index(), step.after());
            if (flipped) {
                // The patterns that count changed, so every remembered choice may be stale.
                for (State state : states) {
                    state.best = null;
                }
            }
        }
    }

    private static boolean carriesOpen(State state, long[] excess) {
        for (int p = 0; p < excess.length; p++) {
            if (excess[p] > 0 && state.support[p] > 0) {
                return true;
            }
        }
        return false;
    }

    private Step bestStep(State state, long[] excess) {
        EventSequence now = new EventSequence(state.sequence, state.events);
        int n = state.events.length;
        boolean[] candidate = new boolean[n];
        boolean[][] vital = new boolean[sensitive.size()][n];
        NettreeCutIndex index = new NettreeCutIndex(now, gap);
        for (int p = 0; p < sensitive.size(); p++) {
            if (state.support[p] == 0) {
                continue;
            }
            for (int i : index.vitalPositions(index.add(sensitive.get(p), true))) {
                vital[p][i] = true;
                candidate[i] |= excess[p] > 0;
            }
        }
        Step best = null;
        int[] sameRun = null;
        int runEnd = -1;
        for (int i = 0; i < n; i++) {
            if (!candidate[i]) {
                continue;
            }
            // Deleting any event of a run of equal events leaves the same sequence.
            int[] after = sameRun != null && i == runEnd + 1 && state.events[i] == state.events[i - 1] ? sameRun
                    : supportsWithout(state, i, vital);
            sameRun = after;
            runEnd = i;
            double gain = 0;
            for (int p = 0; p < excess.length; p++) {
                gain += Math.max(0, excess[p]) - Math.max(0, excess[p] + after[p] - state.support[p]);
            }
            Step step = new Step(i, gain > 0 ? gain / (1 + state.weight[i]) : gain, state.weight[i], after);
            if (step.betterThan(best)) {
                best = step;
            }
        }
        return best;
    }

    /** The support of every pattern once event i is gone, by one flow only where the change is not known without it. */
    private int[] supportsWithout(State state, int i, boolean[][] vital) {
        int[] after = new int[sensitive.size()];
        EventSequence without = null;
        for (int p = 0; p < after.length; p++) {
            Pattern pattern = sensitive.get(p);
            boolean holds = pattern.contains(state.events[i]);
            if (!joins(pattern, state.events, i, gap)) {
                // No pair of consecutive events of the pattern comes within reach: deleting is masking.
                if (!holds || state.support[p] == 0) {
                    after[p] = state.support[p];
                    continue;
                }
                if (distinct[p]) {
                    after[p] = state.support[p] - (vital[p][i] ? 1 : 0);
                    continue;
                }
            }
            if (without == null) {
                without = new EventSequence(state.sequence, state.events).delete(List.of(i));
            }
            after[p] = SupportNO.of(pattern, without, gap);
        }
        return after;
    }

    /**
     * True when deleting event i brings two events that match consecutive items of the pattern from g+ + 1 events
     * apart to g+: the only pairs whose status changes, since every other distance stays or stays allowed.
     */
    static boolean joins(Pattern pattern, int[] events, int i, GapConstraint gap) {
        if (gap.isUnbounded()) {
            return false;
        }
        int span = gap.gmax() + 2;
        for (int j = Math.max(0, i - span + 1); j < i && j + span < events.length; j++) {
            for (int l = 0; l + 1 < pattern.length(); l++) {
                if (events[j] == pattern.at(l) && events[j + span] == pattern.at(l + 1)) {
                    return true;
                }
            }
        }
        return false;
    }

    private int[] supports(EventSequence sequence) {
        int[] out = new int[sensitive.size()];
        for (int p = 0; p < out.length; p++) {
            out[p] = SupportNO.of(sensitive.get(p), sequence, gap);
        }
        return out;
    }
}
