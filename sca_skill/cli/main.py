"""
SCA技能命令行接口

提供本地分析和调试功能，支持多种输出格式和配置选项。
"""

import os
import sys
import json
import logging
import argparse
from pathlib import Path
from typing import Optional, List

import click
import yaml

from sca_skill.core.analyzer import SCAnalyzer
from sca_skill.core.plugin_base import AnalysisType


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class SCACLI:
    """SCA技能命令行接口类"""
    
    def __init__(self):
        self.analyzer = SCAnalyzer()
        self._register_plugins()
    
    def _register_plugins(self):
        """注册插件"""
        from sca_skill.plugins.dependency_detection import get_all_dependency_plugins
        from sca_skill.plugins.code_metrics import get_all_code_metrics_plugins
        
        for plugin in get_all_dependency_plugins():
            self.analyzer.register_plugin(plugin)
        
        for plugin in get_all_code_metrics_plugins():
            self.analyzer.register_plugin(plugin)
        
        logger.info("插件注册完成")
    
    def analyze_project(self, 
                       project_path: str,
                       analysis_types: Optional[List[AnalysisType]] = None,
                       plugin_names: Optional[List[str]] = None,
                       config: Optional[dict] = None,
                       output_format: str = "human") -> dict:
        """
        分析项目
        
        Args:
            project_path: 项目路径
            analysis_types: 分析类型列表
            plugin_names: 插件名称列表
            config: 配置参数
            output_format: 输出格式
            
        Returns:
            分析结果
        """
        
        # 验证项目路径
        if not Path(project_path).exists():
            raise ValueError(f"项目路径不存在: {project_path}")
        
        # 执行分析
        results = self.analyzer.analyze_project(
            project_path=project_path,
            analysis_types=analysis_types,
            plugin_names=plugin_names,
            config=config
        )
        
        # 格式化输出
        return self._format_results(results, output_format)
    
    def _format_results(self, results: dict, format_type: str) -> dict:
        """格式化分析结果"""
        
        if format_type == "json":
            return self._format_json(results)
        elif format_type == "yaml":
            return self._format_yaml(results)
        elif format_type == "human":
            return self._format_human(results)
        else:
            raise ValueError(f"不支持的输出格式: {format_type}")
    
    def _format_json(self, results: dict) -> dict:
        """JSON格式输出"""
        formatted = {}
        for plugin_name, result in results.items():
            formatted[plugin_name] = {
                "analysis_type": result.analysis_type.value,
                "plugin_name": result.plugin_name,
                "success": result.success,
                "data": result.data,
                "errors": result.errors,
                "warnings": result.warnings,
                "metadata": result.metadata
            }
        return formatted
    
    def _format_yaml(self, results: dict) -> dict:
        """YAML格式输出"""
        return self._format_json(results)
    
    def _format_human(self, results: dict) -> dict:
        """人类可读格式输出"""
        formatted = {"summary": {}, "details": {}}
        
        total_plugins = len(results)
        successful_plugins = sum(1 for r in results.values() if r.success)
        
        formatted["summary"] = {
            "total_plugins": total_plugins,
            "successful_plugins": successful_plugins,
            "failed_plugins": total_plugins - successful_plugins
        }
        
        for plugin_name, result in results.items():
            formatted["details"][plugin_name] = {
                "status": "成功" if result.success else "失败",
                "analysis_type": result.analysis_type.value,
                "errors": result.errors,
                "warnings": result.warnings,
                "data_summary": self._summarize_data(result.data)
            }
        
        return formatted
    
    def _summarize_data(self, data: dict) -> dict:
        """摘要数据信息"""
        summary = {}
        
        if "dependencies" in data:
            deps = data["dependencies"]
            if isinstance(deps, list):
                summary["dependencies_count"] = len(deps)
            elif isinstance(deps, dict):
                summary["dependencies_count"] = sum(len(v) for v in deps.values())
        
        if "metrics" in data:
            metrics = data["metrics"]
            if isinstance(metrics, dict):
                summary["metrics"] = list(metrics.keys())
        
        return summary


@click.group()
@click.version_option("0.1.0", prog_name="SCA Skill")
def cli():
    """SCA技能命令行工具
    
    提供代码成分分析功能，包括依赖检测和代码度量。
    """
    pass


