"""
核心模块单元测试

测试 SCAnalyzer、AnalysisPlugin、AnalysisResult 等核心功能。
"""

import pytest
import tempfile
import os
from pathlib import Path

from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisType, AnalysisResult
from sca_skill.core.analyzer import SCAnalyzer


# ─── 辅助类 ───────────────────────────────────────────────────────────


class MockPlugin(AnalysisPlugin):
    """用于测试的模拟插件"""

    def __init__(self, name="mock_plugin", analysis_type=AnalysisType.DEPENDENCY_DETECTION,
                 description="模拟插件", success=True):
        super().__init__(name=name, analysis_type=analysis_type, description=description)
        self._success = success

    def analyze(self, project_path, config=None):
        return AnalysisResult(
            analysis_type=self.analysis_type,
            plugin_name=self.name,
            success=self._success,
            data={"mock": True, "path": project_path},
            errors=[] if self._success else ["模拟错误"],
        )

    def get_config_schema(self):
        return {"type": "object", "properties": {"option_a": {"type": "boolean"}}}


# ─── AnalysisResult 测试 ──────────────────────────────────────────────


class TestAnalysisResult:
    """AnalysisResult 模型测试"""

    def test_create_success_result(self):
        result = AnalysisResult(
            analysis_type=AnalysisType.DEPENDENCY_DETECTION,
            plugin_name="test",
            success=True,
            data={"key": "value"},
        )
        assert result.success is True
        assert result.data == {"key": "value"}
        assert result.errors == []
        assert result.warnings == []

    def test_create_failure_result(self):
        result = AnalysisResult(
            analysis_type=AnalysisType.CODE_METRICS,
            plugin_name="test",
            success=False,
            data={},
            errors=["错误1", "错误2"],
        )
        assert result.success is False
        assert len(result.errors) == 2

    def test_analysis_type_enum(self):
        assert AnalysisType.DEPENDENCY_DETECTION.value == "dependency_detection"
        assert AnalysisType.CODE_METRICS.value == "code_metrics"

    def test_result_with_metadata(self):
        result = AnalysisResult(
            analysis_type=AnalysisType.DEPENDENCY_DETECTION,
            plugin_name="test",
            success=True,
            data={},
            metadata={"time": 1.5},
        )
        assert result.metadata["time"] == 1.5


# ─── AnalysisPlugin 测试 ─────────────────────────────────────────────


class TestAnalysisPlugin:
    """AnalysisPlugin 基类测试"""

    def test_mock_plugin_properties(self):
        plugin = MockPlugin()
        assert plugin.name == "mock_plugin"
        assert plugin.analysis_type == AnalysisType.DEPENDENCY_DETECTION
        assert plugin.description == "模拟插件"

    def test_plugin_analyze(self):
        plugin = MockPlugin()
        result = plugin.analyze("/tmp")
        assert result.success is True
        assert result.data["mock"] is True

    def test_plugin_config_schema(self):
        plugin = MockPlugin()
        schema = plugin.get_config_schema()
        assert "type" in schema
        assert "properties" in schema

    def test_plugin_validate_config(self):
        plugin = MockPlugin()
        assert plugin.validate_config({}) is True


# ─── SCAnalyzer 测试 ─────────────────────────────────────────────────


class TestSCAnalyzer:
    """SCAnalyzer 核心分析器测试"""

    def test_register_plugin(self):
        analyzer = SCAnalyzer()
        plugin = MockPlugin()
        assert analyzer.register_plugin(plugin) is True
        assert "mock_plugin" in analyzer.plugins

    def test_register_duplicate_plugin(self):
        analyzer = SCAnalyzer()
        plugin1 = MockPlugin()
        plugin2 = MockPlugin()
        assert analyzer.register_plugin(plugin1) is True
        assert analyzer.register_plugin(plugin2) is False

    def test_get_plugins_by_type(self):
        analyzer = SCAnalyzer()
        dep_plugin = MockPlugin(name="dep1", analysis_type=AnalysisType.DEPENDENCY_DETECTION)
        metrics_plugin = MockPlugin(name="metrics1", analysis_type=AnalysisType.CODE_METRICS)
        analyzer.register_plugin(dep_plugin)
        analyzer.register_plugin(metrics_plugin)

        dep_plugins = analyzer.get_plugins_by_type(AnalysisType.DEPENDENCY_DETECTION)
        assert len(dep_plugins) == 1
        assert dep_plugins[0].name == "dep1"

        metrics_plugins = analyzer.get_plugins_by_type(AnalysisType.CODE_METRICS)
        assert len(metrics_plugins) == 1
        assert metrics_plugins[0].name == "metrics1"

    def test_analyze_project(self):
        analyzer = SCAnalyzer()
        plugin = MockPlugin()
        analyzer.register_plugin(plugin)

        # 使用临时目录作为项目路径
        with tempfile.TemporaryDirectory() as tmpdir:
            results = analyzer.analyze_project(tmpdir)
            assert "mock_plugin" in results
            assert results["mock_plugin"].success is True

    def test_analyze_project_invalid_path(self):
        analyzer = SCAnalyzer()
        plugin = MockPlugin()
        analyzer.register_plugin(plugin)

        with pytest.raises(ValueError, match="does not exist"):
            analyzer.analyze_project("/nonexistent/path/abc123")

    def test_analyze_with_specific_types(self):
        analyzer = SCAnalyzer()
        dep_plugin = MockPlugin(name="dep1", analysis_type=AnalysisType.DEPENDENCY_DETECTION)
        metrics_plugin = MockPlugin(name="metrics1", analysis_type=AnalysisType.CODE_METRICS)
        analyzer.register_plugin(dep_plugin)
        analyzer.register_plugin(metrics_plugin)

        with tempfile.TemporaryDirectory() as tmpdir:
            results = analyzer.analyze_project(
                tmpdir,
                analysis_types=[AnalysisType.DEPENDENCY_DETECTION]
            )
            assert "dep1" in results
            assert "metrics1" not in results

    def test_analyze_with_specific_plugins(self):
        analyzer = SCAnalyzer()
        plugin1 = MockPlugin(name="plugin1")
        plugin2 = MockPlugin(name="plugin2")
        analyzer.register_plugin(plugin1)
        analyzer.register_plugin(plugin2)

        with tempfile.TemporaryDirectory() as tmpdir:
            results = analyzer.analyze_project(tmpdir, plugin_names=["plugin1"])
            assert "plugin1" in results
            assert "plugin2" not in results

    def test_analyze_handles_plugin_exception(self):
        """测试插件异常不会导致整个分析崩溃"""

        class CrashingPlugin(AnalysisPlugin):
            def __init__(self):
                super().__init__(name="crash", analysis_type=AnalysisType.DEPENDENCY_DETECTION,
                                 description="会崩溃的插件")

            def analyze(self, project_path, config=None):
                raise RuntimeError("模拟插件崩溃")

        analyzer = SCAnalyzer()
        analyzer.register_plugin(CrashingPlugin())
        analyzer.register_plugin(MockPlugin(name="good"))

        with tempfile.TemporaryDirectory() as tmpdir:
            results = analyzer.analyze_project(tmpdir)
            assert results["crash"].success is False
            assert "模拟插件崩溃" in results["crash"].errors[0]
            assert results["good"].success is True
