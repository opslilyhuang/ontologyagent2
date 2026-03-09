"""
Auto Modeling Service
自动建模服务
"""
from typing import List, Dict, Any, Optional
from datetime import datetime
import asyncio
import os
from pathlib import Path


class AutoModelingService:
    """自动建模服务"""

    def __init__(self, db):
        self.db = db
        self.upload_dir = Path("uploads")
        self.upload_dir.mkdir(exist_ok=True)

    async def upload_and_classify(self, files: List[Any]) -> List[Dict[str, Any]]:
        """
        上传并分类文件

        Args:
            files: 上传的文件列表

        Returns:
            创建的数据源列表
        """
        results = []

        # 分类文件
        classified_files = []
        for file in files:
            try:
                file_type = self._classify_file(file.filename)
                classified_files.append({
                    'file': file,
                    'file_type': file_type,
                    'filename': file.filename
                })
            except Exception as e:
                print(f"Error classifying file {file.filename}: {e}")
                continue

        # 按类型分组
        grouped: Dict[str, List[Any]] = {
            'structured': [],
            'unstructured': [],
            'image': [],
            'unknown': []
        }

        for item in classified_files:
            file_type = item['file_type']
            if file_type in grouped:
                grouped[file_type].append(item)

        # 处理每种类型
        from datetime import datetime

        # 结构化数据：每个文件独立，使用原文件名
        for item in grouped['structured']:
            try:
                file_path = await self._save_file(item['file'])
                # 使用原文件名（不含扩展名）
                name = item['filename'].rsplit('.', 1)[0] if '.' in item['filename'] else item['filename']

                data_source = await self._create_data_source(
                    name=name,
                    file_type=item['filename'].split('.')[-1] if '.' in item['filename'] else '',
                    data_type='structured',
                    config={"file_path": str(file_path)}
                )
                results.append(data_source)
            except Exception as e:
                print(f"Error processing structured file {item['filename']}: {e}")
                continue

        # 非结构化文档：如果有多个，合并为一个表
        if grouped['unstructured']:
            try:
                # 使用第一个文件的路径，但使用生成的表名
                default_name = self._generate_default_name('unstructured')
                first_item = grouped['unstructured'][0]

                # 保存所有文件
                file_paths = []
                for item in grouped['unstructured']:
                    file_path = await self._save_file(item['file'])
                    file_paths.append(str(file_path))

                data_source = await self._create_data_source(
                    name=default_name,
                    file_type='unstructured',
                    data_type='unstructured',
                    config={"file_paths": file_paths}
                )
                results.append(data_source)
            except Exception as e:
                print(f"Error processing unstructured files: {e}")

        # 图片：如果有多个，合并为一个表
        if grouped['image']:
            try:
                default_name = self._generate_default_name('image')
                first_item = grouped['image'][0]

                # 保存所有文件
                file_paths = []
                for item in grouped['image']:
                    file_path = await self._save_file(item['file'])
                    file_paths.append(str(file_path))

                data_source = await self._create_data_source(
                    name=default_name,
                    file_type='image',
                    data_type='image',
                    config={"file_paths": file_paths}
                )
                results.append(data_source)
            except Exception as e:
                print(f"Error processing image files: {e}")

        # 未知类型：每个文件独立，使用原文件名
        for item in grouped['unknown']:
            try:
                file_path = await self._save_file(item['file'])
                name = item['filename'].rsplit('.', 1)[0] if '.' in item['filename'] else item['filename']

                data_source = await self._create_data_source(
                    name=name,
                    file_type=item['filename'].split('.')[-1] if '.' in item['filename'] else '',
                    data_type='unknown',
                    config={"file_path": str(file_path)}
                )
                results.append(data_source)
            except Exception as e:
                print(f"Error processing unknown file {item['filename']}: {e}")
                continue

        return results

    def _classify_file(self, filename: str) -> str:
        """
        分类文件类型

        Args:
            filename: 文件名

        Returns:
            数据类型（structured/unstructured/image）
        """
        ext = filename.split('.')[-1].lower()

        structured = {'csv', 'xlsx', 'xls', 'json'}
        unstructured = {'pdf', 'docx', 'doc', 'txt'}
        images = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'}

        if ext in structured:
            return 'structured'
        elif ext in unstructured:
            return 'unstructured'
        elif ext in images:
            return 'image'
        return 'unknown'

    def _generate_default_name(self, data_type: str) -> str:
        """
        生成默认表名

        Args:
            data_type: 数据类型

        Returns:
            默认表名（格式：类型名-月日时:分:秒）
        """
        now = datetime.now()
        date_str = now.strftime('%m%d%H:%M:%S')

        type_names = {
            'structured': '结构化数据',
            'unstructured': '非结构化文档',
            'image': '图片数据',
            'unknown': '未知数据'
        }
        type_name = type_names.get(data_type, '未知数据')
        return f"{type_name}-{date_str}"

    async def _save_file(self, file: Any) -> Path:
        """
        保存上传的文件

        Args:
            file: 上传的文件对象

        Returns:
            保存的文件路径
        """
        # 生成唯一文件名
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{timestamp}_{file.filename}"
        file_path = self.upload_dir / filename

        # 写入文件
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        return file_path

    async def _create_data_source(
        self,
        name: str,
        file_type: str,
        data_type: str,
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        创建数据源记录

        Args:
            name: 数据源名称
            file_type: 文件类型
            data_type: 数据类型（structured/unstructured/image）
            config: 配置信息

        Returns:
            创建的数据源
        """
        # 这里应该调用实际的数据库操作
        # 示例实现：
        source_id = f"source_{datetime.now().timestamp()}"

        return {
            "id": source_id,
            "name": name,
            "type": "file",
            "file_type": file_type,
            "data_type": data_type,
            "status": "created",
            "config": config,
            "is_auto": True,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }

    async def list_data_sources(self, data_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        获取数据源列表

        Args:
            data_type: 可选的类型筛选

        Returns:
            数据源列表
        """
        # 这里应该调用实际的数据库查询
        # 示例实现：
        sources = []

        # 如果有类型筛选，添加过滤条件
        if data_type:
            sources = [s for s in sources if s.get("data_type") == data_type]

        # 按创建时间倒序排列
        sources.sort(key=lambda x: x["created_at"], reverse=True)

        return sources

    async def rename_table(self, source_id: str, new_name: str) -> Dict[str, Any]:
        """
        重命名数据表

        Args:
            source_id: 数据源ID
            new_name: 新名称

        Returns:
            校验结果
        """
        # 检查名称是否已存在
        sources = await self.list_data_sources()
        existing = next((s for s in sources if s["name"] == new_name and s["id"] != source_id), None)

        if existing:
            return {
                "valid": False,
                "message": "表名已存在"
            }

        # 更新名称（这里应该调用实际的数据库更新操作）
        # ...

        return {
            "valid": True,
            "message": "表名可用"
        }

    async def delete_data_source(self, source_id: str) -> None:
        """
        删除单个数据源

        Args:
            source_id: 数据源ID
        """
        # 这里应该调用实际的数据库删除操作
        pass

    async def batch_delete_data_sources(self, source_ids: List[str]) -> Dict[str, Any]:
        """
        批量删除数据源

        Args:
            source_ids: 数据源ID列表

        Returns:
            删除结果
        """
        deleted_count = 0
        deleted_ids = []

        for source_id in source_ids:
            try:
                await self.delete_data_source(source_id)
                deleted_ids.append(source_id)
                deleted_count += 1
            except Exception as e:
                print(f"Error deleting source {source_id}: {e}")
                continue

        return {
            "ok": True,
            "deleted_count": deleted_count,
            "deleted_ids": deleted_ids
        }

    async def start_analysis(self, source_ids: List[str]) -> Dict[str, Any]:
        """
        开始本体分析流程

        Args:
            source_ids: 数据源ID列表

        Returns:
            批次信息
        """
        # 创建分析批次
        batch_id = f"batch_{datetime.now().timestamp()}"

        # 触发分析任务（后台）
        asyncio.create_task(self._run_analysis(batch_id, source_ids))

        return {
            "batch_id": batch_id,
            "status": "running",
            "source_count": len(source_ids)
        }

    async def _run_analysis(self, batch_id: str, source_ids: List[str]):
        """
        运行分析任务（后台）

        Args:
            batch_id: 批次ID
            source_ids: 数据源ID列表
        """
        # 这里应该调用实际的分析流程
        # 包括：数据理解、实体识别、关系发现、本体生成
        pass
