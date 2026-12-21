# Review 2: commit 5fb4edf

Overall: a good commit. Points 1-9 of review 1 are addressed. Below are 2 blockers, then smaller items.

## Blockers

**B1. [REPRODUCED] pmap's stall check never fires after a worker has used CPU.** `cpu_last` is set at the first idle
check and reset only when a result arrives, so the test is `cumulative CPU since the last result < 2 s`. A worker that
computes for more than 2 s and then deadlocks is never flagged.
Test (scratchpad pm/t.py, the commit's tilepool.py, POOL_STALL=40): item 1 burns 8 s of CPU, then blocks on a lock;
pmap(f, range(4), 2) yielded item 0 and then hung until `timeout 150` killed it.
Fix: a rolling window. Take a (t, cpu) sample every check, and flag the pool when CPU grew less than 2 s over the last
POOL_STALL seconds, e.g. keep a deque of samples, or move `t_last, cpu_last` forward whenever the CPU grew.
Same review for `Watch`: it does move `t_moved` on every growth, so it is right.

**B2. (a) The retry of a hung or killed step that is not idempotent.** These are known non-idempotent from CLAUDE.md:
- skin_grass ("run it once")
- sidewalks (on a second run it finds no pavement)
- road_seams (stacked ramps up to 78 cm)
- steep_skin (lowers the terrain under the old skin again)
- recenter: its marker recenter.json is written at the END, so a kill mid-run followed by a retry shifts the files
  already done a second time. That is also true for a resume after the app was closed mid-recenter, which is older
  than this commit.

bng.LevelWriter stages its files and os.replaces them at commit, so a hang in the computing part usually leaves the
level untouched, and then a retry is safe. Proposal: at a step's start, note the time. On a hang or failure, list the
files under the level folder and WORK with an mtime newer than that time (not logs/reports). Retry only if there are
none. Otherwise fail with "the step had already written N files: it cannot be repeated safely, resume from <earlier
step> or rebuild". For recenter, write the marker per file (or a journal of the files done) so a resume skips them.
The finish chain needs the same test for its `bad` step only (the steps before it are done and stay done).

## Medium

**M1. netio.fetch resumes any old `.part` with a Range request, without checking that the remote file is the same.**
The caches (data/osm, data/gwr) outlive builds, and the Geofabrik pbf and the GWR zip change every day. A `.part` from
yesterday plus today's tail is a corrupt file of exactly the right size. A 416 answered to a `.part` that is LONGER
than the new file is taken as "complete", which corrupts it too.
Fix: keep the ETag / Last-Modified of the first answer in `<dest>.part.json` and send `If-Range`. Or start over when
the server's total (Content-Range `/N`) differs from the recorded one, or when the `.part` is older than a few hours.
Also check that a 206's Content-Range starts at `pos`.

**M2. Compressed answers.** fetch compares the bytes written with Content-Length. If a server gzips the answer (some do
for .json/.csv), `iter_content` decodes it and the sizes never match ("cut at"), 6 times, then DownloadError.
Send `Accept-Encoding: identity` in fetch / get_range.

**M3. Rebuilding the pool after a break.** `_kill` calls `shutdown(wait=False)`, so the old executor's manager thread
may still be running when the new ProcessPoolExecutor forks its workers. Forking with another live thread is exactly
what Python warns about: a child can inherit a lock held at that moment (for example the stdout buffer lock during the
print just before). Join the old manager thread (`ex._executor_manager_thread`, timeout ~10 s) before creating the
next pool.

## (c) The Watch thresholds (20 min with no log growth, no CPU, no disk)

I find no legitimate step that is silent on all three for 20 min. Downloads print every 10 s, computations use CPU,
and osmium, the zip writer and the forked workers are in the process tree.
Two cases to handle:
- Watch without psutil: `_tree` returns [], so CPU and disk are always 0 and only the log counts. A long silent
  computation (stages in network/buildings print rarely) would be killed. psutil is in environment.yml, but disable
  Watch (log once) when `import psutil` fails, or fall back to /proc as tilepool.cpu_seconds does.
- Heavy swap thrashing: very little CPU in D state, and swap I/O is not in io_counters. A thrashing step could look
  hung. Killing it is fine, but its retry runs the same thing with the same workers. On a retry after a hang, halve
  PATCH/TILE/NET/OPT_WORKERS in env() (the step's `tries`) so the retry has a chance.

## Small

- SIGUSR1 goes to the whole group: a process that does not register faulthandler (osmium, the multiprocessing
  resource tracker) ends at once on SIGUSR1. That is harmless since everything is killed 5 s later. Just know that its
  "stack" will not show.
- The finish chain with retries exhausted: `_fail` is called inside run_finish_chain, and `_run` then calls `_retry`
  again, which sets error_note a second time (unused). It works, but the error is decided in two places. Decide it
  only in `_run`.
- `_retry` in `_run` sleeps RETRY_WAIT in the runner thread while holding nothing, so cancel works. OK.
- run_process watches build.log, which the app's own `b.log` also writes. OK while one step runs at a time.

Not checked yet: the launchers in a real run, and the Windows path. I will read the two test runs (4d1b811 sisikon,
c57245c windows) when they end.
