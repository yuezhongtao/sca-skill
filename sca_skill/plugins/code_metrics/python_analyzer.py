"""
Python代码分析器

使用AST解析统计Python代码中的函数、类、导入等结构信息。
"""

import ast
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Set

from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisType, AnalysisResult

logger = logging.getLogger(__name__)


class PythonCodeAnalyzer(AnalysisPlugin):
    """Python代码结构分析插件"""

    def __init__(self):
        super().__init__(
            name="python_code_analyzer",
            analysis_type=AnalysisType.CODE_METRICS,
            description="分析Python代码结构：函数、类、导入、文档字符串等"
        )

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "ignore_dirs": {
                    "type": "array",
                    "description": "需要忽略的目录名",
                    "default": ["__pycache__", ".venv", "venv", "node_modules"]
                }
            }
        }

    def analyze(self, project_path: str, config: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        """分析项目中的Python文件"""

        config = config or {}
        project_path = Path(project_path)
        ignore_dirs: Set[str] = set(config.get("ignore_dirs", [
            "__pycache__", ".venv", "venv", "node_modules", ".git",
            "build", "dist", ".eggs", ".tox", ".mypy_cache"
        ]))

        try:
            py_files = self._find_python_files(project_path, ignore_dirs)

            if not py_files:
                return AnalysisResult(
                    analysis_type=self.analysis_type,
                    plugin_name=self.name,
                    success=True,
                    data={"files": [], "summary": self._empty_summary()},
                    warnings=["未找到Python文件"]
                )

            # 分析每个文件
            file_results: List[Dict[str, Any]] = []
            totals = self._empty_summary()

            for py_file in py_files:
                file_analysis = self._analyze_file(py_file, project_path)
                if file_analysis:
                    file_results.append(file_analysis)
                    self._accumulate(totals, file_analysis)

            result_data = {
                "files": file_results,
                "summary": totals,
            }

            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=True,
                data=result_data,
                metadata={"files_analyzed": len(file_results)}
            )

        except Exception as e:
            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=False,
                errors=[f"Python代码分析失败: {str(e)}"],
                data={}
            )

    # ─── 文件查找 ──────────────────────────────────────────────────────

    def _find_python_files(self, project_path: Path, ignore_dirs: Set[str]) -> List[Path]:
        """查找所有Python文件"""
        files = []
        for root, dirs, filenames in __import__("os").walk(project_path):
            dirs[:] = [d for d in dirs if d not in ignore_dirs]
            for fn in filenames:
                if fn.endswith(".py"):
                    files.append(Path(root) / fn)
        return files

    # ─── 单文件分析 ────────────────────────────────────────────────────

    def _analyze_file(self, file_path: Path, project_root: Path) -> Optional[Dict[str, Any]]:
        """分析单个Python文件"""
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                source = f.read()
            tree = ast.parse(source, filename=str(file_path))
        except SyntaxError:
            return None
        except Exception:
            return None

        visitor = _PythonASTVisitor()
        visitor.visit(tree)

        return {
            "path": str(file_path.relative_to(project_root)),
            "functions": visitor.functions,
            "classes": visitor.classes,
            "imports": visitor.imports,
            "from_imports": visitor.from_imports,
            "decorators": visitor.decorators,
            "has_docstring": visitor.has_module_docstring,
            "function_count": len(visitor.functions),
            "class_count": len(visitor.classes),
            "import_count": len(visitor.imports) + len(visitor.from_imports),
            "docstring_count": visitor.docstring_count,
        }

    # ─── 汇总 ─────────────────────────────────────────────────────────

    @staticmethod
    def _empty_summary() -> Dict[str, Any]:
        return {
            "total_files": 0,
            "total_functions": 0,
            "total_classes": 0,
            "total_imports": 0,
            "total_docstrings": 0,
            "files_with_docstring": 0,
        }

    @staticmethod
    def _accumulate(totals: Dict[str, Any], file_info: Dict[str, Any]) -> None:
        totals["total_files"] += 1
        totals["total_functions"] += file_info["function_count"]
        totals["total_classes"] += file_info["class_count"]
        totals["total_imports"] += file_info["import_count"]
        totals["total_docstrings"] += file_info["docstring_count"]
        if file_info["has_docstring"]:
            totals["files_with_docstring"] += 1


class _PythonASTVisitor(ast.NodeVisitor):
    """Python AST遍历器，提取代码结构信息"""

    def __init__(self):
        self.functions: List[Dict[str, Any]] = []
        self.classes: List[Dict[str, Any]] = []
        self.imports: List[str] = []
        self.from_imports: List[Dict[str, str]] = []
        self.decorators: List[str] = []
        self.has_module_docstring: bool = False
        self.docstring_count: int = 0
        self._in_class: Optional[str] = None

    def visit_Module(self, node: ast.Module) -> None:
        """检查模块级别文档字符串"""
        if (node.body and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)):
            self.has_module_docstring = True
            self.docstring_count += 1
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._process_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._process_function(node, is_async=True)

    def _process_function(self, node, is_async: bool = False) -> None:
        has_docstring = self._has_docstring(node)
        if has_docstring:
            self.docstring_count += 1

        func_info: Dict[str, Any] = {
            "name": node.name,
            "line": node.lineno,
            "args_count": len(node.args.args),
            "has_docstring": has_docstring,
            "is_async": is_async,
            "decorators": [self._decorator_name(d) for d in node.decorator_list],
            "class": self._in_class,
        }
        self.functions.append(func_info)

        for d in node.decorator_list:
            self.decorators.append(self._decorator_name(d))

        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        has_docstring = self._has_docstring(node)
        if has_docstring:
            self.docstring_count += 1

        bases = []
        for base in node.bases:
            if isinstance(base, ast.Name):
                bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                bases.append(ast.dump(base))

        class_info: Dict[str, Any] = {
            "name": node.name,
            "line": node.lineno,
            "bases": bases,
            "has_docstring": has_docstring,
            "decorators": [self._decorator_name(d) for d in node.decorator_list],
            "method_count": sum(
                1 for child in node.body
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
            ),
        }
        self.classes.append(class_info)

        prev_class = self._in_class
        self._in_class = node.name
        self.generic_visit(node)
        self._in_class = prev_class

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self.imports.append(alias.name)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module = node.module or ""
        for alias in node.names:
            self.from_imports.append({
                "module": module,
                "name": alias.name,
            })

    # ─── 辅助方法 ──────────────────────────────────────────────────────

    @staticmethod
    def _has_docstring(node) -> bool:
        if (node.body and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)):
            return True
        return False

    @staticmethod
    def _decorator_name(node) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            return f"{ast.dump(node)}"
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                return node.func.id
            if isinstance(node.func, ast.Attribute):
                return ast.dump(node.func)
        return ""
