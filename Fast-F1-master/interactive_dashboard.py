"""
交互式车队组建分析仪表盘
========================
支持通过选择国家来筛选显示相应赛道的数据
使用 Dash 创建交互式 Web 应用
"""

import dash
from dash import dcc, html
from dash.dependencies import Input, Output
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
import fastf1
import fastf1.plotting

# 配置中文字体支持
import platform
if platform.system() == 'Windows':
    import matplotlib
    matplotlib.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'KaiTi', 'FangSong', 'Arial']
    matplotlib.rcParams['axes.unicode_minus'] = False

print("="*60)
print("交互式车队组建分析仪表盘")
print("="*60)
print("\n正在初始化...")

# ============================================================================
# 初始化数据
# ============================================================================

SEASON = 2024

# 获取所有赛道的国家信息
print("\n1. 获取赛道和国家信息...")
try:
    schedule = fastf1.get_event_schedule(SEASON, include_testing=False)
    # 创建国家到赛道的映射
    country_track_map = {}
    for idx, event in schedule.iterrows():
        country = event.get('Country', 'Unknown')
        event_name = event.get('EventName', '')
        location = event.get('Location', '')
        
        if country not in country_track_map:
            country_track_map[country] = []
        
        # 使用 Location 作为赛道标识符
        country_track_map[country].append({
            'name': event_name,
            'location': location,
            'round': event.get('RoundNumber', 0)
        })
    
    # 获取所有国家列表
    countries = sorted([c for c in country_track_map.keys() if c and c != 'Unknown'])
    
    print(f"   找到 {len(countries)} 个国家/地区")
    print(f"   共 {len(schedule)} 条赛道")
    
except Exception as e:
    print(f"   警告: 获取赛程表失败 - {str(e)}")
    # 使用默认数据
    countries = ['Bahrain', 'Monaco', 'Great Britain', 'Italy', 'Japan', 'Singapore']
    country_track_map = {
        'Bahrain': [{'name': 'Bahrain Grand Prix', 'location': 'Bahrain', 'round': 1}],
        'Monaco': [{'name': 'Monaco Grand Prix', 'location': 'Monaco', 'round': 6}],
        'Great Britain': [{'name': 'British Grand Prix', 'location': 'Silverstone', 'round': 10}],
        'Italy': [{'name': 'Italian Grand Prix', 'location': 'Monza', 'round': 14}],
        'Japan': [{'name': 'Japanese Grand Prix', 'location': 'Suzuka', 'round': 16}],
        'Singapore': [{'name': 'Singapore Grand Prix', 'location': 'Singapore', 'round': 15}],
    }

# 存储已加载的数据（缓存）
loaded_data_cache = {}

def load_track_data(country, track_location):
    """加载指定赛道的数据"""
    cache_key = f"{country}_{track_location}"
    
    if cache_key in loaded_data_cache:
        return loaded_data_cache[cache_key]
    
    try:
        print(f"   加载 {track_location} ({country})...")
        
        # 加载排位赛和正赛数据
        quali = fastf1.get_session(SEASON, track_location, 'Q')
        quali.load(telemetry=False, weather=False)
        
        race = fastf1.get_session(SEASON, track_location, 'R')
        race.load(telemetry=False, weather=False)
        
        # 分析排位赛表现
        quali_laps = quali.laps.pick_quicklaps()
        driver_quali_performance = {}
        
        if len(quali_laps) > 0:
            fastest_lap = quali_laps.pick_fastest()
            pole_time = fastest_lap['LapTime']
            
            for driver_num in quali.drivers:
                driver_abb = quali.get_driver(driver_num)['Abbreviation']
                driver_laps = quali_laps.pick_drivers(driver_num)
                
                if len(driver_laps) > 0:
                    driver_fastest = driver_laps.pick_fastest()
                    time_delta = (driver_fastest['LapTime'] - pole_time).total_seconds()
                    driver_quali_performance[driver_abb] = {
                        'delta': time_delta,
                        'position': driver_fastest.get('Position', np.nan)
                    }
        
        # 分析正赛表现
        race_laps = race.laps.pick_quicklaps()
        driver_race_performance = {}
        
        if len(race_laps) > 0:
            race_pace = race_laps.groupby('Driver')['LapTime'].mean()
            fastest_pace = race_pace.min()
            
            for driver_num in race.drivers:
                driver_abb = race.get_driver(driver_num)['Abbreviation']
                driver_pace = race_pace.get(driver_abb, pd.NaT)
                
                if pd.notna(driver_pace):
                    pace_delta = (driver_pace - fastest_pace).total_seconds()
                    driver_race_performance[driver_abb] = {
                        'pace_delta': pace_delta
                    }
                
                driver_result = race.results[race.results['Abbreviation'] == driver_abb]
                if len(driver_result) > 0:
                    if driver_abb not in driver_race_performance:
                        driver_race_performance[driver_abb] = {}
                    driver_race_performance[driver_abb]['position'] = driver_result.iloc[0].get('Position', np.nan)
        
        # 赛道特性
        track_info = {
            'name': track_location,
            'country': country,
            'quali_performance': driver_quali_performance,
            'race_performance': driver_race_performance
        }
        
        # 尝试获取赛道速度信息
        if len(race_laps) > 0:
            fastest_lap_race = race_laps.pick_fastest()
            if pd.notna(fastest_lap_race['LapTime']):
                try:
                    fastest_lap_race.load_telemetry()
                    tel = fastest_lap_race.get_telemetry()
                    track_info['avg_speed'] = tel['Speed'].mean()
                    track_info['max_speed'] = tel['Speed'].max()
                except:
                    pass
        
        loaded_data_cache[cache_key] = track_info
        return track_info
        
    except Exception as e:
        print(f"   错误: 加载 {track_location} 失败 - {str(e)}")
        return None

