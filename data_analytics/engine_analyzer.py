import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from io import BytesIO
import base64
import matplotlib
from scipy import stats
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
from sklearn.feature_selection import mutual_info_classif
from sklearn.preprocessing import StandardScaler
matplotlib.use('Agg')  # 非交互式后端

# 配置matplotlib中文字体
sns.set_theme(font_scale=1.2)
sns.set_style("whitegrid")
plt.rcParams["font.family"] = ["Microsoft YaHei", "SimHei"]

# IOTDB设备路径
IOTDB_DEVICE = "root.engine_data"
def analyze_engine_condition_features(df):
    """分析不同 engine_condition 状态下各参数的分布特征，返回统计结果和图片base64"""
    numerical_measurements = [
        "Engine_rpm", "Lub_oil_pressure", "Fuel_pressure",
        "Coolant_pressure", "lub_oil_temp", "Coolant_temp"
    ]
    condition_labels = {0: '正常', 1: '警告', 2: '危险'}
    result = {}
    # 分组统计
    condition_groups = df.groupby('Engine_Condition')
    result['counts'] = {cond: len(group) for cond, group in condition_groups}
    # 箱线图和密度图
    n_metrics = len(numerical_measurements)
    fig, axes = plt.subplots(n_metrics, 2, figsize=(14, n_metrics * 4))
    for i, metric in enumerate(numerical_measurements):
        ax_box = axes[i, 0]
        data = [df[df['Engine_Condition'] == cond][metric] for cond in sorted(df['Engine_Condition'].unique())]
        ax_box.boxplot(data, labels=[condition_labels.get(cond, cond) for cond in sorted(df['Engine_Condition'].unique())])
        ax_box.set_title(f'{metric} - 箱线图')
        ax_density = axes[i, 1]
        for cond in sorted(df['Engine_Condition'].unique()):
            subset = df[df['Engine_Condition'] == cond][metric]
            sns.kdeplot(subset, label=f'{condition_labels.get(cond, cond)}', ax=ax_density, fill=True, alpha=0.5)
        ax_density.set_title(f'{metric} - 密度分布')
        ax_density.legend()
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    buf = BytesIO()
    plt.savefig(buf, format='png', dpi=150)
    buf.seek(0)
    img_base64 = base64.b64encode(buf.getvalue()).decode('utf-8')
    plt.close(fig)
    result['plot'] = img_base64
    # 统计描述
    result['describe'] = {}
    for cond in sorted(df['Engine_Condition'].unique()):
        cond_df = df[df['Engine_Condition'] == cond]
        result['describe'][cond] = cond_df[numerical_measurements].describe().round(2).to_dict()
    # 显著性检验
    result['kruskal'] = {}
    for metric in numerical_measurements:
        groups = [df[df['Engine_Condition'] == cond][metric] for cond in sorted(df['Engine_Condition'].unique())]
        stat, p_value = stats.kruskal(*groups)
        result['kruskal'][metric] = {'p_value': p_value, 'significant': p_value < 0.05}
    return result

def analyze_mutual_information(df):
    X = df[["Engine_rpm", "Lub_oil_pressure", "Fuel_pressure",
            "Coolant_pressure", "lub_oil_temp", "Coolant_temp"]]
    y = df['Engine_Condition']
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    mi = mutual_info_classif(X_scaled, y, random_state=42)
    mi_df = pd.DataFrame({'feature': X.columns, 'mutual_information': mi}).sort_values('mutual_information', ascending=False)
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(mi_df['feature'], mi_df['mutual_information'], color='skyblue')
    ax.set_xlabel('Mutual Information')
    plt.tight_layout()
    buf = BytesIO()
    plt.savefig(buf, format='png', dpi=150)
    buf.seek(0)
    img_base64 = base64.b64encode(buf.getvalue()).decode('utf-8')
    plt.close(fig)
    return mi_df, img_base64

def analyze_feature_importance(df):
    X = df[["Engine_rpm", "Lub_oil_pressure", "Fuel_pressure",
            "Coolant_pressure", "lub_oil_temp", "Coolant_temp"]]
    y = df['Engine_Condition']
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    rf = RandomForestClassifier(n_estimators=100, random_state=42)
    rf.fit(X_train, y_train)
    y_pred = rf.predict(X_test)
    report = classification_report(y_test, y_pred, output_dict=True)
    importance_df = pd.DataFrame({'feature': X.columns, 'importance': rf.feature_importances_}).sort_values('importance', ascending=False)
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(importance_df['feature'], importance_df['importance'], color='lightgreen')
    ax.set_xlabel('Feature Importance')
    plt.tight_layout()
    buf = BytesIO()
    plt.savefig(buf, format='png', dpi=150)
    buf.seek(0)
    img_base64 = base64.b64encode(buf.getvalue()).decode('utf-8')
    plt.close(fig)
    return importance_df, report, img_base64

def analyze_correlations(df):
    numerical_measurements = [
        "Engine_rpm", "Lub_oil_pressure", "Fuel_pressure",
        "Coolant_pressure", "lub_oil_temp", "Coolant_temp"
    ]
    corr_matrix = df[numerical_measurements].corr()
    fig, ax = plt.subplots(figsize=(12, 10))
    mask = np.triu(np.ones_like(corr_matrix, dtype=bool))
    sns.heatmap(corr_matrix, mask=mask, annot=True, cmap='RdBu_r', center=0, square=True, fmt='.3f', cbar_kws={"shrink": .8}, ax=ax)
    plt.tight_layout()
    buf = BytesIO()
    plt.savefig(buf, format='png', dpi=150)
    buf.seek(0)
    img_base64 = base64.b64encode(buf.getvalue()).decode('utf-8')
    plt.close(fig)
    return corr_matrix, img_base64
