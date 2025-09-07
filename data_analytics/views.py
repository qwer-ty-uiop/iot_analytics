import os
from tkinter import N
import pandas as pd
from sqlalchemy import null
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from io import BytesIO, StringIO
from PIL import Image
import base64
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib import messages
from django.conf import settings
from django.utils import timezone
from .models import UploadedFile, AnalysisResult
from .iotdb_connector import IOTDBConnector
import matplotlib
matplotlib.use('Agg')  # 非交互式后端

# 配置matplotlib中文字体
sns.set_theme(font_scale=1.2)
sns.set_style("whitegrid")
plt.rcParams["font.family"] = ["Microsoft YaHei", "SimHei", "Heiti TC"]

# IOTDB设备路径
IOTDB_DEVICE = "root.engine_data"

# -*- coding: utf-8 -*-
# 作者: 汤弋
# 邮箱: 185649066@qq.com
# 创建日期: 2025-09-06
# 功能描述: 用户请求处理
def home(request):
    """首页视图"""
    uploaded_files = UploadedFile.objects.all()[:5]
    recent_analyses = AnalysisResult.objects.all()[:5]
    
    context = {
        'uploaded_files': uploaded_files,
        'recent_analyses': recent_analyses,
    }
    return render(request, 'data_analytics/home.html', context)

def upload_file(request):
    """文件上传视图"""
    if request.method == 'POST' and request.FILES.get('csv_file'):
        csv_file = request.FILES['csv_file']
        
        # 验证文件类型
        if not csv_file.name.endswith('.csv'):
            messages.error(request, '请上传CSV格式的文件')
            return redirect('upload_file')
        
        # 验证文件大小
        if csv_file.size > settings.UPLOAD_FILE_MAX_SIZE:
            messages.error(request, f'文件大小不能超过{settings.UPLOAD_FILE_MAX_SIZE/1024/1024:.1f}MB')
            return redirect('upload_file')
        
        # 保存文件
        try:
            uploaded_file = UploadedFile(
                file_name=csv_file.name,
                file_path=csv_file
            )
            uploaded_file.save()
            messages.success(request, f'文件 {csv_file.name} 上传成功')
            return redirect('file_detail', file_id=uploaded_file.id)
        except Exception as e:
            messages.error(request, f'文件上传失败: {str(e)}')
            return redirect('upload_file')
    
    return render(request, 'data_analytics/upload_file.html')

def file_detail(request, file_id):
    """文件详情和处理视图"""
    uploaded_file = get_object_or_404(UploadedFile, id=file_id)
    
    # 读取CSV文件内容（预览）
    try:
        df = pd.read_csv(uploaded_file.file_path)
        # 如果没有时间戳列，添加一个
        if 'timestamp' not in df.columns and 'time' not in df.columns:
            df['timestamp'] = pd.date_range(start=timezone.now(), periods=len(df), freq='s')
        
        preview_data = df.head(10).to_html(classes='table table-striped', index=False)
        columns = df.columns.tolist()
    except Exception as e:
        preview_data = f'无法读取文件内容: {str(e)}'
        columns = []
    
    context = {
        'file': uploaded_file,
        'preview_data': preview_data,
        'columns': columns,
    }
    return render(request, 'data_analytics/file_detail.html', context)

def import_to_iotdb(request, file_id):
    """将CSV文件导入到IOTDB"""
    uploaded_file = get_object_or_404(UploadedFile, id=file_id)
    
    try:
        # 读取CSV文件
        df = pd.read_csv(uploaded_file.file_path)
        
        # 确保有时间戳列
        time_col = 'timestamp'
        if time_col not in df.columns:
            if 'time' in df.columns:
                time_col = 'time'
            else:
                # 添加时间戳列
                df['timestamp'] = pd.date_range(start=timezone.now(), periods=len(df), freq='s')
                time_col = 'timestamp'
        
        # 连接IOTDB并导入数据
        connector = IOTDBConnector()
        if not connector.connect():
            messages.error(request, '无法连接到IOTDB，请检查服务是否运行')
            return redirect('file_detail', file_id=file_id)
        
        # 获取测量值列表（排除时间戳列）
        measurements = [col for col in df.columns if col != time_col]
        
        # 创建时间序列（如果不存在）
        data_types = [connector._get_data_type(df[col].iloc[0]) for col in measurements]
        connector.create_time_series(IOTDB_DEVICE, measurements, data_types)
        
        # 插入数据
        success = connector.insert_data_from_df(IOTDB_DEVICE, df, time_col)
        connector.close()
        
        if success:
            uploaded_file.imported_to_iotdb = True
            uploaded_file.import_time = timezone.now()
            uploaded_file.save()
            messages.success(request, '数据已成功导入到IOTDB')
        else:
            messages.error(request, '导入IOTDB失败')
            
    except Exception as e:
        messages.error(request, f'导入失败: {str(e)}')
    
    return redirect('file_detail', file_id=file_id)

