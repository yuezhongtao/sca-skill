"""
集成测试

测试完整的分析流程：从插件注册、项目扫描到结果输出。
"""

import pytest
import tempfile
import json
import os
from pathlib import Path

from sca_skill.core.analyzer import SCAnalyzer
from sca_skill.core.plugin_base import AnalysisType
from sca_skill.plugins.dependency_detection import get_all_dependency_plugins
from sca_skill.plugins.code_metrics import get_all_code_metrics_plugins
from sca_skill.adapters.claude_code_adapter import ClaudeCodeAdapter
from sca_skill.adapters.codebuddy_adapter import CodeBuddyAdapter
from sca_skill.api.formatters import ResultFormatter


# ─── 辅助函数 ─────────────────────────────────────────────────────────


def create_mixed_project(tmpdir: str) -> str:
    """创建一个包含多种语言文件的混合项目"""
    root = Path(tmpdir)

    # Python文件
    (root / "requirements.txt").write_text("flask>=2.0\nrequests>=2.28\n")
    py_dir = root / "src"
    py_dir.mkdir()
    (py_dir / "__init__.py").write_text("")
    (py_dir / "app.py").write_text('''"""应用入口"""
import flask
from flask import Flask

app = Flask(__name__)

class Config:
    """配置类"""
    DEBUG = True

@app.route("/")
def index():
    """首页"""
    return "Hello"

def helper(x):
    if x > 0:
        return x * 2
    return 0
''')

    # JavaScript文件
    pkg = {
        "name": "test-project",
        "version": "1.0.0",
        "dependencies": {"express": "^4.18.0"},
        "devDependencies": {"jest": "^29.0.0"}
    }
    (root / "package.json").write_text(json.dumps(pkg))
    (root / "index.js").write_text('''
import express from "express";

const app = express();

export function start() {
    app.listen(3000);
}
''')

    return tmpdir


# ─── 端到端分析流程 ──────────────────────────────────────────────────


@pytest.mark.integration
class TestEndToEndAnalysis:
    """端到端分析流程测试"""

    def test_full_analysis_pipeline(self):
        """测试完整的分析管道"""
        analyzer = SCAnalyzer()

        # 注册所有插件
        for plugin in get_all_dependency_plugins():
            analyzer.register_plugin(plugin)
        for plugin in get_all_code_metrics_plugins():
            analyzer.register_plugin(plugin)

        assert len(analyzer.plugins) > 0

        with tempfile.TemporaryDirectory() as tmpdir:
            create_mixed_project(tmpdir)

            # 运行全量分析
            results = analyzer.analyze_project(tmpdir)

            assert len(results) > 0

            # 至少有一个成功的结果
            successful = [r for r in results.values() if r.success]
            assert len(successful) > 0

            # 检查依赖检测结果
            python_dep = results.get("python_dependency_detector")
            if python_dep:
                assert python_dep.success is True
                deps = python_dep.data.get("direct_dependencies", [])
                assert len(deps) >= 2  # flask, requests

            js_dep = results.get("javascript_dependency_detector")
            if js_dep:
                assert js_dep.success is True

    def test_selective_analysis(self):
        """测试按类型选择性分析"""
        analyzer = SCAnalyzer()
        for plugin in get_all_dependency_plugins():
            analyzer.register_plugin(plugin)
        for plugin in get_all_code_metrics_plugins():
            analyzer.register_plugin(plugin)

        with tempfile.TemporaryDirectory() as tmpdir:
            create_mixed_project(tmpdir)

            # 只运行依赖检测
            results = analyzer.analyze_project(
                tmpdir,
                analysis_types=[AnalysisType.DEPENDENCY_DETECTION]
            )

            # 结果中不应包含代码度量插件
            for name, result in results.items():
                assert result.analysis_type == AnalysisType.DEPENDENCY_DETECTION


# ─── 适配器集成测试 ──────────────────────────────────────────────────


@pytest.mark.integration
class TestAdapterIntegration:
    """适配器集成测试"""

    def _get_sample_results(self):
        """获取一组样本分析结果"""
        analyzer = SCAnalyzer()
        for plugin in get_all_dependency_plugins():
            analyzer.register_plugin(plugin)
        for plugin in get_all_code_metrics_plugins():
            analyzer.register_plugin(plugin)

        with tempfile.TemporaryDirectory() as tmpdir:
            create_mixed_project(tmpdir)
            return analyzer.analyze_project(tmpdir)

    def test_claude_code_adapter(self):
        """测试Claude Code适配器输出"""
        results = self._get_sample_results()
        adapter = ClaudeCodeAdapter()
        formatted = adapter.format_results(results)

        assert formatted["tool"] == "claude_code"
        assert "summary" in formatted
        assert "sections" in formatted
        assert "markdown" in formatted
        assert isinstance(formatted["markdown"], str)
        assert len(formatted["markdown"]) > 0

    def test_codebuddy_adapter(self):
        """测试CodeBuddy适配器输出"""
        results = self._get_sample_results()
        adapter = CodeBuddyAdapter()
        formatted = adapter.format_results(results)

        assert formatted["tool"] == "codebuddy"
        assert formatted["status"] in ("success", "partial")
        assert "overview" in formatted
        assert "analyses" in formatted
        assert "text_report" in formatted

    def test_result_formatter(self):
        """测试统一结果格式化器"""
        results = self._get_sample_results()

        # 标准格式
        standard = ResultFormatter.format_analysis_results(results, "standard")
        assert "summary" in standard
        assert "results" in standard

        # 紧凑格式
        compact = ResultFormatter.format_analysis_results(results, "compact")
        assert isinstance(compact, dict)

        # 适配器格式
        claude = ResultFormatter.format_analysis_results(results, adapter_name="claude_code")
        assert claude["tool"] == "claude_code"


# ─── CLI集成测试（自身代码分析） ──────────────────────────────────────


@pytest.mark.integration
class TestSelfAnalysis:
    """用SCA工具分析自身代码的集成测试"""

    def test_analyze_self(self):
        """测试分析本项目自身"""
        project_root = str(Path(__file__).parent.parent.parent)
        analyzer = SCAnalyzer()

        for plugin in get_all_dependency_plugins():
            analyzer.register_plugin(plugin)
        for plugin in get_all_code_metrics_plugins():
            analyzer.register_plugin(plugin)

        results = analyzer.analyze_project(project_root)
        assert len(results) > 0

        # 本项目有pyproject.toml，Python检测器应该能找到依赖
        python_dep = results.get("python_dependency_detector")
        if python_dep and python_dep.success:
            deps = python_dep.data.get("direct_dependencies", [])
            dep_names = [d["name"] for d in deps]
            assert "fastapi" in dep_names or len(deps) > 0
