# 7K7K 全球先锋棋牌大厅 V2.0.3

修复 Pi Browser 的身份请求被大厅策略拦截导致 PI-08 的问题。大厅的 HTTP 响应头和 HTML 元标签同步允许 Pi 官方 SDK 连接 `https://socialchain.app/v2/me`。游戏桌、脚本来源、嵌入来源、授权范围和服务器验证机制保持不变。

## 从 V2.0 至 V2.0.2 升级

待当前对局结束再操作，升级会短暂重启大厅服务。先下载本目录的 ZIP 和校验文件，在空目录中执行以下命令。

```bash
(
  set -eu
  umask 077
  sha256sum -c 7k7k-club-v2.0.3.zip.sha256
  python3 -m zipfile -e 7k7k-club-v2.0.3.zip .
  bash 7k7k-club-ws/upgrade.sh
)
```

脚本会备份、检查数据库，并验证大厅版本、Pi 嵌入及身份访问策略、战绩接口和 WebSocket 握手。沿用现有 Nginx 配置和旧入口设置，已导入旧战绩的站点无需重复导入。安装和回滚说明见压缩包中的 README.md。

## 验收

在 Pi Browser 重新打开大厅，点击 Pi 登录，再点金色按钮。曾经允许读取用户名的账号可能直接进入个人中心。确认显示正确的 Pi 用户名即可。不要分享登录凭证、钱包资料或访问令牌。游客可继续免登录试玩。

93 项自动化测试通过。已使用当前官方 SDK 和模拟 Pi 身份服务复现旧版错误，并验证修复、拒绝登录、禁用 Cookie、五款游戏的本地 WebSocket 对战、升级及回滚。正式账号需在部署后用 Pi Browser 验证。
