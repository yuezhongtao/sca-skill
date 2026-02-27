# SCA Skill API 文档

## 概述

SCA Skill 提供通用代码成分分析能力，支持以下功能：

- **依赖检测**：自动识别 Python、JavaScript、Java 项目的直接依赖和间接依赖
- **代码度量**：统计代码行数、函数/类数量、圈复杂度、可维护性指数等
- **工具集成**：通过 REST API 和 CLI 与 Claude Code、CodeBuddy 等编程工具集成

---

## 快速开始

### 安装

```bash
pip install -e .
```

### CLI 使用

```bash
# 分析当前项目（人类可读格式）
sca-analyze analyze .

# JSON格式输出
sca-analyze analyze . --format json

# 只执行依赖检测
sca-analyze analyze . --type dependency_detection

# 指定特定插件
sca-analyze analyze . --plugin python_dependency_detector

# 列出所有可用插件
sca-analyze plugins
```

### API 服务器

```bash
# 启动服务器
uvicorn sca_skill.api.server:create_app --factory --host 0.0.0.0 --port 8000

# 访问 API 文档
# http://localhost:8000/docs
```

---

## REST API

### 基础端点

| 方法 | 路径 | 描述 |
|------|------|------|
| GET | `/` | 服务器信息 |
| GET | `/health` | 健康检查 |
| POST | `/api/v1/analyze` | 提交分析请求 |
| GET | `/api/v1/analyze/{id}` | 获取分析结果 |
| GET | `/api/v1/plugins` | 列出可用插件 |

### 分析请求

```bash
curl -X POST http://localhost:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "project_path": "/path/to/project",
    "analysis_types": ["dependency_detection"],
    "plugin_names": null,
    "config": {}
  }'
```

**请求参数**

| 字段 | 类型 | 必填 | 描述 |
|------|------|------|------|
| `project_path` | string | ✅ | 项目路径 |
| `analysis_types` | array | ❌ | 分析类型列表（不填则执行全部） |
| `plugin_names` | array | ❌ | 指定插件名称 |
| `config` | object | ❌ | 插件配置参数 |

**分析类型**

- `dependency_detection` - 依赖检测
- `code_metrics` - 代码度量

### 响应示例

```json
{
  "request_id": "abc12345",
  "status": "completed",
  "results": {
    "python_dependency_detector": {
      "analysis_type": "dependency_detection",
      "success": true,
      "data": {
        "direct_dependencies": [
          {"name": "flask", "version": ">=2.0.0", "type": "standard"},
          {"name": "requests", "version": "==2.28.0", "type": "standard"}
        ],
        "summary": {"total_dependencies": 2}
      }
    }
  }
}
```

### 认证

通过环境变量 `SCA_API_KEY` 启用 API Key 认证：

```bash
export SCA_API_KEY=your-secret-key
```

客户端通过 Header 传递：

```bash
curl -H "X-API-Key: your-secret-key" http://localhost:8000/api/v1/plugins
```

### 速率限制

默认限制：每个IP每分钟60次请求。响应头中包含：

- `X-RateLimit-Limit`: 总限额
- `X-RateLimit-Remaining`: 剩余次数
- `X-RateLimit-Reset`: 重置时间戳

---

## Python SDK 使用

### 直接使用分析器

```python
from sca_skill.core.analyzer import SCAnalyzer
from sca_skill.core.plugin_base import AnalysisType
from sca_skill.plugins.dependency_detection import get_all_dependency_plugins
from sca_skill.plugins.code_metrics import get_all_code_metrics_plugins

# 创建分析器
analyzer = SCAnalyzer()

# 注册插件
for plugin in get_all_dependency_plugins():
    analyzer.register_plugin(plugin)
for plugin in get_all_code_metrics_plugins():
    analyzer.register_plugin(plugin)

# 执行分析
results = analyzer.analyze_project("/path/to/project")

# 遍历结果
for plugin_name, result in results.items():
    if result.success:
        print(f"✅ {plugin_name}: {result.data.get('summary', {})}")
    else:
        print(f"❌ {plugin_name}: {result.errors}")
```

### 使用适配器格式化结果

```python
from sca_skill.adapters.claude_code_adapter import ClaudeCodeAdapter
from sca_skill.adapters.codebuddy_adapter import CodeBuddyAdapter

# Claude Code格式
adapter = ClaudeCodeAdapter()
formatted = adapter.format_results(results)
print(formatted["markdown"])  # Markdown报告

# CodeBuddy格式
adapter = CodeBuddyAdapter()
formatted = adapter.format_results(results)
print(formatted["text_report"])  # 纯文本报告
```

### 使用依赖树

```python
from sca_skill.plugins.dependency_detection import DependencyTree

tree = DependencyTree()
tree.build_from_flat_list(
    direct_deps=[
        {"name": "flask", "version": "2.0.0"},
        {"name": "requests", "version": "2.28.0"},
    ],
    transitive_deps=[
        {"name": "werkzeug", "version": "2.0.0", "parent": "flask"},
        {"name": "urllib3", "version": "1.26.0", "parent": "requests"},
    ]
)

print(tree.get_statistics())
print(tree.get_dependency_chain("werkzeug"))  # ['flask', 'werkzeug']
```

---

## 可用插件列表

### 依赖检测

| 插件名 | 支持文件 | 描述 |
|--------|----------|------|
| `python_dependency_detector` | requirements.txt, pyproject.toml, setup.py | Python依赖检测 |
| `javascript_dependency_detector` | package.json | JavaScript依赖检测 |
| `java_dependency_detector` | pom.xml, build.gradle | Java依赖检测 |

### 代码度量

| 插件名 | 描述 |
|--------|------|
| `basic_code_stats` | 文件数、行数、目录结构、语言分布 |
| `python_code_analyzer` | Python函数、类、导入统计 |
| `javascript_code_analyzer` | JS/TS函数、类、导入导出统计 |
| `java_code_analyzer` | Java方法、类、包、接口统计 |
| `complexity_analyzer` | 圈复杂度和代码重复检测 |
| `quality_metrics` | 可维护性指数和文档覆盖率 |
