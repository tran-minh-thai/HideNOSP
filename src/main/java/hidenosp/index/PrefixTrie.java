// SPDX-License-Identifier: MIT
package hidenosp.index;

import hidenosp.core.EventSequence;
import hidenosp.core.GapConstraint;
import hidenosp.core.Pattern;
import hidenosp.util.Deadline;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Which patterns of a fixed list occur at least once in a sequence, decided over a trie of their
 * prefixes so that patterns with a common prefix share the work.
 *
 * <p>For a prefix q_1..q_k, let R_k be the positions of the sequence that end a path of the Nettree of
 * the prefix from level 1 to level k: R_1 holds the positions carrying q_1, and a position i2 carrying
 * q_(k+1) is in R_(k+1) exactly when some i in R_k has g- &le; i2 - i - 1 &le; g+. The levels of a
 * Nettree depend only on the items of their own level and the arcs only on two consecutive items, so
 * R_k is the same for every pattern that starts with q_1..q_k, and a pattern occurs exactly when R_m is
 * not empty (lemma L0). Once R_k is empty, no pattern below that trie node occurs, and the whole subtree
 * is skipped.
 *
 * <p>A pattern that does not occur has sup_NO = 0, an empty max flow and no vital position, so leaving it
 * out of a {@link NettreeCutIndex} changes neither the position weights nor the vital positions of any
 * other pattern: the index keeps one independent flow per pattern. Masked positions carry no node and are
 * skipped here as in {@link hidenosp.core.Nettree#build}.
 */
public final class PrefixTrie {

    private static final class Node {
        final Map<Integer, Node> children = new HashMap<>();
        final List<Integer> ending = new ArrayList<>();
    }

    private final Node root = new Node();
    private final int size;

    /** The trie of the given patterns; {@link #occurring} answers in the order of this list. */
    public PrefixTrie(List<Pattern> patterns) {
        this.size = patterns.size();
        for (int k = 0; k < patterns.size(); k++) {
            Node node = root;
            for (int item : patterns.get(k).items()) {
                node = node.children.computeIfAbsent(item, x -> new Node());
            }
            node.ending.add(k);
        }
    }

    /** The number of patterns given to the constructor. */
    public int size() {
        return size;
    }

    /** occurs[k] is true when pattern k has at least one occurrence in the sequence under the gap. */
    public boolean[] occurring(EventSequence sequence, GapConstraint gap) {
        Deadline.check();
        int n = sequence.length();
        Map<Integer, int[]> positions = positionsByItem(sequence);
        boolean[] occurs = new boolean[size];
        for (Map.Entry<Integer, Node> e : root.children.entrySet()) {
            int[] first = positions.get(e.getKey());
            if (first != null) {
                walk(e.getValue(), first, positions, gap, n, occurs);
            }
        }
        return occurs;
    }

    /** Depth-first over the trie; {@code reach} is R_k of the prefix that ends at {@code node}, never empty. */
    private static void walk(Node node, int[] reach, Map<Integer, int[]> positions, GapConstraint gap, int n,
                             boolean[] occurs) {
        for (int k : node.ending) {
            occurs[k] = true;
        }
        for (Map.Entry<Integer, Node> e : node.children.entrySet()) {
            int[] next = positions.get(e.getKey());
            if (next == null) {
                continue;
            }
            int[] extended = extend(reach, next, gap, n);
            if (extended.length > 0) {
                walk(e.getValue(), extended, positions, gap, n, occurs);
            }
        }
    }

    /**
     * R_(k+1) from R_k and the positions of the next item, both increasing. A candidate i2 is reached when
     * some i in R_k has firstNext(i) &le; i2 &le; lastNext(i). Both bounds are nondecreasing in i, so the
     * smallest i of R_k with lastNext(i) &ge; i2 has the smallest firstNext among the admissible ones: if it
     * fails, every larger one fails. One pointer over R_k serves all candidates.
     */
    static int[] extend(int[] reach, int[] next, GapConstraint gap, int n) {
        int[] out = new int[next.length];
        int count = 0;
        int lo = 0;
        for (int i2 : next) {
            while (lo < reach.length && gap.lastNext(reach[lo], n) < i2) {
                lo++;
            }
            if (lo == reach.length) {
                break;
            }
            if (gap.firstNext(reach[lo]) <= i2) {
                out[count++] = i2;
            }
        }
        return count == out.length ? out : java.util.Arrays.copyOf(out, count);
    }

    private static Map<Integer, int[]> positionsByItem(EventSequence sequence) {
        Map<Integer, List<Integer>> lists = new HashMap<>();
        for (int i = 0; i < sequence.length(); i++) {
            int item = sequence.at(i);
            if (item != EventSequence.MASK) {
                lists.computeIfAbsent(item, x -> new ArrayList<>()).add(i);
            }
        }
        Map<Integer, int[]> out = new HashMap<>(lists.size() * 2);
        for (Map.Entry<Integer, List<Integer>> e : lists.entrySet()) {
            List<Integer> l = e.getValue();
            int[] a = new int[l.size()];
            for (int j = 0; j < a.length; j++) {
                a[j] = l.get(j);
            }
            out.put(e.getKey(), a);
        }
        return out;
    }
}
