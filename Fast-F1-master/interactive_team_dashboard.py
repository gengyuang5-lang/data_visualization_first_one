"""
交互式车队组建分析仪表盘 - HTML版本
====================================
基于Plotly和Dash创建的完全交互式HTML仪表盘
支持缩放、悬停、筛选等交互功能
"""

import dash
from dash import dcc, html, Input, Output, State
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
import fastf1
import fastf1.plotting

print("="*60)
print("交互式车队组建分析仪表盘 - HTML版本")
print("="*60)
print("\n正在加载数据，这可能需要几分钟...")

# ============================================================================
# 数据收集：分析多个赛季和赛道
# ============================================================================

SEASON = 2024
TRACKS_TO_ANALYZE = [
    ("Bahrain", "巴林"),
    ("Monaco", "摩纳哥"),
    ("Silverstone", "银石"),
    ("Monza", "蒙扎"),
    ("Suzuka", "铃鹿"),
    ("Singapore", "新加坡"),
]

driver_stats = {}
track_stats = {}
driver_track_performance = {}

print("\n1. 收集车手和赛道数据...")

for track_name, track_name_cn in TRACKS_TO_ANALYZE:
    try:
        print(f"   加载 {track_name_cn} ({track_name})...")
        
        quali = fastf1.get_session(SEASON, track_name, 'Q')
        quali.load(telemetry=False, weather=False)
        
        race = fastf1.get_session(SEASON, track_name, 'R')
        # 需要加载telemetry来获取速度数据
        race.load(telemetry=True, weather=False)
        
        # 分析排位赛表现
        quali_laps = quali.laps.pick_quicklaps()
        if len(quali_laps) > 0:
            fastest_lap = quali_laps.pick_fastest()
            pole_time = fastest_lap['LapTime']
            
            for driver_num in quali.drivers:
                driver_abb = quali.get_driver(driver_num)['Abbreviation']
                driver_laps = quali_laps.pick_drivers(driver_num)
                
                if len(driver_laps) > 0:
                    driver_fastest = driver_laps.pick_fastest()
                    time_delta = (driver_fastest['LapTime'] - pole_time).total_seconds()
                    
                    if driver_abb not in driver_track_performance:
                        driver_track_performance[driver_abb] = {}
                    
                    if track_name not in driver_track_performance[driver_abb]:
                        driver_track_performance[driver_abb][track_name] = {
                            'quali_delta': time_delta,
                            'quali_pos': driver_fastest.get('Position', np.nan),
                            'race_pos': np.nan,
                            'race_pace': np.nan,
                        }
                    else:
                        driver_track_performance[driver_abb][track_name]['quali_delta'] = time_delta
                        driver_track_performance[driver_abb][track_name]['quali_pos'] = driver_fastest.get('Position', np.nan)
        
        # 分析正赛表现
        race_laps = race.laps.pick_quicklaps()
        if len(race_laps) > 0:
            race_pace = race_laps.groupby('Driver')['LapTime'].mean()
            fastest_pace = race_pace.min()
            
            for driver_num in race.drivers:
                driver_abb = race.get_driver(driver_num)['Abbreviation']
                
                if driver_abb in driver_track_performance and track_name in driver_track_performance[driver_abb]:
                    driver_pace = race_pace.get(driver_abb, pd.NaT)
                    if pd.notna(driver_pace):
                        pace_delta = (driver_pace - fastest_pace).total_seconds()
                        driver_track_performance[driver_abb][track_name]['race_pace'] = pace_delta
                    
                    driver_result = race.results[race.results['Abbreviation'] == driver_abb]
                    if len(driver_result) > 0:
                        driver_track_performance[driver_abb][track_name]['race_pos'] = driver_result.iloc[0].get('Position', np.nan)
        
        # 赛道特性分析
        if len(race_laps) > 0:
            fastest_lap_race = race_laps.pick_fastest()
            if pd.notna(fastest_lap_race['LapTime']):
                try:
                    # 如果telemetry还没有加载，尝试加载
                    if not fastest_lap_race.has_telemetry:
                        fastest_lap_race.load_telemetry()
                    
                    tel = fastest_lap_race.get_telemetry()
                    
                    if tel is not None and len(tel) > 0 and 'Speed' in tel.columns:
                        avg_speed = tel['Speed'].mean()
                        max_speed = tel['Speed'].max()
                        min_speed = tel['Speed'].min()
                        speed_variance = tel['Speed'].std()
                        high_speed_ratio = (tel['Speed'] > avg_speed).sum() / len(tel)
                        
                        track_stats[track_name] = {
                            'name_cn': track_name_cn,
                            'avg_speed': avg_speed,
                            'max_speed': max_speed,
                            'min_speed': min_speed,
                            'speed_variance': speed_variance,
                            'high_speed_ratio': high_speed_ratio,
                            'track_type': 'High Speed' if avg_speed > 180 else 'Technical' if avg_speed < 150 else 'Mixed'
                        }
                    else:
                        # 如果telemetry数据不可用，尝试从race.telemetry获取
                        if hasattr(race, 'car_data') and race.car_data is not None:
                            all_car_data = race.car_data
                            if len(all_car_data) > 0 and 'Speed' in all_car_data.columns:
                                avg_speed = all_car_data['Speed'].mean()
                                track_stats[track_name] = {
                                    'name_cn': track_name_cn,
                                    'avg_speed': avg_speed,
                                    'max_speed': all_car_data['Speed'].max(),
                                    'min_speed': all_car_data['Speed'].min(),
                                    'speed_variance': all_car_data['Speed'].std(),
                                    'high_speed_ratio': (all_car_data['Speed'] > avg_speed).sum() / len(all_car_data),
                                    'track_type': 'High Speed' if avg_speed > 180 else 'Technical' if avg_speed < 150 else 'Mixed'
                                }
                            else:
                                raise Exception("Telemetry数据中无Speed列")
                        else:
                            raise Exception("无法获取telemetry数据")
                except Exception as e:
                    print(f"   警告: {track_name_cn} 速度数据加载失败 - {str(e)}")
                    track_stats[track_name] = {
                        'name_cn': track_name_cn,
                        'avg_speed': np.nan,
                        'track_type': 'Unknown'
                    }
        
    except Exception as e:
        print(f"   警告: {track_name} 数据加载失败 - {str(e)}")
        continue

