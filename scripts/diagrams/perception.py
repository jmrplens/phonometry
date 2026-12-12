#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Diagrams of the perception guides: hearing, speech and psychoacoustics.

One subject: the listener. The hearing diagrams draw the threshold, its
shift with age and noise, and the exposure that causes the shift; the speech
diagrams draw the intelligibility chains; the psychoacoustics diagrams draw
the sensations that a level alone does not carry, from loudness to tonality
and annoyance.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .canvas import SVG, Theme

# ---------------------------------------------------------------------------
# d3 - Operator / bystander microphone positions (ECMA-74, clause 8.6)
# ---------------------------------------------------------------------------


def _d_emission_positions(s: SVG, th: Theme) -> None:
    gy = 470.0
    s.ground(gy, 40, 860)

    # --- Left: seated operator at table-top equipment (side view) ---------
    s.text(240, 72, "Operator, seated (P2)", 21, th.fg, bold=True)
    tx = 80.0
    table_y = gy - 150.0
    s.line(tx + 18, gy, tx + 18, table_y, th.fg, 3)
    s.line(tx + 232, gy, tx + 232, table_y, th.fg, 3)
    s.line(tx, table_y, tx + 250, table_y, th.fg, 4)
    s.rect(tx + 16, table_y - 76, 118, 76, th.panel, th.primary, rx=8, sw=2)
    s.text(tx + 75, table_y - 32, "EUT", 19, th.primary, bold=True)
    eut_front = tx + 134.0

    # microphone: capsule tip at 1.20 m, 0.25 m from the EUT front face
    mx = eut_front + 76.0
    cap = gy - 268.0
    s.mic(mx, cap, table_y, 1.1)
    s.line(mx - 18, table_y, mx + 18, table_y, th.fg, 2.2)
    s.dim(eut_front, table_y - 76, mx, cap, "0.25 m", offset=-36, size=17)
    s.dim(mx + 210, gy, mx + 210, cap, "1.20 m", offset=0, size=17, label_side="right")
    s.line(mx + 10, cap, mx + 210, cap, th.muted, 0.9, dash="3,3")  # witness to capsule

    # seated operator on a chair, clear of both dimensions
    px = mx + 120.0
    seat_y = gy - 115.0
    s.line(px - 28, seat_y, px + 32, seat_y, th.muted, 3)
    s.line(px - 24, seat_y, px - 24, gy, th.muted, 2.6)
    s.line(px + 28, seat_y, px + 28, gy, th.muted, 2.6)
    s.line(px + 32, seat_y, px + 32, seat_y - 86, th.muted, 2.6)
    s.circle(px, gy - 240, 15, th.muted)
    s.line(px, gy - 225, px + 6, seat_y, th.muted, 3.4)
    s.line(px + 6, seat_y, px - 34, seat_y - 2, th.muted, 2.8)
    s.line(px - 34, seat_y - 2, px - 34, gy, th.muted, 2.8)
    s.line(px - 1, gy - 205, px - 38, gy - 178, th.muted, 2.6)

    # --- Right: bystander positions (top view), equal face distances ------
    cx, cyv = 700.0, 270.0
    s.text(cx, 72, "Bystanders, top view", 21, th.fg, bold=True)
    s.text(cx, 100, "height 1.50 m", 17, th.muted)
    s.rect(cx - 52, cyv - 40, 104, 80, th.panel, th.primary, rx=8, sw=2)
    s.text(cx, cyv + 8, "EUT", 19, th.primary, bold=True)
    g = 92.0  # face-to-microphone distance, equal on all four sides
    for pxx, pyy in [
        (cx, cyv - 40 - g),
        (cx, cyv + 40 + g),
        (cx - 52 - g, cyv),
        (cx + 52 + g, cyv),
    ]:
        s.circle(pxx, pyy, 8, th.secondary)
        s.circle(pxx, pyy, 2.8, th.bg)
    s.dim(cx + 52, cyv - 20, cx + 52 + g, cyv, "1.00 m", offset=-44, size=17)


# ---------------------------------------------------------------------------
# d7 - STI measurement chain (IEC 60268-16)
# ---------------------------------------------------------------------------


def _d_sti_chain(s: SVG, th: Theme) -> None:
    stages = [
        ("Source", "STIPA signal", th.fg),
        ("Room", "reverberation + noise", th.secondary),
        ("Microphone", "", th.primary),
        ("Analysis", "MTF → TI → STI", th.accent),
    ]
    bw, bh, gap = 192.0, 96.0, 20.0
    total = len(stages) * bw + (len(stages) - 1) * gap
    x = (900 - total) / 2
    y = 150.0
    for i, (title, sub, color) in enumerate(stages):
        s.rect(x, y, bw, bh, th.panel, color, rx=12, sw=2)
        if sub:
            s.text(x + bw / 2, y + 42, title, 19, th.fg, bold=True)
            if "→" in sub:
                s.text(x + bw / 2, y + 70, sub, 15, color, mono=True)
            else:
                s.text(x + bw / 2, y + 70, sub, 15, color)
        else:
            s.text(x + bw / 2, y + bh / 2 + 7, title, 19, th.fg, bold=True)
        if i == 1:  # the room degrades the modulation transfer function
            cx = x + bw / 2
            s.line(cx, y + bh, cx, y + bh + 18, th.muted, 1.2, dash="3,3")
            s.text(cx, y + bh + 40, "$m(F)$ drops", 15, th.muted)
        if i < len(stages) - 1:
            s.arrow(x + bw + 1, y + bh / 2, x + bw + gap - 2, y + bh / 2, th.fg, 2)
        x += bw + gap


def _d_speech_intelligibility(s: SVG, th: Theme) -> None:
    """SII computation flow (ANSI S3.5-1997, one-third-octave method)."""
    # --- Top: three equivalent-spectrum-level inputs (per 1/3-octave band) ---
    inputs = [
        (150.0, "Speech  $E′_i$", th.primary),
        (450.0, "Noise  $N′_i$", th.secondary),
        (750.0, "Threshold  $T′_i$", th.accent),
    ]
    iw, ih, iy = 220.0, 66.0, 40.0
    for cx, label, col in inputs:
        s.rect(cx - iw / 2, iy, iw, ih, th.panel, col, rx=10, sw=2)
        s.text(cx, iy + 28, label, 18, th.fg, "middle", bold=True)
        s.text(cx, iy + 51, "spectrum level (dB)", 14, th.muted, "middle")
        s.arrow(cx, iy + ih, cx, 150, th.fg, 1.8)

    # --- Vertical processing chain (ANSI S3.5-1997 clause 5) ---
    cx, bw, bh = 450.0, 470.0, 70.0
    x0 = cx - bw / 2
    chain = [
        (150.0, "Self-masking + spread of masking", "$Z_i$   (clause 5.4)"),
        (264.0, "Equivalent disturbance $D_i$", "max(masking, internal noise) (5.6)"),
        (
            378.0,
            "Band audibility $A_i = (E′_i − D_i + 15)/30$",
            "clipped to [0, 1]   (clause 5.8)",
        ),
    ]
    for by, l1, l2 in chain:
        s.rect(x0, by, bw, bh, th.panel, th.fg, rx=12, sw=2)
        s.text(cx, by + 30, l1, 17, th.fg, "middle", bold=True)
        s.text(cx, by + 54, l2, 15, th.muted, "middle")
    s.arrow(cx, 220, cx, 264, th.fg, 2.0)
    s.arrow(cx, 334, cx, 378, th.fg, 2.0)

    # --- Band-importance weighting and the final index ---
    s.arrow(cx, 448, cx, 486, th.fg, 2.0)
    s.rect(x0, 486, bw, 74, "none", th.primary, rx=12, sw=2.4)
    s.text(cx, 516, "$SII = Σ I_i A_i$", 22, th.fg, "middle", bold=True)
    s.text(
        cx,
        542,
        "band importance $I_i$ (Table 3)  ·  index in [0, 1]  (clause 6)",
        14,
        th.primary,
        "middle",
    )


def _d_hearing_threshold(s: SVG, th: Theme) -> None:
    """Hearing-threshold model: ISO 7029 age distribution + ISO 389-7 zero."""
    cx = 450.0
    # --- Inputs --------------------------------------------------------------
    iw, ih = 540.0, 62.0
    s.rect(cx - iw / 2, 56, iw, ih, th.panel, th.fg, rx=10, sw=2)
    s.text(
        cx,
        84,
        "Age $Y$,  sex,  population fractile $Q$",
        17,
        th.fg,
        "middle",
        bold=True,
    )
    s.text(cx, 106, "audiometric frequencies 125 Hz – 8000 Hz", 13, th.muted, "middle")
    s.arrow(cx, 118, cx, 152, th.fg, 1.8)

    bw, bh = 620.0, 60.0
    x0 = cx - bw / 2

    def _step(y: float, l1: str, l2: str, color: str) -> None:
        s.rect(x0, y, bw, bh, th.panel, color, rx=10, sw=2)
        s.text(cx, y + 26, l1, 15, th.fg, "middle", bold=True)
        s.text(cx, y + 47, l2, 12, th.muted, "middle")

    # --- ISO 7029 chain ------------------------------------------------------
    # ISO 7029:2017 prints the md of ΔH_md,Y and the u and l of s_u and s_l
    # upright (4.2 and 4.3, Formulae (1) to (3)), and the fractile Q of
    # ΔH_Q italic: it is the population fraction the input names.
    _step(
        152,
        "Median deviation from age 18   (ISO 7029, 4.2)",
        "$ΔH_{md} = a·(Y − 18)^b$   (Table 1, by sex)",
        th.primary,
    )
    _step(
        244,
        "Spread $s_u$ / $s_l$   (ISO 7029, 4.3)",
        "degree-5 polynomials in $(Y − 18)$   (Tables 2–5)",
        th.fg,
    )
    _step(
        336,
        "Fractile threshold   (ISO 7029, 4.4)",
        "$ΔH_Q = ΔH_{md} + z(Q)·s$   ($s_u$ if $Q ≥ 0.5$, else $s_l$)",
        th.fg,
    )
    s.arrow(cx, 212, cx, 244, th.fg, 1.8)
    s.arrow(cx, 304, cx, 336, th.fg, 1.8)
    s.arrow(cx, 396, cx, 430, th.fg, 1.8)

    # --- Output + ISO 389-7 reference ---------------------------------------
    s.rect(x0, 430, bw, 58, "none", th.primary, rx=10, sw=2.4)
    s.text(
        cx,
        456,
        "Expected hearing threshold level (dB HL)",
        16,
        th.fg,
        "middle",
        bold=True,
    )
    s.text(cx, 476, "referenced to the audiometric zero", 12, th.primary, "middle")
    s.rect(x0, 506, bw, 52, th.panel, th.secondary, rx=10, sw=2)
    s.text(
        cx,
        530,
        "Audiometric zero = ISO 389-7 reference threshold",
        15,
        th.fg,
        "middle",
        bold=True,
    )
    s.text(
        cx,
        549,
        "free-field / diffuse-field (Table 1): the dB HL / dB SPL zero",
        12,
        th.muted,
        "middle",
    )


def _d_nihl(s: SVG, th: Theme) -> None:
    """Noise-induced hearing loss (ISO 1999:2013): NIPTS and HTLAN.

    Two converging lanes (the age component H (HTLA, database A = ISO 7029)
    and the noise component N (NIPTS, Formulae 2-7)) combine into the hearing
    threshold associated with age and noise (HTLAN, Formula 1).
    """
    cx = 450.0
    lxc, rxc = 232.0, 668.0
    bw, bh = 372.0, 62.0

    def _step(cxx: float, y: float, l1: str, l2: str, color: str) -> None:
        s.rect(cxx - bw / 2, y, bw, bh, th.panel, color, rx=10, sw=2)
        s.text(cxx, y + 27, l1, 15, th.fg, "middle", bold=True)
        if l2:
            s.text(cxx, y + 48, l2, 11, th.muted, "middle")

    # --- Inputs -------------------------------------------------------------
    # ISO 1999:2013 prints the whole EX,8h subscript of L_EX,8h upright
    # (6.3.2.2, PDF page 15, folio 7).
    _step(lxc, 56, "Age $Y$,  sex,  fractile $Q$", "database A = ISO 7029", th.fg)
    _step(
        rxc, 56, "Exposure $L_{EX,8h}$,  $t$ years", "normalized to 8 h / 5 days", th.fg
    )

    # --- Left lane: age component H (HTLA) ----------------------------------
    s.arrow(lxc, 118, lxc, 150, th.fg, 1.8)
    _step(lxc, 150, "Age threshold  $H$  (HTLA)", "ISO 7029 fractile, dB", th.primary)

    # --- Right lane: noise component N (NIPTS) ------------------------------
    s.arrow(rxc, 118, rxc, 150, th.fg, 1.8)
    _step(
        rxc,
        150,
        "Median NIPTS  $N_{50}$  (6.3.1)",
        "$N_{50} = [u + v·log_{10}(t/t_0)]·(L − L_0)^2$",
        th.secondary,
    )
    s.arrow(rxc, 212, rxc, 244, th.fg, 1.8)
    # ISO 1999:2013, 6.3.2.2 (PDF page 15, folio 7), prints the fractile
    # arms d_u and d_l with an upright u and l.
    _step(
        rxc,
        244,
        "Fractile NIPTS  $N$  (6.3.2)",
        "$N = N_{50} + z·d$   ($d_u$ if $z ≥ 0$, else $d_l$)",
        th.fg,
    )

    # --- Converge into HTLAN ------------------------------------------------
    box_y = 372.0
    s.arrow(lxc, 212, cx - 118.0, box_y, th.fg, 1.8)
    s.arrow(rxc, 306, cx + 118.0, box_y, th.fg, 1.8)
    s.rect(cx - bw / 2, box_y, bw, 66, "none", th.primary, rx=10, sw=2.4)
    s.text(
        cx,
        box_y + 29,
        "HTLAN   $H′ = H + N − H·N / 120$",
        17,
        th.fg,
        "middle",
        bold=True,
    )
    s.text(
        cx,
        box_y + 51,
        "threshold from age and noise  (Formula 1, 6.1)",
        11,
        th.muted,
        "middle",
    )


def _d_zwicker(s: SVG, th: Theme) -> None:
    """ISO 532-1 Zwicker loudness: from band levels to N (sone) and LN (phon)."""
    cx = 450.0
    # 760 px on "Corrección de igual sonoridad y bandas críticas inferiores
    # (Cláusula 5.4, Tabla A.3)", 700 px against the 624 of its English twin.
    bw, bh = 760.0, 58.0
    x0 = cx - bw / 2

    s.rect(x0, 46, bw, bh, th.panel, th.fg, rx=10, sw=2)
    s.text(
        cx,
        70,
        "28 one-third-octave band levels, 25 Hz to 12.5 kHz",
        15,
        th.fg,
        "middle",
        bold=True,
    )
    s.text(
        cx,
        90,
        "from a spectrum, or from a calibrated signal via the Annex A filterbank",
        11,
        th.muted,
        "middle",
    )
    s.arrow(cx, 104, cx, 132, th.fg, 1.8)

    def _step(y: float, l1: str, l2: str, color: str) -> None:
        s.rect(x0, y, bw, bh, th.panel, color, rx=10, sw=2)
        size = s.fit_size([l1], (15, 14), bw - 28, bold=True)
        s.text(cx, y + 25, l1, size, th.fg, "middle", bold=True)
        s.text(cx, y + 45, l2, 11, th.muted, "middle")

    _step(
        132,
        "Equal-loudness correction and lower critical bands  (Clause 5.4, Table A.3)",
        "the 11 lowest bands grouped into 3 critical bands, 25-250 Hz",
        th.primary,
    )
    # ISO 532-1:2017, A.2, prints the a_0 of Table A.4 with its digit, and
    # ΔL_DF and L_TQ of Tables A.5 and A.6 with an upright DF and TQ.
    _step(
        218,
        "Core loudness of the 20 critical bands  (Tables A.4-A.7)",
        "$a_0$ transmission (A.4), diffuse-field $ΔL_{DF}$ (A.5), "
        "threshold in quiet $L_{TQ}$ (A.6)",
        th.fg,
    )
    _step(
        304,
        "Specific loudness  $N′(z)$  over 0.1-Bark steps to 24 Bark",
        "upper masking slopes added band to band (Table A.9)",
        th.secondary,
    )
    for y0, y1 in ((190, 218), (276, 304)):
        s.arrow(cx, y0, cx, y1, th.fg, 1.8)
    s.arrow(cx, 362, cx, 392, th.fg, 1.8)

    s.rect(x0, 392, bw, 60, "none", th.primary, rx=10, sw=2.4)
    s.text(
        cx,
        417,
        "Total loudness  $N = ∫ N′(z) dz$  [sone]",
        15,
        th.fg,
        "middle",
        bold=True,
    )
    s.text(
        cx,
        438,
        "loudness level  $L_N = 40 + 10·log_2 N$  [phon]",
        12,
        th.muted,
        "middle",
        upright=("L_N",),
    )


