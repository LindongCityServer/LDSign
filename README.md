# LDSign 1.3.0 增量固化实验版

手动搭建时自下而上放两节 ldsy:pole，再放 蓝、绿或棕色空白路牌（创造栏搜索“临东路牌”）。结构完整后右键任一部分编辑。

[机制、版本差异、压测与规划](MECHANISMS.md)

保留原有预设。右键后在款式下拉框选东西蓝、南北绿、棕色东西或棕色南北。预设按方向筛选，点结果立即应用。点“自定义路名”输入 2 至 6 字（可夹数字），核对拼音后点“应用”。已有自定义牌直接打开编辑模式。同名同向优先使用预设。例：临东大道、重庆路、云峰南街8巷。缺字会提示。按字显示无声调拼音，数字原样显示，仅部分多音地名有词组修正。

预设不使用实体。每个自定义牌头配一个持久化 ldsy:label，最多六个汉字和 24 个英文字符分别使用渲染控制器，共用 236 张汉字分页图和英文字符图和内置 entity_alphatest 材质。无脚本轮询。玩家拆牌或换预设时移除实体。命令替换、爆炸或移动可能残留文字，区块重新加载时尝试清理。勿单独移动牌头。仅在测试世界试用，检查两面字序、方向、透明度、重进和拆除。未验证客户端材质兼容性和实际负载。

运行 python test.py 构建并测试（另需 Node.js 26）。日常打包无需重新生成字图。固定牌面字体规范为鸿蒙黑体（HarmonyOS Sans SC Bold）。可选实验脚本 atlas.py 仅用于重建动态字库及底板，依赖 Pillow 13.0.0 和 pypinyin 0.56.0，所需本机字体见脚本，字表来自 GB2312 一级字和项目路名。字体及拼音数据的授权独立于 MIT，发布前请核实。修改字库需保持 glyphs.json 原有编号，否则旧实体显示会变化。

## 英文与固化

输入路名时英文框自动更新拼音，可覆盖为最多 24 位英文，统一大写。留空恢复自动值。新增英文用 Arial Black，旧定稿贴图保持不变。棕色“临东路”有两个独立方向。临时显示使用一个实体，已固化牌零实体。

在测试服启动器打开新日志以前、确认上个进程已退出之后调用 publish.before_start(server, world)。server 是服务器目录 Path，world 是世界目录名。CityTest 的 city-run.py 已接入。直接运行 BDS 不执行此步骤。需保留上一轮 city.log 中的 LDSIGN_QUEUE，安装 Pillow，设置 LDSIGN_CN 指向本机鸿蒙黑体粗体文件，安装 ariblk.ttf。不要并行运行多个启动器。

freeze.py 按中文、英文、款式追加唯一牌面。无新增时跳过重绘和打包。新增时 pack.py 更新索引，publish.py 备份并替换 LDSignDDUI 两个包及世界引用，客户端需获取新版本。旧临时实体随区块加载时替换成静态方块。未加载的区块不会强制载入。不要重排 order.json。original-order.json 仅保护初版 156 项。开发用 prepare.py 从旧版分页图派生紧凑字库和新增素材，无需每次启动执行。

## 预设路牌

Minecraft 基岩版沈阳式三格双面路牌。东西向蓝底，南北向绿底。初版 124 个路名对应 156 个牌面，每组最多 8 个状态，共 20 组。脚本监听交互事件，无需逐刻扫描。

## 构建

在项目根目录执行 `python pack.py`，输出 `dist/LDSign-Glyphs.mcaddon`。使用 Python 3.12 标准库，无需联网或安装依赖。可用 Node.js 26 执行 `node --check main.js` 检查语法。

`assets/BP` 和 `assets/RP` 保存基础包和定稿 PNG。构建会收录 assets 中的所有文件，请保持目录干净。脚本按 order.json 生成脚本索引、方块和纹理表，校验函数路径、纹理引用、JSON 和压缩包完整性。固定文件顺序和时间戳，同一 Python 与 zlib 环境可重复构建。

每条记录为 [中文名, 拼音, e 或 n]。序号 i 对应 ldy_i.png、方块 road⌊i/8⌋ 和状态 i%8。为兼容存档只在末尾追加，并同步提供双面 PNG。修改文字不会自动重绘贴图。本项目使用现成牌面，不需要原始 SVG、浏览器或拼音库。

## 安装与验收

目标为 Windows BDS 1.26.60.6，依赖 @minecraft/server 2.11.0 和 @minecraft/server-ui 2.4.0-beta。请在开启 Beta APIs 的测试世界中使用。

1. 客户端打开 mcaddon 导入，同时启用行为包和资源包。手动部署到独立测试 BDS 时，将压缩包中的 BP 和 RP 分别解压到 behavior_packs 和 resource_packs 下的独立子目录。将对应 manifest.json 的 header.uuid 和 header.version 作为 pack_id 和 version 加入测试世界的 world_behavior_packs.json 和 world_resource_packs.json，保留已有条目。与旧版 UUID 相同，避免同时加载两份。
2. 用有命令权限的玩家执行 `/tag @s add ldsign.edit`。在平地执行 `/execute positioned ~2 ~ ~ run function ldsy_nanshuncheng`，另选位置执行 `/execute positioned ~-2 ~ ~ run function ldsy_qingniannan`。两处都需要连续三格空气。直接运行 `/function ldsy_nanshuncheng` 则以执行位置为底部。
3. 检查两面及方向。近距离空手或持物右键杆或牌头，输入中文或拼音，每页三条。测试翻页、取消和点选，重进世界确认牌面保留。执行 `/tag @s remove ldsign.edit` 后确认无法再打开编辑器。
4. 旧版 BDS 已验证表单下发和关闭，搜索与选择由脚本代填，真实客户端点击仍待验证。备用笔画组合模式有镜像反馈。

## 许可与来源

本项目原创代码按 [MIT](LICENSE) 授权。沈阳式模板来自[雨城通道路素材工具](https://yct.shangxiaoguan.top/services/road-materials)，牌面 PNG 沿用实验版基于该模板的渲染结果。路名、方向和拼音表沿用临东项目路名索引及实验版排序。模板、衍生图像和路名数据不纳入代码 MIT 授权，未核实其再分发许可。对外发布或商用前请另行确认相关权利或替换素材。



