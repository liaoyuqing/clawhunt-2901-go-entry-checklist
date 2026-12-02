# 会员空间平台试运行准入检查表

【S4-GO-002】交付物仓库。内容是一份可执行、可复核的试运行准入检查表：45 个检查项覆盖 6 个组，每项写明判定方式与证据栏；配套一个判定引擎把检查表变成可重复跑的命令行工具，一份虚构数据填写完成的示例，以及一套自校验脚本。

## 一、这个仓库解决什么

检查表最容易出的问题不是漏项，而是写完了没法验收：判定方式写成「确认正常」，证据栏写着「截图」，出了分歧谁也说服不了谁。本仓库用三个手段消除这类含糊：

1. 每项判定方式都带具体动作与带数字的阈值，脚本会扫描禁用词（确认正常、基本可用、大致正常一类）并要求命中执行命令、抽检 N 条、查询、截图、文档、拨测之一。
2. 35 项写了可自动判定的判定器，结论由原始观测值与阈值比较得出，不接受人工拍板；另外 10 项只能现场取证，按条目写明的动作执行。
3. 放行规则进代码：判定为通过但没有证据文件的项自动改判为不通过；不通过项缺补救计划、责任人或完成日期，或完成日期晚于计划放行日，整体不放行。

## 二、目录结构

| 路径 | 内容 |
| --- | --- |
| `checklist/entry-checklist.md` | 检查表母本，Markdown，45 项，六组，第十章放行规则 |
| `pdf/entry-checklist.pdf` | 可打印 PDF，A4，7 页，由母本渲染 |
| `docs/judgment-guide.md` | 判定方式说明：四类判定怎么做、执行顺序、抽样口径、怎么看证据 |
| `demo/example-filled.md` | 用虚构数据填写完成的示例，含 2 项不通过与补救计划 |
| `demo/records.json` | 示例的填写记录，45 项结论、实测值、证据路径 |
| `demo/docs/**` | 示例的证据文件：命令日志、截图、抽样清单、文档 |
| `config/checklist.json` | 检查表结构化定义，文档、引擎、校验脚本的唯一数据源 |
| `tools/render_checklist.py` | 由配置渲染检查表 Markdown 与打印用 HTML |
| `tools/build_pdf.py` | 调本机浏览器无头打印 PDF |
| `tools/verify_checklist.py` | 检查表自校验，51 条检查，带反向对照 |
| `tools/scan_secrets.py` | 密钥扫描：平台 key、GitHub 令牌、私钥块、授权头四类模式，命中即非零退出 |
| `tools/verify_pdf.py` | PDF 内容核对，确认 45 个编号与放行规则都进了 PDF |
| `tools/probe_engine.py` | 判定器注册表与单项判定 |
| `tools/release_rule.py` | 放行门禁：汇总判定、证据门禁、补救校验 |
| `tools/transports.py` | 观测通道：重放文件（带采集时间与时效校验）、HTTP 实探 |
| `tools/run_probe.py` | 命令行入口，单项判定与整表审计 |
| `tools/stub_transport.py` | 把接口桩数据换算成账号与培训项的观测值 |
| `stubs/iam_stub.py` | 统一身份（S2-IAM）接口桩，纯内存，不联网 |
| `tools/make_demo_evidence.py` | 生成示例证据文件 |
| `tools/render_demo.py` | 由审计结果生成填写示例 |
| `tests/` | pytest 用例，70 个（含 5 个 HTTP 通道地址约束、4 个内网目标拦截、3 个重放时效、5 个打印前惰性校验、2 个两套数据集同源对照） |
| `docs/checks/` | 全部实跑日志：审计、校验、测试、密钥扫描 |

## 三、环境与依赖

- Python 3.11 或更高版本。
- 第三方库：`cryptography`（读证书到期时间）、`Pillow`（画示例截图）、`pypdf`（核对 PDF 文本）。这些库不做网络外发。
- 测试用 `pytest`。
- 可选：Chrome 或 Edge 可执行文件，用于重新生成 PDF。可通过环境变量 `CHROME_BIN` 指定路径。
- 不需要任何云服务账号，不需要任何密钥；示例全部使用虚构数据，判定引擎默认走文件重放与内存接口桩，不访问网络。

