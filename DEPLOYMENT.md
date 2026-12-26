# LDSign 部署与重启手册

CityTest 已启动 1.20.68，88 张公交贴图与离线复算索引一致。行为包 64 个文件、资源包 846 个文件与构建归档逐字节一致。此项为服务端安装校验，未验收客户端画面。

本次时刻表更新只需同步离线渲染器并重新生成两包。将可选的 HARMONYOS_SANS_SC_REGULAR.TTF 放在 Medium 字体同目录，缺失时回退到 Medium 或主字体。检查客户端绿框「首末车时间：」标题（普通站 114×26、城际站 78×19）、两行时间段、居中终点及城际热线右边距。

> 公交站牌 1.20 已更改方块布局。下文旧版部署步骤不能直接用于迁移旧站杆。升级前请先阅读 [公交编译与索引说明](BUS.md)，同步更新编译器、行为包和资源包，并保留版本匹配的索引备份。

## B+D 线路卡更新检查

从 1.20 的联合方案更新时，保留原有编号和编译索引，配套更新编译器中的 `bus.py` 和 `bus_render.py`。按[字体配置](BUS.md#普通线路卡的-bd-渲染)检查启动器进程可见的字体路径。重启前运行公交编译步骤，确认重新生成受影响的贴图并同步行为包、资源包。单独执行 `pack.py` 可能沿用旧贴图。

CityTest 的验证版本为 1.20.64。其他实例的版本由本地道路索引和公交修订号决定。核验两包版本、启动日志及 214 路样张，性能对照见[测试记录](MECHANISMS.md#bd-线路卡对照压测)。

## 从 B+D 更新路号排版

保留现有索引，更新 `bus_render.py` 后执行开服前公交编译。渲染器内容参与缓存校验。确认两包版本同步，并按[路号与站名排版](BUS.md#路号与站名排版)核对新牌面。CityTest 已加载 1.20.66，两张牌头和四张线路卡贴图均与人杰湖公园样张逐字节一致。旧版 B+D 的压测记录仅适用于当时的贴图。

## 旧版部署手册

适用于 Windows BDS 1.26.60.6 和 LDSign 1.15 系列。下文路径相对 BDS 根目录，`<世界>` 指 server.properties 中 level-name 对应的目录。生产启动器和离线运行环境由服务器单独维护，Release 只提供基础附加包。

## 日常启动

1. 在控制台执行 `stop`。等 BDS 进程退出、旧守护程序结束，再运行 `BDS-Deamon.cmd`。不要同时打开第二个启动器。更新脚本后，已运行的 PowerShell 循环仍使用旧代码，必须重新打开启动器才会生效。
2. 确认控制台依次显示 `[1/2] LDSign`、`[LDSign] added … total … version …` 和 `[2/2] Gallery`。无新增时应看到 `added 0`。此时仍会启动短时 Python 读取队列，跳过浏览器渲染。若已安装版本落后，仍会补发包。
3. 等待地图画索引完成并出现 BDS 启动日志。核对完整包列表和脚本错误后，再开放玩家进入。不要只看端口或 Server started。
4. 客户端接受更新后的资源包，进入原路牌区块。检查正反面、方向、路名和英文，确认已固化的牌头换成固定方块，旧文字实体已清除。未加载区块不会在开服时全城扫描。

## 启动器如何串联

`BDS-Deamon.cmd` 正常入口启动 `start-bds.ps1`。守护脚本在每轮启动前取得运行保护、检查世界目录和 BDS 进程，再设置临时环境变量 `LINDONG_OFFLINE_READY=1`，同步调用同一 CMD 的 `--offline` 分支。不要手动绕过检查执行该分支。

| 顺序 | 入口 | 完成条件 |
| --- | --- | --- |
| 1 | `LDSignOffline/boot.py` | 读取上轮日志，按需固化并同步两个包及世界引用，进程退出 |
| 2 | `LDGalleryOffline/tools/world.py` | 原地图画索引任务执行完毕，进程退出 |
| 3 | `start-bds.ps1` | 再次检查进程和世界，归档上一轮日志，启动 BDS |

两项任务分别使用 `LDGalleryOffline/python.exe -B -X utf8`，前一个退出后才启动下一个。无需结束其他 Python 进程。守护脚本在正常停服后结束，在异常退出后重新进入启动检查。直接启动 BDS 会跳过离线任务。

## 安装与升级

- 基础包安装见 [README](README.md#安装与验收)。启用 Beta APIs，确认可加载 `@minecraft/server 2.11.0` 和 `@minecraft/server-ui 2.4.0-beta`。初次安装先在隔离世界验收。
- 生产适配器读取 `logs/console-latest.log` 中的 `LDSIGN_QUEUE`。必须先读取再轮换日志。若跳过了某次固化，先核对归档日志中的待处理记录，不能假设启动器会自动补读历史日志。
- `LDSignOffline/compiler/` 保存编译器、模板、基础资源、完整 `order.json` 和追加的 PNG。更新前核对线上 BP 的 `scripts/index.js` 与本地索引前缀逐项相同。保留用户修改的副名称及尽头方位。不要用基础库覆盖追加项，也不要重排旧编号。
- 离线环境使用 Python 3.12、Pillow 13、Playwright 及其依赖。现有生产适配器从 `LDSignOffline/engine/cn.ttf` 读取鸿蒙黑体粗体，调用已安装的 Chrome。仓库默认渲染器使用 Edge，字体由 `LDSIGN_CN` 指定。字体与运行环境需自行准备。
- 生产包位于 `worlds/<世界>/behavior_packs/LDSignDDUI` 和 `worlds/<世界>/resource_packs/LDSignDDUI`。仓库的 `publish.before_start` 适用于测试服的根目录包和 `city.log`，不能直接拿来替换生产适配器。
- 编译器按主名称、副名称、款式和可选尽头方向去重。每 8 个牌面一组，仅向末尾追加。1.15 版本号末位为道路牌面数减 160 再加公交索引修订号。若仅替换贴图且数量不变，要单独规划版本递增，同时更新 BP、RP、依赖与世界引用，避免客户端沿用缓存。

## 包列表校验

停服修改前，记录两个世界包列表的 UUID、版本和顺序。首次安装只各增加一个 LDSign 条目，升级只改对应版本。其他条目及顺序必须保留。Windows PowerShell 5.1 可能把数组再次包装成带 value 和 Count 的对象。写回前先对候选 JSON 做往返校验，再逐项比对原列表。

在 BDS 根目录执行以下只读检查。它核对列表结构、重复 UUID 和 LDSign 的版本，仍需对照变更前的完整清单。

```powershell
$level = (Select-String -Path server.properties -Pattern '^level-name=').Line.Substring(11)
$world = Join-Path 'worlds' $level
foreach ($kind in 'behavior','resource') {
    $path = Join-Path $world "world_${kind}_packs.json"
    $raw = Get-Content -LiteralPath $path -Raw -Encoding UTF8
    $rows = $raw | ConvertFrom-Json -ErrorAction Stop
    if ($raw.TrimStart()[0] -ne '[' -or !$rows.Count) { throw $path }
    $seen = @{}
    foreach ($row in $rows) {
        $id = [string]$row.pack_id
        if (!$id -or $seen.ContainsKey($id) -or $row.version.Count -ne 3) { throw $path }
        $seen[$id] = $row.version -join '.'
    }
    $manifest = Join-Path $world "${kind}_packs/LDSignDDUI/manifest.json"
    $header = (Get-Content -LiteralPath $manifest -Raw -Encoding UTF8 | ConvertFrom-Json).header
    if ($seen[$header.uuid] -ne ($header.version -join '.')) { throw $manifest }
    "$kind packs=$($rows.Count) LDSign=$($seen[$header.uuid])"
}
```

启动后对照日志中的 Pack Stack 检查行为包。另查资源包引用及客户端实际显示，不能从行为包日志推断资源包全部生效。

## 异常处理与验证边界

- 返回码 10 表示离线入口缺少守护程序标记，11 表示路牌步骤失败。地图画步骤原样返回其退出码。任一步失败都应停止本轮启动，保留原日志并检查输出。若写入中断，先核对两个包、索引和世界引用，避免直接启动。
- 若启动后只剩 LDSign 或包数量异常，立即停止玩家进入并正常停服。检查数组嵌套、缺失 UUID 和版本，恢复完整列表后重新验证。缺包运行过的世界还要检查当时加载的区块、自定义方块及实体。修复列表本身不能证明存档未受影响。
- 停服卡住时检查日志、进程和世界写入情况。强制结束有数据丢失风险，守护程序还可能自动拉起下一轮。不要批量结束进程。
- 隔离副本已验证新增一条、重复新增零条、双包版本同步及失败拦截。串行测试的地图画步骤使用占位命令。首次实际启动仍需核对真实地图画索引、日志归档、客户端重连和固化结果。

更多设计与测试记录见 [机制文档](MECHANISMS.md)。
