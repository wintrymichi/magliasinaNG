"""Scripts of the pipeline side by side: each argument is a chain of scripts that run one after the other, the chains
run at the same time (.github/workflows/zone_finish_part.yml: the downloads of a zone, its rasters and buildings; one
after the other they took 24 minutes for Lugano with one core of four at work, most of it waiting for a server).

    python side_by_side.py "download_swisstopo.py build_rasters.py extract_buildings.py" download_av.py download_tlm.py

The caller answers for the chains being independent. Every line of output comes with the name of its script before it;
a script that fails stops the others and the command ends with its exit code.
"""
import os
import subprocess
import sys
import threading
import time


def main(chains):
    t0, lock, live, failed = time.time(), threading.Lock(), {}, []

    def say(name, line):
        with lock:
            print("[%s] %s" % (name, line), flush=True)

    def run(k, chain):
        for script in chain.split():
            t = time.time()
            with lock:
                if failed:
                    return
                p = live[k] = subprocess.Popen([sys.executable, script], stdout=subprocess.PIPE,
                                               stderr=subprocess.STDOUT, text=True, errors="replace",
                                               env=dict(os.environ, PYTHONUNBUFFERED="1"))
            for line in p.stdout:
                say(script[:-3], line.rstrip("\n"))
            code = p.wait()
            say(script[:-3], "%s after %.0f s" % ("done" if code == 0 else "EXIT CODE %d" % code, time.time() - t))
            if code:
                with lock:
                    if not failed:
                        failed.append((script, code))
                        for q in live.values():
                            if q.poll() is None:
                                q.terminate()
                return
    threads = [threading.Thread(target=run, args=kc) for kc in enumerate(chains)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print("side by side: %.0f s%s" % (time.time() - t0, ", FAILED in %s (exit code %d)" % failed[0] if failed else ""),
          flush=True)
    return (failed[0][1] if failed[0][1] > 0 else 1) if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