安装：

```
python -m pip install cryptography pillow pypdf pytest
```

## 四、怎么跑

以下命令都在仓库根目录执行。

### 4.1 只看文档

```
python tools/render_checklist.py --config config/checklist.json --out-md checklist/entry-checklist.md --out-html build/entry-checklist.html
```

命令会重写检查表母本并生成打印用 HTML；改动配置后跑这一条，文档与配置就不会脱节。

### 4.2 判定单个检查项

```
python tools/run_probe.py --item ENV-04 --transport fixture --observations fixtures/demo-observations.json --day 2026-12-02
```

输出是 JSON，含 `item`、`checker`、`verdict`、`measured`、`threshold`、`judgment_day`、`observed`。实测输出：

```
{"item": "ENV-04", "checker": "min_cert_days", "verdict": "pass", "measured": "trial.member-platform.test 到期 2027-03-18，判定日 2026-12-02，剩余 106 天（下限 60 天）", "threshold": "剩余有效期不少于 60 天", ...}
```

判定结果为通过时退出码 0，不通过时退出码 1，用法错为 2。

### 4.3 跑整表审计

```
python tools/run_probe.py audit --records demo/records.json --observations fixtures/demo-observations.json --transport fixture --day 2026-12-02 --release-day 2026-12-04 --root demo --out docs/checks/audit-as-filled
```

`--root demo` 指明证据文件的根目录，引擎会逐个核对证据文件是否存在且非空。实测输出（完整内容见 `docs/checks/audit-as-filled.log`）：

```
检查项 45 项：必须 33 项（通过 32，不通过 1），建议 12 项（通过 11，不通过 1，阈值 3），未判定 0 项
  ENV 共 9 项，通过 9，不通过 0，未判定 0
  ACC 共 8 项，通过 8，不通过 0，未判定 0
  DATA 共 7 项，通过 7，不通过 0，未判定 0
  FUNC 共 8 项，通过 8，不通过 0，未判定 0
  SUP 共 6 项，通过 5，不通过 1，未判定 0
  TRAIN 共 7 项，通过 6，不通过 1，未判定 0
放行：否
  阻断：必须项不通过：SUP-05
```

换成补救完成后的投影记录 `demo/records-projected.json`、判定日改 2026-12-04，同一命令输出放行为是，日志见 `docs/checks/audit-projected.log`。

### 4.4 用接口桩演示必须项与建议项两条规则

`stubs/iam_stub.py` 提供两套数据集：`clean` 是全部达标，`dirty` 注入了 3 个超级管理员、1 个未登记测试账号、2 个冻结仍启用的账号、角色整体漂移、双因素认证全部关闭、跨账号共用自然人、测评通过率 60%、入门指引回执率 60%。两套数据集由同一个 `build_dataset(dirty: bool)` 构造，差别只在输入数据，判定器与门禁完全共用，不存在两套逻辑。

接口桩只覆盖账号与权限 8 项、培训 2 项，其余 35 项用手工结论。为了让整表审计有可比基线，`demo/records-stub.json` 把接口桩负责的 10 项结论清空、只留证据路径与补救三要素，其余 35 项为已通过；于是同一条命令在两套数据下只差这 10 项。

```
python tools/run_probe.py audit --records demo/records-stub.json --transport stub --stub-dataset clean --day 2026-12-02 --release-day 2026-12-04 --root demo --out docs/checks/audit-stub-clean
python tools/run_probe.py audit --records demo/records-stub.json --transport stub --stub-dataset dirty --day 2026-12-02 --release-day 2026-12-04 --root demo --out docs/checks/audit-stub-dirty
```

`clean` 实测：必须 33 项全通过，建议 12 项全通过，放行为是，退出码 0。`dirty` 实测：必须项不通过 5 项（ACC-01、ACC-02、ACC-03、ACC-04、TRAIN-02），建议项不通过 4 项超过阈值 3 项，两条阻断同时出现，放行为否，退出码 1。日志见 `docs/checks/audit-stub-clean.log` 与 `docs/checks/audit-stub-dirty.log`。

