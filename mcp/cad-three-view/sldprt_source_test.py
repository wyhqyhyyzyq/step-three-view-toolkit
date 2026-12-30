"""Source inventory regressions. SLDPRT_CASES optionally supplies public SLDPRT files."""
import os
import struct
import sys
import unittest
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
EXTRA = ROOT / "extras" / "sldprt"
if EXTRA.is_dir():
    sys.path.insert(0, str(EXTRA))
    import sldprt_source as src
    from sldprt2step_lib.xt.reader import Node, XtFile


def header(names):
    def string(s):
        return b"\xff\xfe\xff" + bytes([len(s)]) + s.encode("utf-16le")

    data = b"\xff\xff\x01\0\x13\0dmConfigMgrHeader_c" + struct.pack("<H", len(names))
    for i, name in enumerate(names):
        data += b"\x03\x80" if i else b"\xff\xff\x01\0\x10\0dmConfigHeader_c"
        data += struct.pack("<I", i == 0) + string(name) + struct.pack("<II", i, 75 + i)
        data += string(name) + bytes(8) + string("") * 2 + bytes(4)
    return data + bytes(4)


def two_bodies():
    # Minimal graph to exercise counting only. No STEP or geometry is generated.
    xt = XtFile()
    xt.partition = True
    xt.root_index = 1
    xt.nodes[1] = Node(1, 101, dict(body=2))
    for n in (2, 7):
        xt.nodes[n] = Node(n, 12, dict(owner=1, body_type=1, region=n + 1, next=7 if n == 2 else 0))
        xt.nodes[n + 1] = Node(n + 1, 19, dict(body=n, shell=n + 2, next=0, type="S"))
        xt.nodes[n + 2] = Node(n + 2, 13, dict(region=n + 1, body=n, next=0, face=n + 3, front_face=0))
        xt.nodes[n + 3] = Node(n + 3, 14, dict(surface=n + 4, next=0, shell=n + 2))
        xt.nodes[n + 4] = Node(n + 4, 51, dict(radius=n / 1000))
    return xt


@unittest.skipUnless(EXTRA.is_dir(), "professional only")
class SourceTests(unittest.TestCase):
    def test_multiple_configurations_and_stamp_conflicts_blocked(self):
        for names in (["默认", "Variant"], ["Default"]):
            streams = {"Contents/Definition": bytes(20) + src.PART_GUID,
                       "Contents/CMgrHdr2": header(names), "ModelStamps": bytes(12)}
            with patch.object(src, "_modern", return_value=streams), TemporaryDirectory(dir=ROOT) as temp:
                path = Path(temp) / "case.SlDpRt"
                path.write_bytes(bytes(1024))
                result = src.inspect_source(path)
            self.assertFalse(result["accepted"])
            self.assertEqual([x["name"] for x in result["configurations"]], names)
            self.assertIn("多配置" if len(names) == 2 else "版本戳", result["warnings"][0])

    def test_assembly_and_drawing_guid_rejected_even_with_part_suffix(self):
        with TemporaryDirectory(dir=ROOT) as temp:
            path = Path(temp) / "fake.SLDPRT"
            path.write_bytes(bytes(1024))
            for kind in (b"6", b"4"):
                streams = {"Contents/Definition": bytes(20) + kind + src.PART_GUID[1:]}
                with patch.object(src, "_modern", return_value=streams):
                    result = src.inspect_source(path)
                self.assertFalse(result["accepted"])
                self.assertIn("文档类型", result["warnings"][0])

    def test_two_body_inventory_and_no_orphan_body(self):
        xt = two_bodies()
        with patch.object(src, "read_xt", return_value=xt):
            report = src._inventory(b"graph fixture")
            self.assertEqual((report["solids"], report["faces"]), (2, 2))
            self.assertEqual(report["cylinder_radii_mm"], [2, 7])
            xt.nodes[2].f["next"] = 0
            with self.assertRaisesRegex(ValueError, "BODY"):
                src._inventory(b"orphan")

    def test_mesh_sheet_assembly_and_cycle_are_rejected(self):
        for index, key, value in ((7, "mesh", 1), (7, "body_type", 3), (1, "assembly", 7), (7, "next", 2)):
            xt = two_bodies()
            xt.nodes[index].f[key] = value
            with patch.object(src, "read_xt", return_value=xt), self.assertRaises(ValueError):
                src._inventory(b"bad topology")

    def test_truncated_overrun_and_trailing_data(self):
        payload = zlib.compress(bytes(256))
        for data, size in ((payload[:-1], 256), (payload, 255), (payload + b"x", 256)):
            with self.assertRaises(ValueError):
                src._inflate(data, size, 15)
        with self.assertRaises(ValueError):
            src._modern(bytes(1024))

    def test_another_physical_partition_cannot_steal_selection(self):
        from sldprt2step_lib.container import Extraction, Transmit

        candidates = Extraction("sw3d", [Transmit("sw3d", "test", "partition", "", v)
                                         for v in (b"primary", b"other")])
        with patch.object(src, "extract_transmits", return_value=candidates), \
                patch.object(src, "read_xt", return_value=two_bodies()), self.assertRaisesRegex(ValueError, "其他 XT"):
            src._verify_candidates(b"fixture", b"primary")

    @unittest.skipUnless(os.environ.get("SLDPRT_CASES"), "external public samples not supplied")
    def test_21_public_source_files_only(self):
        inputs = Path(os.environ["SLDPRT_CASES"])
        results = {p.stem: src.inspect_source(p) for p in inputs.iterdir() if p.suffix.lower() == ".sldprt"}
        self.assertEqual(len({r["sha256"] for r in results.values()}), 21)
        self.assertEqual([k for k, r in results.items() if not r["accepted"]], ["two_configurations"])
        self.assertEqual([c["name"] for c in results["two_configurations"]["configurations"]], ["Défaut", "Variante"])
        self.assertEqual(results["FTC11"]["faces"], 6)
        self.assertEqual(results["FTC11"]["surfaces"], {"TORUS": 2, "CYLINDER": 2, "PLANE": 2})
        self.assertEqual(results["C10_cube_shell_1mm"]["container"], "ole2")
        self.assertEqual([b["faces"] for b in results["extrude_up_to_vertex_high"]["bodies"]], [6, 8])

    @unittest.skipUnless(os.environ.get("SLDPRT_CASES"), "external public samples not supplied")
    def test_damaged_real_stream_and_missing_directory(self):
        inputs = Path(os.environ["SLDPRT_CASES"])
        original = next(p for p in inputs.iterdir() if p.stem == "FTC11" and p.suffix.lower() == ".sldprt")
        raw = original.read_bytes()
        # Flip a byte of the compressed XT stream without changing its metadata.
        # Filler records also use the partition's name. Match the directory's XT data.
        label = "Contents/Config-0-Partition"
        xt = src._partitions(src._modern(raw)[label])
        selected, = [t for t in src.extract_transmits(raw).partitions() if t.data == xt]
        i = int(selected.location.split("@")[1]) + 26 + len(label) + 32
        damaged = raw[:i] + bytes([raw[i] ^ 1]) + raw[i + 1:]
        with TemporaryDirectory(dir=ROOT) as temp:
            target = Path(temp) / "copy.sldprt"
            for data in (damaged, raw[:len(raw) // 2]):
                target.write_bytes(data)
                result = src.inspect_source(target)
                self.assertFalse(result["accepted"])
                self.assertTrue(result["warnings"])
        self.assertEqual(raw, original.read_bytes())


if __name__ == "__main__":
    unittest.main()