print(f"\n数据收集完成！分析了 {len(track_stats)} 条赛道")

# ============================================================================
# 计算车手综合评分
# ============================================================================

print("\n2. 计算车手综合评分...")

driver_scores = {}

for driver_abb, tracks in driver_track_performance.items():
    quali_scores = []
    race_scores = []
    consistency_scores = []
    
    for track_name, perf in tracks.items():
        if 'quali_delta' in perf and pd.notna(perf['quali_delta']):
            quali_score = max(0, 100 - perf['quali_delta'] * 10)
            quali_scores.append(quali_score)
        
        if 'race_pace' in perf and pd.notna(perf['race_pace']):
            race_score = max(0, 100 - perf['race_pace'] * 5)
            race_scores.append(race_score)
    
    if quali_scores:
        avg_quali = np.mean(quali_scores)
    else:
        avg_quali = 0
    
    if race_scores:
        avg_race = np.mean(race_scores)
        consistency = max(0, 100 - np.std(race_scores) * 2)
    else:
        avg_race = 0
        consistency = 0
    
    overall_score = avg_quali * 0.4 + avg_race * 0.5 + consistency * 0.1
    
    driver_scores[driver_abb] = {
        'quali_score': avg_quali,
        'race_score': avg_race,
        'consistency': consistency,
        'overall': overall_score,
        'tracks_analyzed': len(tracks)
    }

print("数据准备完成！正在启动交互式仪表盘...")

# ============================================================================
# 创建Dash应用
# ============================================================================

