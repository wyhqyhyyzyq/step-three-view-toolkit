'use strict';
// Deliberately use only the upstream native solid reader and STEP writer.
// The controller releases stdin once the child is under its memory limit.
const fs = require('node:fs');
const zlib = require('node:zlib');
const lib = name => require('./sldprt_vendor/solidworks-converters/src/' + name);
const record = {node: process.versions.node, warnings: []};

function convert() {
    if (Number(record.node.split('.')[0]) < 18) throw Error('需要 Node.js 18 或以上版本');
    const data = fs.readFileSync('input.sldprt');
    const partition = lib('parasolid/partition');
    const streams = partition.streams(data);
    const primary = partition.extractPrimary(data, streams);
    record.xt_sha256 = require('node:crypto').createHash('sha256').update(primary.inner).digest('hex');
    record.partition = primary.name;
    if (primary.candidates.length !== 1) throw Error('配置分区不唯一');
    const codec = {inflate: b => zlib.inflateSync(b, {maxOutputLength: 128 * 1024 * 1024})};
    const {parsed, kind} = partition.assemble(streams, primary.name, codec, {});
    if (kind !== 'partition' || parsed.hidden?.length) throw Error('存在局部或隐藏实体');
    if (parsed.error || !parsed.terminated || parsed.unresolved.length) {
        throw Error(parsed.error || 'Parasolid 记录不完整或指针未解析');
    }
    const graph = lib('parasolid/topology').topology(parsed);
    record.graph_checks = graph.checks;
    record.graph_errors = graph.errors;
    if (!graph.checks || graph.errors.length) throw Error('原始拓扑检查失败');

    const native = lib('brep/native').build(parsed);
    record.unit = native.unit;
    record.solids = native.bodies.length;
    record.faces = native.faces.length;
    if (native.unit !== 'm' || !native.bodies.length || native.bodies.some(b => b.type !== 'solid')) {
        throw Error('无法核实原件单位或全部实体类型');
    }
    record.cylinder_radii_mm = native.faces.filter(f => f.surface.type === 'cylinder')
        .map(f => f.surface.r * 1000).sort((a,b) => a-b);
    const {text, report} = lib('step/export').fromNative(native, {name: 'part'});
    record.step = report;
    if (report.fittedCurves || report.fittedSurfaces || report.maxError) {
        record.warnings.push('原始曲线或曲面经拟合，实测最大误差见 step.maxError（m）。');
    }
    if (report.tolerantEdges || report.maxEdgeGap) {
        record.warnings.push('存在容差边或间隙，详见 step.maxEdgeGap（m）。');
    }
    // A fitted surface cannot independently verify the native volume.
    if (!record.warnings.length) {
        const resolved = lib('brep/procedural').resolve(native, {});
        const integral = lib('brep/volume').volume(resolved);
        if (!Number.isFinite(integral.volume) || integral.volume <= 0) {
            record.warnings.push('原件体积积分失败 ' + integral.unsupported.join(', '));
        } else {
            record.volume_m3 = integral.volume;
            record.volume_mm3 = integral.volume * 1e9;
        }
    }
    if (Buffer.byteLength(text) > 256 * 1024 * 1024) throw Error('STEP 超出 256 MiB');
    fs.writeFileSync('native.step', text, {flag: 'wx'});
    record.ok = true;
}

if (fs.readSync(0, Buffer.alloc(1)) !== 1) process.exit(1);
try {
    convert();
} catch (error) {
    record.ok = false;
    record.error = String(error.message).slice(0, 1000);
}
fs.writeFileSync('native.json', JSON.stringify(record), {flag: 'wx'});
