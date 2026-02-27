"""
CodeBuddy适配器

将SCA分析结果转换为适合CodeBuddy消费的JSON结构格式。
"""

from typing import Dict, Any, List

from sca_skill.core.plugin_base import AnalysisResult
from sca_skill.adapters.base_adapter import BaseAdapter


class CodeBuddyAdapter(BaseAdapter):
    """CodeBuddy结果适配器"""

    @property
    def tool_name(self) -> str:
        return "codebuddy"

    def format_results(self, results: Dict[str, AnalysisResult]) -> Dict[str, Any]:
        """
        将分析结果转换为CodeBuddy友好的格式。

        CodeBuddy偏好扁平的JSON结构，带有明确的状态码和简洁的数据概览。
        """
        formatted: Dict[str, Any] = {
            "tool": self.tool_name,
            "status": "success" if all(r.success for r in results.values()) else "partial",
            "overview": self._build_overview(results),
            "analyses": [],
            "text_report": self._build_text_report(results),
        }

        for plugin_name, result in results.items():
            analysis = self._format_plugin_result(plugin_name, result)
            formatted["analyses"].append(analysis)

        return formatted

    def format_error(self, error: str, details: Dict[str, Any] | None = None) -> Dict[str, Any]:
        return {
            "tool": self.tool_name,
            "status": "error",
            "error_message": error,
            "details": details or {},
            "text_report": f"[错误] SCA分析失败: {error}",
        }

    # ─── 内部方法 ──────────────────────────────────────────────────────

    def _build_overview(self, results: Dict[str, AnalysisResult]) -> Dict[str, Any]:
        """构建分析概览"""
        total = len(results)
        successful = sum(1 for r in results.values() if r.success)
        all_warnings: List[str] = []
        all_errors: List[str] = []

        for r in results.values():
            all_warnings.extend(r.warnings)
            all_errors.extend(r.errors)

        # 汇总关键指标
        key_metrics: Dict[str, Any] = {}
        for plugin_name, result in results.items():
            if not result.success or not result.data:
                continue
            data = result.data

            # 依赖数量
            if "direct_dependencies" in data:
                deps = data["direct_dependencies"]
                key_metrics["dependency_count"] = key_metrics.get("dependency_count", 0) + len(deps)

            # 代码行数
            if "line_statistics" in data:
                ls = data["line_statistics"]
                key_metrics["total_lines"] = ls.get("total_lines", 0)
                key_metrics["code_lines"] = ls.get("code_lines", 0)

            # 文件统计
            if "file_statistics" in data:
                fs = data["file_statistics"]
                key_metrics["total_files"] = fs.get("total_files", 0)
                key_metrics["languages_detected"] = fs.get("languages_detected", 0)

            # 复杂度
            if "cyclomatic_complexity" in data:
                cc = data["cyclomatic_complexity"]
                summary = cc.get("summary", {})
                key_metrics["avg_complexity"] = summary.get("average_complexity", 0)
                key_metrics["high_complexity_count"] = summary.get("high_complexity_count", 0)

        return {
            "total_analyses": total,
            "successful": successful,
            "failed": total - successful,
            "warning_count": len(all_warnings),
            "error_count": len(all_errors),
            "key_metrics": key_metrics,
        }

    def _format_plugin_result(self, plugin_name: str, result: AnalysisResult) -> Dict[str, Any]:
        """格式化单个插件结果"""
        return {
            "plugin": plugin_name,
            "analysis_type": result.analysis_type.value,
            "status": "success" if result.success else "failed",
            "data": self._simplify_data(result.data) if result.success else {},
            "errors": result.errors,
            "warnings": result.warnings,
        }

    def _simplify_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """简化数据结构，只保留关键信息供CodeBuddy快速消费"""
        simplified = {}

        for key, value in data.items():
            if key == "summary":
                simplified["summary"] = value
            elif isinstance(value, list) and len(value) > 30:
                # 截断过长的列表
                simplified[key] = value[:30]
                simplified[f"{key}_total"] = len(value)
            else:
                simplified[key] = value

        return simplified

    def _build_text_report(self, results: Dict[str, AnalysisResult]) -> str:
        """构建纯文本分析报告"""
        lines: List[str] = []
        lines.append("=== SCA代码成分分析报告 ===\n")

        for plugin_name, result in results.items():
            status = "[成功]" if result.success else "[失败]"
            lines.append(f"{status} {plugin_name} ({result.analysis_type.value})")

            if result.errors:
                for err in result.errors:
                    lines.append(f"  错误: {err}")

            if result.warnings:
                for warn in result.warnings:
                    lines.append(f"  警告: {warn}")

            if result.success and result.data:
                # 输出关键摘要
                if "summary" in result.data and isinstance(result.data["summary"], dict):
                    for k, v in result.data["summary"].items():
                        lines.append(f"  {k}: {v}")

                if "direct_dependencies" in result.data:
                    deps = result.data["direct_dependencies"]
                    lines.append(f"  直接依赖数: {len(deps)}")

                if "line_statistics" in result.data:
                    ls = result.data["line_statistics"]
                    lines.append(f"  代码行数: {ls.get('code_lines', 0)}")
                    lines.append(f"  总行数: {ls.get('total_lines', 0)}")

            lines.append("")

        return "\n".join(lines)