def _d_loudness_capture(s: SVG, th: Theme) -> None:
    """Where the microphone goes for an ISO 532-1 loudness measurement.

    Definition 3.19 fixes the measurement point (the centre of the absent
    listener's head, which is what makes the calculated loudness diotic) and
    clause 4 makes the field type part of the result: NF for free field,
    ND for diffuse. Annex D adds the head-and-torso route and its
    equalization decision. The geometry drawn is the ECMA-74 / ISO 11201
    bystander position, 1.00 m from the reference box at 1.50 m height,
    since ISO 532-1 itself prescribes no distance.
    """
    # --- Panel A: free field ------------------------------------------------
    # ISO 532-1:2017 prints N_F and N_D (3.19 Note 1) and the N_L and N_R of
    # the two ears (Annex D) with an upright F, D, L and R.
    ax0, pw = 26.0, 418.0
    s.rect(ax0, 48, pw, 330, th.panel, th.muted, rx=12, sw=1.6)
    s.text(ax0 + pw / 2, 76, "A: Free field  ($N_F$)", 17, th.fg, bold=True)
    s.text(ax0 + pw / 2, 98, "hemi-anechoic room, one frontal source", 13, th.muted)

    gy = 336.0
    for k in range(11):
        wx = ax0 + 20 + k * 36
        s.path(
            f"M {wx} 110 L {wx + 30} 110 L {wx + 15} 134 Z",
            fill=th.panel,
            stroke=th.muted,
            sw=1.2,
        )
    s.ground(gy, ax0 + 16, ax0 + pw - 16)

    # Equipment under test inside its reference box.
    s.rect(ax0 + 40, gy - 70, 78, 70, th.panel, th.primary, rx=6, sw=2)
    s.text(ax0 + 79, gy - 30, "EUT", 16, th.primary, bold=True)
    s.rect(ax0 + 32, gy - 80, 94, 80, "none", th.muted, rx=4, sw=1.4, dash="5,4")
    # Sized to end short of the incidence arrow and inside the panel, which
    # the Spanish crossed at 12 px.
    box_name = "reference box"
    s.text(
        ax0 + 83, gy - 92, box_name, s.fit_size([box_name], [12, 11, 10], 150), th.muted
    )

    # Microphone at the point the listener's head would occupy.
    mx = ax0 + 236.0
    cap = gy - 165.0
    s.circle(mx, cap + 6, 30, "none", th.secondary, 1.4)
    s.mic(mx, cap, gy, 1.0)
    s.text(mx + 44, cap - 26, "listener absent:", 12, th.secondary, "start")
    s.text(mx + 44, cap - 8, "the result is diotic", 12, th.secondary, "start")
    s.arrow(ax0 + 132, gy - 56, mx - 30, cap + 26, th.primary, 1.8)
    s.text(ax0 + 36, gy - 118, "frontal incidence, 0°", 12, th.primary, "start")

    s.dim(ax0 + 126, gy - 80, mx, cap, "1.00 m", offset=64, size=15)
    # Far enough in from the panel's edge for its label, which ran into it.
    s.dim(mx + 110, gy, mx + 110, cap, "1.50 m", offset=0, size=15, label_side="right")
    s.line(mx + 6, cap, mx + 110, cap, th.muted, 0.9, dash="3,3")
    s.text(ax0 + pw / 2, 366, 'field="free"  →  quote $N$ as $N_F$', 14, th.primary)

    # --- Panel B: diffuse field --------------------------------------------
    bx0 = 456.0
    s.rect(bx0, 48, pw, 330, th.panel, th.muted, rx=12, sw=1.6)
    s.text(bx0 + pw / 2, 76, "B: Diffuse field  ($N_D$)", 17, th.fg, bold=True)
    s.text(bx0 + pw / 2, 98, "reverberant or in-situ room", 13, th.muted)

    rx0, ry0, rw, rh = bx0 + 26, 118.0, pw - 52, 196.0
    s.rect(rx0, ry0, rw, rh, "none", th.fg, rx=4, sw=2.4)
    s.rect(bx0 + 60, ry0 + rh - 58, 70, 58, th.panel, th.primary, rx=6, sw=2)
    s.text(bx0 + 95, ry0 + rh - 22, "EUT", 15, th.primary, bold=True)
    mxb = bx0 + 268.0
    capb = ry0 + rh - 132.0
    s.mic(mxb, capb, ry0 + rh, 1.0)
    src = (bx0 + 130.0, ry0 + rh - 36.0)
    for tx, ty in (
        (rx0 + 40, ry0 + 4),
        (rx0 + rw - 4, ry0 + 56),
        (rx0 + 120, ry0 + 4),
        (rx0 + rw - 4, ry0 + 128),
    ):
        s.line(src[0], src[1], tx, ty, th.accent, 1.2)
        s.line(tx, ty, mxb - 8, capb + 16, th.accent, 1.2)
    s.arrow(src[0], src[1], mxb - 14, capb + 30, th.secondary, 1.6)
    s.text(
        bx0 + pw / 2,
        ry0 + rh + 26,
        "direct sound plus the reflected field, from every direction",
        12,
        th.muted,
    )
    s.text(
        bx0 + pw / 2,
        366,
        'field="diffuse"  →  quote $N$ as $N_D$',
        14,
        th.primary,
    )

    # --- Panel C: head-and-torso simulator (Annex D) ------------------------
    s.rect(26, 396, 848, 228, th.panel, th.muted, rx=12, sw=1.6)
    s.text(
        60, 424, "C: Head-and-torso simulator (Annex D)", 17, th.fg, "start", bold=True
    )

    hx, hy = 130.0, 486.0
    s.path(
        f"M {hx - 44} {hy + 62} L {hx - 30} {hy + 14} "
        f"L {hx + 30} {hy + 14} L {hx + 44} {hy + 62} Z",
        fill=th.panel,
        stroke=th.fg,
        sw=2,
    )
    s.circle(hx, hy - 16, 30, th.panel, th.fg, 2)
    s.ellipse(hx - 30, hy - 12, 6, 11, th.bg, th.secondary, 1.8)
    s.ellipse(hx + 30, hy - 12, 6, 11, th.bg, th.secondary, 1.8)
    s.text(hx - 52, hy - 30, "L", 14, th.secondary, "end", bold=True)
    s.text(hx + 52, hy - 30, "R", 14, th.secondary, "start", bold=True)
    s.text(hx, hy + 82, "at the listening position", 12, th.muted)

    s.arrow(hx + 50, hy - 4, 240, hy - 4, th.fg, 1.8)
    s.rect(240, hy - 44, 250, 80, th.bg, th.primary, rx=8, sw=2)
    s.text(365, hy - 18, "Equalization matched", 13, th.fg, bold=True)
    s.text(365, hy + 2, "to the room:", 13, th.fg)
    s.text(365, hy + 24, "free-field / diffuse-field / ID", 12, th.primary, mono=True)
    # The channel boxes 160 px wide, which leaves the result room to sit
    # clear of the arrows and inside the panel: the Spanish of its second
    # line ran into both.
    for k, ear in enumerate(("left channel", "right channel")):
        by = hy - 44 + k * 44
        s.rect(552, by, 160, 36, th.bg, th.secondary, rx=8, sw=1.8)
        s.text(632, by + 24, ear, 13, th.fg)
        s.arrow(494, hy - 4, 548, by + 18, th.fg, 1.6)
        s.arrow(716, by + 18, 758, hy - 4, th.fg, 1.6)
    s.text(812, hy - 10, "$N_L$, $N_R$", 15, th.fg, bold=True)
    s.text(812, hy + 12, "both reported", 12, th.muted)

    s.text(
        450,
        588,
        "free-field equalization only for one frontal source "
        "beyond 1.5 m; diffuse-field in reflective rooms; ID in vehicles",
        12,
        th.muted,
    )
    s.text(
        450,
        610,
        "each channel is analysed separately: report $N_L$ and $N_R$, "
        "and quote the maximum or the mean as the single value",
        12,
        th.muted,
    )


def _d_mg_capture_routes(s: SVG, th: Theme) -> None:
    """The ISO 532-2 clause 7.2 capture routes and the arguments they imply.

    Four listening situations, each with its own transfer function to the
    tympanic membrane: a single microphone where the listener's head would be
    (free or diffuse field, Table 1), a probe microphone in the ear canal (no
    transfer function at all), and a head-and-torso simulator (none either,
    but only if it is an accurate model of an average adult).
    """
    import math

    x0, w = 34.0, 832.0
    rows = (76.0, 216.0, 356.0, 496.0)
    for y in rows:
        s.rect(x0, y, w, 128, th.panel, th.muted, rx=10, sw=1.6)
        # The divider parts the drawing from the arguments it implies. It
        # starts under the heading, which is the row's own title and spans
        # both columns in either language.
        s.line(500, y + 40, 500, y + 118, th.muted, 1.0, dash="4,4")

    def result(y: float, line1: str, line2: str, note: str) -> None:
        s.arrow(456, y + 64, 496, y + 64, th.fg, 1.8)
        s.text(520, y + 42, line1, 15, th.primary, "start", mono=True)
        s.text(520, y + 66, line2, 13, th.muted, "start")
        s.text(520, y + 92, note, 12, th.muted, "start")

    # --- 1: single microphone at the absent head centre, one frontal source -
    y = rows[0]
    s.text(
        x0 + 16,
        y + 26,
        "1: single microphone where the head would be, one frontal source",
        15,
        th.fg,
        "start",
        bold=True,
    )
    s.rect(70, y + 60, 34, 44, th.panel, th.secondary, rx=5, sw=2)
    for k in range(3):
        s.path(f"M {124 + k * 20} {y + 52} q 9 30 0 60", stroke=th.secondary, sw=1.4)
    s.circle(268, y + 80, 28, "none", th.muted, 1.2)
    s.mic(268, y + 56, y + 114, 0.8)
    s.text(316, y + 76, "listener absent", 12, th.muted, "start")
    s.text(316, y + 96, "(diotic)", 12, th.muted, "start")
    result(
        y,
        'field="free"',
        "Table 1 free-field transfer",
        "frontal incidence; the default",
    )

    # --- 2: the same microphone in a reverberant field ----------------------
    y = rows[1]
    s.text(
        x0 + 16,
        y + 26,
        "2: the same microphone, reverberant or in-situ field",
        15,
        th.fg,
        "start",
        bold=True,
    )
    for ang in range(0, 360, 45):
        a = math.radians(ang)
        s.arrow(
            268 + 78 * math.cos(a),
            y + 80 + 34 * math.sin(a),
            268 + 34 * math.cos(a),
            y + 80 + 15 * math.sin(a),
            th.accent,
            1.3,
        )
    s.mic(268, y + 56, y + 114, 0.8)
    result(
        y,
        'field="diffuse"',
        "Table 1 diffuse-field transfer",
        "also for diffuse-field earphones",
    )

    # --- 3: probe microphone in the ear canal -------------------------------
    y = rows[2]
    s.text(
        x0 + 16,
        y + 26,
        "3: probe microphone in the ear canal",
        15,
        th.fg,
        "start",
        bold=True,
    )
    hx, hy = 168.0, y + 76.0
    s.circle(hx, hy, 32, th.panel, th.fg, 2)
    s.path(
        f"M {hx + 30} {hy - 9} L {hx + 96} {hy - 17} L {hx + 96} "
        f"{hy + 17} L {hx + 30} {hy + 9} Z",
        fill=th.bg,
        stroke=th.fg,
        sw=1.6,
    )
    s.line(hx + 30, hy - 9, hx + 30, hy + 9, th.secondary, 3.4)
    s.line(hx + 30, hy - 9, hx + 42, hy - 34, th.secondary, 1.2)
    s.text(hx + 46, hy - 38, "tympanic membrane", 11, th.secondary, "start")
    s.circle(hx + 58, hy, 5, th.primary)
    s.line(hx + 58, hy, hx + 132, hy + 12, th.primary, 1.6)
    s.text(hx + 138, hy + 16, "probe microphone", 11, th.primary, "start")
    # The 28 px span is far narrower than its label, which ran across both
    # witness lines: the label goes beside the dimension, just above it.
    s.dim(hx + 30, hy + 17, hx + 58, hy + 17, "", offset=32, size=12)
    s.text(hx + 66, hy + 45, "10 mm (5 mm above 3 kHz)", 12, th.fg, "start")
    result(
        y,
        'field="eardrum"',
        "no transfer function applied",
        "the ear transfer is already in the signal",
    )

    # --- 4: head and torso simulator ----------------------------------------
    y = rows[3]
    s.text(
        x0 + 16, y + 26, "4: head-and-torso simulator", 15, th.fg, "start", bold=True
    )
    hx, hy = 108.0, y + 82.0
    s.path(
        f"M {hx - 32} {hy + 32} L {hx - 22} {hy + 4} L {hx + 22} {hy + 4} "
        f"L {hx + 32} {hy + 32} Z",
        fill=th.panel,
        stroke=th.fg,
        sw=1.8,
    )
    s.circle(hx, hy - 16, 22, th.panel, th.fg, 1.8)
    s.ellipse(hx - 22, hy - 14, 5, 9, th.bg, th.secondary, 1.6)
    s.ellipse(hx + 22, hy - 14, 5, 9, th.bg, th.secondary, 1.6)
    s.arrow(hx + 36, hy - 12, 152, hy - 12, th.fg, 1.6)
    # The diamond taller and a little wider, so that its two lines sit inside
    # it: in the smaller one, its sides ran through their ends.
    s.path(
        f"M 240 {hy - 48} L 328 {hy - 12} L 240 {hy + 24} L 152 {hy - 12} Z",
        fill=th.bg,
        stroke=th.primary,
        sw=1.8,
    )
    s.text(240, hy - 17, "accurate model of", 11, th.fg)
    s.text(240, hy + 1, "an average adult?", 11, th.fg)
    s.text(336, hy - 22, "yes: no correction", 11, th.accent, "start")
    s.text(336, hy + 4, "no: give its correction in", 11, th.secondary, "start")
    s.text(336, hy + 22, "eardrum_transfer_function", 11, th.secondary, "start")
    result(
        y,
        'field="eardrum"',
        "clause 7.2.5",
        'or equalize first, and use "free" or "diffuse"',
    )

    s.text(
        450,
        646,
        "presentation: monaural is one ear alone, diotic the "
        "same signal at both ears, binaural two independent ear signals",
        12,
        th.muted,
    )
    s.text(
        450,
        666,
        "a diotic sound is about 1.5 times as loud as the same "
        "sound at one ear (clause 8.1)",
        12,
        th.muted,
    )


def _d_tone_audibility_acquisition(s: SVG, th: Theme) -> None:
    """The two-level time structure ISO/PAS 20065 assessments are built on.

    Clause 4.3 merges the analyser's sub-second basic spectra line by line
    into spectra of about 3 s; clause 5.1 asks for at least 12 of those,
    time-staggered so that every alternating operating state is covered, and
    each yields one decisive audibility that Formula (20) energy-averages.
    """
    x0, x1 = 50.0, 850.0
    span = x1 - x0
    slots = 12
    slot = span / slots

    # --- 1: operating states over the record --------------------------------
    s.text(
        x0,
        66,
        "1: the source runs through its operating states "
        "(clause 5.1: all of them must be covered)",
        14,
        th.fg,
        "start",
        bold=True,
    )
    states = (
        (0.0, 0.25, "idle", th.primary),
        (0.25, 0.75, "full load", th.secondary),
        (0.75, 1.0, "idle", th.primary),
    )
    for a, b, name, color in states:
        s.rect(x0 + a * span, 80, (b - a) * span, 42, th.panel, color, rx=6, sw=2)
        s.text(x0 + (a + b) / 2 * span, 107, name, 14, th.fg)

    s.line(x0, 140, x1, 140, th.muted, 1.4)
    for k in range(7):
        tx = x0 + span * k / 6.0
        s.line(tx, 136, tx, 144, th.muted, 1.4)
        s.text(tx, 162, f"{6 * k} s", 11, th.muted, mono=True)

    # --- 2: basic spectra merged into ~3 s averaged spectra -----------------
    s.text(
        x0,
        196,
        "2: basic spectra (under 1 s) are merged line by line "
        "into 3 s spectra (clause 4.3)",
        14,
        th.fg,
        "start",
        bold=True,
    )
    for j in range(slots):
        base = x0 + j * slot
        for k in range(4):
            tx = base + slot * (0.16 + 0.22 * k)
            s.line(tx, 208, tx, 232, th.muted, 2.6)
        s.rect(base + 3, 246, slot - 6, 46, th.panel, th.accent, rx=6, sw=1.8)
        s.text(base + slot / 2, 268, f"{j + 1}", 13, th.fg, bold=True)
        s.text(base + slot / 2, 285, "3 s", 10, th.muted)
        s.line(base + slot / 2, 232, base + slot / 2, 244, th.muted, 1.2)

    s.text(
        x0,
        310,
        "3: each merged spectrum gives one decisive audibility $ΔL_j$ (clause 5.3.8)",
        14,
        th.fg,
        "start",
        bold=True,
    )

    # --- 3: the energy mean of the decisive audibilities --------------------
    s.path(
        f"M {x0} 326 L {x1} 326 L {x1 - 170} 358 L {x0 + 170} 358 Z",
        fill=th.panel,
        stroke=th.muted,
        sw=1.4,
    )
    s.rect(x0 + 170, 356, span - 340, 52, "none", th.primary, rx=8, sw=2.2)
    s.text(
        450, 379, "Energy mean of the $J$ decisive audibilities", 14, th.fg, bold=True
    )
    s.text(
        450,
        399,
        "Formula (20); an empty spectrum counts as −10 dB (Formula 21)",
        11,
        th.muted,
    )
    s.arrow(450, 408, 450, 432, th.fg, 1.8)
    s.rect(x0 + 190, 432, span - 380, 50, "none", th.accent, rx=8, sw=2.4)
    s.text(
        450,
        453,
        "mean audibility $ΔL$  →  tonal adjustment $K_t$",
        15,
        th.fg,
        bold=True,
    )
    s.text(450, 473, "ISO 1996-2:2017 Annex J, Table J.1", 11, th.muted)

    # --- The settings and acceptance rules ----------------------------------
    s.rect(x0, 502, span, 92, th.panel, th.muted, rx=10, sw=1.6)
    left = (
        "class 1 chain (IEC 61672-1), lower limit ≤ 20 Hz",
        "line spacing $Δf$ between 1.9 Hz and 4.0 Hz",
        "Hanning window, mandatory",
    )
    right = (
        "amplitude resolution ≥ 0.1 dB, anti-aliasing filter",
        "A-weighted spectrum (clause 5.3.2)",
        "$U ≤ 1.5$ dB: below 12 spectra, $U$ must be reported",
    )
    for k, txt in enumerate(left):
        s.circle(x0 + 22, 528 + k * 22, 3.6, th.primary)
        s.text(x0 + 36, 533 + k * 22, txt, 12, th.muted, "start")
    for k, txt in enumerate(right):
        s.circle(x0 + 424, 528 + k * 22, 3.6, th.primary)
        s.text(x0 + 438, 533 + k * 22, txt, 12, th.muted, "start")