def plot_attribute_curves(request):
    """属性曲线展示视图"""
    # 获取所有测量值
    connector = IOTDBConnector()
    connector.connect()
    measurements = connector.get_all_measurements(IOTDB_DEVICE)
    connector.close()
    
    selected_measurements = request.GET.getlist('measurements', [])
    start_time = request.GET.get('start_time', '')
    end_time = request.GET.get('end_time', '')
    
    plot_url = None
    
    if selected_measurements and start_time and end_time:
        try:
            # 从IOTDB查询数据
            connector = IOTDBConnector()
            connector.connect()
            df = connector.query_data(
                IOTDB_DEVICE,
                selected_measurements,
                start_time,
                end_time
            )
            connector.close()
            
            if df is not None and not df.empty:
                # 创建图表
                fig, ax = plt.subplots(figsize=(12, 6))
                
                for measurement in selected_measurements:
                    ax.plot(df['timestamp'], df[measurement], label=measurement)
                
                ax.set_title('属性随时间变化曲线')
                ax.set_xlabel('时间')
                ax.set_ylabel('值')
                ax.legend()
                plt.xticks(rotation=45)
                plt.tight_layout()
                
                # 保存图表到内存
                buf = BytesIO()
                plt.savefig(buf, format='png', bbox_inches='tight', dpi=150)
                buf.seek(0)
                
                # 转换为图片URL
                img = Image.open(buf)
                img_byte_arr = BytesIO()
                img.save(img_byte_arr, format='PNG')
                img_byte_arr.seek(0)
                plot_url = base64.b64encode(img_byte_arr.getvalue()).decode('utf-8')
                
                # 保存分析结果
                AnalysisResult.objects.create(
                    analysis_type='attribute_curve',
                    parameters={
                        'measurements': selected_measurements,
                        'start_time': start_time,
                        'end_time': end_time
                    }
                )
                
        except Exception as e:
            messages.error(request, f'生成图表失败: {str(e)}')
    
    context = {
        'measurements': measurements,
        'selected_measurements': selected_measurements,
        'start_time': start_time,
        'end_time': end_time,
        'plot_url': plot_url,
    }
    return render(request, 'data_analytics/attribute_curves.html', context)

def histogram_analysis(request):
    """直方图分析视图"""
    # 获取所有测量值
    connector = IOTDBConnector()
    connector.connect()
    measurements = connector.get_all_measurements(IOTDB_DEVICE)
    connector.close()
    
    selected_measurement = request.GET.get('measurement', '')
    bins = int(request.GET.get('bins', 20))
    start_time = request.GET.get('start_time', '')
    end_time = request.GET.get('end_time', '')
    
    plot_url = None
    distribution_stats = None
    
    if selected_measurement and start_time and end_time:
        try:
            # 从IOTDB查询数据
            connector = IOTDBConnector()
            connector.connect()
            df = connector.query_data(
                IOTDB_DEVICE,
                [selected_measurement],
                start_time,
                end_time
            )
            connector.close()
            
            if df is not None and not df.empty and selected_measurement in df.columns:
                # 创建直方图
                fig, ax = plt.subplots(figsize=(10, 6))
                sns.histplot(data=df, x=selected_measurement, bins=bins, kde=True, ax=ax)
                
                ax.set_title(f'{selected_measurement} 分布直方图')
                ax.set_xlabel(selected_measurement)
                ax.set_ylabel('频数')
                plt.tight_layout()
                
                # 保存图表到内存
                buf = BytesIO()
                plt.savefig(buf, format='png', bbox_inches='tight', dpi=150)
                buf.seek(0)
                
                # 转换为图片URL
                img = Image.open(buf)
                img_byte_arr = BytesIO()
                img.save(img_byte_arr, format='PNG')
                img_byte_arr.seek(0)
                plot_url = base64.b64encode(img_byte_arr.getvalue()).decode('utf-8')
                
                # 计算分布特征
                data = df[selected_measurement].dropna()
                distribution_stats = {
                    'mean': float(data.mean()),
                    'median': float(data.median()),
                    'std': float(data.std()),
                    'min': float(data.min()),
                    'max': float(data.max()),
                    'count': int(data.count())
                }
                # 保存分析结果
                AnalysisResult.objects.create(
                    analysis_type='histogram',
                    parameters={
                        'measurement': selected_measurement,
                        'bins': bins,
                        'start_time': start_time,
                        'end_time': end_time
                    },
                    result_data=distribution_stats
                )
                
        except Exception as e:
            messages.error(request, f'生成直方图失败: {str(e)}')
            distribution_stats = None
    else:
        distribution_stats = None
    
    context = {
        'measurements': measurements,
        'selected_measurement': selected_measurement,
        'bins': bins,
        'start_time': start_time,
        'end_time': end_time,
        'plot_url': plot_url,
        'distribution_stats': distribution_stats,
    }
    return render(request, 'data_analytics/histogram_analysis.html', context)