# ============================================================================
# 创建 Dash 应用
# ============================================================================

app = dash.Dash(__name__)

# 定义样式
colors = {
    'background': '#0A0A0A',
    'card': '#1A1A1A',
    'text': '#E0E0E0',
    'primary': '#FF1801',
    'accent': '#00D2BE'
}

app.layout = html.Div([
    html.Div([
        html.H1(
            f'F1车队组建分析仪表盘 - {SEASON}赛季',
            style={
                'textAlign': 'center',
                'color': colors['primary'],
                'marginBottom': '20px',
                'fontSize': '32px',
                'fontWeight': 'bold'
            }
        ),
        
        html.Div([
            html.Label(
                '选择国家/地区:',
                style={
                    'color': colors['text'],
                    'fontSize': '18px',
                    'fontWeight': 'bold',
                    'marginRight': '15px'
                }
            ),
            dcc.Dropdown(
                id='country-selector',
                options=[{'label': country, 'value': country} for country in countries],
                value=countries[0] if countries else None,
                style={
                    'backgroundColor': colors['card'],
                    'color': colors['text'],
                    'width': '300px',
                    'fontSize': '16px'
                },
                clearable=False
            ),
        ], style={
            'display': 'flex',
            'alignItems': 'center',
            'justifyContent': 'center',
            'marginBottom': '30px',
            'padding': '20px',
            'backgroundColor': colors['card'],
            'borderRadius': '10px'
        }),
        
        html.Div(id='loading-indicator', children=[
            html.Div('正在加载数据，请稍候...', style={
                'color': colors['text'],
                'textAlign': 'center',
                'fontSize': '16px',
                'padding': '20px'
            })
        ]),
        
        html.Div(id='dashboard-content', style={'marginTop': '20px'})
        
    ], style={
        'backgroundColor': colors['background'],
        'minHeight': '100vh',
        'padding': '20px',
        'fontFamily': 'Arial, sans-serif'
    })
])

