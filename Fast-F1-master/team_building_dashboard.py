"""
车队组建分析仪表盘 - 美化版
==========================
用于分析车手优势和赛道特性，帮助选择车手和设计赛车调教
"""

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.patches import Patch, Rectangle
from matplotlib.gridspec import GridSpec
from timple.timedelta import strftimedelta

import fastf1
import fastf1.plotting
from fastf1.core import Laps

# ============================================================================
# 配置中文字体和样式
# ============================================================================
import platform
if platform.system() == 'Windows':
    plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'KaiTi', 'FangSong', 'Arial']
else:
    plt.rcParams['font.sans-serif'] = ['WenQuanYi Micro Hei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# 设置全局样式
plt.style.use('dark_background')
sns.set_palette("husl")

# 启用 Matplotlib 支持并加载 FastF1 配色方案
fastf1.plotting.setup_mpl(mpl_timedelta_support=True, color_scheme='fastf1')

# 重新设置字体（确保不被覆盖）
if platform.system() == 'Windows':
    plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'KaiTi', 'FangSong', 'Arial']
plt.rcParams['axes.unicode_minus'] = False

# 定义配色方案
COLORS = {
    'primary': '#FF1801',      # F1红色
    'secondary': '#FFFFFF',    # 白色
    'accent': '#00D2BE',       # 青色
    'background': '#0A0A0A',   # 深黑
    'card': '#1A1A1A',         # 卡片背景
    'text': '#E0E0E0',         # 文本颜色
    'grid': '#333333',         # 网格颜色
}

print("="*60)
print("车队组建分析仪表盘")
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
        race.load(telemetry=False, weather=False)
        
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
                    fastest_lap_race.load_telemetry()
                    tel = fastest_lap_race.get_telemetry()
                    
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
                except:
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

# ============================================================================
# 导出CSV文件
# ============================================================================

print("\n3. 导出CSV数据文件...")

# 1. 车手综合评分数据
driver_scores_df = pd.DataFrame([
    {
        '车手': driver,
        '排位赛评分': scores['quali_score'],
        '正赛评分': scores['race_score'],
        '一致性评分': scores['consistency'],
        '综合评分': scores['overall'],
        '分析赛道数': scores['tracks_analyzed']
    }
    for driver, scores in driver_scores.items()
])
driver_scores_df = driver_scores_df.sort_values('综合评分', ascending=False)
driver_scores_csv = f'F1_Driver_Scores_{SEASON}.csv'
try:
driver_scores_df.to_csv(driver_scores_csv, index=False, encoding='utf-8-sig')
print(f"   [OK] 车手综合评分已导出: {driver_scores_csv}")
except Exception as e:
    print(f"   [警告] 车手综合评分导出失败: {str(e)}")

# 2. 车手在不同赛道的表现数据
driver_track_performance_list = []
for driver_abb, tracks in driver_track_performance.items():
    for track_name, perf in tracks.items():
        track_name_cn = next((t[1] for t in TRACKS_TO_ANALYZE if t[0] == track_name), track_name)
        driver_track_performance_list.append({
            '车手': driver_abb,
            '赛道英文名': track_name,
            '赛道中文名': track_name_cn,
            '排位赛差距(秒)': perf.get('quali_delta', np.nan),
            '排位赛位置': perf.get('quali_pos', np.nan),
            '正赛节奏差距(秒)': perf.get('race_pace', np.nan),
            '正赛位置': perf.get('race_pos', np.nan)
        })

driver_track_performance_df = pd.DataFrame(driver_track_performance_list)
driver_track_performance_csv = f'F1_Driver_Track_Performance_{SEASON}.csv'
try:
driver_track_performance_df.to_csv(driver_track_performance_csv, index=False, encoding='utf-8-sig')
print(f"   [OK] 车手赛道表现已导出: {driver_track_performance_csv}")
except Exception as e:
    print(f"   [警告] 车手赛道表现导出失败: {str(e)}")

# 3. 赛道统计数据
track_stats_list = []
for track_name, stats in track_stats.items():
    track_name_cn = next((t[1] for t in TRACKS_TO_ANALYZE if t[0] == track_name), track_name)
    track_stats_list.append({
        '赛道英文名': track_name,
        '赛道中文名': track_name_cn,
        '平均速度(km/h)': stats.get('avg_speed', np.nan),
        '最大速度(km/h)': stats.get('max_speed', np.nan),
        '最小速度(km/h)': stats.get('min_speed', np.nan),
        '速度标准差': stats.get('speed_variance', np.nan),
        '高速比例': stats.get('high_speed_ratio', np.nan),
        '赛道类型': stats.get('track_type', 'Unknown')
    })