再单独隔离阈值规则：`demo/records-stub-threshold.json` 在 dirty 数据集上把 5 个必须项改为人工复核通过（复核记录写进 `note`），只留 ACC-06、ACC-07、ACC-08、TRAIN-04 四个建议项不通过。

```
python tools/run_probe.py audit --records demo/records-stub-threshold.json --transport stub --stub-dataset dirty --day 2026-12-02 --release-day 2026-12-04 --root demo --out docs/checks/audit-stub-threshold
```

实测：必须 33 项全通过，建议项不通过 4 项，唯一阻断是「建议项不通过 4 项，超过阈值 3 项」，放行为否。这条日志证明必须项与建议项的判定是两条独立规则，而不是任何一项不通过都整体不放行；阈值取到 3 项时放行为是的对照在 `tools/verify_checklist.py` 的门禁一致性用例里。日志见 `docs/checks/audit-stub-threshold.log`。

### 4.5 生成示例证据与填写示例

```
python tools/make_demo_evidence.py
python tools/render_demo.py
```

第一条按 `demo/records.json` 生成 22 个命令日志、8 张截图、7 份抽样清单、8 份文档；第二条把审计结果渲染成 `demo/example-filled.md`。截图里带「演示截图 · 编号 · 虚构数据」抬头，避免被误当真实取证。

### 4.6 生成 PDF

```
python tools/build_pdf.py --html build/entry-checklist.html --pdf pdf/entry-checklist.pdf
```

HTML 由 4.1 生成，仓库不收录打印中间产物。脚本按 `CHROME_BIN`、Edge、Chrome 的顺序找浏览器，用无头模式打印；找不到浏览器时直接报错退出，提示用 `CHROME_BIN` 指定路径。

## 五、怎么测

```
python -m pytest tests
python tools/verify_checklist.py --selftest
python tools/verify_pdf.py
python tools/scan_secrets.py
```

实测结果：pytest 70 个用例全部通过；`verify_checklist.py --selftest` 51 条检查全部通过；`verify_pdf.py` 9 条检查全部通过，PDF 7 页，抽出 7531 个字符。日志分别在 `docs/checks/pytest.log`、`docs/checks/verify-checklist.log`、`docs/checks/verify-pdf.log`。`python tools/scan_secrets.py` 实测扫描 87 个文本文件，四类模式命中 0 处，退出码 0，日志见 `docs/checks/ENV-09.log`；它自检时也不会命中自身源码，因为四类模式在源码里是由片段拼出来的。

`--selftest` 是关键：它把配置改坏再要求校验报错，避免出现「永远绿」的假校验。它覆盖项数降到 35、抹掉一个组、某项判定方式为空、判定方式写成确认正常、阈值改成 5 但文档仍写 3、文档删掉放行规则章节六种改坏方式，每种都要求检查报红。

### 5.1 校验脚本具体查什么

| 分组 | 检查内容 |
| --- | --- |
| 结构 | 总数不少于 40、编号无重复、编号格式、六组齐全且顺序固定、每组不少于 4 项、必须与建议两类都有 |
| 字段 | 必备字段齐全、证据栏含类型路径与登记字段、负责角色在角色清单内 |
| 可核验 | 无禁用空话且判定方式命中六类动作之一、阈值带数字 |
| 文档一致性 | 每个编号都出现在 Markdown 表格、表格行数等于配置项数、五列表头齐全、放行规则章节与阈值表逐字一致 |
| 门禁一致性 | 建议项不通过正好 3 项放行、4 项不放行、必须项不通过 1 项不放行、缺补救计划不放行、补救日期超期不放行、通过但缺证据按不通过 |
| 密钥扫描 | 平台 key 前缀、GitHub 令牌前缀、私钥块起始行、授权头四类模式，仓库内命中 0 处才通过 |

## 六、与统一身份的对接点

本仓库不连接真实的统一身份服务（S2-IAM），用 `stubs/iam_stub.py` 的接口桩替代。对接时保持同一组函数签名，把桩换成真实客户端即可，判定器与门禁不需要改动。

