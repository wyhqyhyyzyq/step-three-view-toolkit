"""Read the source inventory before either converter elects a partition.

Container layout, stream framing and configuration fields follow the upstream
solidworks-converters (modern.js, ole.js, partition.js, select.js), Apache 2.0.
The Python checks below reject recovery scans, ambiguous choices and dropped
topology. Run only inside the time- and memory-limited conversion worker.
"""
from __future__ import annotations

import hashlib
import math
import re
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "sldprt_vendor" / "sldprt2step"))
from sldprt2step_lib.container.blobs import MARKER
from sldprt2step_lib.container.container import extract_transmits
from sldprt2step_lib.container.ole_cfb import OleContainerParser
from sldprt2step_lib.xt.reader import XtError, read_xt

MAX_BYTES = 128 * 1024 * 1024
PART_GUID = bytes.fromhex("303da383c527ce11bfd400400513bb57")


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _inflate(data, size, wbits):
    _check(size <= MAX_BYTES, "压缩流超过限制")
    decoder = zlib.decompressobj(wbits)
    result = decoder.decompress(data, size + 1)
    _check(decoder.eof and not decoder.unused_data and len(result) == size, "压缩流损坏或不完整")
    return result


def _modern(raw):
    # The central directory uses a per-document signature and offsets from byte 8.
    # Padding contains false end records. Only the self-consistent one is valid.
    _check(raw[4:8] == b"\x00\x00\x00\x04", "无法识别 SW3D 文件头")
    matches = []
    for pos in range(len(raw) - 22, max(7, len(raw) - 65536), -1):
        if raw[pos + 4:pos + 8] != bytes(4):
            continue
        count, repeated, size, start, comment = struct.unpack_from("<HHIIH", raw, pos + 8)
        if count == repeated and count > 0 and not comment and start + 8 + size == pos:
            matches.append((count, start + 8, pos))
    _check(len(matches) == 1, "SW3D 中央目录缺失或不唯一")
    count, start, end = matches[0]
    offset, total, key = start, 0, raw[7] & 7
    streams, spans = {}, []
    signature, local_signature = raw[start:start + 4], None

    def record(p):
        if p + 46 > end or raw[p:p + 4] != signature:
            return None
        n, extra, comment = struct.unpack_from("<HHH", raw, p + 28)
        h = 8 + struct.unpack_from("<I", raw, p + 42)[0]
        following = p + 46 + n + extra + comment
        if (following > end or not 0 < n < 1024 or h + 30 + n > start
                or (local_signature is not None and raw[h:h + 4] != local_signature)):
            return None
        name = raw[p + 46:p + 46 + n]
        crc, packed, size, _, local_extra = struct.unpack_from("<IIIHH", raw, h + 14)
        data = h + 30 + n + local_extra
        if (data + packed <= start and raw[h + 4:h + 10] == b"\x14\0\x06\0\x08\0"
                and raw[h + 4:h + 28] == raw[p + 6:p + 30] and raw[h + 30:h + 30 + n] == name):
            return following, h, name, data, packed, size, crc
        return None

    for _ in range(count):
        entry = record(offset)
        _check(entry, "SW3D 目录与流头不符")
        offset, h, name, data, packed, size, crc = entry
        if local_signature is None:
            local_signature = raw[h:h + 4]
        total += size
        _check(total <= MAX_BYTES, "SW3D 流超限")
        spans.append((h, data + packed))
        label = "".join(chr(((x << key) | (x >> (8 - key))) & 255) for x in name)
        _check(label not in streams, "SW3D 存在重名流")
        stream = _inflate(raw[data:data + packed], size, -15)
        _check(zlib.crc32(stream) == crc, "SW3D CRC 校验失败")
        streams[label] = stream
    # Real padding mimics records. Reject only a record corroborated by its local header.
    while (offset := raw.find(signature, offset, end)) != -1:
        _check(record(offset) is None, "SW3D 目录含未计入的有效记录")
        offset += 1
    spans.sort()
    _check(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), "SW3D 数据流重叠")
    return streams