def _d_dosimeter(s: SVG, th: Theme) -> None:
    """ISO 9612 occupational exposure: worn-dosimeter microphone position
    (Clause 12.3) and the three measurement strategies (Clauses 9-11).
    """
    # --- Left: worker with a shoulder-mounted personal exposimeter ---------
    s.text(195, 84, "Worn instrument (Clause 12.3)", 18, th.fg, bold=True)
    gy = 560.0
    s.ground(gy, 40, 330)
    px = 150.0
    s.person(px, gy, 300)
    head_y = gy - 300 + 30.0  # head-circle centre
    sh_y = gy - 300 * 0.75  # shoulder joint (arm attachment)

    # Microphone capsule ~0.04 m above the shoulder, on the most-exposed side.
    mx = px + 46.0
    cap_y = sh_y - 30.0
    s.line(px + 6, sh_y - 6, mx + 12, sh_y + 6, th.muted, 2.4)  # shoulder slope
    s.rect(mx - 5, cap_y, 10, 14, th.fg, rx=3)  # capsule
    s.line(mx, cap_y + 14, mx, sh_y, th.primary, 2.2)  # stub mount
    # Cable from the capsule mount to the body-worn meter.
    s.path(
        f"M {mx:.0f} {sh_y:.0f} C {mx + 26:.0f} {sh_y + 56:.0f} "
        f"{px + 40:.0f} {gy - 130:.0f} {px + 26:.0f} {gy - 116:.0f}",
        stroke=th.muted,
        sw=1.6,
    )
    s.rect(px + 12, gy - 118, 30, 44, th.panel, th.primary, rx=5, sw=2)
    s.circle(px + 27, gy - 104, 3.5, th.primary)
    s.text(185, gy + 44, "Personal sound exposure meter", 16, th.fg)
    s.text(185, gy + 68, "(IEC 61252)", 15, th.muted)

    # Dimension: capsule height above the shoulder.
    s.dim(
        mx + 44, sh_y, mx + 44, cap_y, "≈ 0.04 m", offset=0, size=15, label_side="right"
    )
    s.line(mx + 5, cap_y, mx + 44, cap_y, th.muted, 0.9, dash="3,3")
    s.line(mx + 12, sh_y + 2, mx + 44, sh_y, th.muted, 0.9, dash="3,3")
    s.text(mx + 53, sh_y + 22, "above the shoulder", 13, th.muted, "start")
    # Distance to the ear-canal entrance.
    s.line(px + 24, head_y + 8, mx - 4, cap_y + 4, th.secondary, 1.4, dash="5,4")
    s.text(px, head_y - 82, "≥ 0.1 m from the ear canal,", 15, th.secondary)
    s.text(px, head_y - 62, "most-exposed side", 15, th.secondary)

    # --- Right: the three sampling strategies as day timelines -------------
    s.text(620, 84, "Measurement strategies (Clauses 9–11)", 19, th.fg, bold=True)
    x0, x1 = 390.0, 850.0
    bw = x1 - x0
    ax_y = 132.0
    s.line(x0, ax_y, x1, ax_y, th.muted, 1.4)
    for hh in range(0, 9, 2):
        tx = x0 + bw * hh / 8.0
        s.line(tx, ax_y - 4, tx, ax_y + 4, th.muted, 1.4)
        s.text(tx, ax_y + 22, f"{hh} h", 13, th.muted, mono=True)
    s.text(620, ax_y - 12, "Working day", 15, th.muted)

    def strip(y: float, title: str, caption: str) -> None:
        s.text(x0, y - 10, title, 16, th.fg, "start", bold=True)
        # The italic caption voice applies to prose; a caption carrying
        # $...$ mathematics composes its own italics run by run (whole-string
        # italic plus markup is refused by the canvas).
        s.text(x0, y + 68, caption, 14, th.muted, "start", italic="$" not in caption)

    # Strategy 1: task-based; the day split into tasks, >= 3 samples each.
    y1 = 190.0
    strip(
        y1,
        "Task-based (Clause 9)",
        "split the day into tasks: ≥ 3 samples (│) each, and a duration",
    )
    edges = [0.0, 0.1875, 0.8125, 1.0]  # the Annex D welder: 1.5 h / 5 h / 1.5 h
    cols = [th.accent, th.primary, th.secondary]
    for k in range(3):
        xa, xb = x0 + bw * edges[k], x0 + bw * edges[k + 1]
        s.rect(xa, y1, xb - xa, 44, th.panel, cols[k], rx=6, sw=2)
        s.text((xa + xb) / 2, y1 + 27, f"Task {k + 1}", 15, th.fg)
        for frac in (0.25, 0.5, 0.75):
            sx = xa + (xb - xa) * frac
            s.line(sx, y1 + 34, sx, y1 + 42, cols[k], 2.2)

    # Strategy 2: job-based; random samples over the homogeneous group.
    y2 = 300.0
    strip(
        y2,
        "Job-based (Clause 10)",
        "$N ≥ 5$ random samples over the homogeneous exposure group",
    )
    s.rect(x0, y2, bw, 44, "none", th.muted, rx=6, sw=1.6, dash="5,4")
    for frac in (0.05, 0.24, 0.46, 0.65, 0.86):
        s.rect(x0 + bw * frac, y2 + 6, bw * 0.06, 32, th.panel, th.primary, rx=4, sw=2)

    # Strategy 3: full-day; the whole shift, repeated on several days.
    y3 = 410.0
    strip(
        y3,
        "Full-day (Clause 11)",
        "the whole shift, at least 3 times (5 if the days differ by > 3 dB)",
    )
    s.rect(x0, y3, bw, 24, th.panel, th.primary, rx=6, sw=2)
    s.text(x0 + bw / 2, y3 + 17, "day 1", 12, th.fg)
    s.rect(x0 + 8, y3 + 30, bw - 16, 7, th.panel, th.primary, rx=3, sw=1.2)
    s.rect(x0 + 16, y3 + 43, bw - 32, 7, th.panel, th.primary, rx=3, sw=1.2)

    # All three land in the same deliverable, L_EX,8h with the upright
    # EX,8h of ISO 9612 and ISO 1999.
    s.text(
        620,
        520,
        "by work pattern (Table B.1)  →  $L_{EX,8h}$ + Annex C uncertainty",
        15,
        th.fg,
    )


# ---------------------------------------------------------------------------
# Sound-quality metric family (DIN 45692 + ECMA-418-2)
# ---------------------------------------------------------------------------


def _d_sound_quality(s: SVG, th: Theme) -> None:
    """One calibrated signal into the two auditory front ends and the four
    sound-quality metrics of the guide, each with its reference sound and
    the value the library returns for it (1.00 acum, 1.000 tu_HMS,
    0.9999 asper, 0.9957 vacil_HMS).
    """
    # Input signal
    s.rect(230, 52, 440, 56, th.panel, th.fg, rx=10, sw=2)
    s.text(450, 76, "Calibrated signal $x(t)$ in pascals", 14, th.fg, bold=True)
    s.text(
        450,
        97,
        "any sample rate: each metric resamples to 48 kHz internally",
        10,
        th.muted,
    )

    # Two auditory front ends
    s.rect(60, 148, 270, 56, th.panel, th.primary, rx=10, sw=2)
    s.text(195, 172, "Specific loudness $N′(z)$", 13, th.fg, bold=True)
    s.text(195, 192, "Zwicker pattern over 24 Bark", 10, th.muted)
    s.rect(390, 148, 450, 56, th.panel, th.primary, rx=10, sw=2)
    s.text(
        615, 172, "Sottek Hearing Model front end (ECMA-418-2)", 13, th.fg, bold=True
    )
    # ECMA-418-2:2025 prints the HMS of its units upright, as a subscript
    # of an upright unit name (sone_HMS/Bark_HMS, 5.1.4, PDF page 22,
    # folio 12).
    s.text(
        615,
        192,
        "outer/middle-ear filter + 53 auditory bands ($Bark_{HMS}$)",
        10,
        th.muted,
    )
    s.arrow(350, 108, 210, 144, th.fg, 1.8)
    s.arrow(550, 108, 605, 144, th.fg, 1.8)

    # The four metric boxes
    metrics = (
        (
            42.0,
            "Sharpness $S$",
            "DIN 45692",
            "$g(z)$-weighted first moment",
            "of $N′(z)$, with $k$ = 0.108",
            ("critical-band-wide noise", "at 1 kHz, 60 dB"),
            "→ $S$ = 1.00 acum",
        ),
        (
            262.0,
            "Tonality $T$",
            "ECMA-418-2 clause 6",
            "band autocorrelation finds",
            "periodic components",
            ("1 kHz tone at 40 dB",),
            "→ $T$ = 1.000 $tu_{HMS}$ (999 Hz)",
        ),
        (
            482.0,
            "Roughness $R$",
            "ECMA-418-2 clause 7",
            "fast envelope modulation,",
            "band-pass peaking near 70 Hz",
            ("1 kHz, 100 % AM at 70 Hz, 60 dB",),
            "→ $R$ = 0.9999 asper",
        ),
        (
            702.0,
            "Fluctuation strength $F$",
            "ECMA-418-2 clause 9 (HSA)",
            "slow envelope modulation,",
            "band-pass peaking near 4 Hz",
            ("1 kHz, 100 % AM at 4 Hz, 60 dB",),
            "→ $F$ = 0.9957 $vacil_{HMS}$",
        ),
    )
    for x0, name, std, m1, m2, refs, val in metrics:
        cx = x0 + 98.0
        s.rect(x0, 248, 196, 128, th.panel, th.secondary, rx=10, sw=2)
        s.text(cx, 271, name, 11, th.fg, bold=True)
        s.text(cx, 289, std, 10, th.muted)
        s.text(cx, 308, m1, 10, th.muted)
        if len(refs) == 1:
            s.text(cx, 324, m2, 10, th.muted)
            s.text(cx, 345, refs[0], 10, th.fg)
        else:
            s.text(cx, 322, m2, 10, th.muted)
            s.text(cx, 337, refs[0], 10, th.fg)
            s.text(cx, 351, refs[1], 10, th.fg)
        s.text(cx, 363, val, 10, th.secondary, bold=True)
    s.arrow(195, 204, 141, 244, th.fg, 1.8)
    for xt in (360.0, 580.0, 800.0):
        s.arrow(615, 204, xt, 244, th.fg, 1.8)

    # Downstream combination note
    s.rect(130, 412, 640, 68, "none", th.accent, rx=10, sw=1.6, dash="6,5")
    s.text(
        450,
        439,
        "Downstream, the sensations combine into annoyance",
        13,
        th.accent,
        bold=True,
    )
    s.text(
        450,
        463,
        "$N_5$, $S$, $R$ and $F$ feed the Fastl and Zwicker "
        "psychoacoustic annoyance $PA = N_5·(1 + √(w_S^2 + w_{FR}^2))$",
        10,
        th.fg,
    )


# ---------------------------------------------------------------------------
# Tone audibility (ISO/PAS 20065 -> ISO 1996-2 Annex J)
# ---------------------------------------------------------------------------


def _d_tone_audibility(s: SVG, th: Theme) -> None:
    """The engineering-method chain on the Annex E combustion-engine
    spectrum: critical band, LS/LT, masking threshold and the 5.01 dB
    decisive audibility, closing on the Kt = 4 dB tonal adjustment.
    """
    cx, bw = 450.0, 620.0
    x0 = cx - bw / 2
    # The S of the masking noise and the v of the masking index are upright
    # on the guide that embeds this plate.
    masking = ("L_S", "a_v")

    def step(y: float, l1: str, l2: str, color: str) -> None:
        s.rect(x0, y, bw, 58, th.panel, color, rx=10, sw=2)
        s.text(cx, y + 25, l1, 14, th.fg, bold=True)
        s.text(cx, y + 45, l2, 10, th.muted, upright=masking)

    step(
        52,
        "Narrow-band FFT spectrum: line spacing $Δf$ = 2.7 Hz",
        "Annex E engine spectrum; peak detected at $f_T$ = 137.3 Hz (not on a slope)",
        th.fg,
    )
    step(
        138,
        "Critical band about the tone: $Δf_c$ = 101.36 Hz",
        "geometric placement: corners 95.67 and 197.04 Hz, $√(f_1·f_2) = f_T$",
        th.primary,
    )
    step(
        224,
        "Levels from the spectrum lines in the band",
        "masking noise $L_S$ = 49.22 dB (iterative mean); tone $L_T$ = 67.96 dB "
        "(energy sum)",
        th.primary,
    )
    step(
        310,
        "Masking threshold seen by the ear",
        "$L_G = L_S + 10·log_{10}(Δf_c/Δf)$ = 64.97 dB;  masking index "
        "$a_v$ = −2.02 dB",
        th.primary,
    )
    s.rect(x0, 396, bw, 60, "none", th.accent, rx=10, sw=2.4)
    s.text(
        cx,
        421,
        "Audibility $ΔL = L_T − L_G − a_v$ = 5.01 dB",
        15,
        th.fg,
        bold=True,
        upright=masking,
    )
    s.text(
        cx,
        443,
        "the largest $ΔL$ of the nine tones: the decisive audibility of this spectrum",
        10,
        th.muted,
    )
    for y0, y1 in ((110, 134), (196, 220), (282, 306), (368, 392), (456, 484)):
        s.arrow(cx, y0, cx, y1, th.fg, 1.8)

    s.rect(130, 488, 640, 68, "none", th.secondary, rx=10, sw=1.6, dash="6,5")
    s.text(
        cx,
        515,
        "From audibility to penalty (ISO 1996-2:2017 Annex J)",
        13,
        th.secondary,
        bold=True,
    )
    s.text(
        cx,
        539,
        "energy mean of the five spectra $ΔL$ = 6.98 dB → tonal "
        "adjustment $K_t$ = 4 dB (Table J.1)",
        11,
        th.fg,
    )


# ---------------------------------------------------------------------------
# Psychoacoustic annoyance (Fastl & Zwicker Eqs 16.2-16.4)
# ---------------------------------------------------------------------------


def _d_psychoacoustic_annoyance(s: SVG, th: Theme) -> None:
    """The four sensations of the guide's worked example (N5 = 30 sone,
    S = 2.0 acum, F = 0.5 vacil, R = 0.3 asper) through the two weightings
    (wS = 0.1001, wFR = 0.2125) into PA = 37.05.
    """
    inputs = (
        (
            42.0,
            "$S$ = 2.0 acum",
            "sharpness (DIN 45692)",
            "counts only above 1.75 acum",
        ),
        (
            262.0,
            "$N_5$ = 30 sone",
            "percentile loudness (ISO 532-1)",
            "exceeded 5 % of the time",
        ),
        (482.0, "$F$ = 0.5 vacil", "fluctuation strength", "slow modulation, ≈ 4 Hz"),
        (702.0, "$R$ = 0.3 asper", "roughness", "fast modulation, ≈ 70 Hz"),
    )
    for x0, name, s1, s2 in inputs:
        cx = x0 + 98.0
        s.rect(x0, 60, 196, 72, th.panel, th.primary, rx=10, sw=2)
        s.text(cx, 84, name, 12, th.fg, bold=True)
        s.text(cx, 103, s1, 10, th.muted)
        s.text(cx, 120, s2, 10, th.muted)

    # Weighting boxes: wS takes S and N5; wFR takes N5, F and R.
    s.rect(90, 204, 340, 86, th.panel, th.fg, rx=10, sw=2)
    s.text(260, 230, "Sharpness weighting $w_S$ = 0.1001", 13, th.fg, bold=True)
    s.text(260, 252, "$w_S = (S − 1.75) · 0.25 · log_{10}(N_5 + 10)$", 11, th.primary)
    s.text(260, 274, "zero for $S ≤ 1.75$ acum", 10, th.muted)
    s.rect(470, 204, 340, 86, th.panel, th.fg, rx=10, sw=2)
    s.text(
        640, 230, "Roughness and fluctuation $w_{FR}$ = 0.2125", 13, th.fg, bold=True
    )
    s.text(640, 252, "$w_{FR} = 2.18 / N_5^{0.4} · (0.4·F + 0.6·R)$", 11, th.primary)
    s.text(640, 274, "roughness weighs more: 0.6 against 0.4", 10, th.muted)
    s.arrow(141, 132, 200, 200, th.fg, 1.8)
    s.arrow(330, 132, 285, 200, th.fg, 1.8)
    s.arrow(395, 132, 520, 200, th.fg, 1.8)
    s.arrow(581, 132, 610, 200, th.fg, 1.8)
    s.arrow(800, 132, 690, 200, th.fg, 1.8)

    # Combination
    s.rect(200, 344, 500, 72, "none", th.accent, rx=10, sw=2.4)
    s.text(
        450, 374, "$PA = N_5 · (1 + √(w_S^2 + w_{FR}^2))$ = 37.05", 15, th.fg, bold=True
    )
    s.text(450, 399, "Fastl and Zwicker Eq. 16.2 (origin Widmann 1992)", 10, th.muted)
    s.arrow(260, 290, 380, 340, th.fg, 1.8)
    s.arrow(640, 290, 520, 340, th.fg, 1.8)

    s.text(
        450,
        464,
        "a neutral sound ($S ≤ 1.75$ acum, $F = R = 0$) sits on "
        "the baseline $PA = N_5$",
        12,
        th.fg,
    )
    s.text(
        450,
        488,
        "sharpness, roughness and fluctuation only ever lift "
        "the annoyance above the loudness",
        11,
        th.muted,
    )


# ---------------------------------------------------------------------------
# Objective intelligibility (STOI / ESTOI)
# ---------------------------------------------------------------------------


