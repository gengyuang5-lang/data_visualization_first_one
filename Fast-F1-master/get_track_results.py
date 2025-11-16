"""
获取各个赛道的车手和车队成绩信息
================================
演示如何使用FastF1 API获取完整的成绩数据
"""

import pandas as pd
import numpy as np
import fastf1

print("="*60)
print("获取各个赛道的车手和车队成绩信息")
print("="*60)

SEASON = 2024
TRACKS_TO_ANALYZE = [
    ("Bahrain", "巴林"),
    ("Monaco", "摩纳哥"),
    ("Silverstone", "银石"),
    ("Monza", "蒙扎"),
    ("Suzuka", "铃鹿"),
    ("Singapore", "新加坡"),
]

# 存储所有赛道的成绩数据
all_driver_results = []
all_team_results = []

print("\n正在加载数据...\n")

for track_name, track_name_cn in TRACKS_TO_ANALYZE:
    try:
        print(f"处理 {track_name_cn} ({track_name})...")
        
        # 加载排位赛数据
        quali = fastf1.get_session(SEASON, track_name, 'Q')
        quali.load(telemetry=False, weather=False, messages=False)
        
        # 加载正赛数据
        race = fastf1.get_session(SEASON, track_name, 'R')
        race.load(telemetry=False, weather=False, messages=False)
        
        # ====================================================================
        # 1. 获取排位赛成绩（车手）
        # ====================================================================
        if not quali.results.empty:
            for idx, driver_row in quali.results.iterrows():
                all_driver_results.append({
                    '赛道': track_name_cn,
                    '赛道英文名': track_name,
                    '赛季': SEASON,
                    '比赛类型': '排位赛',
                    '车手编号': driver_row.get('DriverNumber', ''),
                    '车手简称': driver_row.get('Abbreviation', ''),
                    '车手全名': driver_row.get('FullName', ''),
                    '车队': driver_row.get('TeamName', ''),
                    '位置': driver_row.get('Position', np.nan),
                    'Q1时间': driver_row.get('Q1', pd.NaT),
                    'Q2时间': driver_row.get('Q2', pd.NaT),
                    'Q3时间': driver_row.get('Q3', pd.NaT),
                    '最快圈': None,  # 排位赛不适用
                    '积分': driver_row.get('Points', 0),
                    '状态': driver_row.get('Status', ''),
                })
        
        # ====================================================================
        # 2. 获取正赛成绩（车手）
        # ====================================================================
        if not race.results.empty:
            for idx, driver_row in race.results.iterrows():
                # 获取最快圈
                driver_abb = driver_row.get('Abbreviation', '')
                fastest_lap = None
                try:
                    driver_laps = race.laps.pick_drivers(driver_abb).pick_fastest()
                    if len(driver_laps) > 0 and pd.notna(driver_laps['LapTime'].iloc[0]):
                        fastest_lap = driver_laps['LapTime'].iloc[0]
                except:
                    pass
                
                all_driver_results.append({
                    '赛道': track_name_cn,
                    '赛道英文名': track_name,
                    '赛季': SEASON,
                    '比赛类型': '正赛',
                    '车手编号': driver_row.get('DriverNumber', ''),
                    '车手简称': driver_row.get('Abbreviation', ''),
                    '车手全名': driver_row.get('FullName', ''),
                    '车队': driver_row.get('TeamName', ''),
                    '位置': driver_row.get('Position', np.nan),
                    '发车位': driver_row.get('GridPosition', np.nan),
                    '正赛时间': driver_row.get('Time', pd.NaT),
                    '最快圈': fastest_lap,
                    '圈数': driver_row.get('Laps', np.nan),
                    '积分': driver_row.get('Points', 0),
                    '状态': driver_row.get('Status', ''),
                })
        
        # ====================================================================
        # 3. 计算车队成绩（按正赛积分统计）
        # ====================================================================
        if not race.results.empty:
            # 按车队分组统计积分
            team_points = race.results.groupby('TeamName')['Points'].sum().reset_index()
            
            for idx, team_row in team_points.iterrows():
                team_name = team_row['TeamName']
                team_points_total = team_row['Points']
                
                # 获取该车队在正赛中的最好位置
                team_drivers = race.results[race.results['TeamName'] == team_name]
                best_position = team_drivers['Position'].min() if not team_drivers.empty else np.nan
                
                # 获取车队车手列表
                team_driver_list = ', '.join(team_drivers['Abbreviation'].tolist())
                
                all_team_results.append({
                    '赛道': track_name_cn,
                    '赛道英文名': track_name,
                    '赛季': SEASON,
                    '车队': team_name,
                    '车队积分': team_points_total,
                    '最好位置': best_position,
                    '车手': team_driver_list,
                })
        
        print(f"  [OK] {track_name_cn} - 车手: {len(race.results)} 人, 车队: {len(team_points)} 支")
        
    except Exception as e:
        print(f"  [ERROR] {track_name_cn} 加载失败: {str(e)}")
        continue

