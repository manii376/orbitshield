"""M5.3 Parallel screening: a small pool of persistent worker processes.

SGP4 (python-sgp4's C extension) holds the GIL, so threads don't speed it up: chunks of candidates are
screened in separate processes. Workers are started as `python -m orbitshield.screening.workers`
and talk over their stdin/stdout pipes (length-prefixed pickles). Unlike multiprocessing's spawn on
Windows, this never re-imports the caller's main script, so engine users don't need an
`if __name__ == "__main__":` guard.

The pool starts on first use (~2 s to import the engine in each worker) and is reused by later screens.
If a worker fails, the pool is shut down and the remaining chunks run in this process, so a screen
never fails because of the pool. Chunks are independent and results keep their order, so the
answer is the same as a serial screen.
"""

import atexit
import logging
import pickle
import queue
import struct
import subprocess
import sys
import threading

log = logging.getLogger(__name__)

_HEADER = struct.Struct("<Q")


def _send(stream, obj) -> None:
    data = pickle.dumps(obj, protocol=pickle.HIGHEST_PROTOCOL)
    stream.write(_HEADER.pack(len(data)))
    stream.write(data)
    stream.flush()


def _recv(stream):
    head = stream.read(_HEADER.size)
    if len(head) < _HEADER.size:
        raise EOFError("worker pipe closed")
    (n,) = _HEADER.unpack(head)
    data = stream.read(n)
    if len(data) < n:
        raise EOFError("worker pipe closed mid-message")
    return pickle.loads(data)


class WorkerError(RuntimeError):
    pass


class _Pool:
    def __init__(self, n: int):
        self.procs = [subprocess.Popen([sys.executable, "-m", "orbitshield.screening.workers"],
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE) for _ in range(n)]

    def map(self, tasks: list) -> list:
        """Results of screen_chunk(*task), in task order. Raises WorkerError if any worker fails."""
        todo: queue.Queue = queue.Queue()
        for i, task in enumerate(tasks):
            todo.put((i, task))
        results: list = [None] * len(tasks)
        errors: list[str] = []

        def drive(proc):
            while not errors:
                try:
                    i, task = todo.get_nowait()
                except queue.Empty:
                    return
                try:
                    _send(proc.stdin, task)
                    status, value = _recv(proc.stdout)
                except (OSError, EOFError, pickle.PickleError) as exc:
                    errors.append(f"worker {proc.pid}: {exc}")
                    return
                if status != "ok":
                    errors.append(f"worker {proc.pid}: {value}")
                    return
                results[i] = value

        threads = [threading.Thread(target=drive, args=(p,), daemon=True) for p in self.procs]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        if errors:
            raise WorkerError("; ".join(errors))
        return results

    def close(self) -> None:
        for p in self.procs:
            try:
                p.stdin.close()
                p.wait(timeout=5)
            except Exception:
                p.kill()


_pool: _Pool | None = None
_lock = threading.Lock()  # one screen at a time uses the pool


def _close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


atexit.register(_close_pool)


def run_chunks(tasks: list, workers: int) -> tuple[list, int]:
    """screen_chunk(*task) for every task, in order, on `workers` processes (1: in this process).
    Returns (results, processes used)."""
    from orbitshield.screening.screen import screen_chunk  # here, not at module level: screen imports us

    global _pool
    n = min(workers, len(tasks))
    if n > 1:
        with _lock:
            try:
                if _pool is None or len(_pool.procs) != workers:
                    _close_pool()
                    _pool = _Pool(workers)
                return _pool.map(tasks), n
            except (WorkerError, OSError) as exc:
                log.warning("parallel screening failed (%s); screening in this process instead", exc)
                _close_pool()
    return [screen_chunk(*task) for task in tasks], 1


def _serve() -> None:
    """Worker loop: read a task, screen it, send ("ok", result) or ("error", traceback)."""
    import traceback

    from orbitshield.screening.screen import screen_chunk

    stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
    sys.stdout = sys.stderr  # stray prints must never corrupt the protocol stream
    while True:
        try:
            task = _recv(stdin)
        except EOFError:
            return
        try:
            reply = ("ok", screen_chunk(*task))
        except Exception:
            reply = ("error", traceback.format_exc())
        _send(stdout, reply)


if __name__ == "__main__":
    _serve()