app = dash.Dash(__name__, suppress_callback_exceptions=True)

# 定义颜色方案
COLORS = {
    'background': '#0A0A0A',
    'card': '#1A1A1A',
    'text': '#E0E0E0',
    'primary': '#FF1801',
    'secondary': '#FFFFFF',
    'accent': '#00D2BE',
    'grid': '#333333',
}

# 准备数据用于图表
top_drivers = sorted(driver_scores.items(), key=lambda x: x[1]['overall'], reverse=True)[:10]
driver_names = [d[0] for d in top_drivers]
quali_scores = [d[1]['quali_score'] for d in top_drivers]
race_scores = [d[1]['race_score'] for d in top_drivers]
overall_scores = [d[1]['overall'] for d in top_drivers]
consistency_scores = [d[1]['consistency'] for d in top_drivers]

# 热力图数据
heatmap_tracks = [t[0] for t in TRACKS_TO_ANALYZE if t[0] in track_stats]
heatmap_drivers = driver_names[:12]
heatmap_data = []
for driver in heatmap_drivers:
    row = []
    for track in heatmap_tracks:
        if driver in driver_track_performance and track in driver_track_performance[driver]:
            perf = driver_track_performance[driver][track]
            if 'quali_delta' in perf and 'race_pace' in perf:
                quali = perf['quali_delta'] if pd.notna(perf['quali_delta']) else 5.0
                race = perf['race_pace'] if pd.notna(perf['race_pace']) else 5.0
                score = 100 - (quali + race) * 3
                row.append(max(0, min(100, score)))
            else:
                row.append(np.nan)
        else:
            row.append(np.nan)
    heatmap_data.append(row)

heatmap_track_names_cn = [track_stats[t]['name_cn'] for t in heatmap_tracks]

# 赛道统计数据
track_names_cn = heatmap_track_names_cn
avg_speeds = [track_stats[t].get('avg_speed', 0) for t in heatmap_tracks]

# ============================================================================
# 创建图表函数
# ============================================================================

def create_driver_comparison_chart():
    """车手综合能力对比图"""
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        name='排位赛能力',
        x=driver_names,
        y=quali_scores,
        marker_color='#FF6B6B',
        text=[f'{s:.1f}' for s in quali_scores],
        textposition='outside',
    ))
    
    fig.add_trace(go.Bar(
        name='正赛节奏',
        x=driver_names,
        y=race_scores,
        marker_color='#4ECDC4',
        text=[f'{s:.1f}' for s in race_scores],
        textposition='outside',
    ))
    
    fig.add_trace(go.Bar(
        name='综合评分',
        x=driver_names,
        y=overall_scores,
        marker_color=COLORS['primary'],
        text=[f'{s:.1f}' for s in overall_scores],
        textposition='outside',
    ))
    
    fig.update_layout(
        title='车手综合能力对比',
        xaxis_title='车手',
        yaxis_title='评分 (0-100)',
        barmode='group',
        plot_bgcolor=COLORS['card'],
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=400,
        hovermode='x unified',
    )
    
    return fig

def create_heatmap_chart():
    """车手在不同赛道的表现热力图"""
    fig = go.Figure(data=go.Heatmap(
        z=heatmap_data,
        x=heatmap_track_names_cn,
        y=heatmap_drivers,
        colorscale='RdYlGn_r',
        text=[[f'{v:.0f}' if not np.isnan(v) else '' for v in row] for row in heatmap_data],
        texttemplate='%{text}',
        textfont={"size": 11, "color": "black"},
        colorbar=dict(title="表现评分"),
        hoverongaps=False,
    ))
    
    fig.update_layout(
        title='车手在不同赛道的表现热力图',
        xaxis_title='赛道',
        yaxis_title='车手',
        plot_bgcolor=COLORS['card'],
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=500,
    )
    
    return fig

