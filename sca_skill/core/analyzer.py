"""
SCA分析器主类

实现插件注册、发现和执行逻辑。
"""

import logging
from typing import Any, Dict, List, Optional, Set
from pathlib import Path

from sca_skill.core.plugin_base import AnalysisPlugin, AnalysisResult, AnalysisType


logger = logging.getLogger(__name__)


class SCAnalyzer:
    """SCA分析器主类"""
    
    def __init__(self):
        self.plugins: Dict[str, AnalysisPlugin] = {}
        self.plugin_types: Dict[AnalysisType, List[str]] = {}
        
    def register_plugin(self, plugin: AnalysisPlugin) -> bool:
        """
        注册分析插件
        
        Args:
            plugin: 分析插件实例
            
        Returns:
            是否注册成功
        """
        if plugin.name in self.plugins:
            logger.warning(f"Plugin '{plugin.name}' already registered")
            return False
        
        self.plugins[plugin.name] = plugin
        
        # 按分析类型组织插件
        if plugin.analysis_type not in self.plugin_types:
            self.plugin_types[plugin.analysis_type] = []
        self.plugin_types[plugin.analysis_type].append(plugin.name)
        
        logger.info(f"Registered plugin: {plugin.name} ({plugin.analysis_type.value})")
        return True
    
    def discover_plugins(self, plugin_dir: Optional[str] = None) -> int:
        """
        自动发现并注册插件
        
        Args:
            plugin_dir: 插件目录路径，默认为None时使用默认路径
            
        Returns:
            发现的插件数量
        """
        # TODO: 实现插件自动发现机制
        # 这里先返回0，后续实现插件发现逻辑
        return 0
    
    def get_plugins_by_type(self, analysis_type: AnalysisType) -> List[AnalysisPlugin]:
        """
        根据分析类型获取插件列表
        
        Args:
            analysis_type: 分析类型
            
        Returns:
            插件实例列表
        """
        plugin_names = self.plugin_types.get(analysis_type, [])
        return [self.plugins[name] for name in plugin_names if name in self.plugins]
    
    def analyze_project(self, project_path: str, 
                       analysis_types: Optional[List[AnalysisType]] = None,
                       plugin_names: Optional[List[str]] = None,
                       config: Optional[Dict[str, Any]] = None) -> Dict[str, AnalysisResult]:
        """
        分析项目
        
        Args:
            project_path: 项目路径
            analysis_types: 要执行的分析类型列表，None表示执行所有类型
            plugin_names: 要执行的插件名称列表，None表示执行所有插件
            config: 配置参数
            
        Returns:
            分析结果字典，键为插件名称，值为分析结果
        """
        if not Path(project_path).exists():
            raise ValueError(f"Project path does not exist: {project_path}")
        
        results = {}
        plugins_to_run = self._get_plugins_to_run(analysis_types, plugin_names)
        
        for plugin_name in plugins_to_run:
            plugin = self.plugins[plugin_name]
            try:
                plugin_config = config.get(plugin_name, {}) if config else {}
                result = plugin.analyze(project_path, plugin_config)
                results[plugin_name] = result
                
                if result.success:
                    logger.info(f"Plugin {plugin_name} analysis completed successfully")
                else:
                    logger.warning(f"Plugin {plugin_name} analysis failed: {result.errors}")
                    
            except Exception as e:
                logger.error(f"Plugin {plugin_name} analysis error: {e}")
                results[plugin_name] = AnalysisResult(
                    analysis_type=plugin.analysis_type,
                    plugin_name=plugin_name,
                    success=False,
                    data={},
                    errors=[str(e)]
                )
        
        return results
    
    def _get_plugins_to_run(self, 
                          analysis_types: Optional[List[AnalysisType]] = None,
                          plugin_names: Optional[List[str]] = None) -> List[str]:
        """获取要运行的插件列表"""
        if plugin_names:
            return [name for name in plugin_names if name in self.plugins]
        
        if analysis_types:
            plugins = []
            for analysis_type in analysis_types:
                plugins.extend(self.plugin_types.get(analysis_type, []))
            return plugins
        
        # 默认运行所有插件
        return list(self.plugins.keys())