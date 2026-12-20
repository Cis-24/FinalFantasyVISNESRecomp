"""One side of a co-sim run: starts it and speaks its line protocol.

The protocol is the one of the server in snesrecomp runner/src/cosim.c (docs/COSIM.md there,
"Protocol"): one command line, one reply line of `key=value` words. Only that and the variables
SNES_COSIM_PORT and SNES_COSIM_STRIDE tie this file to the framework, not the inside of its
coordinator snes_cosim.py (issue #45).
"""
import os
import shlex
import socket
import subprocess
import sys
import time

REPLY_TIMEOUT = 60.0      # seconds for one reply; a step runs one frame


def die(msg):
    print(f"FATAL: {msg}", file=sys.stderr)
    sys.exit(2)


def kv(line):
    """The `key=value` words of a reply as a dict; other words are left out."""
    return dict(word.split("=", 1) for word in line.split() if "=" in word)


def host_path(path):
    """An absolute path the Windows build of a side can open: an MSYS python gives /c/..."""
    path = os.path.abspath(path).replace("\\", "/")
    parts = path.split("/")
    if path.startswith("/") and len(parts) > 2 and len(parts[1]) == 1:
        return f"{parts[1].upper()}:/{'/'.join(parts[2:])}"
    return path


class Side:
    """A process with a co-sim server on `port`, parked at every frame cut until the next step.

    `env` holds extra KEY=VALUE words. With `log` its stdout and stderr go to that file. The
    process is started through subprocess.Popen, which coord.Children records.
    """

    def __init__(self, name, port, cmd, env=(), log=None):
        self.name, self.port = name, port
        self.sock, self.buf = None, b""
        full = dict(os.environ, SNES_COSIM_PORT=str(port), SNES_COSIM_STRIDE="1")
        for word in env:
            key, _, value = word.partition("=")
            full[key] = value
        # No window, no audio device and no worker threads: the run must be deterministic.
        full.setdefault("SNESRECOMP_HEADLESS", "1")
        full.setdefault("SNESRECOMP_NO_AUDIO", "1")
        out = open(log, "wb") if log else None
        try:
            self.proc = subprocess.Popen(shlex.split(cmd), env=full, stdout=out,
                                         stderr=subprocess.STDOUT if out else None)
        finally:
            if out:
                out.close()

    def connect(self, timeout=60.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                self.sock = socket.create_connection(("127.0.0.1", self.port), timeout=5)
                self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                self.sock.settimeout(REPLY_TIMEOUT)
                return
            except OSError:
                if self.proc.poll() is not None:
                    die(f"{self.name}: process exited (code {self.proc.returncode}) before connect")
                time.sleep(0.3)
        die(f"{self.name}: could not connect to port {self.port} within {timeout:.0f} s")

    def cmd(self, line):
        self.sock.sendall(line.encode() + b"\n")
        while b"\n" not in self.buf:
            try:
                chunk = self.sock.recv(4096)
            except TimeoutError:
                die(f"{self.name}: no reply to '{line}' within {REPLY_TIMEOUT:.0f} s")
            if not chunk:
                die(f"{self.name}: connection closed unexpectedly")
            self.buf += chunk
        reply, self.buf = self.buf.split(b"\n", 1)
        return reply.decode(errors="replace").strip()

    def close(self):
        if self.sock:
            self.sock.close()
        if self.proc.poll() is None:
            self.proc.terminate()
