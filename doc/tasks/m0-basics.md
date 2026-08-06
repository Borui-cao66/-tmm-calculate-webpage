# M0 基础支撑层 — 任务清单

> 对应设计：detailed-design.md §5 M0 / §4 数据库
> 依赖：无内部模块依赖（仅第三方库）
> 前置：无

## 任务清单

- [x] T0.1 项目骨架搭建
  - 创建目录结构 `backend/app/{api,services,algorithms,data,static}`、`backend/tests`、`data`
  - 编写 `requirements.txt`（fastapi、uvicorn、sqlalchemy、numpy、matplotlib、seaborn、weasyprint、python-docx、cryptography、openai、pytest、httpx）
  - 编写 `run.py` 启动入口（uvicorn 启动，端口默认 8000，可配）
  - 验收：`python run.py` 能启动，浏览器访问 `http://localhost:8000` 返回 FastAPI 默认文档页
  - ✅ 完成：run.py + app/main.py 最小应用，`/api/health` 实测返回正常（2026-08-06）

- [x] T0.2 SQLite 连接与建表
  - `database.py`：SQLite 连接、会话管理（engine + SessionLocal + get_db 依赖）
  - 启动时自动建表（`Base.metadata.create_all`）
  - 验收：启动后 `data/app.db` 生成，包含全部 7 张表
  - ✅ 完成：`init_db()` 建表，实测 7 张表全部生成

- [x] T0.3 数据表模型
  - `models.py` 定义：materials、material_optical、crops、crop_spectrum、records、record_layers、app_config（字段与 detailed-design §4 一致）
  - 验收：字段类型/约束与设计文档一致，主外键关系正确
  - ✅ 完成：全部模型含来源字段 source、内置标记 builtin

- [x] T0.4 配置模块
  - `config.py`：默认计算参数常量（波长范围 300~25000nm、采样点 300、入射角 0°、长波段 8000~14000nm、黑体温度 300K、能量容差 0.005、匹配权重 0.5/0.5、DeepSeek 模型名 deepseek-chat 等）
  - `app_config` 表读写封装（get_config/set_config）
  - 验收：读写配置往返正确，默认值可被覆盖
  - ✅ 完成：5 个配置读写测试通过，JSON 序列化存储

- [x] T0.5 统一异常与日志
  - 自定义 `AppError(code, message_zh)`；全局异常处理器返回统一格式 `{"code","message","detail"}`
  - 日志配置：输出到控制台 + `data/app.log`；日志中 API 密钥脱敏
  - 验收：抛 AppError 时 API 返回统一错误体；日志无密钥明文
  - ✅ 完成：错误码表 + 全局处理器 + RotatingFileHandler；mask_secret 脱敏工具

- [x] T0.6 光谱插值
  - `algorithms/interpolation.py`：n/k 按波长插值（n 对数-对数、k 线性）；波长单调递增校验；越界报"数据不足"
  - 验收：插值点与手算插值一致（容差内）；越界抛明确异常
  - ✅ 完成：11 个插值/KK 变换测试通过

- [x] T0.7 密钥安全存储
  - `api_key` 使用 Fernet 对称加密落库；提供 encrypt/decrypt 封装
  - 密钥文件位置 `data/.secret.key`（不存在则自动生成）
  - 验收：加密存储（数据库内无明文），解密往返正确
  - ✅ 完成：security.py Fernet 封装，往返与密钥复用测试通过

- [x] T0.8 内置种子数据
  - `data/seed_materials.py`：≥5 种材料（PE/PET/EVA/PVC/PP/PC），含热性能、n/k 光谱（覆盖波段标注）、source 来源标注
  - `data/seed_crops.py`：≥5 种作物（番茄/黄瓜/生菜/水稻/草莓），含温湿度区间、光偏好、source 来源标注
  - 验收：种子数据字段完整、来源字段非空
  - ✅ 完成：5 种材料（PE/LDPE/EVA/PVC/PET）+ 5 种作物，均含 source

- [x] T0.9 种子数据幂等导入
  - 首次启动自动导入种子数据；已存在则跳过（按 id 判断）
  - 验收：重复启动不产生重复记录
  - ✅ 完成：seed_service 幂等导入，4 个测试通过

- [x] T0.10 Windows 平台 GTK 初始化（WeasyPrint 依赖）
  - 应用初始化最早期（`app/__init__.py` 或 `config.py`）：若 `os.name == "nt"` 且存在 GTK bin 目录（默认 `E:\gtk3-runtime\bin`，可用环境变量 `GTK_BIN` 覆盖，也可探测常见路径），调用 `os.add_dll_directory()` 注册
  - 目录不存在则静默跳过（报告功能将报字体/库错误，由 M7 处理）
  - 验收：`python -c "from app.config import *; import weasyprint"` 成功；无 GTK 环境时启动不崩溃
  - ✅ 完成：GTK 探测注册 + WeasyPrint 可导入测试通过

## 完成定义
- 全部任务勾选完成
- `pytest tests/test_algorithms/test_interpolation.py` 及基础层相关测试通过
- ✅ 门禁全绿：31 passed / coverage 87% / mypy 0 error / ruff 0 error（2026-08-06）
