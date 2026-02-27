"""
Java代码分析器

使用正则表达式解析统计Java代码中的方法、类、包、导入等结构信息。
"""

import re
import os
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Set

from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisType, AnalysisResult

logger = logging.getLogger(__name__)


class JavaCodeAnalyzer(AnalysisPlugin):
    """Java代码结构分析插件"""

    def __init__(self):
        super().__init__(
            name="java_code_analyzer",
            analysis_type=AnalysisType.CODE_METRICS,
            description="分析Java代码结构：方法、类、包、导入等"
        )

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "ignore_dirs": {
                    "type": "array",
                    "description": "需要忽略的目录名",
                    "default": ["target", "build", ".gradle", ".idea"]
                }
            }
        }

    def analyze(self, project_path: str, config: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        """分析项目中的Java文件"""

        config = config or {}
        project_path = Path(project_path)
        ignore_dirs: Set[str] = set(config.get("ignore_dirs", [
            "target", "build", ".gradle", ".idea", ".git",
            "node_modules", "__pycache__", ".settings", "bin"
        ]))

        try:
            java_files = self._find_java_files(project_path, ignore_dirs)

            if not java_files:
                return AnalysisResult(
                    analysis_type=self.analysis_type,
                    plugin_name=self.name,
                    success=True,
                    data={"files": [], "summary": self._empty_summary()},
                    warnings=["未找到Java文件"]
                )

            file_results: List[Dict[str, Any]] = []
            totals = self._empty_summary()
            all_packages: Set[str] = set()

            for java_file in java_files:
                file_analysis = self._analyze_file(java_file, project_path)
                if file_analysis:
                    file_results.append(file_analysis)
                    self._accumulate(totals, file_analysis)
                    if file_analysis.get("package"):
                        all_packages.add(file_analysis["package"])

            totals["total_packages"] = len(all_packages)
            totals["packages"] = sorted(all_packages)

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
                errors=[f"Java代码分析失败: {str(e)}"],
                data={}
            )

    # ─── 文件查找 ──────────────────────────────────────────────────────

    def _find_java_files(self, project_path: Path, ignore_dirs: Set[str]) -> List[Path]:
        files = []
        for root, dirs, filenames in os.walk(project_path):
            dirs[:] = [d for d in dirs if d not in ignore_dirs]
            for fn in filenames:
                if fn.endswith(".java"):
                    files.append(Path(root) / fn)
        return files

    # ─── 单文件分析 ────────────────────────────────────────────────────

    def _analyze_file(self, file_path: Path, project_root: Path) -> Optional[Dict[str, Any]]:
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
        except Exception:
            return None

        package = self._extract_package(content)
        imports = self._extract_imports(content)
        classes = self._extract_classes(content)
        methods = self._extract_methods(content)
        interfaces = self._extract_interfaces(content)
        enums = self._extract_enums(content)
        annotations_used = self._extract_annotations(content)

        return {
            "path": str(file_path.relative_to(project_root)),
            "package": package,
            "imports": imports,
            "classes": classes,
            "methods": methods,
            "interfaces": interfaces,
            "enums": enums,
            "annotations": annotations_used,
            "class_count": len(classes),
            "method_count": len(methods),
            "import_count": len(imports),
            "interface_count": len(interfaces),
            "enum_count": len(enums),
        }

    # ─── 提取方法 ──────────────────────────────────────────────────────

    def _extract_package(self, content: str) -> str:
        m = re.search(r'^\s*package\s+([\w.]+)\s*;', content, re.MULTILINE)
        return m.group(1) if m else ""

    def _extract_imports(self, content: str) -> List[Dict[str, Any]]:
        imports: List[Dict[str, Any]] = []
        pattern = re.compile(r'^\s*import\s+(static\s+)?([\w.*]+)\s*;', re.MULTILINE)
        for m in pattern.finditer(content):
            imports.append({
                "name": m.group(2),
                "is_static": bool(m.group(1)),
            })
        return imports

    def _extract_classes(self, content: str) -> List[Dict[str, Any]]:
        classes: List[Dict[str, Any]] = []
        pattern = re.compile(
            r'(?:(?:public|protected|private|abstract|final|static)\s+)*'
            r'class\s+(\w+)'
            r'(?:\s+extends\s+(\w+))?'
            r'(?:\s+implements\s+([\w\s,]+))?\s*\{',
            re.MULTILINE
        )
        for m in pattern.finditer(content):
            name = m.group(1)
            extends = m.group(2) or ""
            implements_str = m.group(3) or ""
            implements = [i.strip() for i in implements_str.split(",") if i.strip()]

            classes.append({
                "name": name,
                "extends": extends,
                "implements": implements,
            })
        return classes

    def _extract_methods(self, content: str) -> List[Dict[str, Any]]:
        methods: List[Dict[str, Any]] = []
        # 匹配方法声明：修饰符 返回类型 方法名(参数)
        pattern = re.compile(
            r'(?:(?:public|protected|private|static|final|abstract|synchronized|native)\s+)*'
            r'(?:[\w<>\[\],\s]+)\s+'  # 返回类型
            r'(\w+)\s*'               # 方法名
            r'\(([^)]*)\)\s*'         # 参数
            r'(?:throws\s+[\w\s,]+)?' # throws声明
            r'\s*\{',
            re.MULTILINE
        )
        for m in pattern.finditer(content):
            method_name = m.group(1)
            # 排除常见的关键字误匹配
            if method_name in ("if", "for", "while", "switch", "catch", "class", "new", "return"):
                continue
            params_str = m.group(2).strip()
            param_count = len([p for p in params_str.split(",") if p.strip()]) if params_str else 0

            methods.append({
                "name": method_name,
                "param_count": param_count,
            })
        return methods

    def _extract_interfaces(self, content: str) -> List[Dict[str, Any]]:
        interfaces: List[Dict[str, Any]] = []
        pattern = re.compile(
            r'(?:(?:public|protected|private)\s+)?interface\s+(\w+)'
            r'(?:\s+extends\s+([\w\s,]+))?\s*\{',
            re.MULTILINE
        )
        for m in pattern.finditer(content):
            name = m.group(1)
            extends_str = m.group(2) or ""
            extends = [e.strip() for e in extends_str.split(",") if e.strip()]
            interfaces.append({"name": name, "extends": extends})
        return interfaces

    def _extract_enums(self, content: str) -> List[Dict[str, Any]]:
        enums: List[Dict[str, Any]] = []
        pattern = re.compile(
            r'(?:(?:public|protected|private)\s+)?enum\s+(\w+)\s*\{',
            re.MULTILINE
        )
        for m in pattern.finditer(content):
            enums.append({"name": m.group(1)})
        return enums

    def _extract_annotations(self, content: str) -> List[str]:
        annotations: List[str] = []
        pattern = re.compile(r'@(\w+)')
        seen: Set[str] = set()
        for m in pattern.finditer(content):
            ann = m.group(1)
            if ann not in seen:
                seen.add(ann)
                annotations.append(ann)
        return annotations

    # ─── 汇总 ─────────────────────────────────────────────────────────

    @staticmethod
    def _empty_summary() -> Dict[str, Any]:
        return {
            "total_files": 0,
            "total_classes": 0,
            "total_methods": 0,
            "total_imports": 0,
            "total_interfaces": 0,
            "total_enums": 0,
            "total_packages": 0,
            "packages": [],
        }

    @staticmethod
    def _accumulate(totals: Dict[str, Any], file_info: Dict[str, Any]) -> None:
        totals["total_files"] += 1
        totals["total_classes"] += file_info["class_count"]
        totals["total_methods"] += file_info["method_count"]
        totals["total_imports"] += file_info["import_count"]
        totals["total_interfaces"] += file_info["interface_count"]
        totals["total_enums"] += file_info["enum_count"]
