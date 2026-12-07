#!/usr/bin/env python3
"""Run one Bedrock Dedicated Server session in the foreground (the sandbox can't keep background
processes alive between commands).

  bds_session.py "cmd => regex @ timeout_seconds" ...

Starts the server, waits for the dev pack's WS|READY line, then sends each command and waits for
a log line matching its regex. Saves and stops the server at the end, even after a failure.
The full log goes to $BDS/server.log; lines starting with WS| are also printed (long ones cut).
"""
import os, re, subprocess, sys, threading, time, queue

BDS = os.environ.get("BDS", "/projects/sandbox/.scratch/bds")
LOG = os.path.join(BDS, "server.log")


def main(steps):
    env = dict(os.environ, LD_LIBRARY_PATH=".")
    p = subprocess.Popen(["./bedrock_server"], cwd=BDS, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, bufsize=1, env=env)
    lines: "queue.Queue[str]" = queue.Queue()
    log = open(LOG, "w")

    def reader():
        for line in p.stdout:
            log.write(line)
            log.flush()
            lines.put(line)
        lines.put(None)

    threading.Thread(target=reader, daemon=True).start()

    def wait(pattern, timeout):
        rx = re.compile(pattern)
        end = time.time() + timeout
        while time.time() < end:
            try:
                line = lines.get(timeout=1)
            except queue.Empty:
                continue
            if line is None:
                raise RuntimeError("server exited")
            if "WS|" in line or "ERROR" in line or "[Scripting]" in line:
                s = line.rstrip()
                if "WS|ROW" not in s:
                    print(s[:400], flush=True)
            if rx.search(line):
                return line
        raise TimeoutError(f"timeout ({timeout}s) waiting for {pattern}")

    def send(cmd):
        print(f">> {cmd}", flush=True)
        p.stdin.write(cmd + "\n")
        p.stdin.flush()

    ok = True
    try:
        wait(r"WS\|READY", 120)
        wait(r"Server started", 120)
        for step in steps:
            m = re.match(r"^(.*?)\s*=>\s*(.*?)\s*@\s*(\d+)\s*$", step)
            if m:
                cmd, pat, t = m.group(1), m.group(2), int(m.group(3))
            else:
                cmd, pat, t = step, None, 0
            send(cmd)
            if pat:
                line = wait(pat, t)
                if "WS|ERR" in line:
                    ok = False
                    break
            else:
                time.sleep(1)
    except Exception as e:  # noqa: BLE001
        print(f"SESSION ERROR: {e}", flush=True)
        ok = False
    finally:
        try:
            send("stop")
            p.wait(timeout=120)
        except Exception:  # noqa: BLE001
            p.kill()
        log.close()
    print("SESSION", "OK" if ok else "FAILED", flush=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
