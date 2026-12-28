# 7k7k.app 独立核验服务 1.0

适配已经安装简化向导的宝塔 V2.5.0。程序只监听本机 HTTPS 127.0.0.1:27339。服务使用独立系统账户，无权读取钱包 S 密钥、Pi Platform API Key 或游戏账本。授权文件签发方、实时证据签名方和核验器各自持有不同密钥。不接受前端自报年龄、IP 推断地区、登录成功代替 KYC，或本站自行签发运营许可。

**实际边界** 本项目实现核验规则、签名验证及决策服务。它不能替代真实身份与位置证据、运营许可和 Pi 平台的主网权限。附带协议是本项目的对接协议，未假定任何现实机构已支持。未接入指定机构时不会开放资金业务。业务配置不向用户授权，逐笔审核仍然必需。

## 站点管理员

- 对下载的 ZIP 先核对 SHA-256，在 root 私有目录运行 `/usr/bin/python3 -I verifier.zip install`。安装器先检查已安装的 V2.5.0 文件、向导和 Node 运行环境。重复安装不会生成新身份。不会修改 Nginx、重新启动游戏或读取钱包。
- 只有 `/opt/7k7k-verify/request.json` 是对接方登记用的公开资料。此文件不是 Pi 官方签发的凭据。只应向获准对接方发送此文件，它含站点用途和本机核验公钥。禁止提供 `/etc` 中的私有配置。
- 服务管理命令为 `/usr/bin/python3 -I /opt/7k7k-verify/manage.zip status`。服务响应不等于真实授权与资金联调通过。需要暂停时先按业务流程处理在途订单和申诉。通过 `systemctl stop k7-verify.service` 可停止签署新决定，保留本地记录。服务关闭时进行中的资金业务可能无法完成新的资格核验。
- 申请人在获准业务范围内核实外部签发机构身份后，经独立、可信的渠道固定机构验签公钥。运维方将公钥放在 `/etc/7k7k-verify/issuer.spki`，将该机构签发的授权放在同目录的 `grant.json`。必须分别核实来源，不能自行生成或仅信任与授权同包附赠的公钥。私有目录权限 0700，文件属主 root，权限 0600。不要使用玩家自报资料或来源不明的签名文件。
- 资料可以在初次安装后独立交付。管理命令的末尾改用 `enroll` 即可完成登记。安装器检查签名、用途、地区、期限和钱包，发出不含玩家信息的一次性挑战。回签通过才生成 `/etc/7k7k-funds/enrollment.json`。新内容只写入空位置，相同文件可重复检查。已绑定其他配置时停止，绝不自动换绑或清除账本。运行环境只对本机账本服务增加本地证书信任，签发的是限于本机的非 CA 证书，有效期 365 天。到期或授权变化前应安排受控更新和重新核验。
- 获批应用管理员另行在 `/etc/7k7k-funds/pi-platform-key` 配置对应的 Pi Platform API Key，root 私有文件。核验器无权使用该文件。不会自动读取主题商城凭据。该应用需要获准的主网入款和出款钱包，且有足够备付。证据端状态检查并不验证 Pi API Key。
- 最后在 SSH 或证书有效的 HTTPS 终端执行 `/usr/bin/python3 -I /opt/7k7k-verify/manage.zip wallet`。核对应用、收款地址、费用与限额，只输入对应出款钱包的 G 地址及不回显的 S 密钥。遇到不符立即退出。严禁在 HTTP、聊天、网页表单、命令历史或截图中暴露密钥或助记词。不要使用曾交给不可信软件的钱包。
- 输入 SAVE 只保存与启动检查。核验通过、拒绝、撤销、实时位置、主网钱包和账本逐笔联调、独立安全审查及异常返还流程全部核实后，方可选择 PUBLISH 切换首页。未验证时按回车保留现网。不得回滚有真实订单的数据库。

## 核验及授权机构接口

系统不提供生产签发器。真实服务需由核验方或获批准的适配层签署数据并负责真实性、同意记录、撤销及授权范围。普通 Pi 登录无法独立证明年龄、当前位置或准入资格。受信授权和证据的密钥必须独立于站点。下面的业务字段与 [V2.5.0 配置说明](7k7k-v250-integration.md) 使用相同单位。

