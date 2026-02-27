"""
代码度量插件单元测试

测试 BasicCodeStats、PythonCodeAnalyzer、ComplexityAnalyzer、QualityMetrics 等。
"""

import pytest
import tempfile
import os
from pathlib import Path

from sca_skill.plugins.code_metrics import (
    BasicCodeStats,
    PythonCodeAnalyzer,
    JavaScriptCodeAnalyzer,
    JavaCodeAnalyzer,
    ComplexityAnalyzer,
    QualityMetrics,
)


# ─── 辅助函数 ─────────────────────────────────────────────────────────


def create_sample_python_project(tmpdir: str):
    """创建一个示例Python项目目录"""
    src = Path(tmpdir) / "src"
    src.mkdir()

    # 主模块
    (src / "main.py").write_text('''"""主模块"""

import os
import sys
from pathlib import Path


class App:
    """应用类"""

    def __init__(self, name: str):
        self.name = name

    def run(self):
        """运行应用"""
        if self.name:
            print(f"Running {self.name}")
        else:
            print("No name")


def helper(x, y):
    if x > 0:
        if y > 0:
            return x + y
        else:
            return x - y
    elif x == 0:
        return y
    else:
        for i in range(abs(x)):
            y += i
        return y
''')

    # 工具模块
    (src / "utils.py").write_text('''# 工具函数
def add(a, b):
    return a + b

def multiply(a, b):
    return a * b
''')

    return tmpdir


def create_sample_js_project(tmpdir: str):
    """创建一个示例JavaScript项目目录"""
    src = Path(tmpdir)

    (src / "index.js").write_text('''
import express from 'express';
import { createServer } from 'http';

const app = express();

class Router {
    constructor() {
        this.routes = [];
    }

    addRoute(path, handler) {
        this.routes.push({ path, handler });
    }
}

export default app;
export function start() {
    app.listen(3000);
}
''')
    return tmpdir


# ─── BasicCodeStats 测试 ─────────────────────────────────────────────


class TestBasicCodeStats:

    def test_basic_stats(self):
        plugin = BasicCodeStats()
        with tempfile.TemporaryDirectory() as tmpdir:
            create_sample_python_project(tmpdir)
            result = plugin.analyze(tmpdir)
            assert result.success is True
            assert "file_statistics" in result.data
            assert "line_statistics" in result.data
            assert result.data["file_statistics"]["total_files"] > 0

    def test_empty_directory(self):
        plugin = BasicCodeStats()
        with tempfile.TemporaryDirectory() as tmpdir:
            result = plugin.analyze(tmpdir)
            assert result.success is True

    def test_plugin_properties(self):
        plugin = BasicCodeStats()
        assert plugin.name == "basic_code_stats"


# ─── PythonCodeAnalyzer 测试 ─────────────────────────────────────────


class TestPythonCodeAnalyzer:

    def test_analyze_python_project(self):
        plugin = PythonCodeAnalyzer()
        with tempfile.TemporaryDirectory() as tmpdir:
            create_sample_python_project(tmpdir)
            result = plugin.analyze(tmpdir)
            assert result.success is True
            assert result.data["summary"]["total_files"] >= 2
            assert result.data["summary"]["total_functions"] >= 4
            assert result.data["summary"]["total_classes"] >= 1

    def test_no_python_files(self):
        plugin = PythonCodeAnalyzer()
        with tempfile.TemporaryDirectory() as tmpdir:
            (Path(tmpdir) / "readme.txt").write_text("hello")
            result = plugin.analyze(tmpdir)
            assert result.success is True
            assert "未找到Python文件" in result.warnings


# ─── JavaScriptCodeAnalyzer 测试 ─────────────────────────────────────


class TestJavaScriptCodeAnalyzer:

    def test_analyze_js_project(self):
        plugin = JavaScriptCodeAnalyzer()
        with tempfile.TemporaryDirectory() as tmpdir:
            create_sample_js_project(tmpdir)
            result = plugin.analyze(tmpdir)
            assert result.success is True
            assert result.data["summary"]["total_files"] >= 1

    def test_no_js_files(self):
        plugin = JavaScriptCodeAnalyzer()
        with tempfile.TemporaryDirectory() as tmpdir:
            result = plugin.analyze(tmpdir)
            assert result.success is True


# ─── ComplexityAnalyzer 测试 ──────────────────────────────────────────


class TestComplexityAnalyzer:

    def test_analyze_complexity(self):
        plugin = ComplexityAnalyzer()
        with tempfile.TemporaryDirectory() as tmpdir:
            create_sample_python_project(tmpdir)
            result = plugin.analyze(tmpdir)
            assert result.success is True
            cc = result.data["cyclomatic_complexity"]
            assert cc["summary"]["total_functions"] > 0
            assert cc["summary"]["average_complexity"] > 0

    def test_high_complexity_warning(self):
        plugin = ComplexityAnalyzer()
        with tempfile.TemporaryDirectory() as tmpdir:
            # helper函数有较高复杂度
            create_sample_python_project(tmpdir)
            result = plugin.analyze(tmpdir, config={"complexity_threshold": 1})
            assert result.success is True
            assert len(result.warnings) > 0


# ─── QualityMetrics 测试 ─────────────────────────────────────────────


class TestQualityMetrics:

    def test_maintainability_index(self):
        plugin = QualityMetrics()
        with tempfile.TemporaryDirectory() as tmpdir:
            create_sample_python_project(tmpdir)
            result = plugin.analyze(tmpdir)
            assert result.success is True
            mi = result.data["maintainability"]
            assert mi["average"] > 0
            assert mi["rating"] in ("A", "B", "C")

    def test_documentation_coverage(self):
        plugin = QualityMetrics()
        with tempfile.TemporaryDirectory() as tmpdir:
            create_sample_python_project(tmpdir)
            result = plugin.analyze(tmpdir)
            assert result.success is True
            doc = result.data["documentation_coverage"]
            assert doc["overall_percentage"] >= 0
            assert doc["total_items"] > 0