track_stats_df = pd.DataFrame(track_stats_list)
track_stats_csv = f'F1_Track_Statistics_{SEASON}.csv'
try:
track_stats_df.to_csv(track_stats_csv, index=False, encoding='utf-8-sig')
print(f"   [OK] 赛道统计数据已导出: {track_stats_csv}")
except Exception as e:
    print(f"   [警告] 赛道统计数据导出失败: {str(e)}")

# 4. 车手详细赛道表现（展开格式，每行一个车手-赛道组合）
driver_track_detailed_list = []
for driver_abb, tracks in driver_track_performance.items():
    for track_name, perf in tracks.items():
        track_name_cn = next((t[1] for t in TRACKS_TO_ANALYZE if t[0] == track_name), track_name)
        
        # 获取该车手在该赛道的综合评分
        quali_delta = perf.get('quali_delta', np.nan)
        race_pace = perf.get('race_pace', np.nan)
        
        if pd.notna(quali_delta) and pd.notna(race_pace):
            track_performance_score = 100 - (quali_delta + race_pace) * 3
            track_performance_score = max(0, min(100, track_performance_score))
        else:
            track_performance_score = np.nan
        
        driver_track_detailed_list.append({
            '车手': driver_abb,
            '赛道英文名': track_name,
            '赛道中文名': track_name_cn,
            '排位赛差距(秒)': quali_delta,
            '排位赛位置': perf.get('quali_pos', np.nan),
            '正赛节奏差距(秒)': race_pace,
            '正赛位置': perf.get('race_pos', np.nan),
            '赛道表现评分': track_performance_score,
            '赛季': SEASON
        })

driver_track_detailed_df = pd.DataFrame(driver_track_detailed_list)
driver_track_detailed_csv = f'F1_Driver_Track_Detailed_{SEASON}.csv'
try:
driver_track_detailed_df.to_csv(driver_track_detailed_csv, index=False, encoding='utf-8-sig')
print(f"   [OK] 车手详细赛道表现已导出: {driver_track_detailed_csv}")
except Exception as e:
    print(f"   [警告] 车手详细赛道表现导出失败: {str(e)}")

print(f"\n所有CSV文件已成功导出！共生成4个CSV文件。")

# ============================================================================
# 创建美化后的仪表盘 - 垂直滚动布局
# ============================================================================

print("\n4. 生成可视化图表...")

# 创建超长画布，支持垂直滚动
# 减少画布高度，因为间距更紧凑了
fig = plt.figure(figsize=(18, 70), facecolor=COLORS['background'])
fig.suptitle(f'F1车队组建分析仪表盘 - {SEASON}赛季数据', 
             fontsize=24, fontweight='bold', y=0.999, color=COLORS['primary'])

# 使用GridSpec创建垂直滚动布局：6行，2列
# 大幅减少间距，使布局更紧凑
gs = GridSpec(6, 2, figure=fig, hspace=0.15, wspace=0.25, 
              left=0.08, right=0.97, top=0.995, bottom=0.01,
              height_ratios=[1.8, 2.2, 1.8, 1.8, 2.2, 2.5])

# ============================================================================
# 1. 车手综合能力对比（第1行，左）
# ============================================================================
ax1 = fig.add_subplot(gs[0, 0])
ax1.set_facecolor(COLORS['card'])

top_drivers = sorted(driver_scores.items(), key=lambda x: x[1]['overall'], reverse=True)[:10]
driver_names = [d[0] for d in top_drivers]
quali_scores = [d[1]['quali_score'] for d in top_drivers]
race_scores = [d[1]['race_score'] for d in top_drivers]
overall_scores = [d[1]['overall'] for d in top_drivers]

x = np.arange(len(driver_names))
width = 0.25

bars1 = ax1.bar(x - width, quali_scores, width, label='排位赛能力', 
                alpha=0.9, color='#FF6B6B', edgecolor='white', linewidth=1.5)
bars2 = ax1.bar(x, race_scores, width, label='正赛节奏', 
                alpha=0.9, color='#4ECDC4', edgecolor='white', linewidth=1.5)
