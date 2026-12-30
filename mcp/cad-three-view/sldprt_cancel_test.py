"""Exercise real stdio cancellation while the server and the old drawing stay live."""
import asyncio
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from contextlib import contextmanager
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
CASES = os.environ.get("SLDPRT_CASES")


@contextmanager
def hold_directory(path):
    """Simulate a scanner delaying the final Windows directory rename."""
    import ctypes as c
    from ctypes import wintypes as w

    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = w.HANDLE
    handle = kernel.CreateFileW(str(path), 1, 3, None, 3, 0x02000000, None)
    if handle == w.HANDLE(-1).value:
        raise c.WinError(c.get_last_error())
    try:
        yield
    finally:
        kernel.CloseHandle(w.HANDLE(handle))


async def wait_for(get):
    async with asyncio.timeout(120):
        while not (result := get()):
            await asyncio.sleep(0.01)
        return result


@unittest.skipUnless(CASES and os.environ.get("SLDPRT_FULL_TEST") == "1" and find_spec("mcp")
                     and (HERE.parents[1] / "extras/sldprt").is_dir(), "requires professional, MCP and public FTC11")
class CancellationTests(unittest.IsolatedAsyncioTestCase):
    async def start(self, *, timeout=False):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.out = self.root / "output"
        source = next(p for p in Path(CASES).iterdir() if p.name.lower() == "ftc11.sldprt")
        shutil.copyfile(source, self.root / source.name)
        self.args = {"name": "cad_auto_three_view", "arguments": {"source": source.name, "mode": "professional"}}
        cmd = [sys.executable, "-B", "-X", "utf8", str(HERE / "server.py")]
        if timeout:
            # Shorten only the clock for the test. The workers and transport are real.
            cmd[-1:] = ["-c", "import project,runpy; project.JOB_TIMEOUT=1; "
                               "runpy.run_path('server.py',run_name='__main__')"]
        self.proc = await asyncio.create_subprocess_exec(
            *cmd, "--workspace", str(self.root), cwd=HERE, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.addAsyncCleanup(self.stop)
        await self.send("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                       "clientInfo": {"name": "regression", "version": "1"}}, 1)
        await self.receive(1)
        await self.send("notifications/initialized", {})

    async def stop(self):
        self.proc.stdin.close()
        try:
            self.assertEqual(await asyncio.wait_for(self.proc.wait(), 30), 0)
        except TimeoutError:
            self.proc.kill()
            await self.proc.wait()
            raise

    async def send(self, method, params, ident=None):
        message = dict(jsonrpc="2.0", method=method, params=params)
        if ident is not None:
            message["id"] = ident
        self.proc.stdin.write((json.dumps(message) + "\n").encode())
        await self.proc.stdin.drain()

    async def receive(self, ident, cancelled=None):
        async with asyncio.timeout(120):
            while True:
                msg = json.loads(await self.proc.stdout.readline())
                if "id" not in msg:
                    continue
                if cancelled is not None and msg["id"] == cancelled:
                    self.assertIn("error", msg)
                    continue
                self.assertEqual(msg["id"], ident)
                return msg["result"]

    def inventory(self):
        return {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in self.out.rglob("*") if p.is_file()}

    async def test_timeout(self):
        await self.start(timeout=True)
        await self.send("tools/call", self.args, 2)
        result = await self.receive(2)
        self.assertTrue(result["isError"])
        self.assertIn("总时限", result["content"][0]["text"])
        self.assertFalse(list(self.out.glob("*")))

    async def test_cancel_and_rerun(self):
        await self.start()
        await self.send("tools/call", self.args, 2)
        self.assertFalse((await self.receive(2))["isError"])
        old = self.inventory()
        self.assertTrue(any(p.suffix == ".pdf" for p in old))
        dirs = set(self.out.iterdir())
        for ident, phase in [(3, "convert"), (5, "draw"), (7, "publish")]:
            if phase == "publish" and os.name != "nt":
                continue
            await self.send("tools/call", self.args, ident)
            if phase == "convert":
                await wait_for(lambda: next(self.out.glob("import-*/.part-*/input.sldprt"), None))
            else:
                stage = await wait_for(lambda: next(self.out.glob(".cad-*/result"), None))
                if phase == "draw":
                    await wait_for(lambda: (stage / "geometry.json").exists())
            start = time.monotonic()
            if phase == "publish":
                with hold_directory(stage):
                    await wait_for(lambda: any(p not in old for p in self.out.glob("import-*/conversion/report.json")))
                    start = time.monotonic()
                    await self.send("notifications/cancelled", {"requestId": ident})
                    await asyncio.sleep(0.02)
            else:
                await self.send("notifications/cancelled", {"requestId": ident})
            await self.send("ping", {}, ident + 1)
            await self.receive(ident + 1, ident)
            await asyncio.wait_for(wait_for(lambda: set(self.out.iterdir()) == dirs), 15)
            self.assertEqual(self.inventory(), old)
            print(phase, "cleaned", round(time.monotonic() - start, 3), "s, preserved", len(old), flush=True)
        await self.send("tools/call", self.args, 9)
        self.assertFalse((await self.receive(9))["isError"])
        self.assertEqual(len(list(self.out.glob("auto-*/sheet.pdf"))), 2)
        self.assertLessEqual(old.items(), self.inventory().items())


if __name__ == "__main__":
    unittest.main()
