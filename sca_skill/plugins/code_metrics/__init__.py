"""
代码度量插件模块

提供代码统计、语言分析、复杂度和质量指标功能。
"""

from .basic_stats import BasicCodeStats
from .python_analyzer import PythonCodeAnalyzer
from .javascript_analyzer import JavaScriptCodeAnalyzer
from .java_analyzer import JavaCodeAnalyzer
from .complexity_analyzer import ComplexityAnalyzer
from .quality_metrics import QualityMetrics

__all__ = [
    'BasicCodeStats',
    'PythonCodeAnalyzer',
    'JavaScriptCodeAnalyzer',
    'JavaCodeAnalyzer',
    'ComplexityAnalyzer',
    'QualityMetrics',
]


def get_all_code_metrics_plugins():
    """获取所有代码度量插件实例列表"""
    return [
        BasicCodeStats(),
        PythonCodeAnalyzer(),
        JavaScriptCodeAnalyzer(),
        JavaCodeAnalyzer(),
        ComplexityAnalyzer(),
        QualityMetrics(),
    ]
