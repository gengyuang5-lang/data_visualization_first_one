"""
世界地图选择赛道的交互式仪表盘
==============================
通过点击世界地图上的国家来选择赛道，查看车手和车队成绩信息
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
print("世界地图选择赛道仪表盘")
print("="*60)
print("\n正在初始化...")

SEASON = 2024

# ============================================================================
# 获取所有赛道信息
# ============================================================================

print("\n1. 获取赛道和国家信息...")

try:
    schedule = fastf1.get_event_schedule(SEASON, include_testing=False)
    
    # 创建国家到赛道的映射
    country_track_map = {}
    track_info_list = []
    
    for idx, event in schedule.iterrows():
        country = event.get('Country', 'Unknown')
        event_name = event.get('EventName', '')
        location = event.get('Location', '')
        round_number = event.get('RoundNumber', 0)
        
        # 存储赛道信息
        track_info = {
            'country': country,
            'event_name': event_name,
            'location': location,
            'round': round_number
        }
        track_info_list.append(track_info)
        
        # 构建国家到赛道的映射
        if country not in country_track_map:
            country_track_map[country] = []
        
        country_track_map[country].append({
            'event_name': event_name,
            'location': location,
            'round': round_number
        })
    
    print(f"   找到 {len(country_track_map)} 个国家/地区")
    print(f"   共 {len(schedule)} 条赛道")
    
except Exception as e:
    print(f"   警告: 获取赛程表失败 - {str(e)}")
    country_track_map = {}
    track_info_list = []

# ============================================================================
# 准备国家坐标数据（用于地图显示）
# ============================================================================

# 常用F1国家的坐标（经纬度）
country_coordinates = {
    'Bahrain': {'lat': 26.0667, 'lon': 50.5577},
    'Saudi Arabia': {'lat': 24.7136, 'lon': 46.6753},
    'Australia': {'lat': -25.2744, 'lon': 133.7751},
    'Japan': {'lat': 35.6762, 'lon': 139.6503},
    'China': {'lat': 35.8617, 'lon': 104.1954},
    'United States': {'lat': 37.0902, 'lon': -95.7129},
    'Brazil': {'lat': -14.2350, 'lon': -51.9253},
    'Monaco': {'lat': 43.7384, 'lon': 7.4246},
    'Spain': {'lat': 40.4637, 'lon': -3.7492},
    'Great Britain': {'lat': 51.5074, 'lon': -0.1278},
    'Austria': {'lat': 47.5162, 'lon': 14.5501},
    'France': {'lat': 46.2276, 'lon': 2.2137},
    'Hungary': {'lat': 47.1625, 'lon': 19.5033},
    'Belgium': {'lat': 50.5039, 'lon': 4.4699},
    'Netherlands': {'lat': 52.1326, 'lon': 5.2913},
    'Italy': {'lat': 41.8719, 'lon': 12.5674},
    'Singapore': {'lat': 1.3521, 'lon': 103.8198},
    'Mexico': {'lat': 23.6345, 'lon': -102.5528},
    'Qatar': {'lat': 25.3548, 'lon': 51.1839},
    'United Arab Emirates': {'lat': 23.4241, 'lon': 53.8478},
    'Canada': {'lat': 56.1304, 'lon': -106.3468},
    'Azerbaijan': {'lat': 40.1431, 'lon': 47.5769},
}

# 创建国家列表和坐标
map_data = []
for country, tracks in country_track_map.items():
    if country in country_coordinates:
        coords = country_coordinates[country]
        map_data.append({
            'country': country,
            'lat': coords['lat'],
            'lon': coords['lon'],
            'track_count': len(tracks),
            'tracks': tracks
        })
    else:
        # 如果没有坐标，尝试找到近似位置或使用默认值
        map_data.append({
            'country': country,
            'lat': 0,  # 默认值，会显示在赤道
            'lon': 0,
            'track_count': len(tracks),
            'tracks': tracks
        })

map_df = pd.DataFrame(map_data)

# ============================================================================
# 数据缓存（存储已加载的赛道数据）
# ============================================================================

loaded_track_data = {}

def safe_print(msg):
    """安全打印，处理编码问题"""
    try:
        print(msg)
    except UnicodeEncodeError:
        # Windows控制台编码问题，使用ASCII安全输出
        try:
            print(msg.encode('ascii', 'ignore').decode('ascii'))
        except:
            print("[Data loading...]")

def load_track_results(country, location):
    """加载指定赛道的车手和车队成绩数据"""
    cache_key = f"{country}_{location}"
    
    if cache_key in loaded_track_data:
        safe_print(f"   使用缓存数据: {location} ({country})")
        return loaded_track_data[cache_key]
    
    try:
        safe_print(f"   加载 {location} ({country}) 的成绩数据...")
        
        # 加载排位赛和正赛数据
        try:
            quali = fastf1.get_session(SEASON, location, 'Q')
            quali.load(telemetry=False, weather=False, messages=False)
            safe_print(f"   排位赛数据加载成功")
        except Exception as e:
            safe_print(f"   排位赛数据加载失败: {str(e)}")
            quali = None
        
        try:
            race = fastf1.get_session(SEASON, location, 'R')
            race.load(telemetry=False, weather=False, messages=False)
            safe_print(f"   正赛数据加载成功")
        except Exception as e:
            safe_print(f"   正赛数据加载失败: {str(e)}")
            race = None
        
        if quali is None and race is None:
            safe_print(f"   错误: 无法加载任何数据")
            return None
        
        # 提取车手成绩
        driver_results = []
        
        # 排位赛成绩
        if quali is not None and not quali.results.empty:
            for idx, driver in quali.results.iterrows():
                driver_results.append({
                    'session': '排位赛',
                    'driver': driver.get('Abbreviation', ''),
                    'driver_name': driver.get('FullName', ''),
                    'team': driver.get('TeamName', ''),
                    'position': driver.get('Position', np.nan),
                    'q1': driver.get('Q1', pd.NaT),
                    'q2': driver.get('Q2', pd.NaT),
                    'q3': driver.get('Q3', pd.NaT),
                    'points': driver.get('Points', 0),
                })
            safe_print(f"   提取了 {len(quali.results)} 条排位赛成绩")
        
        # 正赛成绩
        if race is not None and not race.results.empty:
            for idx, driver in race.results.iterrows():
                driver_results.append({
                    'session': '正赛',
                    'driver': driver.get('Abbreviation', ''),
                    'driver_name': driver.get('FullName', ''),
                    'team': driver.get('TeamName', ''),
                    'position': driver.get('Position', np.nan),
                    'grid_position': driver.get('GridPosition', np.nan),
                    'time': driver.get('Time', pd.NaT),
                    'laps': driver.get('Laps', np.nan),
                    'points': driver.get('Points', 0),
                    'status': driver.get('Status', ''),
                })
            safe_print(f"   提取了 {len(race.results)} 条正赛成绩")
        
        # 计算车队成绩
        team_results = []
        if race is not None and not race.results.empty:
            team_points = race.results.groupby('TeamName')['Points'].sum().reset_index()
            for idx, team_row in team_points.iterrows():
                team_name = team_row['TeamName']
                team_drivers = race.results[race.results['TeamName'] == team_name]
                best_position = team_drivers['Position'].min() if not team_drivers.empty else np.nan
                
                team_results.append({
                    'team': team_name,
                    'points': team_row['Points'],
                    'best_position': best_position,
                    'drivers': ', '.join(team_drivers['Abbreviation'].tolist()),
                })
            safe_print(f"   提取了 {len(team_results)} 条车队成绩")
        
        result_data = {
            'driver_results': driver_results,
            'team_results': team_results,
            'quali_results': quali.results if (quali is not None and not quali.results.empty) else pd.DataFrame(),
            'race_results': race.results if (race is not None and not race.results.empty) else pd.DataFrame(),
        }
        
        safe_print(f"   数据提取完成: 车手成绩 {len(driver_results)} 条, 车队成绩 {len(team_results)} 条")
        loaded_track_data[cache_key] = result_data
        return result_data
        
    except Exception as e:
        safe_print(f"   错误: 加载失败 - {str(e)}")
        return None

# ============================================================================
# 赛道轮廓获取函数
# ============================================================================

def get_track_layout(country, location):
    """获取赛道的轮廓数据"""
    cache_key = f"track_layout_{country}_{location}"
    
    if cache_key in loaded_track_data:
        return loaded_track_data[cache_key].get('track_layout')
    
    try:
        safe_print(f"   获取赛道轮廓: {location} ({country})...")
        
        # 加载正赛数据并获取telemetry
        race = fastf1.get_session(SEASON, location, 'R')
        race.load(telemetry=True, weather=False, messages=False)
        
        # 获取circuit info
        try:
            circuit_info = race.get_circuit_info()
        except:
            circuit_info = None
        
        track_layout = None
        
        # 方法1: 从telemetry数据获取赛道轮廓
        if not race.laps.empty:
            try:
                # 获取最快圈
                fastest_lap = race.laps.pick_fastest()
                if fastest_lap is not None and not fastest_lap.telemetry.empty:
                    tel = fastest_lap.telemetry
                    
                    if 'X' in tel.columns and 'Y' in tel.columns:
                        # 旋转坐标以匹配赛道方向
                        if circuit_info is not None:
                            track_angle = circuit_info.rotation / 180 * np.pi
                            cos_a = np.cos(track_angle)
                            sin_a = np.sin(track_angle)
                            rot_mat = np.array([[cos_a, sin_a], [-sin_a, cos_a]])
                            track_coords = tel.loc[:, ['X', 'Y']].to_numpy()
                            rotated_track = np.matmul(track_coords, rot_mat)
                            x_coords = rotated_track[:, 0].tolist()
                            y_coords = rotated_track[:, 1].tolist()
                        else:
                            x_coords = tel['X'].tolist()
                            y_coords = tel['Y'].tolist()
                        
                        track_layout = {
                            'x': x_coords,
                            'y': y_coords,
                            'circuit_info': circuit_info,
                        }
                        safe_print(f"   赛道轮廓获取成功: {len(x_coords)} 个点")
            except Exception as e:
                safe_print(f"   从telemetry获取赛道轮廓失败: {str(e)}")
        
        # 方法2: 如果telemetry失败，尝试使用circuit_info的拐角信息
        if track_layout is None and circuit_info is not None and not circuit_info.corners.empty:
            try:
                x_coords = circuit_info.corners['X'].tolist()
                y_coords = circuit_info.corners['Y'].tolist()
                
                # 添加起点使轮廓闭合
                if len(x_coords) > 0:
                    x_coords.append(x_coords[0])
                    y_coords.append(y_coords[0])
                
                track_layout = {
                    'x': x_coords,
                    'y': y_coords,
                    'circuit_info': circuit_info,
                    'type': 'corners',  # 标记为拐角数据
                }
                safe_print(f"   从拐角数据获取赛道轮廓: {len(x_coords)} 个点")
            except Exception as e:
                safe_print(f"   从拐角数据获取赛道轮廓失败: {str(e)}")
        
        return track_layout
        
    except Exception as e:
        safe_print(f"   获取赛道轮廓失败: {str(e)}")
        return None

def create_track_outline_chart(country, location, track_name):
    """创建赛道轮廓图表"""
    track_layout = get_track_layout(country, location)
    
    if track_layout is None or not track_layout.get('x') or not track_layout.get('y'):
        # 如果没有轮廓数据，显示赛道名称
        fig = go.Figure()
        fig.add_annotation(
            x=0.5, y=0.5,
            xref='paper', yref='paper',
            text=f'{track_name}<br><br>赛道轮廓数据暂不可用',
            showarrow=False,
            font=dict(size=18, color=COLORS['text']),
            align='center',
        )
        fig.update_layout(
            title=f'赛道轮廓 - {track_name}',
            plot_bgcolor=COLORS['card'],
            paper_bgcolor=COLORS['background'],
            font=dict(color=COLORS['text'], size=12),
            height=600,
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            margin=dict(l=0, r=0, t=50, b=0),
        )
        return fig
    
    x_coords = track_layout['x']
    y_coords = track_layout['y']
    circuit_info = track_layout.get('circuit_info')
    
    fig = go.Figure()
    
    # 将颜色转换为rgba格式以支持透明度
    def hex_to_rgba(hex_color, alpha=0.25):
        """将十六进制颜色转换为rgba格式"""
        hex_color = hex_color.lstrip('#')
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        return f'rgba({r}, {g}, {b}, {alpha})'
    
    # 绘制赛道轮廓
    fig.add_trace(go.Scatter(
        x=x_coords,
        y=y_coords,
        mode='lines',
        line=dict(width=5, color=COLORS['primary']),  # 增加线条宽度
        fill='toself',
        fillcolor=hex_to_rgba(COLORS['primary'], 0.25),  # 使用rgba格式添加透明度
        name='赛道轮廓',
        hovertemplate='<extra></extra>',
    ))
    
    # 如果有拐角信息，标注拐角
    if circuit_info is not None and not circuit_info.corners.empty and track_layout.get('type') != 'corners':
        corners = circuit_info.corners
        fig.add_trace(go.Scatter(
            x=corners['X'],
            y=corners['Y'],
            mode='markers+text',
            text=[f"{int(row['Number'])}{row['Letter']}" for _, row in corners.iterrows()],
            textposition='top center',
            marker=dict(size=10, color=COLORS['accent'], line=dict(width=1, color='white')),  # 增加标记大小
            textfont=dict(size=12, color=COLORS['accent']),  # 增加文字大小
            name='拐角',
            hovertemplate='<b>%{text}</b><extra></extra>',
            showlegend=True,
        ))
    
    # 计算合适的显示范围
    x_min, x_max = min(x_coords), max(x_coords)
    y_min, y_max = min(y_coords), max(y_coords)
    x_range = x_max - x_min
    y_range = y_max - y_min
    margin = max(x_range, y_range) * 0.1
    
    fig.update_layout(
        title=f'赛道轮廓 - {track_name}',
        xaxis=dict(
            range=[x_min - margin, x_max + margin],
            scaleanchor='y',
            scaleratio=1,
            showgrid=True,
            gridcolor=COLORS['grid'],
            zeroline=False,
            showticklabels=False,
        ),
        yaxis=dict(
            range=[y_min - margin, y_max + margin],
            showgrid=True,
            gridcolor=COLORS['grid'],
            zeroline=False,
            showticklabels=False,
        ),
        plot_bgcolor=COLORS['card'],
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=600,
        hovermode='closest',
        showlegend=True,
        legend=dict(
            orientation='h',
            yanchor='bottom',
            y=1.02,
            xanchor='right',
            x=1,
        ),
        margin=dict(l=0, r=0, t=50, b=0),
    )
    
    return fig

# ============================================================================
# 可视化图表创建函数
# ============================================================================

def create_driver_qualifying_chart(driver_results):
    """创建车手排位赛成绩柱状图"""
    quali_data = [d for d in driver_results if d.get('session') == '排位赛']
    if not quali_data:
        return None
    
    # 按位置排序
    quali_data = sorted(quali_data, key=lambda x: x.get('position', 999))
    
    drivers = [d.get('driver', '') for d in quali_data]
    positions = [d.get('position', np.nan) for d in quali_data]
    q1_times = []
    q2_times = []
    q3_times = []
    
    for d in quali_data:
        q1 = d.get('q1', pd.NaT)
        q2 = d.get('q2', pd.NaT)
        q3 = d.get('q3', pd.NaT)
        
        def convert_to_seconds(t):
            """将圈速转换为秒数用于图表显示"""
            if pd.isna(t) or t == '' or t is None:
                return None
            if isinstance(t, pd.Timedelta):
                return t.total_seconds()
            return None
        
        def format_lap_time_display(t):
            """格式化圈速用于显示"""
            if pd.isna(t) or t == '' or t is None:
                return None
            if isinstance(t, pd.Timedelta):
                total_seconds = t.total_seconds()
                minutes = int(total_seconds // 60)
                seconds = total_seconds % 60
                return f"{minutes}:{seconds:05.2f}"
            return str(t)
        
        q1_times.append((convert_to_seconds(q1), format_lap_time_display(q1)))
        q2_times.append((convert_to_seconds(q2), format_lap_time_display(q2)))
        q3_times.append((convert_to_seconds(q3), format_lap_time_display(q3)))
    
    fig = go.Figure()
    
    # 添加Q3时间（最快）
    q3_valid = [(i, t) for i, t in enumerate(q3_times) if t[0] is not None]
    if q3_valid:
        indices, time_data = zip(*q3_valid)
        time_seconds = [t[0] for t in time_data]
        time_display = [t[1] for t in time_data]
        fig.add_trace(go.Bar(
            name='Q3',
            x=[drivers[i] for i in indices],
            y=time_seconds,
            marker_color='#FFD700',  # 金色
            text=time_display,
            textposition='outside',
            hovertemplate='<b>%{x}</b><br>Q3: %{text}<extra></extra>',
        ))
    
    # 添加Q2时间
    q2_valid = [(i, t) for i, t in enumerate(q2_times) if t[0] is not None and q3_times[i][0] is None]
    if q2_valid:
        indices, time_data = zip(*q2_valid)
        time_seconds = [t[0] for t in time_data]
        time_display = [t[1] for t in time_data]
        fig.add_trace(go.Bar(
            name='Q2',
            x=[drivers[i] for i in indices],
            y=time_seconds,
            marker_color='#C0C0C0',  # 银色
            text=time_display,
            textposition='outside',
            hovertemplate='<b>%{x}</b><br>Q2: %{text}<extra></extra>',
        ))
    
    # 添加Q1时间
    q1_valid = [(i, t) for i, t in enumerate(q1_times) if t[0] is not None and q2_times[i][0] is None and q3_times[i][0] is None]
    if q1_valid:
        indices, time_data = zip(*q1_valid)
        time_seconds = [t[0] for t in time_data]
        time_display = [t[1] for t in time_data]
        fig.add_trace(go.Bar(
            name='Q1',
            x=[drivers[i] for i in indices],
            y=time_seconds,
            marker_color='#CD7F32',  # 铜色
            text=time_display,
            textposition='outside',
            hovertemplate='<b>%{x}</b><br>Q1: %{text}<extra></extra>',
        ))
    
    # 格式化Y轴显示为时间格式
    def format_seconds(seconds):
        """将秒数转换为分:秒格式"""
        if seconds is None:
            return ''
        minutes = int(seconds // 60)
        secs = seconds % 60
        return f"{minutes}:{secs:05.2f}"
    
    fig.update_layout(
        title='排位赛成绩 - 最快圈速对比',
        xaxis_title='车手',
        yaxis_title='圈速',
        barmode='group',
        plot_bgcolor=COLORS['card'],
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=400,
        hovermode='x unified',
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
        yaxis=dict(
            tickformat='.2f',
            tickmode='linear',
        ),
    )
    
    return fig

def create_driver_race_position_chart(driver_results):
    """创建车手正赛位置对比图"""
    race_data = [d for d in driver_results if d.get('session') == '正赛']
    if not race_data:
        return None
    
    # 按位置排序
    race_data = sorted(race_data, key=lambda x: x.get('position', 999))
    
    drivers = [d.get('driver', '') for d in race_data]
    positions = [d.get('position', np.nan) for d in race_data]
    grid_positions = [d.get('grid_position', np.nan) for d in race_data]
    points = [d.get('points', 0) for d in race_data]
    
    # 创建颜色映射（根据积分）
    colors = [COLORS['primary'] if p > 0 else COLORS['grid'] for p in points]
    
    fig = go.Figure()
    
    # 发车位
    fig.add_trace(go.Bar(
        name='发车位',
        x=drivers,
        y=grid_positions,
        marker_color='#666666',
        text=[f"P{int(p)}" if pd.notna(p) else "-" for p in grid_positions],
        textposition='outside',
        hovertemplate='<b>%{x}</b><br>发车位: P%{y}<extra></extra>',
    ))
    
    # 完赛位置
    fig.add_trace(go.Bar(
        name='完赛位置',
        x=drivers,
        y=positions,
        marker_color=colors,
        text=[f"P{int(p)}" if pd.notna(p) else "-" for p in positions],
        textposition='outside',
        hovertemplate='<b>%{x}</b><br>完赛位置: P%{y}<br>积分: %{customdata}<extra></extra>',
        customdata=points,
    ))
    
    # 反转Y轴（位置越小越好）
    fig.update_layout(
        title='正赛位置变化对比',
        xaxis_title='车手',
        yaxis_title='位置',
        barmode='group',
        yaxis=dict(autorange='reversed'),  # 反转Y轴，P1在顶部
        plot_bgcolor=COLORS['card'],
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=400,
        hovermode='x unified',
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    )
    
    return fig

def create_team_points_chart(team_results):
    """创建车队积分对比图"""
    if not team_results:
        return None
    
    # 按积分排序
    team_data = sorted(team_results, key=lambda x: x.get('points', 0), reverse=True)
    
    teams = [t.get('team', '') for t in team_data]
    points = [t.get('points', 0) for t in team_data]
    best_positions = [t.get('best_position', np.nan) for t in team_data]
    
    # 创建渐变色
    colors = px.colors.sequential.Viridis[:len(teams)]
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        x=teams,
        y=points,
        marker_color=colors,
        text=[f"{p} 分" for p in points],
        textposition='outside',
        hovertemplate='<b>%{x}</b><br>积分: %{y}<br>最好位置: P%{customdata}<extra></extra>',
        customdata=[f"{int(p)}" if pd.notna(p) else "-" for p in best_positions],
    ))
    
    fig.update_layout(
        title='车队积分对比',
        xaxis_title='车队',
        yaxis_title='积分',
        plot_bgcolor=COLORS['card'],
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=400,
        hovermode='x unified',
    )
    
    return fig

def create_grid_vs_finish_scatter(driver_results):
    """创建发车位vs完赛位置散点图"""
    race_data = [d for d in driver_results if d.get('session') == '正赛']
    if not race_data:
        return None
    
    grid_pos = [d.get('grid_position', np.nan) for d in race_data]
    finish_pos = [d.get('position', np.nan) for d in race_data]
    drivers = [d.get('driver', '') for d in race_data]
    points = [d.get('points', 0) for d in race_data]
    
    # 过滤NaN值
    valid_data = [(g, f, d, p) for g, f, d, p in zip(grid_pos, finish_pos, drivers, points) 
                  if pd.notna(g) and pd.notna(f)]
    if not valid_data:
        return None
    
    grid_pos, finish_pos, drivers, points = zip(*valid_data)
    
    fig = go.Figure()
    
    # 添加对角线（表示位置不变）
    max_pos = max(max(grid_pos), max(finish_pos))
    fig.add_trace(go.Scatter(
        x=[1, max_pos],
        y=[1, max_pos],
        mode='lines',
        line=dict(dash='dash', color='gray', width=1),
        name='位置不变',
        showlegend=True,
    ))
    
    # 添加散点
    colors = [COLORS['accent'] if p > 0 else COLORS['grid'] for p in points]
    
    fig.add_trace(go.Scatter(
        x=grid_pos,
        y=finish_pos,
        mode='markers+text',
        text=drivers,
        textposition='top center',
        marker=dict(
            size=12,
            color=colors,
            line=dict(width=2, color='white'),
        ),
        hovertemplate='<b>%{text}</b><br>发车位: P%{x}<br>完赛位置: P%{y}<br>积分: %{customdata}<extra></extra>',
        customdata=points,
        name='车手',
        showlegend=False,
    ))
    
    # 反转Y轴（位置越小越好）
    fig.update_layout(
        title='发车位 vs 完赛位置',
        xaxis_title='发车位',
        yaxis_title='完赛位置',
        yaxis=dict(autorange='reversed'),  # 反转Y轴
        xaxis=dict(autorange='reversed'),  # 反转X轴
        plot_bgcolor=COLORS['card'],
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=400,
        hovermode='closest',
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    )
    
    return fig

# ============================================================================
# 创建Dash应用
# ============================================================================

app = dash.Dash(__name__, suppress_callback_exceptions=True)

COLORS = {
    'background': '#0A0A0A',
    'card': '#1A1A1A',
    'text': '#E0E0E0',
    'primary': '#FF1801',
    'secondary': '#FFFFFF',
    'accent': '#00D2BE',
    'grid': '#333333',
}

# ============================================================================
# 创建世界地图
# ============================================================================

def create_world_map():
    """创建世界地图，标记有F1赛道的国家"""
    fig = go.Figure()
    
    # 添加世界地图底图（使用scatter_geo）
    fig.add_trace(go.Scattergeo(
        lat=map_df['lat'],
        lon=map_df['lon'],
        text=map_df['country'],
        customdata=map_df[['country', 'track_count']].values.tolist(),  # 用于点击时识别国家和赛道数
        mode='markers',
        marker=dict(
            size=map_df['track_count'] * 12 + 25,
            color=COLORS['primary'],
            line=dict(width=3, color='white'),
            sizemode='diameter',
            sizemin=20,
            opacity=0.8,
        ),
        hovertemplate='<b>%{text}</b><br>赛道数: %{customdata[1]}<extra></extra>',
        name='F1赛道',
    ))
    
    fig.update_layout(
        title='选择国家查看赛道信息（点击地图上的标记）',
        geo=dict(
            projection_type='natural earth',
            showland=True,
            landcolor='rgb(30, 30, 30)',
            showocean=True,
            oceancolor='rgb(10, 10, 30)',
            showlakes=True,
            lakecolor='rgb(10, 30, 60)',
            showcountries=True,
            countrycolor='rgb(50, 50, 50)',
            coastlinewidth=0.5,
            bgcolor=COLORS['background'],
        ),
        paper_bgcolor=COLORS['background'],
        font=dict(color=COLORS['text'], size=12),
        height=800,
        margin=dict(l=0, r=0, t=50, b=0),
        hovermode='closest',
    )
    
    return fig

# ============================================================================
# Dash布局
# ============================================================================

app.layout = html.Div([
    html.Div([
        html.H1(
            f'F1世界地图赛道选择仪表盘 - {SEASON}赛季',
            style={
                'textAlign': 'center',
                'color': COLORS['primary'],
                'marginBottom': '10px',
                'fontSize': '32px',
                'fontWeight': 'bold',
                'fontFamily': 'Arial, sans-serif'
            }
        ),
        html.P(
            '点击地图上的标记选择国家，查看对应赛道的车手和车队成绩',
            style={
                'textAlign': 'center',
                'color': COLORS['text'],
                'marginBottom': '30px',
                'fontSize': '16px'
            }
        ),
    ], style={'backgroundColor': COLORS['background'], 'padding': '20px'}),
    
    html.Div([
        # 左侧：地图
        html.Div([
            dcc.Graph(
                id='world-map',
                figure=create_world_map(),
                config={'displayModeBar': True},
                style={'height': '800px', 'width': '100%'}
            ),
        ], style={'flex': '1.2', 'padding': '10px', 'minWidth': '0'}),
        
        # 右侧：赛道轮廓
        html.Div([
            html.H3('赛道轮廓', style={'color': COLORS['primary'], 'marginBottom': '15px'}),
            html.Div(id='track-outline', children=html.Div('请选择赛道查看轮廓', style={'color': COLORS['text'], 'textAlign': 'center', 'padding': '20px'}), style={'color': COLORS['text']}),
        ], style={
            'flex': '1',
            'padding': '10px',
            'marginLeft': '20px',
            'backgroundColor': COLORS['card'],
            'borderRadius': '10px',
            'minHeight': '800px',
            'minWidth': '0',
        }),
    ], style={'maxWidth': '1400px', 'margin': '0 auto', 'padding': '20px', 'display': 'flex', 'flexDirection': 'row', 'alignItems': 'flex-start'}),
    
    # 地图下方的区域：国家选择和赛道列表
    html.Div([
        # 左侧：国家选择下拉框
        html.Div([
            html.Label('或手动选择国家:', style={'color': COLORS['text'], 'fontSize': '12px', 'fontWeight': 'bold', 'marginBottom': '5px'}),
            dcc.Dropdown(
                id='country-selector',
                options=[{'label': f"{country} ({len(tracks)} 赛道)", 'value': country} 
                        for country, tracks in sorted(country_track_map.items())],
                placeholder='选择国家...',
                style={
                    'backgroundColor': COLORS['card'],
                    'color': COLORS['text'],
                    'fontSize': '12px',
                },
                clearable=True,
            ),
        ], style={'width': '30%', 'padding': '10px'}),
        
        # 右侧：赛道列表（缩小版）
        html.Div([
            html.H4('赛道列表', style={'color': COLORS['primary'], 'marginBottom': '10px', 'fontSize': '16px'}),
            html.Div(id='track-list', style={'color': COLORS['text'], 'fontSize': '12px'}),
        ], style={
            'width': '65%',
            'padding': '10px',
            'marginLeft': '5%',
            'backgroundColor': COLORS['card'],
            'borderRadius': '10px',
        }),
    ], style={'maxWidth': '1400px', 'margin': '0 auto', 'padding': '20px', 'display': 'flex', 'flexDirection': 'row', 'justifyContent': 'flex-start'}),
    
    # 隐藏的存储组件，用于传递选中的赛道信息
    dcc.Store(id='selected-track-store', data=None),
    
    # 赛道详细信息区域
    html.Div([
        html.Div(id='track-details'),
    ], style={'maxWidth': '1400px', 'margin': '0 auto', 'padding': '20px', 'backgroundColor': COLORS['background']}),
    
], style={'backgroundColor': COLORS['background'], 'minHeight': '100vh', 'fontFamily': 'Arial, sans-serif'})

# ============================================================================
# 回调函数
# ============================================================================

@app.callback(
    [Output('track-list', 'children'),
     Output('country-selector', 'value')],
    [Input('world-map', 'clickData'),
     Input('country-selector', 'value')]
)
def update_track_list(map_click_data, selected_country):
    """根据地图点击或下拉选择更新赛道列表"""
    ctx = dash.callback_context
    
    if not ctx.triggered:
        return html.Div('请选择国家查看赛道列表', style={'color': COLORS['text']}), None
    
    trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
    
    # 从地图点击获取国家
    if trigger_id == 'world-map' and map_click_data and 'points' in map_click_data:
        try:
            point_data = map_click_data['points'][0]
            
            # 优先使用customdata（国家名称）
            if 'customdata' in point_data:
                customdata = point_data['customdata']
                if isinstance(customdata, list) and len(customdata) > 0:
                    selected_country = customdata[0]  # 第一个元素是国家名称
                elif isinstance(customdata, str):
                    selected_country = customdata
            elif 'text' in point_data:
                selected_country = point_data['text']
            else:
                # 如果都没有，使用坐标匹配
                click_lat = point_data.get('lat', 0)
                click_lon = point_data.get('lon', 0)
                
                # 找到最近的国家（简单距离计算）
                min_dist = float('inf')
                closest_country = None
                for idx, row in map_df.iterrows():
                    dist = ((row['lat'] - click_lat)**2 + (row['lon'] - click_lon)**2)**0.5
                    if dist < min_dist:
                        min_dist = dist
                        closest_country = row['country']
                
                if closest_country:
                    selected_country = closest_country
        except Exception as e:
            print(f"地图点击处理错误: {e}")
    
    # 如果有选择的国家，显示赛道列表
    if selected_country and selected_country in country_track_map:
        tracks = country_track_map[selected_country]
        
        track_buttons = []
        for track_info in sorted(tracks, key=lambda x: x['round']):
            # 为每个按钮创建唯一的ID，使用简单的字符串ID
            # 将location中的特殊字符替换为下划线，以便在ID中使用
            safe_location = track_info['location'].replace(' ', '_').replace('/', '_')
            button_id = f"track-btn-{selected_country}-{safe_location}"
            track_buttons.append(
                html.Button(
                    f"第{track_info['round']}站: {track_info['event_name']}",
                    id={'type': 'track-button', 'index': button_id},
                    n_clicks=0,
                    style={
                        'width': '100%',
                        'margin': '3px 0',
                        'padding': '6px 10px',
                        'backgroundColor': COLORS['primary'],
                        'color': COLORS['text'],
                        'border': 'none',
                        'borderRadius': '5px',
                        'cursor': 'pointer',
                        'fontSize': '12px',
                        'textAlign': 'left',
                    },
                    className='track-button',
                    **{'data-country': selected_country, 'data-location': track_info['location']},
                )
            )
        
        return html.Div([
            html.P(f'{selected_country} - {len(tracks)} 条赛道', 
                   style={'color': COLORS['accent'], 'marginBottom': '10px', 'fontSize': '14px', 'fontWeight': 'bold'}),
            html.Div(track_buttons),
        ], style={'width': '100%'}), selected_country
    
    return html.Div('请选择国家查看赛道列表', style={'color': COLORS['text']}), selected_country

@app.callback(
    [Output('track-outline', 'children'),
     Output('track-details', 'children')],
    [Input({'type': 'track-button', 'index': dash.dependencies.ALL}, 'n_clicks')],
    [State({'type': 'track-button', 'index': dash.dependencies.ALL}, 'id')],
    prevent_initial_call=True
)
def display_track_details(n_clicks_list, button_ids):
    """显示选定赛道的详细信息"""
    ctx = dash.callback_context
    
    safe_print(f"回调触发: ctx.triggered={ctx.triggered}")
    safe_print(f"n_clicks_list={n_clicks_list}, button_ids={button_ids}")
    
    # 立即返回一个测试消息，确认回调被触发
    if ctx.triggered:
        test_msg = html.Div([
            html.P('回调已触发！', style={'color': COLORS['accent'], 'fontWeight': 'bold', 'marginBottom': '10px'}),
            html.P(f'触发ID: {ctx.triggered[0]["prop_id"]}', style={'color': COLORS['text'], 'fontSize': '12px'}),
        ], style={'backgroundColor': COLORS['card'], 'padding': '10px', 'borderRadius': '5px', 'marginBottom': '10px'})
    else:
        test_msg = html.Div()
    
    if not ctx.triggered:
        return (html.Div('请选择赛道查看轮廓', style={'color': COLORS['text'], 'textAlign': 'center', 'padding': '20px'}),
                html.Div('请点击赛道按钮查看详细信息', style={'color': COLORS['text'], 'textAlign': 'center', 'padding': '20px'}))
    
    if not button_ids or len(button_ids) == 0:
        safe_print("没有按钮ID")
        return (html.Div('请先选择国家', style={'color': COLORS['text'], 'textAlign': 'center', 'padding': '20px'}),
                html.Div('请先选择国家', style={'color': COLORS['text'], 'textAlign': 'center', 'padding': '20px'}))
    
    # 找到被点击的按钮
    trigger_prop_id = ctx.triggered[0]['prop_id']
    safe_print(f"触发prop_id: {trigger_prop_id}")
    
    country = None
    location = None
    
    try:
        import json
        
        # 从prop_id中提取JSON部分（格式：{"type":"track-button","index":"..."}.n_clicks）
        if '.n_clicks' in trigger_prop_id:
            id_json = trigger_prop_id.replace('.n_clicks', '')
            safe_print(f"提取的JSON: {id_json}")
            trigger_id = json.loads(id_json)
            button_index = trigger_id.get('index', '')
            safe_print(f"按钮index: {button_index}")
            
            # 从button_index中提取country和location
            # 格式: track-btn-{country}-{location} (location中的特殊字符已替换为下划线)
            if button_index and button_index.startswith('track-btn-'):
                parts = button_index.replace('track-btn-', '').split('-', 1)
                if len(parts) >= 2:
                    country = parts[0]
                    location = parts[1].replace('_', ' ').replace('_', '/')  # 恢复原始格式
                    safe_print(f"从index解析: country={country}, location={location}")
                    
                    # 如果location不匹配，尝试从country_track_map查找
                    if country in country_track_map:
                        for track_info in country_track_map[country]:
                            safe_loc = track_info['location'].replace(' ', '_').replace('/', '_')
                            if safe_loc == parts[1]:
                                location = track_info['location']
                                safe_print(f"从track_map找到正确location: {location}")
                                break
            
            # 如果无法从index解析，尝试从button_ids中获取data属性
            if not country or not location:
                # 找到被点击的按钮索引
                clicked_idx = None
                for i, btn_id in enumerate(button_ids):
                    if btn_id and btn_id.get('index') == button_index:
                        clicked_idx = i
                        break
                
                # 尝试从n_clicks_list找到最大的
                if clicked_idx is None and n_clicks_list:
                    max_clicks = 0
                    for i, clicks in enumerate(n_clicks_list):
                        if clicks and clicks > max_clicks:
                            max_clicks = clicks
                            clicked_idx = i
                
                # 如果找到了按钮，尝试从DOM获取data属性（但这在服务器端不可用）
                # 所以我们需要从button_index解析
                safe_print(f"点击的按钮索引: {clicked_idx}")
    except Exception as e:
        safe_print(f"解析按钮ID错误: {str(e)}")
        import traceback
        safe_print(traceback.format_exc())
        
        # 回退方法：找到n_clicks最大的按钮，然后从button_index解析
        if n_clicks_list and button_ids:
            max_clicks = 0
            max_idx = -1
            for i, clicks in enumerate(n_clicks_list):
                if clicks and clicks > max_clicks:
                    max_clicks = clicks
                    max_idx = i
            
            if max_idx >= 0 and max_idx < len(button_ids) and button_ids[max_idx]:
                btn_id = button_ids[max_idx]
                button_index = btn_id.get('index', '')
                safe_print(f"回退方法找到按钮index: {button_index}")
                
                # 从button_index解析
                if button_index and button_index.startswith('track-btn-'):
                    parts = button_index.replace('track-btn-', '').split('-', 1)
                    if len(parts) >= 2:
                        country = parts[0]
                        location = parts[1].replace('_', ' ').replace('_', '/')
                        safe_print(f"回退方法解析: country={country}, location={location}")
                        
                        # 如果location不匹配，尝试从country_track_map查找
                        if country in country_track_map:
                            for track_info in country_track_map[country]:
                                safe_loc = track_info['location'].replace(' ', '_').replace('/', '_')
                                if safe_loc == parts[1]:
                                    location = track_info['location']
                                    safe_print(f"回退方法从track_map找到正确location: {location}")
                                    break
    
    if not country or not location:
        error_div = html.Div([
            html.H3('无法识别赛道', style={'color': COLORS['primary'], 'marginBottom': '10px'}),
            html.P(f'请重新点击赛道按钮', style={'color': COLORS['text']}),
            html.P(f'调试信息: country={country}, location={location}', 
                  style={'color': COLORS['text'], 'fontSize': '10px', 'marginTop': '10px'})
        ], style={'backgroundColor': COLORS['card'], 'padding': '20px', 'borderRadius': '10px', 'marginTop': '20px'})
        empty_outline = html.Div('请选择赛道查看轮廓', style={'color': COLORS['text'], 'textAlign': 'center', 'padding': '20px'})
        return empty_outline, error_div
    
    # 找到赛道名称（用于轮廓图）
    track_name = location
    for track_info in country_track_map.get(country, []):
        if track_info['location'] == location:
            track_name = track_info['event_name']
            break
    
    safe_print(f"开始处理: country={country}, location={location}, track_name={track_name}")
    
    # 创建赛道轮廓图表
    track_outline_fig = create_track_outline_chart(country, location, track_name)
    track_outline_div = html.Div([
        dcc.Graph(
            figure=track_outline_fig,
            config={'displayModeBar': True},
        )
    ])
    
    # 加载赛道数据
    safe_print(f"加载赛道数据: {country} - {location}")
    
    track_data = load_track_results(country, location)
    
    if not track_data:
        error_div = html.Div([
            html.H3('加载数据失败', style={'color': COLORS['primary'], 'marginBottom': '10px'}),
            html.P(f'无法加载 {location} ({country}) 的数据', style={'color': COLORS['text']}),
            html.P('可能的原因：', style={'color': COLORS['text'], 'fontSize': '12px', 'marginTop': '10px', 'fontWeight': 'bold'}),
            html.Ul([
                html.Li('网络连接问题', style={'color': COLORS['text'], 'fontSize': '12px'}),
                html.Li('该赛道数据不可用', style={'color': COLORS['text'], 'fontSize': '12px'}),
                html.Li('数据加载时间过长，请稍后重试', style={'color': COLORS['text'], 'fontSize': '12px'}),
            ], style={'color': COLORS['text'], 'fontSize': '12px'}),
        ], style={'backgroundColor': COLORS['card'], 'padding': '20px', 'borderRadius': '10px', 'marginTop': '20px'})
        return track_outline_div, error_div
    
    driver_results = track_data.get('driver_results', [])
    team_results = track_data.get('team_results', [])
    
    if not driver_results and not team_results:
        no_data_div = html.Div([
            html.H3('暂无数据', style={'color': COLORS['primary'], 'marginBottom': '10px'}),
            html.P(f'{location} ({country}) 暂无可用数据', style={'color': COLORS['text']}),
        ], style={'backgroundColor': COLORS['card'], 'padding': '20px', 'borderRadius': '10px', 'marginTop': '20px'})
        return track_outline_div, no_data_div
    
    # 创建车手成绩表格
    driver_df = pd.DataFrame(driver_results)
    
    # 格式化时间数据
    def format_time(val):
        if pd.isna(val) or val == '' or val is None:
            return '-'
        if isinstance(val, pd.Timedelta):
            return str(val).split('.')[0]  # 移除微秒部分，格式：0:01:23
        return str(val)
    
    driver_tables = []
    for session_type in ['排位赛', '正赛']:
        session_data = driver_df[driver_df['session'] == session_type].copy()
        if not session_data.empty:
            if session_type == '排位赛':
                # 格式化Q1, Q2, Q3时间
                session_data['q1'] = session_data['q1'].apply(format_time)
                session_data['q2'] = session_data['q2'].apply(format_time)
                session_data['q3'] = session_data['q3'].apply(format_time)
                
                table_data = session_data[['driver', 'driver_name', 'team', 'position', 'q1', 'q2', 'q3', 'points']].copy()
                table_data.columns = ['车手', '姓名', '车队', '位置', 'Q1', 'Q2', 'Q3', '积分']
                # 按位置排序
                table_data = table_data.sort_values('位置')
            else:
                # 格式化正赛时间
                session_data['time'] = session_data['time'].apply(format_time)
                
                table_data = session_data[['driver', 'driver_name', 'team', 'position', 'grid_position', 'time', 'laps', 'points', 'status']].copy()
                table_data.columns = ['车手', '姓名', '车队', '位置', '发车位', '时间', '圈数', '积分', '状态']
                # 按位置排序
                table_data = table_data.sort_values('位置')
            
            # 处理NaN值
            table_data = table_data.fillna('-')
            
            driver_tables.append(
                html.Div([
                    html.H4(f'{session_type}成绩', style={'color': COLORS['accent'], 'marginBottom': '10px'}),
                    html.Div([
                        html.Table(
                            [html.Tr([html.Th(col, style={'padding': '10px', 'backgroundColor': COLORS['primary'], 'color': COLORS['text'], 
                                                         'textAlign': 'center', 'fontSize': '13px'}) 
                                     for col in table_data.columns])] +
                            [html.Tr([html.Td(str(val) if val != '' else '-', 
                                             style={'padding': '8px', 'border': f'1px solid {COLORS["grid"]}', 
                                                   'textAlign': 'center', 'fontSize': '12px'}) 
                                     for val in row]) for row in table_data.values],
                            style={'width': '100%', 'borderCollapse': 'collapse', 'marginBottom': '20px'}
                        ),
                    ], style={'overflowX': 'auto', 'overflowY': 'auto', 'maxHeight': '500px'})
                ], style={'marginBottom': '30px'})
            )
    
    # 创建车队成绩表格
    team_df = pd.DataFrame(team_results)
    team_table = None
    if not team_df.empty:
        team_table = html.Div([
            html.H4('车队成绩', style={'color': COLORS['accent'], 'marginBottom': '10px'}),
            html.Div([
                html.Table(
                    [html.Tr([html.Th('车队', style={'padding': '10px', 'backgroundColor': COLORS['primary'], 'color': COLORS['text'], 
                                                   'textAlign': 'center', 'fontSize': '13px'}),
                             html.Th('积分', style={'padding': '10px', 'backgroundColor': COLORS['primary'], 'color': COLORS['text'], 
                                                  'textAlign': 'center', 'fontSize': '13px'}),
                             html.Th('最好位置', style={'padding': '10px', 'backgroundColor': COLORS['primary'], 'color': COLORS['text'], 
                                                      'textAlign': 'center', 'fontSize': '13px'}),
                             html.Th('车手', style={'padding': '10px', 'backgroundColor': COLORS['primary'], 'color': COLORS['text'], 
                                                  'textAlign': 'center', 'fontSize': '13px'})])] +
                    [html.Tr([html.Td(str(row['team']), style={'padding': '8px', 'border': f'1px solid {COLORS["grid"]}', 
                                                              'textAlign': 'center', 'fontSize': '12px'}),
                             html.Td(str(row['points']), style={'padding': '8px', 'border': f'1px solid {COLORS["grid"]}', 
                                                              'textAlign': 'center', 'fontSize': '12px', 'fontWeight': 'bold'}),
                             html.Td(str(int(row['best_position'])) if pd.notna(row['best_position']) else '-', 
                                   style={'padding': '8px', 'border': f'1px solid {COLORS["grid"]}', 
                                         'textAlign': 'center', 'fontSize': '12px'}),
                             html.Td(str(row['drivers']), style={'padding': '8px', 'border': f'1px solid {COLORS["grid"]}', 
                                                                'textAlign': 'center', 'fontSize': '12px'})])
                     for _, row in team_df.sort_values('points', ascending=False).iterrows()],
                    style={'width': '100%', 'borderCollapse': 'collapse', 'marginBottom': '20px'}
                ),
            ], style={'overflowX': 'auto'})
        ])
    
    # 创建可视化图表
    charts = []
    
    # 1. 排位赛成绩图表
    quali_chart = create_driver_qualifying_chart(driver_results)
    if quali_chart:
        charts.append(html.Div([
            dcc.Graph(figure=quali_chart)
        ], style={'marginBottom': '30px'}))
    
    # 2. 正赛位置对比图表
    race_chart = create_driver_race_position_chart(driver_results)
    if race_chart:
        charts.append(html.Div([
            dcc.Graph(figure=race_chart)
        ], style={'marginBottom': '30px'}))
    
    # 3. 车队积分对比图表
    team_chart = create_team_points_chart(team_results)
    if team_chart:
        charts.append(html.Div([
            dcc.Graph(figure=team_chart)
        ], style={'marginBottom': '30px'}))
    
    # 4. 发车位vs完赛位置散点图
    scatter_chart = create_grid_vs_finish_scatter(driver_results)
    if scatter_chart:
        charts.append(html.Div([
            dcc.Graph(figure=scatter_chart)
        ], style={'marginBottom': '30px'}))
    
    # 组装返回内容：先显示图表，再显示详细表格
    content = [
        html.H3(f'{track_name} - 可视化分析', 
               style={'color': COLORS['primary'], 'marginBottom': '20px', 'textAlign': 'center'}),
    ]
    
    # 添加图表（两列布局）
    if charts:
        # 第一行：排位赛和正赛图表
        if len(charts) >= 2:
            content.append(html.Div([
                html.Div([charts[0]], style={'width': '48%', 'display': 'inline-block', 'verticalAlign': 'top'}),
                html.Div([charts[1]], style={'width': '48%', 'display': 'inline-block', 'verticalAlign': 'top', 'marginLeft': '4%'}),
            ], style={'width': '100%', 'marginBottom': '30px'}))
        else:
            content.extend(charts[:1])
        
        # 第二行：车队积分和散点图
        if len(charts) >= 4:
            content.append(html.Div([
                html.Div([charts[2]], style={'width': '48%', 'display': 'inline-block', 'verticalAlign': 'top'}),
                html.Div([charts[3]], style={'width': '48%', 'display': 'inline-block', 'verticalAlign': 'top', 'marginLeft': '4%'}),
            ], style={'width': '100%', 'marginBottom': '30px'}))
        elif len(charts) >= 3:
            content.append(html.Div([charts[2]], style={'width': '100%', 'marginBottom': '30px'}))
    
    # 添加详细数据表格（折叠式）
    if driver_tables or team_table:
        content.append(html.Hr(style={'borderColor': COLORS['grid'], 'margin': '30px 0'}))
        content.append(html.H4('详细数据表格', 
                              style={'color': COLORS['accent'], 'marginBottom': '15px', 'cursor': 'pointer'}))
        content.append(html.Div([
            html.Div(driver_tables, style={'marginBottom': '20px'}),
            team_table if team_table else html.Div(),
        ], id='detailed-tables', style={'display': 'block'}))
    
    # 在内容前添加测试消息（如果存在）
    try:
        if test_msg and test_msg.children:
            content.insert(0, test_msg)
    except:
        pass
    
    return (track_outline_div, 
            html.Div(content, style={
                'backgroundColor': COLORS['card'],
                'padding': '20px',
                'borderRadius': '10px',
                'marginTop': '20px'
            }))

# ============================================================================
# 启动应用
# ============================================================================

if __name__ == '__main__':
    safe_print("\n" + "="*60)
    safe_print("世界地图仪表盘启动成功！")
    safe_print("="*60)
    safe_print("\n访问地址: http://127.0.0.1:8051")
    safe_print("按 Ctrl+C 停止服务器")
    safe_print("\n功能说明:")
    safe_print("- 点击地图上的标记选择国家")
    safe_print("- 或使用下拉菜单选择国家")
    safe_print("- 点击赛道按钮查看详细成绩")
    safe_print("\n")
    
    app.run(debug=True, host='127.0.0.1', port=8051)