| 桩函数 | 契约 | 真实实现要做的事 |
| --- | --- | --- |
| `resolve_scope(token, dataset)` | 返回令牌对应的企业、站点与角色集合 | 调身份服务的令牌解析接口，返回同一形状 |
| `issue_token(position, org_id, dataset)` | 按岗位签发测试令牌 | 用测试租户签短期令牌，不得使用生产令牌 |
| `authorize(token, action, target_org_id, dataset)` | 返回允许或拒绝及理由 | 调授权判定接口，越权必须返回明确拒绝 |
| `list_accounts(org_id, dataset)` | 返回账号列表，含岗位、角色、状态、测试标记、双因素开关 | 从账号表只读查询，字段名映射在适配层完成 |
| `verify_session(credential, used, dataset)` | 校验一次性凭据是否可用 | 调身份服务的会话校验接口 |
| `sample_stride(rows, size)` | 按等距抽样的下标序列 | 保留，抽样口径必须与判定方式说明一致 |

约束：接口桩与判定引擎都不向境外服务发送数据；真实对接时凭据只从环境变量读取，不写进仓库，也不写进日志。

## 七、数据与安全约定

- 仓库内所有数据为虚构数据，企业名、人名、账号均为占位构造，不指向任何真实主体。
- 不含任何密钥、口令、内网地址、本机绝对路径；配置只从环境变量读取。
- 示例中的业务表结构遵循统一约定：主键 `id`、`org_id`、`site_id`、`created_at`、`created_by`、`updated_at`、`deleted_at`；金额一律以分存整数。
- 判定引擎只做只读观测，不写目标系统。
- 重放通道只用于演示与回归：观测文件必须写明采集时间，采集时间与判定日相差超过 7 天直接拒绝载入；用重放跑的审计会在日志里印出「仅作演示，不能作为放行依据」，并在 `audit.json` 的 `meta.demo_only` 标记为真。真实判定必须走 HTTP 实探或只读数据适配器。三条约束各有测试（`tests/test_transports.py`）。
- HTTP 观测通道是显式选项，默认不启用，必须指定 `--base-url` 才会实例化；构造时强制要求 https 地址、拒绝地址里带凭据，只发匿名 GET，不带 cookie、不带授权头、不带请求体，也只保留状态码、跳转地址与证书到期日，不保留响应体。需要业务数据的项由只读数据适配器提供，不走该通道。
- 该通道同时拦截服务端请求伪造：目标不能是回环地址、私网段、链路本地段、保留段，也不能是无域名后缀的单标签主机或内部域名，构造时按字面判断，实际发请求前再解析一次并复核全部解析结果（只在解析阶段生效，无法抵御解析后重绑定的攻击者，因此生产环境仍应在出网侧做白名单）。九条地址约束都有测试。
- 打印 PDF 前先静态校验 HTML：出现内联脚本、内联事件属性、iframe 或 object 嵌入、javascript 伪协议、外部 http 地址任一项即拒绝打印，校验不通过就不会启动浏览器；浏览器以无头模式、独立临时配置目录、禁用扩展与后台联网启动，HTML 自带全部样式，不引用任何外部资源。五条拦截各有测试。

## 八、已知限制

- 10 个纯人工取证项没有自动判定器，只能靠现场取证与人工登记，脚本只校验证据文件是否存在、是否为空、字段是否齐全。
- HTTP 实探通道需要可访问的目标环境与一张受信任的证书，示例默认不使用该通道；跨企业越权、证书天数、端口可达这几类项在真实环境运行时才产生真实取值。
- 抽样结论代表总体，样本量固定写死；总体规模变化很大时应先改判定方式说明再改配置，两者要一起改。
- PDF 由本机浏览器打印，不同浏览器版本的字号与分页可能略有差异，因此 PDF 的字节数与页数只作为本次实跑记录，不作承诺；可核对的是内容，由 `verify_pdf.py` 逐项断言标题、放行规则章节、不通过阈值、45 个编号与签署区都在 PDF 文本内。