def _d_objective_intelligibility(s: SVG, th: Theme) -> None:
    """The shared STOI/ESTOI front end, the split into the two intermediate
    correlations, and the guide's measured example: STOI = 0.727 for
    speech-like material in a flat masker at 0 dB SNR.
    """
    cx, bw = 450.0, 600.0
    x0 = cx - bw / 2

    def step(y: float, l1: str, l2: str, color: str) -> None:
        s.rect(x0, y, bw, 58, th.panel, color, rx=10, sw=2)
        s.text(cx, y + 25, l1, 14, th.fg, bold=True)
        s.text(cx, y + 45, l2, 10, th.muted)

    step(
        52,
        "Clean reference $x(t)$ and degraded version $y(t)$",
        "the guide's example: speech-like material in a flat masker at 0 dB SNR",
        th.fg,
    )
    step(
        138,
        "Resample to 10 kHz and drop the silent frames",
        "frames 40 dB below the loudest clean frame carry no intelligibility",
        th.primary,
    )
    step(
        224,
        "Short-time DFT: 256-sample Hann frames, 50 % overlap",
        "magnitudes grouped into 15 one-third-octave bands from 150 Hz",
        th.primary,
    )
    step(
        310,
        "384 ms segments (30 frames), the unit of comparison",
        "long enough to hold the slow modulations that carry speech",
        th.primary,
    )
    for y0, y1 in ((110, 134), (196, 220), (282, 306)):
        s.arrow(cx, y0, cx, y1, th.fg, 1.8)

    # The two intermediate measures
    s.rect(150, 404, 285, 76, th.panel, th.secondary, rx=10, sw=2)
    s.text(292, 428, "STOI: envelope correlation", 11, th.fg, bold=True)
    s.text(292, 447, "per band and segment; normalise,", 10, th.muted)
    s.text(292, 464, "clip at −15 dB, then average", 10, th.muted)
    s.rect(465, 404, 285, 76, th.panel, th.secondary, rx=10, sw=2)
    s.text(607, 428, "ESTOI: spectral correlation", 11, th.fg, bold=True)
    s.text(607, 447, "row- and column-normalised segments;", 10, th.muted)
    s.text(607, 464, "credits glimpses in modulated maskers", 10, th.muted)
    s.arrow(450, 368, 300, 400, th.fg, 1.8)
    s.arrow(450, 368, 600, 400, th.fg, 1.8)

    s.rect(x0, 516, bw, 60, "none", th.accent, rx=10, sw=2.4)
    s.text(cx, 541, "STOI = 0.727 for the example", 15, th.fg, bold=True)
    s.text(
        cx,
        563,
        "the lowest band keeps 0.27 of the correlation; above 1.9 kHz it reaches 0.90",
        10,
        th.muted,
    )
    s.arrow(292, 480, 390, 512, th.fg, 1.8)
    s.arrow(607, 480, 510, 512, th.fg, 1.8)


# ---------------------------------------------------------------------------
# Sound-field audiometry: what the ISO 389-7 reference zero is referenced to
# (ISO 389-7:2005 clause 1 + ISO 8253-2:2009 clauses 3.3, 5.2, 5.3)
# ---------------------------------------------------------------------------


def _d_soundfield_audiometry(s: SVG, th: Theme) -> None:
    """The three listening conditions behind the audiometric zero.

    Panels A and B are the two ISO 389-7 columns, drawn to the ISO 8253-2
    geometry that qualifies them; panel C is the earphone condition the
    values are *not* referenced to, which is the mistake the guide warns
    about.

    Panel A is a side elevation, so it holds four of the six points of
    ISO 8253-2, 5.2: the two above and below the reference point, which
    5.2 b) holds to the level at it, and the two on the reference axis,
    which 5.2 c) holds to the inverse distance law instead. The two of
    5.2 b) to the left and right are out of its plane, and its note says so.
    """
    import math

    gy = 400.0  # common floor line
    pw = 282.0  # panel width
    px0 = (24.0, 309.0, 594.0)  # panel left edges
    scale = 140.0  # px per metre
    head_r = 0.1 * scale  # an absent head, to the scale of the 0.15 m points
    note_y = (424.0, 442.0, 460.0, 478.0)  # the note lines under each panel

    def room(x: float, title: str, sub: str, color: str) -> None:
        s.rect(x, 112, pw, gy - 112, "none", th.muted, rx=6, sw=1.4)
        s.text(x + pw / 2, 66, title, 18, color, bold=True)
        s.text(x + pw / 2, 90, sub, 12, th.muted)

    def notes(x: float, color: str, *rows: str) -> None:
        for y, row in zip(note_y, rows, strict=False):
            s.text(x + pw / 2, y, row, 11, color)

    def keyed_note(x: float, y: float, row: str, color: str, mark: str) -> None:
        """A note that opens with the marker it explains, centred as one."""
        shift = 8.0
        s.text(x + pw / 2 + shift, y, row, 11, color)
        mx = x + pw / 2 + shift - s.text_width(row, 11) / 2 - 10.0
        if mark == "lateral":
            lateral(mx, y - 4.0)
        else:
            axial(mx, y - 4.0)

    def lateral(x: float, y: float) -> None:
        """A point of 5.2 b): off the axis, held to the level at the centre."""
        s.circle(x, y, 4.0, th.accent)

    def axial(x: float, y: float, h: float = 5.0) -> None:
        """A point of 5.2 c): on the axis, held to the inverse distance law."""
        s.path(
            f"M {x:.1f} {y - h:.1f} L {x + h:.1f} {y:.1f} "
            f"L {x:.1f} {y + h:.1f} L {x - h:.1f} {y:.1f} Z",
            fill=th.primary,
        )

    def ghost_subject(x: float, *, volume: bool) -> float:
        """The listener who will sit there, drawn absent (5.2 / 5.3).

        Everything about the qualification is measured with the subject and
        the chair out of the room, so both are dashed and the microphone that
        replaces them is solid. ``volume`` draws the dashed square of the
        diffuse field, whose six points all take one tolerance (5.3 a); the
        free field tells its points apart, so panel A marks them one by one.
        """
        ref_y = gy - 190.0 + 22.0  # head centre = ear-canal midpoint
        seat_y = gy - 78.0
        d = "6,4"
        s.line(x - 28, seat_y, x + 62, seat_y, th.muted, 2.0, dash=d)
        s.line(x - 24, seat_y, x - 24, gy, th.muted, 2.0, dash=d)
        s.line(x + 58, seat_y, x + 58, gy, th.muted, 2.0, dash=d)
        s.line(x - 28, seat_y, x - 28, ref_y + 16, th.muted, 2.0, dash=d)
        s.ellipse(x, ref_y, head_r, head_r, "none", th.muted, 2.0, dash=d)
        s.line(x, ref_y + head_r, x + 6, seat_y, th.muted, 2.0, dash=d)
        s.line(x + 6, seat_y, x + 52, seat_y, th.muted, 2.0, dash=d)
        s.line(x + 52, seat_y, x + 52, gy, th.muted, 2.0, dash=d)
        q = 0.15 * scale
        if volume:
            s.rect(
                x - q,
                ref_y - q,
                2 * q,
                2 * q,
                "none",
                th.accent,
                rx=3,
                sw=1.4,
                dash="5,4",
            )
        s.circle(x, ref_y, 4.0, th.secondary)
        return ref_y

    def raised_mic(x: float, y: float) -> None:
        """The same microphone coming down at 45 degrees to (x, y).

        Along the axis, as in panel B, its body would lie over the point
        behind the reference point; from above and behind it clears all four.
        """
        c = math.sqrt(0.5)
        x1, y1 = x - 58.0 * c, y - 58.0 * c
        s.line(x - 64, y1, x1, y1, th.primary, 2.4)  # boom arm
        s.line(x1, y1, x - 40.0 * c, y - 40.0 * c, th.primary, 2.4)
        s.line(x - 42.0 * c, y - 42.0 * c, x - 8.0 * c, y - 8.0 * c, th.fg, 11.0)
        s.circle(x, y, 5.0, th.primary)  # capsule tip
        s.line(x - 64, y1, x - 64, gy, th.fg, 2.2)  # stand
        s.line(x - 78, gy, x - 50, gy, th.fg, 2.2)  # base

    def meas_mic(x: float, y: float) -> None:
        """Boom-mounted measurement microphone, capsule tip at (x, y)."""
        s.line(x - 64, y, x - 42, y, th.primary, 2.4)  # boom arm
        s.rect(x - 42, y - 6, 36, 12, th.fg, rx=4)  # body
        s.circle(x, y, 5.0, th.primary)  # capsule tip
        s.line(x - 64, y, x - 64, gy, th.fg, 2.2)  # stand
        s.line(x - 78, gy, x - 50, gy, th.fg, 2.2)  # base

    # ---------------- A - free sound field (ISO 8253-2, 5.2) --------------
    xa = px0[0]
    room(xa, "A · Free field", "pure tone · frontal · binaural", th.primary)
    s.ground(gy, xa, xa + pw)
    sx = xa + 84.0
    ref_y = ghost_subject(sx, volume=False)
    lx = sx + scale  # loudspeaker reference point
    q = 0.15 * scale
    s.rect(lx - 20, ref_y - 42, 40, 84, th.panel, th.primary, rx=5, sw=2)
    s.circle(lx, ref_y, 14, "none", th.primary, 2)
    s.circle(lx, ref_y, 5, th.primary)
    s.line(lx, ref_y + 42, lx, gy, th.fg, 2.2)
    s.line(lx - 18, gy, lx + 18, gy, th.fg, 2.2)
    # The reference axis, through the two points 5.2 c) puts on it.
    s.line(sx - q - 14, ref_y, lx - 24, ref_y, th.primary, 1.2, dash="7,4")
    # Under the reference line, from the absent head to the loudspeaker's
    # stand: drawn above, its witness line and the dimension itself ran
    # through the two lines of the caption.
    s.dim(sx, ref_y + 50, lx, ref_y + 50, "≥ 1 m  (5.2 a)", offset=0, size=13)
    lateral(sx, ref_y - q)
    lateral(sx, ref_y + q)
    axial(sx - q, ref_y)
    axial(sx + q, ref_y)
    raised_mic(sx, ref_y)
    s.text(xa + 118, 148, "level measured here,", 11, th.primary)
    s.text(xa + 118, 166, "subject and chair absent", 11, th.primary)
    keyed_note(
        xa,
        note_y[0],
        "0.15 m above and below, and left and right",
        th.accent,
        "lateral",
    )
    s.text(
        xa + pw / 2,
        note_y[1],
        "out of the plane: ± 1 dB to 4 kHz  (5.2 b)",
        11,
        th.accent,
    )
    keyed_note(
        xa, note_y[2], "0.15 m in front and behind, on the axis:", th.primary, "axial"
    )
    s.text(
        xa + pw / 2,
        note_y[3],
        "the inverse distance law ± 1 dB  (5.2 c)",
        11,
        th.primary,
    )

    # ---------------- B - diffuse sound field (ISO 8253-2, 5.3) -----------
    xb = px0[1]
    room(xb, "B · Diffuse field", "third-octave noise band · binaural", th.accent)
    s.ground(gy, xb, xb + pw)
    # Off centre so the subject faces into the room, but no further than
    # keeps the right-hand loudspeakers inside the panel.
    sx = xb + pw / 2 + 10.0
    ref_y = ghost_subject(sx, volume=True)
    for dx, dy in ((-112.0, -96.0), (108.0, -100.0), (104.0, 62.0), (-108.0, 58.0)):
        bx, by = sx + dx, ref_y + dy
        s.rect(bx - 16, by - 12, 32, 24, th.panel, th.accent, rx=4, sw=1.8)
        s.arrow(
            bx - 0.16 * dx,
            by - 0.16 * dy,
            sx - 0.34 * dx,
            ref_y - 0.34 * dy,
            th.accent,
            1.2,
        )
    meas_mic(sx, ref_y)
    # Between the two upper loudspeakers, above the rays they send down:
    # lower, the rays ran through both lines.
    s.text(sx - 4, 130, "the same reference point,", 11, th.primary)
    s.text(sx - 4, 146, "the same absent subject", 11, th.primary)
    notes(
        xb,
        th.accent,
        "several loudspeakers, non-coherent feeds",
        "≥ 500 Hz: the loudest and the quietest",
        "directions within 5 dB  (Table 1)",
    )

    # ---------------- C - the earphone condition, for contrast ------------
    xc = px0[2]
    room(xc, "C · Earphone", "supra-aural or insert · monaural", th.secondary)
    s.ground(gy, xc, xc + pw)
    sx = xc + 66.0
    s.person(sx, gy, 190.0, seated=True)
    ref_y = gy - 190.0 + 19.0
    s.path(
        f"M {sx - 20:.0f} {ref_y - 8:.0f} Q {sx:.0f} {ref_y - 42:.0f} "
        f"{sx + 20:.0f} {ref_y - 8:.0f}",
        stroke=th.secondary,
        sw=2.6,
    )
    s.rect(sx + 15, ref_y - 13, 13, 26, th.panel, th.secondary, rx=3, sw=2)
    cx0, cw = sx + 90.0, 116.0
    s.rect(cx0, ref_y - 36, cw, 72, th.panel, th.secondary, rx=8, sw=2)
    s.text(cx0 + cw / 2, ref_y - 12, "IEC 60318-1", 12, th.fg, bold=True)
    s.text(cx0 + cw / 2, ref_y + 8, "coupler /", 11, th.muted)
    s.text(cx0 + cw / 2, ref_y + 26, "ear simulator", 11, th.muted)
    s.arrow(sx + 32, ref_y, cx0 - 6, ref_y, th.secondary, 1.6)
    s.text(xc + pw / 2, 148, "not this standard: the level lives", 11, th.secondary)
    s.text(xc + pw / 2, 166, "in a coupler, not a point in a room", 11, th.secondary)
    notes(
        xc,
        th.secondary,
        "0 dB HL here is the RETSPL of the earphone",
        "fitted (ISO 389-1 / -2 / -8), referred to a",
        "coupler, never an ISO 389-7 value",
    )

    # ---------------- shared caption strip --------------------------------
    s.rect(24, 496, 852, 68, "none", th.fg, rx=10, sw=1.4, dash="6,5")
    s.text(
        450,
        524,
        "Reference point: the midpoint of the line joining the "
        "listener's ear-canal openings",
        14,
        th.fg,
        bold=True,
    )
    s.text(
        450,
        550,
        "the listener in the listening position; in A and B the "
        "level is measured there with the subject and chair absent",
        12,
        th.muted,
    )


# ---------------------------------------------------------------------------
# Where the microphone goes when a sound field is qualified
# (ISO 8253-2 5.2 to 5.4, ISO 4869-1 4.2.2, ISO 4869-3 5.2.2 and 5.2.3)
# ---------------------------------------------------------------------------