bars3 = ax1.bar(x + width, overall_scores, width, label='综合评分', 
                alpha=0.9, color=COLORS['primary'], edgecolor='white', linewidth=1.5)

ax1.set_xlabel('车手', fontsize=13, color=COLORS['text'], fontweight='bold')
ax1.set_ylabel('评分 (0-100)', fontsize=13, color=COLORS['text'], fontweight='bold')
ax1.set_title('车手综合能力对比', fontsize=16, fontweight='bold', color=COLORS['text'], pad=10)
ax1.set_xticks(x)
ax1.set_xticklabels(driver_names, rotation=45, ha='right', fontsize=12, color=COLORS['text'])
ax1.tick_params(axis='x', labelsize=12)
ax1.tick_params(colors=COLORS['text'])
ax1.legend(loc='upper right', framealpha=0.9, facecolor=COLORS['card'], 
          edgecolor=COLORS['grid'], labelcolor=COLORS['text'])
ax1.set_ylim(0, 110)
ax1.grid(True, alpha=0.2, color=COLORS['grid'], linestyle='--')
ax1.spines['top'].set_visible(False)
ax1.spines['right'].set_visible(False)
ax1.spines['bottom'].set_color(COLORS['grid'])
ax1.spines['left'].set_color(COLORS['grid'])

# ============================================================================
# 2. 车手在不同赛道的表现热力图（第1行，右）
# ============================================================================
ax2 = fig.add_subplot(gs[0, 1])
ax2.set_facecolor(COLORS['card'])

heatmap_data = []
heatmap_drivers = driver_names[:12]
heatmap_tracks = [t[0] for t in TRACKS_TO_ANALYZE if t[0] in track_stats]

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

heatmap_df = pd.DataFrame(heatmap_data, index=heatmap_drivers, 
                          columns=[track_stats[t]['name_cn'] for t in heatmap_tracks])

sns.heatmap(heatmap_df, annot=True, fmt='.0f', cmap='RdYlGn_r', 
            vmin=0, vmax=100, ax=ax2, 
            cbar_kws={'label': '表现评分', 'shrink': 0.6},
            linewidths=1.5, linecolor=COLORS['grid'],
            annot_kws={'size': 10, 'color': 'black', 'weight': 'bold'})
ax2.tick_params(axis='x', labelsize=11, rotation=45)
ax2.tick_params(axis='y', labelsize=11)
ax2.set_title('车手在不同赛道的表现热力图', fontsize=16, fontweight='bold', 
              color=COLORS['text'], pad=10)
ax2.set_xlabel('赛道', fontsize=13, color=COLORS['text'], fontweight='bold')
ax2.set_ylabel('车手', fontsize=13, color=COLORS['text'], fontweight='bold')
ax2.tick_params(colors=COLORS['text'])

# ============================================================================
# 3. 赛道特性分析（第2行，左）
# ============================================================================
ax3 = fig.add_subplot(gs[1, 0])
ax3.set_facecolor(COLORS['card'])

track_names_cn = [track_stats[t]['name_cn'] for t in heatmap_tracks]
avg_speeds = [track_stats[t].get('avg_speed', 0) for t in heatmap_tracks]

colors_map = {'High Speed': '#FF4444', 'Technical': '#4444FF', 
              'Mixed': '#44FF44', 'Unknown': '#888888'}
track_colors = [colors_map.get(track_stats[t].get('track_type', 'Unknown'), '#888888') 
                for t in heatmap_tracks]

bars = ax3.barh(range(len(track_names_cn)), avg_speeds, color=track_colors, 
                alpha=0.8, edgecolor='white', linewidth=1.5)
ax3.set_yticks(range(len(track_names_cn)))
ax3.set_yticklabels(track_names_cn, fontsize=12, color=COLORS['text'])
ax3.tick_params(axis='y', labelsize=12)
ax3.set_xlabel('平均速度 (km/h)', fontsize=13, color=COLORS['text'], fontweight='bold')
ax3.set_title('赛道特性 - 平均速度', fontsize=16, fontweight='bold', 
              color=COLORS['text'], pad=10)
ax3.invert_yaxis()
ax3.grid(True, alpha=0.2, color=COLORS['grid'], linestyle='--', axis='x')
ax3.tick_params(colors=COLORS['text'])
ax3.spines['top'].set_visible(False)
ax3.spines['right'].set_visible(False)
ax3.spines['bottom'].set_color(COLORS['grid'])
ax3.spines['left'].set_color(COLORS['grid'])

