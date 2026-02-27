# 插件开发指南

## 概述

SCA Skill 采用插件化架构，允许开发者扩展分析能力。本指南介绍如何开发自定义分析插件。

---

## 插件架构

所有插件继承自 `AnalysisPlugin` 基类，需要实现以下接口：

```python
from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisType, AnalysisResult

class MyPlugin(AnalysisPlugin):
    def __init__(self):
        super().__init__(
            name="my_plugin",                          # 唯一名称
            analysis_type=AnalysisType.CODE_METRICS,   # 分析类型
            description="我的自定义插件"                  # 描述
        )

    def analyze(self, project_path: str, config=None) -> AnalysisResult:
        """必须实现：执行分析逻辑"""
        ...

    def get_config_schema(self) -> dict:
        """可选：定义配置参数模式"""
        return {}

    def validate_config(self, config: dict) -> bool:
        """可选：验证配置参数"""
        return True
```

---

## 分析类型

| 枚举值 | 说明 |
|--------|------|
| `AnalysisType.DEPENDENCY_DETECTION` | 依赖检测 |
| `AnalysisType.CODE_METRICS` | 代码度量 |
| `AnalysisType.SECURITY_SCAN` | 安全扫描 |
| `AnalysisType.LICENSE_ANALYSIS` | 许可证分析 |

---

## 完整示例：Go 依赖检测器

```python
"""Go 依赖检测器"""

import re
from pathlib import Path
from typing import Dict, List, Any, Optional

from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisType, AnalysisResult


class GoDependencyDetector(AnalysisPlugin):
    """Go 项目依赖检测插件"""

    def __init__(self):
        super().__init__(
            name="go_dependency_detector",
            analysis_type=AnalysisType.DEPENDENCY_DETECTION,
            description="检测Go项目中的依赖关系（go.mod）"
        )

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "include_indirect": {
                    "type": "boolean",
                    "description": "是否包含间接依赖",
                    "default": True
                }
            }
        }

    def analyze(self, project_path: str, config: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        config = config or {}
        project_path = Path(project_path)

        try:
            go_mod = project_path / "go.mod"
            if not go_mod.exists():
                return AnalysisResult(
                    analysis_type=self.analysis_type,
                    plugin_name=self.name,
                    success=True,
                    data={"direct_dependencies": [], "summary": {"total": 0}},
                    warnings=["未找到 go.mod 文件"]
                )

            content = go_mod.read_text()
            deps = self._parse_go_mod(content, config)

            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=True,
                data={
                    "direct_dependencies": deps,
                    "summary": {"total_dependencies": len(deps)}
                }
            )

        except Exception as e:
            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=False,
                errors=[f"Go依赖分析失败: {str(e)}"],
                data={}
            )

    def _parse_go_mod(self, content: str, config: dict) -> list:
        """解析 go.mod 文件"""
        deps = []
        in_require = False
        include_indirect = config.get("include_indirect", True)

        for line in content.splitlines():
            line = line.strip()

            if line.startswith("require ("):
                in_require = True
                continue
            if line == ")":
                in_require = False
                continue

            if in_require or line.startswith("require "):
                # 检查是否是间接依赖
                is_indirect = "// indirect" in line
                if is_indirect and not include_indirect:
                    continue

                match = re.match(r'[\s]*([^\s]+)\s+([^\s]+)', line.replace("require ", ""))
                if match:
                    deps.append({
                        "name": match.group(1),
                        "version": match.group(2),
                        "type": "indirect" if is_indirect else "direct",
                    })

        return deps
```

---

## 注册插件

### 方式1：在插件模块的 `__init__.py` 中导出

```python
# sca_skill/plugins/my_category/__init__.py
from .my_plugin import MyPlugin

def get_all_my_plugins():
    return [MyPlugin()]
```

### 方式2：在 CLI/Server 中手动注册

```python
# 在 CLI 或 Server 的 _register_plugins 方法中
from my_module import MyPlugin

analyzer.register_plugin(MyPlugin())
```

---

## AnalysisResult 规范

返回结果必须是 `AnalysisResult` 实例：

```python
AnalysisResult(
    analysis_type=self.analysis_type,    # 分析类型
    plugin_name=self.name,               # 插件名称
    success=True,                        # 是否成功
    data={                               # 分析数据（自由格式）
        "direct_dependencies": [...],
        "summary": {...}
    },
    errors=[],                           # 错误信息列表
    warnings=[],                         # 警告信息列表
    metadata={}                          # 元数据（执行时间等）
)
```

**建议的 data 结构规范**：

- 依赖检测类：包含 `direct_dependencies`、`transitive_dependencies`、`summary`
- 代码度量类：包含 `files`、`summary`、具体度量数据

---

## 测试插件

```python
import pytest
import tempfile
from my_plugin import MyPlugin

class TestMyPlugin:
    def test_basic_analysis(self):
        plugin = MyPlugin()
        with tempfile.TemporaryDirectory() as tmpdir:
            # 创建测试文件
            Path(tmpdir, "go.mod").write_text("module example\nrequire (\n\tgithub.com/gin-gonic/gin v1.9.0\n)\n")

            result = plugin.analyze(tmpdir)
            assert result.success is True
            assert len(result.data["direct_dependencies"]) > 0

    def test_empty_project(self):
        plugin = MyPlugin()
        with tempfile.TemporaryDirectory() as tmpdir:
            result = plugin.analyze(tmpdir)
            assert result.success is True
```

---

## 最佳实践

1. **异常处理**：`analyze()` 方法应该捕获所有异常，返回 `success=False` 的结果而非抛出异常
2. **空项目处理**：当项目中没有相关文件时，返回成功但数据为空，并添加 warning
3. **配置校验**：通过 `get_config_schema()` 定义配置模式，让用户了解可配置项
4. **唯一命名**：插件名称必须唯一，建议使用 `<语言>_<功能>_<类型>` 格式
5. **性能考虑**：对大项目使用忽略目录过滤（如 node_modules、.git 等）
