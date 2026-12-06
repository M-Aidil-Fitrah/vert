"""Run jobs in parallel worker threads."""
import errno
import os
import shutil
import signal
import subprocess
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal, Optional

from vert import history
from vert.engine import actions
from vert.engine.ffmpeg import VIDEO_OUTPUTS
from vert.engine.job import DIR_KINDS, Job
from vert.i18n import _
from vert.naming import unique_path

Status = Literal["waiting", "running", "done", "failed", "cancelled"]

MAX_VIDEO = 2
MAX_DOCUMENT = 1


@dataclass
class JobState:
    status: Status = "waiting"
    progress: Optional[float] = None
    error: Optional[str] = None
    log: str = ""
    outputs: list[Path] = field(default_factory=list)
    input_bytes: Optional[int] = None
    output_bytes: Optional[int] = None
    history_id: Optional[str] = None


def path_size(path: Path) -> int:
    """Bytes in a file, or in everything under a folder (symlinks not followed)."""
    try:
        if path.is_symlink() or path.is_file():
            return path.lstat().st_size
        total = 0
        for root, _dirs, files in os.walk(path):
            for name in files:
                try:
                    total += os.lstat(os.path.join(root, name)).st_size
                except OSError:
                    pass
        return total
    except OSError:
        return 0


def _group(job: Job) -> Optional[str]:
    if job.kind == "document":
        return "document"
    if job.kind == "ffmpeg" and job.preset.output in VIDEO_OUTPUTS and job.preset.output != "mkv":
        return "video"
    return None


def _limit(group: Optional[str]) -> Optional[int]:
    return {"video": MAX_VIDEO, "document": MAX_DOCUMENT}.get(group)


def _remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path, ignore_errors=True)
    else:
        path.unlink(missing_ok=True)


def _explain(stderr: str, folder: Path) -> str:
    low = stderr.lower()
    if "no space left" in low:
        return _("Not enough disk space")
    if "permission denied" in low:
        return _("No permission to write to {folder}").format(folder=folder)
    lines = [ln.strip() for ln in stderr.splitlines() if ln.strip()]
    return (lines[-1] if lines else _("The converter stopped unexpectedly"))[:200]


def _explain_oserror(exc: OSError, folder: Path) -> str:
    if exc.errno == errno.ENOSPC:
        return _("Not enough disk space")
    if exc.errno in (errno.EACCES, errno.EPERM, errno.EROFS):
        return _("No permission to write to {folder}").format(folder=folder)
    return str(exc)[:200]


def _move_no_clobber(src: Path, target: Path) -> Path:
    """Move src to target without ever replacing an existing file."""
    while True:
        try:
            os.link(src, target)
        except FileExistsError:
            target = unique_path(target.parent, target.name)
            continue
        except OSError:
            # Filesystems without hard links (FAT, some network mounts).
            if target.exists() or target.is_symlink():
                target = unique_path(target.parent, target.name)
            os.replace(src, target)
            return target
        src.unlink()
        return target


def _office_ext(job: Job) -> str:
    """Extension LibreOffice gives its output (independent of the user's template)."""
    output = job.preset.output
    return job.inputs[0].suffix.lstrip(".") if output == "same" else output


def _size_note(job: Job, outputs: list[Path]) -> Optional[str]:
    target = job.preset.options.get("target_mb")
    if not target or not outputs:
        return None
    size_mb = outputs[0].stat().st_size / (1024 * 1024)
    if size_mb <= float(target):
        return None
    return _("The result is {size:.0f} MB, larger than the {target:g} MB target. "
             "Try a shorter video.").format(size=size_mb, target=float(target))


def _write_private(path: Path, text: str) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)


def _move_no_clobber_any(src: Path, target: Path) -> Path:
    if src.is_dir() and not src.is_symlink():
        return _move_folder_no_clobber(src, target)
    return _move_no_clobber(src, target)


def _move_folder_no_clobber(src_dir: Path, target: Path) -> Path:
    """Move the contents of src_dir into a brand-new folder at target (or "target (n)")."""
    while True:
        try:
            target.mkdir()
            break
        except FileExistsError:
            target = unique_path(target.parent, target.name)
    for child in src_dir.iterdir():
        os.replace(child, target / child.name)
    src_dir.rmdir()
    return target


class _Cancelled(Exception):
    pass