def _d_soundfield_qualification(s: SVG, th: Theme) -> None:
    """The microphone positions that qualify a sound-field room.

    Two rooms, each in plan and in elevation on one horizontal scale: the
    single loudspeaker of the free and the quasi-free field of ISO 8253-2,
    and the sound from every side of its diffuse field, which is also the
    test site of ISO 4869-1 and the random-incidence field of ISO 4869-3.
    The listener and the chair are dashed because both are out of the room
    while it is measured. Under each drawing, what each clause asks at the
    points it marks.
    """
    import math

    pw = 420.0  # panel width
    xa, xb = 24.0, 456.0  # panel left edges
    top = 108.0  # top of the two rooms
    gy = 532.0  # common floor line of the elevations
    y_plan = 190.0  # the reference axis in the plans
    y_split = 276.0  # where a plan ends and its elevation starts
    scale = 160.0  # px per metre, plan and elevation alike
    y_elev = gy - 1.2 * scale  # ear height of a seated listener, 1.2 m
    off = 0.15 * scale  # the 0.15 m every clause places its points at
    reach = 1.2 * scale  # reference point to loudspeaker, drawn at 1.2 m
    head_r = 0.095 * scale  # half the length of a head, front to back
    head_w = 0.075 * scale  # half its breadth, ear to ear

    def room(x: float, title: str, sub: str, color: str) -> None:
        s.text(x + pw / 2, 66, title, 18, color, bold=True)
        s.text(x + pw / 2, 90, sub, 12, th.muted)
        s.rect(x, top, pw, gy - top, "none", th.muted, rx=6, sw=1.4)
        s.line(x + 10, y_split, x + pw - 10, y_split, th.muted, 0.9, dash="2,5")
        s.text(x + 12, top + 18, "plan, from above", 11, th.muted, "start", italic=True)
        s.text(
            x + 12,
            y_split + 18,
            "elevation, from the side",
            11,
            th.muted,
            "start",
            italic=True,
        )
        s.ground(gy, x, x + pw)

    def lateral(x: float, y: float) -> None:
        s.circle(x, y, 4.5, th.accent)

    def axial(x: float, y: float, h: float = 5.6) -> None:
        s.path(
            f"M {x:.1f} {y - h:.1f} L {x + h:.1f} {y:.1f} "
            f"L {x:.1f} {y + h:.1f} L {x - h:.1f} {y:.1f} Z",
            fill=th.primary,
        )

    def turned(x: float, y: float, r: float, *, dash: str = "") -> None:
        """An arc with an arrowhead: the directional microphone being turned."""
        a0, a1 = math.radians(-118.0), math.radians(205.0)
        x0, y0 = x + r * math.cos(a0), y + r * math.sin(a0)
        x1, y1 = x + r * math.cos(a1), y + r * math.sin(a1)
        s.path(
            f"M {x0:.1f} {y0:.1f} A {r:.1f} {r:.1f} 0 1 1 {x1:.1f} {y1:.1f}",
            stroke=th.secondary,
            sw=1.4,
            dash=dash,
        )
        # The head, along the tangent of a clockwise turn on the sheet.
        tx, ty = -math.sin(a1), math.cos(a1)
        nx, ny = math.cos(a1), math.sin(a1)
        length, half = 0.9 * min(r, 10.0), 0.36 * min(r, 10.0)
        tipx, tipy = x1 + 0.5 * length * tx, y1 + 0.5 * length * ty
        bx, by = x1 - 0.5 * length * tx, y1 - 0.5 * length * ty
        s.path(
            f"M {tipx:.1f} {tipy:.1f} L {bx + half * nx:.1f} {by + half * ny:.1f} "
            f"L {bx - half * nx:.1f} {by - half * ny:.1f} Z",
            fill=th.secondary,
        )

    def head_from_above(x: float, y: float) -> None:
        """The absent listener's head in plan, an ear on each side.

        The reference point is midway between the two ear-canal openings,
        so the ears are what the plan has to show; the lateral points sit
        0.15 m out, clear of them.
        """
        s.ellipse(x, y, head_r, head_w, "none", th.muted, 1.6, dash="5,4")
        for side in (-1.0, 1.0):
            s.ellipse(x - 1, y + side * (head_w + 1), 3.2, 2.2, "none", th.muted, 1.4)

    def seated_from_the_side(x: float, y: float) -> None:
        """The absent listener and chair in elevation, facing right."""
        d = "6,4"
        seat = gy - 0.48 * scale
        s.ellipse(x, y, head_r, head_r, "none", th.muted, 1.8, dash=d)
        s.line(x - 10, y + head_r + 1, x - 14, seat, th.muted, 1.8, dash=d)
        s.line(x - 14, seat, x + 52, seat, th.muted, 1.8, dash=d)
        s.line(x + 52, seat, x + 52, gy, th.muted, 1.8, dash=d)
        s.line(x - 30, seat + 7, x + 44, seat + 7, th.muted, 1.8, dash=d)
        s.line(x - 30, seat + 7, x - 30, y + 62, th.muted, 1.8, dash=d)
        s.line(x - 26, seat + 7, x - 26, gy, th.muted, 1.8, dash=d)
        s.line(x + 40, seat + 7, x + 40, gy, th.muted, 1.8, dash=d)

    def cross(x: float, y: float, reach_px: float) -> None:
        """The axis the lateral points lie on, through the reference point."""
        s.line(x, y - reach_px, x, y + reach_px, th.muted, 0.9, dash="3,3")

    def heading(x: float, y: float, name: str, clause: str) -> None:
        s.text(x, y, name, 12, th.fg, "start", bold=True)
        s.text(
            x + s.text_width(name, 12, bold=True) + 8,
            y,
            clause,
            11,
            th.muted,
            "start",
        )

    def row(x: float, y: float, mark: str, *lines: str) -> float:
        """One requirement under a drawing, keyed by the marker it concerns."""
        if mark == "lateral":
            lateral(x + 6, y - 4)
        elif mark == "axial":
            axial(x + 6, y - 4)
        elif mark == "turned":
            turned(x + 6, y - 4, 4.6)
        else:
            s.circle(x + 6, y - 4, 1.8, th.muted)
        for line in lines:
            s.text(x + 18, y, line, 11, th.fg, "start")
            y += 16.0
        return y

    # ---------------- A - one loudspeaker on the axis ----------------------
    room(
        xa,
        "A · One loudspeaker, on its axis",
        "free and quasi-free field · ISO 8253-2, 5.2 and 5.4",
        th.primary,
    )
    x0 = xa + 150.0
    xs = x0 + reach  # the loudspeaker's front
    for y in (y_plan, y_elev):
        s.line(x0 - 76, y, xs - 4, y, th.primary, 1.1, dash="7,4")
        cross(x0, y, 40.0)
    # Plan: the loudspeaker box from above, the head, the six points.
    s.rect(xs, y_plan - 24, 30, 48, th.panel, th.primary, rx=4, sw=2)
    s.ellipse(xs, y_plan, 4, 15, th.primary)
    head_from_above(x0, y_plan)
    s.dim(x0, y_plan, xs, y_plan, "$r$ ≥ 1 m", offset=58, size=13)
    lateral(x0, y_plan - off)
    lateral(x0, y_plan + off)
    axial(x0 - off, y_plan)
    axial(x0 + off, y_plan)
    s.circle(x0, y_plan, 4.0, th.secondary)
    s.text(x0 + 10, y_plan - off - 2, "left, 0.15 m", 11, th.accent, "start")
    s.text(x0 + 10, y_plan + off + 10, "right, 0.15 m", 11, th.accent, "start")
    s.text(x0 - off - 9, y_plan - 8, "behind, $d$", 11, th.primary, "end")
    s.text(x0 + off + 9, y_plan - 8, "in front, $d$", 11, th.primary, "start")
    s.text(xs - 6, y_plan + 16, "reference axis", 11, th.primary, "end")
    # Elevation: the same arrangement from the side, at head height.
    seated_from_the_side(x0, y_elev)
    s.rect(xs, y_elev - 30, 30, 60, th.panel, th.primary, rx=4, sw=2)
    s.ellipse(xs, y_elev, 4, 15, th.primary)
    s.line(xs + 15, y_elev + 30, xs + 15, gy, th.fg, 2.2)
    s.line(xs - 3, gy, xs + 33, gy, th.fg, 2.2)
    lateral(x0, y_elev - off)
    lateral(x0, y_elev + off)
    axial(x0 - off, y_elev)
    axial(x0 + off, y_elev)
    s.circle(x0, y_elev, 4.0, th.secondary)
    s.text(x0 + 10, y_elev - off - 2, "above, 0.15 m", 11, th.accent, "start")
    s.text(x0 + 10, y_elev + off + 10, "below, 0.15 m", 11, th.accent, "start")
    s.text(x0 - off - 9, y_elev - 8, "behind, $d$", 11, th.primary, "end")
    s.text(x0 + off + 9, y_elev - 8, "in front, $d$", 11, th.primary, "start")
    s.text(
        xa + pw - 12,
        y_elev - 44,
        "at the head height of a seated listener",
        11,
        th.primary,
        "end",
    )

    # ---------------- B - sound from every side ----------------------------
    room(
        xb,
        "B · Sound from every side",
        "diffuse field, ISO 8253-2, 5.3 · the test sites of ISO 4869",
        th.accent,
    )
    x0 = xb + pw / 2
    arc_r = off + 13.0
    s.line(x0 - arc_r + 3, y_plan, x0 + arc_r - 3, y_plan, th.muted, 0.9, dash="3,3")
    cross(x0, y_plan, arc_r - 3)
    s.line(x0 - 40, y_elev, x0 + 40, y_elev, th.muted, 0.9, dash="3,3")
    cross(x0, y_elev, 40.0)
    for dx, dy in ((-166.0, -44.0), (166.0, -44.0), (-166.0, 50.0), (166.0, 50.0)):
        bx, by = x0 + dx, y_plan + dy
        s.rect(bx - 15, by - 11, 30, 22, th.panel, th.accent, rx=4, sw=1.8)
        s.arrow(
            bx - 0.12 * dx,
            by - 0.12 * dy,
            x0 + 0.42 * dx,
            y_plan + 0.42 * dy,
            th.accent,
            1.2,
        )
    head_from_above(x0, y_plan)
    turned(x0, y_plan, arc_r, dash="4,3")
    for dx, dy in ((0.0, -off), (0.0, off), (-off, 0.0), (off, 0.0)):
        lateral(x0 + dx, y_plan + dy)
    s.circle(x0, y_plan, 4.0, th.secondary)
    s.text(x0, y_plan - arc_r - 7, "left", 11, th.accent)
    s.text(x0, y_plan + arc_r + 15, "right", 11, th.accent)
    s.text(x0 - arc_r - 8, y_plan + 4, "behind", 11, th.accent, "end")
    s.text(x0 + arc_r + 8, y_plan + 4, "in front", 11, th.accent, "start")
    s.text(
        xb + pw - 12,
        top + 18,
        "more than one loudspeaker  (Table 1, note b)",
        11,
        th.accent,
        "end",
    )
    s.text(
        x0,
        y_split - 10,
        "a directional microphone, turned at the reference point",
        11,
        th.secondary,
    )
    seated_from_the_side(x0, y_elev)
    for bx, by in ((xb + 44.0, gy - 0.5 * scale), (xb + pw - 44.0, gy - 1.42 * scale)):
        s.rect(bx - 15, by - 11, 30, 22, th.panel, th.accent, rx=4, sw=1.8)
        s.line(bx, by + 11, bx, gy, th.fg, 2.2)
        s.line(bx - 16, gy, bx + 16, gy, th.fg, 2.2)
        dx, dy = bx - x0, by - y_elev
        s.arrow(
            bx - 0.12 * dx,
            by - 0.12 * dy,
            x0 + 0.55 * dx,
            y_elev + 0.55 * dy,
            th.accent,
            1.2,
        )
    for dx, dy in ((0.0, -off), (0.0, off), (-off, 0.0), (off, 0.0)):
        lateral(x0 + dx, y_elev + dy)
    s.circle(x0, y_elev, 4.0, th.secondary)
    s.text(x0 + 10, y_elev - off - 2, "above", 11, th.accent, "start")
    s.text(x0 + 10, y_elev + off + 10, "below", 11, th.accent, "start")
    s.text(x0 - off - 9, y_elev - 8, "behind", 11, th.accent, "end")
    s.text(x0 + off + 9, y_elev - 8, "in front", 11, th.accent, "start")

    # ---------------- what each clause asks at those points ----------------
    ya = yb = gy + 36.0
    xl = xa + 4.0
    heading(xl, ya, "Free field", "ISO 8253-2, 5.2")
    ya = row(
        xl,
        ya + 18,
        "lateral",
        "left, right, above, below: ± 1 dB up to 4 kHz, ± 2 dB above;",
        "left and right within 3 dB of each other above 4 kHz",
    )
    ya = row(
        xl,
        ya,
        "axial",
        "$d$ = 0.15 m: front less back within ± 1 dB of the inverse",
        "distance law, 20 lg[($r$ + $d$) / ($r$ − $d$)] dB",
    )
    heading(xl, ya + 8, "Quasi-free field", "ISO 8253-2, 5.4")
    ya = row(xl, ya + 26, "lateral", "left, right, above, below: ± 2 dB")
    ya = row(
        xl,
        ya,
        "axial",
        "$d$ = 0.10 m: the same law, ± 1 dB; the field is usable",
        "over the frequencies where both hold",
    )
    heading(xl, ya + 8, "Plane progressive wave", "ISO 4869-3, 5.2.3")
    ya = row(
        xl,
        ya + 26,
        "",
        "the two points the centres of the fixture's end faces will",
        "occupy, 145 mm apart: within 2 dB of each other",
    )
    ya = row(
        xl,
        ya,
        "turned",
        "from 500 Hz, a directional microphone facing the source",
        "reads at least 10 dB more than turned away from it;",
        "its front-to-rear index over 15 dB",
    )

    xl = xb + 4.0
    heading(xl, yb, "Diffuse field", "ISO 8253-2, 5.3")
    yb = row(
        xl,
        yb + 18,
        "lateral",
        "six points at 0.15 m: ± 2.5 dB; left and right within 3 dB;",
        "an omnidirectional microphone, its orientation kept the same",
    )
    yb = row(
        xl,
        yb,
        "turned",
        "from 500 Hz, loudest and quietest directions within 5 dB for a",
        "front-to-random index of 5 dB or more, 4.5 dB for 4.5 dB,",
        "4 dB for 4 dB  (Table 1)",
    )
    heading(xl, yb + 8, "Hearing protector test site", "ISO 4869-1, 4.2.2")
    yb = row(
        xl,
        yb + 26,
        "lateral",
        "six points at 15 cm: ± 2.5 dB; right and left within 3 dB",
    )
    yb = row(
        xl,
        yb,
        "turned",
        "from 500 Hz, turned through 360° in the horizontal plane:",
        "within 5, 10, 15 or 20 dB for a free-field rejection from",
        "10, 15, 20 or 25 dB  (Table 1)",
    )
    heading(xl, yb + 8, "Random-incidence field", "ISO 4869-3, 5.2.2")
    yb = row(
        xl,
        yb + 26,
        "lateral",
        "six positions at 150 mm, the fixture removed: ± 2.5 dB;",
        "right and left within 3 dB",
    )
    yb = row(
        xl,
        yb,
        "turned",
        "from 500 Hz, any two directions within 5 dB for a front-to-random",
        "index of at least 5 dB, 4 dB for 4 dB to 5 dB  (Table 1)",
    )

    # ---------------- shared caption strip ---------------------------------
    y0 = max(ya, yb) + 6.0
    s.rect(24, y0, 852, 86, "none", th.fg, rx=10, sw=1.4, dash="6,5")
    title = (
        "Reference point: midway between the listener's ear-canal openings, "
        "or between the end faces of the fixture"
    )
    # The Spanish of this line runs a tenth longer than the English.
    size = s.fit_size([title], (13, 12), 790.0, bold=True)
    half = s.text_width(title, size, bold=True) / 2
    s.circle(450 - half - 12, y0 + 23, 4.0, th.secondary)
    s.text(450, y0 + 28, title, size, th.fg, bold=True)
    s.text(
        450,
        y0 + 50,
        "every level is read there and around it with the listener and the "
        "chair, or the fixture, out of the room",
        11,
        th.muted,
    )
    s.text(
        450,
        y0 + 68,
        "ISO 8253-2, 5.1: on the signals of the audiometry itself, with a sound "
        "level meter of IEC 61672-1 type 1 except for the directional readings",
        11,
        th.muted,
    )


# ---------------------------------------------------------------------------
# ISO 9612 Clause 12.4: the sound level meter geometry at a workstation
# ---------------------------------------------------------------------------


def _d_slm_workstation(s: SVG, th: Theme) -> None:
    """The other half of the ISO 9612 microphone geometry.

    ``diagram_dosimeter_iso9612`` draws the worn instrument of Clause 12.3;
    the guide also offers class 1 and class 2 sound level meters, whose
    placement is Clause 12.4 and is a different drawing entirely: worker
    absent on the left, worker present on the right.
    """
    gy = 400.0
    m = 130.0  # px per metre
    pw = 418.0
    xa, xb = 24.0, 458.0
    note_y = (424.0, 442.0, 460.0)

    def panel(x: float, title: str, sub: str, color: str) -> None:
        s.rect(x, 104, pw, gy - 104, "none", th.muted, rx=6, sw=1.4)
        s.text(x + pw / 2, 66, title, 19, color, bold=True)
        s.text(x + pw / 2, 90, sub, 13, th.muted)

    def notes(x: float, color: str, *rows: str) -> None:
        for y, row in zip(note_y, rows, strict=True):
            s.text(x + pw / 2, y, row, 12, color)

    def machine(x: float) -> None:
        s.rect(x, gy - 118, 88, 118, th.panel, th.fg, rx=6, sw=2)
        s.text(x + 44, gy - 54, "machine", 13, th.fg)
        for k in range(3):
            s.path(
                f"M {x + 96 + k * 15:.0f} {gy - 100:.0f} q 8 11 0 22 q -8 11 0 22",
                stroke=th.secondary,
                sw=1.6,
            )

    # ---------------- Left: worker absent ---------------------------------
    panel(xa, "Worker absent", "the preferred Clause 12.4 placement", th.primary)
    s.ground(gy, xa, xa + pw)
    machine(xa + 20)
    mx = xa + 276.0
    ref = gy - 1.55 * m  # 1.55 m: the standing head height
    s.ellipse(mx, ref, 22, 26, "none", th.muted, 1.8, dash="6,4")
    s.line(mx, ref + 26, mx, gy, th.muted, 1.8, dash="6,4")
    s.mic(mx, ref, gy, 1.0)
    s.arrow(mx - 26, ref, mx - 104, ref, th.primary, 2.0)
    # Left of the microphone's dashed outline, which ran through the label
    # centred under the arrow.
    s.text(mx - 28, ref + 27, "axis ∥ line of sight", 12, th.primary, "end")
    s.dim(mx + 68, gy, mx + 68, ref, "1.55 m", offset=0, size=15, label_side="right")
    s.line(mx + 10, ref, mx + 68, ref, th.muted, 0.9, dash="3,3")
    # Plan inset: the constant-speed sweep along an infinity-shaped path.
    ix, iy = xa + 22.0, 126.0
    s.rect(ix, iy, 148, 84, th.panel, th.accent, rx=8, sw=1.6)
    s.text(ix + 74, iy + 20, "or sweep in plan:", 12, th.accent)
    # A flatter figure of eight, a little higher, so that its lower lobe
    # clears the caption under it, which it ran through.
    s.path(
        f"M {ix + 32:.0f} {iy + 50:.0f} c 10 -20 40 -20 50 0 "
        f"c 10 20 40 20 50 0 c -10 -20 -40 -20 -50 0 "
        f"c -10 20 -40 20 -50 0 z",
        stroke=th.accent,
        sw=2.2,
    )
    s.text(ix + 74, iy + 78, "at constant speed", 10, th.muted)
    notes(
        xa,
        th.primary,
        "capsule at the head position, on the eye line",
        "standing 1.55 m ± 0.075 m; seated 0.80 m ± 0.05 m",
        "above the middle of the seat plane",
    )

    # ---------------- Right: worker present -------------------------------
    panel(xb, "Worker present", "hand-held meter, most-exposed ear", th.secondary)
    s.ground(gy, xb, xb + pw)
    machine(xb + 18)
    px = xb + 242.0
    ph = 1.75 * m
    s.person(px, gy, ph)
    ear_x, ear_y = px + 0.10 * ph, gy - ph + 0.10 * ph
    hx = ear_x + 0.25 * m  # 0.25 m: the middle of the allowed band
    s.circle(hx, ear_y, 15, "none", th.secondary, 2.2)  # 60 mm windscreen
    s.rect(hx - 5, ear_y + 13, 10, 28, th.panel, th.secondary, rx=3, sw=2)
    s.line(hx, ear_y + 41, px + 0.18 * ph, gy - 0.50 * ph, th.secondary, 2.4)
    s.dim(ear_x, ear_y - 34, hx, ear_y - 34, "0.1 m to 0.4 m", offset=-16, size=14)
    s.line(ear_x, ear_y - 12, ear_x, ear_y - 50, th.muted, 0.9, dash="3,3")
    s.line(hx, ear_y - 17, hx, ear_y - 50, th.muted, 0.9, dash="3,3")
    # Low enough to be past the end of the arm holding the meter, which ran
    # through the Spanish of the second line.
    s.line(hx + 15, ear_y, xb + pw - 24, ear_y + 96, th.secondary, 1.0, dash="4,3")
    s.text(xb + pw - 20, ear_y + 110, "60 mm", 12, th.secondary, "end")
    s.text(xb + pw - 20, ear_y + 128, "windscreen", 12, th.secondary, "end")
    notes(
        xb,
        th.secondary,
        "held 0.1 m to 0.4 m from the ear-canal entrance",
        "on the most exposed side, windscreen ≥ 60 mm (13.3)",
        "beyond 0.4 m, use the worn instrument (12.3)",
    )

    # ---------------- footer ---------------------------------------------
    s.rect(24, 486, 852, 66, "none", th.fg, rx=10, sw=1.4, dash="6,5")
    s.text(
        450,
        514,
        "A fixed microphone position under-reads a hand-held "
        "tool close to the ear (13.1)",
        14,
        th.fg,
        bold=True,
    )
    s.text(
        450,
        540,
        "that is exactly when the worn personal exposure meter "
        "of Clause 12.3 is the right instrument",
        12,
        th.muted,
    )


