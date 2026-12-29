import hidenosp.hide.*; import hidenosp.core.*; import java.util.*;
public class T { public static void main(String[] a) throws Exception {
  Random rnd = new Random(7); int checked = 0, improved = 0;
  for (int it = 0; it < 3000; it++) {
    int len = 6 + rnd.nextInt(9); int[] ev = new int[len]; for (int i = 0; i < len; i++) ev[i] = 1 + rnd.nextInt(3);
    List<Pattern> pats = new ArrayList<>(); int np = 1 + rnd.nextInt(3);
    for (int k = 0; k < np; k++) { int m = 2 + rnd.nextInt(2); int[] it2 = new int[m]; for (int j = 0; j < m; j++) it2[j] = 1 + rnd.nextInt(3); pats.add(new Pattern(it2)); }
    GapConstraint gap = new GapConstraint(0, 1 + rnd.nextInt(2));
    SequenceDatabase db = new SequenceDatabase(List.of(new EventSequence(0, ev)));
    HideProblem pb = new HideProblem(db, pats, gap, HideProblem.Mode.HIDE_SEQ, 1, 0.5, 3, 2);
    double[] w = new double[len]; for (int i = 0; i < len; i++) w[i] = rnd.nextInt(3);
    List<Integer> sol = DiagBB.solve(ev, pb, w);
    // brute force: smallest subset hiding all, then least weight
    int bestC = 99; double bestW = 1e9;
    for (int mask = 0; mask < (1 << len); mask++) { int c = Integer.bitCount(mask); if (c > bestC) continue;
      Set<Integer> m = new TreeSet<>(); double ww = 0; for (int i = 0; i < len; i++) if ((mask >> i & 1) == 1) { m.add(i); ww += w[i]; }
      EventSequence after = db.get(0).mask(m); boolean hidden = true; for (Pattern p : pats) hidden &= SupportNO.of(p, after, gap) < 1;
      if (hidden && (c < bestC || (c == bestC && ww < bestW))) { bestC = c; bestW = ww; } }
    double sw = 0; for (int e : sol) sw += w[e];
    EventSequence after = db.get(0).mask(new TreeSet<>(sol)); for (Pattern p : pats) if (SupportNO.of(p, after, gap) >= 1) throw new RuntimeException("not hidden " + it);
    if (sol.size() != bestC || Math.abs(sw - bestW) > 1e-9) throw new RuntimeException("it " + it + " bb " + sol.size() + "/" + sw + " brute " + bestC + "/" + bestW);
    checked++; if (bestC > 0) improved++;
  }
  System.out.println("checked " + checked + " instances against brute force, " + improved + " with at least one mask; stats " + Arrays.toString(DiagBB.STATS));
}}
