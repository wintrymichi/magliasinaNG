# Review 1: hang paths in switzerland-builder @ 2514c99

1. **[REPRODUCED] multiprocessing.Pool + OOM = an endless hang.** A worker SIGKILLed during `pool.imap` makes the parent wait forever, because the task is lost and the Pool only starts a new worker. This is the "optimize deadlock" in CLAUDE.md. Places: `tilepool.imap` (tilepool.py:47, used by steep_skin and bld_textures), build_level.py:408 (NET_WORKERS), optimize_level.py:323. Fix: `concurrent.futures.ProcessPoolExecutor(mp_context=get_context("fork"))`, which raises BrokenProcessPool. Then retry with fewer workers, or fail the step so it can be resumed.
2. **No stall watchdog in jobs.py.** `run_process`, `run_early` and `run_finish_chain` all wait with no limit. Add a watchdog on log growth: if build.log or logs/<key>.log does not grow for N minutes, dump the stacks (faulthandler registered on SIGUSR1 in the pipeline, or py-spy), then `kill_tree`, then retry once or mark the step failed and resumable. Long steps should print heartbeat lines so the watchdog does not fire on them.
3. **download_swisstopo.stac_items:** if all 5 attempts fail on a *later* page, `j` is still the previous page. Its features are added again and `url` becomes the failed URL again, so the loop never ends and the duplicates grow. On the first page it is a NameError instead. There is also no `raise_for_status`. It should raise after the attempts.
4. **download_av:** WFS paging runs `while True` until a short page comes back. A server that ignores STARTINDEX returns full pages forever, all deduplicated. Break or raise when a page adds no new id, and cap the number of pages.
5. **GDAL /vsicurl** (download_worldcover, ortho10) runs without GDAL_HTTP_TIMEOUT or LOW_SPEED settings, and the default is no timeout. Set GDAL_HTTP_TIMEOUT=120, GDAL_HTTP_LOW_SPEED_TIME=60, GDAL_HTTP_LOW_SPEED_LIMIT=1024 and GDAL_HTTP_MAX_RETRY in `jobs.env()`.
6. **The requests `timeout=120` is a per-read timeout, not a total one.** A server that trickles bytes never hits it. This applies to swisstopo.fetch, the fetch_big ranges, gwr and the tlm RangeFile. Add a minimum-speed check in the `iter_content` loops.
7. **Launchers:** start.sh calls curl without `--speed-limit/--speed-time`, and wget without `--timeout`. start.ps1 calls Invoke-WebRequest without `-TimeoutSec`, and curl.exe without a speed limit. The pip part of environment.yml (opencv) can hang too: set `PIP_DEFAULT_TIMEOUT`.
8. **download_swisstopo** prints "DONE failed N" and exits 0 even when files FAILED, so a later step breaks with an obscure error. It should exit non-zero. The same goes for fetch_big returning FAILED before osmium runs.
9. **run_finish_chain** reads `p.stdout` until EOF. If build_level.py is OOM-killed, its forked workers keep the pipe open until their current task ends, and keep their RAM (measured: EOF came only after the orphans finished). Use `p.wait()` plus a kill of the dead parent's group, or a reader thread with a timeout.

## Percent progress (michi's first ask)

None of these log a percentage today:
- swisstopo.fetch (Content-Length is known)
- fetch_big (4 ranges: one shared counter)
- gwr
- the TLM members (`z.getinfo().file_size`)
- the 100 MB reference zip in `jobs.step_reference`
- the AV pages (box i/n)
- the worldcover tiles
- the launcher downloads

There are 6 downloads in parallel, so print one line every ~5 s or every 5 %, not one per chunk, and give swisstopo a total line (k/N files, MB of MB).
