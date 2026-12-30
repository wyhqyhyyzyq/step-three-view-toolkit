# 专业版转换库来源 · Professional converter sources

以下两个 GitHub 源码归档按提交固定。随附 35 个上游文件，其中 34 个逐字节保留，文件哈希见 [SHA256SUMS](SHA256SUMS)。本目录不含样件、用户数据、服务端或通用图形界面。两个上游项目均采用 Apache-2.0，各自的许可及声明分别随附。

| 上游及提交 | 本包采用的部分 | 许可与声明 |
| --- | --- | --- |
| [blussyya/solidworks-converters 0.5.0](https://github.com/blussyya/solidworks-converters/tree/8dabea05ec22a614c14e3f9930206e3d8ef44bc3) | 原始分区、XT 拓扑、B-rep、体积积分、STEP 导出及 package.json | [LICENSE](solidworks-converters/LICENSE) · [NOTICE](solidworks-converters/NOTICE) |
| [BlinkingSun/sldprt2step](https://github.com/BlinkingSun/sldprt2step/tree/fa954124f4f126e0c465c8f96454978ac80b812e) | Python 主脚本与 sldprt2step_lib | [LICENSE](sldprt2step/LICENSE) · [NOTICE](sldprt2step/NOTICE) |

两份受测源码 ZIP 的 SHA-256 依次为 `4b931ee6b70447919744bf945ca3e870ebd7fe03c2860864c7beb6165760efd2` 和 `e54f3b471494f257c3543a935547243953c706f54cf6345d9994bbf581cb5b24`。本地修改仅涉及 [brep/volume.js](solidworks-converters/src/brep/volume.js) 的椭圆扫掠面积分，显式标记完整椭圆周期，沿扫掠方向投影后用双轴解析反求参数。两处修改均有文件内标识，未修改 STEP 导出精度或公差。本项目自编的调用、配置核对、受限进程、几何检查及拒收逻辑均在上一级目录。Node.js 由使用方本机提供。未分发上游网页、命令行服务器或基于显示网格选取配置的模块。请从[专业版入口](../../../专业三视图/SLDPRT.md)操作，单独运行上游脚本会绕开交叉检查。

## English

The table above links to both pinned upstream commits, their Apache 2.0 licenses and notices. We use the partition reader, Parasolid topology, boundary representation, volume integration and STEP writer from solidworks-converters, and the main script and Python library from sldprt2step.

The two archive hashes above follow the order of the table. Of the 35 upstream files listed in [SHA256SUMS](SHA256SUMS), 34 are unchanged. The two marked edits in [volume.js](solidworks-converters/src/brep/volume.js) account for complete ellipses and recover ellipse parameters after projection along the extrusion axis. They do not change STEP export tolerances. The parent folder contains the project-specific checks and process limits.

Provide Node.js locally. Use the [Professional workflow](../../../专业三视图/SLDPRT.md) to run both checks. The upstream scripts on their own do not perform the cross-check. The package excludes sample parts, server and web interfaces and mesh-based configuration selection.
