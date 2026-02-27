"""
SCA技能API服务器

提供RESTful API接口，支持工具集成和远程调用。
"""

import time
import uuid
import logging
from typing import Dict, Any, List
from pathlib import Path

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from sca_skill.core.analyzer import SCAnalyzer
from sca_skill.core.plugin_base import AnalysisType
from sca_skill.api.models import (
    AnalysisRequest, AnalysisResponse, HealthResponse, ErrorResponse
)


logger = logging.getLogger(__name__)


class SCAServer:
    """SCA技能API服务器类"""
    
    def __init__(self):
        self.app = FastAPI(
            title="SCA Skill API",
            description="通用代码成分分析技能API",
            version="0.1.0",
            docs_url="/docs",
            redoc_url="/redoc"
        )
        self.analyzer = SCAnalyzer()
        self.start_time = time.time()
        self.analysis_results: Dict[str, Dict[str, Any]] = {}
        
        self._setup_middleware()
        self._setup_routes()
        self._register_plugins()
    
    def _setup_middleware(self):
        """设置中间件"""
        from sca_skill.api.middleware import APIKeyAuthMiddleware, RateLimitMiddleware
        
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        
        # API Key认证（通过环境变量 SCA_API_KEY 配置，未配置则跳过）
        self.app.add_middleware(APIKeyAuthMiddleware)
        
        # 速率限制（默认每分钟60次请求）
        self.app.add_middleware(RateLimitMiddleware, max_requests=60, window_seconds=60)
    
    def _setup_routes(self):
        """设置API路由"""
        
        @self.app.get("/", tags=["根路径"])
        async def root():
            return {"message": "SCA Skill API Server", "version": "0.1.0"}
        
        @self.app.get("/health", response_model=HealthResponse, tags=["健康检查"])
        async def health_check():
            """健康检查端点"""
            return HealthResponse(
                status="healthy",
                version="0.1.0",
                uptime=time.time() - self.start_time,
                registered_plugins=len(self.analyzer.plugins),
                available_plugins=list(self.analyzer.plugins.keys())
            )
        
        @self.app.post("/api/v1/analyze", response_model=AnalysisResponse, tags=["分析"])
        async def analyze_project(
            request: AnalysisRequest,
            background_tasks: BackgroundTasks
        ):
            """分析项目端点"""
            
            # 验证项目路径
            if not Path(request.project_path).exists():
                raise HTTPException(
                    status_code=400,
                    detail=f"项目路径不存在: {request.project_path}"
                )
            
            # 生成请求ID
            request_id = str(uuid.uuid4())[:8]
            
            # 创建响应对象
            response = AnalysisResponse(
                request_id=request_id,
                status="running",
                results={},
                errors=[],
                warnings=[],
                metadata={
                    "start_time": time.time(),
                    "project_path": request.project_path,
                    "requested_plugins": request.plugin_names or [],
                    "requested_types": [t.value for t in request.analysis_types] if request.analysis_types else []
                }
            )
            
            # 存储分析结果
            self.analysis_results[request_id] = {
                "response": response,
                "status": "running",
                "start_time": time.time()
            }
            
            # 在后台执行分析
            background_tasks.add_task(
                self._execute_analysis,
                request_id,
                request
            )
            
            return response
        
        @self.app.get("/api/v1/analyze/{request_id}", response_model=AnalysisResponse, tags=["分析"])
        async def get_analysis_result(request_id: str):
            """获取分析结果端点"""
            
            if request_id not in self.analysis_results:
                raise HTTPException(
                    status_code=404,
                    detail=f"请求ID不存在: {request_id}"
                )
            
            result = self.analysis_results[request_id]
            return result["response"]
        
        @self.app.get("/api/v1/plugins", tags=["插件"])
        async def list_plugins():
            """列出可用插件"""
            plugins = []
            for name, plugin in self.analyzer.plugins.items():
                plugins.append({
                    "name": name,
                    "type": plugin.analysis_type.value,
                    "description": plugin.description,
                    "config_schema": plugin.get_config_schema()
                })
            return {"plugins": plugins}
        
        @self.app.exception_handler(Exception)
        async def global_exception_handler(request, exc):
            """全局异常处理"""
            logger.error(f"API错误: {exc}", exc_info=True)
            return JSONResponse(
                status_code=500,
                content=ErrorResponse(
                    error="InternalServerError",
                    message="服务器内部错误",
                    details={"exception": str(exc)}
                ).dict()
            )
    
    def _register_plugins(self):
        """注册插件"""
        from sca_skill.plugins.dependency_detection import get_all_dependency_plugins
        from sca_skill.plugins.code_metrics import get_all_code_metrics_plugins
        
        for plugin in get_all_dependency_plugins():
            self.analyzer.register_plugin(plugin)
        
        for plugin in get_all_code_metrics_plugins():
            self.analyzer.register_plugin(plugin)
        
        logger.info("插件注册完成")
    
    def _execute_analysis(self, request_id: str, request: AnalysisRequest):
        """执行分析任务"""
        try:
            # 执行分析
            results = self.analyzer.analyze_project(
                project_path=request.project_path,
                analysis_types=request.analysis_types,
                plugin_names=request.plugin_names,
                config=request.config
            )
            
            # 更新分析结果
            analysis_time = time.time() - self.analysis_results[request_id]["start_time"]
            
            self.analysis_results[request_id]["response"].status = "completed"
            self.analysis_results[request_id]["response"].results = results
            self.analysis_results[request_id]["response"].metadata.update({
                "analysis_time_ms": round(analysis_time * 1000, 2),
                "plugins_executed": len(results),
                "plugins_successful": sum(1 for r in results.values() if r.success),
                "end_time": time.time()
            })
            
            logger.info(f"分析完成: {request_id}, 耗时: {analysis_time:.2f}s")
            
        except Exception as e:
            logger.error(f"分析失败: {request_id}, 错误: {e}")
            
            self.analysis_results[request_id]["response"].status = "failed"
            self.analysis_results[request_id]["response"].errors.append(str(e))
            self.analysis_results[request_id]["response"].metadata.update({
                "end_time": time.time(),
                "error": str(e)
            })


def create_app() -> FastAPI:
    """创建FastAPI应用实例"""
    server = SCAServer()
    return server.app