"""
Fast-F1 综合仪表盘
==================
将所有示例图表整合到一个仪表盘中同时显示
"""

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.collections import LineCollection
from timple.timedelta import strftimedelta

import fastf1
import fastf1.plotting
from fastf1.core import Laps

# 配置中文字体支持（必须在setup_mpl之前设置）
import platform
if platform.system() == 'Windows':
    # Windows系统常用中文字体，按优先级排序
    plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'KaiTi', 'FangSong', 'Arial']
else:
    # Linux/Mac系统
    plt.rcParams['font.sans-serif'] = ['WenQuanYi Micro Hei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题

# 启用 Matplotlib 支持并加载 FastF1 配色方案
fastf1.plotting.setup_mpl(mpl_timedelta_support=True, color_scheme='fastf1')

# 重新设置字体（因为setup_mpl可能会覆盖字体设置）
if platform.system() == 'Windows':
    plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'KaiTi', 'FangSong', 'Arial']
plt.rcParams['axes.unicode_minus'] = False

# 创建一个大画布，包含多个子图
fig = plt.figure(figsize=(20, 16))
gs = fig.add_gridspec(4, 3, hspace=0.3, wspace=0.3)

print("正在加载数据，请稍候...")

# ============================================================================
# 1. 速度轨迹对比图 (左上)
# ============================================================================
print("1. 加载速度轨迹对比数据...")
ax1 = fig.add_subplot(gs[0, 0])
session1 = fastf1.get_session(2021, 'Spanish Grand Prix', 'Q')
session1.load()

ver_lap = session1.laps.pick_drivers('VER').pick_fastest()
ham_lap = session1.laps.pick_drivers('HAM').pick_fastest()

ver_tel = ver_lap.get_car_data().add_distance()
ham_tel = ham_lap.get_car_data().add_distance()

rbr_color = fastf1.plotting.get_team_color(ver_lap['Team'], session=session1)
mer_color = fastf1.plotting.get_team_color(ham_lap['Team'], session=session1)

ax1.plot(ver_tel['Distance'], ver_tel['Speed'], color=rbr_color, label='VER', linewidth=2)
ax1.plot(ham_tel['Distance'], ham_tel['Speed'], color=mer_color, label='HAM', linewidth=2)
ax1.set_xlabel('Distance (m)')
ax1.set_ylabel('Speed (km/h)')
ax1.legend()
ax1.set_title('速度轨迹对比\n2021西班牙站排位赛', fontsize=10, fontweight='bold')
ax1.grid(True, alpha=0.3)

# ============================================================================
# 2. 排位赛结果 (中上)
# ============================================================================
print("2. 加载排位赛结果数据...")
ax2 = fig.add_subplot(gs[0, 1])
drivers = pd.unique(session1.laps['Driver'])
list_fastest_laps = list()
for drv in drivers:
    drvs_fastest_lap = session1.laps.pick_drivers(drv).pick_fastest()
    list_fastest_laps.append(drvs_fastest_lap)
fastest_laps = Laps(list_fastest_laps).sort_values(by='LapTime').reset_index(drop=True)

pole_lap = fastest_laps.pick_fastest()
fastest_laps['LapTimeDelta'] = fastest_laps['LapTime'] - pole_lap['LapTime']

team_colors = list()
for index, lap in fastest_laps.iterlaps():
    color = fastf1.plotting.get_team_color(lap['Team'], session=session1)
    team_colors.append(color)

ax2.barh(fastest_laps.index, fastest_laps['LapTimeDelta'],
         color=team_colors, edgecolor='grey')
ax2.set_yticks(fastest_laps.index)
ax2.set_yticklabels(fastest_laps['Driver'])
ax2.invert_yaxis()
ax2.set_axisbelow(True)
ax2.xaxis.grid(True, which='major', linestyle='--', color='black', zorder=-1000, alpha=0.3)
ax2.set_xlabel('时间差 (秒)')
ax2.set_title('排位赛结果\n2021西班牙站', fontsize=10, fontweight='bold')

# ============================================================================
# 3. 赛道速度可视化 (右上)
# ============================================================================
print("3. 加载赛道速度数据...")
ax3 = fig.add_subplot(gs[0, 2])
year = 2021
wknd = 9
ses = 'R'
driver = 'RIC'
colormap = mpl.cm.plasma

session_track = fastf1.get_session(year, wknd, ses)
weekend = session_track.event
session_track.load()
lap = session_track.laps.pick_drivers(driver).pick_fastest()

x = lap.telemetry['X']
y = lap.telemetry['Y']
color = lap.telemetry['Speed']

points = np.array([x, y]).T.reshape(-1, 1, 2)
segments = np.concatenate([points[:-1], points[1:]], axis=1)

