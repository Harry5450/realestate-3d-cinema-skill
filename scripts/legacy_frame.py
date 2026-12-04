from overlay_utils import draw_rounded_rect, clamp


def draw_end_card(draw, in_w, in_h, end_fade, scale, title, prop, summary_lines, args, f_end_title, f_end_body, f_title):
    if end_fade > 0.02:
        draw.rectangle([0, 0, in_w, in_h], fill=(10, 15, 28, int(205 * end_fade)))
        cx_mid = in_w * 0.5
        y_cur = int(in_h * 0.18)

        tb_et = draw.textbbox((0, 0), title, font=f_end_title)
        draw.text((cx_mid - (tb_et[2] - tb_et[0]) * 0.5, y_cur), title, font=f_end_title, fill=(255, 255, 255, int(255 * end_fade)))
        y_cur += int(58 * scale)

        addr_line = prop.get("input_address") or prop.get("matched_address") or ""
        tb_ad = draw.textbbox((0, 0), addr_line, font=f_end_body)
        draw.text((cx_mid - (tb_ad[2] - tb_ad[0]) * 0.5, y_cur), addr_line, font=f_end_body, fill=(253, 224, 71, int(250 * end_fade)))
        y_cur += int(48 * scale)

        for line in summary_lines:
            tb_l = draw.textbbox((0, 0), line, font=f_end_body)
            draw.text((cx_mid - (tb_l[2] - tb_l[0]) * 0.5, y_cur), line, font=f_end_body, fill=(226, 232, 240, int(245 * end_fade)))
            y_cur += int(38 * scale)

        if args.agent_info:
            y_cur += int(24 * scale)
            tb_ag = draw.textbbox((0, 0), args.agent_info, font=f_title)
            ag_w = (tb_ag[2] - tb_ag[0]) + int(44 * scale)
            ag_h = (tb_ag[3] - tb_ag[1]) + int(22 * scale)
            draw_rounded_rect(
                draw, [cx_mid - ag_w * 0.5, y_cur, cx_mid + ag_w * 0.5, y_cur + ag_h],
                radius=int(12 * scale),
                fill=(22, 101, 52, int(240 * end_fade)),
                outline=(134, 239, 172, int(230 * end_fade)), width=2,
            )
            draw.text((cx_mid - (tb_ag[2] - tb_ag[0]) * 0.5, y_cur + int(9 * scale)), args.agent_info, font=f_title, fill=(255, 255, 255, int(255 * end_fade)))



def draw_header(draw, title, subtitle, scale, f_title, f_sub, t_sec, hud_alpha, alt_m, in_w):
    # 3. Top-Left Title & Altitude HUD
    top_a = clamp(t_sec / 0.8, 0.0, 1.0) * hud_alpha
    if top_a > 0.02:
        tb1 = draw.textbbox((0, 0), title, font=f_title)
        tb2 = draw.textbbox((0, 0), subtitle, font=f_sub)
        card_w = max(tb1[2] - tb1[0], tb2[2] - tb2[0]) + int(42 * scale)
        card_h = (tb1[3] - tb1[1]) + (tb2[3] - tb2[1]) + int(30 * scale)
        mx, my = int(24 * scale), int(22 * scale)
        draw_rounded_rect(
            draw, [mx, my, mx + card_w, my + card_h], radius=int(12 * scale),
            fill=(15, 23, 42, int(205 * top_a)),
            outline=(255, 255, 255, int(110 * top_a)), width=1,
        )
        # Gold vertical accent bar
        draw_rounded_rect(
            draw, [mx + int(8 * scale), my + int(10 * scale), mx + int(14 * scale), my + card_h - int(10 * scale)],
            radius=3, fill=(250, 204, 21, int(245 * top_a)),
        )
        draw.text((mx + int(24 * scale), my + int(8 * scale)), title, font=f_title, fill=(255, 255, 255, int(255 * top_a)))
        draw.text((mx + int(24 * scale), my + int(42 * scale)), subtitle, font=f_sub, fill=(203, 213, 225, int(240 * top_a)))

        # Top-right subtle altitude indicator
        alt_txt = f"空拍高度 {int(round(alt_m))}m"
        tba = draw.textbbox((0, 0), alt_txt, font=f_sub)
        aw = (tba[2] - tba[0]) + int(24 * scale)
        ah = (tba[3] - tba[1]) + int(14 * scale)
        ax0 = in_w - aw - int(24 * scale)
        draw_rounded_rect(
            draw, [ax0, my, ax0 + aw, my + ah], radius=int(9 * scale),
            fill=(15, 23, 42, int(180 * top_a)),
        )
        draw.text((ax0 + int(12 * scale), my + int(5 * scale)), alt_txt, font=f_sub, fill=(226, 232, 240, int(235 * top_a)))