def create_track_characteristics_chart():
    """赛道特性分析图"""
    # 过滤掉NaN值的数据
    valid_tracks = []
    valid_speeds = []
    valid_colors = []
    valid_names = []
    
    colors_map = {'High Speed': '#FF4444', 'Technical': '#4444FF', 
                  'Mixed': '#44FF44', 'Unknown': '#888888'}
    
    for track, name_cn in zip(heatmap_tracks, track_names_cn):
        if track in track_stats:
            speed = track_stats[track].get('avg_speed', np.nan)
            if pd.notna(speed) and not np.isnan(speed) and speed > 0:
                valid_tracks.append(track)
                valid_speeds.append(speed)
                valid_names.append(name_cn)
                track_type = track_stats[track].get('track_type', 'Unknown')
                valid_colors.append(colors_map.get(track_type, '#888888'))
    
    if len(valid_speeds) == 0:
        # 如果没有有效数据，创建一个空图表并显示提示
        fig = go.Figure()
        fig.add_annotation(
            x=0.5, y=0.5,
            xref='paper', yref='paper',
            text='暂无速度数据<br>正在加载telemetry数据...',
            showarrow=False,
            font=dict(size=16, color=COLORS['text'])
        )
        fig.update_layout(
            title='赛道特性 - 平均速度',
            xaxis_title='平均速度 (km/h)',
            plot_bgcolor=COLORS['card'],
            paper_bgcolor=COLORS['background'],
            font=dict(color=COLORS['text'], size=12),
            height=350,
        )
        return fig
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        x=valid_speeds,
        y=valid_names,
        orientation='h',
        marker_color=valid_colors,
        text=[f'{s:.0f} km/h' for s in valid_speeds],
        textposition='outside',
        hovertemplate='<b>%{y}</b><br>平均速度: %{x:.0f} km/h<extra></extra>',
    ))
    
    fig.update_layout(
        title='赛道特性 - 平均速度',
        xaxis_title='平均速度 (km/h)',
        yaxis=dict(autorange='reversed'),
        plot_bgcolor=COLORS['card'],
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=350,
    )
    
    return fig

def create_scatter_chart():
    """车手排位赛 vs 正赛表现散点图"""
    all_quali = []
    all_race = []
    all_drivers = []
    
    for driver, scores in driver_scores.items():
        if scores['quali_score'] > 0 and scores['race_score'] > 0:
            all_quali.append(scores['quali_score'])
            all_race.append(scores['race_score'])
            all_drivers.append(driver)
    
    fig = go.Figure()
    
    # 添加对角线（先添加，这样会在图例中排在后面）
    fig.add_trace(go.Scatter(
        x=[0, 100],
        y=[0, 100],
        mode='lines',
        line=dict(dash='dash', color='red', width=2),
        name='平衡线',
        showlegend=True,
        legendgroup='line',
    ))
    
    # 添加散点图
    fig.add_trace(go.Scatter(
        x=all_quali,
        y=all_race,
        mode='markers',
        text=all_drivers,
        marker=dict(
            size=15,
            color=all_quali,
            colorscale='Viridis',
            showscale=True,
            colorbar=dict(
                title=dict(text="排位赛评分", side="right"),
                x=1.15,  # 将colorbar移到更右侧
                len=0.6,
                thickness=15,
            ),
            line=dict(width=2, color='white'),
            cmin=min(all_quali) if all_quali else 0,
            cmax=max(all_quali) if all_quali else 100,
        ),
        hovertemplate='<b>%{text}</b><br>排位赛: %{x:.1f}<br>正赛: %{y:.1f}<extra></extra>',
        name='车手',
        showlegend=False,
    ))
    
    # 添加车手标签，使用注释而不是文本模式，避免重叠
    # 只标注部分重要车手，减少重叠
    important_drivers = ['VER', 'HAM', 'LEC', 'PER', 'RUS', 'NOR', 'ALO', 'SAI']
    for i, driver in enumerate(all_drivers):
        if driver in important_drivers or i % 3 == 0:  # 标注重要车手或每隔3个
            fig.add_annotation(
                x=all_quali[i],
                y=all_race[i],
                text=driver,
                showarrow=False,
                xshift=10,
                yshift=10,
                font=dict(size=9, color=COLORS['text']),
                bgcolor=COLORS['card'],
                bordercolor=COLORS['grid'],
                borderwidth=1,
                opacity=0.8,
            )
    
    fig.update_layout(
        title='车手能力分布：排位赛 vs 正赛',
        xaxis_title='排位赛能力评分',
        yaxis_title='正赛节奏评分',
        plot_bgcolor=COLORS['card'],
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=450,
        hovermode='closest',
        legend=dict(
            x=1.02,
            y=1,
            xanchor='left',
            yanchor='top',
            bgcolor=COLORS['card'],
            bordercolor=COLORS['grid'],
            borderwidth=1,
        ),
        margin=dict(r=150),  # 增加右侧边距，为colorbar和图例留出空间
    )
    
    return fig

