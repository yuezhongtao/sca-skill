"""
适配器基类

定义工具适配器的通用接口。
"""

from abc import ABC, abstractmethod
from typing import Dict, Any

from sca_skill.core.plugin_base import AnalysisResult


class BaseAdapter(ABC):
    """工具适配器基类"""

    @property
    @abstractmethod
    def tool_name(self) -> str:
        """目标工具名称"""
        pass

    @abstractmethod
    def format_results(self, results: Dict[str, AnalysisResult]) -> Dict[str, Any]:
        """
        将分析结果转换为目标工具期望的格式

        Args:
            results: 分析结果字典，键为插件名称，值为AnalysisResult

        Returns:
            目标工具格式的字典
        """
        pass

    @abstractmethod
    def format_error(self, error: str, details: Dict[str, Any] | None = None) -> Dict[str, Any]:
        """
        格式化错误信息

        Args:
            error: 错误消息
            details: 错误详情

        Returns:
            目标工具格式的错误信息
        """
        pass