class Runner:
    def __init__(self, jobs: list[Job], max_jobs: int,
                 on_update: Callable[[int, JobState], None]):
        self.jobs = jobs
        self.max_jobs = max_jobs or os.cpu_count() or 2
        self.on_update = on_update
        self.states = [JobState() for _job in jobs]
        self._cond = threading.Condition()
        self._running: dict[int, Optional[subprocess.Popen]] = {}
        self._cancelled = False
        self._cancelled_jobs: set[int] = set()
        self._threads: list[threading.Thread] = []
        self._scheduler: Optional[threading.Thread] = None

    # -- public -------------------------------------------------------------
    def start(self) -> None:
        self._scheduler = threading.Thread(target=self._schedule, daemon=True)
        self._scheduler.start()

    def cancel(self) -> None:
        with self._cond:
            self._cancelled = True
            procs = [p for p in self._running.values() if p is not None]
            self._cond.notify_all()
        for proc in procs:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass

    def cancel_job(self, index: int) -> None:
        """Stop one file; the others keep going."""
        with self._cond:
            self._cancelled_jobs.add(index)
            proc = self._running.get(index)
            self._cond.notify_all()
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass

    def _is_cancelled(self, index: int) -> bool:
        return self._cancelled or index in self._cancelled_jobs

    def shutdown(self) -> None:
        """Cancel, wait for workers to clean up, and remove any stray temp files."""
        self.cancel()
        self.wait()
        for job, state in zip(self.jobs, self.states):
            if state.status != "done":
                _remove(job.tmp)

    def wait(self) -> list[JobState]:
        if self._scheduler:
            self._scheduler.join()
        for t in self._threads:
            t.join()
        return self.states

    # -- scheduling ---------------------------------------------------------
    def _emit(self, index: int) -> None:
        self.on_update(index, self.states[index])

    def _can_start(self, index: int) -> bool:
        if len(self._running) >= self.max_jobs:
            return False
        group = _group(self.jobs[index])
        limit = _limit(group)
        if limit is None:
            return True
        active = sum(1 for i in self._running if _group(self.jobs[i]) == group)
        return active < limit

    def _schedule(self) -> None:
        pending = list(range(len(self.jobs)))
        while True:
            with self._cond:
                if self._cancelled:
                    for i in pending:
                        self.states[i].status = "cancelled"
                        self._emit(i)
                    return
                for i in [i for i in pending if i in self._cancelled_jobs]:
                    pending.remove(i)
                    self.states[i].status = "cancelled"
                    self._emit(i)
                if not pending:
                    return
                startable = next((i for i in pending if self._can_start(i)), None)
                if startable is None:
                    self._cond.wait(0.2)
                    continue
                pending.remove(startable)
                self._running[startable] = None
            thread = threading.Thread(target=self._work, args=(startable,), daemon=True)
            self._threads.append(thread)
            thread.start()

    # -- one job ------------------------------------------------------------
    def _work(self, index: int) -> None:
        job, state = self.jobs[index], self.states[index]
        state.status = "running"
        state.input_bytes = sum(path_size(p) for p in job.inputs)
        self._emit(index)
        try:
            self._execute(index, job, state)
            if self._is_cancelled(index):
                raise _Cancelled
            state.outputs = self._finalize(job)
            state.output_bytes = sum(path_size(p) for p in state.outputs)
            state.progress = 1.0
            state.status = "done"
            state.error = _size_note(job, state.outputs)
            state.history_id = history.record(job.preset, job.inputs, state.outputs,
                                              (state.input_bytes, state.output_bytes))
            try:
                actions.apply(job.preset.after, job.inputs)
            except OSError as exc:
                state.error = _("Converted, but the original could not be handled: {error}"
                                ).format(error=exc)
        except _Cancelled:
            _remove(job.tmp)
            state.status = "cancelled"
        except OSError as exc:
            _remove(job.tmp)
            state.status = "failed"
            state.error = _explain_oserror(exc, job.final.parent)
        except RuntimeError as exc:
            _remove(job.tmp)
            state.status = "failed"
            state.error = str(exc)
        finally:
            for extra in job.extra_tmp:
                _remove(extra)
            with self._cond:
                self._running.pop(index, None)
                self._cond.notify_all()
            self._emit(index)

    def _execute(self, index: int, job: Job, state: JobState) -> None:
        job.final.parent.mkdir(parents=True, exist_ok=True)
        if job.kind in DIR_KINDS:
            job.tmp.mkdir()
        try:
            for path, text in job.secret_files.items():
                _write_private(Path(path), text)
            for step, argv in enumerate([job.argv, *job.then]):
                self._run_step(index, job, state, argv, track_progress=step == 0)
        finally:
            for path in job.secret_files:
                Path(path).unlink(missing_ok=True)

    def _run_step(self, index: int, job: Job, state: JobState, argv: list[str],
                  track_progress: bool) -> None:
        with self._cond:
            if self._is_cancelled(index):
                raise _Cancelled
            proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    stdin=subprocess.DEVNULL, text=True, errors="replace",
                                    start_new_session=True, cwd=job.cwd)
            self._running[index] = proc
        err_chunks: list[str] = []
        reader = threading.Thread(target=lambda: err_chunks.append(proc.stderr.read()),
                                  daemon=True)
        reader.start()
        for line in proc.stdout:
            if (track_progress and job.kind == "ffmpeg" and job.duration_s
                    and line.startswith("out_time_us=")):
                try:
                    seconds = int(line.split("=", 1)[1]) / 1_000_000
                except ValueError:
                    continue
                state.progress = max(0.0, min(seconds / job.duration_s, 0.99))
                self._emit(index)
        code = proc.wait()
        reader.join()
        state.log += "".join(err_chunks)
        if self._is_cancelled(index):
            raise _Cancelled
        if code != 0:
            raise RuntimeError(_explain(state.log, job.final.parent))

    def _finalize(self, job: Job) -> list[Path]:
        if job.kind == "extract":
            children = list(job.tmp.iterdir())
            if len(children) == 1:
                # The archive holds one folder (or file): bring it out as is.
                only = children[0]
                target = _move_no_clobber_any(only, job.final.parent / only.name)
                job.tmp.rmdir()
                return [target]
            return [_move_folder_no_clobber(job.tmp, job.final)]
        if job.kind == "pdf":
            outputs = []
            for page in sorted(job.tmp.iterdir()):
                outputs.append(_move_no_clobber(page, job.final.parent / page.name))
            job.tmp.rmdir()
            return outputs
        produced = job.tmp
        if job.kind == "document":
            produced = job.tmp / f"{job.inputs[0].stem}.{_office_ext(job)}"
            if not produced.exists():
                raise RuntimeError(_("LibreOffice did not produce the file"))
        target = _move_no_clobber(produced, job.final)
        if job.kind == "document":
            _remove(job.tmp)
        return [target]
