"""
Python依赖检测器

检测Python项目中的依赖关系，支持多种依赖文件格式。
"""

import re
import toml
import ast
from pathlib import Path
from typing import Dict, List, Any, Optional

from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisType, AnalysisResult


class PythonDependencyDetector(AnalysisPlugin):
    """Python依赖检测插件"""
    
    def __init__(self):
        super().__init__(
            name="python_dependency_detector",
            analysis_type=AnalysisType.DEPENDENCY_DETECTION,
            description="检测Python项目中的依赖关系"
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
                "strict_mode": {
                    "type": "boolean", 
                    "description": "严格模式，遇到错误时停止处理",
                    "default": False
                }
            }
        }
    
    def analyze(self, project_path: str, config: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        """分析Python项目依赖"""
        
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
                        "summary": {
                            "total_dependencies": 0,
                            "files_found": 0
                        }
                    },
                    warnings=["未找到Python依赖文件"]
                )
            
            # 解析依赖文件
            dependencies = []
            for file_path in dependency_files:
                file_deps = self._parse_dependency_file(file_path, config)
                dependencies.extend(file_deps)
            
            # 去重依赖
            unique_deps = self._deduplicate_dependencies(dependencies)
            
            # 构建结果
            result_data = {
                "direct_dependencies": unique_deps,
                "transitive_dependencies": [],  # TODO: 实现传递依赖解析
                "dependency_files": [str(f) for f in dependency_files],
                "summary": {
                    "total_dependencies": len(unique_deps),
                    "files_found": len(dependency_files),
                    "file_types": list(set(f.suffix for f in dependency_files))
                }
            }
            
            return AnalysisResult(
                analysis_type=self.analysis_type,
                plugin_name=self.name,
                success=True,
                data=result_data,
                metadata={
                    "files_processed": len(dependency_files),
                    "dependencies_found": len(unique_deps)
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
        
        # 检查常见的Python依赖文件
        possible_files = [
            "requirements.txt",
            "pyproject.toml", 
            "setup.py",
            "setup.cfg",
            "Pipfile",
            "Pipfile.lock"
        ]
        
        for filename in possible_files:
            file_path = project_path / filename
            if file_path.exists():
                files.append(file_path)
        
        return files
    
    def _parse_dependency_file(self, file_path: Path, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析依赖文件"""
        
        if file_path.name == "requirements.txt":
            return self._parse_requirements_txt(file_path, config)
        elif file_path.name == "pyproject.toml":
            return self._parse_pyproject_toml(file_path, config)
        elif file_path.name == "setup.py":
            return self._parse_setup_py(file_path, config)
        elif file_path.name == "setup.cfg":
            return self._parse_setup_cfg(file_path, config)
        elif file_path.name in ["Pipfile", "Pipfile.lock"]:
            return self._parse_pipfile(file_path, config)
        else:
            return []
    
    def _parse_requirements_txt(self, file_path: Path, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析requirements.txt文件"""
        
        dependencies = []
        
        with open(file_path, 'r', encoding='utf-8') as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                
                # 跳过空行和注释
                if not line or line.startswith('#'):
                    continue
                
                # 解析依赖行
                dep_info = self._parse_requirement_line(line)
                if dep_info:
                    dependencies.append(dep_info)
        
        return dependencies
    
    def _parse_requirement_line(self, line: str) -> Optional[Dict[str, Any]]:
        """解析单个依赖行"""
        
        # 移除注释部分
        line = line.split('#')[0].strip()
        
        # 基本依赖模式匹配
        patterns = [
            r'^([a-zA-Z0-9][a-zA-Z0-9._-]*)([=<>!~]+.*)?$',  # 标准格式
            r'^-e\s+(.*)$',  # 可编辑安装
            r'^-r\s+(.*)$',  # 包含其他文件
        ]
        
        for pattern in patterns:
            match = re.match(pattern, line)
            if match:
                if pattern.startswith('^-e'):
                    # 可编辑安装，解析路径中的包名
                    path = match.group(1).strip()
                    package_name = Path(path).name
                    return {
                        "name": package_name,
                        "version": "editable",
                        "type": "editable",
                        "specifier": line
                    }
                elif pattern.startswith('^-r'):
                    # 包含其他文件，跳过
                    return None
                else:
                    # 标准依赖
                    name = match.group(1)
                    specifier = match.group(2) if match.group(2) else ""
                    
                    return {
                        "name": name,
                        "version": specifier.strip() if specifier else "latest",
                        "type": "standard",
                        "specifier": line
                    }
        
        return None
    
    def _parse_pyproject_toml(self, file_path: Path, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析pyproject.toml文件"""
        
        dependencies = []
        
        try:
            data = toml.load(file_path)
            
            # 解析project.dependencies
            if "project" in data and "dependencies" in data["project"]:
                for dep in data["project"]["dependencies"]:
                    dep_info = self._parse_poetry_dependency(dep)
                    if dep_info:
                        dependencies.append(dep_info)
            
            # 解析tool.poetry.dependencies
            if "tool" in data and "poetry" in data["tool"]:
                poetry_data = data["tool"]["poetry"]
                
                if "dependencies" in poetry_data:
                    for name, spec in poetry_data["dependencies"].items():
                        if name != "python":  # 跳过Python版本约束
                            dep_info = self._parse_poetry_dependency_spec(name, spec)
                            if dep_info:
                                dependencies.append(dep_info)
                
                # 可选：解析开发依赖
                include_dev = config.get("include_dev_deps", False)
                if include_dev and "dev-dependencies" in poetry_data:
                    for name, spec in poetry_data["dev-dependencies"].items():
                        dep_info = self._parse_poetry_dependency_spec(name, spec)
                        if dep_info:
                            dep_info["type"] = "dev"
                            dependencies.append(dep_info)
            
        except Exception as e:
            if config.get("strict_mode", False):
                raise
            # 在非严格模式下继续处理
        
        return dependencies
    
    def _parse_poetry_dependency(self, dep: str) -> Optional[Dict[str, Any]]:
        """解析Poetry格式依赖"""
        
        # 简单解析，支持基本格式
        match = re.match(r'^([a-zA-Z0-9][a-zA-Z0-9._-]*)([=<>!~]+.*)?$', dep)
        if match:
            name = match.group(1)
            specifier = match.group(2) if match.group(2) else ""
            
            return {
                "name": name,
                "version": specifier.strip() if specifier else "latest",
                "type": "standard",
                "specifier": dep
            }
        
        return None
    
    def _parse_poetry_dependency_spec(self, name: str, spec: Any) -> Optional[Dict[str, Any]]:
        """解析Poetry依赖规范"""
        
        if isinstance(spec, str):
            version = spec
        elif isinstance(spec, dict):
            version = spec.get("version", "latest")
        else:
            version = "latest"
        
        return {
            "name": name,
            "version": version,
            "type": "standard",
            "specifier": f"{name} {version}"
        }
    
    def _parse_setup_py(self, file_path: Path, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析setup.py文件（简化版本）"""
        
        dependencies = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 使用AST解析setup.py
            tree = ast.parse(content)
            
            # 查找setup函数调用
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name) and node.func.id == "setup":
                        # 解析关键字参数
                        for keyword in node.keywords:
                            if keyword.arg == "install_requires":
                                if isinstance(keyword.value, ast.List):
                                    for element in keyword.value.elts:
                                        if isinstance(element, ast.Str):
                                            dep_info = self._parse_requirement_line(element.s)
                                            if dep_info:
                                                dependencies.append(dep_info)
            
        except Exception as e:
            if config.get("strict_mode", False):
                raise
        
        return dependencies
    
    def _parse_setup_cfg(self, file_path: Path, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析setup.cfg文件"""
        
        dependencies = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                in_options = False
                
                for line in f:
                    line = line.strip()
                    
                    if line.startswith('[options]'):
                        in_options = True
                    elif line.startswith('[') and in_options:
                        break
                    elif in_options and line.startswith('install_requires'):
                        # 解析install_requires行
                        deps_str = line.split('=', 1)[1].strip()
                        for dep in deps_str.split('\\n'):
                            dep = dep.strip()
                            if dep:
                                dep_info = self._parse_requirement_line(dep)
                                if dep_info:
                                    dependencies.append(dep_info)
        
        except Exception as e:
            if config.get("strict_mode", False):
                raise
        
        return dependencies
    
    def _parse_pipfile(self, file_path: Path, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析Pipfile文件"""
        
        dependencies = []
        
        try:
            data = toml.load(file_path)
            
            # 解析packages部分
            if "packages" in data:
                for name, spec in data["packages"].items():
                    dep_info = self._parse_pipfile_dependency(name, spec)
                    if dep_info:
                        dependencies.append(dep_info)
            
            # 可选：解析开发依赖
            include_dev = config.get("include_dev_deps", False)
            if include_dev and "dev-packages" in data:
                for name, spec in data["dev-packages"].items():
                    dep_info = self._parse_pipfile_dependency(name, spec)
                    if dep_info:
                        dep_info["type"] = "dev"
                        dependencies.append(dep_info)
        
        except Exception as e:
            if config.get("strict_mode", False):
                raise
        
        return dependencies
    
    def _parse_pipfile_dependency(self, name: str, spec: Any) -> Optional[Dict[str, Any]]:
        """解析Pipfile依赖"""
        
        if isinstance(spec, str):
            version = spec
        elif spec is None or spec == "*":
            version = "latest"
        else:
            version = "latest"
        
        return {
            "name": name,
            "version": version,
            "type": "standard",
            "specifier": f"{name} {version}"
        }
    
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