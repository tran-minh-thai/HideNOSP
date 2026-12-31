# Case on the sepsis log (preregistration section 24.4, descriptive)

Development machine, 2026-12-31, source tree of commit e0cc3574; counts only, no time, so the machine does not matter. The first sensitive set drawn (stratum p10) of the two sepsis
cells of `sc3-s5` at sigma = 300, gaps [0,1] and [0,3]: the rule of section 24.4 fixes the set, not its result.

- `CaseProbe.java.txt`: the program; `java CaseProbe datasets/sepsis.txt 300 <gmax> cut-hide-rw-ls,hha,dbsh,sbsh-r1,sbsh-rmax,occurrence,hha-stop`.
- `sepsis_0_1_sigma300.tsv`, `sepsis_0_3_sigma300.tsv`: line `SENS` the sensitive set, `SUP` pattern and support, `M` method,
  masks, lost patterns, non-sensitive frequent patterns, hiding failure, `L` method, lost pattern, support before and after.

The masks and lost counts of the seven methods equal the rows of the measuring machine for both gaps
(`SC3_20261119-023711-192`, `SC3_20261108-162752-497`, `SC3_20261119-032833-870`, `SC3_20261108-163943-846`).
