"""
基础代码统计

统计项目中的代码行数、文件数、目录结构等基础指标。
"""

import os
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Set

from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisType, AnalysisResult

logger = logging.getLogger(__name__)

# 常见的需要忽略的目录
DEFAULT_IGNORE_DIRS: Set[str] = {
    ".git", ".svn", ".hg", "__pycache__", ".mypy_cache", ".pytest_cache",
    "node_modules", ".venv", "venv", "env", ".env",
    "build", "dist", ".tox", ".eggs", ".idea", ".vscode",
    "target", ".gradle", ".next", ".nuxt",
}

# 常见编程语言文件扩展名 -> 语言名
LANGUAGE_EXTENSIONS: Dict[str, str] = {
    ".py": "Python",
    ".js": "JavaScript",
    ".ts": "TypeScript",
    ".jsx": "JavaScript (JSX)",
    ".tsx": "TypeScript (TSX)",
    ".java": "Java",
    ".kt": "Kotlin",
    ".scala": "Scala",
    ".c": "C",
    ".cpp": "C++",
    ".cc": "C++",
    ".h": "C/C++ Header",
    ".hpp": "C++ Header",
    ".cs": "C#",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".php": "PHP",
    ".swift": "Swift",
    ".m": "Objective-C",
    ".r": "R",
    ".R": "R",
    ".lua": "Lua",
    ".sh": "Shell",
    ".bash": "Shell",
    ".zsh": "Shell",
    ".pl": "Perl",
    ".sql": "SQL",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".less": "LESS",
    ".xml": "XML",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".md": "Markdown",
    ".rst": "reStructuredText",
}


