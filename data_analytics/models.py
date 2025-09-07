from django.db import models
from django.utils import timezone
import uuid

# -*- coding: utf-8 -*-
# 作者: 汤弋
# 邮箱: 185649066@qq.com
# 创建日期: 2025-09-06
# 功能描述: CSV文件/分析结果模型
class UploadedFile(models.Model):
    """存储上传的CSV文件信息"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file_name = models.CharField(max_length=255)
    file_path = models.FileField(upload_to='uploads/')
    uploaded_at = models.DateTimeField(default=timezone.now)
    imported_to_iotdb = models.BooleanField(default=False)
    import_time = models.DateTimeField(null=True, blank=True)
    
    def __str__(self):
        return self.file_name
    
    class Meta:
        ordering = ['-uploaded_at']

class AnalysisResult(models.Model):
    """存储分析结果"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    analysis_type = models.CharField(max_length=100)  # 例如：histogram, correlation, condition_analysis
    parameters = models.JSONField()  # 存储分析参数
    result_data = models.JSONField(null=True, blank=True)  # 存储分析结果数据
    created_at = models.DateTimeField(default=timezone.now)
    visualization = models.ImageField(upload_to='visualizations/', null=True, blank=True)
    
    def __str__(self):
        return f"{self.analysis_type} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"
    
    class Meta:
        ordering = ['-created_at']
    