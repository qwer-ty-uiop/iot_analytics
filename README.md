# HIT2025大数据综合实践：基于时序数据库IoTDB的可视化分析项目

>Apache IoTDB 是一体化收集、存储、管理与分析物联网时序数据的软件系统。完成如下任务：

1. 安装IOTDB最新版；
2. 导入数据集1：engine_data.csv（自行添加时间戳）
3. 编写程序，统计分析每个测量值（属性）的分布特点，用直方图表示；
4. 分析各个属性之间的相关性，给出结论和分析依据；
5. 采用适当的方法，分析Engine Condition的特征，设计表现特征的形式。

>e.g. Engine Condition=0的情况下，Engine rpm和Fuel pressure的分布等。

基于Web架构（Django）集成上述功能，页面功能包括：数据导入（csv文件到IOTDB）、显示多个属性曲线（按照时间段选择）、直方图、相关性分析、Engine Condition的特征展示。
