"""
SCA技能API模块

提供RESTful API接口，支持工具集成。
"""

from sca_skill.api.server import create_app
from sca_skill.api.models import AnalysisRequest, AnalysisResponse

__all__ = ["create_app", "AnalysisRequest", "AnalysisResponse"]