# 7K7K 根域名验收包 1.0

仅供已安装独立 Node.js 24.24.0 版 club-ws 的宝塔站点。根域名验收页使用 https://7k7k.app/?k7=review 。任何人都能看到关闭提示。普通首页、PHP、原大厅和旧数据库保持原状。不要输入密钥。此包没有签名进程、生产配置或可用的资金功能。未接入外部身份与地区核验、业务授权和生产收付服务。

## 安装与验收

用固定提交地址下载 7k7k-root-review-v1.zip，在宝塔 Linux root 终端验证发布的 SHA-256 后直接运行 `python3 -I 7k7k-root-review-v1.zip`。ZIP 中的 __main__.py 是可读的安装程序。要求 Python 3.7+、systemd 235+、原版独立 Node 运行时和至少 180 MiB 可用空间。执行前先确认原站首页、旧大厅和本机 HTTPS 均正常。需保留宝塔的站点扩展 include。

程序只在 /opt/7k7k-root-review 安装独立版本，增加 7k7k-root-review.service 和站点扩展 7k7k-root-review.conf。它会复制和校验原版 Node，仅监听 127.0.0.1:27319。Nginx 只接管验收参数和 /_7k/。上线前后比对首页及旧大厅标题，并核对本机 TLS 证书、静态资源、WebSocket 握手和接口关闭状态。失败会尝试撤回新增配置。发生异常时请检查终端提示。若站点使用 CDN，请确认没有忽略查询参数或强制缓存根路径。

重复执行同版不会覆盖已有服务。安装后可运行以下命令。
- 复查　`python3 -I /opt/7k7k-root-review/manage.zip status`
- 移除　`python3 -I /opt/7k7k-root-review/manage.zip rollback`

移除时保留独立备份和状态目录。服务配置发生人工修改时停止自动覆盖。没有启用主网、替换默认首页或把验收服务当成生产服务的选项。
