# 7K7K Club · V2.2.0

[全球先锋棋牌大厅](https://7k7k.app/club-ws/) · [玩法指南](https://7k7k.app/club-ws/?tour=1)

适用于已安装 7k7k.app WebSocket 版的宝塔 Linux 服务器。程序运行于 Node.js 24，使用原有 SQLite 数据库和 Nginx 路由。升级不要求重新导入战绩。

## 更新内容

- 五款游戏共享全球快配入口。优先选择有真人等候的桌，空队列默认汇集到双人国际象棋。已离开的等待席会过期。
- 好友房支持二维码、系统分享、复制链接和六位房间号。加入前显示游戏和房号，房主确认开局。二维码在设备上生成。
- 七日活跃日历、连续天数、每日挑战推荐、今日徽章分享和一键重玩。游戏积分与徽章不参与货币交易。
- 德州扑克提前初始化音效，长按可调整加注。补充麻将滑选、斗地主选牌预览、国际象棋落点提示和 21 点触控反馈。
- 适配 Cloudflare 原有 Web Analytics 脚本和上报路径，保留 Pi 授权与嵌入设置。仅请求 Pi 用户名。支持游客试玩与十种界面语言。

## 升级与回滚

下载同一提交中的 `7k7k-club-v2.2.0.zip` 和 `7k7k-club-v2.2.0.zip.sha256` 到站点目录以外的空目录。核对可信摘要后，在该目录用宝塔 root 终端执行以下命令。

```bash
(
 set -eu
 umask 077
 sha256sum -c 7k7k-club-v2.2.0.zip.sha256
 python3 -m zipfile -e 7k7k-club-v2.2.0.zip .
 bash 7k7k-club-ws/upgrade.sh
)
```

升级前先等待正在进行的比赛结束。程序会备份并短暂停服，随后自检版本、快配、周赛、七日记录、Pi 嵌入策略、统计策略和 WebSocket。安装器会在切换失败时尝试自动恢复。若需要手动恢复升级前快照，用 `bash /opt/7k7k-club-ws/rollback.sh`。手动回滚会撤销升级后的新增记录，并要求玩家重新登录。

部署后在 Pi Browser 验证真实授权、两部手机同桌和 Cloudflare 后台入数。详情见包内 README.md。