@app.callback(
    [Output('dashboard-content', 'children'),
     Output('loading-indicator', 'children')],
    [Input('country-selector', 'value')]
)
def update_dashboard(selected_country):
    """根据选择的国家更新仪表盘"""
    
    if not selected_country or selected_country not in country_track_map:
        return html.Div('请选择一个国家'), ''
    
    tracks = country_track_map[selected_country]
    
    if not tracks:
        return html.Div('该国家没有可用的赛道数据'), ''
    
    # 加载所有赛道数据
    all_track_data = []
    for track_info in tracks:
        data = load_track_data(selected_country, track_info['location'])
        if data:
            data['track_display_name'] = track_info['name']
            all_track_data.append(data)
    
    if not all_track_data:
        return html.Div('无法加载赛道数据，请稍后重试'), ''
    
    # 创建图表
    charts = []
    
    # 1. 车手综合能力对比（第一个赛道）
    if all_track_data:
        first_track = all_track_data[0]
        quali_perf = first_track.get('quali_performance', {})
        race_perf = first_track.get('race_performance', {})
        
        drivers = list(set(list(quali_perf.keys()) + list(race_perf.keys())))
        
        if drivers:
            quali_scores = []
            race_scores = []
            driver_names = []
            
            for driver in drivers[:10]:  # 前10名
                if driver in quali_perf:
                    quali_delta = quali_perf[driver]['delta']
                    quali_score = max(0, 100 - quali_delta * 10)
                else:
                    quali_score = 0
                
                if driver in race_perf and 'pace_delta' in race_perf[driver]:
                    race_delta = race_perf[driver]['pace_delta']
                    race_score = max(0, 100 - race_delta * 5)
                else:
                    race_score = 0
                
                if quali_score > 0 or race_score > 0:
                    quali_scores.append(quali_score)
                    race_scores.append(race_score)
                    driver_names.append(driver)
            
            if driver_names:
                fig1 = go.Figure()
                fig1.add_trace(go.Bar(
                    x=driver_names,
                    y=quali_scores,
                    name='排位赛能力',
                    marker_color='#FF6B6B'
                ))
                fig1.add_trace(go.Bar(
                    x=driver_names,
                    y=race_scores,
                    name='正赛节奏',
                    marker_color='#4ECDC4'
                ))
                
                fig1.update_layout(
                    title=f'车手综合能力对比 - {first_track["track_display_name"]}',
                    xaxis_title='车手',
                    yaxis_title='评分 (0-100)',
                    barmode='group',
                    plot_bgcolor=colors['card'],
                    paper_bgcolor=colors['background'],
                    font=dict(color=colors['text']),
                    height=400
                )
                
                charts.append(html.Div([
                    dcc.Graph(figure=fig1)
                ], style={'marginBottom': '30px', 'backgroundColor': colors['card'], 'padding': '20px', 'borderRadius': '10px'}))
    
    # 2. 赛道速度对比
    if len(all_track_data) > 1:
        track_names = [t['track_display_name'] for t in all_track_data]
        avg_speeds = [t.get('avg_speed', 0) for t in all_track_data]
        
        if any(s > 0 for s in avg_speeds):
            fig2 = go.Figure()
            fig2.add_trace(go.Bar(
                x=track_names,
                y=avg_speeds,
                marker_color='#FF1801',
                text=[f'{s:.0f} km/h' if s > 0 else 'N/A' for s in avg_speeds],
                textposition='outside'
            ))
            
            fig2.update_layout(
                title=f'{selected_country} - 赛道平均速度对比',
                xaxis_title='赛道',
                yaxis_title='平均速度 (km/h)',
                plot_bgcolor=colors['card'],
                paper_bgcolor=colors['background'],
                font=dict(color=colors['text']),
                height=400
            )
            
            charts.append(html.Div([
                dcc.Graph(figure=fig2)
            ], style={'marginBottom': '30px', 'backgroundColor': colors['card'], 'padding': '20px', 'borderRadius': '10px'}))
    
    # 3. 车手在不同赛道的表现热力图
    if len(all_track_data) > 1:
        all_drivers = set()
        for track in all_track_data:
            all_drivers.update(track.get('quali_performance', {}).keys())
        
        if all_drivers:
            heatmap_data = []
            heatmap_drivers = list(all_drivers)[:15]  # 前15名车手
            heatmap_tracks = [t['track_display_name'] for t in all_track_data]
            
            for driver in heatmap_drivers:
                row = []
                for track in all_track_data:
                    quali_perf = track.get('quali_performance', {})
                    race_perf = track.get('race_performance', {})
                    
                    if driver in quali_perf and driver in race_perf:
                        quali_delta = quali_perf[driver]['delta']
                        race_delta = race_perf[driver].get('pace_delta', 5.0)
                        score = 100 - (quali_delta + race_delta) * 3
                        row.append(max(0, min(100, score)))
                    else:
                        row.append(None)
                heatmap_data.append(row)
            
            if heatmap_data:
                fig3 = go.Figure(data=go.Heatmap(
                    z=heatmap_data,
                    x=heatmap_tracks,
                    y=heatmap_drivers,
                    colorscale='RdYlGn',
                    reversescale=True,
                    text=[[f'{v:.0f}' if v is not None else '' for v in row] for row in heatmap_data],
                    texttemplate='%{text}',
                    textfont={"size": 10},
                    colorbar=dict(title="表现评分")
                ))
                
                fig3.update_layout(
                    title=f'{selected_country} - 车手在不同赛道的表现热力图',
                    xaxis_title='赛道',
                    yaxis_title='车手',
                    plot_bgcolor=colors['card'],
                    paper_bgcolor=colors['background'],
                    font=dict(color=colors['text']),
                    height=500
                )
                
                charts.append(html.Div([
                    dcc.Graph(figure=fig3)
                ], style={'marginBottom': '30px', 'backgroundColor': colors['card'], 'padding': '20px', 'borderRadius': '10px'}))
    
    # 4. 信息面板
    info_text = f"""
    **{selected_country} 赛道分析报告**
    
    • 分析了 {len(all_track_data)} 条赛道
    • 评估了 {len(set().union(*[list(t.get('quali_performance', {}).keys()) for t in all_track_data]))} 名车手的表现
    • 数据来源: {SEASON}赛季 F1官方数据
    """
    
    charts.append(html.Div([
        html.H3('分析报告', style={'color': colors['primary'], 'marginBottom': '15px'}),
        html.P(info_text, style={'color': colors['text'], 'lineHeight': '1.8', 'fontSize': '16px'})
    ], style={
        'marginBottom': '30px',
        'backgroundColor': colors['card'],
        'padding': '20px',
        'borderRadius': '10px',
        'border': f'2px solid {colors["primary"]}'
    }))
    
    return charts, ''

if __name__ == '__main__':
    print("\n" + "="*60)
    print("启动交互式仪表盘...")
    print("="*60)
    print("\n访问地址: http://127.0.0.1:8050")
    print("按 Ctrl+C 停止服务器")
    print("\n")
    
    app.run_server(debug=True, host='127.0.0.1', port=8050)

