# 试运行准入检查表 · 填写示例

本文件由脚本从 demo/records.json 与一次真实审计结果生成，全部数据为虚构，不对应任何真实组织或个人。

| 项目 | 数值 |
| --- | --- |
| 判定日 | 2026-12-02 |
| 计划放行日 | 2026-12-04 |
| 检查项 | 45 项 |
| 必须项 | 33 项，通过 32，不通过 1 |
| 建议项 | 12 项，通过 11，不通过 1，阈值 3 |
| 本次结论 | 不放行 |

阻断原因：

- 必须项不通过：SUP-05

## 环境（ENV）

| 编号 | 检查内容 | 判定方式 | 级别 | 结论 | 实测值 | 证据 |
| --- | --- | --- | --- | --- | --- | --- |
| ENV-01 | 试运行与生产使用独立的数据库、缓存与对象存储实例 | 执行命令：python tools/run_probe.py --item ENV-01，对比两套环境自述接口返回的实例标识。 | 必须 | 通过 | database_instance 试运行=pg-trial-7c1a 生产=pg-prod-4d92；cache_instance 试运行=rc-trial-31f 生产=rc-prod-88b0；object_bucket 试运行=bkt-sy-trial-01 生产=bkt-prd-prod-07 | `docs/checks/ENV-01.log` |
| ENV-02 | 试运行使用独立域名，管理后台不对公网开放 | 执行命令：python tools/run_probe.py --item ENV-02 探测管理入口的公网响应；截图：浏览器访问管理入口的返回页。 | 必须 | 通过 | /admin/console 返回 403（期望 403/404） | `docs/evidence/ENV-02.png` |
| ENV-03 | 全站只走 HTTPS，明文请求整体重定向 | 执行命令：python tools/run_probe.py --item ENV-03，跟随重定向并逐跳记录协议与状态码。 | 必须 | 通过 | 共 1 跳，明文跳数 0，末跳 200，跳数上限 3 | `docs/checks/ENV-03.log` |
| ENV-04 | 域名证书剩余有效期不少于 60 天 | 执行命令：python tools/run_probe.py --item ENV-04 读取证书到期时间；截图：证书详情页含到期日期。 | 必须 | 通过 | trial.member-platform.test 到期 2027-03-18，判定日 2026-12-02，剩余 106 天（下限 60 天） | `docs/evidence/ENV-04.png` |
| ENV-05 | 环境变量齐全，无空白值、示例值或默认口令残留 | 执行命令：python tools/run_probe.py --item ENV-05，按键清单比对目标环境并输出缺失键、空值键、默认值键三张清单。 | 必须 | 通过 | missing 0 个，empty 0 个，default_like 0 个；基准键 24 个 | `docs/checks/ENV-05.log` |
| ENV-06 | 对象存储桶为私有读写，匿名直链不可下载 | 执行命令：python tools/run_probe.py --item ENV-06 匿名请求对象直链；截图：桶策略页面显示私有。 | 必须 | 通过 | /object/public-link 返回 403（期望 403） | `docs/evidence/ENV-06.png` |
| ENV-07 | 数据库与缓存端口不对公网开放 | 执行命令：python tools/run_probe.py --item ENV-07 对两个端口做连接探测；截图：安全组入站规则列表。 | 必须 | 通过 | 5432 端口 不可连接；6379 端口 不可连接 | `docs/evidence/ENV-07.png` |
| ENV-08 | 试运行地址在常用网络与主流机型上可访问 | 抽检 5 条：按网络环境逐条记录首屏可交互耗时与是否登录成功。 | 建议 | 通过 | 5 个网络环境全部登录成功，首屏可交互耗时最长 2.1 秒（上限 3 秒） | `docs/evidence/ENV-08.csv` |
| ENV-09 | 代码库与提交历史不含硬编码密钥与凭据 | 执行命令：python tools/scan_secrets.py，扫描仓库全部文本文件并输出命中条数。 | 必须 | 通过 | 扫描 87 个文本文件，四类模式命中 0 处（阈值 0 处） | `docs/checks/ENV-09.log` |

## 账号与权限（ACC）