print(f"\n数据加载完成！")
print(f"- 车手成绩记录: {len(all_driver_results)} 条")
print(f"- 车队成绩记录: {len(all_team_results)} 条")

# ====================================================================
# 4. 创建DataFrame并导出
# ====================================================================

if all_driver_results:
    driver_df = pd.DataFrame(all_driver_results)
    
    # 转换时间格式为字符串（便于查看）
    time_columns = ['Q1时间', 'Q2时间', 'Q3时间', '正赛时间', '最快圈']
    for col in time_columns:
        if col in driver_df.columns:
            driver_df[col] = driver_df[col].apply(
                lambda x: str(x) if pd.notna(x) else ''
            )
    
    # 导出车手成绩CSV
    driver_csv = f'F1_Driver_Results_{SEASON}.csv'
    driver_df.to_csv(driver_csv, index=False, encoding='utf-8-sig')
    print(f"\n车手成绩已导出: {driver_csv}")
    
    # 显示示例数据
    print("\n【车手成绩示例】")
    print(driver_df.head(10).to_string(index=False))

if all_team_results:
    team_df = pd.DataFrame(all_team_results)
    
    # 导出车队成绩CSV
    team_csv = f'F1_Team_Results_{SEASON}.csv'
    team_df.to_csv(team_csv, index=False, encoding='utf-8-sig')
    print(f"\n车队成绩已导出: {team_csv}")
    
    # 显示示例数据
    print("\n【车队成绩示例】")
    print(team_df.head(10).to_string(index=False))

# ====================================================================
# 5. 数据分析示例
# ====================================================================

print("\n" + "="*60)
print("数据分析示例")
print("="*60)

if all_driver_results:
    driver_df = pd.DataFrame(all_driver_results)
    
    # 统计每个车手的总积分
    driver_total_points = driver_df[driver_df['比赛类型'] == '正赛'].groupby('车手简称')['积分'].sum().sort_values(ascending=False)
    print("\n【车手总积分排名】")
    for driver, points in driver_total_points.head(10).items():
        print(f"  {driver:3s}: {points:5.1f} 分")
    
    # 统计每个车队的总积分
    team_total_points = driver_df[driver_df['比赛类型'] == '正赛'].groupby('车队')['积分'].sum().sort_values(ascending=False)
    print("\n【车队总积分排名】")
    for team, points in team_total_points.items():
        print(f"  {team:20s}: {points:5.1f} 分")

print("\n" + "="*60)
print("完成！")
print("="*60)
print("\n数据说明:")
print("- Session.results 包含完整的车手成绩信息")
print("- 包括: Position, Points, Time, GridPosition, Status, Laps 等")
print("- 包括: TeamName, Abbreviation, FullName 等车手和车队信息")
print("- 排位赛包含 Q1, Q2, Q3 时间")
print("- 正赛包含最快圈、总时间、状态等信息")