legend_elements = [Patch(facecolor=color, label=track_type, edgecolor='white', linewidth=1) 
                  for track_type, color in colors_map.items()]
ax3.legend(handles=legend_elements, loc='lower right', fontsize=8, 
          framealpha=0.9, facecolor=COLORS['card'], edgecolor=COLORS['grid'],
          labelcolor=COLORS['text'])

# ============================================================================
# 4. 车手排位赛 vs 正赛表现散点图（第2行，右）
# ============================================================================
ax4 = fig.add_subplot(gs[1, 1])
ax4.set_facecolor(COLORS['card'])

quali_values = []
race_values = []
driver_labels = []

for driver, scores in driver_scores.items():
    if scores['quali_score'] > 0 and scores['race_score'] > 0:
        quali_values.append(scores['quali_score'])
        race_values.append(scores['race_score'])
        driver_labels.append(driver)

scatter = ax4.scatter(quali_values, race_values, s=150, alpha=0.7, 
                      c=range(len(quali_values)), cmap='viridis',
                      edgecolors='white', linewidths=1.5)

# 减少标签重叠：只标注部分车手
for i, driver in enumerate(driver_labels):
    if i % 2 == 0 or driver in ['VER', 'HAM', 'LEC', 'PER', 'RUS']:  # 标注重要车手和每隔一个
        ax4.annotate(driver, (quali_values[i], race_values[i]), 
                    fontsize=9, alpha=0.9, color=COLORS['text'], weight='bold',
                    bbox=dict(boxstyle='round,pad=0.3', facecolor=COLORS['card'], 
                             edgecolor=COLORS['grid'], alpha=0.7))

ax4.set_xlabel('排位赛能力评分', fontsize=13, color=COLORS['text'], fontweight='bold')
ax4.set_ylabel('正赛节奏评分', fontsize=13, color=COLORS['text'], fontweight='bold')
ax4.set_title('车手能力分布：排位赛 vs 正赛', fontsize=16, fontweight='bold', 
              color=COLORS['text'], pad=10)
ax4.grid(True, alpha=0.2, color=COLORS['grid'], linestyle='--')
ax4.plot([0, 100], [0, 100], 'r--', alpha=0.5, linewidth=2, label='平衡线')
ax4.legend(framealpha=0.9, facecolor=COLORS['card'], edgecolor=COLORS['grid'],
          labelcolor=COLORS['text'])
ax4.tick_params(colors=COLORS['text'])
ax4.spines['top'].set_visible(False)
ax4.spines['right'].set_visible(False)
ax4.spines['bottom'].set_color(COLORS['grid'])
ax4.spines['left'].set_color(COLORS['grid'])

# ============================================================================
# 5. 赛道类型 vs 车手表现（第3行，跨两列）
# ============================================================================
ax5 = fig.add_subplot(gs[2, :])
# 调整图表内部布局，避免标签重叠
plt.setp(ax5.xaxis.get_majorticklabels(), rotation=45, ha='right')
ax5.set_facecolor(COLORS['card'])

track_type_performance = {'High Speed': [], 'Technical': [], 'Mixed': []}

for driver in heatmap_drivers:
    for track in heatmap_tracks:
        track_type = track_stats[track].get('track_type', 'Unknown')
        if track_type in track_type_performance:
            if driver in driver_track_performance and track in driver_track_performance[driver]:
                perf = driver_track_performance[driver][track]
                if 'quali_delta' in perf and pd.notna(perf['quali_delta']):
                    track_type_performance[track_type].append({
                        'driver': driver,
                        'track': track,
                        'performance': 100 - perf['quali_delta'] * 10
                    })

box_data = []
box_labels = []
for track_type, perfs in track_type_performance.items():
    if perfs:
        box_data.append([p['performance'] for p in perfs])
        box_labels.append(f"{track_type}\n({len(perfs)}数据点)")

if box_data:
    bp = ax5.boxplot(box_data, labels=box_labels, patch_artist=True)
    colors = ['#FF6B6B', '#4ECDC4', '#FFE66D']
    for patch, color in zip(bp['boxes'], colors[:len(bp['boxes'])]):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)
        patch.set_edgecolor('white')
        patch.set_linewidth(1.5)
    
    for element in ['whiskers', 'fliers', 'means', 'medians', 'caps']:
        plt.setp(bp[element], color=COLORS['text'], linewidth=1.5)

