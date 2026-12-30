"""Professional workflow only. Both independent B-rep conversions must agree."""
import hashlib
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENDOR = HERE / "sldprt_vendor"
SOURCE_LIMIT = 128 << 20
STEP_LIMIT = 256 << 20
MEMORY = 2 << 30
TIMEOUT = {"source": 45, "independent": 120, "native": 120, "geometry": 180}
REQUEST_STEP = "请索取指定配置的原生导出 STEP。"


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _dependencies():
    manifest = VENDOR / "SHA256SUMS"
    if not manifest.is_file() or _sha(manifest) != "f9d04d0fe22bcc507249a7bac02051cad476442dd656d58e06751f60603c4ae3":
        raise ValueError("专业版转换库清单已改变。")
    for row in manifest.read_text("utf-8").splitlines():
        digest, name = row.split("  ", 1)
        path = VENDOR / name
        if path.resolve() != path or not path.is_file() or _sha(path) != digest:
            raise ValueError(f"专业版转换库缺失或版本不符 {name}。")
    exe = "node.exe" if os.name == "nt" else "node"
    configured = os.environ.get("CAD_SLDPRT_NODE")
    candidates = ([Path(configured)] if configured else
                  [Path(d) / exe for d in os.get_exec_path() if Path(d).is_absolute()])
    for path in candidates:
        if path.is_absolute() and path.name.lower() == exe and path.is_file():
            return path.resolve()
    raise ValueError("缺少 Node.js 18+，请设置 CAD_SLDPRT_NODE 为可信 node 可执行文件的绝对路径。")


@contextmanager
def _limit(child, *, drawing=False):
    """No file is opened by the parsers until the parent releases the stdin gate."""
    if os.name != "nt":
        try:
            if not drawing:
                import resource
                resource.prlimit(child.pid, resource.RLIMIT_AS, (MEMORY, MEMORY))
                resource.prlimit(child.pid, resource.RLIMIT_FSIZE, (STEP_LIMIT, STEP_LIMIT))
            yield
        finally:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        return

    import ctypes as c
    from ctypes import wintypes as w

    class Basic(c.Structure):
        _fields_ = [("process_time", c.c_int64), ("job_time", c.c_int64), ("flags", w.DWORD),
                    ("min_ws", c.c_size_t), ("max_ws", c.c_size_t), ("processes", w.DWORD),
                    ("affinity", c.c_size_t), ("priority", w.DWORD), ("scheduling", w.DWORD)]

    class Extended(c.Structure):
        _fields_ = [("basic", Basic), ("io_counters", c.c_uint64 * 6),
                    ("process_memory", c.c_size_t), ("job_memory", c.c_size_t),
                    ("peak_process", c.c_size_t), ("peak_job", c.c_size_t)]

    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = w.HANDLE
    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise c.WinError(c.get_last_error())
    try:
        limits = Extended()
        # Allow the Windows venv launcher and its Python child.
        # KILL_ON_JOB_CLOSE | PROCESS_MEMORY | ACTIVE_PROCESS
        limits.basic.flags = 0x2000
        if not drawing:
            limits.basic.flags, limits.basic.processes, limits.process_memory = 0x2108, 2, MEMORY
        if not kernel.SetInformationJobObject(w.HANDLE(job), 9, c.byref(limits), c.sizeof(limits)):
            raise c.WinError(c.get_last_error())
        if not kernel.AssignProcessToJobObject(w.HANDLE(job), w.HANDLE(int(child._handle))):
            raise c.WinError(c.get_last_error())
        try:
            yield
        finally:
            # Waiting for the venv launcher alone can leave the Python child
            # holding a directory open. Join all members before cleaning files.
            kernel.TerminateJobObject(w.HANDLE(job), 1)
            counts = (w.DWORD * 12)()
            end = time.monotonic() + 5
            while kernel.QueryInformationJobObject(w.HANDLE(job), 1, c.byref(counts), c.sizeof(counts), None):
                if not counts[10] or time.monotonic() >= end:
                    break
                time.sleep(0.01)
    finally:
        kernel.CloseHandle(w.HANDLE(job))


def _worker(cmd, cwd, env, data, timeout, checkpoint, *, drawing=False):
    # Keep stdout/stderr off pipes so the deadline also covers a blocked descendant.
    with (tempfile.TemporaryFile(dir=env["TEMP"]) as log,
          subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.PIPE,
                           stdout=log if drawing else subprocess.DEVNULL, stderr=subprocess.STDOUT,
                           start_new_session=os.name != "nt",
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as p):
        try:
            with _limit(p, drawing=drawing):
                end = time.monotonic() + timeout
                checkpoint()
                p.stdin.write(data)
                p.stdin.close()
                while True:
                    checkpoint()
                    left = end - time.monotonic()
                    if left <= 0:
                        raise subprocess.TimeoutExpired(cmd, timeout)
                    try:
                        p.wait(timeout=min(0.08, left))
                        break
                    except subprocess.TimeoutExpired:
                        pass
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
        checkpoint()
        log.seek(0)
        return subprocess.CompletedProcess(cmd, p.returncode, "", log.read().decode("utf-8", "replace"))


