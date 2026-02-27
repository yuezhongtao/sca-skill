"""
JavaScript代码分析器

使用正则表达式解析统计JavaScript/TypeScript代码中的函数、类、导入导出等结构信息。
"""

import re
import os
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Set

from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisType, AnalysisResult

logger = logging.getLogger(__name__)

# JavaScript/TypeScript 文件扩展名
JS_EXTENSIONS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}


class JavaScriptCodeAnalyzer(AnalysisPlugin):
    """JavaScript/TypeScript代码结构分析插件"""

    def __init__(self):
        super().__init__(
            name="javascript_code_analyzer",
            analysis_type=AnalysisType.CODE_METRICS,
            description="分析JavaScript/TypeScript代码结构：函数、类、导入导出等"
        )

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "ignore_dirs": {
                    "type": "array",
                    "description": "需要忽略的目录名",
                    "default": ["node_modules", "dist", "build", ".next"]
                }
            }
        }

    def analyze(self, project_path: str, config: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        """分析项目中的JavaScript/TypeScript文件"""

        config = config or {}
        project_path = Path(project_path)
        ignore_dirs: Set[str] = set(config.get("ignore_dirs", [
            "node_modules", "dist", "build", ".next", ".nuxt",
            "__pycache__", ".git", ".venv", "coverage"
        ]))

        try:
            js_files = self._find_js_files(project_path, ignore_dirs)

            if not js_files:
                return AnalysisResult(
                    analysis_type=self.analysis_type,
                    plugin_name=self.name,
                    success=True,
                    data={"files": [], "summary": self._empty_summary()},
                    warnings=["未找到JavaScript/TypeScript文件"]
                )

            file_results: List[Dict[str, Any]] = []
            totals = self._empty_summary()

            for js_file in js_files:
                file_analysis = self._analyze_file(js_file, project_path)
                if file_analysis:
                    file_results.append(file_analysis)
                    self._accumulate(totals, file_analysis)

            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=True,
                data={"files": file_results, "summary": totals},
                metadata={"files_analyzed": len(file_results)}
            )

        except Exception as e:
            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=False,
                errors=[f"JavaScript代码分析失败: {str(e)}"],
                data={}
            )

    # ─── 文件查找 ──────────────────────────────────────────────────────

    def _find_js_files(self, project_path: Path, ignore_dirs: Set[str]) -> List[Path]:
        files = []
        for root, dirs, filenames in os.walk(project_path):
            dirs[:] = [d for d in dirs if d not in ignore_dirs]
            for fn in filenames:
                if Path(fn).suffix.lower() in JS_EXTENSIONS:
                    files.append(Path(root) / fn)
        return files

    # ─── 单文件分析 ────────────────────────────────────────────────────

    def _analyze_file(self, file_path: Path, project_root: Path) -> Optional[Dict[str, Any]]:
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
        except Exception:
            return None

        functions = self._extract_functions(content)
        classes = self._extract_classes(content)
        imports = self._extract_imports(content)
        exports = self._extract_exports(content)

        return {
            "path": str(file_path.relative_to(project_root)),
            "functions": functions,
            "classes": classes,
            "imports": imports,
            "exports": exports,
            "function_count": len(functions),
            "class_count": len(classes),
            "import_count": len(imports),
            "export_count": len(exports),
        }

    # ─── 函数提取 ──────────────────────────────────────────────────────

    def _extract_functions(self, content: str) -> List[Dict[str, Any]]:
        """提取函数声明"""
        functions: List[Dict[str, Any]] = []

        # 匹配 function name(...) / async function name(...)
        pattern_func_decl = re.compile(
            r'(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)',
            re.MULTILINE
        )
        for m in pattern_func_decl.finditer(content):
            functions.append({
                "name": m.group(1),
                "params": self._parse_params(m.group(2)),
                "type": "function_declaration",
                "is_async": "async" in content[max(0, m.start() - 10):m.start()],
            })

        # 匹配 const name = (...) => / const name = function(...)
        pattern_arrow = re.compile(
            r'(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?(?:\([^)]*\)|[a-zA-Z_]\w*)\s*=>',
            re.MULTILINE
        )
        for m in pattern_arrow.finditer(content):
            functions.append({
                "name": m.group(1),
                "params": [],
                "type": "arrow_function",
                "is_async": "async" in m.group(0),
            })

        return functions

    # ─── 类提取 ────────────────────────────────────────────────────────

    def _extract_classes(self, content: str) -> List[Dict[str, Any]]:
        """提取类声明"""
        classes: List[Dict[str, Any]] = []

        pattern = re.compile(
            r'(?:export\s+)?(?:default\s+)?class\s+(\w+)(?:\s+extends\s+(\w+))?\s*\{',
            re.MULTILINE
        )
        for m in pattern.finditer(content):
            class_name = m.group(1)
            base_class = m.group(2) or ""

            # 粗略统计方法数量：在类体中匹配方法声明
            class_start = m.end()
            brace_count = 1
            pos = class_start
            while pos < len(content) and brace_count > 0:
                if content[pos] == "{":
                    brace_count += 1
                elif content[pos] == "}":
                    brace_count -= 1
                pos += 1
            class_body = content[class_start:pos]

            method_pattern = re.compile(r'(?:async\s+)?(\w+)\s*\([^)]*\)\s*\{')
            methods = [mm.group(1) for mm in method_pattern.finditer(class_body)]

            classes.append({
                "name": class_name,
                "base": base_class,
                "method_count": len(methods),
                "methods": methods,
            })

        return classes

    # ─── 导入提取 ──────────────────────────────────────────────────────

    def _extract_imports(self, content: str) -> List[Dict[str, Any]]:
        """提取导入声明"""
        imports: List[Dict[str, Any]] = []

        # ES6 import
        pattern_es6 = re.compile(
            r'import\s+(?:(.+?)\s+from\s+)?[\'"]([^\'"]+)[\'"]',
            re.MULTILINE
        )
        for m in pattern_es6.finditer(content):
            imports.append({
                "specifier": (m.group(1) or "").strip(),
                "source": m.group(2),
                "type": "es6",
            })

        # CommonJS require
        pattern_require = re.compile(
            r'(?:const|let|var)\s+(\w+)\s*=\s*require\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\)',
            re.MULTILINE
        )
        for m in pattern_require.finditer(content):
            imports.append({
                "specifier": m.group(1),
                "source": m.group(2),
                "type": "commonjs",
            })

        return imports

    # ─── 导出提取 ──────────────────────────────────────────────────────

    def _extract_exports(self, content: str) -> List[Dict[str, Any]]:
        """提取导出声明"""
        exports: List[Dict[str, Any]] = []

        # export default / export const / export function / export class
        pattern_named = re.compile(
            r'export\s+(?:default\s+)?(?:const|let|var|function|class|async\s+function)\s+(\w+)',
            re.MULTILINE
        )
        for m in pattern_named.finditer(content):
            exports.append({"name": m.group(1), "type": "named"})

        # module.exports
        pattern_cjs = re.compile(r'module\.exports\s*=', re.MULTILINE)
        if pattern_cjs.search(content):
            exports.append({"name": "module.exports", "type": "commonjs"})

        return exports

    # ─── 辅助方法 ──────────────────────────────────────────────────────

    @staticmethod
    def _parse_params(params_str: str) -> List[str]:
        if not params_str.strip():
            return []
        return [p.strip().split(":")[0].strip().split("=")[0].strip()
                for p in params_str.split(",") if p.strip()]

    @staticmethod
    def _empty_summary() -> Dict[str, Any]:
        return {
            "total_files": 0,
            "total_functions": 0,
            "total_classes": 0,
            "total_imports": 0,
            "total_exports": 0,
        }

    @staticmethod
    def _accumulate(totals: Dict[str, Any], file_info: Dict[str, Any]) -> None:
        totals["total_files"] += 1
        totals["total_functions"] += file_info["function_count"]
        totals["total_classes"] += file_info["class_count"]
        totals["total_imports"] += file_info["import_count"]
        totals["total_exports"] += file_info["export_count"]