ax5.set_ylabel('表现评分', fontsize=13, color=COLORS['text'], fontweight='bold')
ax5.set_title('不同赛道类型下车手表现分布', fontsize=16, fontweight='bold', 
              color=COLORS['text'], pad=10)
ax5.grid(True, alpha=0.2, color=COLORS['grid'], linestyle='--', axis='y')
ax5.tick_params(colors=COLORS['text'])
ax5.spines['top'].set_visible(False)
ax5.spines['right'].set_visible(False)
ax5.spines['bottom'].set_color(COLORS['grid'])
ax5.spines['left'].set_color(COLORS['grid'])

# ============================================================================
# 6. 车手一致性分析（第4行，左）
# ============================================================================
ax6 = fig.add_subplot(gs[3, 0])
ax6.set_facecolor(COLORS['card'])

consistency_scores = [driver_scores[d]['consistency'] for d in driver_names[:10]]
colors_consistency = plt.cm.RdYlGn([s/100 for s in consistency_scores])

bars = ax6.barh(range(len(driver_names[:10])), consistency_scores, 
                color=colors_consistency, alpha=0.8, edgecolor='white', linewidth=1.5)
ax6.set_yticks(range(len(driver_names[:10])))
ax6.set_yticklabels(driver_names[:10], fontsize=12, color=COLORS['text'])
ax6.tick_params(axis='y', labelsize=12)
ax6.set_xlabel('一致性评分', fontsize=13, color=COLORS['text'], fontweight='bold')
ax6.set_title('车手表现一致性', fontsize=16, fontweight='bold', 
              color=COLORS['text'], pad=10)
ax6.invert_yaxis()
ax6.set_xlim(0, 100)
ax6.grid(True, alpha=0.2, color=COLORS['grid'], linestyle='--', axis='x')
ax6.tick_params(colors=COLORS['text'])
ax6.spines['top'].set_visible(False)
ax6.spines['right'].set_visible(False)
ax6.spines['bottom'].set_color(COLORS['grid'])
ax6.spines['left'].set_color(COLORS['grid'])

# ============================================================================
# 7. 推荐车手组合分析（第4行，右）
# ============================================================================
ax7 = fig.add_subplot(gs[3, 1])
ax7.set_facecolor(COLORS['card'])

quali_specialists = sorted(driver_scores.items(), 
                          key=lambda x: x[1]['quali_score'], reverse=True)[:5]
race_specialists = sorted(driver_scores.items(), 
                         key=lambda x: x[1]['race_score'], reverse=True)[:5]

quali_names = [d[0] for d in quali_specialists]
race_names = [d[0] for d in race_specialists]

x_pos = np.arange(max(len(quali_names), len(race_names)))
width = 0.35

quali_vals = [driver_scores[d]['quali_score'] for d in quali_names]
race_vals = [driver_scores[d]['race_score'] for d in race_names]

while len(quali_vals) < len(x_pos):
    quali_vals.append(0)
    quali_names.append('')
while len(race_vals) < len(x_pos):
    race_vals.append(0)
    race_names.append('')

bars1 = ax7.bar(x_pos - width/2, quali_vals[:len(x_pos)], width, 
                label='排位赛专家', alpha=0.9, color='#FF6B6B', 
                edgecolor='white', linewidth=1.5)
bars2 = ax7.bar(x_pos + width/2, race_vals[:len(x_pos)], width, 
                label='正赛专家', alpha=0.9, color='#4ECDC4', 
                edgecolor='white', linewidth=1.5)

ax7.set_xlabel('车手', fontsize=13, color=COLORS['text'], fontweight='bold')
ax7.set_ylabel('专项评分', fontsize=13, color=COLORS['text'], fontweight='bold')
ax7.set_title('推荐车手组合：排位赛专家 vs 正赛专家', fontsize=16, fontweight='bold', 
              color=COLORS['text'], pad=10)
ax7.set_xticks(x_pos)
# 修复第7个图表的X轴标签 - 应该显示车手名字，不是赛道名字
ax7.set_xticklabels([f"{q}\n{r}" if q and r else (q or r) for q, r in zip(quali_names[:len(x_pos)], race_names[:len(x_pos)])], 
                    fontsize=10, rotation=45, ha='right', color=COLORS['text'])
