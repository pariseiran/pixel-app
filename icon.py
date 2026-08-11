from qfluentwidgets import FluentIcon

icons = sorted(
    [name for name in dir(FluentIcon) if name.isupper()]
)

print(f"Total Icons: {len(icons)}\n")

for icon in icons:
    print(icon)