# ---------------------------------------------------------------------------
# IEC 60268-16 clause 7: the physical STI measurement (source, level, receiver)
# ---------------------------------------------------------------------------


def _d_sti_setup(s: SVG, th: Theme) -> None:
    """What produces the signal the STI is computed from.

    ``diagram_sti_chain`` draws the analysis; this draws the room. Panel A is
    an unamplified talker (acoustical input, clause 7.2), panel B a sound
    system driven electrically (clause 7.4), and both end on the clause 7.6.4
    reduction rule for a set of positions.
    """
    gy = 400.0
    m = 90.0  # px per metre
    pw = 418.0
    xa, xb = 24.0, 458.0
    note_y = (424.0, 442.0, 460.0)

    def room(x: float, title: str, sub: str, color: str) -> None:
        s.rect(x, gy - 3.0 * m, pw, 3.0 * m, "none", th.muted, rx=6, sw=1.4)
        s.text(x + pw / 2, 66, title, 19, color, bold=True)
        s.text(x + pw / 2, 90, sub, 13, th.muted)
        s.ground(gy, x, x + pw)

    def notes(x: float, color: str, *rows: str) -> None:
        for y, row in zip(note_y, rows, strict=True):
            s.text(x + pw / 2, y, row, 12, color)

    def receiver(x: float, *, ghost: bool = False) -> None:
        """Measurement microphone at 1.2 m seated ear height."""
        cap = gy - 1.2 * m
        if ghost:
            s.ellipse(x, cap + 24, 9, 26, "none", th.muted, 1.4, dash="5,4")
            s.line(x, cap + 50, x, gy, th.muted, 1.4, dash="5,4")
        else:
            s.mic(x, cap, gy, 1.0)

    # ---------------- A - unamplified talker (clause 7.2) -----------------
    room(xa, "A · Unamplified talker", "acoustical input, clause 7.2", th.primary)
    tx = xa + 74.0
    mouth = gy - 1.5 * m  # 1.5 m: a standing talker's mouth
    # Artificial mouth on a stand, aimed along the speaking direction.
    s.rect(tx - 16, mouth - 20, 32, 40, th.panel, th.primary, rx=6, sw=2)
    s.path(
        f"M {tx + 16:.0f} {mouth - 14:.0f} L {tx + 40:.0f} {mouth - 24:.0f} "
        f"L {tx + 40:.0f} {mouth + 24:.0f} L {tx + 16:.0f} {mouth + 14:.0f} Z",
        fill=th.panel,
        stroke=th.primary,
        sw=2,
    )
    s.line(tx, mouth + 20, tx, gy, th.fg, 2.2)
    s.line(tx - 16, gy, tx + 16, gy, th.fg, 2.2)
    # Centred a little further left, so that the second line ends short of
    # the 1 m reference line, which ran through its end in Spanish.
    s.text(tx + 22, mouth - 52, "artificial mouth", 12, th.primary)
    s.text(tx + 22, mouth - 36, "(ITU-T P.51 directivity)", 10, th.muted)
    # The height's label over the top of the dimension: beside it, the
    # room's wall ran through the label.
    s.dim(tx - 44, gy, tx - 44, mouth, "", offset=0, size=13)
    s.text(tx - 44, mouth - 10, "1.5 m", 13, th.fg)
    s.line(tx - 18, mouth, tx - 44, mouth, th.muted, 0.9, dash="3,3")
    # The 1 m reference point where the fallback level is defined.
    s.line(tx + m, mouth - 34, tx + m, mouth + 34, th.secondary, 1.2, dash="5,4")
    s.dim(tx, mouth - 78, tx + m, mouth - 78, "1 m", offset=0, size=13)
    s.line(tx + m, mouth - 34, tx + m, mouth - 78, th.muted, 0.9, dash="3,3")
    s.text(tx + m + 8, mouth - 118, "60 dB(A) here, or the", 11, th.secondary, "start")
    s.text(
        tx + m + 8, mouth - 102, "Annex J operational level", 11, th.secondary, "start"
    )
    # Receiver at the listener position, plus a second position further back.
    rx1 = tx + 2.0 * m
    receiver(rx1)
    receiver(tx + 3.3 * m, ghost=True)
    s.dim(tx, gy - 18, rx1, gy - 18, "2 m", offset=0, size=13)
    s.dim(
        rx1 + 26,
        gy,
        rx1 + 26,
        gy - 1.2 * m,
        "1.2 m",
        offset=0,
        size=13,
        label_side="right",
    )
    s.line(rx1 + 6, gy - 1.2 * m, rx1 + 26, gy - 1.2 * m, th.muted, 0.9, dash="3,3")
    notes(
        xa,
        th.primary,
        "source response flat within ± 1 dB in a free field (7.2 b)",
        "receiver: omnidirectional, diffuse-field, calibrated (7.3)",
        "ambient noise measured at the same point, source off",
    )

    # ---------------- B - sound system (clause 7.4) -----------------------
    room(xb, "B · Sound system", "electrical input, clause 7.4", th.accent)
    ceil = gy - 3.0 * m
    for k in range(3):
        lx = xb + 110.0 + k * 106.0
        s.rect(lx - 18, ceil + 4, 36, 20, th.panel, th.accent, rx=4, sw=2)
        s.path(
            f"M {lx - 26:.0f} {ceil + 56:.0f} L {lx:.0f} {ceil + 24:.0f} "
            f"L {lx + 26:.0f} {ceil + 56:.0f}",
            stroke=th.accent,
            sw=1.2,
            dash="5,4",
        )
    # Under the coverage cones, which ran through the words among them.
    s.text(xb + pw / 2, ceil + 72, "ceiling loudspeaker line", 12, th.accent)
    # Electrical injection into the system input, down at the rack.
    rack_y = gy - 104.0
    s.rect(xb + 18, rack_y, 62, 48, th.panel, th.fg, rx=6, sw=2)
    s.text(xb + 49, rack_y + 30, "amp", 12, th.fg)
    s.arrow(xb + 2, rack_y + 24, xb + 16, rack_y + 24, th.secondary, 2.0)
    s.text(xb + 6, rack_y + 68, "test signal in,", 10, th.secondary, "start")
    s.text(xb + 6, rack_y + 84, "at the Annex J level", 10, th.secondary, "start")
    s.line(xb + 32, rack_y, xb + 32, ceil + 14, th.fg, 1.4, dash="5,4")
    s.line(xb + 32, ceil + 14, xb + 92, ceil + 14, th.fg, 1.4, dash="5,4")
    # Two coverage zones, plus the ambient-noise position.
    for k, lx in enumerate((xb + 150.0, xb + 336.0)):
        receiver(lx)
        s.text(lx, gy - 1.2 * m - 30, f"zone {k + 1}", 11, th.accent)
    amb = xb + 246.0
    receiver(amb, ghost=True)
    s.text(amb, gy - 1.2 * m - 30, "system off:", 11, th.muted)
    s.text(amb, gy - 1.2 * m - 14, "ambient", 11, th.muted)
    notes(
        xb,
        th.accent,
        "injected near the normal input, so the whole chain is in (7.4)",
        "one position per coverage zone, at listening height",
        "spread over the served area, worst corners included",
    )

    # ---------------- footer ---------------------------------------------
    s.rect(24, 486, 852, 66, "none", th.fg, rx=10, sw=1.4, dash="6,5")
    s.text(
        450,
        514,
        "The rating of the space is the mean of the positions "
        "minus one standard deviation (7.6.4)",
        14,
        th.fg,
        bold=True,
    )
    s.text(
        450,
        540,
        "a plain mean over the positions overstates coverage; "
        "better still, plot the whole distribution",
        12,
        th.muted,
    )


# ---------------------------------------------------------------------------
# STOI / ESTOI on a physical device: where the degraded signal comes from
# ---------------------------------------------------------------------------


def _d_stoi_bench(s: SVG, th: Theme) -> None:
    """The bench behind an acoustically captured degraded signal.

    ``diagram_objective_intelligibility`` draws the algorithm; this draws the
    room and the cables, because once the pair is captured rather than
    synthesised, four things become the caller's responsibility.
    """
    fy = 118.0  # reference (upper) lane
    ly = 288.0  # degraded (lower) lane

    def box(
        x: float, y: float, w: float, h: float, title: str, sub: str, color: str
    ) -> None:
        s.rect(x, y, w, h, th.panel, color, rx=8, sw=2)
        if sub:
            s.text(x + w / 2, y + h / 2 - 4, title, 14, th.fg, bold=True)
            s.text(x + w / 2, y + h / 2 + 17, sub, 11, th.muted)
        else:
            s.text(x + w / 2, y + h / 2 + 6, title, 14, th.fg, bold=True)

    # --- the clean file, forking -----------------------------------------
    s.rect(26, ly - 46, 96, 92, th.panel, th.fg, rx=8, sw=2)
    s.text(74, ly - 8, "clean", 15, th.fg, bold=True)
    s.text(74, ly + 14, "speech file", 13, th.muted)
    s.path(
        f"M 122 {ly - 14:.0f} C 168 {ly - 14:.0f} 168 {fy + 26:.0f} 212 {fy + 26:.0f}",
        stroke=th.primary,
        sw=2.2,
    )
    s.arrow(200, fy + 26, 214, fy + 26, th.primary, 2.2)
    s.arrow(122, ly, 140, ly, th.secondary, 2.2)

    # --- upper lane: the reference goes straight to the comparison --------
    box(
        214,
        fy,
        300,
        56,
        "reference path",
        "the original file, never a re-recording",
        th.primary,
    )
    s.arrow(514, fy + 28, 596, fy + 28, th.primary, 2.2)

    # --- lower lane: playback, device under test, capture ------------------
    # Every box of this lane is sized on its Spanish contents, which run a
    # third longer than the English throughout: "amplificador + altavoz",
    # "equipo bajo ensayo", "o auriculares sobre un simulador de torso".
    # The capture box is the one that cannot be widened -- the lane has to
    # end where the cable turns up to the alignment gate -- so its caption
    # is lettered under it instead of inside it.
    box(140, ly - 26, 150, 52, "playback", "amp + loudspeaker", th.secondary)
    s.arrow(290, ly, 312, ly, th.secondary, 2.2)
    s.rect(312, ly - 74, 244, 148, "none", th.muted, rx=8, sw=1.6, dash="6,5")
    s.text(434, ly - 84, "test box", 12, th.muted)
    # No second line inside the box on purpose: what the device may be
    # takes two lines and is lettered under it, below.
    box(336, ly - 52, 196, 46, "device under test", "", th.secondary)
    s.text(434, ly + 20, "hearing aid on an artificial ear,", 10, th.muted)
    s.text(434, ly + 38, "or a headset on a torso simulator", 10, th.muted)
    s.arrow(556, ly, 578, ly, th.secondary, 2.2)
    box(578, ly - 26, 112, 52, "capture", "", th.secondary)
    s.text(634, ly + 44, "mic + preamp", 10, th.muted)
    s.path(
        f"M 690 {ly:.0f} C 714 {ly:.0f} 714 {ly - 40:.0f} 714 {ly - 62:.0f}",
        stroke=th.secondary,
        sw=2.2,
    )
    s.arrow(714, ly - 50, 714, fy + 88, th.secondary, 2.2)

    # --- the alignment gate both lanes pass through -----------------------
    s.rect(596, fy - 6, 200, 88, th.panel, th.accent, rx=10, sw=2.4)
    s.text(696, fy + 22, "align and trim", 15, th.fg, bold=True)
    s.text(696, fy + 46, "cross-correlate the envelopes", 11, th.accent)
    s.text(696, fy + 66, "equal length · one clock", 11, th.accent)
    s.arrow(796, fy + 38, 814, fy + 38, th.accent, 2.2)
    s.rect(816, fy - 6, 60, 88, th.panel, th.fg, rx=8, sw=2)
    s.text(846, fy + 32, "STOI /", 13, th.fg, bold=True)
    s.text(846, fy + 52, "ESTOI", 13, th.fg, bold=True)

    # --- the bypass measurement ------------------------------------------
    s.rect(140, 392, 550, 56, "none", th.primary, rx=10, sw=1.6, dash="6,5")
    s.text(415, 416, "run it once with the device bypassed", 13, th.primary, bold=True)
    s.text(
        415,
        438,
        "the loudspeaker, the box noise and the microphone "
        "are scored as degradation too",
        11,
        th.muted,
    )
    # The leaders stop below the capture caption, which is lettered under
    # its box and reaches x = 713 in Spanish.
    s.line(200, 392, 200, ly + 58, th.primary, 1.2, dash="5,4")
    s.line(634, 392, 634, ly + 58, th.primary, 1.2, dash="5,4")

    # --- footer ----------------------------------------------------------
    s.rect(26, 468, 850, 62, "none", th.fg, rx=10, sw=1.4, dash="6,5")
    s.text(
        450,
        494,
        "Play at the device's operating level, and repeat the capture",
        14,
        th.fg,
        bold=True,
    )
    s.text(
        450,
        518,
        "the index is invariant to level, the device is not; a "
        "single capture carries the acoustic path's run-to-run spread",
        11,
        th.muted,
    )


# ---------------------------------------------------------------------------
# ISO 4869-2: from the subjects' attenuation to the effective A-weighted level
# ---------------------------------------------------------------------------


