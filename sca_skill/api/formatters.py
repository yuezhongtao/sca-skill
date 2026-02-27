"""
结果格式化和错误处理

提供统一的结果格式化和错误处理工具函数。
"""

import traceback
import logging
from typing import Dict, Any, Optional, List

from sca_skill.core.plugin_base import AnalysisResult

logger = logging.getLogger(__name__)


class ResultFormatter:
    """统一结果格式化器"""

    @staticmethod
    def format_analysis_results(results: Dict[str, AnalysisResult],
                                output_format: str = "standard",
                                adapter_name: Optional[str] = None) -> Dict[str, Any]:
        """
        统一格式化分析结果

        Args:
            results: 插件名称 -> AnalysisResult 的映射
            output_format: 输出格式（standard / compact / detailed）
            adapter_name: 可选的适配器名称

        Returns:
            格式化后的结果字典
        """
        # 如果指定了适配器，使用适配器格式化
        if adapter_name:
            return ResultFormatter._format_with_adapter(results, adapter_name)

        if output_format == "compact":
            return ResultFormatter._format_compact(results)
        elif output_format == "detailed":
            return ResultFormatter._format_detailed(results)
        else:
            return ResultFormatter._format_standard(results)

    @staticmethod
    def _format_standard(results: Dict[str, AnalysisResult]) -> Dict[str, Any]:
        """标准格式"""
        formatted_results = {}
        all_errors: List[str] = []
        all_warnings: List[str] = []

        for plugin_name, result in results.items():
            formatted_results[plugin_name] = {
                "analysis_type": result.analysis_type.value,
                "success": result.success,
                "data": result.data,
                "errors": result.errors,
                "warnings": result.warnings,
            }
            all_errors.extend(result.errors)
            all_warnings.extend(result.warnings)

        total = len(results)
        successful = sum(1 for r in results.values() if r.success)

        return {
            "summary": {
                "total_plugins": total,
                "successful": successful,
                "failed": total - successful,
                "total_errors": len(all_errors),
                "total_warnings": len(all_warnings),
            },
            "results": formatted_results,
            "errors": all_errors,
            "warnings": all_warnings,
        }

    @staticmethod
    def _format_compact(results: Dict[str, AnalysisResult]) -> Dict[str, Any]:
        """紧凑格式，只包含关键数据"""
        compact = {}
        for plugin_name, result in results.items():
            if result.success:
                compact[plugin_name] = result.data.get("summary", result.data)
            else:
                compact[plugin_name] = {"error": result.errors[0] if result.errors else "未知错误"}
        return compact

    @staticmethod
    def _format_detailed(results: Dict[str, AnalysisResult]) -> Dict[str, Any]:
        """详细格式，包含所有元数据"""
        detailed = {}
        for plugin_name, result in results.items():
            detailed[plugin_name] = {
                "analysis_type": result.analysis_type.value,
                "plugin_name": result.plugin_name,
                "success": result.success,
                "data": result.data,
                "errors": result.errors,
                "warnings": result.warnings,
                "metadata": result.metadata,
            }
        return {"results": detailed}

    @staticmethod
    def _format_with_adapter(results: Dict[str, AnalysisResult],
                             adapter_name: str) -> Dict[str, Any]:
        """使用指定适配器格式化"""
        try:
            if adapter_name == "claude_code":
                from sca_skill.adapters.claude_code_adapter import ClaudeCodeAdapter
                adapter = ClaudeCodeAdapter()
            elif adapter_name == "codebuddy":
                from sca_skill.adapters.codebuddy_adapter import CodeBuddyAdapter
                adapter = CodeBuddyAdapter()
            else:
                return ResultFormatter._format_standard(results)

            return adapter.format_results(results)
        except Exception as e:
            logger.error(f"适配器格式化失败: {e}")
            return ResultFormatter._format_standard(results)


class ErrorHandler:
    """统一错误处理器"""

    @staticmethod
    def handle_analysis_error(error: Exception,
                              context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        处理分析过程中的异常

        Args:
            error: 异常对象
            context: 可选的错误上下文

        Returns:
            标准化的错误响应
        """
        error_type = type(error).__name__
        error_message = str(error)
        stack_trace = traceback.format_exc()

        logger.error(f"分析错误 [{error_type}]: {error_message}", exc_info=True)

        response = {
            "error": True,
            "error_type": error_type,
            "message": error_message,
            "context": context or {},
        }

        # 非生产环境包含堆栈信息
        import os
        if os.environ.get("SCA_DEBUG", "").lower() in ("1", "true"):
            response["stack_trace"] = stack_trace

        return response

    @staticmethod
    def safe_execute(func, *args, default=None, error_msg: str = "操作失败", **kwargs):
        """
        安全执行函数，捕获异常并返回默认值

        Args:
            func: 要执行的函数
            default: 异常时的默认返回值
            error_msg: 错误日志消息
        """
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logger.error(f"{error_msg}: {e}")
            return default
