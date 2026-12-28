# 7k7k.app V2.5.0 准入服务对接说明

## 可直接发给服务商的请求

> 我们希望为 7k7k.app 的五款棋牌接入实名、年龄、实时位置、许可范围和钱包归属核验。业务涉及 Pi 主网充值、按输赢结算、站点收费及用户提现。请先确认可支持的业务类型和地区、授权依据以及如何将本人核验和实时位置关联至 Pi UID 和本次会话。若支持，请按下文提供签名决策接口及前五项配置，另经安全渠道下发接口访问凭据。请说明拒绝、过期、撤销及联调流程。请勿索取钱包私钥或助记词。

## 一次交付的非密配置

请接入技术方协调核验方和运营方核实资料，按 [JSON Schema](7k7k-v250-enrollment.schema.json) 一次交付 UTF-8 编码的 `enrollment.json`。结构验证通过只代表字段格式符合要求。管理员核实来源和摘要后，把文件保存在服务器的 `/etc/7k7k-funds/enrollment.json`。目录归 root 所有、权限 0700，文件归 root 所有、权限 0600。通过可信渠道确认源站和验签公钥。以下 13 项为全部顶层字段，整数、数组、对象按原生 JSON 类型传递。表内没有可直接用于生产的默认值。

| 字段 | 内容 |
| --- | --- |
| `K7_APP`、`K7_OPERATOR` | 与核验方登记一致的应用和运营主体标识，分别为字符串 |
| `K7_AUTHORITY` | 核验服务 HTTPS 源站字符串，不附接口路径、账号、查询参数或片段 |
| `K7_DECISION_KEY` | 核验机构 Ed25519 验签公钥，DER SPKI 编码后转为标准 Base64 字符串 |
| `K7_APPROVED_REGIONS` | 非空对象。每个获准地区代码对应一项，内含许可编号字符串 `license`、最低年龄整数 `minAge` 和许可到期 Unix 毫秒整数 `expires`。最低年龄采用当地法定要求与 18 岁中的较高者 |
| `K7_MERCHANT`、`K7_OUTGOING` | 经确认的应用主网收款及出款 G 地址，两个不同的字符串 |
| `K7_STAKES`、`K7_STAKE` | 1 至 8 个不同的正整数档位组成的数组，以及其中一个整数默认档，单位为 7K |
| `K7_DEPOSIT`、`K7_MAX_WITHDRAWAL` | 充值面额与单笔提现上限，均为正整数 7K。充值面额至少等于默认档，各档和两项额度均不超过 1000000 |
| `K7_FEE_BPS` | 整桌费用的整数基点，范围 0 至 3333，乘以每个档位均须为偶数 |
| `K7_MAX_FEE_UNITS` | 每笔网络费上限，正整数，单位为 0.0000001 Pi |

**严禁在文件中写入 Pi API Key、核验服务访问凭据、任何私钥、助记词或用户授权令牌。** 此文件只描述接入配置，不能授予用户资格。已有账本绑定应用、主体、钱包、核验源站及验签公钥，切勿自行替换。

## 业务接口

本机签名模式下，大厅服务端向核验源站发送 `POST /v1/decisions`。使用 HTTPS、JSON 和独立的 Bearer 访问凭据，超时 4.5 秒，不跟随重定向。这是项目自定义协议，Pi 登录仅确认用户身份。

- 请求含 `aud`（`https://7k7k.app/`）、`app`、`operator`、`network`（`Pi Network`）、`payoutChannel`（`pi-platform-a2u`）、`merchant`、`source`、`stake`、`feeBps`、`depositK`、`maxWithdrawalK`、`unitsPerPoint`、`action`、`uid`、`session` 和每次新生成的 `nonce`。每个 7K 对应 10000 个最小记账单位。
- `login` 申请会话资格。`deposit`、`approve` 绑定 `id`、`paymentId`（可为空）、`units` 和 `wallet`。`enter`、`play` 绑定 `game`、`entry`、实际 `stake` 和 `feeBps`，后者另含房间号 `code`。`withdraw` 绑定 `id`、`units` 和 `wallet`。
- 核验方须独立关联本人、设备和当前物理位置。请求本身没有年龄、位置或许可证明，证据不足、资格撤销或不支持该业务时应拒绝。

## 签名和验收

HTTP 200 响应外层 JSON 包含两个字符串。核验方用 Ed25519 对 `payload` 原始 UTF-8 字节签名，将 Base64URL 编码的签名放入 `signature`。`payload` 是序列化的 JSON 文本。`requestHash` 为字符串 `decisions`、单个 LF 换行和原始请求体依次拼接后计算的 SHA-256 小写十六进制值。不要重新序列化请求体。签名文本 `payload` 长度须小于 16000 个字符。提现时由 `body`、`payload` 和 `signature` 组成的序列化证明还须控制在 8192 个字符内。

时间均为 Unix 毫秒。签发时间 `iat` 相对验签时刻最多早 10 秒、晚 1 秒。`exp` 距验签时刻须超过 1 秒，且距签发最多 60 秒。`locatedAt` 最多早 30 秒、晚 1 秒。`locationValidUntil` 和地区许可有效期均须覆盖 `exp`。

签名决定须绑定 `uid`、`session`、稳定的本人标识 `subject`、唯一 `decisionId`、`area`、`license` 和本人 `wallet`。核验方按证据返回 `allow`、`licensed`、`piKyc`、`identityMatched`、`ageVerified`、`ageAtLeast`、`locationVerified`、`localLawAllows`、`notExcluded`、`limitCheck`、`walletVerified`、`piMainnetIn`、`piMainnetOut`、`useCaseApproved`。其中 `piKyc` 为状态字符串，核验通过时为 `passed`，`ageAtLeast` 为已核验年龄下限的整数，其余核验结论均为布尔值。提现还需绑定本次申请的 `permit`，长度为 8 至 4096 个不含空格的可打印 ASCII 字符。本机签名器会再次验证原决定、金额和收款人。

上线前逐项联调准入通过与拒绝、过期、服务中断、会话或金额不符、区域变化和真实收付回执。配置导入成功、首页可访问或 `availability.open` 均不能证明这些检查已经通过。