ax3.axis('off')
ax3.plot(lap.telemetry['X'], lap.telemetry['Y'],
         color='black', linestyle='-', linewidth=8, zorder=0)

norm = plt.Normalize(color.min(), color.max())
lc = LineCollection(segments, cmap=colormap, norm=norm,
                    linestyle='-', linewidth=3)
lc.set_array(color)
line = ax3.add_collection(lc)

ax3.set_title(f'{driver} 赛道速度图\n{weekend.name} {year}', fontsize=10, fontweight='bold')
cbar = plt.colorbar(lc, ax=ax3, fraction=0.046, pad=0.04)
cbar.set_label('Speed (km/h)', rotation=270, labelpad=15)

# ============================================================================
# 4. 车手单圈时间分布 (左中)
# ============================================================================
print("4. 加载单圈时间分布数据...")
ax4 = fig.add_subplot(gs[1, 0])
race = fastf1.get_session(2023, "Azerbaijan", 'R')
race.load()

point_finishers = race.drivers[:10]
driver_laps = race.laps.pick_drivers(point_finishers).pick_quicklaps()
driver_laps = driver_laps.reset_index()

finishing_order = [race.get_driver(i)["Abbreviation"] for i in point_finishers]
driver_laps["LapTime(s)"] = driver_laps["LapTime"].dt.total_seconds()

sns.violinplot(data=driver_laps,
               x="Driver",
               y="LapTime(s)",
               hue="Driver",
               inner=None,
               density_norm="area",
               order=finishing_order,
               palette=fastf1.plotting.get_driver_color_mapping(session=race),
               ax=ax4)

sns.swarmplot(data=driver_laps,
              x="Driver",
              y="LapTime(s)",
              order=finishing_order,
              hue="Compound",
              palette=fastf1.plotting.get_compound_mapping(session=race),
              hue_order=["SOFT", "MEDIUM", "HARD"],
              linewidth=0,
              size=3,
              ax=ax4)

ax4.set_xlabel("车手")
ax4.set_ylabel("单圈时间 (秒)")
ax4.set_title("单圈时间分布\n2023阿塞拜疆站", fontsize=10, fontweight='bold')
ax4.legend([], [], frameon=False)
sns.despine(left=True, bottom=True, ax=ax4)

# ============================================================================
# 5. 车手单圈时间散点图 (中中)
# ============================================================================
print("5. 加载车手单圈时间数据...")
ax5 = fig.add_subplot(gs[1, 1])
driver_laps_scatter = race.laps.pick_drivers("ALO").pick_quicklaps().reset_index()

sns.scatterplot(data=driver_laps_scatter,
                x="LapNumber",
                y="LapTime",
                ax=ax5,
                hue="Compound",
                palette=fastf1.plotting.get_compound_mapping(session=race),
                s=60,
                linewidth=0,
                legend='auto')

ax5.set_xlabel("圈数")
ax5.set_ylabel("单圈时间")
ax5.invert_yaxis()
ax5.set_title("Alonso 单圈时间\n2023阿塞拜疆站", fontsize=10, fontweight='bold')
ax5.grid(color='w', which='major', axis='both', alpha=0.3)
sns.despine(left=True, bottom=True, ax=ax5)

# ============================================================================
# 6. 轮胎策略图 (右中)
# ============================================================================
print("6. 加载轮胎策略数据...")
ax6 = fig.add_subplot(gs[1, 2])
session_strategy = fastf1.get_session(2022, "Hungary", 'R')
session_strategy.load()
laps_strategy = session_strategy.laps

drivers_strategy = session_strategy.drivers
drivers_strategy = [session_strategy.get_driver(driver)["Abbreviation"] for driver in drivers_strategy]

stints = laps_strategy[["Driver", "Stint", "Compound", "LapNumber"]]
stints = stints.groupby(["Driver", "Stint", "Compound"])
stints = stints.count().reset_index()
stints = stints.rename(columns={"LapNumber": "StintLength"})

for driver in drivers_strategy:
    driver_stints = stints.loc[stints["Driver"] == driver]
    previous_stint_end = 0
    for idx, row in driver_stints.iterrows():
        compound_color = fastf1.plotting.get_compound_color(row["Compound"],
                                                            session=session_strategy)
        ax6.barh(
            y=driver,
            width=row["StintLength"],
            left=previous_stint_end,
            color=compound_color,
            edgecolor="black",
            fill=True
        )
        previous_stint_end += row["StintLength"]

ax6.set_title("轮胎策略\n2022匈牙利站", fontsize=10, fontweight='bold')
ax6.set_xlabel("圈数")
ax6.grid(False)
ax6.invert_yaxis()
ax6.spines['top'].set_visible(False)
ax6.spines['right'].set_visible(False)
ax6.spines['left'].set_visible(False)

