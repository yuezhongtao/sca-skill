"""
代码复杂度分析

计算圈复杂度（Cyclomatic Complexity）和基本代码重复检测。
"""

import ast
import re
import os
import hashlib
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Set

from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisType, AnalysisResult

logger = logging.getLogger(__name__)


class ComplexityAnalyzer(AnalysisPlugin):
    """代码复杂度分析插件"""

    def __init__(self):
        super().__init__(
            name="complexity_analyzer",
            analysis_type=AnalysisType.CODE_METRICS,
            description="计算代码圈复杂度和代码重复检测"
        )

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "complexity_threshold": {
                    "type": "integer",
                    "description": "复杂度警告阈值",
                    "default": 10
                },
                "duplication_min_lines": {
                    "type": "integer",
                    "description": "代码重复检测的最小行数",
                    "default": 6
                },
                "ignore_dirs": {
                    "type": "array",
                    "description": "需要忽略的目录名",
                    "default": []
                }
            }
        }

    def analyze(self, project_path: str, config: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        """执行复杂度分析"""

        config = config or {}
        project_path = Path(project_path)
        threshold = config.get("complexity_threshold", 10)
        dup_min_lines = config.get("duplication_min_lines", 6)
        ignore_dirs: Set[str] = set(config.get("ignore_dirs", [
            "__pycache__", ".venv", "venv", "node_modules", ".git",
            "build", "dist", "target", ".gradle"
        ]))

        try:
            # Python圈复杂度
            py_files = self._find_files(project_path, {".py"}, ignore_dirs)
            complexity_results = self._analyze_python_complexity(py_files, project_path)

            # 代码重复检测（所有代码文件）
            code_exts = {".py", ".js", ".ts", ".java", ".jsx", ".tsx"}
            all_code_files = self._find_files(project_path, code_exts, ignore_dirs)
            duplication_results = self._detect_duplication(all_code_files, project_path, dup_min_lines)

            # 高复杂度函数警告
            warnings = []
            high_complexity = [
                f for f in complexity_results
                if f.get("complexity", 0) > threshold
            ]
            for func in high_complexity:
                warnings.append(
                    f"高复杂度: {func['file']}:{func['function']} "
                    f"(复杂度={func['complexity']})"
                )

            result_data = {
                "cyclomatic_complexity": {
                    "functions": complexity_results,
                    "summary": {
                        "total_functions": len(complexity_results),
                        "average_complexity": (
                            round(sum(f["complexity"] for f in complexity_results) / len(complexity_results), 2)
                            if complexity_results else 0
                        ),
                        "max_complexity": max((f["complexity"] for f in complexity_results), default=0),
                        "high_complexity_count": len(high_complexity),
                    }
                },
                "duplication": duplication_results,
            }

            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=True,
                data=result_data,
                warnings=warnings,
                metadata={"threshold": threshold}
            )

        except Exception as e:
            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=False,
                errors=[f"复杂度分析失败: {str(e)}"],
                data={}
            )

    # ─── 文件查找 ──────────────────────────────────────────────────────

    def _find_files(self, project_path: Path, extensions: Set[str],
                    ignore_dirs: Set[str]) -> List[Path]:
        files = []
        for root, dirs, filenames in os.walk(project_path):
            dirs[:] = [d for d in dirs if d not in ignore_dirs]
            for fn in filenames:
                if Path(fn).suffix.lower() in extensions:
                    files.append(Path(root) / fn)
        return files

    # ─── 圈复杂度 ──────────────────────────────────────────────────────

    def _analyze_python_complexity(self, py_files: List[Path],
                                   project_root: Path) -> List[Dict[str, Any]]:
        """计算Python函数的圈复杂度"""

        results: List[Dict[str, Any]] = []

        for file_path in py_files:
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    source = f.read()
                tree = ast.parse(source)
            except Exception:
                continue

            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    cc = self._calculate_cyclomatic_complexity(node)
                    results.append({
                        "file": str(file_path.relative_to(project_root)),
                        "function": node.name,
                        "line": node.lineno,
                        "complexity": cc,
                    })

        return results

    def _calculate_cyclomatic_complexity(self, node: ast.AST) -> int:
        """
        计算单个函数/方法的圈复杂度

        圈复杂度 = 1 + 决策点数量
        决策点：if, elif, for, while, except, and, or, assert, with, 条件表达式
        """
        complexity = 1

        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.IfExp)):
                complexity += 1
            elif isinstance(child, (ast.For, ast.AsyncFor)):
                complexity += 1
            elif isinstance(child, (ast.While,)):
                complexity += 1
            elif isinstance(child, ast.ExceptHandler):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                # and/or 每个额外操作数 +1
                complexity += len(child.values) - 1
            elif isinstance(child, ast.Assert):
                complexity += 1
            elif isinstance(child, (ast.With, ast.AsyncWith)):
                complexity += 1

        return complexity

    # ─── 代码重复检测 ──────────────────────────────────────────────────

    def _detect_duplication(self, code_files: List[Path],
                            project_root: Path,
                            min_lines: int) -> Dict[str, Any]:
        """检测代码重复"""

        # 基于哈希的块重复检测
        block_hashes: Dict[str, List[Dict[str, Any]]] = {}

        for file_path in code_files:
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    lines = f.readlines()
            except Exception:
                continue

            rel_path = str(file_path.relative_to(project_root))

            # 滑动窗口检测
            for i in range(len(lines) - min_lines + 1):
                block = lines[i:i + min_lines]
                # 规范化：去除空行和纯空白行
                normalized = "".join(line.strip() for line in block if line.strip())
                if len(normalized) < 20:  # 跳过太短的块
                    continue

                block_hash = hashlib.md5(normalized.encode()).hexdigest()

                if block_hash not in block_hashes:
                    block_hashes[block_hash] = []

                block_hashes[block_hash].append({
                    "file": rel_path,
                    "start_line": i + 1,
                    "end_line": i + min_lines,
                })

        # 找出重复的块
        duplicates = []
        for block_hash, locations in block_hashes.items():
            if len(locations) > 1:
                duplicates.append({
                    "locations": locations,
                    "count": len(locations),
                })

        # 限制结果数量
        duplicates.sort(key=lambda x: x["count"], reverse=True)
        duplicates = duplicates[:50]

        return {
            "duplicated_blocks": len(duplicates),
            "details": duplicates,
        }
