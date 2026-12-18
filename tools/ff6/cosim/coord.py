"""Runs the snesrecomp co-sim coordinator (snes_cosim.py) and ends the processes it started.

snes_cosim.py leaves A and B running when it stops with FATAL. This wrapper records every process
it starts and ends those still running when it returns, however it ends, so a run stops its own
two sides and nothing else on the machine. route_cmp.py uses the same helpers.

  python coord.py <snes_cosim dir> --port BASE [snes_cosim.py options]
  python coord.py --check-ports BASE

A listens on BASE, B on BASE + 1. Both ports are checked before anything starts: the co-sim
server (snesrecomp runner/src/cosim.c) binds with SO_REUSEADDR, which on Windows lets a second
run bind a port in use, and its coordinator could then talk to the other run's process.

Exit code: that of snes_cosim.py (0 equal, 1 divergence, 2 FATAL); 2 also when a port is in use
or a side dies during the run.
"""
import os
import socket
import subprocess
import sys


class Children:
    """Records the processes started with subprocess.Popen inside the with block and ends those
    still running when it is left."""

    def __init__(self):
        self.procs = []

    def __enter__(self):
        self._popen = subprocess.Popen

        def start(*args, **kw):
            proc = self._popen(*args, **kw)
            self.procs.append(proc)
            return proc

        subprocess.Popen = start
        return self

    def __exit__(self, *exc):
        subprocess.Popen = self._popen
        for proc in self.procs:
            if proc.poll() is None:
                proc.kill()
        for proc in self.procs:
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                print(f"FATAL: process {proc.pid} does not end", file=sys.stderr)
        return False


def run_sides(main):
    """Returns main()'s exit code after ending the processes it started. A side that dies resets
    its connection; that is FATAL (2), not the traceback with exit code 1 of a divergence."""
    with Children():
        try:
            return main()
        except ConnectionError as e:
            print(f"FATAL: lost the connection to a side: {e}", file=sys.stderr)
            return 2


def port_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if os.name != "nt":
            # Elsewhere a plain bind also fails on connections of a finished run.
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def check_ports(base):
    """Stops with exit code 2 when one of the run's two ports is in use."""
    used = [p for p in (base, base + 1) if not port_free(p)]
    if used:
        print(f"FATAL: port {' and '.join(map(str, used))} in use, probably by another co-sim; "
              f"set COSIM_PORT to another base port (default 4500, B uses the next one)",
              file=sys.stderr)
        sys.exit(2)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--check-ports":
        check_ports(int(sys.argv[2]))
        return 0
    if len(sys.argv) < 4 or sys.argv[2] != "--port":
        print("usage: coord.py <snes_cosim dir> --port BASE [snes_cosim.py options]\n"
              "       coord.py --check-ports BASE", file=sys.stderr)
        return 2
    cosim_dir, base = sys.argv[1], int(sys.argv[3])
    check_ports(base)
    sys.path.insert(0, cosim_dir)
    import snes_cosim
    sys.argv = [os.path.join(cosim_dir, "snes_cosim.py"),
                "--a-port", str(base), "--b-port", str(base + 1)] + sys.argv[4:]
    return run_sides(snes_cosim.main)


if __name__ == "__main__":
    sys.exit(main())
