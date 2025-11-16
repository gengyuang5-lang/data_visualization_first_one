"""
检查系统可用的中文字体
"""
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

# 获取所有可用字体
fonts = [f.name for f in fm.fontManager.ttflist]

# 检查常见的中文字体
chinese_fonts = ['SimHei', 'Microsoft YaHei', 'KaiTi', 'FangSong', 
                 'WenQuanYi Micro Hei', 'Arial Unicode MS', 'STHeiti', 
                 'PingFang SC', 'Hiragino Sans GB']

print("Font Check:")
print("="*50)
print(f"\nTotal fonts: {len(fonts)}")

print("\n常见中文字体检查:")
found_fonts = []
for font in chinese_fonts:
    if font in fonts:
        found_fonts.append(font)
        print(f"  [OK] {font} - Available")
    else:
        print(f"  [NO] {font} - Not Available")

if found_fonts:
    print(f"\nRecommended: {found_fonts[0]}")
    print(f"\nSetup:")
    print(f"plt.rcParams['font.sans-serif'] = ['{found_fonts[0]}', 'Arial']")
else:
    print("\nNo Chinese fonts found. Suggestions:")
    print("1. Install Chinese fonts (e.g., Microsoft YaHei)")
    print("2. Or use English labels")

