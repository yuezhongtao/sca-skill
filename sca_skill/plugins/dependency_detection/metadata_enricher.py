"""
依赖元数据丰富

为检测到的依赖补充元数据信息，如许可证、描述、仓库地址等。
"""

import json
import logging
import subprocess
from typing import Dict, List, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class DependencyMetadataEnricher:
    """依赖元数据丰富器"""

    def __init__(self):
        self._cache: Dict[str, Dict[str, Any]] = {}

    def enrich_dependencies(self, dependencies: List[Dict[str, Any]],
                            ecosystem: str = "python") -> List[Dict[str, Any]]:
        """
        为依赖列表补充元数据

        Args:
            dependencies: 依赖列表
            ecosystem: 生态系统类型（python / javascript / java）

        Returns:
            补充了元数据的依赖列表
        """
        enriched = []
        for dep in dependencies:
            enriched_dep = dict(dep)
            metadata = self._get_metadata(dep["name"], ecosystem)
            if metadata:
                enriched_dep["metadata"] = {**enriched_dep.get("metadata", {}), **metadata}
            enriched.append(enriched_dep)
        return enriched

    def _get_metadata(self, package_name: str, ecosystem: str) -> Optional[Dict[str, Any]]:
        """获取包元数据（带缓存）"""
        cache_key = f"{ecosystem}:{package_name}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        metadata = None
        if ecosystem == "python":
            metadata = self._get_python_metadata(package_name)
        elif ecosystem == "javascript":
            metadata = self._get_javascript_metadata(package_name)
        elif ecosystem == "java":
            metadata = self._get_java_metadata(package_name)

        if metadata:
            self._cache[cache_key] = metadata
        return metadata

    # ─── Python 元数据 ─────────────────────────────────────────────────

    def _get_python_metadata(self, package_name: str) -> Optional[Dict[str, Any]]:
        """从本地pip获取Python包元数据"""
        try:
            result = subprocess.run(
                ["pip", "show", package_name],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode != 0:
                return None

            metadata: Dict[str, Any] = {}
            for line in result.stdout.strip().splitlines():
                if ": " in line:
                    key, value = line.split(": ", 1)
                    key = key.strip().lower().replace("-", "_")
                    metadata[key] = value.strip()

            return {
                "description": metadata.get("summary", ""),
                "license": metadata.get("license", "unknown"),
                "homepage": metadata.get("home_page", ""),
                "author": metadata.get("author", ""),
                "location": metadata.get("location", ""),
                "requires": [r.strip() for r in metadata.get("requires", "").split(",") if r.strip()],
            }
        except Exception as e:
            logger.debug(f"获取Python包元数据失败 {package_name}: {e}")
            return None

    # ─── JavaScript 元数据 ─────────────────────────────────────────────

    def _get_javascript_metadata(self, package_name: str) -> Optional[Dict[str, Any]]:
        """从本地node_modules获取JavaScript包元数据"""
        try:
            result = subprocess.run(
                ["npm", "view", package_name, "--json"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode != 0:
                return None

            data = json.loads(result.stdout)
            return {
                "description": data.get("description", ""),
                "license": data.get("license", "unknown"),
                "homepage": data.get("homepage", ""),
                "author": data.get("author", {}).get("name", "") if isinstance(data.get("author"), dict) else str(data.get("author", "")),
                "repository": data.get("repository", {}).get("url", "") if isinstance(data.get("repository"), dict) else "",
            }
        except Exception as e:
            logger.debug(f"获取JavaScript包元数据失败 {package_name}: {e}")
            return None

    # ─── Java 元数据 ───────────────────────────────────────────────────

    def _get_java_metadata(self, package_name: str) -> Optional[Dict[str, Any]]:
        """
        从Maven坐标提取Java包元数据（基础版本，不需要网络请求）

        对于Java来说，package_name 格式通常为 groupId:artifactId
        """
        try:
            parts = package_name.split(":")
            if len(parts) >= 2:
                group_id, artifact_id = parts[0], parts[1]
                return {
                    "description": "",
                    "license": "unknown",
                    "homepage": "",
                    "group_id": group_id,
                    "artifact_id": artifact_id,
                    "maven_central_url": f"https://mvnrepository.com/artifact/{group_id}/{artifact_id}",
                }
            return None
        except Exception as e:
            logger.debug(f"获取Java包元数据失败 {package_name}: {e}")
            return None

    def clear_cache(self) -> None:
        """清除元数据缓存"""
        self._cache.clear()