| 编号 | 检查内容 | 判定方式 | 级别 | 结论 | 实测值 | 证据 |
| --- | --- | --- | --- | --- | --- | --- |
| ACC-01 | 员工账号按岗位角色开通，角色与岗位一一对应 | 抽检 10 条：从账号表随机取 10 个启用账号，比对岗位与角色编码。 | 必须 | 通过 | 抽样 10 条，缺陷 0 条（上限 0） | `docs/evidence/ACC-01.csv` |
| ACC-02 | 种子会员账号完成认证并绑定到所属会员企业 | 抽检 10 条：从会员账号表随机取 10 条，核对认证状态与所属企业。 | 必须 | 通过 | 抽样 10 条，缺陷 0 条（上限 0） | `docs/evidence/ACC-02.csv` |
| ACC-03 | 超级管理员账号不超过 2 个 | 查询 accounts 表统计启用状态且未软删除的超级管理员数量，结果写入日志。 | 必须 | 通过 | super_admin_count 实测 2，判定 <= 2 | `docs/checks/ACC-03.log` |
| ACC-04 | 开发期与压测测试账号已打标并登记 | 查询：统计带测试标记但登记表无记录的账号数，以及登记表标记停用却仍启用的账号数。 | 必须 | 通过 | unregistered_test_accounts 0，disabled_but_active 0（每项上限 0） | `docs/checks/ACC-04.log` |
| ACC-05 | 跨企业越权访问被拒绝 | 执行命令：python tools/run_probe.py --item ACC-05，用两套令牌做交叉请求并比对响应体。 | 必须 | 通过 | cross_tenant_denied 断言 3 条，失败 0 条 | `docs/checks/ACC-05.log` |
| ACC-06 | 账号启用状态与冻结名单一致 | 查询：按账号号关联冻结名单，统计状态不一致条数。 | 建议 | 通过 | status_mismatch 实测 0，判定 == 0 | `docs/checks/ACC-06.log` |
| ACC-07 | 管理员与员工账号已启用双因素认证 | 抽检 5 条：随机取 5 个非会员账号，核对双因素开关与验证时间。 | 建议 | 通过 | 抽样 5 条，缺陷 0 条（上限 0） | `docs/evidence/ACC-07.csv` |
| ACC-08 | 员工账号与个人身份绑定，不存在共用账号 | 抽检 8 条：随机取 8 个员工账号，核对自然人标识唯一性。 | 建议 | 通过 | 抽样 8 条，缺陷 0 条（上限 0） | `docs/evidence/ACC-08.csv` |

## 数据（DATA）

| 编号 | 检查内容 | 判定方式 | 级别 | 结论 | 实测值 | 证据 |
| --- | --- | --- | --- | --- | --- | --- |
| DATA-01 | 会员企业与联系人迁移数量与源表一致 | 查询：比对源表计数表与目标表计数，输出逐表差值；抽检 10 条记录字段比对结果。 | 必须 | 通过 | row_diff 0，field_diff 0（每项上限 0） | `docs/checks/DATA-01.log` |
| DATA-02 | 关键字段完整率达标 | 查询：分别统计三类关键字段的空值行数与空值率。 | 必须 | 通过 | org_name_null_rate 实测 0，判定 <= 0 | `docs/checks/DATA-02.log` |
| DATA-03 | 字典与标签初始化完成并与清单一致 | 查询：按字典编码与标签编码做全量比对，输出缺失、多余、重复三类计数。 | 必须 | 通过 | missing 0，extra 0，duplicate_code 0（每项上限 0） | `docs/checks/DATA-03.log` |
| DATA-04 | 开发期测试数据已清理 | 查询：统计来源标记为开发测试且未删除的业务行数，按表分组输出。 | 必须 | 通过 | dev_residual 0（每项上限 0） | `docs/checks/DATA-04.log` |
| DATA-05 | 表结构符合统一约定，金额以整数分存储 | 查询：读取表结构元数据，逐表核对必备列与金额列类型，输出不合规表清单。 | 必须 | 通过 | noncompliant_tables 0，float_columns 0（每项上限 0） | `docs/checks/DATA-05.log` |
| DATA-06 | 迁移脚本可重复执行且结果一致 | 执行命令：python tools/run_probe.py --item DATA-06，在临时副本上连续执行两次并比对结果。 | 建议 | 通过 | migration_idempotent 断言 4 条，失败 0 条 | `docs/checks/DATA-06.log` |
| DATA-07 | 备份策略生效并完成一次恢复演练 | 执行命令：python tools/run_probe.py --item DATA-07 校验备份清单与恢复结果；截图：备份任务运行记录。 | 建议 | 通过 | backup_restore 断言 3 条，失败 0 条 | `docs/evidence/DATA-07.png` |