def create_track_type_boxplot():
    """赛道类型 vs 车手表现箱线图"""
    track_type_performance = {'High Speed': [], 'Technical': [], 'Mixed': []}
    
    # 收集所有车手的数据，不限于heatmap_drivers
    for driver_abb in driver_track_performance.keys():
        for track in heatmap_tracks:
            if track in track_stats:
                track_type = track_stats[track].get('track_type', 'Unknown')
                # 如果track_type不在字典中，可能是'Unknown'，我们也需要处理
                if track_type in track_type_performance:
                    if driver_abb in driver_track_performance and track in driver_track_performance[driver_abb]:
                        perf = driver_track_performance[driver_abb][track]
                        if 'quali_delta' in perf and pd.notna(perf['quali_delta']):
                            performance_score = 100 - perf['quali_delta'] * 10
                            # 确保评分在合理范围内
                            performance_score = max(0, min(100, performance_score))
                            track_type_performance[track_type].append(performance_score)
                # 如果track_type是Unknown但track_stats中有数据，尝试从avg_speed推断
                elif track_type == 'Unknown' and 'avg_speed' in track_stats[track]:
                    avg_speed = track_stats[track].get('avg_speed', np.nan)
                    if pd.notna(avg_speed) and not np.isnan(avg_speed):
                        # 根据平均速度推断赛道类型
                        if avg_speed > 180:
                            inferred_type = 'High Speed'
                        elif avg_speed < 150:
                            inferred_type = 'Technical'
                        else:
                            inferred_type = 'Mixed'
                        
                        if driver_abb in driver_track_performance and track in driver_track_performance[driver_abb]:
                            perf = driver_track_performance[driver_abb][track]
                            if 'quali_delta' in perf and pd.notna(perf['quali_delta']):
                                performance_score = 100 - perf['quali_delta'] * 10
                                performance_score = max(0, min(100, performance_score))
                                track_type_performance[inferred_type].append(performance_score)
    
    fig = go.Figure()
    
    colors_box = {'High Speed': '#FF6B6B', 'Technical': '#4ECDC4', 'Mixed': '#FFE66D'}
    box_data = []
    box_labels = []
    box_colors = []
    
    for track_type, performances in track_type_performance.items():
        if len(performances) > 0:
            box_data.append(performances)
            box_labels.append(f"{track_type}\n({len(performances)}数据点)")
            box_colors.append(colors_box[track_type])
    
    # 使用正确的方式创建箱线图
    if box_data:
        for i, (performances, label, color) in enumerate(zip(box_data, box_labels, box_colors)):
            fig.add_trace(go.Box(
                y=performances,
                name=label,
                boxmean='sd',
                marker_color=color,
                fillcolor=color,
                opacity=0.7,
                line=dict(color='white', width=2),
                boxpoints='outliers',  # 显示离群点
            ))
    else:
        # 如果没有数据，显示提示
        fig.add_annotation(
            x=0.5, y=0.5,
            xref='paper', yref='paper',
            text='暂无数据<br>正在加载数据...',
            showarrow=False,
            font=dict(size=16, color=COLORS['text'])
        )
    
    fig.update_layout(
        title='不同赛道类型下车手表现分布',
        yaxis_title='表现评分',
        xaxis=dict(title='赛道类型', showgrid=True),
        plot_bgcolor=COLORS['card'],
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=400,
        showlegend=False,
    )
    
    return fig