@cli.command()
@click.argument('project_path', type=click.Path(exists=True))
@click.option('--type', '-t', 'analysis_types', 
              multiple=True,
              type=click.Choice(['dependency_detection', 'code_metrics']),
              help='指定分析类型')
@click.option('--plugin', '-p', 'plugin_names',
              multiple=True,
              help='指定插件名称')
@click.option('--format', '-f', 'output_format',
              type=click.Choice(['human', 'json', 'yaml']),
              default='human',
              help='输出格式')
@click.option('--config', '-c', 'config_file',
              type=click.Path(exists=True),
              help='配置文件路径')
@click.option('--verbose', '-v', is_flag=True,
              help='详细输出模式')
def analyze(project_path, analysis_types, plugin_names, output_format, config_file, verbose):
    """分析指定项目"""
    
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # 读取配置文件
    config = {}
    if config_file:
        with open(config_file, 'r') as f:
            if config_file.endswith('.json'):
                config = json.load(f)
            elif config_file.endswith('.yaml') or config_file.endswith('.yml'):
                config = yaml.safe_load(f)
    
    # 转换分析类型
    analysis_types_enum = []
    if analysis_types:
        for atype in analysis_types:
            analysis_types_enum.append(AnalysisType(atype))
    
    # 执行分析
    cli = SCACLI()
    
    try:
        results = cli.analyze_project(
            project_path=project_path,
            analysis_types=analysis_types_enum if analysis_types_enum else None,
            plugin_names=list(plugin_names) if plugin_names else None,
            config=config,
            output_format=output_format
        )
        
        # 输出结果
        if output_format == "json":
            print(json.dumps(results, indent=2, ensure_ascii=False))
        elif output_format == "yaml":
            print(yaml.dump(results, allow_unicode=True))
        else:
            _print_human_results(results)
        
    except Exception as e:
        click.echo(f"分析失败: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--format', '-f', 'output_format',
              type=click.Choice(['human', 'json', 'yaml']),
              default='human',
              help='输出格式')
def plugins(output_format):
    """列出可用插件"""
    
    cli = SCACLI()
    plugins_info = []
    
    for name, plugin in cli.analyzer.plugins.items():
        plugins_info.append({
            "name": name,
            "type": plugin.analysis_type.value,
            "description": plugin.description,
            "config_schema": plugin.get_config_schema()
        })
    
    if output_format == "json":
        print(json.dumps(plugins_info, indent=2, ensure_ascii=False))
    elif output_format == "yaml":
        print(yaml.dump(plugins_info, allow_unicode=True))
    else:
        _print_human_plugins(plugins_info)


def _print_human_results(results: dict):
    """打印人类可读的分析结果"""
    
    summary = results.get("summary", {})
    details = results.get("details", {})
    
    click.echo("\n" + "="*50)
    click.echo("SCA分析结果")
    click.echo("="*50)
    
    click.echo(f"\n📊 分析摘要:")
    click.echo(f"   总插件数: {summary.get('total_plugins', 0)}")
    click.echo(f"   成功插件: {summary.get('successful_plugins', 0)}")
    click.echo(f"   失败插件: {summary.get('failed_plugins', 0)}")
    
    click.echo(f"\n🔍 详细结果:")
    for plugin_name, detail in details.items():
        status_icon = "✅" if detail["status"] == "成功" else "❌"
        click.echo(f"\n   {status_icon} {plugin_name}")
        click.echo(f"      类型: {detail['analysis_type']}")
        click.echo(f"      状态: {detail['status']}")
        
        if detail["errors"]:
            click.echo(f"      错误: {', '.join(detail['errors'])}")
        
        if detail["warnings"]:
            click.echo(f"      警告: {', '.join(detail['warnings'])}")
        
        if detail["data_summary"]:
            click.echo(f"      数据摘要: {detail['data_summary']}")


def _print_human_plugins(plugins_info: list):
    """打印人类可读的插件列表"""
    
    click.echo("\n" + "="*50)
    click.echo("可用插件列表")
    click.echo("="*50)
    
    for plugin in plugins_info:
        click.echo(f"\n🔌 {plugin['name']}")
        click.echo(f"   类型: {plugin['type']}")
        click.echo(f"   描述: {plugin['description']}")


def main():
    """主函数"""
    cli()