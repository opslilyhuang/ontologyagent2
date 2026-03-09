"""
Auto Modeling API Routes
自动建模相关的API端点
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from typing import List
from datetime import datetime

from ..services.auto_modeling_service import AutoModelingService
from ..models.schemas import (
    AutoModelingDataSourceCreate,
    AutoModelingDataSourceResponse,
    TableNameValidationRequest,
    TableNameValidationResponse,
    BatchAnalysisRequest,
    BatchAnalysisResponse
)

router = APIRouter(prefix="/auto-modeling", tags=["自动建模"])


def get_auto_modeling_service():
    """依赖注入：获取AutoModelingService实例"""
    # TODO: 实际应该从依赖注入容器获取
    from ..database import get_db
    return AutoModelingService(get_db())


@router.post("/upload", response_model=List[AutoModelingDataSourceResponse])
async def upload_and_classify_files(
    files: List[UploadFile] = File(...),
    service: AutoModelingService = Depends(get_auto_modeling_service)
):
    """
    批量上传文件并自动分类

    - 自动识别文件类型（结构化/非结构化/图片）
    - 为每个文件生成默认表名
    - 创建数据源记录
    """
    try:
        results = await service.upload_and_classify(files)
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/data-sources", response_model=List[AutoModelingDataSourceResponse])
async def list_data_sources(
    data_type: str | None = None,
    service: AutoModelingService = Depends(get_auto_modeling_service)
):
    """
    获取数据源列表

    - 可选按类型筛选（structured/unstructured/image）
    - 按创建时间倒序排列
    """
    try:
        sources = await service.list_data_sources(data_type)
        return sources
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/data-sources/{source_id}/rename", response_model=TableNameValidationResponse)
async def rename_table(
    source_id: str,
    request: TableNameValidationRequest,
    service: AutoModelingService = Depends(get_auto_modeling_service)
):
    """
    重命名数据表，带校验

    - 校验表名唯一性
    - 更新数据源名称
    """
    try:
        result = await service.rename_table(source_id, request.new_name)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/data-sources/{source_id}")
async def delete_data_source(
    source_id: str,
    service: AutoModelingService = Depends(get_auto_modeling_service)
):
    """
    删除单个数据源
    """
    try:
        await service.delete_data_source(source_id)
        return {"ok": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/data-sources/batch-delete")
async def batch_delete_data_sources(
    source_ids: List[str],
    service: AutoModelingService = Depends(get_auto_modeling_service)
):
    """
    批量删除数据源
    """
    try:
        result = await service.batch_delete_data_sources(source_ids)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/analyze", response_model=BatchAnalysisResponse)
async def start_analysis(
    request: BatchAnalysisRequest,
    service: AutoModelingService = Depends(get_auto_modeling_service)
):
    """
    开始本体分析

    - 创建分析批次
    - 触发后台分析任务
    - 返回批次ID用于跟踪进度
    """
    try:
        result = await service.start_analysis(request.source_ids)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