所有时间戳均为 Unix 毫秒。公钥为 Ed25519 的标准 Base64 DER SPKI。签名信封为 JSON 对象，含 payload 字符串和 signature 字符串。签名覆盖原始 payload UTF-8 字节，使用 Ed25519，签名值为无填充 Base64URL。证据 payload 为紧凑 JSON 字符串，键名不得重复。署名机构应核验实际文件和开户记录，不接受自行勾选的许可声明。

**授权** grant.json 的 payload 限定字段如下。

- purpose 固定为 7k7k-operator-grant-v1，aud 固定为 https://7k7k.app/，network 为 Pi Network，useCase 为 redeemable-game-stakes。id 是本次授权标识。decisionKey 必须为核实过的 request.json 中的本机公钥，换机时不能复用其他机器的授权。validFrom、expires 定义有效期。
- piMainnetIn、piMainnetOut、useCaseApproved 是签发方已独立查证的布尔授权结论。任何一项缺失或不成立均拒绝。
- proofUrl 是证据服务 HTTPS 地址，使用外部域名和公网 IPv4，禁止认证信息、查询参数和重定向。proofKey 是独立证据验签公钥。
- config 只包含 K7_APP、K7_OPERATOR、K7_APPROVED_REGIONS、K7_MERCHANT、K7_OUTGOING、K7_STAKES、K7_STAKE、K7_DEPOSIT、K7_MAX_WITHDRAWAL、K7_FEE_BPS、K7_MAX_FEE_UNITS。地区含实际许可编号、有效期与法定最低年龄。核验器按地区与总授权的较早时间失效。config 中不填写 K7_AUTHORITY 和 K7_DECISION_KEY，生成 enrollment.json 时由本机添加。严禁加入任何私钥、个人证件、令牌和 API 密钥。

**证据查询** 经 HTTPS POST 到 proofUrl。接入方先核验预登记的本站核验公钥、授权、时间戳及单次 challenge。不可仅凭请求附带公钥建立信任。请求的签名 payload 包含 purpose 为 7k7k-inquiry-v1、aud、grantId、kind、iat、challenge、decisionKey 与 request。kind 为 status 时 request 为 null，不提供用户信息。kind 为 user 时 request 为账本业务请求，含本次用户、会话、操作、金额或档位和 nonce。必须在独立受信流程中关联本人、设备和当前物理位置。缺乏证据应拒绝，禁止仅凭 UID 签发通过结论。

**返回值** HTTP 200 及 application/json 签名信封。purpose 为 7k7k-evidence-v1，aud、grantId、kind 对应查询。inquiryHash 是本次请求 payload 原始 UTF-8 字节的 SHA-256 小写十六进制摘要。active 反映授权是否仍有效。iat 不能早于当前 10 秒或晚于当前 1 秒，exp 距 iat 最多 60 秒且接收时剩余至少 1.5 秒。超时、撤销、错误签名和旧回包均停止处理。

user 回复额外包含 uid、session、subject、wallet、area、license、ageAtLeast、piKyc、locatedAt、locationValidUntil。布尔结论为 eligible、revoked、identityMatched、ageVerified、walletVerified、locationVerified、localLawAllows、notExcluded、limitCheck、licensed、useCaseApproved、piMainnetIn、piMainnetOut、consentVerified。提现须另含本次独有、绑定收款人和金额的 permit，8 至 1024 个可打印非空白 ASCII 字符。不得包含身份证原件、经纬度或原始出生日期。核验器检查年龄、钱包绑定、30 秒内的位置、排除与限额，再签署短期决定。提现另查 Pi 主网目标账户。请求与回复本身不创建订单，不构造或发送链上交易。

## 官方依据

[Pi 平台 API](https://developers.minepi.com/docs/api-reference/PlatformAPI) · [PiVerify 条款](https://piverify.minepi.com/terms) · [主网钱包申请说明](https://developers.minepi.com/docs/build-first-app/Launch)
