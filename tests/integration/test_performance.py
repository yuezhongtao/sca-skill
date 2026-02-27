"""
性能测试和基准测试

测试各分析插件在不同规模项目上的性能表现。
"""

import pytest
import time
import tempfile
import os
from pathlib import Path

from sca_skill.core.analyzer import SCAnalyzer
from sca_skill.plugins.dependency_detection import get_all_dependency_plugins
from sca_skill.plugins.code_metrics import get_all_code_metrics_plugins


# ─── 辅助函数 ─────────────────────────────────────────────────────────


def create_large_python_project(tmpdir: str, num_files: int = 50, lines_per_file: int = 100):
    """创建一个较大规模的Python项目用于性能测试"""
    root = Path(tmpdir)

    # 创建requirements.txt
    deps = [f"package{i}>=1.0.0" for i in range(20)]
    (root / "requirements.txt").write_text("\n".join(deps))

    # 创建多个Python文件
    src = root / "src"
    src.mkdir()
    (src / "__init__.py").write_text("")

    for i in range(num_files):
        content_lines = [f'"""模块 {i}"""', "", "import os", "import sys", ""]
        # 添加类
        content_lines.append(f"class Module{i}Class:")
        content_lines.append(f'    """类 {i}"""')
        content_lines.append("    def __init__(self):")
        content_lines.append("        self.data = {}")
        content_lines.append("")
        # 添加函数
        for j in range(lines_per_file // 10):
            content_lines.append(f"def func_{i}_{j}(x, y):")
            content_lines.append(f'    """函数 {i}_{j}"""')
            content_lines.append("    if x > 0:")
            content_lines.append("        return x + y")
            content_lines.append("    elif x == 0:")
            content_lines.append("        return y")
            content_lines.append("    else:")
            content_lines.append("        result = 0")
            content_lines.append("        for k in range(abs(x)):")
            content_lines.append("            result += k")
            content_lines.append("        return result")
            content_lines.append("")

        (src / f"module_{i}.py").write_text("\n".join(content_lines))

    return tmpdir


# ─── 性能基准测试 ─────────────────────────────────────────────────────


@pytest.mark.e2e
class TestPerformanceBenchmarks:
    """性能基准测试"""

    def _create_analyzer(self):
        analyzer = SCAnalyzer()
        for plugin in get_all_dependency_plugins():
            analyzer.register_plugin(plugin)
        for plugin in get_all_code_metrics_plugins():
            analyzer.register_plugin(plugin)
        return analyzer

    def test_small_project_performance(self):
        """小型项目（10文件）性能测试"""
        analyzer = self._create_analyzer()

        with tempfile.TemporaryDirectory() as tmpdir:
            create_large_python_project(tmpdir, num_files=10, lines_per_file=50)

            start = time.time()
            results = analyzer.analyze_project(tmpdir)
            elapsed = time.time() - start

            assert elapsed < 30, f"小型项目分析耗时过长: {elapsed:.2f}s"
            assert len(results) > 0
            print(f"\n小型项目分析耗时: {elapsed:.2f}s, 插件数: {len(results)}")

    def test_medium_project_performance(self):
        """中型项目（50文件）性能测试"""
        analyzer = self._create_analyzer()

        with tempfile.TemporaryDirectory() as tmpdir:
            create_large_python_project(tmpdir, num_files=50, lines_per_file=100)

            start = time.time()
            results = analyzer.analyze_project(tmpdir)
            elapsed = time.time() - start

            assert elapsed < 60, f"中型项目分析耗时过长: {elapsed:.2f}s"
            assert len(results) > 0
            print(f"\n中型项目分析耗时: {elapsed:.2f}s, 插件数: {len(results)}")

    def test_dependency_detection_performance(self):
        """依赖检测性能单独测试"""
        from sca_skill.core.plugin_base import AnalysisType

        analyzer = self._create_analyzer()

        with tempfile.TemporaryDirectory() as tmpdir:
            create_large_python_project(tmpdir, num_files=10)

            start = time.time()
            results = analyzer.analyze_project(
                tmpdir,
                analysis_types=[AnalysisType.DEPENDENCY_DETECTION]
            )
            elapsed = time.time() - start

            assert elapsed < 10, f"依赖检测耗时过长: {elapsed:.2f}s"
            print(f"\n依赖检测耗时: {elapsed:.2f}s")

    def test_code_metrics_performance(self):
        """代码度量性能单独测试"""
        from sca_skill.core.plugin_base import AnalysisType

        analyzer = self._create_analyzer()

        with tempfile.TemporaryDirectory() as tmpdir:
            create_large_python_project(tmpdir, num_files=50)

            start = time.time()
            results = analyzer.analyze_project(
                tmpdir,
                analysis_types=[AnalysisType.CODE_METRICS]
            )
            elapsed = time.time() - start

            assert elapsed < 60, f"代码度量耗时过长: {elapsed:.2f}s"
            print(f"\n代码度量耗时: {elapsed:.2f}s")
