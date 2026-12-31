# Probe: which method runs out of memory on the two largest event logs

Feasibility probe on the development machine (Apple M5, heap 8 GB, code tree 13a29764), 2026-12-29. No time here is a
result. Question: in `g10-steps`, HHA and CUT-HIDE both end with OOM on one set of hospital_billing ([0,3], sigma 600) and
one of road_fines ([0,3], sigma 100). Each method was run alone in its own process, one timed run.

- `road_fines_hha.txt`: HHA alone finishes on every set, peak heap at most 299 MB. Its OOM on the measuring machine comes
  from sharing a process with CUT-HIDE, which had just run out of memory; it is not a property of HHA.
- `road_fines_ls.txt`: CUT-HIDE alone still runs out of memory on the set p90.
- `hospital_billing_ls.txt`: CUT-HIDE alone finishes on the set p90, peak heap 7.8 GB (sampled), so its OOM on the
  measuring machine comes from the memory the shared process already held (about 2.2 GB).