def correlation_analysis(request):
    """相关性分析视图"""
    # 获取所有测量值
    connector = IOTDBConnector()
    connector.connect()
    measurements = connector.get_all_measurements(IOTDB_DEVICE)
    connector.close()
    
    # 排除非数值型的Engine Condition（如果存在）
    selected_measurements = [m for m in measurements if m.lower() != 'engine condition']
    start_time = request.GET.get('start_time', '')
    end_time = request.GET.get('end_time', '')
    
    corr_plot_url = None
    heatmap_plot_url = None
    correlation_results = None
    
    if selected_measurements and start_time and end_time:
        try:
            # 从IOTDB查询数据
            connector = IOTDBConnector()
            connector.connect()
            df = connector.query_data(
                IOTDB_DEVICE,
                selected_measurements,
                start_time,
                end_time
            )
            connector.close()
            
            if df is not None and not df.empty:
                # 计算相关性
                corr_matrix = df[selected_measurements].corr()
                correlation_results = corr_matrix.to_dict()
                print(correlation_results)
                # 创建相关性热图
                fig, ax = plt.subplots(figsize=(12, 10))
                sns.heatmap(corr_matrix, annot=True, cmap='coolwarm', vmin=-1, vmax=1, ax=ax)
                ax.set_title('属性相关性热图')
                plt.tight_layout()
                
                # 保存热图
                buf = BytesIO()
                plt.savefig(buf, format='png', bbox_inches='tight', dpi=150)
                buf.seek(0)
                
                img = Image.open(buf)
                img_byte_arr = BytesIO()
                img.save(img_byte_arr, format='PNG')
                img_byte_arr.seek(0)
                heatmap_plot_url = base64.b64encode(img_byte_arr.getvalue()).decode('utf-8')
                
                # 保存分析结果
                AnalysisResult.objects.create(
                    analysis_type='correlation',
                    parameters={
                        'measurements': selected_measurements,
                        'start_time': start_time,
                        'end_time': end_time
                    },
                    result_data=correlation_results
                )
                
        except Exception as e:
            messages.error(request, f'相关性分析失败: {str(e)}')
    
    context = {
        'measurements': measurements,
        'selected_measurements': selected_measurements,
        'start_time': start_time,
        'end_time': end_time,
        'corr_plot_url': corr_plot_url,
        'heatmap_plot_url': heatmap_plot_url,
        'correlation_results': correlation_results,
    }
    return render(request, 'data_analytics/correlation_analysis.html', context)

def engine_condition_analysis(request):
    """发动机状态特征分析视图"""
    # 获取所有测量值
    connector = IOTDBConnector()
    connector.connect()
    measurements = connector.get_all_measurements(IOTDB_DEVICE)
    connector.close()
    
    # 检查是否存在Engine Condition属性
    condition_measure = None
    for m in measurements:
        if 'engine' in m.lower() and 'condition' in m.lower():
            condition_measure = m
            break
    
    selected_measurement = request.GET.get('measurement', '')
    start_time = request.GET.get('start_time', '')
    end_time = request.GET.get('end_time', '')
    
    plot_url = None
    stats_by_condition = None
    
    if condition_measure and selected_measurement and start_time and end_time:
        try:
            # 需要同时查询状态和选中的测量值
            query_measurements = [condition_measure, selected_measurement]
            
            # 从IOTDB查询数据
            connector = IOTDBConnector()
            connector.connect()
            df = connector.query_data(
                IOTDB_DEVICE,
                query_measurements,
                start_time,
                end_time
            )
            connector.close()
            
            if df is not None and not df.empty:
                # 确保状态是整数类型
                df[condition_measure] = df[condition_measure].astype(int)
                
                # 按发动机状态分组统计
                stats_by_condition = df.groupby(condition_measure)[selected_measurement].agg(
                    ['count', 'mean', 'median', 'std', 'min', 'max']
                ).to_dict()
                
                # 创建按状态分布的图表
                fig, ax = plt.subplots(figsize=(12, 6))
                sns.boxplot(x=condition_measure, y=selected_measurement, data=df, ax=ax)
                
                ax.set_title(f'{selected_measurement} 在不同发动机状态下的分布')
                ax.set_xlabel('发动机状态')
                ax.set_ylabel(selected_measurement)
                plt.tight_layout()
                
                # 保存图表
                buf = BytesIO()
                plt.savefig(buf, format='png', bbox_inches='tight', dpi=150)
                buf.seek(0)
                
                img = Image.open(buf)
                img_byte_arr = BytesIO()
                img.save(img_byte_arr, format='PNG')
                img_byte_arr.seek(0)
                plot_url = base64.b64encode(img_byte_arr.getvalue()).decode('utf-8')
                
                # 保存分析结果
                AnalysisResult.objects.create(
                    analysis_type='engine_condition',
                    parameters={
                        'condition_measure': condition_measure,
                        'measurement': selected_measurement,
                        'start_time': start_time,
                        'end_time': end_time
                    },
                    result_data=stats_by_condition
                )
                
        except Exception as e:
            messages.error(request, f'发动机状态分析失败: {str(e)}')
    
    context = {
        'condition_available': bool(condition_measure),
        'condition_measure': condition_measure,
        'measurements': [m for m in measurements if m != condition_measure],
        'selected_measurement': selected_measurement,
        'start_time': start_time,
        'end_time': end_time,
        'plot_url': plot_url,
        'stats_by_condition': stats_by_condition,
    }
    return render(request, 'data_analytics/engine_condition_analysis.html', context)
    