def create_consistency_chart():
    """车手一致性分析图"""
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        x=consistency_scores,
        y=driver_names,
        orientation='h',
        marker=dict(
            color=consistency_scores,
            colorscale='RdYlGn',
            showscale=True,
            colorbar=dict(title="一致性评分"),
        ),
        text=[f'{s:.1f}' for s in consistency_scores],
        textposition='outside',
    ))
    
    fig.update_layout(
        title='车手表现一致性',
        xaxis_title='一致性评分',
        yaxis=dict(autorange='reversed'),
        plot_bgcolor=COLORS['card'],
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=400,
    )
    
    return fig

def create_driver_specialists_chart():
    """推荐车手组合分析图"""
    quali_specialists = sorted(driver_scores.items(), 
                              key=lambda x: x[1]['quali_score'], reverse=True)[:5]
    race_specialists = sorted(driver_scores.items(), 
                             key=lambda x: x[1]['race_score'], reverse=True)[:5]
    
    quali_names = [d[0] for d in quali_specialists]
    race_names = [d[0] for d in race_specialists]
    quali_vals = [driver_scores[d]['quali_score'] for d in quali_names]
    race_vals = [driver_scores[d]['race_score'] for d in race_names]
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        name='排位赛专家',
        x=quali_names,
        y=quali_vals,
        marker_color='#FF6B6B',
        text=[f'{v:.1f}' for v in quali_vals],
        textposition='outside',
    ))
    
    fig.add_trace(go.Bar(
        name='正赛专家',
        x=race_names,
        y=race_vals,
        marker_color='#4ECDC4',
        text=[f'{v:.1f}' for v in race_vals],
        textposition='outside',
    ))
    
    fig.update_layout(
        title='推荐车手组合：排位赛专家 vs 正赛专家',
        xaxis_title='车手',
        yaxis_title='专项评分',
        barmode='group',
        plot_bgcolor=COLORS['card'],
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=400,
    )
    
    return fig

def create_track_difficulty_chart():
    """赛道难度分析图"""
    track_difficulty = {}
    for track in heatmap_tracks:
        performances = []
        for driver in heatmap_drivers:
            if driver in driver_track_performance and track in driver_track_performance[driver]:
                perf = driver_track_performance[driver][track]
                if 'quali_delta' in perf and pd.notna(perf['quali_delta']):
                    performances.append(perf['quali_delta'])
        
        if performances:
            track_difficulty[track] = {
                'name_cn': track_stats[track]['name_cn'],
                'difficulty': np.std(performances),
                'avg_performance': np.mean(performances)
            }
    
    if not track_difficulty:
        return go.Figure()
    
    track_names_difficulty = [track_difficulty[t]['name_cn'] for t in heatmap_tracks if t in track_difficulty]
    difficulties = [track_difficulty[t]['difficulty'] for t in heatmap_tracks if t in track_difficulty]
    avg_perfs = [track_difficulty[t]['avg_performance'] for t in heatmap_tracks if t in track_difficulty]
    
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    
    fig.add_trace(
        go.Bar(
            name='难度（标准差）',
            x=track_names_difficulty,
            y=difficulties,
            marker_color='#4ECDC4',
            text=[f'{d:.2f}' for d in difficulties],
            textposition='outside',
        ),
        secondary_y=False,
    )
    
    fig.add_trace(
        go.Scatter(
            name='平均表现差距',
            x=track_names_difficulty,
            y=avg_perfs,
            mode='lines+markers',
            marker=dict(size=10, color='#FF6B6B'),
            line=dict(color='#FF6B6B', width=3),
            text=[f'{p:.2f}s' for p in avg_perfs],
            textposition='top center',
        ),
        secondary_y=True,
    )
    
    fig.update_xaxes(title_text="赛道")
    fig.update_yaxes(title_text="难度（表现标准差）", secondary_y=False, color='#4ECDC4')
    fig.update_yaxes(title_text="平均表现差距（秒）", secondary_y=True, color='#FF6B6B')
    
    fig.update_layout(
        title='赛道难度分析',
        plot_bgcolor=COLORS['card'],
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=450,
        hovermode='x unified',
    )
    
    return fig

