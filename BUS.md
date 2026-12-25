# LDSign 公交站牌 1.15

## 已有 LDSignOffline 的服务器

停服备份后，将 LDSign-Bus-Offline-1.15.zip 解压至 LDSignOffline。补丁不包含道路 order.json、路牌贴图、字体或 Python，沿用原 1.10 编译环境、engine/cn.ttf 和 Pillow。首次运行从 LD Core 的线路缓存生成公交索引。已有公交索引的服务器保留原 compiler/dist/bus，不能用另一份覆盖。首次升级请通过原离线启动器同步世界包，不要用演示包覆盖已有道路索引。

LD Core 在运行期间更新 mods/LDPublicData/lines.json。boot.py 在下次开服前读取该缓存及 logs/console-latest.log 中的 LDSIGN_BUS 记录。已保存在世界中的待处理请求也会参与编译，日志轮换后无需再次提交。首次无缓存时没有新站点可选。保留 compiler/dist/bus 及其 index.json，和道路索引一起备份。原始快照仅含 name 和 stations，单一走向的线路按 LD Core 规则反转补齐返程，多记录同名线路按缓存站序列出。仅排除数字号线，缓存无交通分类。没有班次时以横线表示。

## 游戏内

从建筑分类放置公交站牌，底座上方留四格。拥有 ldsign.edit 标签的玩家点击任一格，输入站名，点击匹配结果，再逐条选择线路方向。点击选中，再次点击取消。按所选方向自动判断始发和途经。选择顺序为正面从上到下三张，再排背面三张。已生成的配置立即套用，新配置下次离线编译后在区块加载时套用。混合线路分左右牌头，纯始发只放左侧。撤线后空位保留，重新编辑时可清空重选。

## 开发检查

在 LDSign 源码目录设置 LDSIGN_CN 指向鸿蒙黑体粗体。执行 python test_bus.py、python test.py 和 node test_bus_ui.mjs。单独运行 pack.py 只打包已有索引。基础 mcaddon 不包含服务器线路缓存，线路选择和新增配置需要离线编译器。

## 1.13 贴图与清理

线路卡、公益标语和牌头分别按像素及调色板去重，杆件使用公共色板。按钮用 DDUI imageDetails 绑定资源包图标。两栏站名分别计算行距，只有一行时居中。

启动器须在停服后运行。自动清理需要与启动器 Python 匹配的 leveldb 和 amulet_nbt，只在停服后打开现有世界数据库，退出时不请求压缩。扫描失败时保留全部索引。程序保留默认方块、存档引用和本轮排队配置，删除无引用贴图，保留槽位历史以便以后重新生成。备份不参与清理。升级已有站牌服务器时请保留现有 compiler/dist/bus。站牌图标随资源包更新。
