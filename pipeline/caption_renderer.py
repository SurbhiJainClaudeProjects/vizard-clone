import os
from PIL import Image, ImageDraw, ImageFont


def _load_font(font_file: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(font_file, size)
    except (IOError, OSError):
        # Fallback to default font
        return ImageFont.load_default()


def _draw_text_with_stroke(draw, pos, text, font, fill, stroke_width, stroke_color):
    x, y = pos
    if stroke_width > 0:
        for dx in range(-stroke_width, stroke_width + 1):
            for dy in range(-stroke_width, stroke_width + 1):
                if dx != 0 or dy != 0:
                    draw.text((x + dx, y + dy), text, font=font, fill=stroke_color)
    draw.text((x, y), text, font=font, fill=fill)


def _get_text_width(draw, text, font):
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0]


def _get_text_height(draw, text, font):
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[3] - bbox[1]


def _group_words_into_lines(words: list, style: dict, frame_width: int, draw: ImageDraw) -> list:
    """Group words into lines that fit within 80% of frame width."""
    font = _load_font(style["font_file"], style["font_size"])
    max_width = int(frame_width * 0.80)
    max_words_per_line = 7

    lines = []
    current_line = []
    current_width = 0
    space_width = _get_text_width(draw, " ", font)

    for word in words:
        display = word["word"].upper() if style["uppercase"] else word["word"]
        w = _get_text_width(draw, display, font)
        needed = w if not current_line else (current_width + space_width + w)

        if current_line and (needed > max_width or len(current_line) >= max_words_per_line):
            lines.append(current_line)
            current_line = [word]
            current_width = w
        else:
            current_line.append(word)
            current_width = needed

    if current_line:
        lines.append(current_line)

    return lines


def render_captions(clip_words: list, style: dict, frame_width: int, frame_height: int, output_dir: str) -> str:
    """
    Renders per-word caption PNGs and a frames.txt concat file.
    Returns path to frames.txt.
    """
    os.makedirs(output_dir, exist_ok=True)

    font = _load_font(style["font_file"], style["font_size"])
    pad_x, pad_y = style["bg_padding"]
    radius = style["bg_radius"]

    # Use a scratch image to measure text
    scratch = Image.new("RGBA", (1, 1))
    scratch_draw = ImageDraw.Draw(scratch)
    line_height = _get_text_height(scratch_draw, "Ay", font) + 8

    # Group all words into lines
    lines = _group_words_into_lines(clip_words, style, frame_width, scratch_draw)

    # Build a flat list: (word_dict, line_idx, word_idx_in_line)
    word_line_map = []
    for li, line in enumerate(lines):
        for wi, word in enumerate(line):
            word_line_map.append((word, li, wi))

    if not word_line_map:
        return None

    # Lines are shown in groups of 2
    lines_per_group = 2
    num_groups = max(1, (len(lines) + lines_per_group - 1) // lines_per_group)

    # Build per-word frames
    frame_entries = []  # [(png_path, duration)]
    frame_idx = 0

    for group_start in range(0, len(lines), lines_per_group):
        group_lines = lines[group_start:group_start + lines_per_group]
        group_words = []
        for line in group_lines:
            group_words.extend(line)

        if not group_words:
            continue

        group_start_time = group_words[0]["start"]
        group_end_time = group_words[-1]["end"]

        for word_pos, current_word in enumerate(group_words):
            # Duration = from this word's start to next word's start (or group end)
            if word_pos + 1 < len(group_words):
                duration = group_words[word_pos + 1]["start"] - current_word["start"]
            else:
                duration = group_end_time - current_word["start"]

            duration = max(duration, 0.05)  # Minimum 50ms

            # Render this frame
            img = Image.new("RGBA", (frame_width, frame_height), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)

            # Calculate total height of group
            total_height = len(group_lines) * line_height
            # Position: bottom 25% of frame
            base_y = frame_height - int(frame_height * 0.20) - total_height

            # Track word position across lines to know which is current
            flat_word_idx = 0
            for li, line in enumerate(group_lines):
                line_y = base_y + li * line_height

                # Measure full line width for centering
                line_text = (" ".join(
                    (w["word"].upper() if style["uppercase"] else w["word"])
                    for w in line
                ))
                line_width = _get_text_width(draw, line_text, font)
                line_x = (frame_width - line_width) // 2

                # Draw background box for this line
                bg_color = style["bg_color"]
                if bg_color[3] > 0:
                    box = [
                        line_x - pad_x,
                        line_y - pad_y,
                        line_x + line_width + pad_x,
                        line_y + line_height + pad_y,
                    ]
                    if radius > 0:
                        draw.rounded_rectangle(box, radius=radius, fill=bg_color)
                    else:
                        draw.rectangle(box, fill=bg_color)

                # Draw each word in the line
                cursor_x = line_x
                for wi, word in enumerate(line):
                    display = word["word"].upper() if style["uppercase"] else word["word"]
                    space = "" if wi == 0 else " "
                    if wi > 0:
                        cursor_x += _get_text_width(draw, " ", font)

                    if flat_word_idx < word_pos:
                        color = style["dim_color"]
                    elif flat_word_idx == word_pos:
                        color = style["highlight_color"]
                    else:
                        color = style["text_color"]

                    _draw_text_with_stroke(
                        draw, (cursor_x, line_y), display, font,
                        fill=color,
                        stroke_width=style["stroke_width"],
                        stroke_color=style["stroke_color"],
                    )
                    cursor_x += _get_text_width(draw, display, font)
                    flat_word_idx += 1

            png_path = os.path.join(output_dir, f"frame_{frame_idx:05d}.png")
            img.save(png_path, "PNG")
            frame_entries.append((png_path, duration))
            frame_idx += 1

    # Write frames.txt for FFmpeg concat demuxer
    frames_txt = os.path.join(output_dir, "frames.txt")
    with open(frames_txt, "w") as f:
        for png_path, duration in frame_entries:
            # Use forward slashes for cross-platform FFmpeg compat
            safe_path = png_path.replace("\\", "/")
            f.write(f"file '{safe_path}'\n")
            f.write(f"duration {duration:.4f}\n")
        # Repeat last frame to avoid FFmpeg truncation
        if frame_entries:
            safe_path = frame_entries[-1][0].replace("\\", "/")
            f.write(f"file '{safe_path}'\n")

    return frames_txt