def _ole_directory(directory, version):
    # CFB indices refer to physical 128-byte slots, including unused ones.
    # Only a storage's child changes the owner. Siblings keep the same parent.
    pending, seen, labels = [(0, None)], set(), set()
    contents = None
    while pending:
        index, owner = pending.pop()
        pos = index * 128
        _check(0 <= pos < len(directory) and index not in seen, "OLE 目录引用越界、循环或重复")
        seen.add(index)
        n, kind, left, right, child = struct.unpack_from("<HBxiii", directory, pos + 64)
        _check(4 <= n <= 64 and n % 2 == 0 and directory[pos + n - 2:pos + n] == bytes(2),
               "OLE 目录名损坏")
        name = directory[pos:pos + n - 2].decode("utf-16le")
        label = (owner, name.casefold())
        _check(label not in labels and not any(c in name for c in "\0/\\"), "OLE 目录重名或路径无效")
        labels.add(label)
        if index == 0:
            _check(kind == 5 and name == "Root Entry" and left == right == -1, "OLE 根目录无效")
        else:
            _check(kind in (1, 2), "OLE 根目录不唯一或引用无效")
            pending.extend((sibling, owner) for sibling in (left, right) if sibling != -1)
        if kind == 1 and owner == 0 and name == "Contents":
            contents = index
        if kind == 2:
            _check(child == -1, "OLE 流含非法子项")
            if name == "ModelStamps" or re.fullmatch(r"Config-\d+-Properties", name):
                _check(owner == 0, "OLE 版本或配置属性流不在根目录")
            elif name in ("Definition", "CMgrHdr2", "CMgr") or name.startswith("Config-"):
                _check(owner == contents, "OLE 模型或配置流不在 Contents 存储")
        elif child != -1:
            pending.append((child, index))
        if kind != 1:
            sector, size = struct.unpack_from("<iI" if version == 3 else "<iQ", directory, pos + 116)
            yield name, sector, size
    _check(len(seen) == sum(kind != 0 for kind in directory[66::128]), "OLE 存在从根目录不可达的存储或流")


