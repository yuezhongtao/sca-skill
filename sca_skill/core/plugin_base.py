"""
分析插件基础类和接口定义
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from enum import Enum
from pydantic import BaseModel


class AnalysisType(str, Enum):
    """分析类型枚举"""
    DEPENDENCY_DETECTION = "dependency_detection"
    CODE_METRICS = "code_metrics"
    SECURITY_SCAN = "security_scan"
    LICENSE_ANALYSIS = "license_analysis"


class AnalysisResult(BaseModel):
    """分析结果标准格式"""
    analysis_type: AnalysisType
    plugin_name: str
    success: bool
    data: Dict[str, Any]
    errors: List[str] = []
    warnings: List[str] = []
    metadata: Dict[str, Any] = {}


class AnalysisPlugin(ABC):
    """分析插件基类"""
    
    def __init__(self, name: str = "", analysis_type: AnalysisType = AnalysisType.DEPENDENCY_DETECTION, description: str = ""):
        self._name = name
        self._analysis_type = analysis_type
        self._description = description
    
    @property
    def name(self) -> str:
        """插件名称"""
        return self._name
    
    @property
    def analysis_type(self) -> AnalysisType:
        """分析类型"""
        return self._analysis_type
    
    @property
    def description(self) -> str:
        """插件描述"""
        return self._description
    
    @abstractmethod
    def analyze(self, project_path: str, config: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        """
        执行分析
        
        Args:
            project_path: 项目路径
            config: 配置参数
            
        Returns:
            分析结果
        """
        pass
    
    def get_config_schema(self) -> Dict[str, Any]:
        """获取配置参数模式"""
        return {}
    
    def validate_config(self, config: Dict[str, Any]) -> bool:
        """验证配置参数"""
        return True