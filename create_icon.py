"""生成 LeakShield 图标 - 盾牌样式"""

from PIL import Image, ImageDraw, ImageFont
import math


def create_icon():
    """创建一个传统的盾牌图标"""
    size = 256
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    center_x, center_y = size // 2, size // 2

    # 盾牌参数
    shield_width = 90
    shield_height = 110
    top_y = center_y - shield_height // 2
    bottom_y = center_y + shield_height // 2

    # 绘制盾牌轮廓点
    points = [
        (center_x - shield_width, top_y + 30),  # 左上
        (center_x - shield_width + 10, top_y),    # 左上角
        (center_x + shield_width - 10, top_y),    # 右上角
        (center_x + shield_width, top_y + 30),    # 右上
        (center_x + shield_width, center_y),       # 右中
        (center_x + shield_width // 2, bottom_y), # 右下
        (center_x, bottom_y + 20),                # 底部尖
        (center_x - shield_width // 2, bottom_y), # 左下
        (center_x - shield_width, center_y),       # 左中
    ]

    # 绘制盾牌阴影
    shadow_points = [(x + 3, y + 3) for x, y in points]
    draw.polygon(shadow_points, fill=(0, 0, 0, 50))

    # 绘制盾牌主体 - 渐变效果
    for i in range(3):
        offset = i * 2
        color = (0, 180 + i * 20, 230 + i * 10, 200 - i * 30)
        scaled_points = [
            (center_x + (x - center_x) * (1 - i * 0.02),
             center_y + (y - center_y) * (1 - i * 0.02))
            for x, y in points
        ]
        draw.polygon(scaled_points, fill=color)

    # 绘制盾牌边框
    draw.polygon(points, outline=(0, 240, 255, 255), width=4)

    # 绘制内部装饰线
    inner_points = [
        (center_x - shield_width + 15, top_y + 40),
        (center_x - shield_width + 25, top_y + 15),
        (center_x + shield_width - 25, top_y + 15),
        (center_x + shield_width - 15, top_y + 40),
    ]
    draw.line(inner_points, fill=(255, 255, 255, 100), width=2)

    # 绘制中心 "LS" 字母
    try:
        font = ImageFont.truetype("arial.ttf", 52)
    except:
        font = ImageFont.load_default()

    text = "LS"
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    text_x = center_x - text_width // 2
    text_y = center_y - text_height // 2 - 5

    # 绘制文字阴影
    draw.text((text_x + 2, text_y + 2), text, fill=(0, 100, 150, 150), font=font)
    # 绘制文字
    draw.text((text_x, text_y), text, fill=(255, 255, 255, 255), font=font)

    # 保存为 ICO 文件
    icon_path = "icon.ico"
    sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    images = []
    for s in sizes:
        resized = img.resize(s, Image.Resampling.LANCZOS)
        images.append(resized)

    images[0].save(
        icon_path,
        format='ICO',
        sizes=[(s[0], s[1]) for s in sizes],
        append_images=images[1:]
    )

    print(f"图标已生成: {icon_path}")

    # 保存 PNG 预览
    img.save("icon_preview.png")
    print(f"预览图已生成: icon_preview.png")

    return icon_path


if __name__ == "__main__":
    create_icon()
