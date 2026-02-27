"""
JavaScript依赖检测器

检测JavaScript/Node.js项目中的依赖关系，支持多种包管理器。
"""

import json
import re
from pathlib import Path
from typing import Dict, List, Any, Optional

from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisType, AnalysisResult


class JavaScriptDependencyDetector(AnalysisPlugin):
    """JavaScript依赖检测插件"""
    
    def __init__(self):
        super().__init__(
            name="javascript_dependency_detector",
            analysis_type=AnalysisType.DEPENDENCY_DETECTION,
            description="检测JavaScript/Node.js项目中的依赖关系"
        )
    
    def get_config_schema(self) -> Dict[str, Any]:
        """获取配置模式"""
        return {
            "type": "object",
            "properties": {
                "include_dev_deps": {
                    "type": "boolean",
                    "description": "是否包含开发依赖",
                    "default": False
                },
                "include_peer_deps": {
                    "type": "boolean",
                    "description": "是否包含对等依赖",
                    "default": False
                },
                "include_optional_deps": {
                    "type": "boolean",
                    "description": "是否包含可选依赖",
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
        """分析JavaScript项目依赖"""
        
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
                        "package_manager": "unknown",
                        "summary": {
                            "total_dependencies": 0,
                            "files_found": 0
                        }
                    },
                    warnings=["未找到JavaScript依赖文件"]
                )
            
            # 解析依赖文件
            dependencies = []
            package_manager = "unknown"
            
            for file_path in dependency_files:
                file_deps, pm = self._parse_dependency_file(file_path, config)
                dependencies.extend(file_deps)
                if pm != "unknown":
                    package_manager = pm
            
            # 去重依赖
            unique_deps = self._deduplicate_dependencies(dependencies)
            
            # 构建结果
            result_data = {
                "direct_dependencies": unique_deps,
                "transitive_dependencies": [],  # TODO: 实现传递依赖解析
                "dependency_files": [str(f) for f in dependency_files],
                "package_manager": package_manager,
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
                    "package_manager": package_manager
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
        
        # 检查常见的JavaScript依赖文件
        possible_files = [
            "package.json",
            "package-lock.json",
            "yarn.lock",
            "pnpm-lock.yaml",
            "bower.json"
        ]
        
        for filename in possible_files:
            file_path = project_path / filename
            if file_path.exists():
                files.append(file_path)
        
        return files
    
    def _parse_dependency_file(self, file_path: Path, config: Dict[str, Any]) -> tuple[List[Dict[str, Any]], str]:
        """解析依赖文件"""
        
        if file_path.name == "package.json":
            return self._parse_package_json(file_path, config), "npm"
        elif file_path.name == "package-lock.json":
            return self._parse_package_lock_json(file_path, config), "npm"
        elif file_path.name == "yarn.lock":
            return self._parse_yarn_lock(file_path, config), "yarn"
        elif file_path.name == "pnpm-lock.yaml":
            return self._parse_pnpm_lock(file_path, config), "pnpm"
        elif file_path.name == "bower.json":
            return self._parse_bower_json(file_path, config), "bower"
        else:
            return [], "unknown"
    
    def _parse_package_json(self, file_path: Path, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析package.json文件"""
        
        dependencies = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 解析dependencies
            if "dependencies" in data:
                for name, version in data["dependencies"].items():
                    dependencies.append({
                        "name": name,
                        "version": version,
                        "type": "production",
                        "specifier": f"{name}@{version}"
                    })
            
            # 解析devDependencies
            include_dev = config.get("include_dev_deps", False)
            if include_dev and "devDependencies" in data:
                for name, version in data["devDependencies"].items():
                    dependencies.append({
                        "name": name,
                        "version": version,
                        "type": "development",
                        "specifier": f"{name}@{version}"
                    })
            
            # 解析peerDependencies
            include_peer = config.get("include_peer_deps", False)
            if include_peer and "peerDependencies" in data:
                for name, version in data["peerDependencies"].items():
                    dependencies.append({
                        "name": name,
                        "version": version,
                        "type": "peer",
                        "specifier": f"{name}@{version}"
                    })
            
            # 解析optionalDependencies
            include_optional = config.get("include_optional_deps", False)
            if include_optional and "optionalDependencies" in data:
                for name, version in data["optionalDependencies"].items():
                    dependencies.append({
                        "name": name,
                        "version": version,
                        "type": "optional",
                        "specifier": f"{name}@{version}"
                    })
            
        except Exception as e:
            if config.get("strict_mode", False):
                raise
        
        return dependencies
    
    def _parse_package_lock_json(self, file_path: Path, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析package-lock.json文件"""
        
        dependencies = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 解析packages部分（npm 7+）
            if "packages" in data:
                for package_path, package_info in data["packages"].items():
                    if package_path == "":  # 跳过根包
                        continue
                    
                    name = package_path
                    if name.startswith("node_modules/"):
                        name = name.replace("node_modules/", "")
                    
                    if "version" in package_info:
                        dependencies.append({
                            "name": name,
                            "version": package_info["version"],
                            "type": "transitive",
                            "specifier": f"{name}@{package_info['version']}",
                            "resolved": package_info.get("resolved", ""),
                            "integrity": package_info.get("integrity", "")
                        })
            
            # 解析dependencies部分（npm 6及以下）
            elif "dependencies" in data:
                dependencies.extend(self._parse_lockfile_dependencies(data["dependencies"]))
        
        except Exception as e:
            if config.get("strict_mode", False):
                raise
        
        return dependencies
    
    def _parse_lockfile_dependencies(self, deps: Dict[str, Any], parent: str = "") -> List[Dict[str, Any]]:
        """递归解析锁文件依赖"""
        
        dependencies = []
        
        for name, info in deps.items():
            full_name = f"{parent}/{name}" if parent else name
            
            if "version" in info:
                dependencies.append({
                    "name": name,
                    "version": info["version"],
                    "type": "transitive",
                    "specifier": f"{name}@{info['version']}",
                    "resolved": info.get("resolved", ""),
                    "integrity": info.get("integrity", "")
                })
            
            # 递归解析依赖的依赖
            if "dependencies" in info:
                dependencies.extend(self._parse_lockfile_dependencies(info["dependencies"], full_name))
        
        return dependencies
    
    def _parse_yarn_lock(self, file_path: Path, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析yarn.lock文件"""
        
        dependencies = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 解析Yarn锁文件格式
            # 格式：package@version:
            #   version "x.y.z"
            #   resolved "url"
            #   integrity sha512-...
            
            pattern = r'([^@\s]+@[^:\s]+):\s*\n\s+version\s+"([^"]+)"'
            matches = re.findall(pattern, content)
            
            for package_spec, version in matches:
                # 解析包名和版本范围
                if '@' in package_spec:
                    name_part, version_part = package_spec.rsplit('@', 1)
                    dependencies.append({
                        "name": name_part,
                        "version": version,
                        "type": "transitive",
                        "specifier": package_spec,
                        "requested_version": version_part
                    })
        
        except Exception as e:
            if config.get("strict_mode", False):
                raise
        
        return dependencies
    
    def _parse_pnpm_lock(self, file_path: Path, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析pnpm-lock.yaml文件"""
        
        dependencies = []
        
        try:
            import yaml
            
            with open(file_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
            
            # 解析packages部分
            if "packages" in data:
                for package_spec, package_info in data["packages"].items():
                    if package_spec == ".":  # 跳过根包
                        continue
                    
                    # 包规格格式：/package-name/version
                    if '/' in package_spec:
                        name_version = package_spec.split('/')[1]
                        if '@' in name_version:
                            name, version = name_version.split('@', 1)
                            dependencies.append({
                                "name": name,
                                "version": version,
                                "type": "transitive",
                                "specifier": package_spec,
                                "resolved": package_info.get("resolution", {}).get("tarball", "")
                            })
        
        except Exception as e:
            if config.get("strict_mode", False):
                raise
        
        return dependencies
    
    def _parse_bower_json(self, file_path: Path, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析bower.json文件"""
        
        dependencies = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 解析dependencies
            if "dependencies" in data:
                for name, version in data["dependencies"].items():
                    dependencies.append({
                        "name": name,
                        "version": version,
                        "type": "production",
                        "specifier": f"{name}#{version}"
                    })
            
            # 解析devDependencies
            include_dev = config.get("include_dev_deps", False)
            if include_dev and "devDependencies" in data:
                for name, version in data["devDependencies"].items():
                    dependencies.append({
                        "name": name,
                        "version": version,
                        "type": "development",
                        "specifier": f"{name}#{version}"
                    })
        
        except Exception as e:
            if config.get("strict_mode", False):
                raise
        
        return dependencies
    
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