def _ole_chain(data, unit, table, claimed, sector, size=None):
    # The upstream reader stops silently on a broken chain. Require ENDOFCHAIN
    # and exclusive ownership for regular and mini sectors, including metadata.
    payload = bytearray()
    while sector != -2:
        _check(0 <= sector < min(len(data) // unit, len(table) // 4) and sector not in claimed,
               "OLE 扇区链越界、循环、重叠或终止符错误")
        claimed.add(sector)
        payload.extend(data[sector * unit:(sector + 1) * unit])
        sector, = struct.unpack_from("<i", table, 4 * sector)
    if size is not None:
        _check(0 <= len(payload) - size < unit, "OLE 流长度与扇区链不一致")
        del payload[size:]
    return bytes(payload)


def _ole(raw):
    # sldprt2step's CFB reader handles ordinary FAT streams only. Read small
    # streams such as CMgrHdr2 and ModelStamps through the root MiniFAT instead.
    version, order, shift, mini_shift = struct.unpack_from("<HHHH", raw, 26)
    cutoff, mini_start, mini_count, difat, difat_count = struct.unpack_from("<IiIiI", raw, 56)
    _check((version, shift) in ((3, 9), (4, 12)) and order == 65534 and mini_shift == 6
           and cutoff == 4096 and len(raw) % (1 << shift) == 0, "OLE 文件头无效")
    unit = 1 << shift
    data = memoryview(raw)[unit:]
    directory_count, fat_count, directory_start = struct.unpack_from("<IIi", raw, 40)
    seen = set()
    _check(fat_count + difat_count <= len(data) // unit, "OLE FAT 数量超限")
    fat_ids = [i for i in struct.unpack_from("<109i", raw, 76) if i != -1]
    for _ in range(difat_count):
        _check(0 <= difat < len(data) // unit and difat not in seen, "OLE DIFAT 损坏")
        seen.add(difat)
        ids = struct.unpack_from(f"<{unit // 4}i", data, difat * unit)
        fat_ids.extend(i for i in ids[:-1] if i != -1)
        _check(len(fat_ids) <= fat_count, "OLE FAT 数量超限")
        difat = ids[-1]
    _check(difat == -2 or (not difat_count and difat == -1), "OLE DIFAT 终止符无效")
    _check(len(fat_ids) == len(set(fat_ids)) == fat_count
           and all(0 <= i < len(data) // unit and i not in seen for i in fat_ids), "OLE FAT 目录错误")
    seen.update(fat_ids)
    fat = b"".join(data[i * unit:(i + 1) * unit] for i in fat_ids)
    regular = data, unit, fat, seen
    directory = _ole_chain(*regular, directory_start, directory_count * unit if version == 4 else None)
    records = _ole_directory(directory, version)
    _, root_sector, root_size = next(records)
    mini = _ole_chain(*regular, root_sector, root_size)
    table = _ole_chain(*regular, mini_start, mini_count * unit)
    small = mini, 64, table, set()
    streams, total = {}, 0
    for name, sector, size in records:
        total += size
        _check(total <= MAX_BYTES and name not in streams, "OLE 存在重名流或超限")
        streams[name] = _ole_chain(*(regular if size >= cutoff else small), sector, size)
    return streams


def _configs(header):
    _check(header.startswith(b"\xff\xff\x01\0\x13\0dmConfigMgrHeader_c")
           and header[27:49] == b"\xff\xff\x01\0\x10\0dmConfigHeader_c", "缺少配置目录")
    count, = struct.unpack_from("<H", header, 25)
    _check(0 < count <= 4096, "配置数量异常")
    configs, p = [], 49
    for i in range(count):
        if i:
            # Consecutive records in known layouts use a class reference.
            offsets = [q for q in (p + 4, p + 16) if header[q:q + 2] == b"\x03\x80"]
            _check(len(offsets) == 1, f"多配置零件（{count} 项），无法核实全部配置")
            p = offsets[0] + 2
        flag, = struct.unpack_from("<I", header, p)
        p += 4
        for field in range(4):
            _check(header[p:p + 3] == b"\xff\xfe\xff" and header[p + 3] < 255, "配置字段格式异常")
            size = 2 * header[p + 3]
            p += 4
            _check(p + size <= len(header), "配置头被截断")
            if field == 0:
                name = header[p:p + size].decode("utf-16le")
                _check(flag in (0, 1) and name.isprintable() and name.strip(), "配置名或激活标记无效")
                ident, stamp = struct.unpack_from("<II", header, p + size)
                configs.append(dict(id=ident, name=name, active=bool(flag), stamp=stamp))
            p += size + (8 if field < 2 else 0)
    _check(len(header) - p in (8, 16, 24), "配置头不完整或存在未知内容")
    return configs


def _partitions(stream):
    pos, total, sections = 0, 0, []
    while pos < len(stream):
        size, = struct.unpack_from("<I", stream, pos)
        end = pos + 4 + size
        _check(size >= 32 and end <= len(stream) and stream[pos + 4:pos + 20] == MARKER
               and stream[end - 8:end] == bytes(8), "XT 分区封装不完整")
        pos += 20
        payload = bytearray()
        while pos < end - 8:
            size, packed = struct.unpack_from("<II", stream, pos)
            total += size
            pos += 8
            _check(total <= MAX_BYTES and pos + packed <= end - 8, "XT 分区长度异常")
            payload.extend(_inflate(stream[pos:pos + packed], size, 15))
            pos += packed
        sections.append(bytes(payload))
        pos = end
    _check(len(sections) in (1, 2) and b"(partition)" in sections[0][:80]
           and (len(sections) == 1 or b"(deltas)" in sections[1][:80]), "无法唯一确定 XT 分区")
    return sections[0]


def _inventory(data):
    xt = read_xt(data)
    world = xt.get(xt.root_index)
    counts = xt.census()
    _check(xt.partition and not xt.trailing_bytes and world and world.name == "WORLD"
           and not world.f.get("assembly") and counts["WORLD"] == 1
           and not counts.keys() & {"ASSEMBLY", "INSTANCE", "MESH", "PSM_MESH", "LATTICE", "POLYLINE"},
           "XT 包含装配、网格或未知结构")
    bodies, faces, surfaces, radii = [], set(), Counter(), []
    regions, shells = set(), set()

    def chain(parent, field, kind):
        nodes = xt.chain(xt.deref(parent, field), "next")
        _check(nodes and not nodes[-1].f["next"] and all(n.name == kind for n in nodes),
               f"XT {kind} 链不完整、类型错误或循环")
        return nodes

    for body in chain(world, "body", "BODY"):
        _check(body.f["body_type"] == 1 and body.f["owner"] == world.index
               and not any(body.f.get(key) for key in ("mesh", "boundary_mesh", "polyline", "lattice", "child")),
               "存在非实体、网格或未解析的子实体")
        item = dict(index=body.index, solids=0, faces=0)
        bodies.append(item)
        for region in chain(body, "region", "REGION"):
            _check(region.f["body"] == body.index and region.f["type"] in ("V", "S"), "XT 区域关系异常")
            regions.add(region.index)
            solid = region.f["type"] == "S"
            item["solids"] += int(solid)
            for shell in chain(region, "shell", "SHELL"):
                _check(shell.f["region"] == region.index and shell.f["body"] == (body.index if solid else 0),
                       "XT 壳关系异常")
                shells.add(shell.index)
                if not solid:
                    continue
                _check(shell.f["face"] and not shell.f["front_face"], "实体壳面不完整或方向不明")
                for face in chain(shell, "face", "FACE"):
                    surface = xt.deref(face, "surface")
                    _check(surface and face.f["shell"] == shell.index and face.index not in faces, "XT 面关系异常")
                    faces.add(face.index)
                    item["faces"] += 1
                    surfaces[surface.name] += 1
                    if surface.name == "CYLINDER":
                        radius = surface.f["radius"] * 1000
                        _check(math.isfinite(radius) and radius > 0, "XT 圆柱半径无效")
                        radii.append(radius)
        _check(item["solids"] and item["faces"], "存在未能验证的空实体")
    for kind, items in (("BODY", bodies), ("REGION", regions), ("SHELL", shells), ("FACE", faces)):
        _check(len(items) == counts.get(kind, 0) > 0, f"XT {kind} 计数不一致或为空")
    for node in xt.nodes.values():
        if node.name == "ATTRIBUTE" and (owner := xt.deref(node, "owner")) and owner.name == "BODY":
            ident = xt.deref(xt.deref(node, "definition"), "identifier")
            if ident and ident.f["string"] in ("BODY_IN_LIGHTWEIGHT_PERM", "BODY_SCALING_FACTOR"):
                _check([xt.get(x).f["values"] for x in node.f["fields"] if x] == [[1]], "存在隐藏或缩放实体")
    return dict(solids=sum(b["solids"] for b in bodies), bodies=bodies, faces=len(faces),
                cylinder_radii_mm=sorted(radii), surfaces=dict(surfaces), xt_schema=xt.schema_id,
                xt_length_unit="m", xt_sha256=hashlib.sha256(data).hexdigest())


def _verify_candidates(raw, primary):
    # sldprt2step scans physical records, including ghost partitions. Its
    # highest-face-count election must have exactly one viable candidate.
    ext = extract_transmits(raw)
    _check(ext is not None, "独立读取器未找到 XT 数据")
    candidates = ext.partitions()
    _check(sum(t.data == primary for t in candidates) == 1, "独立读取器未唯一命中原件 XT 分区")
    for t in candidates:
        if t.data != primary:
            ghost = read_xt(t.data)
            _check(not ghost.census().get("FACE") and not ghost.trailing_bytes
                   and not any(n.name == "BODY" and n.f["body_type"] == 1 for n in ghost.nodes.values()),
                   "存在未纳入配置的其他 XT 实体或面")
    return len(candidates)


def inspect_source(path: Path) -> dict:
    report = dict(accepted=False, warnings=[], configurations=[], solids=0)
    try:
        _check(path.suffix.lower() == ".sldprt" and path.is_file(), "仅支持 SLDPRT 零件原件")
        _check(512 <= path.stat().st_size <= MAX_BYTES, "源文件为空、过小或超过 128 MiB")
        with path.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        _check(len(raw) <= MAX_BYTES, "源文件超过 128 MiB")
        report["sha256"] = hashlib.sha256(raw).hexdigest()
        legacy = OleContainerParser.is_ole2(raw)
        report["container"] = "ole2" if legacy else "sw3d"
        streams = _ole(raw) if legacy else _modern(raw)
        prefix = "" if legacy else "Contents/"
        _check(streams[prefix + "Definition"][20:36] == PART_GUID, "文档类型不是零件")
        configs = report["configurations"] = _configs(streams[prefix + "CMgrHdr2"])
        _check(len(configs) == 1, "多配置零件，禁止自动选择配置")
        cfg = configs[0]
        stamp, = struct.unpack_from("<I", streams["ModelStamps"], 4)
        _check(cfg["active"] and stamp and cfg["stamp"] == stamp, "激活配置与模型版本戳不一致")
        key = prefix + f"Config-{cfg['id']}"
        _check(b"moPart_c" in streams[key][:16], "缺少零件配置数据")
        names = [name for name in streams if name.endswith("-Partition")]
        ids = {int(m[1]) for name in streams if (m := re.search(r"(?:^|/)Config-(\d+)(?:$|-)", name))}
        _check(ids == {cfg["id"]} and names == [key + "-Partition"]
               and not any(name.endswith("LocalBodies") for name in streams),
               "存在其他实体来源或配置与分区不唯一")
        report["partition"] = names[0]
        data = _partitions(streams[names[0]])
        report.update(_inventory(data))
        report["scanned_partitions"] = _verify_candidates(raw, data)
        report["accepted"] = True
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, struct.error, zlib.error, XtError) as exc:
        report["warnings"].append(f"SLDPRT 源件核验失败，{str(exc)[:240]}。")
    return report
