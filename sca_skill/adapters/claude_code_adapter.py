"""
Claude Code适配器

将SCA分析结果转换为适合Claude Code消费的Markdown / 结构化格式。
"""

from typing import Dict, Any, List

from sca_skill.core.plugin_base import AnalysisResult
from sca_skill.adapters.base_adapter import BaseAdapter


class ClaudeCodeAdapter(BaseAdapter):
    """Claude Code结果适配器"""

    @property
    def tool_name(self) -> str:
        return "claude_code"

    def format_results(self, results: Dict[str, AnalysisResult]) -> Dict[str, Any]:
        """
        将分析结果转换为Claude Code友好的格式。

        Claude Code偏好结构化的Markdown文本和简洁的数据结构。
        """
        formatted: Dict[str, Any] = {
            "tool": self.tool_name,
            "summary": self._build_summary(results),
            "sections": [],
            "markdown": self._build_markdown(results),
        }

        for plugin_name, result in results.items():
            section = self._format_plugin_result(plugin_name, result)
            formatted["sections"].append(section)

        return formatted

    def format_error(self, error: str, details: Dict[str, Any] | None = None) -> Dict[str, Any]:
        return {
            "tool": self.tool_name,
            "error": True,
            "message": error,
            "details": details or {},
            "markdown": f"## ❌ SCA分析错误\n\n{error}",
        }

    # ─── 内部方法 ──────────────────────────────────────────────────────

    def _build_summary(self, results: Dict[str, AnalysisResult]) -> Dict[str, Any]:
        total = len(results)
        successful = sum(1 for r in results.values() if r.success)
        return {
            "total_plugins": total,
            "successful": successful,
            "failed": total - successful,
            "analysis_types": list(set(r.analysis_type.value for r in results.values())),
        }

    def _format_plugin_result(self, plugin_name: str, result: AnalysisResult) -> Dict[str, Any]:
        return {
            "plugin": plugin_name,
            "type": result.analysis_type.value,
            "success": result.success,
            "data": result.data,
            "errors": result.errors,
            "warnings": result.warnings,
        }

    def _build_markdown(self, results: Dict[str, AnalysisResult]) -> str:
        """构建Markdown格式的分析报告"""
        lines: List[str] = []
        lines.append("# SCA代码成分分析报告\n")

        # 概要
        total = len(results)
        successful = sum(1 for r in results.values() if r.success)
        lines.append(f"**分析插件**: {total} 个 | **成功**: {successful} 个\n")

        for plugin_name, result in results.items():
            status = "✅" if result.success else "❌"
            lines.append(f"## {status} {plugin_name}\n")
            lines.append(f"**类型**: {result.analysis_type.value}\n")

            if result.errors:
                lines.append("### 错误\n")
                for err in result.errors:
                    lines.append(f"- {err}")
                lines.append("")

            if result.warnings:
                lines.append("### 警告\n")
                for warn in result.warnings:
                    lines.append(f"- {warn}")
                lines.append("")

            # 根据分析类型格式化数据
            if result.success and result.data:
                lines.append(self._format_data_section(result))

        return "\n".join(lines)

    def _format_data_section(self, result: AnalysisResult) -> str:
        """根据数据类型格式化数据段"""
        data = result.data
        lines: List[str] = ["### 结果\n"]

        # 依赖检测
        if "direct_dependencies" in data:
            deps = data["direct_dependencies"]
            lines.append(f"**发现 {len(deps)} 个直接依赖**\n")
            for dep in deps[:20]:
                lines.append(f"- `{dep.get('name', '?')}` {dep.get('version', '')}")
            if len(deps) > 20:
                lines.append(f"- ... 还有 {len(deps) - 20} 个依赖")
            lines.append("")

        # 代码统计
        if "line_statistics" in data:
            ls = data["line_statistics"]
            lines.append(f"| 指标 | 数值 |")
            lines.append(f"|------|------|")
            lines.append(f"| 总行数 | {ls.get('total_lines', 0)} |")
            lines.append(f"| 代码行 | {ls.get('code_lines', 0)} |")
            lines.append(f"| 空白行 | {ls.get('blank_lines', 0)} |")
            lines.append(f"| 注释行 | {ls.get('comment_lines', 0)} |")
            lines.append("")

        # summary 通用
        if "summary" in data and isinstance(data["summary"], dict):
            summary = data["summary"]
            if summary:
                lines.append("**摘要**\n")
                for key, value in summary.items():
                    lines.append(f"- {key}: {value}")
                lines.append("")

        return "\n".join(lines)
