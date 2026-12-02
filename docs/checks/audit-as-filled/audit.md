# 放行门禁逐条结论

| 门禁 | 规则 | 计数 | 结论 |
| --- | --- | --- | --- |
| 必须项 | 必须项不通过 0 项才通过本门禁 | 1 / 33 项不通过 | 不通过 |
| 建议项 | 建议项不通过不超过 3 项才通过本门禁 | 1 / 12 项不通过 | 通过 |
| 未判定项 | 未判定 0 项才通过本门禁 | 0 项 | 通过 |

总体放行：否

| 项 | 组 | 级别 | 结论 | 实测值 | 证据 |
| --- | --- | --- | --- | --- | --- |
| ENV-01 | ENV | 必须 | 通过 | database_instance 试运行=pg-trial-7c1a 生产=pg-prod-4d92；cache_instance 试运行=rc-trial-31f 生产=rc-prod-88b0；object_bucket 试运行=bkt-sy-trial-01 生产=bkt-prd-prod- | 有 |
| ENV-02 | ENV | 必须 | 通过 | /admin/console 返回 403（期望 403/404） | 有 |
| ENV-03 | ENV | 必须 | 通过 | 共 1 跳，明文跳数 0，末跳 200，跳数上限 3 | 有 |
| ENV-04 | ENV | 必须 | 通过 | trial.member-platform.test 到期 2027-03-18，判定日 2026-12-02，剩余 106 天（下限 60 天） | 有 |
| ENV-05 | ENV | 必须 | 通过 | missing 0 个，empty 0 个，default_like 0 个；基准键 24 个 | 有 |
| ENV-06 | ENV | 必须 | 通过 | /object/public-link 返回 403（期望 403） | 有 |
| ENV-07 | ENV | 必须 | 通过 | 5432 端口 不可连接；6379 端口 不可连接 | 有 |
| ENV-08 | ENV | 建议 | 通过 | 5 个网络环境全部登录成功，首屏可交互耗时最长 2.1 秒（上限 3 秒） | 有 |
| ENV-09 | ENV | 必须 | 通过 | 扫描 87 个文本文件，四类模式命中 0 处（阈值 0 处） | 有 |
| ACC-01 | ACC | 必须 | 通过 | 抽样 10 条，缺陷 0 条（上限 0） | 有 |
| ACC-02 | ACC | 必须 | 通过 | 抽样 10 条，缺陷 0 条（上限 0） | 有 |
| ACC-03 | ACC | 必须 | 通过 | super_admin_count 实测 2，判定 <= 2 | 有 |
| ACC-04 | ACC | 必须 | 通过 | unregistered_test_accounts 0，disabled_but_active 0（每项上限 0） | 有 |
| ACC-05 | ACC | 必须 | 通过 | cross_tenant_denied 断言 3 条，失败 0 条 | 有 |
| ACC-06 | ACC | 建议 | 通过 | status_mismatch 实测 0，判定 == 0 | 有 |
| ACC-07 | ACC | 建议 | 通过 | 抽样 5 条，缺陷 0 条（上限 0） | 有 |
| ACC-08 | ACC | 建议 | 通过 | 抽样 8 条，缺陷 0 条（上限 0） | 有 |
| DATA-01 | DATA | 必须 | 通过 | row_diff 0，field_diff 0（每项上限 0） | 有 |
| DATA-02 | DATA | 必须 | 通过 | org_name_null_rate 实测 0，判定 <= 0 | 有 |
| DATA-03 | DATA | 必须 | 通过 | missing 0，extra 0，duplicate_code 0（每项上限 0） | 有 |
| DATA-04 | DATA | 必须 | 通过 | dev_residual 0（每项上限 0） | 有 |
| DATA-05 | DATA | 必须 | 通过 | noncompliant_tables 0，float_columns 0（每项上限 0） | 有 |
| DATA-06 | DATA | 建议 | 通过 | migration_idempotent 断言 4 条，失败 0 条 | 有 |
| DATA-07 | DATA | 建议 | 通过 | backup_restore 断言 3 条，失败 0 条 | 有 |
| FUNC-01 | FUNC | 必须 | 通过 | login 断言 4 条，失败 0 条 | 有 |
| FUNC-02 | FUNC | 必须 | 通过 | member_profile 断言 5 条，失败 0 条 | 有 |
| FUNC-03 | FUNC | 必须 | 通过 | event_signup 断言 5 条，失败 0 条 | 有 |
| FUNC-04 | FUNC | 必须 | 通过 | opportunity_flow 断言 4 条，失败 0 条 | 有 |
| FUNC-05 | FUNC | 必须 | 通过 | knowledge_search 断言 2 条，失败 0 条 | 有 |
| FUNC-06 | FUNC | 必须 | 通过 | miniapp_auth 断言 3 条，失败 0 条 | 有 |
| FUNC-07 | FUNC | 必须 | 通过 | smoke_all 断言 6 条，失败 0 条 | 有 |
| FUNC-08 | FUNC | 建议 | 通过 | smoke_env_tag 断言 2 条，失败 0 条 | 有 |
| SUP-01 | SUP | 必须 | 通过 | feedback_ticket 断言 2 条，失败 0 条 | 有 |
| SUP-02 | SUP | 必须 | 通过 | 四级分级规则已发布，每级含定义、响应时限、恢复时限、升级条件 | 有 |
| SUP-03 | SUP | 必须 | 通过 | 值班表覆盖 2026-12-05 至 2026-12-11，抽检 3 个班次全部可联系 | 有 |
| SUP-04 | SUP | 必须 | 通过 | 三级升级路径齐全，抽检 3 个角色均有在岗替补 | 有 |
| SUP-05 | SUP | 必须 | 不通过 | alert_drill 断言 2 条，失败 1 条 | 有 |
| SUP-06 | SUP | 建议 | 通过 | over_scoped_grants 实测 0，判定 == 0 | 有 |
| TRAIN-01 | TRAIN | 必须 | 通过 | 应到 42 人实到 39 人，签到率 92.9%，3 名缺席人员已排补训日期 | 有 |
| TRAIN-02 | TRAIN | 必须 | 通过 | pass_rate 实测 93%（28/30），下限 80% | 有 |
| TRAIN-03 | TRAIN | 必须 | 通过 | FAQ 已发布 12 条，覆盖首周 10 类高频问题 | 有 |
| TRAIN-04 | TRAIN | 建议 | 不通过 | receipt_rate 实测 70%（7/10），下限 80% | 有 |
| TRAIN-05 | TRAIN | 建议 | 通过 | 3 名管理员完成四项操作培训，实操记录齐全 | 有 |
| TRAIN-06 | TRAIN | 建议 | 通过 | 抽检 10 处截图与菜单路径，不一致 0 处 | 有 |
| TRAIN-07 | TRAIN | 建议 | 通过 | 员工版与会员版两套话术已交底，3 名值班人复述一致 | 有 |
