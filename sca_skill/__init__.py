"""
通用代码成分分析（SCA）技能

提供开源依赖检测、代码度量分析和工具集成能力。
支持Claude Code、CodeBuddy等智能编程工具调用。
"""

__version__ = "0.1.0"
__author__ = "SCA Skill Team"
__description__ = "通用代码成分分析技能"

from sca_skill.core.analyzer import SCAnalyzer
from sca_skill.api.server import create_app
from sca_skill.cli.main import main

__all__ = ["SCAnalyzer", "create_app", "main"]