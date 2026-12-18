from PIL import Image, ImageDraw


def toolbar_icon(name, size, color):
    scale = 4
    units = 24
    canvas = Image.new("RGBA", (units * scale, units * scale))
    path = ImageDraw.Draw(canvas)
    line_width = round(1.65 * scale)

    def box(points):
        return tuple(round(v * scale) for v in points)

    def line(points, fill=color):
        path.line([box(p) for p in points], fill=fill, width=line_width, joint="curve")

    def ellipse(bounds, outline=color, fill=None):
        path.ellipse(box(bounds), outline=outline, fill=fill, width=line_width)

    def rect(bounds, outline=color, fill=None):
        path.rectangle(box(bounds), outline=outline, fill=fill, width=line_width)

    if name == "search":
        ellipse((3.5, 3.5, 15.5, 15.5))
        line(((14.5, 14.5), (20, 20)))
    elif name == "moon":
        path.ellipse(box((3.5, 3.5, 20.5, 20.5)), fill=color)
        path.ellipse(box((10.5, 0.8, 22.5, 14.5)), fill=(0, 0, 0, 0))
    elif name == "sun":
        ellipse((7.5, 7.5, 16.5, 16.5))
        for points in (((12, 2), (12, 5)), ((12, 19), (12, 22)), ((2, 12), (5, 12)),
                       ((19, 12), (22, 12)), ((4.7, 4.7), (6.8, 6.8)), ((17.2, 17.2), (19.3, 19.3)),
                       ((4.7, 19.3), (6.8, 17.2)), ((17.2, 6.8), (19.3, 4.7))):
            line(points)
    elif name == "minimize":
        line(((5, 12), (19, 12)))
    elif name == "maximize":
        rect((5, 5, 19, 19))
    elif name == "restore":
        line(((8, 4), (20, 4), (20, 16)))
        rect((4, 8, 16, 20))
    elif name == "close":
        line(((6, 6), (18, 18)))
        line(((18, 6), (6, 18)))
    elif name == "resize":
        for offset in (0, 5, 10):
            line(((4 + offset, 20), (20, 4 + offset)))
    elif name == "more":
        for x in (5, 12, 19):
            path.ellipse(box((x - 1.5, 10.5, x + 1.5, 13.5)), fill=color)
    elif name == "add":
        line(((5, 12), (19, 12)))
        line(((12, 5), (12, 19)))
    else:
        raise ValueError(name)
    return canvas.resize((size, size), Image.Resampling.LANCZOS)


SIGNATURE = "BY XYTSOURCE"
