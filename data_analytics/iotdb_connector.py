from iotdb.Session import Session
from iotdb.utils.IoTDBConstants import TSDataType, TSEncoding, Compressor
import pandas as pd
from sqlalchemy import null
import numpy as np
from datetime import datetime

# -*- coding: utf-8 -*-
# 作者: 汤弋
# 邮箱: 185649066@qq.com
# 创建日期: 2025-09-06
# 功能描述: IOTDB连接和操作工具类
class IOTDBConnector:
    """IOTDB连接和操作工具类"""
    
    def __init__(self, host="127.0.0.1", port=6667, user="root", password="root"):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.session = None
    
    def connect(self):
        """建立与IOTDB的连接"""
        try:
            self.session = Session(self.host, self.port, self.user, self.password)
            self.session.open()
            return True
        except Exception as e:
            print(f"连接IOTDB失败: {str(e)}")
            return False
    
    def close(self):
        """关闭与IOTDB的连接"""
        if self.session and self.session.is_open:
            self.session.close()
    
    def create_time_series(self, device, measurements, data_types):
        """
        创建时间序列
        
        Args:
            device: 设备路径，如root.engine
            measurements: 测量值列表
            data_types: 数据类型列表，与测量值对应
        """
        try:
            encodings = [TSEncoding.PLAIN for _ in measurements]
            compressors = [Compressor.SNAPPY for _ in measurements]
            self.session.create_multi_time_series(
                [f"{device}.{m}" for m in measurements],
                data_types,
                encodings,
                compressors
            )
            return True
        except Exception as e:
            print(f"创建时间序列失败: {str(e)}")
            return False
    
    def insert_data_from_df(self, device, df, time_col="timestamp"):
        """
        从DataFrame插入数据到IOTDB
        
        Args:
            device: 设备路径
            df: 包含数据的DataFrame
            time_col: 时间戳列名
        """
        try:
            # 获取测量值列表（排除时间戳列）
            measurements = [col for col in df.columns if col != time_col]
            
            # 转换时间戳为毫秒
            df[time_col] = df[time_col].apply(
                lambda x: int(pd.to_datetime(x).timestamp() * 1000)
            )
            
            # 插入数据
            for _, row in df.iterrows():
                timestamp = int(row[time_col])
                values = [row[m] for m in measurements]
                self.session.insert_record(
                    device,
                    timestamp,
                    measurements,
                    [self._get_data_type(v) for v in values],
                    values
                )
            
            return True
        except Exception as e:
            print(f"插入数据失败: {str(e)}")
            return False
    
    def query_data(self, device, measurements, start_time, end_time):
        """
        查询指定时间范围内的数据
        
        Args:
            device: 设备路径
            measurements: 要查询的测量值列表
            start_time: 开始时间（毫秒时间戳或ISO字符串）
            end_time: 结束时间（毫秒时间戳或ISO字符串）
            
        Returns:
            DataFrame包含查询结果
        """
        try:
            # 转换时间为毫秒时间戳
            if isinstance(start_time, str):
                start_time = int(pd.to_datetime(start_time).timestamp() * 1000)
            if isinstance(end_time, str):
                end_time = int(pd.to_datetime(end_time).timestamp() * 1000)
            
            # 构建查询语句
            measurements_str = ", ".join([f"{m}" for m in measurements])
            query = f"SELECT {measurements_str} FROM {device} WHERE time >= {start_time} AND time <= {end_time}"
            # 执行查询
            session_data_set = self.session.execute_query_statement(query)
            
            # 转换结果为DataFrame
            column_names = ["timestamp"] + measurements
            data = []
            
            while session_data_set.has_next():
                record = session_data_set.next()
                timestamp = record.get_timestamp()
                values = [record.get_fields()[i].get_string_value() for i in range(len(measurements))]
                data.append([timestamp] + values)
            
            df = pd.DataFrame(data, columns=column_names)
            
            # 转换时间戳为datetime
            df["timestamp"] = pd.to_datetime(df["timestamp"], unit='ms')
            
            # 转换数值列
            for col in measurements:
                df[col] = pd.to_numeric(df[col], errors='coerce')
                
            return df
        except Exception as e:
            print(f"查询数据失败: {str(e)}")
            return None
        
    def query_data(self, device, measurements):
        """
        查询指定时间范围内的数据
        
        Args:
            device: 设备路径
            measurements: 要查询的测量值列表
            
        Returns:
            DataFrame包含查询结果
        """
        try:
            
            # 构建查询语句
            measurements_str = ", ".join([f"{m}" for m in measurements])
            query = f"SELECT {measurements_str} FROM {device}"
            # 执行查询
            session_data_set = self.session.execute_query_statement(query)
            
            # 转换结果为DataFrame
            column_names = ["timestamp"] + measurements
            data = []
            
            while session_data_set.has_next():
                record = session_data_set.next()
                timestamp = record.get_timestamp()
                values = [record.get_fields()[i].get_string_value() for i in range(len(measurements))]
                data.append([timestamp] + values)
            
            df = pd.DataFrame(data, columns=column_names)
            
            # 转换时间戳为datetime
            df["timestamp"] = pd.to_datetime(df["timestamp"], unit='ms')
            
            # 转换数值列
            for col in measurements:
                df[col] = pd.to_numeric(df[col], errors='coerce')
                
            return df
        except Exception as e:
            print(f"查询数据失败: {str(e)}")
            return None
    
    def get_all_measurements(self, device):
        """获取设备的所有测量值"""
        try:
            query = f"SHOW TIMESERIES {device}.*"
            session_data_set = self.session.execute_query_statement(query)
            
            measurements = []
            while session_data_set.has_next():
                record = session_data_set.next()
                measurements.append(record.get_fields()[0].get_string_value().split('.')[-1])
                
            return measurements
        except Exception as e:
            print(f"获取测量值失败: {str(e)}")
            return []
    
    def _get_data_type(self, value):
        """根据值推断数据类型"""
        if isinstance(value, bool):
            return TSDataType.BOOLEAN
        elif isinstance(value, int):
            return TSDataType.INT64
        elif isinstance(value, float):
            return TSDataType.DOUBLE
        elif isinstance(value, str):
            return TSDataType.TEXT
        else:
            return TSDataType.DOUBLE  # 默认类型
    