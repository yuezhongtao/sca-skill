"""
依赖检测插件模块

提供多种编程语言的依赖检测功能，包括Python、JavaScript、Java等。
"""

from .python_detector import PythonDependencyDetector
from .javascript_detector import JavaScriptDependencyDetector
from .java_detector import JavaDependencyDetector
from .dependency_tree import DependencyTree, DependencyNode
from .metadata_enricher import DependencyMetadataEnricher

__all__ = [
    'PythonDependencyDetector',
    'JavaScriptDependencyDetector',
    'JavaDependencyDetector',
    'DependencyTree',
    'DependencyNode',
    'DependencyMetadataEnricher',
]


def get_all_dependency_plugins():
    """获取所有依赖检测插件实例列表"""
    return [
        PythonDependencyDetector(),
        JavaScriptDependencyDetector(),
        JavaDependencyDetector(),
    ]