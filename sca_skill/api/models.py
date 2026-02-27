"""
API数据模型定义

定义RESTful API的请求和响应数据结构。
"""

from typing import Dict, Any, List, Optional
from enum import Enum
from pydantic import BaseModel, Field

from sca_skill.core.plugin_base import AnalysisType, AnalysisResult


class AnalysisRequest(BaseModel):
    """分析请求模型"""
    
    project_path: str = Field(..., description="项目路径")
    analysis_types: Optional[List[AnalysisType]] = Field(
        default=None,
        description="要执行的分析类型列表，None表示执行所有类型"
    )
    plugin_names: Optional[List[str]] = Field(
        default=None,
        description="要执行的插件名称列表，None表示执行所有插件"
    )
    config: Optional[Dict[str, Any]] = Field(
        default=None,
        description="插件配置参数"
    )
    
    class Config:
        schema_extra = {
            "example": {
                "project_path": "/path/to/project",
                "analysis_types": ["dependency_detection", "code_metrics"],
                "plugin_names": ["python_dependency_detector", "basic_code_metrics"],
                "config": {
                    "python_dependency_detector": {
                        "include_dev_deps": False
                    }
                }
            }
        }


class AnalysisResponse(BaseModel):
    """分析响应模型"""
    
    request_id: str = Field(..., description="请求ID")
    status: str = Field(..., description="分析状态：running, completed, failed")
    results: Dict[str, AnalysisResult] = Field(
        default={},
        description="分析结果字典，键为插件名称，值为分析结果"
    )
    errors: List[str] = Field(default=[], description="错误信息列表")
    warnings: List[str] = Field(default=[], description="警告信息列表")
    metadata: Dict[str, Any] = Field(
        default={},
        description="元数据，如分析耗时、插件版本等"
    )
    
    class Config:
        schema_extra = {
            "example": {
                "request_id": "req_123456",
                "status": "completed",
                "results": {
                    "python_dependency_detector": {
                        "analysis_type": "dependency_detection",
                        "plugin_name": "python_dependency_detector",
                        "success": True,
                        "data": {
                            "direct_dependencies": [
                                {"name": "fastapi", "version": "0.104.0"},
                                {"name": "pydantic", "version": "2.4.0"}
                            ],
                            "transitive_dependencies": [
                                {"name": "starlette", "version": "0.27.0"}
                            ]
                        }
                    }
                },
                "metadata": {
                    "analysis_time_ms": 1250,
                    "plugins_executed": 2,
                    "plugins_successful": 2
                }
            }
        }


class HealthResponse(BaseModel):
    """健康检查响应模型"""
    
    status: str = Field(..., description="服务状态")
    version: str = Field(..., description="服务版本")
    uptime: float = Field(..., description="服务运行时间（秒）")
    registered_plugins: int = Field(..., description="已注册插件数量")
    available_plugins: List[str] = Field(..., description="可用插件列表")
    
    class Config:
        schema_extra = {
            "example": {
                "status": "healthy",
                "version": "0.1.0",
                "uptime": 3600.5,
                "registered_plugins": 3,
                "available_plugins": [
                    "python_dependency_detector",
                    "basic_code_metrics",
                    "javascript_dependency_detector"
                ]
            }
        }


class ErrorResponse(BaseModel):
    """错误响应模型"""
    
    error: str = Field(..., description="错误类型")
    message: str = Field(..., description="错误消息")
    details: Optional[Dict[str, Any]] = Field(
        default=None,
        description="错误详细信息"
    )
    
    class Config:
        schema_extra = {
            "example": {
                "error": "ValidationError",
                "message": "项目路径不存在",
                "details": {
                    "project_path": "/invalid/path"
                }
            }
        }