class BasicCodeStats(AnalysisPlugin):
    """基础代码统计插件"""

    def __init__(self):
        super().__init__(
            name="basic_code_stats",
            analysis_type=AnalysisType.CODE_METRICS,
            description="统计项目代码行数、文件数、目录结构等基础指标"
        )

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "ignore_dirs": {
                    "type": "array",
                    "description": "额外需要忽略的目录名",
                    "default": []
                },
                "max_depth": {
                    "type": "integer",
                    "description": "最大扫描深度，0表示不限制",
                    "default": 0
                },
            }
        }

    def analyze(self, project_path: str, config: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        """执行基础代码统计"""

        config = config or {}
        project_path = Path(project_path)

        try:
            ignore_dirs = DEFAULT_IGNORE_DIRS | set(config.get("ignore_dirs", []))
            max_depth = config.get("max_depth", 0)

            file_stats = self._scan_files(project_path, ignore_dirs, max_depth)
            line_stats = self._count_lines(file_stats["files"])
            dir_stats = self._analyze_directory_structure(project_path, ignore_dirs)

            result_data = {
                "file_statistics": file_stats["summary"],
                "line_statistics": line_stats,
                "language_breakdown": file_stats["languages"],
                "directory_structure": dir_stats,
                "files_by_extension": file_stats["extensions"],
            }

            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=True,
                data=result_data,
                metadata={
                    "scanned_path": str(project_path),
                    "ignored_dirs": list(ignore_dirs),
                }
            )

        except Exception as e:
            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=False,
                errors=[f"代码统计失败: {str(e)}"],
                data={}
            )

    # ─── 文件扫描 ──────────────────────────────────────────────────────

    def _scan_files(self, project_path: Path, ignore_dirs: Set[str],
                    max_depth: int) -> Dict[str, Any]:
        """扫描项目中的所有代码文件"""

        files: List[Dict[str, Any]] = []
        extensions: Dict[str, int] = {}
        languages: Dict[str, Dict[str, int]] = {}

        for root, dirs, filenames in os.walk(project_path):
            # 过滤忽略目录
            dirs[:] = [d for d in dirs if d not in ignore_dirs]

            # 深度检查
            rel_root = Path(root).relative_to(project_path)
            depth = len(rel_root.parts)
            if max_depth > 0 and depth > max_depth:
                dirs.clear()
                continue

            for filename in filenames:
                file_path = Path(root) / filename
                ext = file_path.suffix.lower()

                try:
                    file_size = file_path.stat().st_size
                except OSError:
                    continue

                file_info = {
                    "path": str(file_path.relative_to(project_path)),
                    "extension": ext,
                    "size": file_size,
                }
                files.append(file_info)

                # 统计扩展名
                extensions[ext] = extensions.get(ext, 0) + 1

                # 统计语言
                lang = LANGUAGE_EXTENSIONS.get(ext)
                if lang:
                    if lang not in languages:
                        languages[lang] = {"files": 0, "bytes": 0}
                    languages[lang]["files"] += 1
                    languages[lang]["bytes"] += file_size

        summary = {
            "total_files": len(files),
            "total_size_bytes": sum(f["size"] for f in files),
            "unique_extensions": len(extensions),
            "languages_detected": len(languages),
        }

        return {
            "files": files,
            "summary": summary,
            "extensions": extensions,
            "languages": languages,
        }

    # ─── 行数统计 ──────────────────────────────────────────────────────

    def _count_lines(self, files: List[Dict[str, Any]]) -> Dict[str, Any]:
        """统计代码行数"""

        total_lines = 0
        code_lines = 0
        blank_lines = 0
        comment_lines = 0
        language_lines: Dict[str, Dict[str, int]] = {}

        for file_info in files:
            ext = file_info["extension"]
            lang = LANGUAGE_EXTENSIONS.get(ext)
            if not lang:
                continue

            try:
                file_path = file_info["path"]
                lines = self._count_file_lines(Path(file_path), ext)

                total_lines += lines["total"]
                code_lines += lines["code"]
                blank_lines += lines["blank"]
                comment_lines += lines["comment"]

                if lang not in language_lines:
                    language_lines[lang] = {"total": 0, "code": 0, "blank": 0, "comment": 0}
                language_lines[lang]["total"] += lines["total"]
                language_lines[lang]["code"] += lines["code"]
                language_lines[lang]["blank"] += lines["blank"]
                language_lines[lang]["comment"] += lines["comment"]

            except Exception:
                continue

        return {
            "total_lines": total_lines,
            "code_lines": code_lines,
            "blank_lines": blank_lines,
            "comment_lines": comment_lines,
            "by_language": language_lines,
        }

    def _count_file_lines(self, file_path: Path, ext: str) -> Dict[str, int]:
        """统计单个文件的行数"""

        total = 0
        code = 0
        blank = 0
        comment = 0

        # 根据扩展名确定注释模式
        single_line_comment = self._get_comment_prefix(ext)
        in_block_comment = False
        block_start, block_end = self._get_block_comment_markers(ext)

        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    total += 1
                    stripped = line.strip()

                    if not stripped:
                        blank += 1
                        continue

                    # 块注释处理
                    if block_start and block_end:
                        if in_block_comment:
                            comment += 1
                            if block_end in stripped:
                                in_block_comment = False
                            continue
                        if block_start in stripped:
                            comment += 1
                            if block_end not in stripped or stripped.index(block_end) <= stripped.index(block_start):
                                in_block_comment = True
                            continue

                    # 单行注释
                    if single_line_comment and stripped.startswith(single_line_comment):
                        comment += 1
                        continue

                    code += 1

        except Exception:
            pass

        return {"total": total, "code": code, "blank": blank, "comment": comment}

    def _get_comment_prefix(self, ext: str) -> str:
        """获取单行注释前缀"""
        mapping = {
            ".py": "#", ".rb": "#", ".sh": "#", ".bash": "#", ".zsh": "#",
            ".pl": "#", ".r": "#", ".R": "#", ".yaml": "#", ".yml": "#", ".toml": "#",
            ".js": "//", ".ts": "//", ".jsx": "//", ".tsx": "//",
            ".java": "//", ".kt": "//", ".scala": "//",
            ".c": "//", ".cpp": "//", ".cc": "//", ".h": "//", ".hpp": "//",
            ".cs": "//", ".go": "//", ".rs": "//", ".swift": "//",
            ".php": "//", ".m": "//",
            ".sql": "--", ".lua": "--",
        }
        return mapping.get(ext, "")

    def _get_block_comment_markers(self, ext: str) -> tuple:
        """获取块注释标记"""
        c_style = ("/*", "*/")
        mapping = {
            ".py": ('"""', '"""'),
            ".js": c_style, ".ts": c_style, ".jsx": c_style, ".tsx": c_style,
            ".java": c_style, ".kt": c_style, ".scala": c_style,
            ".c": c_style, ".cpp": c_style, ".cc": c_style, ".h": c_style, ".hpp": c_style,
            ".cs": c_style, ".go": c_style, ".rs": c_style, ".swift": c_style,
            ".php": c_style, ".css": c_style, ".scss": c_style, ".less": c_style,
            ".html": ("<!--", "-->"), ".xml": ("<!--", "-->"),
            ".lua": ("--[[", "]]"),
        }
        return mapping.get(ext, ("", ""))

    # ─── 目录结构分析 ──────────────────────────────────────────────────

    def _analyze_directory_structure(self, project_path: Path,
                                     ignore_dirs: Set[str]) -> Dict[str, Any]:
        """分析目录结构"""

        dir_count = 0
        max_depth = 0
        dir_file_counts: Dict[str, int] = {}

        for root, dirs, filenames in os.walk(project_path):
            dirs[:] = [d for d in dirs if d not in ignore_dirs]

            rel_root = str(Path(root).relative_to(project_path))
            depth = len(Path(rel_root).parts) if rel_root != "." else 0

            dir_count += 1
            if depth > max_depth:
                max_depth = depth

            dir_file_counts[rel_root] = len(filenames)

        # 找出文件最多的前10个目录
        top_dirs = sorted(dir_file_counts.items(), key=lambda x: x[1], reverse=True)[:10]

        return {
            "total_directories": dir_count,
            "max_depth": max_depth,
            "top_directories_by_file_count": [
                {"directory": d, "file_count": c} for d, c in top_dirs
            ],
        }
