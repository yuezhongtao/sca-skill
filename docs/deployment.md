# 部署指南

## 环境要求

- Python >= 3.12
- pip >= 23.0

---

## 安装方式

### 开发模式安装

```bash
# 克隆项目
git clone <repo-url>
cd sca-skill

# 创建虚拟环境
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# 安装项目和开发依赖
pip install -e ".[dev]"
```

### 生产环境安装

```bash
pip install .
```

---

## 运行方式

### 1. CLI 工具

安装后可直接使用 `sca-analyze` 命令：

```bash
# 分析项目
sca-analyze analyze /path/to/project

# JSON格式输出
sca-analyze analyze /path/to/project --format json

# 使用配置文件
sca-analyze analyze /path/to/project --config config.yaml

# 查看可用插件
sca-analyze plugins
```

### 2. API 服务器

```bash
# 基本启动
uvicorn sca_skill.api.server:create_app --factory --host 0.0.0.0 --port 8000

# 带日志启动
uvicorn sca_skill.api.server:create_app --factory --host 0.0.0.0 --port 8000 --log-level info

# 生产环境（多worker）
uvicorn sca_skill.api.server:create_app --factory --host 0.0.0.0 --port 8000 --workers 4
```

### 3. Docker 部署（可选）

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY . .
RUN pip install --no-cache-dir .

EXPOSE 8000

CMD ["uvicorn", "sca_skill.api.server:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
```

```bash
docker build -t sca-skill .
docker run -p 8000:8000 sca-skill
```

---

## 环境变量配置

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `SCA_API_KEY` | (空) | API Key，设置后启用认证 |
| `SCA_DEBUG` | `false` | 调试模式，启用后返回堆栈信息 |

---

## 运行测试

```bash
# 运行所有单元测试
pytest tests/unit/ -v

# 运行集成测试
pytest tests/integration/ -v -m integration

# 运行性能测试
pytest tests/integration/test_performance.py -v -m e2e -s

# 生成覆盖率报告
pytest tests/ --cov=sca_skill --cov-report=html
```

---

## 项目结构

```
sca-skill/
├── sca_skill/                  # 主包
│   ├── __init__.py
│   ├── core/                   # 核心框架
│   │   ├── analyzer.py         # 分析引擎
│   │   └── plugin_base.py      # 插件基类
│   ├── plugins/                # 分析插件
│   │   ├── dependency_detection/  # 依赖检测
│   │   │   ├── python_detector.py
│   │   │   ├── javascript_detector.py
│   │   │   ├── java_detector.py
│   │   │   ├── dependency_tree.py
│   │   │   └── metadata_enricher.py
│   │   └── code_metrics/       # 代码度量
│   │       ├── basic_stats.py
│   │       ├── python_analyzer.py
│   │       ├── javascript_analyzer.py
│   │       ├── java_analyzer.py
│   │       ├── complexity_analyzer.py
│   │       └── quality_metrics.py
│   ├── api/                    # REST API
│   │   ├── server.py
│   │   ├── models.py
│   │   ├── middleware.py
│   │   └── formatters.py
│   ├── adapters/               # 工具适配器
│   │   ├── base_adapter.py
│   │   ├── claude_code_adapter.py
│   │   └── codebuddy_adapter.py
│   └── cli/                    # 命令行接口
│       └── main.py
├── tests/                      # 测试
│   ├── unit/
│   └── integration/
├── docs/                       # 文档
│   ├── api_guide.md
│   └── plugin_development.md
└── pyproject.toml              # 项目配置
```