def _d_hearing_protector_chain(s: SVG, th: Theme) -> None:
    """The ISO 4869-2 estimation chain, from the subjects to the effective level.

    ISO 4869-1 measures one attenuation per subject per band: one-third-octave
    bands of pink noise at the octave centres (4.1), sixteen subjects (4.4.1),
    each threshold taken open and occluded and the difference kept (4.6). ISO
    4869-2 reduces that grid three ways, and only the first goes through the
    assumed protection value. The octave-band method takes the mean less
    alpha standard deviations band by band (Clause 5) and needs the spectrum
    of the noise (Clause 6). The HML and SNR methods rate each subject first,
    against the eight reference noises of Table 2 or the pink noise of
    Table 3, and take the same reduction over those ratings (Formulae (3) to
    (5) and (19)), so they need only the C- and A-weighted levels (7.1) or the
    C-weighted level alone (8.1). One protection performance, one alpha
    (Table 1), serves all three.

    The dots are the attenuations of one protector model drawn to size, and
    the numbers are what it gives in one machine-hall noise. The bars of the
    first column are the assumed protection values as the worked example
    prints them, which take the mean and the standard deviation already
    rounded to a tenth; recomputing them from the grid gives three of the
    eight a tenth lower, so they are quoted rather than derived. The mean and
    the standard deviation of Formula (1) stay in words: their f is the band,
    and _ROMAN_SCRIPTS pins a lone f upright. The A and the C of the
    weighted levels are upright, as ISO 4869-2:2018, Formulae (23) and (24),
    prints L_p,A, L_p,C and L'_p,Ax, and the x of the protection level stays
    italic beside them.
    """
    attenuation = (
        (4, 8, 13, 18, 20, 30, 35, 30),
        (6, 12, 16, 21, 29, 35, 47, 35),
        (10, 16, 17, 23, 25, 32, 48, 37),
        (3, 7, 12, 18, 20, 25, 33, 30),
        (8, 10, 16, 16, 25, 27, 43, 32),
        (4, 7, 10, 15, 19, 32, 35, 31),
        (5, 5, 9, 16, 20, 25, 30, 28),
        (15, 15, 21, 26, 25, 38, 46, 38),
        (5, 6, 10, 13, 19, 22, 29, 28),
        (9, 9, 10, 19, 20, 27, 37, 31),
        (9, 16, 18, 24, 25, 35, 44, 39),
        (5, 6, 11, 12, 17, 20, 28, 28),
        (7, 10, 17, 22, 25, 35, 41, 44),
        (6, 8, 16, 18, 19, 19, 30, 33),
        (10, 12, 17, 25, 28, 33, 45, 40),
        (12, 13, 17, 27, 29, 38, 49, 41),
    )
    apv84 = (4.1, 6.4, 10.8, 15.0, 18.8, 23.4, 31.4, 28.9)
    noise = (75.0, 84.0, 86.0, 88.0, 97.0, 99.0, 97.0, 96.0)
    bands = ("63", "125", "250", "500", "1k", "2k", "4k", "8k")

    # ---- ISO 4869-1: the grid the whole standard starts from -------------
    s.rect(40, 52, 820, 188, th.panel, th.muted, rx=8, sw=1.6)
    s.text(
        58,
        78,
        "ISO 4869-1: one protector model, 16 subjects, 7 or 8 test bands",
        15,
        th.fg,
        "start",
        bold=True,
    )
    # A head wearing the protector.
    hx, hy = 90.0, 146.0
    s.circle(hx, hy, 22, th.bg, th.fg, 1.8)
    s.path(
        f"M {hx - 25} {hy - 4} Q {hx} {hy - 48} {hx + 25} {hy - 4}",
        stroke=th.secondary,
        sw=2.4,
    )
    s.rect(hx - 31, hy - 12, 11, 26, th.secondary, rx=4)
    s.rect(hx + 20, hy - 12, 11, 26, th.secondary, rx=4)
    s.text(hx, hy + 46, "two thresholds", 11, th.muted)
    s.text(hx, hy + 62, "per subject", 11, th.muted)

    # The per-subject grid: one dot per subject per band, radius by value.
    gx0, pitch = 156.0, 25.0
    gy0, row = 102.0, 7.0
    for j, subject in enumerate(attenuation):
        for k, a in enumerate(subject):
            colour = th.muted if k == 0 else th.primary
            s.circle(gx0 + pitch * k, gy0 + row * j, 0.9 + 2.5 * a / 49.0, colour)
    s.text(gx0 - 12, gy0 + 4, "1", 11, th.muted, "end")
    s.text(gx0 - 12, gy0 + 15 * row + 4, "16", 11, th.muted, "end")
    for k, label in enumerate(bands):
        s.text(gx0 + pitch * k, 228, label, 11, th.muted if k == 0 else th.fg)
    s.text(gx0 + pitch * 7 + 16, 228, "Hz", 11, th.muted, "start")

    tx = 376.0
    for y, label in (
        (106, "one-third-octave bands of pink noise at the octave centres,"),
        (124, "125 Hz to 8 kHz, with 63 Hz optional"),
        (150, "a threshold with open ears and one with the protector fitted,"),
        (168, "half the subjects open first and half occluded first"),
    ):
        s.text(tx, y, label, 13, th.fg, "start")
    s.text(
        tx,
        198,
        "$a_{jf(k)}$ = occluded threshold − open threshold",
        15,
        th.primary,
        "start",
        bold=True,
    )
    s.text(
        tx,
        222,
        "one dot per subject and band, larger for more attenuation",
        12,
        th.muted,
        "start",
    )

    # ---- the one choice every route shares --------------------------------
    s.rect(40, 256, 820, 36, th.bg, th.fg, rx=18, sw=1.4)
    s.text(
        450,
        280,
        "one protection performance $x$ for all three (Table 1): "
        "84 % takes $α$ = 1, 98 % takes $α$ = 2",
        14,
        th.fg,
    )

    cols = (
        (175.0, th.primary, "Octave-band method", "Clause 6"),
        (450.0, th.secondary, "HML method", "Clause 7"),
        (725.0, th.accent, "SNR method", "Clause 8"),
    )
    half = 125.0
    inner = 2 * half - 16
    for cx, colour, name, clause in cols:
        s.arrow(cx, 294, cx, 310, th.fg, 1.6)
        s.text(
            cx,
            330,
            name,
            s.fit_size([name], (16, 15, 14), 2 * half - 12, bold=True),
            colour,
            bold=True,
        )
        s.text(cx, 348, clause, 12, th.muted)
        s.rect(cx - half, 360, 2 * half, 116, th.panel, colour, rx=8, sw=1.8)
        s.text(cx, 494, "+", 18, th.fg, bold=True)
        s.rect(cx - half, 500, 2 * half, 110, th.bg, th.muted, rx=8, sw=1.4, dash="6,4")
        s.arrow(cx, 612, cx, 626, th.fg, 1.6)
        s.rect(cx - half, 628, 2 * half, 92, th.bg, colour, rx=8, sw=2.4)

    # ---- what the protector is reduced to ---------------------------------
    reduced = (
        ("the spread taken out band by band", ""),
        (
            "each subject against 8 reference noises,",
            "the spread taken out over the subjects",
        ),
        (
            "each subject against one pink noise,",
            "the spread taken out over the subjects",
        ),
    )
    size = s.fit_size([t for pair in reduced for t in pair if t], (12, 11), inner)
    for (cx, _, _, _), (first, second) in zip(cols, reduced, strict=True):
        s.text(cx, 380, first, size, th.fg)
        if second:
            s.text(cx, 396, second, size, th.fg)

    cx = cols[0][0]
    base = 446.0
    for k, v in enumerate(apv84):
        x = cx - 91 + 26 * k
        s.rect(
            x - 7,
            base - 1.4 * v,
            14,
            1.4 * v,
            th.muted if k == 0 else th.primary,
            rx=1.5,
        )
    s.text(cx, 466, "$APV_{fx}$, one per band", 12, th.primary)

    cx = cols[1][0]
    for dx, symbol, value in (
        (-72, "$H_{84}$", "24"),
        (0, "$M_{84}$", "18"),
        (72, "$L_{84}$", "13"),
    ):
        s.text(cx + dx, 424, symbol, 14, th.secondary)
        s.text(cx + dx, 448, value, 20, th.secondary, bold=True)
    s.text(cx, 468, "rounded to whole decibels", 11, th.muted)

    cx = cols[2][0]
    s.text(cx, 424, "$SNR_{84}$", 14, th.accent)
    s.text(cx, 448, "21", 20, th.accent, bold=True)
    s.text(cx, 468, "rounded to whole decibels", 11, th.muted)

    # ---- what each route needs from the noise ------------------------------
    floor = 588.0
    scale = 1.0  # px per dB above 60 dB

    def bar(x: float, level: float) -> float:
        h = scale * (level - 60.0)
        s.rect(x - 7, floor - h, 14, h, th.fg, rx=1.5)
        return floor - h

    needs = (
        "the octave-band levels of the noise",
        "the C- and A-weighted levels",
        "the C-weighted level alone",
    )
    size = s.fit_size(list(needs), (12, 11), inner)
    for (cx, _, _, _), label in zip(cols, needs, strict=True):
        s.text(cx, 520, label, size, th.fg)

    cx = cols[0][0]
    for k, level in enumerate(noise):
        bar(cx - 91 + 26 * k, level)
    s.text(cx - 91, 601, "63 Hz", 11, th.muted)
    s.text(cx + 91, 601, "8 kHz", 11, th.muted)

    cx = cols[1][0]
    for dx, level, label in ((-30, 103.0, "C"), (30, 104.0, "A")):
        top = bar(cx + dx, level)
        s.text(cx + dx, top - 6, f"{level:.0f} dB", 11, th.fg)
        s.text(cx + dx + 12, floor - 3, label, 12, th.muted, "start")

    cx = cols[2][0]
    top = bar(cx - 60, 103.0)
    s.text(cx - 60, top - 6, "103 dB", 11, th.fg)
    s.text(cx - 48, floor - 3, "C", 12, th.muted, "start")
    # Formula (24): the same subtraction from an A-weighted measurement.
    weighted = ("L_A", "L′_A")
    s.text(
        cx - 18,
        560,
        "or $L_{p,A}$ and a known",
        11,
        th.muted,
        "start",
        upright=weighted,
    )
    s.text(cx - 18, 576, "$L_{p,C} − L_{p,A}$", 11, th.muted, "start", upright=weighted)

    # ---- the effective A-weighted level -------------------------------------
    cx = cols[0][0]
    lines = ("A-weight each band, subtract $APV_{fx}$,", "and sum the bands on energy")
    size = s.fit_size(list(lines), (12, 11), inner)
    s.text(cx, 650, lines[0], size, th.fg)
    s.text(cx, 667, lines[1], size, th.fg)
    s.text(cx, 704, "$L′_{p,A84}$ = 81 dB", 18, th.primary, bold=True, upright=weighted)

    for cx, formula, note, colour in (
        (
            cols[1][0],
            "$L′_{p,Ax} = L_{p,A} − PNR_x$",
            "$PNR_x$ on two lines that meet at +2 dB",
            th.secondary,
        ),
        (
            cols[2][0],
            "$L′_{p,Ax} = L_{p,C} − SNR_x$",
            "the same rating whatever the spectrum",
            th.accent,
        ),
    ):
        s.text(cx, 652, formula, 14, th.fg, upright=weighted)
        s.text(cx, 670, note, s.fit_size([note], (11, 10), inner), th.muted)
        s.text(cx, 704, "$L′_{p,A84}$ = 82 dB", 18, colour, bold=True, upright=weighted)

    # ---- foot: the one reduction, three places ------------------------------
    s.rect(40, 740, 820, 104, th.panel, th.fg, rx=6, sw=1.6)
    s.text(
        450, 770, "$APV_{fx}$ = mean attenuation − $α$ · standard deviation", 17, th.fg
    )
    # ISO 4869-2:2018, Formulae (3) to (5) and (19), prints the m of the mean
    # and the s of the standard deviation italic, beside the italic x.
    s.text(
        450,
        798,
        "$H_x = H_m − α H_s$    $M_x = M_m − α M_s$    $L_x = L_m − α L_s$    "
        "$SNR_x = SNR_m − α SNR_s$",
        15,
        th.fg,
        sloped=("H_m", "H_s", "M_m", "M_s", "L_m", "L_s", "SNR_m", "SNR_s"),
    )
    s.text(
        450,
        826,
        "the same reduction in all three: over each band's subjects, "
        "or over the subjects' own ratings",
        12,
        th.muted,
    )
    s.text(
        450,
        866,
        "HML and SNR start at 125 Hz; the octave-band sum takes in 63 Hz only when "
        "the noise and the protector both have it",
        12,
        th.muted,
    )
    s.text(
        450,
        888,
        "each answer is rounded to the nearest integer, and the unweighted level may "
        "stand in for the C-weighted one",
        12,
        th.muted,
    )


# ---------------------------------------------------------------------------
# ISO 4869-3: the acoustic test fixture and the three readings taken on it
# ---------------------------------------------------------------------------


def _d_earmuff_test_fixture(s: SVG, th: Theme) -> None:
    """The acoustic test fixture of ISO 4869-3 and the readings taken on it.

    Above, the fixture to scale in the two views of Figure 1 a): along its
    axis and from the side, with the dimensions 5.1.2 and 5.1.3 fix (the
    cylinder, the distance between the centres of its end faces and their
    lean, the spacer and its rubber pad) and what 5.1.2 to 5.1.4 ask of it
    listed beside them. The stand is drawn short because the figure leaves
    its height to the test site, and the spring stands for the resilient
    mounting the clause asks for without drawing one.

    Below, the same microphone read three times: with nothing on the
    fixture, with the earmuff seated as 5.4.1 says, and with the isolation
    cup of Figure 1 b) in the earmuff's place (5.3). The bars are levels
    without a scale: only their order and the two differences the standard
    names are drawn.
    """
    import math

    from .parts import _hatch_rect, _spring_v

    def body(xc: float, ya: float, k: float, *, sw: float) -> tuple[float, float]:
        """The cylinder from the side; the x of the centres of its end faces."""
        half, r = 72.5 * k, 67.5 * k
        lean = r * math.tan(math.radians(4.5))
        s.path(
            f"M {xc - half - lean:.1f} {ya - r:.1f} "
            f"L {xc + half + lean:.1f} {ya - r:.1f} "
            f"L {xc + half - lean:.1f} {ya + r:.1f} "
            f"L {xc - half + lean:.1f} {ya + r:.1f} Z",
            fill=th.panel,
            stroke=th.fg,
            sw=sw,
        )
        return xc - half, xc + half

    def spacer(xc: float, ya: float, k: float, half_pad: float, *, sw: float) -> None:
        """The headband support: neck, block and rubber pad, 129 mm high.

        Seen from the side the pad is 77 mm long and follows the 100 mm
        radius of the spacer's free end; along the axis it is 50 mm wide
        and reads flat.
        """
        r = 67.5 * k
        curved = half_pad > 30.0 * k
        radius = 100.0 * k
        sag = radius - math.sqrt(radius**2 - half_pad**2) if curved else 0.0
        top, foot = ya - 123.0 * k, ya - 82.0 * k
        s.rect(xc - 13.0 * k, foot, 26.0 * k, ya - r - foot, th.panel, th.fg, sw=sw)
        if curved:
            arc = f"A {radius:.1f} {radius:.1f} 0 0 1"
            back = f"A {radius:.1f} {radius:.1f} 0 0 0"
        else:
            arc = back = "L"
        x0, x1 = xc - half_pad, xc + half_pad
        s.path(
            f"M {x0:.1f} {foot:.1f} L {x0:.1f} {top + sag:.1f} "
            f"{arc} {x1:.1f} {top + sag:.1f} L {x1:.1f} {foot:.1f} Z",
            fill=th.panel,
            stroke=th.fg,
            sw=sw,
        )
        pad = 6.0 * k
        s.path(
            f"M {x0:.1f} {top + sag:.1f} {arc} {x1:.1f} {top + sag:.1f} "
            f"L {x1:.1f} {top + sag - pad:.1f} {back} {x0:.1f} {top + sag - pad:.1f} Z",
            fill=th.muted,
            stroke=th.fg,
            sw=sw,
        )

    def stand(xc: float, ya: float, k: float, base: float, *, sw: float) -> None:
        """A short column, the resilient mounting and the foot."""
        r = 67.5 * k
        column = ya + r + 0.34 * (base - ya - r)
        s.rect(xc - 11.0 * k, ya + r, 22.0 * k, column - ya - r, th.panel, th.fg, sw=sw)
        _spring_v(s, xc, column, base, th.fg, coils=2, width=9.0 * k, sw=sw)
        s.line(xc - 34.0 * k, base, xc + 34.0 * k, base, th.fg, sw + 1.0)

    def microphone(x_face: float, ya: float, k: float) -> None:
        """The pressure microphone inside the cylinder, diaphragm at the face."""
        s.rect(
            x_face - 44.0 * k,
            ya - 6.0 * k,
            44.0 * k,
            12.0 * k,
            "none",
            th.primary,
            sw=1.2,
            dash="4,3",
        )
        s.rect(x_face - 12.0 * k, ya - 6.5 * k, 12.0 * k, 13.0 * k, th.primary)
        s.line(x_face, ya - 6.5 * k, x_face, ya + 6.5 * k, th.fg, 2.2)

    def step(xc: float, ya: float, k: float, base: float) -> tuple[float, float]:
        """The fixture from the side, small, for one reading."""
        faces = body(xc, ya, k, sw=1.5)
        spacer(xc, ya, k, 38.5 * k, sw=1.3)
        stand(xc, ya, k, base, sw=1.3)
        microphone(faces[1], ya, k)
        return faces

    def heading(x: float, y: float, name: str, clause: str) -> None:
        s.text(x, y, name, 12, th.fg, "start", bold=True)
        s.text(
            x + s.text_width(name, 12, bold=True) + 8,
            y,
            clause,
            11,
            th.muted,
            "start",
        )

    def item(x: float, y: float, *lines: str) -> float:
        s.circle(x + 5, y - 4, 1.8, th.muted)
        for line in lines:
            s.text(x + 14, y, line, 11, th.fg, "start")
            y += 15.0
        return y + 3.0

    # ---------------- the fixture, to scale ---------------------------------
    k = 1.0  # px per millimetre
    ya = 254.0  # the axis of the cylinder
    r = 67.5 * k
    base = ya + r + 46.0
    s.text(
        24,
        62,
        "The acoustic test fixture, to scale",
        15,
        th.primary,
        "start",
        bold=True,
    )
    s.text(
        24 + s.text_width("The acoustic test fixture, to scale", 15, bold=True) + 10,
        62,
        "ISO 4869-3, 5.1 and Figure 1",
        12,
        th.muted,
        "start",
    )

    # Along the axis: the end face with its marks and the microphone.
    xe = 190.0
    spacer(xe, ya, k, 25.0 * k, sw=1.6)
    stand(xe, ya, k, base, sw=1.6)
    s.circle(xe, ya, r, th.panel, th.fg, 1.9)
    for radius in (26.0 * k, 46.0 * k):
        s.ellipse(xe, ya, radius, radius, "none", th.muted, 0.9, dash="3,3")
    s.line(xe - r + 4, ya, xe + r - 4, ya, th.muted, 0.9, dash="9,3,2,3")
    s.line(xe, ya - r + 4, xe, ya + r - 4, th.muted, 0.9, dash="9,3,2,3")
    s.circle(xe, ya, 6.5 * k, th.primary, th.fg, 1.4)
    s.text(xe, 86, "along the axis", 11, th.muted, italic=True)
    s.line(
        xe + 25.0 * k + 3,
        ya - 126.0 * k,
        xe + 25.0 * k + 12,
        ya - 126.0 * k,
        th.muted,
        1.0,
    )
    s.text(xe + 25.0 * k + 16, ya - 128.0 * k, "rubber pad,", 11, th.fg, "start")
    s.text(xe + 25.0 * k + 16, ya - 113.0 * k, "6 ± 1 mm thick", 11, th.fg, "start")
    s.dim(xe, ya - r, xe, ya + r, "135 ± 5 mm", offset=-(r + 20), size=12)
    s.dim(
        xe - 25.0 * k,
        ya - 129.0 * k,
        xe + 25.0 * k,
        ya - 129.0 * k,
        "50 ± 1 mm",
        offset=-13,
        size=11,
    )

    # From the side: the end faces, the spacer and the hidden microphone.
    xc = 468.0
    xl, xr = body(xc, ya, k, sw=1.9)
    spacer(xc, ya, k, 38.5 * k, sw=1.6)
    stand(xc, ya, k, base, sw=1.6)
    s.line(xl - 16, ya, xr + 16, ya, th.muted, 0.9, dash="9,3,2,3")
    microphone(xr, ya, k)
    s.text(xc, 86, "from the side", 11, th.muted, italic=True)
    s.dim(xl, ya, xr, ya, "145 ± 1 mm", offset=r + 70, size=12)
    s.dim(
        xc - 38.5 * k,
        ya - 121.3 * k,
        xc + 38.5 * k,
        ya - 121.3 * k,
        "77 ± 1 mm",
        offset=-21,
        size=11,
    )
    # The spacer's reach, measured from the axis to its free end.
    s.dim(xc, ya, xc, ya - 123.0 * k, "123 ± 1 mm", offset=-(72.5 * k + 34), size=12)
    # The lean of an end face against the vertical through its centre.
    up = r + 44.0
    s.line(xr, ya + r + 6, xr, ya - up, th.muted, 0.9, dash="3,3")
    tan = math.tan(math.radians(4.5))
    s.line(xr + r * tan, ya - r, xr + up * tan, ya - up, th.fg, 1.0)
    s.text(xr + up * tan + 8, ya - up + 6, "4.5° ± 0.5°", 12, th.fg, "start")
    s.text(xr + up * tan + 8, ya - up + 21, "to the vertical", 11, th.muted, "start")
    s.line(xr + 3, ya - 2, xr + 20, ya - 16, th.primary, 1.0)
    s.text(xr + 23, ya - 18, "microphone", 11, th.primary, "start")

    # What the clauses ask of it.
    xt = 640.0
    y = 96.0
    heading(xt, y, "The cylinder", "5.1.2")
    y = item(
        xt,
        y + 19,
        "non-magnetic (aluminium alloy or",
        "brass, for example), axis horizontal",
    )
    y = item(
        xt,
        y,
        "microphone: pressure type, WS1P or",
        "WS2P of IEC 61094-4, on the axis, the",
        "centre of its diaphragm in the plane",
        "of one end face",
    )
    y = item(
        xt,
        y,
        "each end face marked with its two",
        "diameters and two or three circles,",
        "to place the earmuff",
    )
    y = item(xt, y, "on a resilient mounting, for a low", "enough noise floor")
    heading(xt, y + 8, "The spacer", "5.1.3")
    y = item(
        xt,
        y + 27,
        "holds the headband: 123 mm from",
        "the axis, its free end of 100 mm radius",
        "under a pad of 30 IRHD to 85 IRHD",
    )

    # ---------------- three readings at the same microphone -----------------
    y0 = 434.0
    s.line(24, y0 - 22, 876, y0 - 22, th.muted, 0.9, dash="2,5")
    s.text(
        24,
        y0 + 4,
        "Three readings at the same microphone",
        15,
        th.primary,
        "start",
        bold=True,
    )
    s.text(
        24 + s.text_width("Three readings at the same microphone", 15, bold=True) + 10,
        y0 + 4,
        "ISO 4869-3, 5.3 and 5.4",
        12,
        th.muted,
        "start",
    )
    k2 = 0.6
    ys = y0 + 122.0  # axis of the small fixtures
    r2 = 67.5 * k2
    base2 = ys + r2 + 26.0
    bar_w = 22.0
    floor = base2  # the bars stand on the line of the feet
    tall, occluded, cupped = 132.0, 78.0, 34.0
    columns = (24.0, 308.0, 592.0)

    def bar(x: float, height: float, colour: str) -> None:
        s.rect(x, floor - height, bar_w, height, colour, th.fg, sw=1.2)

    def carried(x0: float, x1: float, height: float, gap: tuple[float, float]) -> None:
        """The level of the reading before, carried across to compare with.

        The line breaks over the fixture drawn between the two bars, so it
        reads as a level and not as a part of the drawing it would cross.
        """
        y = floor - height
        s.line(x0, y, gap[0], y, th.muted, 0.9, dash="3,3")
        s.line(gap[1], y, x1, y, th.muted, 0.9, dash="3,3")

    # 1 - open
    xa = columns[0]
    s.text(xa, y0 + 32, "1 · Open", 13, th.fg, "start", bold=True)
    step(xa + 96, ys, k2, base2)
    bar(xa + 186, tall, th.primary)
    s.text(xa + 186 + bar_w / 2, floor + 16, "level", 11, th.muted)
    # 2 - occluded: the earmuff seated on both end faces
    xb = columns[1]
    s.text(xb, y0 + 32, "2 · Occluded", 13, th.fg, "start", bold=True)
    xf = xb + 96
    fl, fr = step(xf, ys, k2, base2)
    cup_h, cup_d = 104.0 * k2, 46.0 * k2
    for face, sign in ((fl, -1.0), (fr, 1.0)):
        x_out = face + sign * cup_d
        s.path(
            f"M {face:.1f} {ys - cup_h / 2:.1f} "
            f"Q {x_out:.1f} {ys - cup_h / 2:.1f} {x_out:.1f} {ys:.1f} "
            f"Q {x_out:.1f} {ys + cup_h / 2:.1f} {face:.1f} {ys + cup_h / 2:.1f} Z",
            fill=th.bg,
            stroke=th.secondary,
            sw=2.0,
        )
        s.line(face, ys - cup_h / 2, face, ys + cup_h / 2, th.secondary, 3.4)
    # The headband: over the pad, just touching it.
    crown = ys - 129.0 * k2 - 1.6
    rx_band = 72.5 * k2 + 0.62 * cup_d
    y_cup = ys - 0.36 * cup_h
    s.path(
        f"M {xf - rx_band:.1f} {y_cup:.1f} "
        f"A {rx_band:.1f} {y_cup - crown:.1f} 0 0 1 {xf + rx_band:.1f} {y_cup:.1f}",
        stroke=th.secondary,
        sw=2.4,
    )
    reach = 8.0  # the clear space each side of a drawing a carried line skips
    carried(
        xa + 186 + bar_w,
        xb + 186 + bar_w + 6,
        tall,
        (
            min(fl - cup_d, xf - rx_band) - reach,
            max(fr + cup_d, xf + rx_band) + reach,
        ),
    )
    bar(xb + 186, occluded, th.secondary)
    s.dim(
        xb + 186 + bar_w,
        floor - tall,
        xb + 186 + bar_w,
        floor - occluded,
        "",
        offset=12,
        size=11,
    )
    s.text(xb + 186 + bar_w / 2, floor + 16, "level", 11, th.muted)
    s.text(
        xb + 186 + bar_w + 17, floor - tall + 4, "insertion loss", 11, th.fg, "start"
    )
    # 3 - the isolation cup in the earmuff's place
    xd = columns[2]
    s.text(xd, y0 + 32, "3 · Isolation cup", 13, th.fg, "start", bold=True)
    xf = xd + 96
    fl, fr = step(xf, ys, k2, base2)
    cw, ch = 54.0 * k2, 50.0 * k2
    s.rect(fr, ys - ch / 2, cw, ch, th.bg, th.accent, sw=2.0)
    _hatch_rect(
        s, fr + 1, ys - 19.0 * k2, fr + 48.0 * k2, ys + 19.0 * k2, 5.0, th.accent
    )
    lean = r2 * math.tan(math.radians(4.5))
    carried(
        xb + 186 + bar_w,
        xd + 186 + bar_w + 6,
        occluded,
        (fl - lean - reach, fr + cw + reach),
    )
    bar(xd + 186, cupped, th.accent)
    s.dim(
        xd + 186 + bar_w,
        floor - occluded,
        xd + 186 + bar_w,
        floor - cupped,
        "",
        offset=12,
        size=11,
    )
    s.text(xd + 186 + bar_w / 2, floor + 16, "level", 11, th.muted)
    s.text(xd + 186 + bar_w + 17, floor - occluded + 4, "≥ 10 dB", 11, th.fg, "start")

    yt = floor + 42.0
    for x, lines in (
        (
            xa,
            (
                "the level at the microphone with",
                "nothing on the fixture  (5.4.2)",
            ),
        ),
        (
            xb,
            (
                "cushions centred on the end faces, the",
                "headband tightened until it just touches",
                "its support  (5.4.1); read after about 30 s",
                "in place  (5.4.2); at least three fittings",
                "(5.4.3)",
            ),
        ),
        (
            xd,
            (
                "the cup takes the earmuff's place and the",
                "reading falls at least 10 dB more  (5.3):",
                "the occluded level is the earmuff's, not",
                "the floor of the fixture or of the system",
            ),
        ),
    ):
        yy = yt
        for line in lines:
            s.text(x, yy, line, 11, th.fg, "start")
            yy += 15.0

    # ---------------- shared caption strip ----------------------------------
    y1 = yt + 5 * 15.0 + 2.0
    s.rect(24, y1, 852, 88, "none", th.fg, rx=10, sw=1.4, dash="6,5")
    formula = (
        "Insertion loss = open level − occluded level, in one-third-octave bands "
        "from at least 63 Hz to 8 kHz"
    )
    # The Spanish of this line runs a tenth longer than the English.
    size = s.fit_size([formula], (13, 12), 820.0, bold=True)
    s.text(450, y1 + 26, formula, size, th.fg, bold=True)
    s.text(
        450,
        y1 + 46,
        "5.3: the test signal at least 10 dB above the noise in every band and "
        "held within ± 1 dB; adjacent bands of the system within 5 dB",
        11,
        th.muted,
    )
    s.text(
        450,
        y1 + 62,
        "5.1.4: the fixture with the cup sealed on isolates by at least 50 dB "
        "from 63 Hz to 250 Hz, 65 dB from 315 Hz to 4 kHz and 55 dB above",
        11,
        th.muted,
    )
    s.text(
        450,
        y1 + 78,
        "5.2: in a random-incidence field, or in a plane progressive wave that "
        "meets the end faces at grazing incidence",
        11,
        th.muted,
    )