## 功能（FUNC）

| 编号 | 检查内容 | 判定方式 | 级别 | 结论 | 实测值 | 证据 |
| --- | --- | --- | --- | --- | --- | --- |
| FUNC-01 | 登录与登出链路通过，含错误口令锁定 | 执行命令：python tools/run_probe.py --item FUNC-01，按用例顺序执行登录、登出与锁定三组断言。 | 必须 | 通过 | login 断言 4 条，失败 0 条 | `docs/checks/FUNC-01.log` |
| FUNC-02 | 会员档案可创建、编辑、查询并软删除 | 执行命令：python tools/run_probe.py --item FUNC-02，按创建、编辑、查询、软删除四步断言。 | 必须 | 通过 | member_profile 断言 5 条，失败 0 条 | `docs/checks/FUNC-02.log` |
| FUNC-03 | 活动发布与报名通过，含名额上限与取消 | 执行命令：python tools/run_probe.py --item FUNC-03，按限额、超额拒绝、取消释放三步断言。 | 必须 | 通过 | event_signup 断言 5 条，失败 0 条 | `docs/checks/FUNC-03.log` |
| FUNC-04 | 商机可创建并按阶段流转 | 执行命令：python tools/run_probe.py --item FUNC-04，按顺序推进、跳级拒绝、归属变更三步断言。 | 必须 | 通过 | opportunity_flow 断言 4 条，失败 0 条 | `docs/checks/FUNC-04.log` |
| FUNC-05 | 知识库检索命中预期条目 | 执行命令：python tools/run_probe.py --item FUNC-05，对 6 条查询逐条断言命中位置。 | 必须 | 通过 | knowledge_search 断言 2 条，失败 0 条 | `docs/checks/FUNC-05.log` |
| FUNC-06 | 小程序登录态可用，会话换发正常 | 执行命令：python tools/run_probe.py --item FUNC-06，按换发、重放拒绝、过期失效三步断言。 | 必须 | 通过 | miniapp_auth 断言 3 条，失败 0 条 | `docs/checks/FUNC-06.log` |
| FUNC-07 | 核心链路冒烟用例全部通过 | 执行命令：python tools/run_probe.py --item FUNC-07，一次性运行六条链路并输出汇总。 | 必须 | 通过 | smoke_all 断言 6 条，失败 0 条 | `docs/checks/FUNC-07.log` |
| FUNC-08 | 冒烟结果来自试运行环境而非本地桩 | 执行命令：python tools/run_probe.py --item FUNC-08，读取冒烟报告头部并核对环境标识。 | 建议 | 通过 | smoke_env_tag 断言 2 条，失败 0 条 | `docs/checks/FUNC-08.log` |

## 支持（SUP）

| 编号 | 检查内容 | 判定方式 | 级别 | 结论 | 实测值 | 证据 |
| --- | --- | --- | --- | --- | --- | --- |
| SUP-01 | 反馈渠道已开通并完成一次真实投递 | 执行命令：python tools/run_probe.py --item SUP-01 提交测试反馈并查询工单；截图：工单详情页。 | 必须 | 通过 | feedback_ticket 断言 2 条，失败 0 条 | `docs/evidence/SUP-01.png` |
| SUP-02 | 问题分级规则与响应时限已发布 | 截图页面地址并归档规则全文：docs/evidence/SUP-02.md 附规则正文与发布记录。 | 必须 | 通过 | 四级分级规则已发布，每级含定义、响应时限、恢复时限、升级条件 | `docs/evidence/SUP-02.md` |
| SUP-03 | 试运行期值班表已排定且可联系 | 抽检 3 条：按值班表随机取 3 个班次，实际拨测主值电话；文档：值班表原件。 | 必须 | 通过 | 值班表覆盖 2026-12-05 至 2026-12-11，抽检 3 个班次全部可联系 | `docs/evidence/SUP-03.md` |
| SUP-04 | 故障升级路径与替补联系人可用 | 抽检 3 条：抽取 3 个升级角色，核对替补联系人是否在岗可联系。 | 必须 | 通过 | 三级升级路径齐全，抽检 3 个角色均有在岗替补 | `docs/evidence/SUP-04.md` |
| SUP-05 | 监控告警已接入并完成一次触发演练 | 执行命令：python tools/run_probe.py --item SUP-05 触发一次演练告警并查送到记录；截图：告警到达记录。 | 必须 | 不通过 | alert_drill 断言 2 条，失败 1 条 | `docs/evidence/SUP-05.png` |
| SUP-06 | 服务台账号权限范围受限并配置完成 | 截图：客服账号登录后的可见菜单与字段；查询：统计超出范围的接口授权条数。 | 建议 | 通过 | over_scoped_grants 实测 0，判定 == 0 | `docs/evidence/SUP-06.png` |

