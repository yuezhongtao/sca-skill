"""
Java依赖检测器

检测Java项目中的依赖关系，支持Maven（pom.xml）和Gradle（build.gradle）。
"""

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Any, Optional

from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisType, AnalysisResult


class JavaDependencyDetector(AnalysisPlugin):
    """Java依赖检测插件"""

    def __init__(self):
        super().__init__(
            name="java_dependency_detector",
            analysis_type=AnalysisType.DEPENDENCY_DETECTION,
            description="检测Java项目中的依赖关系（Maven/Gradle）"
        )

    def get_config_schema(self) -> Dict[str, Any]:
        """获取配置模式"""
        return {
            "type": "object",
            "properties": {
                "include_test_deps": {
                    "type": "boolean",
                    "description": "是否包含测试依赖",
                    "default": False
                },
                "include_provided_deps": {
                    "type": "boolean",
                    "description": "是否包含provided范围依赖",
                    "default": False
                },
                "strict_mode": {
                    "type": "boolean",
                    "description": "严格模式，遇到错误时停止处理",
                    "default": False
                }
            }
        }

    def analyze(self, project_path: str, config: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        """分析Java项目依赖"""

        config = config or {}
        project_path = Path(project_path)

        try:
            # 检测依赖文件
            dependency_files = self._detect_dependency_files(project_path)

            if not dependency_files:
                return AnalysisResult(
                    analysis_type=self.analysis_type,
                    plugin_name=self.name,
                    success=True,
                    data={
                        "direct_dependencies": [],
                        "transitive_dependencies": [],
                        "dependency_files": [],
                        "build_tool": "unknown",
                        "summary": {
                            "total_dependencies": 0,
                            "files_found": 0
                        }
                    },
                    warnings=["未找到Java依赖文件"]
                )

            # 解析依赖文件
            dependencies = []
            build_tool = "unknown"

            for file_path in dependency_files:
                file_deps, bt = self._parse_dependency_file(file_path, config)
                dependencies.extend(file_deps)
                if bt != "unknown":
                    build_tool = bt

            # 去重依赖
            unique_deps = self._deduplicate_dependencies(dependencies)

            # 构建结果
            result_data = {
                "direct_dependencies": unique_deps,
                "transitive_dependencies": [],  # TODO: 实现传递依赖解析
                "dependency_files": [str(f) for f in dependency_files],
                "build_tool": build_tool,
                "summary": {
                    "total_dependencies": len(unique_deps),
                    "files_found": len(dependency_files),
                    "file_types": list(set(f.name for f in dependency_files))
                }
            }

            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=True,
                data=result_data,
                metadata={
                    "files_processed": len(dependency_files),
                    "dependencies_found": len(unique_deps),
                    "build_tool": build_tool
                }
            )

        except Exception as e:
            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=False,
                errors=[f"依赖分析失败: {str(e)}"],
                data={}
            )

    def _detect_dependency_files(self, project_path: Path) -> List[Path]:
        """检测依赖文件"""

        files = []

        # 检查常见的Java依赖文件
        possible_files = [
            "pom.xml",
            "build.gradle",
            "build.gradle.kts",
            "settings.gradle",
            "settings.gradle.kts",
        ]

        for filename in possible_files:
            file_path = project_path / filename
            if file_path.exists():
                files.append(file_path)

        return files

    def _parse_dependency_file(self, file_path: Path, config: Dict[str, Any]) -> tuple[List[Dict[str, Any]], str]:
        """解析依赖文件"""

        if file_path.name == "pom.xml":
            return self._parse_pom_xml(file_path, config), "maven"
        elif file_path.name in ("build.gradle", "build.gradle.kts"):
            return self._parse_build_gradle(file_path, config), "gradle"
        else:
            return [], "unknown"

    # ─── Maven pom.xml 解析 ────────────────────────────────────────────

    def _parse_pom_xml(self, file_path: Path, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析pom.xml文件"""

        dependencies = []

        try:
            tree = ET.parse(file_path)
            root = tree.getroot()

            # 处理Maven命名空间
            ns = ""
            if root.tag.startswith("{"):
                ns = root.tag.split("}")[0] + "}"

            # 解析properties用于变量替换
            properties = self._parse_maven_properties(root, ns)

            # 解析dependencyManagement中的版本管理
            managed_versions = self._parse_dependency_management(root, ns, properties)

            # 解析dependencies
            deps_element = root.find(f"{ns}dependencies")
            if deps_element is not None:
                for dep_element in deps_element.findall(f"{ns}dependency"):
                    dep_info = self._parse_maven_dependency(dep_element, ns, properties, managed_versions)
                    if dep_info and self._should_include_dependency(dep_info, config):
                        dependencies.append(dep_info)

        except Exception as e:
            if config.get("strict_mode", False):
                raise

        return dependencies

    def _parse_maven_properties(self, root: ET.Element, ns: str) -> Dict[str, str]:
        """解析Maven properties"""

        properties = {}
        props_element = root.find(f"{ns}properties")
        if props_element is not None:
            for prop in props_element:
                tag = prop.tag.replace(ns, "") if ns else prop.tag
                properties[tag] = prop.text or ""
        return properties

    def _parse_dependency_management(self, root: ET.Element, ns: str,
                                     properties: Dict[str, str]) -> Dict[str, str]:
        """解析dependencyManagement中的版本管理"""

        managed_versions: Dict[str, str] = {}
        dm_element = root.find(f"{ns}dependencyManagement")
        if dm_element is not None:
            deps_element = dm_element.find(f"{ns}dependencies")
            if deps_element is not None:
                for dep_element in deps_element.findall(f"{ns}dependency"):
                    group_id = self._get_element_text(dep_element, f"{ns}groupId")
                    artifact_id = self._get_element_text(dep_element, f"{ns}artifactId")
                    version = self._get_element_text(dep_element, f"{ns}version")
                    if group_id and artifact_id and version:
                        version = self._resolve_property(version, properties)
                        key = f"{group_id}:{artifact_id}"
                        managed_versions[key] = version
        return managed_versions

    def _parse_maven_dependency(self, dep_element: ET.Element, ns: str,
                                properties: Dict[str, str],
                                managed_versions: Dict[str, str]) -> Optional[Dict[str, Any]]:
        """解析单个Maven依赖"""

        group_id = self._get_element_text(dep_element, f"{ns}groupId")
        artifact_id = self._get_element_text(dep_element, f"{ns}artifactId")
        version = self._get_element_text(dep_element, f"{ns}version")
        scope = self._get_element_text(dep_element, f"{ns}scope") or "compile"
        optional = self._get_element_text(dep_element, f"{ns}optional") == "true"

        if not group_id or not artifact_id:
            return None

        # 变量替换
        group_id = self._resolve_property(group_id, properties)
        artifact_id = self._resolve_property(artifact_id, properties)
        if version:
            version = self._resolve_property(version, properties)
        else:
            # 从dependencyManagement获取版本
            key = f"{group_id}:{artifact_id}"
            version = managed_versions.get(key, "managed")

        return {
            "name": f"{group_id}:{artifact_id}",
            "group_id": group_id,
            "artifact_id": artifact_id,
            "version": version,
            "scope": scope,
            "optional": optional,
            "type": scope,
            "specifier": f"{group_id}:{artifact_id}:{version}"
        }

    def _resolve_property(self, value: str, properties: Dict[str, str]) -> str:
        """解析Maven属性变量 ${...}"""

        pattern = r"\$\{([^}]+)\}"
        def replacer(match: re.Match) -> str:
            prop_name = match.group(1)
            return properties.get(prop_name, match.group(0))

        return re.sub(pattern, replacer, value)

    def _get_element_text(self, parent: ET.Element, tag: str) -> Optional[str]:
        """安全获取元素文本"""
        element = parent.find(tag)
        if element is not None and element.text:
            return element.text.strip()
        return None

    # ─── Gradle build.gradle 解析 ──────────────────────────────────────

    def _parse_build_gradle(self, file_path: Path, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析build.gradle / build.gradle.kts文件"""

        dependencies = []

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

            # 匹配常见的Gradle依赖声明
            # 格式1: implementation 'group:artifact:version'
            # 格式2: implementation "group:artifact:version"
            # 格式3: implementation group: 'group', name: 'artifact', version: 'version'
            # Kotlin DSL: implementation("group:artifact:version")

            # 定义Gradle scope配置名
            scopes = [
                "implementation", "api", "compile", "compileOnly",
                "runtimeOnly", "runtime",
                "testImplementation", "testCompile", "testRuntimeOnly", "testRuntime",
                "annotationProcessor", "kapt",
                "provided",
            ]

            for scope in scopes:
                # 格式1/2: scope 'group:artifact:version' 或 scope "group:artifact:version"
                pattern1 = rf'{scope}\s*[\(]?\s*[\'"]([^\'":]+):([^\'":]+):([^\'"]+)[\'"][\)]?'
                for match in re.finditer(pattern1, content):
                    group_id, artifact_id, version = match.group(1), match.group(2), match.group(3)
                    dep_info = {
                        "name": f"{group_id}:{artifact_id}",
                        "group_id": group_id,
                        "artifact_id": artifact_id,
                        "version": version.strip(),
                        "scope": self._normalize_gradle_scope(scope),
                        "optional": False,
                        "type": self._normalize_gradle_scope(scope),
                        "specifier": f"{group_id}:{artifact_id}:{version.strip()}"
                    }
                    if self._should_include_dependency(dep_info, config):
                        dependencies.append(dep_info)

                # 格式3: scope group: 'xxx', name: 'xxx', version: 'xxx'
                pattern2 = (
                    rf"{scope}\s+group\s*:\s*['\"]([^'\"]+)['\"]\s*,"
                    rf"\s*name\s*:\s*['\"]([^'\"]+)['\"]\s*,"
                    rf"\s*version\s*:\s*['\"]([^'\"]+)['\"]"
                )
                for match in re.finditer(pattern2, content):
                    group_id, artifact_id, version = match.group(1), match.group(2), match.group(3)
                    dep_info = {
                        "name": f"{group_id}:{artifact_id}",
                        "group_id": group_id,
                        "artifact_id": artifact_id,
                        "version": version.strip(),
                        "scope": self._normalize_gradle_scope(scope),
                        "optional": False,
                        "type": self._normalize_gradle_scope(scope),
                        "specifier": f"{group_id}:{artifact_id}:{version.strip()}"
                    }
                    if self._should_include_dependency(dep_info, config):
                        dependencies.append(dep_info)

        except Exception as e:
            if config.get("strict_mode", False):
                raise

        return dependencies

    def _normalize_gradle_scope(self, scope: str) -> str:
        """标准化Gradle scope名称"""

        scope_mapping = {
            "implementation": "compile",
            "api": "compile",
            "compile": "compile",
            "compileOnly": "provided",
            "runtimeOnly": "runtime",
            "runtime": "runtime",
            "testImplementation": "test",
            "testCompile": "test",
            "testRuntimeOnly": "test",
            "testRuntime": "test",
            "annotationProcessor": "compile",
            "kapt": "compile",
            "provided": "provided",
        }
        return scope_mapping.get(scope, scope)

    # ─── 通用辅助方法 ──────────────────────────────────────────────────

    def _should_include_dependency(self, dep_info: Dict[str, Any], config: Dict[str, Any]) -> bool:
        """根据配置决定是否包含该依赖"""

        scope = dep_info.get("scope", "compile")

        if scope == "test" and not config.get("include_test_deps", False):
            return False
        if scope == "provided" and not config.get("include_provided_deps", False):
            return False

        return True

    def _deduplicate_dependencies(self, dependencies: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """去重依赖项"""

        seen = set()
        unique_deps = []

        for dep in dependencies:
            key = dep["name"]
            if key not in seen:
                seen.add(key)
                unique_deps.append(dep)

        return unique_deps