# ---------------------------------------------------------------------------
# ISO 4869-6: the active insertion loss, read in the ear, and its linearity
# ---------------------------------------------------------------------------


def _d_anr_insertion_loss(s: SVG, th: Theme) -> None:
    """The two readings of ISO 4869-6 in the wearer's ear, and the linearity run.

    Left, the same wearer twice: the earmuff with its circuit off and with
    it on, in no order, a microphone in each ear with the canal closed (5.4.1), in the
    random-incidence field of ISO 4869-1 (5.2). The drawing marks where the
    microphones are and nothing more of the technique: ISO 4869-6 leaves it
    to ISO 11904-1. Right, the check of 5.4.4 as a staircase without a
    scale: the noise outside rises in 5 dB steps to 110 dB at most and the
    level at the ear has to rise with it, within 1 dB a step. Its last step
    is drawn short, which is the saturation the check is there to find.
    """
    import math

    def heading(x: float, y: float, name: str, clause: str, size: int = 12) -> None:
        s.text(x, y, name, size, th.fg, "start", bold=True)
        s.text(
            x + s.text_width(name, size, bold=True) + 8,
            y,
            clause,
            11,
            th.muted,
            "start",
        )

    def item(x: float, y: float, *lines: str, mark: str = "") -> float:
        if mark == "reported":
            s.circle(x + 5, y - 4, 4.0, th.secondary)
        else:
            s.circle(x + 5, y - 4, 1.8, th.muted)
        for line in lines:
            s.text(x + 14, y, line, 11, th.fg, "start")
            y += 15.0
        return y + 3.0

    def wearer(hx: float, hy: float, *, active: bool) -> None:
        """A head from the front in the sound field, earmuff on, a microphone in each ear."""
        for deg in (-90.0, -142.0, -38.0, 148.0, 32.0):
            a = math.radians(deg)
            s.arrow(
                hx + 112 * math.cos(a),
                hy + 112 * math.sin(a),
                hx + 78 * math.cos(a),
                hy + 78 * math.sin(a),
                th.accent,
                1.3,
            )
        # Neck and shoulders, then the head over them.
        s.path(
            f"M {hx - 66} {hy + 94} Q {hx - 62} {hy + 60} {hx - 13} {hy + 56} "
            f"L {hx - 13} {hy + 36} M {hx + 13} {hy + 36} L {hx + 13} {hy + 56} "
            f"Q {hx + 62} {hy + 60} {hx + 66} {hy + 94}",
            stroke=th.fg,
            sw=1.7,
        )
        s.ellipse(hx, hy, 34, 42, th.bg, th.fg, 1.8)
        # The earmuff: headband and the two cups, filled when the circuit is on.
        s.path(
            f"M {hx - 45} {hy - 22} Q {hx - 44} {hy - 60} {hx} {hy - 60} "
            f"Q {hx + 44} {hy - 60} {hx + 45} {hy - 22}",
            stroke=th.secondary,
            sw=2.6,
        )
        fill = th.secondary if active else th.bg
        for side in (-1.0, 1.0):
            x0 = hx + side * 30 - (28 if side < 0 else 0)
            s.rect(x0, hy - 28, 28, 56, fill, th.secondary, rx=10, sw=2.2)
            s.circle(hx + side * 33, hy, 4.2, th.primary, th.bg, 1.4)

    # ---------------- the two readings in each ear --------------------------
    heading(24, 62, "Two readings in each ear", "ISO 4869-6, 5.4.1 and 5.4.3", 15)
    hy = 212.0
    h1, h2 = 142.0, 466.0
    mid = (h1 + h2) / 2
    s.text(h1, 92, "Passive mode, circuit off", 13, th.fg, bold=True)
    s.text(h2, 92, "Active mode, circuit on", 13, th.fg, bold=True)
    wearer(h1, hy, active=False)
    wearer(h2, hy, active=True)
    # 5.4.3 orders the two readings in neither sense: one follows the other.
    s.arrow(mid, hy + 34, mid - 44, hy + 34, th.muted, 1.4)
    s.arrow(mid, hy + 34, mid + 44, hy + 34, th.muted, 1.4)
    s.text(mid, hy - 20, "the fitting and the", 11, th.fg)
    s.text(mid, hy - 5, "microphones untouched,", 11, th.fg)
    s.text(mid, hy + 10, "as soon as possible", 11, th.fg)
    s.text(
        mid,
        hy + 118,
        "a microphone in each ear, the ear canal closed  (MIRE technique, ISO 11904-1)",
        11,
        th.primary,
    )
    s.text(
        mid,
        hy + 134,
        "in the random-incidence field of ISO 4869-1  (5.2)",
        11,
        th.accent,
    )

    yl = hy + 164.0
    xl = 28.0
    heading(xl, yl, "Active insertion loss", "5.4.1, 5.4.3")
    y = item(
        xl,
        yl + 19,
        "in each ear and band: the level in passive mode less the level in active mode",
    )
    y = item(
        xl,
        y,
        "broadband noise at an A-weighted level from 85 dB to 95 dB, read in",
        "one-third-octave bands from 50 Hz (or 100 Hz) to 10 kHz",
    )
    y = item(
        xl,
        y,
        "sixteen subjects, both ears: the subjects of the passive test of ISO 4869-1",
    )
    y = item(
        xl,
        y,
        "four pairs of earmuffs, each tested by four subjects  (5.1, 5.4.1)",
    )
    y_left = item(
        xl,
        y,
        "under the earmuff, each band at least 10 dB above its level with the",
        "noise off  (5.3.1)",
    )

    # ---------------- linear operation --------------------------------------
    xp = 606.0
    s.line(xp - 14, 50, xp - 14, y_left - 8, th.muted, 0.9, dash="2,5")
    heading(xp, 62, "Linear operation", "5.4.4", 15)
    x0, floor = xp + 16.0, 318.0
    tread, rise = 46.0, 23.0
    top = floor - 60.0 - 5 * rise
    s.line(x0, floor, x0 + 5 * tread + 14, floor, th.fg, 1.4)
    s.line(x0, floor, x0, top + 8, th.fg, 1.4)
    s.text(
        x0 + 2.5 * tread + 7,
        floor + 18,
        "noise outside, one step after another",
        11,
        th.muted,
    )
    s.text(x0 + 6, top + 6, "level", 11, th.muted, "start")

    def stairs(y_first: float, rises: tuple[float, ...], colour: str) -> list[float]:
        ys = [y_first]
        for r in rises:
            ys.append(ys[-1] - r)
        d = [f"M {x0 + 4:.1f} {ys[0]:.1f}"]
        for i, yy in enumerate(ys):
            d.append(f"L {x0 + 4 + i * tread:.1f} {yy:.1f}")
            d.append(f"L {x0 + 4 + (i + 1) * tread:.1f} {yy:.1f}")
        s.path(" ".join(d), stroke=colour, sw=2.2)
        return ys

    out = stairs(floor - 96.0, (rise, rise, rise, rise), th.fg)
    ear = stairs(floor - 22.0, (rise, rise, rise, 0.4 * rise), th.primary)
    xe = x0 + 4 + 4 * tread
    # The ceiling of the run, and where the ear would have been had it followed.
    s.line(
        x0 + 4, out[-1] - 9, x0 + 5 * tread + 8, out[-1] - 9, th.muted, 0.9, dash="5,4"
    )
    s.text(x0 + 10, out[-1] - 15, "110 dB at most", 11, th.muted, "start")
    s.line(xe, ear[3] - rise, xe + tread, ear[3] - rise, th.muted, 1.0, dash="3,3")
    s.path(
        f"M {xe:.1f} {ear[3]:.1f} L {xe:.1f} {ear[4]:.1f} L {xe + tread:.1f} {ear[4]:.1f}",
        stroke=th.secondary,
        sw=2.6,
    )
    s.circle(xe - tread / 2, out[3], 4.6, th.secondary)
    s.text(x0 + 10, out[0] + 16, "outside, A-weighted", 11, th.fg, "start")
    s.text(xe + tread, floor - 8, "at the ear", 11, th.primary, "end")
    s.text(xe + tread, ear[3] - rise - 8, "short: not linear", 11, th.secondary, "end")

    y = item(
        xp,
        yl + 19 - 12,
        "red noise, its maximum in the 125 Hz",
        "one-third-octave band  (5.3.2), circuit on",
    )
    y = item(
        xp,
        y,
        "outside: 5 dB steps up from the level of",
        "the insertion-loss readings",
    )
    y = item(
        xp,
        y,
        "each ear, 125 Hz octave band: 5 dB a",
        "step too, within ± 1 dB",
    )
    y_right = item(
        xp,
        y,
        "reported: the highest level outside that",
        "holds for every sample and subject",
        mark="reported",
    )

    # ---------------- shared caption strip ----------------------------------
    y1 = max(y_left, y_right) + 6.0
    s.rect(24, y1, 852, 70, "none", th.fg, rx=10, sw=1.4, dash="6,5")
    total = (
        "Total attenuation = passive attenuation (ISO 4869-1) + active insertion "
        "loss of the ear with the lower value"
    )
    size = s.fit_size([total], (13, 12), 820.0, bold=True)
    s.text(450, y1 + 26, total, size, th.fg, bold=True)
    s.text(
        450,
        y1 + 46,
        "5.5: subject by subject, the passive attenuation interpolated into the "
        "one-third-octave bands of the active one;",
        11,
        th.muted,
    )
    s.text(
        450,
        y1 + 62,
        "each octave the energy average of its three bands, and the sixteen "
        "results rated by ISO 4869-2 at 84 %",
        11,
        th.muted,
    )