ax7.tick_params(axis='x', labelsize=10)
ax7.legend(framealpha=0.9, facecolor=COLORS['card'], edgecolor=COLORS['grid'],
          labelcolor=COLORS['text'])
ax7.grid(True, alpha=0.2, color=COLORS['grid'], linestyle='--', axis='y')
ax7.tick_params(colors=COLORS['text'])
ax7.spines['top'].set_visible(False)
ax7.spines['right'].set_visible(False)
ax7.spines['bottom'].set_color(COLORS['grid'])
ax7.spines['left'].set_color(COLORS['grid'])

# ============================================================================
# 8. 赛道难度分析（第5行，跨两列）
# ============================================================================
ax8 = fig.add_subplot(gs[4, :])
ax8.set_facecolor(COLORS['card'])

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

if track_difficulty:
    track_names_difficulty = [track_difficulty[t]['name_cn'] for t in heatmap_tracks if t in track_difficulty]
    difficulties = [track_difficulty[t]['difficulty'] for t in heatmap_tracks if t in track_difficulty]
    avg_perfs = [track_difficulty[t]['avg_performance'] for t in heatmap_tracks if t in track_difficulty]
    
    ax8_twin = ax8.twinx()
    
    bars = ax8.bar(range(len(track_names_difficulty)), difficulties, 
                   alpha=0.8, color='#4ECDC4', edgecolor='white', linewidth=1.5,
                   label='难度（标准差）')
    line = ax8_twin.plot(range(len(track_names_difficulty)), avg_perfs, 
                         'ro-', linewidth=3, markersize=10, label='平均表现差距',
                         markerfacecolor='#FF6B6B', markeredgecolor='white', markeredgewidth=2)
    
    ax8.set_xlabel('赛道', fontsize=13, color=COLORS['text'], fontweight='bold')
    ax8.set_ylabel('难度（表现标准差）', fontsize=13, color='#4ECDC4', fontweight='bold')
    ax8_twin.set_ylabel('平均表现差距（秒）', fontsize=13, color='#FF6B6B', fontweight='bold')
    ax8.set_title('赛道难度分析', fontsize=16, fontweight='bold', 
                  color=COLORS['text'], pad=10)
    ax8.set_xticks(range(len(track_names_difficulty)))
    ax8.set_xticklabels(track_names_difficulty, rotation=45, ha='right', 
                       fontsize=12, color=COLORS['text'])
    ax8.tick_params(axis='x', labelsize=12)
    ax8.tick_params(axis='y', labelcolor='#4ECDC4', colors='#4ECDC4')
    ax8_twin.tick_params(axis='y', labelcolor='#FF6B6B', colors='#FF6B6B')
    ax8.grid(True, alpha=0.2, color=COLORS['grid'], linestyle='--', axis='y')
    ax8.spines['top'].set_visible(False)
    ax8.spines['bottom'].set_color(COLORS['grid'])
    ax8.spines['left'].set_color('#4ECDC4')
    ax8.spines['right'].set_color('#FF6B6B')
    
    lines1, labels1 = ax8.get_legend_handles_labels()
    lines2, labels2 = ax8_twin.get_legend_handles_labels()
    ax8.legend(lines1 + lines2, labels1 + labels2, loc='upper left',
              framealpha=0.9, facecolor=COLORS['card'], edgecolor=COLORS['grid'],
              labelcolor=COLORS['text'])

# ============================================================================
# 9. 综合推荐报告（底部）- 修复乱码
# ============================================================================
ax9 = fig.add_subplot(gs[5, :])
ax9.axis('off')
ax9.set_facecolor(COLORS['card'])

top_3_overall = sorted(driver_scores.items(), key=lambda x: x[1]['overall'], reverse=True)[:3]
top_quali = sorted(driver_scores.items(), key=lambda x: x[1]['quali_score'], reverse=True)[:1][0]
top_race = sorted(driver_scores.items(), key=lambda x: x[1]['race_score'], reverse=True)[:1][0]
top_consistent = sorted(driver_scores.items(), key=lambda x: x[1]['consistency'], reverse=True)[:1][0]

