"""Pure-Python camera-layout and canvas geometry checks for 8B multi-view."""

import json

ROLES = ("left_wrist", "right_wrist", "wrist_unspecified")


def validate_positive_wh(size, label):
    if (
        not isinstance(size, (list, tuple))
        or len(size) != 2
        or any(type(n) is not int or n <= 0 for n in size)
    ):
        raise ValueError(f"{label} must contain two positive integers")
    return size[0], size[1]


def canvas_size(size, short_edge):
    width, height = validate_positive_wh(size, "image size")
    if short_edge:
        scale = short_edge / min(width, height)
        width, height = (max(16, 16 * round(n * scale / 16)) for n in (width, height))
    if width % 16 or height % 16:
        raise ValueError("Wan inputs must be aligned to 16")
    return width, height


def validate_layout(layout, *, canvas_wh=None, latent_patch_wh=None, spatial_stride=32):
    if not isinstance(layout, dict):
        raise ValueError("Expected a camera layout object")
    width, height = validate_positive_wh(layout.get("canvas_wh"), "canvas_wh")
    if canvas_wh is not None and (width, height) != tuple(canvas_wh):
        raise ValueError("Layout canvas_wh differs from the RGB input size")
    if latent_patch_wh is not None:
        expected = (
            (width + spatial_stride - 1) // spatial_stride,
            (height + spatial_stride - 1) // spatial_stride,
        )
        if expected != tuple(latent_patch_wh):
            raise ValueError("RGB canvas/view regions do not bind the actual latent patch grid")
    regions = layout.get("regions")
    if not isinstance(regions, (list, tuple)):
        raise ValueError("Expected a list of camera regions")
    rectangles = {}
    for region in regions:
        if not isinstance(region, dict):
            raise ValueError("Expected a camera region object")
        role = region.get("role")
        if role not in ROLES or role in rectangles:
            raise ValueError("Duplicate or unknown camera identity")
        xywh = region.get("xywh")
        if not isinstance(xywh, (list, tuple)) or len(xywh) != 4 or any(type(n) is not int for n in xywh):
            raise ValueError("xywh must contain four integers")
        x, y, w, h = xywh
        right, bottom = x + w, y + h
        if min(x, y) < 0 or min(w, h) <= 0 or right > width or bottom > height:
            raise ValueError("View content is outside RGB canvas")
        for other_x, other_y, other_right, other_bottom in rectangles.values():
            if x < other_right and other_x < right and y < other_bottom and other_y < bottom:
                raise ValueError("Overlapping camera content regions")
        rectangles[role] = x, y, right, bottom


def layout_sentence(roles):
    roles = tuple(roles)
    if roles == ("left_wrist", "right_wrist"):
        layout = (
            "The main view is above; the robot left-wrist view is below-left "
            "and the robot right-wrist view is below-right."
        )
    elif len(roles) == 1 and roles[0] in ROLES:
        label = {
            "left_wrist": "robot left-wrist",
            "right_wrist": "robot right-wrist",
            "wrist_unspecified": "wrist (robot side unspecified)",
        }[roles[0]]
        layout = f"The main view is above; the {label} view is centered below."
    else:
        raise ValueError("Expected one known/unspecified wrist or a left/right pair")
    return (
        layout + " All views depict the same episode at corresponding frame times. "
        "Scene and object-direction descriptions refer to the main view; "
        "left/right arm and wrist identities refer to the robot, not screen position. "
        "Black borders are layout padding."
    )


def augment_prompt(text, layout):
    if not text.strip() or not layout or not layout["regions"]:
        return text
    roles = [r["role"] for r in sorted(layout["regions"], key=lambda r: r["xywh"][0])]
    prefix = layout_sentence(roles)
    try:
        doc = json.loads(text)
    except json.JSONDecodeError:
        doc = None
    if isinstance(doc, dict) and isinstance(doc.get("scene"), str):
        doc["scene"] = prefix + " " + doc["scene"]
        return json.dumps(doc, sort_keys=True, allow_nan=False, ensure_ascii=False)
    return prefix + "\n\n" + text