def _run(stage, scratch, node, libs, checkpoint):
    cmd = ([str(node), "--max-old-space-size=1024", str(HERE / "native.js")] if stage == "native"
           else [sys.executable, "-I", "-B", "-X", "utf8", str(HERE / "sldprt_worker.py"), stage,
                 *(libs if stage == "geometry" else ())])
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "PATH", "LANG") if k in os.environ}
    env.update(USERPROFILE=str(scratch), HOME=str(scratch), TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch), OPENBLAS_NUM_THREADS="1")
    p = _worker(cmd, scratch, env, b"1", TIMEOUT[stage], checkpoint)
    if p.returncode:
        raise ValueError(f"子进程退出 {p.returncode}，请检查依赖、内存和文件完整性。")
    result = scratch / (stage + ".json")
    if result.stat().st_size > 32 << 20:
        raise ValueError(f"{stage} 核查报告超出 32 MiB。")
    data = json.loads(result.read_text("utf-8"))
    json.dumps(data, allow_nan=False)
    return data


def _stage(report, stage, scratch, node, libs, checkpoint):
    start = time.monotonic()
    timed_out = False
    try:
        data = _run(stage, scratch, node, libs, checkpoint)
        if stage in {"native", "independent"} and data.get("ok"):
            path = scratch / (stage + ".step")
            if not 0 < path.stat().st_size <= STEP_LIMIT:
                raise ValueError(f"输出为空或大于 256 MiB。")
            data["sha256"] = _sha(path)
    except subprocess.TimeoutExpired:
        timed_out = True
        data = {"error": f"超时（{TIMEOUT[stage]} s）。"}
    except (OSError, ValueError, RuntimeError) as exc:
        data = {"error": str(exc)}
    if stage in {"native", "independent"} and not data.get("ok"):
        (scratch / (stage + ".step")).unlink(missing_ok=True)
    data["elapsed_s"] = round(time.monotonic() - start, 3)
    report["stages"][stage] = data
    report["warnings"].extend(data.get("warnings", []))
    if data.get("error"):
        report["warnings"].append(f"{stage} {data['error']} {data.get('message', '')}".rstrip())
    if timed_out:
        raise ValueError("转换阶段超时，已终止本次任务。")
    return data


def _verify(stages):
    src, native, other, geo = (stages[k] for k in ("source", "native", "independent", "geometry"))
    if not (native.get("ok") and other.get("ok") and geo.get("accepted")):
        raise ValueError("未能确认两路 STEP 完整且几何一致。")
    if (native["warnings"] or other["warnings"] or any(native["step"][k] for k in
            ("fittedCurves", "fittedSurfaces", "maxError", "tolerantEdges", "maxEdgeGap"))):
        raise ValueError("转换器有近似、拟合或其他未解决警告。")
    a, b = geo["left"], geo["right"]
    if (src["partition"] != native["partition"] or src["xt_length_unit"] != native["unit"]
            or src["xt_sha256"] != native["xt_sha256"]):
        raise ValueError("原件分区、单位或 XT 数据不一致。")
    if len({src["solids"], native["solids"], native["step"]["bodies"], other["solids"],
            a["solids"], b["solids"]}) != 1:
        raise ValueError("原件与回读实体数不一致。")
    if (len({src["faces"], native["faces"], native["step"]["nativeFaces"], other["faces"], b["faces"]}) != 1
            or a["faces"] != native["step"]["faces"]):
        raise ValueError("源件、导出和读回面数不一致。")
    if a["sha256"] != native["sha256"] or b["sha256"] != other["sha256"]:
        raise ValueError("转换 STEP 回读时发生变化。")
    radii = src["cylinder_radii_mm"]
    if (any(not math.isfinite(r) or r <= 0 for r in radii)
            or radii != native["cylinder_radii_mm"]):
        raise ValueError("原始圆柱面半径不一致。")
    volume = native["volume_mm3"]
    for side in (a, b):
        side["native_volume_delta_mm3"] = abs(volume - side["volume_mm3"])
    for side in (a, b):
        values = side["cylinder_radii_mm"]
        # Periodic faces may be split at a seam. Check both directions, without rounding.
        for x, y in ((radii, values), (values, radii)):
            if any(not any(abs(r - v) <= geo["tolerance_mm"] for v in y) for r in x):
                raise ValueError("源件圆柱面与 STEP 半径不一致。")
        if not math.isclose(volume, side["volume_mm3"], rel_tol=geo["integration_relative_target"]):
            raise ValueError(f"源件体积积分与 STEP 体积相差 {side['native_volume_delta_mm3']:.9g} mm³。")