# 使用sans-serif字体而不是monospace，避免乱码
report_text = f"""
{'='*90}
车队组建分析报告 - {SEASON}赛季数据分析
{'='*90}

【综合评分TOP 3车手】
"""
for i, (driver, scores) in enumerate(top_3_overall, 1):
    report_text += f"  {i}. {driver}: 综合评分 {scores['overall']:.1f}分 "
    report_text += f"(排位赛: {scores['quali_score']:.1f}, 正赛: {scores['race_score']:.1f}, 一致性: {scores['consistency']:.1f})\n"

report_text += f"""
【专项推荐】
  • 最佳排位赛车手: {top_quali[0]} (排位赛评分: {top_quali[1]['quali_score']:.1f}分)
  • 最佳正赛车手: {top_race[0]} (正赛评分: {top_race[1]['race_score']:.1f}分)
  • 最稳定车手: {top_consistent[0]} (一致性评分: {top_consistent[1]['consistency']:.1f}分)

【推荐车手组合策略】
  策略1 - 全能型组合: {top_3_overall[0][0]} + {top_3_overall[1][0]}
    → 优势: 综合实力强，适应各种赛道
    → 适用: 追求稳定成绩的车队
  
  策略2 - 互补型组合: {top_quali[0]} (排位赛专家) + {top_race[0]} (正赛专家)
    → 优势: 排位赛获得好位置，正赛保持节奏
    → 适用: 追求策略灵活性的车队
  
  策略3 - 稳定性组合: {top_consistent[0]} + {top_3_overall[0][0]}
    → 优势: 表现稳定，减少失误
    → 适用: 追求长期发展的车队

【赛道调教建议】
"""
for track in heatmap_tracks[:3]:
    track_info = track_stats[track]
    report_text += f"  • {track_info['name_cn']}: {track_info.get('track_type', 'Unknown')}类型"
    if 'avg_speed' in track_info and pd.notna(track_info['avg_speed']):
        report_text += f", 平均速度 {track_info['avg_speed']:.0f} km/h"
    report_text += "\n"

report_text += f"""
【数据说明】
  • 分析了 {len(track_stats)} 条赛道的数据
  • 评估了 {len(driver_scores)} 名车手的表现
  • 评分基于排位赛表现(40%)、正赛节奏(50%)和一致性(10%)
  • 数据来源: {SEASON}赛季 F1官方数据

{'='*90}
"""

ax9.text(0.05, 0.95, report_text, transform=ax9.transAxes, fontsize=12,
         family='sans-serif', verticalalignment='top', color=COLORS['text'],
         bbox=dict(boxstyle='round,pad=1.5', facecolor=COLORS['card'], 
                  edgecolor=COLORS['primary'], linewidth=3, alpha=0.9))

print("\n" + "="*60)
print("仪表盘生成完成！")
print("="*60)
print("\n【使用说明】")
print("- 仪表盘采用垂直长布局，适合不同尺寸的屏幕")
print("- 由于matplotlib窗口限制，建议使用以下方式查看：")
print("  1. 使用窗口的滚动条（如果可用）")
print("  2. 使用鼠标中键拖拽移动视图")
print("  3. 使用工具栏的缩放和平移工具")
print("  4. 保存为PDF文件查看完整内容（推荐）")
print("\n【分析建议】")
print("1. 查看车手综合能力对比，选择评分高的车手")
print("2. 查看热力图，了解车手在不同赛道的适应性")
print("3. 根据赛道类型选择擅长该类型赛道的车手")
print("4. 考虑车手组合的互补性（排位赛+正赛）")
print("5. 参考底部综合推荐报告做出最终决策")
print("\n【提示】")
print("- 图表已优化间距，避免重叠")
print("- 如果窗口显示不完整，建议保存为PDF查看")
print("- 建议使用全屏模式以获得最佳查看体验")
print("\n")

# 优化布局，避免重叠，但保持紧凑
try:
    plt.tight_layout(rect=[0, 0, 1, 0.995], h_pad=0.15, w_pad=0.25)
except:
    pass

# 保存为PDF文件（推荐方式查看完整内容）
try:
    pdf_filename = f'F1_Team_Building_Dashboard_{SEASON}.pdf'
    fig.savefig(pdf_filename, format='pdf', dpi=150, bbox_inches='tight', 
                facecolor=COLORS['background'], edgecolor='none')
    print(f"仪表盘已保存为PDF文件: {pdf_filename}")
    print("建议使用PDF阅读器打开查看完整内容，支持滚动和缩放")
except Exception as e:
    print(f"保存PDF失败: {e}")

# 显示窗口
plt.show()
