"""
SCA技能核心分析框架

提供插件化分析框架的基础类和接口定义。
"""

from sca_skill.core.analyzer import SCAnalyzer
from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisResult

__all__ = ["SCAnalyzer", "AnalysisPlugin", "AnalysisResult"]