# ============================================================================
# 7. 车手风格化图表 (左下)
# ============================================================================
print("7. 加载车手风格化数据...")
ax7 = fig.add_subplot(gs[2, 0])
for driver in ('HAM', 'PER', 'VER', 'RUS'):
    laps = race.laps.pick_drivers(driver).pick_quicklaps().reset_index()
    style = fastf1.plotting.get_driver_style(identifier=driver,
                                            style=['color', 'linestyle'],
                                            session=race)
    ax7.plot(laps['LapTime'], **style, label=driver, linewidth=2)

ax7.set_xlabel("圈数")
ax7.set_ylabel("单圈时间")
ax7.legend()
ax7.set_title("车手单圈时间对比\n2023阿塞拜疆站", fontsize=10, fontweight='bold')
ax7.grid(True, alpha=0.3)

# ============================================================================
# 8. 位置变化图 (中下)
# ============================================================================
print("8. 加载位置变化数据...")
ax8 = fig.add_subplot(gs[2, 1:3])
session_pos = fastf1.get_session(2021, 'Spanish Grand Prix', 'R')
session_pos.load(telemetry=False, weather=False)

for drv in session_pos.drivers:
    drv_laps = session_pos.laps.pick_drivers(drv)
    abb = drv_laps['Driver'].iloc[0]
    style = fastf1.plotting.get_driver_style(identifier=abb,
                                            style=['color', 'linestyle'],
                                            session=session_pos)
    ax8.plot(drv_laps['LapNumber'], drv_laps['Position'],
             label=abb, **style, linewidth=2)

ax8.set_xlabel("圈数")
ax8.set_ylabel("位置")
ax8.set_title("比赛位置变化\n2021西班牙站", fontsize=10, fontweight='bold')
ax8.invert_yaxis()
ax8.legend(bbox_to_anchor=(1.05, 1), loc='upper left', ncol=2, fontsize=8)
ax8.grid(True, alpha=0.3)

# ============================================================================
# 9. 车队速度排名 (左下)
# ============================================================================
print("9. 加载车队速度排名数据...")
ax9 = fig.add_subplot(gs[3, 0])
session_team = fastf1.get_session(2021, 'Spanish Grand Prix', 'Q')
session_team.load()

team_pace = session_team.laps.pick_quicklaps().groupby('Team')['LapTime'].mean().sort_values()

team_colors_pace = [fastf1.plotting.get_team_color(team, session=session_team) 
                    for team in team_pace.index]

ax9.barh(range(len(team_pace)), team_pace.dt.total_seconds(),
         color=team_colors_pace, edgecolor='grey')
ax9.set_yticks(range(len(team_pace)))
ax9.set_yticklabels(team_pace.index)
ax9.invert_yaxis()
ax9.set_xlabel('平均单圈时间 (秒)')
ax9.set_title('车队速度排名\n2021西班牙站排位赛', fontsize=10, fontweight='bold')
ax9.grid(True, alpha=0.3, axis='x')

# ============================================================================
# 10. 综合信息面板 (右下)
# ============================================================================
print("10. 创建信息面板...")
ax10 = fig.add_subplot(gs[3, 1:3])
ax10.axis('off')

info_text = f"""
Fast-F1 数据可视化仪表盘
{'='*50}

数据来源:
  • 2021西班牙大奖赛 (排位赛 & 正赛)
  • 2022匈牙利大奖赛 (正赛)
  • 2023阿塞拜疆大奖赛 (正赛)

图表说明:
  1. 速度轨迹对比 - VER vs HAM 最快圈速度对比
  2. 排位赛结果 - 所有车手排位赛时间差
  3. 赛道速度图 - RIC 在赛道上的速度分布
  4. 单圈时间分布 - 前10名车手的单圈时间分布
  5. 车手单圈时间 - Alonso 的单圈时间变化
  6. 轮胎策略 - 所有车手的轮胎使用策略
  7. 车手对比 - HAM/PER/VER/RUS 单圈时间对比
  8. 位置变化 - 比赛中所有车手的位置变化
  9. 车队速度排名 - 各车队平均单圈时间排名

数据加载完成时间: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}
"""

ax10.text(0.1, 0.5, info_text, fontsize=11, family='sans-serif',
          verticalalignment='center', bbox=dict(boxstyle='round', 
          facecolor='wheat', alpha=0.3))

# 设置总标题
fig.suptitle('Fast-F1 综合数据可视化仪表盘', fontsize=16, fontweight='bold', y=0.98)

print("\n所有数据加载完成！正在显示仪表盘...")
plt.show()