def _snapshot(source, target):
    if source.suffix.lower() != ".sldprt" or not source.is_file() or source.resolve() != source:
        raise ValueError("仅接受常规 SLDPRT 零件文件。")
    size = source.stat().st_size
    if not 512 <= size <= SOURCE_LIMIT:
        raise ValueError("SLDPRT 长度异常或超过 128 MiB。")
    with source.open("rb") as stream:
        data = stream.read(size + 1)
    if len(data) != size:
        raise ValueError("复制期间原件大小发生变化。")
    target.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def _remove(path):
    # Windows may still be releasing handles after TerminateJobObject.
    for delay in (0.05, 0.15, 0.4, 1, None):
        try:
            shutil.rmtree(path)
            return
        except OSError as exc:
            if delay is None or getattr(exc, "winerror", None) not in (5, 32, 145):
                raise
            time.sleep(delay)


@contextmanager
def _scratch(dir, prefix):
    path = tempfile.mkdtemp(dir=dir, prefix=prefix)
    try:
        yield path
    finally:
        _remove(path)


class PartJob:
    """Keep a verified STEP provisional until its drawing can be committed."""

    scratch = staticmethod(_scratch)

    def __init__(self, checkpoint):
        self.checkpoint = checkpoint
        self.folder = self.drawing = None

    def convert(self, source, folder, libs):
        self.checkpoint()
        folder.mkdir(parents=True)
        self.folder = folder
        try:
            return convert_sldprt(source, folder, libs, job=self)
        except ValueError:
            # An ordinary rejection retains just the diagnostic, never a STEP.
            if (folder / "conversion/report.json").is_file():
                self.folder = None
            raise

    def draw(self, cmd, cwd, env, data, timeout, scratch):
        self.checkpoint()
        env.update(TEMP=scratch, TMP=scratch, TMPDIR=scratch)
        return _worker(cmd, cwd, env, data.encode("utf-8"), timeout, self.checkpoint, drawing=True)

    def publish(self):
        self.checkpoint()
        if self.folder:
            (self.folder / ".pending").rename(self.folder / "conversion")

    def rollback(self):
        if self.drawing:
            _remove(self.drawing)
        if self.folder:
            _remove(self.folder)


def convert_sldprt(source: Path, output_dir: Path, libs=(), *, job=None) -> tuple[Path, dict]:
    """Publish the verified STEP and report together. A rejection publishes only a report."""
    source = Path(source).absolute()
    checkpoint = job.checkpoint if job else lambda: None
    parent = Path(output_dir).resolve(strict=True)
    final = parent / "conversion"
    if final.exists() or final.is_symlink():
        raise ValueError("本次转换目录已存在，禁止复用。")
    path = final / "report.json"
    report = dict(source=str(source), report=str(path), accepted=False, manual_review_required=True,
                  review_required=True, status="rejected", stages={}, warnings=[],
                  converters={"solidworks-converters": "8dabea05ec22a614c14e3f9930206e3d8ef44bc3",
                              "sldprt2step": "fa954124f4f126e0c465c8f96454978ac80b812e"})
    with _scratch(dir=parent, prefix=".part-") as tmp:
        scratch = Path(tmp)
        dest = scratch / "deliver"
        dest.mkdir()
        try:
            snap = scratch / "input.sldprt"
            report["source_sha256"] = _snapshot(source, snap)
            node = _dependencies()
            src = _stage(report, "source", scratch, node, libs, checkpoint)
            if not src.get("accepted") or src.get("sha256") != report["source_sha256"]:
                raise ValueError("无法确认源件配置和实体范围。")
            for name in ("independent", "native"):
                _stage(report, name, scratch, node, libs, checkpoint)
            if not any(report["stages"][name].get("ok") for name in ("independent", "native")):
                raise ValueError("两路均无可回读的 STEP。")
            _stage(report, "geometry", scratch, node, libs, checkpoint)
            _verify(report["stages"])
            # Only after both solid reconstructions agree. Retain the native face
            # count where possible so periodic seam edges do not become extra
            # projection edges. Keep the source frame if a rotation was needed.
            stages = report["stages"]
            split = stages["native"]["step"]["faces"] != src["faces"]
            same_frame = stages["geometry"]["right_to_left_mm"] == [
                [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]]
            selected = "independent" if split and same_frame else "native"
            report["selected_stage"] = selected
            report["selection_reason"] = ("两路核对通过，同坐标系下保留原始面数以减少周期缝线。"
                                          if selected == "independent" else "两路核对通过，保留原始坐标系。")
            step = scratch / (selected + ".step")
            if (_sha(source) != report["source_sha256"] or _sha(snap) != report["source_sha256"]
                    or _sha(step) != stages[selected]["sha256"]):
                raise ValueError("输入或转换件发生变化。")
            step.rename(dest / "part.step")
            report.update(step=str(final / "part.step"), step_sha256=stages[selected]["sha256"],
                          accepted=True, status="review_required")
            report["warnings"].append("已核对两路 B-rep，请人工确认配置、孔槽、尺寸基准与原生设计意图。")
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            report["warnings"].extend([str(exc), REQUEST_STEP])
        with (dest / path.name).open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, allow_nan=False, indent=2)
        checkpoint()
        if job and report["accepted"]:
            final = parent / ".pending"
        dest.rename(final)
    if not report["accepted"]:
        raise ValueError(f"SLDPRT 拒收。{report['warnings'][0]} {REQUEST_STEP} 核查报告 {path}")
    return final / "part.step", report
