// SPDX-License-Identifier: MIT
package hidenosp.util;

import java.util.ArrayDeque;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Exclusive wall-clock time per named step of one run, measured inside that run.
 *
 * <p>Steps nest: while a step is open inside another, the time goes to the inner one only, so the times of all steps
 * add up to at most the time of the run, and the rest is time spent outside every named step. The clock is off unless
 * {@link #start} was called, and then {@link #enter} and {@link #exit} cost one test of a flag. One run at a time:
 * the clock is not meant for concurrent work.
 */
public final class PhaseClock {

    private static boolean enabled;
    private static final Deque<String> STACK = new ArrayDeque<>();
    private static final Map<String, Long> TOTALS = new LinkedHashMap<>();
    private static long mark;

    private PhaseClock() {
    }

    /** Clears every total and turns the clock on. */
    public static void start() {
        STACK.clear();
        TOTALS.clear();
        enabled = true;
        mark = System.nanoTime();
    }

    /** Turns the clock off and returns the nanoseconds of every step, in the order the steps were first met. */
    public static Map<String, Long> stop() {
        if (enabled && !STACK.isEmpty()) {
            accrue(System.nanoTime());
        }
        enabled = false;
        STACK.clear();
        return new LinkedHashMap<>(TOTALS);
    }

    public static boolean enabled() {
        return enabled;
    }

    /** Opens a step; the step open before it stops accruing until this one exits. */
    public static void enter(String step) {
        if (!enabled) {
            return;
        }
        long now = System.nanoTime();
        if (!STACK.isEmpty()) {
            accrue(now);
        }
        STACK.push(step);
        mark = now;
    }

    /** Closes the innermost open step. */
    public static void exit() {
        if (!enabled || STACK.isEmpty()) {
            return;
        }
        long now = System.nanoTime();
        accrue(now);
        STACK.pop();
        mark = now;
    }

    private static void accrue(long now) {
        TOTALS.merge(STACK.peek(), now - mark, Long::sum);
    }
}