# ============================================================================
# 创建Dash布局
# ============================================================================

app.layout = html.Div([
    html.Div([
        html.H1(
            f'F1车队组建分析仪表盘 - {SEASON}赛季',
            style={
                'textAlign': 'center',
                'color': COLORS['primary'],
                'marginBottom': '20px',
                'fontSize': '32px',
                'fontWeight': 'bold',
                'fontFamily': 'Arial, sans-serif'
            }
        ),
        html.P(
            '交互式数据分析仪表盘 - 支持缩放、悬停、筛选等功能',
            style={
                'textAlign': 'center',
                'color': COLORS['text'],
                'marginBottom': '30px',
                'fontSize': '16px'
            }
        ),
    ], style={'backgroundColor': COLORS['background'], 'padding': '20px'}),
    
    html.Div([
        # 第一行：车手综合能力对比和热力图
        html.Div([
            html.Div([
                dcc.Graph(figure=create_driver_comparison_chart())
            ], style={'width': '48%', 'display': 'inline-block', 'marginBottom': '30px', 'padding': '10px', 'verticalAlign': 'top'}),
            
            html.Div([
                dcc.Graph(figure=create_heatmap_chart())
            ], style={'width': '48%', 'display': 'inline-block', 'marginBottom': '30px', 'padding': '10px', 'verticalAlign': 'top', 'marginLeft': '2%'}),
        ], style={'width': '100%'}),
        
        # 第二行：赛道特性和散点图
        html.Div([
            html.Div([
                dcc.Graph(figure=create_track_characteristics_chart())
            ], style={'width': '48%', 'display': 'inline-block', 'marginBottom': '30px', 'padding': '10px', 'verticalAlign': 'top'}),
            
            html.Div([
                dcc.Graph(figure=create_scatter_chart())
            ], style={'width': '48%', 'display': 'inline-block', 'marginBottom': '30px', 'padding': '10px', 'verticalAlign': 'top', 'marginLeft': '2%'}),
        ], style={'width': '100%'}),
        
        # 第三行：赛道类型箱线图（全宽）
        html.Div([
            dcc.Graph(figure=create_track_type_boxplot())
        ], style={'width': '100%', 'marginBottom': '30px', 'padding': '10px'}),
        
        # 第四行：一致性和车手组合
        html.Div([
            html.Div([
                dcc.Graph(figure=create_consistency_chart())
            ], style={'width': '48%', 'display': 'inline-block', 'marginBottom': '30px', 'padding': '10px', 'verticalAlign': 'top'}),
            
            html.Div([
                dcc.Graph(figure=create_driver_specialists_chart())
            ], style={'width': '48%', 'display': 'inline-block', 'marginBottom': '30px', 'padding': '10px', 'verticalAlign': 'top', 'marginLeft': '2%'}),
        ], style={'width': '100%'}),
        
        # 第五行：赛道难度分析（全宽）
        html.Div([
            dcc.Graph(figure=create_track_difficulty_chart())
        ], style={'marginBottom': '30px', 'padding': '10px'}),
        
        # 底部文本报告
        html.Div([
            html.H3('综合推荐报告', style={'color': COLORS['primary'], 'marginBottom': '15px'}),
            html.Div(id='summary-report', style={'color': COLORS['text'], 'lineHeight': '1.8', 'fontSize': '14px'})
        ], style={
            'backgroundColor': COLORS['card'],
            'padding': '20px',
            'marginBottom': '30px',
            'borderRadius': '10px',
            'border': f'2px solid {COLORS["primary"]}'
        }),
        
    ], style={'maxWidth': '1400px', 'margin': '0 auto', 'backgroundColor': COLORS['background'], 'padding': '20px'}),
    
], style={'backgroundColor': COLORS['background'], 'minHeight': '100vh', 'fontFamily': 'Arial, sans-serif'})

