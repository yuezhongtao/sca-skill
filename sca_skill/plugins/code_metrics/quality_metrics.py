"""
代码质量指标

计算可维护性指数（Maintainability Index）和文档覆盖率。
"""

import ast
import math
import os
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Set

from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisType, AnalysisResult

logger = logging.getLogger(__name__)


class QualityMetrics(AnalysisPlugin):
    """代码质量指标插件"""

    def __init__(self):
        super().__init__(
            name="quality_metrics",
            analysis_type=AnalysisType.CODE_METRICS,
            description="计算代码可维护性指数和文档覆盖率"
        )

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "ignore_dirs": {
                    "type": "array",
                    "description": "需要忽略的目录名",
                    "default": []
                }
            }
        }

    def analyze(self, project_path: str, config: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        """执行代码质量指标计算"""

        config = config or {}
        project_path = Path(project_path)
        ignore_dirs: Set[str] = set(config.get("ignore_dirs", [
            "__pycache__", ".venv", "venv", "node_modules", ".git",
            "build", "dist", "target", ".gradle"
        ]))

        try:
            py_files = self._find_python_files(project_path, ignore_dirs)

            if not py_files:
                return AnalysisResult(
                    analysis_type=self.analysis_type,
                    plugin_name=self.name,
                    success=True,
                    data={
                        "maintainability": {"files": [], "average": 0},
                        "documentation_coverage": {"files": [], "overall": 0},
                    },
                    warnings=["未找到Python文件"]
                )

            # 可维护性指数
            mi_results = self._calculate_maintainability_index(py_files, project_path)

            # 文档覆盖率
            doc_results = self._calculate_documentation_coverage(py_files, project_path)

            avg_mi = (
                round(sum(f["mi_score"] for f in mi_results) / len(mi_results), 2)
                if mi_results else 0
            )

            total_items = sum(f["total_items"] for f in doc_results)
            documented_items = sum(f["documented_items"] for f in doc_results)
            overall_coverage = (
                round(documented_items / total_items * 100, 2)
                if total_items > 0 else 0
            )

            result_data = {
                "maintainability": {
                    "files": mi_results,
                    "average": avg_mi,
                    "rating": self._mi_rating(avg_mi),
                },
                "documentation_coverage": {
                    "files": doc_results,
                    "overall_percentage": overall_coverage,
                    "total_items": total_items,
                    "documented_items": documented_items,
                },
            }

            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=True,
                data=result_data,
                metadata={"files_analyzed": len(py_files)}
            )

        except Exception as e:
            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=False,
                errors=[f"质量指标计算失败: {str(e)}"],
                data={}
            )

    # ─── 文件查找 ──────────────────────────────────────────────────────

    def _find_python_files(self, project_path: Path, ignore_dirs: Set[str]) -> List[Path]:
        files = []
        for root, dirs, filenames in os.walk(project_path):
            dirs[:] = [d for d in dirs if d not in ignore_dirs]
            for fn in filenames:
                if fn.endswith(".py"):
                    files.append(Path(root) / fn)
        return files

    # ─── 可维护性指数 ──────────────────────────────────────────────────

    def _calculate_maintainability_index(self, py_files: List[Path],
                                          project_root: Path) -> List[Dict[str, Any]]:
        """
        计算可维护性指数 (MI)

        公式 (SEI):
            MI = 171 - 5.2 * ln(HV) - 0.23 * CC - 16.2 * ln(LOC)
        其中:
            HV = Halstead Volume (简化为代码字符数)
            CC = 圈复杂度（函数平均值）
            LOC = 代码行数

        MI 范围 0~171，映射为 0~100 评分
        """
        results: List[Dict[str, Any]] = []

        for file_path in py_files:
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    source = f.read()
                    lines = source.splitlines()

                tree = ast.parse(source)
            except Exception:
                continue

            # LOC: 非空行数
            loc = sum(1 for line in lines if line.strip())
            if loc == 0:
                continue

            # HV: 简化 Halstead Volume ≈ 代码字符数（去空白后）
            hv = max(len(source.replace(" ", "").replace("\n", "").replace("\t", "")), 1)

            # CC: 所有函数的平均圈复杂度
            complexities = []
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    cc = self._cyclomatic_complexity(node)
                    complexities.append(cc)
            avg_cc = sum(complexities) / len(complexities) if complexities else 1

            # MI 计算
            raw_mi = 171 - 5.2 * math.log(hv) - 0.23 * avg_cc - 16.2 * math.log(loc)
            # 映射到 0-100
            mi_score = max(0, min(100, raw_mi * 100 / 171))

            results.append({
                "file": str(file_path.relative_to(project_root)),
                "mi_score": round(mi_score, 2),
                "rating": self._mi_rating(mi_score),
                "loc": loc,
                "avg_complexity": round(avg_cc, 2),
            })

        return results

    def _cyclomatic_complexity(self, node: ast.AST) -> int:
        """计算圈复杂度"""
        cc = 1
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.IfExp)):
                cc += 1
            elif isinstance(child, (ast.For, ast.AsyncFor, ast.While)):
                cc += 1
            elif isinstance(child, ast.ExceptHandler):
                cc += 1
            elif isinstance(child, ast.BoolOp):
                cc += len(child.values) - 1
        return cc

    @staticmethod
    def _mi_rating(score: float) -> str:
        """MI评分评级"""
        if score >= 65:
            return "A"  # 良好可维护性
        elif score >= 35:
            return "B"  # 中等可维护性
        else:
            return "C"  # 低可维护性

    # ─── 文档覆盖率 ────────────────────────────────────────────────────

    def _calculate_documentation_coverage(self, py_files: List[Path],
                                           project_root: Path) -> List[Dict[str, Any]]:
        """计算文档覆盖率"""

        results: List[Dict[str, Any]] = []

        for file_path in py_files:
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    source = f.read()
                tree = ast.parse(source)
            except Exception:
                continue

            total_items = 0
            documented_items = 0

            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    total_items += 1
                    if self._has_docstring(node):
                        documented_items += 1

                elif isinstance(node, ast.ClassDef):
                    total_items += 1
                    if self._has_docstring(node):
                        documented_items += 1

            # 模块级文档
            if tree.body and isinstance(tree.body[0], ast.Expr) and \
               isinstance(tree.body[0].value, ast.Constant) and \
               isinstance(tree.body[0].value.value, str):
                total_items += 1
                documented_items += 1
            else:
                total_items += 1

            coverage = (
                round(documented_items / total_items * 100, 2)
                if total_items > 0 else 0
            )

            results.append({
                "file": str(file_path.relative_to(project_root)),
                "total_items": total_items,
                "documented_items": documented_items,
                "coverage_percentage": coverage,
            })

        return results

    @staticmethod
    def _has_docstring(node) -> bool:
        """检查节点是否有文档字符串"""
        if (node.body and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)):
            return True
        return False
