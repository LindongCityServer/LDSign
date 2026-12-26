# LDSign 1.20 · 临东路牌与公交站牌

[公交站牌使用与离线编译说明](BUS.md) · 五格站牌，普通站牌最多六条分方向线路，城际站牌最多两条。

## 普通公交线路卡 B+D 更新

线路编号和下一站大字使用四级抗锯齿，站序、票价和时刻表保留实色笔画。新版调整了字重、数字间距和底色，沿用原有贴图尺寸、方块布局和编辑流程。CityTest 已验证两包版本 1.20.64。

| 214 路原版 | 214 路 B+D |
| --- | --- |
| ![原版人杰湖公园站线路卡](docs/bus-bd/214-before.png) | ![新版人杰湖公园站线路卡](docs/bus-bd/214-bd.png) |

3000 杆三轮对照中，BDS 私有内存中位数从 605.66 MB 升至 606.72 MB（+1.06 MB）。公交 PNG 总体积增加 5.02%，总像素面积不变。[渲染与字体配置](BUS.md#普通线路卡的-bd-渲染) · [三轮数据和 CityTest 观测](MECHANISMS.md#bd-线路卡对照压测)

## 1.20 方块布局

1.20 将同层线路卡按每组最多 8 种内容打包，并共用外观相同的牌头。3000 杆隔离测试中，BDS 私有内存中位数从 703.24 MB 降至 625.16 MB。详见[压测方法和结果](MECHANISMS.md#公交站牌-120-隔离压测)。

**升级提示**　公交方块编号和状态布局已变更，未提供旧站杆自动迁移。已有世界请先备份并在测试环境验证。新索引生成后须保留 compiler/dist/bus，并同步更新两包和编译器。

在“道路尽头”选择无、西端或东端（南北向为南端或北端）。圆点标记道路终点，背面自动换边。修改已放置的预设可点“只修改当前路牌的尽头”。转向时重置为无，同方向换色保留选择。

牌面色带铺满上部 44 行，下部 20 行保留副名称。文字和色带按原 RGB 值的 92% 输出。细杆为灰色 #909498。

[生产部署与重启手册](DEPLOYMENT.md) · [机制、版本差异、压测与规划](MECHANISMS.md)

在创造模式的建筑分类展开“临东路牌”，可取杆子、蓝牌、绿牌和棕牌。自下而上放两节杆和一块牌头。底座只在下节杆显示。旧杆可右键完整牌体补底座。需 ldsign.edit 标签才能编辑。

选款式后，点预设立即换牌。选择“自己填写路名”可编辑道路主名称（24 字符）和道路副名称（32 字符）。两个字段均必填。自动拼音是 LDSign 的辅助功能，可手改。数字独立成词，优先匹配最长道路后缀。例如南五马路为 NANWU MALU，临东大马路为 LINDONG DAMALU，临东304巷为 LINDONG 304 XIANG。多音地名请人工复核。

主行可即时拼接字库内汉字和可打印 ASCII，副行即时支持可打印 ASCII。超出字库时可手填副名称保存，重启前暂为空白。临时牌使用一个实体，最多 56 个字位。固定牌无实体。命令强制替换、爆炸或移动可能残留文字，区块加载时尝试清理。

## 固定牌面与升级

1.10 将两面箭头、方位汉字和尽头圆点上移 2 像素。路名和副名称分别按可见字形水平居中，底部 E、W、S、N 与英文副名称共用 14 px 字号、字体、字重和基线。旧固定牌与新增固化牌统一使用 4× 超采样和 12 色索引 PNG。动态文字沿用原字库。

已有自定义牌的服务器请先备份运行副本。保留完整的 order.json 和对应纹理，更新编译器后在运行副本执行 python redraw.py，再运行 python test.py。重绘保留用户填写的副名称和旧编号。发布时确保包版本递增。日常重启仅处理新增项。

## 构建与重启

日常 python pack.py 只用标准库。python test.py 另需 Pillow 和 Node.js 26。部署增量编译前安装 Pillow 13、playwright 和本机 Edge，设置 LDSIGN_CN 指向 HarmonyOS Sans SC Bold 的 TTF 文件。python -X utf8 rebuild.py 是维护命令，会重制基础库前 160 项的拼音、重绘所有牌面和字库并生成模型。常规重启不要运行它。旧 atlas.py 和 prepare.py 属于早期实验，不用于当前版本。

生产服使用 [CMD 串行启动流程](DEPLOYMENT.md#启动器如何串联)。以下说明仅适用于测试服。

测试服启动器在打开新日志之前、确认上个进程退出后调用 publish.before_start(server, world)。server 为服务目录 Path，world 为世界名。直接运行 BDS 不会调用。保留上一轮 city.log 的 LDSIGN_QUEUE。freeze.py 按主名称、副名称、款式和可选尽头方向去重，追加编号。无新增时跳过渲染。有新增时更新两个包和世界引用，客户端获取新版本后加载相应区块时转换方块。请勿并行运行启动器或重排 order.json。运行副本升级时须保留追加项和对应 PNG。

## 预设路牌

Minecraft 基岩版沈阳式三格双面路牌。东西向蓝底，南北向绿底。仓库基础库含 125 个路名、160 个牌面，每组最多 8 个状态，共 20 组。脚本监听交互事件，无需逐刻扫描。

## 构建

在项目根目录执行 `python pack.py`，输出 `dist/LDSign-Glyphs.mcaddon`。使用 Python 3.12 标准库，无需联网或安装依赖。可用 Node.js 26 执行 `node --check main.js` 检查语法。

`assets/BP` 和 `assets/RP` 保存基础包和定稿 PNG。构建会收录 assets 中的所有文件，请保持目录干净。脚本按 order.json 生成脚本索引、方块和纹理表，校验函数路径、纹理引用、JSON 和压缩包完整性。固定文件顺序和时间戳，同一 Python 与 zlib 环境可重复构建。

每条记录前三项为主名称、副名称和款式（e 蓝、n 绿、be 棕色东西向、bn 棕色南北向）。可选第四项为尽头方位（w、e、s、n），省略时两端均为箭头。序号 i 对应 ldy_i.png、方块 road⌊i/8⌋ 和状态 i%8。为兼容存档只在末尾追加，并同步提供双面 PNG。修改文字不会自动重绘贴图。仅打包已有 PNG 时不需要浏览器。

## 安装与验收

目标为 Windows BDS 1.26.60.6，依赖 @minecraft/server 2.11.0 和 @minecraft/server-ui 2.4.0-beta。请在开启 Beta APIs 的测试世界中使用。

1. 客户端打开 mcaddon 导入，同时启用行为包和资源包。手动部署到独立测试 BDS 时，将压缩包中的 BP 和 RP 分别解压到 behavior_packs 和 resource_packs 下的独立子目录。将对应 manifest.json 的 header.uuid 和 header.version 作为 pack_id 和 version 加入测试世界的 world_behavior_packs.json 和 world_resource_packs.json，保留已有条目。与旧版 UUID 相同，避免同时加载两份。
2. 用有命令权限的玩家执行 `/tag @s add ldsign.edit`。在平地执行 `/execute positioned ~2 ~ ~ run function ldsy_nanshuncheng`，另选位置执行 `/execute positioned ~-2 ~ ~ run function ldsy_qingniannan`。两处都需要连续三格空气。直接运行 `/function ldsy_nanshuncheng` 则以执行位置为底部。
3. 检查两面及方向。近距离空手或持物右键杆或牌头，输入中文或拼音，每页三条。测试翻页、取消和点选，重进世界确认牌面保留。执行 `/tag @s remove ldsign.edit` 后确认无法再打开编辑器。
4. 旧版 BDS 已验证表单下发和关闭，搜索与选择由脚本代填，真实客户端点击仍待验证。备用笔画组合模式有镜像反馈。

## 许可与来源

本项目原创代码按 [MIT](LICENSE) 授权。沈阳式模板来自[雨城通道路素材工具](https://yct.shangxiaoguan.top/services/road-materials)，牌面 PNG 按该模板重新渲染并调整边缘与亮度。路名、方向和拼音表沿用临东项目路名索引及实验版排序。模板、衍生图像和路名数据不纳入代码 MIT 授权，未核实其再分发许可。对外发布或商用前请另行确认相关权利或替换素材。
