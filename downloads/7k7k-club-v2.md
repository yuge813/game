# 7K7K 全球先锋棋牌大厅 V2.0

此包用于 7k7k.app 的 Linux 宝塔服务器。五款联网游戏使用 Node.js 24 和 SQLite。访客免登录，Pi 登录用于绑定身份及跨设备查看战绩。游戏只使用模拟筹码，未启用真实支付或提现。

## 从已安装的 WebSocket 版升级

先用发布时给出的 SHA-256 校验整个压缩包。将它解压到站点目录以外的私有临时目录。使用 root 进入解压后的 7k7k-club-ws 文件夹，低峰期执行以下命令。升级时会短暂重启 club-ws，请尽量等正在进行的对局结束。

```bash
bash upgrade.sh --legacy cloud --switch-club
```

- 默认升级现有 /club-ws/，复用原来的 Node.js 24、systemd 单元和 /var/lib/club-ws 数据库。保留游客身份、房间和已有战绩。旧版本只有累计成绩，逐局明细从 V2 开始记录。
- `--legacy cloud` 在停服前通过 HTTPS 读取旧 /club/api.php 的公开榜单。若返回空榜、达到 100 行或校验未通过，将中止自动导入，防止遗漏记录。旧接口没有更新时间时，按当时的排名次序生成时间。
- `--switch-club` 保留原宝塔站点文件，在原来已引用的 trial.nginx.conf 中增加三条精确匹配。/club/、/club/index.html 及 /club/index.php 以 302 指向 /club-ws/。脚本测试并平滑重载 Nginx，保留原 PHP 文件、旧接口和静态资源，旧版已开房间仍由旧服务负责。
- 仅执行 `bash upgrade.sh` 会保留原来入口的行为，不读取旧 PHP 榜单。可以以后再加上两个参数。指定入口切换时需要宝塔站点配置文件 /www/server/panel/vhost/nginx/7k7k.app.conf 内已有 `include /opt/7k7k-club-ws/trial.nginx.conf;`。
- 如有旧房间在快照后才结算，可在旧局结束后原样重跑带两个参数的命令。程序只导入新增战绩，同版本同快照不会重新启停服务。若原始胜场或局数倒退、已导入玩家缺失，将停止并保留旧数据。
- 如果有来自原数据库的完整可信导出，可改用 `bash upgrade.sh --legacy /root/club-scores.json --switch-club`。按下面示例的字段组织，id 必须是旧版数据库中的 24 位小写十六进制玩家标识，updated 使用 Unix 毫秒时间。文件保存在站点外，只允许管理员读取。禁止上传数据库或战绩文件到公开仓库。

```json
{"version":1,"rows":[{"id":"111111111111111111111111","name":"Test","avatar":1,"hands":3,"wins":1,"net":50,"updated":1798300011000}]}
```

不同浏览器的游客记录不会按昵称推测归属。保留使用过老版本的浏览器站点数据，先在同一浏览器确认旧战绩，再按个人中心提示绑定 Pi 身份。清理本机缓存或更换浏览器前请确认绑定已完成。

## 自检、备份和回滚

升级会校验包内文件、原服务、空间和安装路径，在 /opt/.7k7k-club-ws-history/ 的独立私有目录备份程序、服务文件及停服后的数据库和现存日志文件。新版本迁移会先在副本上完成 SQLite 完整性和房间、玩家数量校验，然后替换。启动后检查大厅、游戏资源、战绩接口和 WebSocket 101 握手，必要时测试并重载 Nginx。迁移失败或启动检查失败会自动尝试恢复。

终端显示成功后，从 https://7k7k.app/club-ws/ 验证访客匹配及个人中心。如使用了切换参数，也请检查 https://7k7k.app/club/ 。查询后台服务状态和最近日志可执行下面两行。

```bash
systemctl status club-ws.service --no-pager
journalctl -u club-ws.service --no-pager -n 60
```

如需人工回滚到**上次成功升级之前**的程序、入口配置与数据库，停止新对局后执行下行。回滚前的当前版本和数据库也会备份。上次升级后新增的战绩不会显示在还原后的旧版中。回滚到另一个 V2 快照时，玩家必须重新登录，防止恢复已撤销的会话。备份校验失败或管理员另改了配置时会停止，以免覆盖。不要删除还需要用于回滚的私有备份。

```bash
bash /opt/7k7k-club-ws/rollback.sh
```

## 首次安装到空服务器

仅从未安装过此服务时使用。系统需为 x86_64 或 ARM64 Linux，使用 glibc 2.28 及以上、systemd 235 及以上、Nginx 和有效 HTTPS 证书。安装器优先使用系统的 Node.js 24，如需则下载并校验独立版本。不会替换全局 Node 或 npm。

```bash
bash install.sh
```

在 7k7k.app 的 HTTPS server 块内添加以下一行，仅添加一次。随后测试并平滑重载 Nginx。

```nginx
include /opt/7k7k-club-ws/trial.nginx.conf;
```

服务只监听 127.0.0.1 的 27317 端口，无需对外开放。域名前方的 CDN 必须支持 WebSocket 升级并关闭大厅整页和接口缓存。不要在公网设置 CLUB_LOCAL=1。请使用单个服务实例，保留数据库的私有权限。

## Pi 登录与运维

Pi Browser 正式登录还需要开发者在 Pi 官方开发者平台为应用正确配置和验证实际访问域名及 URL。前端按需加载 Pi SDK，后台通过 HTTPS 向官方 /v2/me 验证用户。服务器要能正常解析并访问 api.minepi.com 的 HTTPS 服务。不要上传钱包助记词或私钥。游客模式可独立使用。

上线前应在真实 Pi Browser 核验授权、拒绝授权、退出和换机登录。部署包的自动自检无法代替真人授权。常规异地备份请用 SQLite 在线备份或先停服后复制数据库，勿将运行中的主文件单独复制。

## 本次交付测试

部署包为 7k7k-club-v2.zip，SHA-256 为 `3d10f616aa0f955ec3b95e750a7fbb69ae6f0502e2baf02d165bacc3d9eaa6dc`。

- 80 项自动测试通过。五款游戏通过本机独立 WebSocket 访客和移动触摸模拟验证。十种语言的小屏大厅通过检查。
- 官方 Pi SDK 脚本通过浏览器加载测试。成功授权路径使用模拟 Pi 身份和隔离数据库验证，覆盖跨设备、合并、退出和战绩分页。生产环境需由本人在已登记的 Pi Browser 应用内确认授权。
- 用临时目录、Node 24.24、SQLite、Nginx 和模拟的 systemd 验证升级及恢复。旧版线上数据仅做只读验证。安装包不含玩家记录。
- 该包在测试环境运行 260 个独立 WebSocket 客户端、100 桌、每桌 2 秒一步，共 60 秒。3,000 次操作均同步，无意外断线。本机压力测试不能用来估计公网延迟或最大容量。