## 培训（TRAIN）

| 编号 | 检查内容 | 判定方式 | 级别 | 结论 | 实测值 | 证据 |
| --- | --- | --- | --- | --- | --- | --- |
| TRAIN-01 | 员工操作培训完成并签到 | 抽检 10 条：从签到表随机取 10 条核对姓名与岗位；文档：签到表与培训记录。 | 必须 | 通过 | 应到 42 人实到 39 人，签到率 92.9%，3 名缺席人员已排补训日期 | `docs/evidence/TRAIN-01.md` |
| TRAIN-02 | 培训后测评通过率达标 | 抽检 10 条：按测评批次取 10 份答卷核对得分与通过标记。 | 必须 | 通过 | pass_rate 实测 93%（28/30），下限 80% | `docs/evidence/TRAIN-02.csv` |
| TRAIN-03 | FAQ 已发布并覆盖高频问题 | 文档：docs/evidence/TRAIN-03.md 列出条目与发布地址；抽检 10 条核对可检索。 | 必须 | 通过 | FAQ 已发布 12 条，覆盖首周 10 类高频问题 | `docs/evidence/TRAIN-03.md` |
| TRAIN-04 | 种子会员入门指引已发出并有回执 | 抽检 10 条：随机取 10 位种子会员，核对发送记录与回执时间。 | 建议 | 不通过 | receipt_rate 实测 70%（7/10），下限 80% | `docs/evidence/TRAIN-04.csv` |
| TRAIN-05 | 管理员专项培训已完成 | 文档：docs/evidence/TRAIN-05.md 附培训提纲与实操记录；抽检 3 名管理员核对四项操作。 | 建议 | 通过 | 3 名管理员完成四项操作培训，实操记录齐全 | `docs/evidence/TRAIN-05.md` |
| TRAIN-06 | 培训材料版本与系统当前版本一致 | 抽检 10 条：随机取 10 处截图与菜单路径，逐条比对当前版本界面。 | 建议 | 通过 | 抽检 10 处截图与菜单路径，不一致 0 处 | `docs/evidence/TRAIN-06.md` |
| TRAIN-07 | 停机与回滚沟通话术已交底 | 文档：docs/evidence/TRAIN-07.md 附两套话术全文；抽检 3 名值班人复述要点。 | 建议 | 通过 | 员工版与会员版两套话术已交底，3 名值班人复述一致 | `docs/evidence/TRAIN-07.md` |

## 不通过项与补救计划

| 编号 | 级别 | 实测值 | 补救计划 | 责任人 | 完成日期 |
| --- | --- | --- | --- | --- | --- |
| SUP-05 | 必须 | alert_drill 断言 2 条，失败 1 条 | 把告警路由从每小时聚合改为即时推送，并为核心接口补充两条阈值规则；改完后重跑一次演练，以新的送达耗时为准 | 运维负责人（示例姓名） | 2026-12-04 |
| TRAIN-04 | 建议 | receipt_rate 实测 70%（7/10），下限 80% | 对未回执的 3 位种子会员电话二次触达并补发短信模板，回执率重新统计后再判定 | 培训负责人（示例姓名） | 2026-12-03 |

补救完成后按原判定方式复检同一项，用新的实测值覆盖本次结论；本次结论作为历史留档保留。