# ============================================================================
# 回调函数：生成推荐报告
# ============================================================================

@app.callback(
    Output('summary-report', 'children'),
    Input('summary-report', 'id')
)
def update_summary_report(_):
    top_3_overall = sorted(driver_scores.items(), key=lambda x: x[1]['overall'], reverse=True)[:3]
    top_quali = sorted(driver_scores.items(), key=lambda x: x[1]['quali_score'], reverse=True)[:1][0]
    top_race = sorted(driver_scores.items(), key=lambda x: x[1]['race_score'], reverse=True)[:1][0]
    top_consistent = sorted(driver_scores.items(), key=lambda x: x[1]['consistency'], reverse=True)[:1][0]
    
    report = html.Div([
        html.H4('【综合评分TOP 3车手】', style={'color': COLORS['accent'], 'marginTop': '10px'}),
        html.Ul([
            html.Li(f"{i}. {driver}: 综合评分 {scores['overall']:.1f}分 "
                   f"(排位赛: {scores['quali_score']:.1f}, 正赛: {scores['race_score']:.1f}, "
                   f"一致性: {scores['consistency']:.1f})")
            for i, (driver, scores) in enumerate(top_3_overall, 1)
        ]),
        
        html.H4('【专项推荐】', style={'color': COLORS['accent'], 'marginTop': '15px'}),
        html.Ul([
            html.Li(f"最佳排位赛车手: {top_quali[0]} (排位赛评分: {top_quali[1]['quali_score']:.1f}分)"),
            html.Li(f"最佳正赛车手: {top_race[0]} (正赛评分: {top_race[1]['race_score']:.1f}分)"),
            html.Li(f"最稳定车手: {top_consistent[0]} (一致性评分: {top_consistent[1]['consistency']:.1f}分)"),
        ]),
        
        html.H4('【推荐车手组合策略】', style={'color': COLORS['accent'], 'marginTop': '15px'}),
        html.Ul([
            html.Li(f"策略1 - 全能型组合: {top_3_overall[0][0]} + {top_3_overall[1][0]} (优势: 综合实力强，适应各种赛道)"),
            html.Li(f"策略2 - 互补型组合: {top_quali[0]} (排位赛专家) + {top_race[0]} (正赛专家) (优势: 排位赛获得好位置，正赛保持节奏)"),
            html.Li(f"策略3 - 稳定性组合: {top_consistent[0]} + {top_3_overall[0][0]} (优势: 表现稳定，减少失误)"),
        ]),
        
        html.P(f'数据说明: 分析了 {len(track_stats)} 条赛道的数据，评估了 {len(driver_scores)} 名车手的表现。',
               style={'marginTop': '15px', 'fontStyle': 'italic'})
    ])
    
    return report

# ============================================================================
# 启动应用
# ============================================================================

if __name__ == '__main__':
    print("\n" + "="*60)
    print("交互式仪表盘启动成功！")
    print("="*60)
    print("\n访问地址: http://127.0.0.1:8050")
    print("按 Ctrl+C 停止服务器")
    print("\n功能说明:")
    print("- 所有图表支持交互式缩放和平移")
    print("- 鼠标悬停可查看详细数据")
    print("- 图表支持下载为PNG格式")
    print("- 图表工具栏提供多种交互功能")
    print("\n")
    
    app.run(debug=True, host='127.0.0.1', port=8050)

