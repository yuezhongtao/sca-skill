---
name: sca-analyze
description: "对项目进行代码成分分析（SCA），包括开源依赖检测、间接依赖分析、代码行数统计、代码复杂度和质量度量。适用于用户需要了解项目依赖情况、代码规模、代码质量时调用。"
license: MIT
compatibility: "需要 Python >= 3.12 和 sca-skill 包已安装（pip install -e .）"
metadata:
  author: SCA Skill Team
  version: "0.1.0"
  tags: ["sca", "dependency", "code-analysis", "metrics", "security"]
---

对项目进行通用代码成分分析（SCA），支持开源依赖检测、代码度量统计等能力。

## 能力概览

本技能提供以下核心分析能力：

### 1. 依赖检测（Dependency Detection）
- **Python 依赖检测**：解析 `requirements.txt`、`setup.py`、`setup.cfg`、`pyproject.toml`、`Pipfile`
- **JavaScript/Node.js 依赖检测**：解析 `package.json`、`package-lock.json`、`yarn.lock`
- **Java 依赖检测**：解析 `pom.xml`、`build.gradle`
- **依赖关系树构建**：分析直接依赖和间接（传递）依赖关系
- **依赖元数据丰富**：获取依赖的版本、许可证等元数据

### 2. 代码度量（Code Metrics）
- **基础代码统计**：文件数、目录数、代码行数、空白行数、注释行数、按语言分类统计
- **Python 代码分析**：函数数、类数、导入数、装饰器统计
- **JavaScript 代码分析**：函数数、类数、导入/导出统计
- **Java 代码分析**：方法数、类数、包统计
- **圈复杂度分析**：对函数/方法进行圈复杂度评估
- **代码质量指标**：可维护性指数、文档覆盖率

## 使用方式

### 方式一：命令行（CLI）

确保项目已安装（在 sca-skill 项目根目录执行 `pip install -e .`），然后通过以下命令使用：

```bash
# 分析整个项目（所有插件）
sca-analyze analyze /path/to/project

# 仅执行依赖检测
sca-analyze analyze /path/to/project --type dependency_detection

# 仅执行代码度量
sca-analyze analyze /path/to/project --type code_metrics

# 指定特定插件
sca-analyze analyze /path/to/project --plugin python_dependency_detector
sca-analyze analyze /path/to/project --plugin basic_code_stats

# JSON 格式输出
sca-analyze analyze /path/to/project --format json

# YAML 格式输出
sca-analyze analyze /path/to/project --format yaml

# 详细模式
sca-analyze analyze /path/to/project --verbose

# 查看可用插件列表
sca-analyze plugins
sca-analyze plugins --format json
```

### 方式二：REST API

启动 API 服务器：

```bash
uvicorn sca_skill.api.server:create_app --factory --host 0.0.0.0 --port 8000
```

调用分析接口：

```bash
# 健康检查
curl http://localhost:8000/health

# 查看可用插件
curl http://localhost:8000/api/v1/plugins

# 提交分析请求
curl -X POST http://localhost:8000/api/v1/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "project_path": "/path/to/project",
    "analysis_types": ["dependency_detection", "code_metrics"]
  }'

# 获取分析结果（使用返回的 request_id）
curl http://localhost:8000/api/v1/analyze/{request_id}
```

### 方式三：Python API（编程调用）

```python
from sca_skill.core.analyzer import SCAnalyzer
from sca_skill.core.plugin_base import AnalysisType
from sca_skill.plugins.dependency_detection import get_all_dependency_plugins
from sca_skill.plugins.code_metrics import get_all_code_metrics_plugins

# 创建分析器并注册插件
analyzer = SCAnalyzer()
for plugin in get_all_dependency_plugins():
    analyzer.register_plugin(plugin)
for plugin in get_all_code_metrics_plugins():
    analyzer.register_plugin(plugin)

# 执行全部分析
results = analyzer.analyze_project("/path/to/project")

# 仅执行依赖检测
results = analyzer.analyze_project(
    "/path/to/project",
    analysis_types=[AnalysisType.DEPENDENCY_DETECTION]
)

# 遍历结果
for plugin_name, result in results.items():
    print(f"{plugin_name}: {'成功' if result.success else '失败'}")
    print(f"  数据: {result.data}")
```

## 可用插件列表

| 插件名称 | 类型 | 描述 |
|---------|------|------|
| `python_dependency_detector` | dependency_detection | 检测 Python 项目的直接和间接依赖 |
| `javascript_dependency_detector` | dependency_detection | 检测 JavaScript/Node.js 项目依赖 |
| `java_dependency_detector` | dependency_detection | 检测 Java 项目依赖（Maven/Gradle） |
| `basic_code_stats` | code_metrics | 基础代码统计（行数、文件数、目录结构） |
| `python_code_analyzer` | code_metrics | Python 代码结构分析 |
| `javascript_code_analyzer` | code_metrics | JavaScript 代码结构分析 |
| `java_code_analyzer` | code_metrics | Java 代码结构分析 |
| `complexity_analyzer` | code_metrics | 圈复杂度分析 |
| `quality_metrics` | code_metrics | 代码质量指标（可维护性、文档覆盖率） |

## 输出格式

### 依赖检测结果示例

```json
{
  "direct_dependencies": [
    {"name": "fastapi", "version": ">=0.104.0", "type": "runtime"},
    {"name": "click", "version": ">=8.1.0", "type": "runtime"}
  ],
  "dev_dependencies": [
    {"name": "pytest", "version": ">=7.4.0", "type": "dev"}
  ],
  "dependency_tree": {
    "fastapi": {
      "version": "0.104.0",
      "dependencies": ["starlette", "pydantic"]
    }
  },
  "summary": {
    "total_direct": 6,
    "total_dev": 8,
    "total_transitive": 15
  }
}
```

### 代码统计结果示例

```json
{
  "line_statistics": {
    "total_lines": 5420,
    "code_lines": 3850,
    "blank_lines": 780,
    "comment_lines": 790
  },
  "file_statistics": {
    "total_files": 42,
    "total_directories": 8,
    "languages_detected": 3,
    "by_language": {
      "python": {"files": 30, "lines": 4200},
      "javascript": {"files": 8, "lines": 980},
      "java": {"files": 4, "lines": 240}
    }
  },
  "summary": {
    "primary_language": "python",
    "code_to_comment_ratio": 4.87
  }
}
```

## 适配器支持

分析结果可以通过适配器转换为不同工具偏好的格式：

- **ClaudeCodeAdapter**：输出结构化 Markdown 报告 + JSON 数据
- **CodeBuddyAdapter**：输出扁平 JSON 结构 + 纯文本报告

```python
from sca_skill.adapters.claude_code_adapter import ClaudeCodeAdapter
from sca_skill.adapters.codebuddy_adapter import CodeBuddyAdapter

# Claude Code 格式
claude_adapter = ClaudeCodeAdapter()
claude_output = claude_adapter.format_results(results)

# CodeBuddy 格式
codebuddy_adapter = CodeBuddyAdapter()
codebuddy_output = codebuddy_adapter.format_results(results)
```

## 安装与前置条件

```bash
# 在 sca-skill 项目根目录
pip install -e .

# 验证安装
sca-analyze --version
sca-analyze plugins
```

## 注意事项

- 分析路径必须是有效的本地目录
- 间接依赖分析需要项目已安装 lock 文件（如 `package-lock.json`、`Pipfile.lock`）
- 大型项目分析可能耗时较长，建议使用 `--type` 或 `--plugin` 参数缩小分析范围
- API 服务器支持 API Key 认证（通过环境变量 `SCA_API_KEY` 配置）和速率限制
