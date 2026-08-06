# M6 DeepSeek AI 分析模块 — 任务清单

> 对应设计：detailed-design.md §5 M6 / F6
> 依赖：M0（配置/密钥）、M2、M5（结果数据）
> 前置：M0 完成

## 任务清单

- [x] T6.1 密钥管理 API
  - GET `/api/config/api_key`：返回是否已配置 + 掩码（`sk-***abcd`），不返回明文
  - PUT `/api/config/api_key`：加密存储（M0 T0.7 Fernet）
  - 验收：明文不落库、不回显；更新后掩码变化 ✅

- [x] T6.2 AI 调用封装
  - `ai_service.py`：OpenAI 兼容 `POST {api_base}/chat/completions`（openai SDK），模型默认 deepseek-chat（可配）
  - 超时 60s；错误分类：无密钥 / 401(AI_KEY_INVALID) / 429(AI_RATE_LIMIT) / 网络(AI_NETWORK)
  - 验收：mock 网络层验证 4 类错误映射为对应 AppError code ✅

- [x] T6.3 一键分析
  - POST `/api/ai/analyze`：body 含计算结果摘要（record_id 或 data）+ 匹配结果
  - 结果摘要压缩（关键指标表 + 光谱特征 + 匹配排名）→ system prompt + user 消息
  - 输出 Markdown 分析文本，末尾固定免责声明（中/英按语言）
  - 验收：无密钥时返回 AI_KEY_MISSING；正常 mock 返回含免责声明 ✅

- [x] T6.4 追问对话
  - POST `/api/ai/chat`：body 含 record_id（或计算结果）+ 历史消息数组 + 新问题
  - 系统上下文固定注入计算结果摘要；历史消息拼接
  - 验收：上下文注入正确；返回回答并追加免责声明 ✅

- [x] T6.5 分析记录关联
  - 一键分析/追问结果写入 `records.ai_analysis`（按 record_id；RecordOut 可读回）
  - 验收：AI 结果可在记录详情中读回 ✅

- [x] T6.6 单元与接口测试
  - mock 网络层测试：成功、无密钥、401、429、超时、不可解析响应、空内容
  - `tests/test_api/test_ai.py`（10 passed）+ `tests/test_services/test_ai_service.py`（12 passed）
  - 验收：测试全部通过；AI 失败不影响其他模块（错误隔离）✅

## 完成定义
- 全部任务勾选完成 ✅
- 密钥配置、一键分析、追问对话均可经 API 验证 ✅（全项目 265 passed ｜ mypy+ruff 0）
