"""
โมดูลสร้างไฟล์ PDF เวชระเบียนเภสัชกรรมคลินิก (PharmaLog AI Clinical EMR PDF Generator)
ใช้ fpdf2 ร่วมกับแบบอักษรสมัยใหม่ไม่มีหัว IBM Plex Sans Thai คู่กับฟอนต์โค้ด JetBrains Mono
และชุดสี Soft Clinical Palette (Sky / Mint / Sun / Rose) เหมือนหน้าเว็บของเภสัชกร อ่านง่าย สบายตา
"""

import os
import re
import warnings
from datetime import datetime
from typing import Any, Dict, List, Optional

try:
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos
    FPDF_AVAILABLE = True
except ImportError:
    FPDF = object  # type: ignore
    XPos = None  # type: ignore
    YPos = None  # type: ignore
    FPDF_AVAILABLE = False

warnings.filterwarnings("ignore", category=UserWarning, module="fpdf")

# ตำแหน่งชุดฟอนต์
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(os.path.dirname(_SCRIPT_DIR))
_FONT_DIR = os.path.join(_PROJECT_ROOT, "fonts")

# ฟอนต์หลัก: IBM Plex Sans Thai (ไม่มีหัว / โมเดิร์น ลูปกลมคมชัด)
PLEX_REGULAR = os.path.join(_FONT_DIR, "IBMPlexSansThai-Regular.ttf")
PLEX_MEDIUM = os.path.join(_FONT_DIR, "IBMPlexSansThai-Medium.ttf")
PLEX_SEMIBOLD = os.path.join(_FONT_DIR, "IBMPlexSansThai-SemiBold.ttf")
PLEX_BOLD = os.path.join(_FONT_DIR, "IBMPlexSansThai-Bold.ttf")

# ฟอนต์โค้ด/รหัสอ้างอิง: JetBrains Mono (Monospace สำหรับ REF ID, เวลา, โมเดล, ตัวเลข)
MONO_REGULAR = os.path.join(_FONT_DIR, "JetBrainsMono-Regular.ttf")
MONO_MEDIUM = os.path.join(_FONT_DIR, "JetBrainsMono-Medium.ttf")
MONO_BOLD = os.path.join(_FONT_DIR, "JetBrainsMono-Bold.ttf")

# ฟอนต์สำรอง: Kanit และ Sarabun
KANIT_REGULAR = os.path.join(_FONT_DIR, "Kanit-Regular.ttf")
KANIT_BOLD = os.path.join(_FONT_DIR, "Kanit-Bold.ttf")
KANIT_ITALIC = os.path.join(_FONT_DIR, "Kanit-Italic.ttf")
KANIT_MEDIUM = os.path.join(_FONT_DIR, "Kanit-Medium.ttf")

SARABUN_REGULAR = os.path.join(_FONT_DIR, "Sarabun-Regular.ttf")
SARABUN_BOLD = os.path.join(_FONT_DIR, "Sarabun-Bold.ttf")
SARABUN_ITALIC = os.path.join(_FONT_DIR, "Sarabun-Italic.ttf")

# ความสูงส่วนลงนามท้ายเอกสาร (กันไม่ให้ตกลงไปอยู่หน้าใหม่ลำพัง)
SIGNATURE_BLOCK_H = 22.0

# ══════════════════════════════════════════════════════════════════════════════
#  ชุดสี UI เภสัชกร (Soft Clinical Web Palette จาก unified_app/assets/style.css)
# ══════════════════════════════════════════════════════════════════════════════
C_INK = (30, 49, 70)           # --ink: #1E3146 (ตัวอักษรหลัก)
C_INK_2 = (58, 76, 98)         # --grey-700: #3A4C62 (ตัวอักษรรอง)
C_MUTED = (122, 140, 163)      # --text-muted: #7A8CA3 (คำอธิบาย/ภาษาอังกฤษ)
C_LINE = (230, 238, 247)       # --line: #E6EEF7 (เส้นขอบการ์ดอ่อน)
C_SOFT_BG = (247, 250, 255)    # --bg-color: #F7FAFF (พื้นหลังฟ้าพาสเทลอ่อนมาก)
C_GREY_100 = (242, 246, 251)   # --grey-100: #F2F6FB

# Sky Blue (สีหลักของระบบ)
C_SKY_50 = (232, 243, 255)     # --sky-50: #E8F3FF
C_SKY_200 = (198, 224, 252)    # ขอบการ์ดสีฟ้าอ่อน
C_SKY_400 = (139, 198, 255)    # --sky: #8BC6FF (แถบคาดสีฟ้าอ่อน)
C_SKY_500 = (90, 168, 245)     # --sky-500: #5AA8F5
C_SKY_600 = (74, 143, 214)     # --sky-600: #4A8FD6

# Mint Green (สีเขียวมินต์อ่อน สำหรับความปลอดภัย/คำแนะนำเภสัชกร)
C_MINT_50 = (232, 253, 240)    # --mint-50: #E8FDF0
C_MINT_200 = (182, 238, 205)   # ขอบการ์ดสีมิ้นต์อ่อน
C_MINT_400 = (110, 219, 154)   # --mint: #6EDB9A (แถบคาดสีมิ้นต์อ่อน)
C_MINT_INK = (46, 138, 87)     # --mint-ink: #2E8A57

# Sunshine Amber (สีเหลืองพาสเทลอ่อน สำหรับข้อควรระวังยา)
C_SUN_50 = (255, 247, 214)     # --sun-50: #FFF7D6
C_SUN_200 = (248, 224, 148)    # ขอบการ์ดสีเหลืองอ่อน
C_SUN_400 = (255, 201, 61)     # --sun: #FFC93D
C_SUN_INK = (138, 106, 0)      # --sun-ink: #8A6A00

# Rose Soft (สีชมพูโรสอ่อน สำหรับแจ้งเตือนแพ้ยา)
C_ROSE_50 = (255, 233, 236)    # --rose-50: #FFE9EC
C_ROSE_200 = (248, 190, 200)   # ขอบการ์ดสีโรสอ่อน
C_ROSE_400 = (229, 83, 107)    # --red-500: #E5536B
C_ROSE_INK = (194, 65, 90)     # --rose-ink: #C2415A

_CHAR_MAP = str.maketrans({
    "\u2011": "-",  # non-breaking hyphen
    "\u2013": "-",  # en-dash
    "\u2014": "-",  # em-dash
    "\u2022": "-",  # bullet
    "\u202f": " ",  # narrow no-break space
    "\u00a0": " ",  # no-break space
    "\ufeff": "",   # zero-width no-break space (BOM)
    "\u200b": "",   # zero-width space
    "\u200e": "",   # LTR mark
    "\u200f": "",   # RTL mark
})


def _clean_text(s: Any) -> str:
    """ทำความสะอาดข้อความ แปลง list/dict เป็นบรรทัดที่อ่านง่าย และกรองอักขระพิเศษ Unicode"""
    if s is None:
        return "-"
    if isinstance(s, list):
        items = [str(x).translate(_CHAR_MAP).strip() for x in s if str(x).strip() and str(x).strip() != "-"]
        text = "\n".join(f"- {x}" if not x.startswith("-") else x for x in items)
    elif isinstance(s, dict):
        items = [f"- {k}: {v}" for k, v in s.items() if str(v).strip()]
        text = "\n".join(items).translate(_CHAR_MAP)
    else:
        text = str(s).translate(_CHAR_MAP).strip()
    return text if text else "-"


def _wrap_lines(pdf: "FPDF", width: float, line_h: float, text: str) -> List[str]:
    """คำนวณจำนวนบรรทัดจริงที่จะถูกตัดคำใน fpdf2 อย่างแม่นยำ"""
    cleaned = _clean_text(text)
    try:
        lines = pdf.multi_cell(width, line_h, cleaned, align="L", dry_run=True, output="LINES")
        if isinstance(lines, list) and lines:
            return [str(x) for x in lines]
    except Exception:
        pass
    est = max(1, int(len(cleaned) / max(1, (width * 0.42))) + cleaned.count("\n") + 1)
    return [cleaned] * est


class PharmaLogEMRPDF(FPDF):
    """FPDF คลาสสำหรับสร้างเอกสารเวชระเบียนคลินิก PharmaLog AI ด้วยฟอนต์ IBM Plex Sans Thai + JetBrains Mono"""

    def __init__(self, record_id: str = "", model_name: str = "") -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.record_id = record_id
        self.model_name = model_name

        # 1. ลงทะเบียนฟอนต์หลัก IBM Plex Sans Thai (ไม่มีหัว/โมเดิร์น)
        if os.path.exists(PLEX_REGULAR) and os.path.exists(PLEX_BOLD):
            self.font_family_name = "IBMPlexSansThai"
            self.add_font("IBMPlexSansThai", "", PLEX_REGULAR)
            self.add_font("IBMPlexSansThai", "B", PLEX_SEMIBOLD if os.path.exists(PLEX_SEMIBOLD) else PLEX_BOLD)
            self.add_font("IBMPlexSansThai", "I", PLEX_REGULAR)
            self.add_font("IBMPlexMedium", "", PLEX_MEDIUM if os.path.exists(PLEX_MEDIUM) else PLEX_REGULAR)
        elif os.path.exists(KANIT_REGULAR) and os.path.exists(KANIT_BOLD):
            self.font_family_name = "Kanit"
            self.add_font("Kanit", "", KANIT_REGULAR)
            self.add_font("Kanit", "B", KANIT_BOLD)
            self.add_font("Kanit", "I", KANIT_ITALIC if os.path.exists(KANIT_ITALIC) else KANIT_REGULAR)
            self.add_font("IBMPlexMedium", "", KANIT_MEDIUM if os.path.exists(KANIT_MEDIUM) else KANIT_REGULAR)
        else:
            self.font_family_name = "Sarabun"
            self.add_font("Sarabun", "", SARABUN_REGULAR)
            self.add_font("Sarabun", "B", SARABUN_BOLD)
            self.add_font("Sarabun", "I", SARABUN_ITALIC if os.path.exists(SARABUN_ITALIC) else SARABUN_REGULAR)
            self.add_font("IBMPlexMedium", "", SARABUN_REGULAR)

        # 2. ลงทะเบียนฟอนต์โค้ด JetBrains Mono (สำหรับ REF ID, เวลา, โมเดล, ตัวเลข)
        if os.path.exists(MONO_REGULAR) and os.path.exists(MONO_BOLD):
            self.mono_font_name = "JetBrainsMono"
            self.add_font("JetBrainsMono", "", MONO_REGULAR)
            self.add_font("JetBrainsMono", "B", MONO_MEDIUM if os.path.exists(MONO_MEDIUM) else MONO_BOLD)
        else:
            self.mono_font_name = self.font_family_name

        # Thai needs OpenType shaping so vowels/tone marks sit on the right consonant (requires uharfbuzz).
        try:
            import uharfbuzz  # noqa: F401
            self.set_text_shaping(True)
        except Exception:
            pass

        self.set_margins(left=14, top=13, right=14)
        self.set_auto_page_break(auto=True, margin=16)

    def header(self) -> None:
        """ส่วนหัวกระดาษสำหรับหน้าที่ 2 เป็นต้นไป"""
        if self.page_no() > 1:
            w_avail = self.w - self.l_margin - self.r_margin
            self.set_fill_color(*C_SKY_400)
            self.rect(self.l_margin, 10, w_avail, 0.8, style="F")
            self.set_y(12)
            self.set_font(self.font_family_name, "", 8)
            self.set_text_color(*C_MUTED)
            rec_str = self.record_id[:12].upper() if self.record_id else "-"
            self.cell(
                w_avail * 0.55,
                5,
                f"PharmaLog AI Clinical EMR  |  รหัสอ้างอิง: #{rec_str}",
                align="L",
            )
            self.set_font(self.mono_font_name, "", 7.5)
            self.cell(
                w_avail * 0.45,
                5,
                f"MODEL: {self.model_name[:42]}",
                align="R",
                new_x=XPos.LMARGIN,
                new_y=YPos.NEXT,
            )
            self.set_draw_color(*C_LINE)
            self.set_line_width(0.25)
            self.line(self.l_margin, self.get_y() + 0.5, self.w - self.r_margin, self.get_y() + 0.5)
            self.ln(4)

    def footer(self) -> None:
        """ส่วนท้ายกระดาษพร้อมเส้นคั่นและเลขหน้า"""
        self.set_y(-13)
        w_avail = self.w - self.l_margin - self.r_margin
        self.set_draw_color(*C_LINE)
        self.set_line_width(0.25)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(1.5)
        self.set_font(self.font_family_name, "", 7.8)
        self.set_text_color(*C_MUTED)
        self.cell(
            w_avail * 0.7,
            5,
            "เอกสารเวชระเบียนอิเล็กทรอนิกส์สร้างโดยระบบ PharmaLog AI (Clinical Pharmacy Documentation)",
            align="L",
        )
        self.cell(w_avail * 0.3, 5, f"หน้า {self.page_no()} / {{nb}}", align="R")


# เพื่อรักษาความเข้ากันได้ย้อนหลัง
PharmaTalkEMRPDF = PharmaLogEMRPDF


def _draw_section_header(
    pdf: PharmaLogEMRPDF,
    num_str: str,
    title_th: str,
    title_en: str,
    badge_bg: tuple = C_SKY_50,
    badge_fg: tuple = C_SKY_600,
) -> None:
    """วาดหัวข้อหมวดหมู่สไตล์เดียวกับ Section Header บนหน้าเว็บเภสัชกร (ป้ายสีพาสเทลอ่อน + ตัวเลขคมชัด)"""
    fname = pdf.font_family_name
    mname = pdf.mono_font_name
    w_avail = pdf.w - pdf.l_margin - pdf.r_margin

    if pdf.get_y() > pdf.h - 36:
        pdf.add_page()

    y0 = pdf.get_y()
    # ป้ายตัวเลขทรงโค้งมนสีอ่อน (เหมือน .sh-icon.sh-blue / .sh-teal ในเว็บ)
    badge_w = 6.8
    badge_h = 6.2
    pdf.set_fill_color(*badge_bg)
    pdf.set_draw_color(*C_LINE)
    pdf.set_line_width(0.2)
    pdf.rect(pdf.l_margin, y0 + 0.3, badge_w, badge_h, style="DF", round_corners=True, corner_radius=1.6)
    pdf.set_xy(pdf.l_margin, y0 + 0.5)
    pdf.set_font(mname, "B", 8.2)
    pdf.set_text_color(*badge_fg)
    pdf.cell(badge_w, badge_h - 0.4, num_str, align="C")

    # ชื่อหมวดหมู่ภาษาไทย
    pdf.set_xy(pdf.l_margin + badge_w + 2.6, y0 + 0.1)
    pdf.set_font(fname, "B", 10.2)
    pdf.set_text_color(*C_INK)
    pdf.cell(115, 6.4, title_th, align="L")

    # ชื่อหมวดหมู่ภาษาอังกฤษชิดขวาด้วยฟอนต์ Monospace อ่านง่าย
    pdf.set_xy(pdf.l_margin + w_avail - 75, y0 + 0.7)
    pdf.set_font(mname, "", 7.0)
    pdf.set_text_color(*C_MUTED)
    pdf.cell(75, 5.2, title_en, align="R")

    pdf.set_y(y0 + 7.4)
    pdf.set_draw_color(*C_LINE)
    pdf.set_line_width(0.25)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(2.2)


def generate_emr_pdf(
    emr_data: Dict[str, Any],
    model_name: str = "Typhoon ASR Realtime",
    record_id: str = "",
    dialogue_turns: Optional[List[Dict[str, str]]] = None,
) -> bytes:
    """
    สร้างไบต์ข้อมูลไฟล์ PDF เวชระเบียนคลินิกและบันทึกการบริบาลทางเภสัชกรรม
    ด้วยฟอนต์ IBM Plex Sans Thai + JetBrains Mono และโทนสีพาสเทลอ่อนเหมือนหน้าเว็บเภสัชกร
    """
    if not FPDF_AVAILABLE:
        return b""

    pdf = PharmaLogEMRPDF(record_id=record_id, model_name=model_name)
    fname = pdf.font_family_name
    mname = pdf.mono_font_name
    pdf.alias_nb_pages()
    pdf.add_page()
    w_avail = pdf.w - pdf.l_margin - pdf.r_margin  # 182 mm

    # ══════════════════════════════════════════════════════════════════════════
    #  ส่วนหัวเอกสาร (Banner Header Card — โทนสีอ่อนเหมือน Page Header ในเว็บ)
    # ══════════════════════════════════════════════════════════════════════════
    y_top = pdf.t_margin
    header_h = 20.5

    # พื้นหลังส่วนหัวสีฟ้าพาสเทลอ่อนมาก (#F7FAFF) + ขอบสีอ่อน (#E6EEF7)
    pdf.set_fill_color(*C_SOFT_BG)
    pdf.set_draw_color(*C_LINE)
    pdf.set_line_width(0.3)
    pdf.rect(pdf.l_margin, y_top, w_avail, header_h, style="DF", round_corners=True, corner_radius=2.5)

    # แถบสีพาสเทลคาดด้านบนสุดของการ์ดหัวกระดาษ (Sky / Mint / Sun เหมือน .card-accent-bar ในเว็บ)
    seg1 = w_avail * 0.50
    seg2 = w_avail * 0.30
    seg3 = w_avail * 0.20
    pdf.set_fill_color(*C_SKY_400)   # Soft Sky (#8BC6FF)
    pdf.rect(pdf.l_margin, y_top, seg1, 1.6, style="F")
    pdf.set_fill_color(*C_MINT_400)  # Soft Mint (#6EDB9A)
    pdf.rect(pdf.l_margin + seg1, y_top, seg2, 1.6, style="F")
    pdf.set_fill_color(*C_SUN_400)   # Soft Sun (#FFC93D)
    pdf.rect(pdf.l_margin + seg1 + seg2, y_top, seg3, 1.6, style="F")

    # ข้อความหัวกระดาษฝั่งซ้าย
    pdf.set_xy(pdf.l_margin + 4.5, y_top + 3.2)
    pdf.set_font(mname, "B", 7.2)
    pdf.set_text_color(*C_SKY_600)
    pdf.cell(115, 4, "PHARMALOG AI CLINICAL SYSTEM  |  OUTPATIENT PHARMACY CARE", align="L")

    pdf.set_xy(pdf.l_margin + 4.5, y_top + 7.5)
    pdf.set_font(fname, "B", 13.8)
    pdf.set_text_color(*C_INK)
    pdf.cell(125, 6.5, "บันทึกการบริบาลทางเภสัชกรรมและเวชระเบียนคลินิก", align="L")

    pdf.set_xy(pdf.l_margin + 4.5, y_top + 14.3)
    pdf.set_font(fname, "", 8.2)
    pdf.set_text_color(*C_MUTED)
    pdf.cell(125, 4.5, "Clinical Electronic Medical Record & Pharmaceutical Care Summary", align="L")

    # ป้ายขวาบน: ชั้นความลับ (Pill สีฟ้าอ่อน) + รหัสอ้างอิง (Monospace)
    badge_x = pdf.l_margin + w_avail - 52
    pdf.set_fill_color(*C_SKY_50)
    pdf.set_draw_color(*C_SKY_200)
    pdf.rect(badge_x, y_top + 3.8, 48, 5.8, style="DF", round_corners=True, corner_radius=1.8)
    pdf.set_xy(badge_x, y_top + 4.2)
    pdf.set_font(fname, "B", 7.4)
    pdf.set_text_color(*C_SKY_600)
    pdf.cell(48, 5, "เอกสารทางการแพทย์ (CONFIDENTIAL)", align="C")

    rec_short = (record_id[:12].upper() if record_id else "LOCAL-RECORD")
    pdf.set_xy(badge_x, y_top + 11.8)
    pdf.set_font(mname, "B", 7.8)
    pdf.set_text_color(*C_INK_2)
    pdf.cell(48, 4.5, f"REF #{rec_short}", align="R")

    pdf.set_y(y_top + header_h + 2.6)

    # ══════════════════════════════════════════════════════════════════════════
    #  ตารางข้อมูลเมทาดาตา 4 ช่อง (Metadata Grid — ค่าตัวเลข/รหัสใช้ฟอนต์ Monospace)
    # ══════════════════════════════════════════════════════════════════════════
    now_time = datetime.now().strftime("%d/%m/%Y %H:%M")
    now_str = f"{now_time} น."
    meta_h = 11.5
    y_meta = pdf.get_y()

    col_widths = [38.0, 34.0, 66.0, 44.0]
    meta_cols = [
        ("วันที่และเวลาบันทึก", now_time, True),
        ("รหัสเวชระเบียน", (record_id[:14] if record_id else "-"), True),
        ("โมเดลประมวลผล AI", _clean_text(model_name)[:36], True),
        ("แผนกการบริบาล", "เภสัชกรรมผู้ป่วยนอก (OPD)", False),
    ]

    pdf.set_fill_color(255, 255, 255)
    pdf.set_draw_color(*C_LINE)
    pdf.set_line_width(0.28)
    pdf.rect(pdf.l_margin, y_meta, w_avail, meta_h, style="DF", round_corners=True, corner_radius=2.0)

    curr_x = pdf.l_margin
    for i, ((k, v, is_mono), cw) in enumerate(zip(meta_cols, col_widths)):
        pdf.set_xy(curr_x + 3.0, y_meta + 1.4)
        pdf.set_font(fname, "", 7.2)
        pdf.set_text_color(*C_MUTED)
        pdf.cell(cw - 6.0, 3.6, k, align="L")

        pdf.set_xy(curr_x + 3.0, y_meta + 5.4)
        if is_mono:
            pdf.set_font(mname, "B", 7.8)
        else:
            pdf.set_font(fname, "B", 8.2)
        pdf.set_text_color(*C_INK)
        pdf.cell(cw - 6.0, 4.4, v, align="L")

        if i < len(col_widths) - 1:
            pdf.set_draw_color(*C_LINE)
            pdf.line(curr_x + cw, y_meta + 2.0, curr_x + cw, y_meta + meta_h - 2.0)
        curr_x += cw

    pdf.set_y(y_meta + meta_h + 3.0)

    # ══════════════════════════════════════════════════════════════════════════
    #  หมวดที่ 1: ข้อมูลความปลอดภัยและประวัติผู้ป่วย (Patient Safety & History)
    # ══════════════════════════════════════════════════════════════════════════
    _draw_section_header(
        pdf,
        "01",
        "ข้อมูลความปลอดภัยและประวัติผู้ป่วย",
        "PATIENT SAFETY & MEDICATION HISTORY",
        badge_bg=C_SKY_50,
        badge_fg=C_SKY_600,
    )

    allergy = _clean_text(emr_data.get("ประวัติการแพ้ยา", "-"))
    chronic = _clean_text(emr_data.get("โรคประจำตัว", "-"))
    prev_med = _clean_text(
        emr_data.get("ประวัติการใช้ยา") or emr_data.get("ประวัติการจ่ายยา") or "-"
    )

    is_allergy_free = (
        allergy == "-"
        or any(w in allergy for w in ("ปฏิเสธ", "ไม่มี", "ไม่แพ้", "ไม่เคยแพ้"))
    )
    is_allergic = not is_allergy_free

    # แถวที่ 1: ประวัติการแพ้ยา (ซ้าย 50%) + โรคประจำตัว (ขวา 50%)
    gap = 4.0
    half_w = (w_avail - gap) / 2.0
    line_h_card = 4.5

    allergy_display = f"ระวังแพ้ยา: {allergy}" if is_allergic else (
        "ปฏิเสธประวัติแพ้ยา / ไม่พบประวัติแพ้ยา" if allergy in ("-", "ไม่มี", "ปฏิเสธ", "ไม่แพ้") else allergy
    )
    chronic_display = (
        "ปฏิเสธโรคประจำตัว / ไม่ระบุโรคประจำตัว" if chronic in ("-", "ไม่มี", "ปฏิเสธ") else chronic
    )
    prev_med_display = "ไม่ระบุประวัติการใช้ยาก่อนหน้า" if prev_med == "-" else prev_med

    pdf.set_font(fname, "B" if is_allergic else "", 8.8)
    lines_allergy = _wrap_lines(pdf, half_w - 9.0, line_h_card, allergy_display)
    pdf.set_font(fname, "", 8.8)
    lines_chronic = _wrap_lines(pdf, half_w - 9.0, line_h_card, chronic_display)

    row1_lines = max(len(lines_allergy), len(lines_chronic), 1)
    row1_h = max(14.5, 7.8 + row1_lines * line_h_card)

    y_r1 = pdf.get_y()

    # การ์ดซ้าย: ประวัติการแพ้ยา (โทนสีพาสเทลอ่อน Rose-50 หรือ Mint-50)
    bx1 = pdf.l_margin
    if is_allergic:
        pdf.set_fill_color(*C_ROSE_50)
        pdf.set_draw_color(*C_ROSE_200)
        accent_c1 = C_ROSE_400
        label_c1 = C_ROSE_INK
        text_c1 = C_ROSE_INK
        status_tag1 = "แจ้งเตือนแพ้ยา"
    else:
        pdf.set_fill_color(*C_MINT_50)
        pdf.set_draw_color(*C_MINT_200)
        accent_c1 = C_MINT_400
        label_c1 = C_MINT_INK
        text_c1 = C_INK
        status_tag1 = "ปลอดภัย"

    pdf.rect(bx1, y_r1, half_w, row1_h, style="DF", round_corners=True, corner_radius=2.0)
    pdf.set_fill_color(*accent_c1)
    pdf.rect(bx1, y_r1, 2.2, row1_h, style="F")

    pdf.set_xy(bx1 + 5.0, y_r1 + 1.5)
    pdf.set_font(fname, "B", 7.8)
    pdf.set_text_color(*label_c1)
    pdf.cell(half_w - 28.0, 4.0, "ประวัติการแพ้ยา (DRUG ALLERGY)", align="L")

    pdf.set_xy(bx1 + half_w - 23.0, y_r1 + 1.5)
    pdf.set_font(fname, "B", 7.2)
    pdf.cell(20.0, 4.0, f"[{status_tag1}]", align="R")

    pdf.set_xy(bx1 + 5.0, y_r1 + 6.2)
    pdf.set_font(fname, "B" if is_allergic else "", 8.8)
    pdf.set_text_color(*text_c1)
    pdf.multi_cell(half_w - 8.5, line_h_card, allergy_display, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # การ์ดขวา: โรคประจำตัว (โทนสีฟ้าอ่อนพาสเทล Soft Sky)
    bx2 = pdf.l_margin + half_w + gap
    pdf.set_fill_color(*C_SOFT_BG)
    pdf.set_draw_color(*C_SKY_200)
    pdf.rect(bx2, y_r1, half_w, row1_h, style="DF", round_corners=True, corner_radius=2.0)
    pdf.set_fill_color(*C_SKY_400)
    pdf.rect(bx2, y_r1, 2.2, row1_h, style="F")

    pdf.set_xy(bx2 + 5.0, y_r1 + 1.5)
    pdf.set_font(fname, "B", 7.8)
    pdf.set_text_color(*C_SKY_600)
    pdf.cell(half_w - 8.5, 4.0, "โรคประจำตัว (UNDERLYING CONDITIONS)", align="L")

    pdf.set_xy(bx2 + 5.0, y_r1 + 6.2)
    pdf.set_font(fname, "", 8.8)
    pdf.set_text_color(*C_INK)
    pdf.multi_cell(half_w - 8.5, line_h_card, chronic_display, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_y(y_r1 + row1_h + 2.2)

    # แถวที่ 2 (เต็มความกว้าง): ประวัติการใช้ยา / ยาเดิม
    y_r2 = pdf.get_y()
    pdf.set_font(fname, "", 8.8)
    lines_prev = _wrap_lines(pdf, w_avail - 10.0, line_h_card, prev_med_display)
    row2_h = max(13.5, 7.6 + len(lines_prev) * line_h_card)

    pdf.set_fill_color(255, 255, 255)
    pdf.set_draw_color(*C_LINE)
    pdf.rect(pdf.l_margin, y_r2, w_avail, row2_h, style="DF", round_corners=True, corner_radius=2.0)
    pdf.set_fill_color(180, 196, 216)
    pdf.rect(pdf.l_margin, y_r2, 2.2, row2_h, style="F")

    pdf.set_xy(pdf.l_margin + 5.0, y_r2 + 1.5)
    pdf.set_font(fname, "B", 7.8)
    pdf.set_text_color(*C_INK_2)
    pdf.cell(w_avail - 10.0, 4.0, "ประวัติการใช้ยาและยาก่อนมาพบเภสัชกร (PAST MEDICATION HISTORY)", align="L")

    pdf.set_xy(pdf.l_margin + 5.0, y_r2 + 6.0)
    pdf.set_font(fname, "", 8.8)
    pdf.set_text_color(*C_INK)
    pdf.multi_cell(w_avail - 9.0, line_h_card, prev_med_display, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_y(y_r2 + row2_h + 3.0)

    # ══════════════════════════════════════════════════════════════════════════
    #  หมวดที่ 2: บันทึกทางการแพทย์และการประเมินอาการ (Clinical Assessment)
    # ══════════════════════════════════════════════════════════════════════════
    _draw_section_header(
        pdf,
        "02",
        "บันทึกทางการแพทย์และการประเมินอาการ",
        "CLINICAL ASSESSMENT & SOAP NOTE",
        badge_bg=C_SKY_50,
        badge_fg=C_SKY_600,
    )

    med_notes = _clean_text(
        emr_data.get("บันทึกทางการแพทย์") or emr_data.get("บันทึกการแพทย์") or "-"
    )
    line_h_body = 5.0
    pdf.set_font(fname, "", 9.0)
    lines_notes = _wrap_lines(pdf, w_avail - 11.0, line_h_body, med_notes)
    box_soap_h = max(17.5, 9.2 + len(lines_notes) * line_h_body)

    if pdf.get_y() + box_soap_h > pdf.h - 20:
        pdf.add_page()

    y_soap = pdf.get_y()
    pdf.set_fill_color(*C_SOFT_BG)
    pdf.set_draw_color(*C_SKY_200)
    pdf.rect(pdf.l_margin, y_soap, w_avail, box_soap_h, style="DF", round_corners=True, corner_radius=2.0)

    # แถบเน้นสีฟ้าพาสเทลด้านซ้าย
    pdf.set_fill_color(*C_SKY_400)
    pdf.rect(pdf.l_margin, y_soap, 2.5, box_soap_h, style="F")

    pdf.set_xy(pdf.l_margin + 5.5, y_soap + 2.0)
    pdf.set_font(fname, "B", 7.8)
    pdf.set_text_color(*C_SKY_600)
    pdf.cell(w_avail - 10.0, 4.2, "อาการสำคัญ ประวัติการเจ็บป่วยปัจจุบัน และการประเมินทางคลินิก", align="L")

    pdf.set_xy(pdf.l_margin + 5.5, y_soap + 6.8)
    pdf.set_font(fname, "", 9.0)
    pdf.set_text_color(*C_INK)
    pdf.multi_cell(w_avail - 10.0, line_h_body, med_notes, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_y(y_soap + box_soap_h + 3.4)

    # ══════════════════════════════════════════════════════════════════════════
    #  หมวดที่ 3: คำแนะนำจากเภสัชกรและรายการยาที่จ่าย (Plan & Dispensing)
    # ══════════════════════════════════════════════════════════════════════════
    _draw_section_header(
        pdf,
        "03",
        "คำแนะนำจากเภสัชกรและรายการยาที่จ่าย",
        "DISPENSING & PHARMACIST COUNSELING PLAN",
        badge_bg=C_MINT_50,
        badge_fg=C_MINT_INK,
    )

    rx_advice = _clean_text(
        emr_data.get("คำแนะนำจากเภสัชกร") or emr_data.get("คำแนะนำจากเภสัช") or "-"
    )
    pdf.set_font(fname, "", 9.0)
    lines_rx = _wrap_lines(pdf, w_avail - 11.0, line_h_body, rx_advice)
    box_rx_h = max(17.5, 9.2 + len(lines_rx) * line_h_body)

    if pdf.get_y() + box_rx_h > pdf.h - 20:
        pdf.add_page()

    y_rx = pdf.get_y()
    pdf.set_fill_color(*C_MINT_50)
    pdf.set_draw_color(*C_MINT_200)
    pdf.rect(pdf.l_margin, y_rx, w_avail, box_rx_h, style="DF", round_corners=True, corner_radius=2.0)

    # แถบเน้นสีมิ้นต์อ่อนด้านซ้าย
    pdf.set_fill_color(*C_MINT_400)
    pdf.rect(pdf.l_margin, y_rx, 2.5, box_rx_h, style="F")

    pdf.set_xy(pdf.l_margin + 5.5, y_rx + 2.0)
    pdf.set_font(fname, "B", 7.8)
    pdf.set_text_color(*C_MINT_INK)
    pdf.cell(w_avail - 10.0, 4.2, "แผนการรักษา ขนาดและวิธีใช้ยา รวมถึงคำแนะนำการปฏิบัติตัวของผู้ป่วย", align="L")

    pdf.set_xy(pdf.l_margin + 5.5, y_rx + 6.8)
    pdf.set_font(fname, "", 9.0)
    pdf.set_text_color(*C_INK)
    pdf.multi_cell(w_avail - 10.0, line_h_body, rx_advice, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_y(y_rx + box_rx_h + 2.6)

    # กล่องข้อควรระวังด้านความปลอดภัยของยา (ถ้ามีข้อมูล จะแสดงด้วยโทนสีเหลืองพาสเทลอ่อน --sun-50 เหมือนในเว็บ)
    safety_note = _clean_text(emr_data.get("ข้อควรระวังด้านความปลอดภัยของยา", "-"))
    if safety_note and safety_note != "-":
        pdf.set_font(fname, "", 8.6)
        lines_safe = _wrap_lines(pdf, w_avail - 11.0, 4.5, safety_note)
        box_safe_h = max(13.5, 7.6 + len(lines_safe) * 4.5)
        if pdf.get_y() + box_safe_h > pdf.h - 20:
            pdf.add_page()
        y_sf = pdf.get_y()
        pdf.set_fill_color(*C_SUN_50)
        pdf.set_draw_color(*C_SUN_200)
        pdf.rect(pdf.l_margin, y_sf, w_avail, box_safe_h, style="DF", round_corners=True, corner_radius=2.0)
        pdf.set_fill_color(*C_SUN_400)
        pdf.rect(pdf.l_margin, y_sf, 2.5, box_safe_h, style="F")

        pdf.set_xy(pdf.l_margin + 5.5, y_sf + 1.5)
        pdf.set_font(fname, "B", 7.6)
        pdf.set_text_color(*C_SUN_INK)
        pdf.cell(w_avail - 10.0, 4.0, "ข้อควรระวังด้านความปลอดภัยของยา (MEDICATION SAFETY ALERT)", align="L")

        pdf.set_xy(pdf.l_margin + 5.5, y_sf + 6.0)
        pdf.set_font(fname, "", 8.6)
        pdf.set_text_color(*C_INK)
        pdf.multi_cell(w_avail - 10.0, 4.5, safety_note, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_y(y_sf + box_safe_h + 3.0)
    else:
        pdf.ln(0.8)

    # ══════════════════════════════════════════════════════════════════════════
    #  หมวดที่ 4: บันทึกบทสนทนาการซักประวัติ (Consultation Transcript)
    # ══════════════════════════════════════════════════════════════════════════
    raw_conv = emr_data.get("บทสนทนาที่จัดเรียงแล้ว", "")
    turns: List[Dict[str, str]] = []
    if dialogue_turns and isinstance(dialogue_turns, list):
        turns = dialogue_turns
    elif raw_conv and str(raw_conv).strip() != "-":
        for line in str(raw_conv).split("\n"):
            line = line.strip()
            if not line:
                continue
            m_br = re.match(r"^\*{0,2}\[(เภสัชกร|เภสัช|ผู้ป่วย|คนไข้)\]\*{0,2}:?\s*(.*)$", line)
            if m_br:
                turns.append({"role": m_br.group(1).strip(), "text": m_br.group(2).strip()})
            elif ":" in line:
                r, txt = line.split(":", 1)
                turns.append({"role": r.strip().strip("[]* "), "text": txt.strip()})
            else:
                turns.append({"role": "-", "text": line})

    if turns:
        _draw_section_header(
            pdf,
            "04",
            "บันทึกบทสนทนาการซักประวัติ",
            "CONSULTATION DIALOGUE TRANSCRIPT",
            badge_bg=C_SKY_50,
            badge_fg=C_SKY_600,
        )

        tag_col_w = 24.0
        txt_col_w = w_avail - tag_col_w - 4.0
        line_h_chat = 4.6

        for idx, t in enumerate(turns):
            role = str(t.get("role") or t.get("speaker") or "").strip()
            raw_txt = str(t.get("text", "")).strip()
            raw_txt = re.sub(
                r"^(?:\*{0,2}\[(?:เภสัชกร|เภสัช|ผู้ป่วย|คนไข้)\]\*{0,2}:?|(?:เภสัชกร|เภสัช|ผู้ป่วย|คนไข้)\s*[:：])\s*",
                "",
                raw_txt,
            ).strip()
            text = _clean_text(raw_txt)
            if not text or text == "-":
                continue

            is_pharma = "เภสัช" in role
            pdf.set_font(fname, "", 8.6)
            wrapped = _wrap_lines(pdf, txt_col_w, line_h_chat, text)
            row_h = max(7.2, len(wrapped) * line_h_chat + 2.6)

            # กันพื้นที่สำหรับกล่องลงนามท้ายสุด เพื่อไม่ให้กล่องลงนามหลุดไปหน้าใหม่อยู่ลำพัง
            need = row_h + (SIGNATURE_BLOCK_H + 2.0 if idx == len(turns) - 1 else 0.0)
            if pdf.get_y() + need > pdf.h - 15:
                pdf.add_page()

            y_row = pdf.get_y()

            # สีพื้นหลังแถวบทสนทนา: เหมือนหน้าเว็บ emr.py (เภสัชกร = ฟ้าอ่อนพาสเทล, ผู้ป่วย = เทาอ่อน/ขาว)
            if is_pharma:
                pdf.set_fill_color(*C_SOFT_BG)
                pdf.set_draw_color(*C_LINE)
                badge_bg = C_SKY_50
                badge_fg = C_SKY_600
                role_label = "เภสัชกร"
            else:
                pdf.set_fill_color(255, 255, 255)
                pdf.set_draw_color(*C_LINE)
                badge_bg = C_GREY_100
                badge_fg = C_INK_2
                role_label = "ผู้ป่วย"

            pdf.rect(pdf.l_margin, y_row, w_avail, row_h, style="DF", round_corners=True, corner_radius=1.6)

            # ป้ายชื่อผู้พูด
            pdf.set_fill_color(*badge_bg)
            pdf.rect(pdf.l_margin + 2.0, y_row + 1.4, tag_col_w - 4.0, 4.5, style="F", round_corners=True, corner_radius=1.2)
            pdf.set_xy(pdf.l_margin + 2.0, y_row + 1.5)
            pdf.set_font(fname, "B", 7.6)
            pdf.set_text_color(*badge_fg)
            pdf.cell(tag_col_w - 4.0, 4.3, role_label, align="C")

            # ข้อความสนทนา
            pdf.set_xy(pdf.l_margin + tag_col_w + 1.5, y_row + 1.3)
            pdf.set_font(fname, "", 8.6)
            pdf.set_text_color(*C_INK)
            pdf.multi_cell(
                txt_col_w,
                line_h_chat,
                text,
                align="L",
                new_x=XPos.LMARGIN,
                new_y=YPos.NEXT,
            )

            pdf.set_y(y_row + row_h + 1.2)

        pdf.ln(1.0)

    # ══════════════════════════════════════════════════════════════════════════
    #  ส่วนลงนามรับรองเวชระเบียน (Pharmacist Signature & Verification Block)
    # ══════════════════════════════════════════════════════════════════════════
    sig_h = SIGNATURE_BLOCK_H
    if pdf.get_y() + sig_h > pdf.h - 15:
        pdf.add_page()

    pdf.ln(1.0)
    y_sig = pdf.get_y()
    sig_w = (w_avail - 4.0) / 2.0

    # กล่องซ้าย: เภสัชกรผู้ตรวจและรับรอง
    pdf.set_fill_color(*C_SOFT_BG)
    pdf.set_draw_color(*C_LINE)
    pdf.rect(pdf.l_margin, y_sig, sig_w, sig_h, style="DF", round_corners=True, corner_radius=2.0)

    pdf.set_xy(pdf.l_margin + 4.0, y_sig + 2.0)
    pdf.set_font(fname, "B", 7.8)
    pdf.set_text_color(*C_SKY_600)
    pdf.cell(sig_w - 8.0, 4.0, "สำหรับเภสัชกรผู้ปฏิบัติการ (PHARMACIST VERIFICATION)", align="L")

    pdf.set_xy(pdf.l_margin + 4.0, y_sig + 8.0)
    pdf.set_font(fname, "", 8.2)
    pdf.set_text_color(*C_INK_2)
    pdf.cell(sig_w - 8.0, 4.5, "ลงชื่อ: ............................................................................. เภสัชกร", align="L")

    pdf.set_xy(pdf.l_margin + 4.0, y_sig + 14.2)
    pdf.cell(sig_w - 8.0, 4.5, "วันที่ตรวจรับรอง: ............/............/....................", align="L")

    # กล่องขวา: ข้อมูลรับรองระบบอิเล็กทรอนิกส์
    bx_sig2 = pdf.l_margin + sig_w + 4.0
    pdf.set_fill_color(*C_SOFT_BG)
    pdf.set_draw_color(*C_LINE)
    pdf.rect(bx_sig2, y_sig, sig_w, sig_h, style="DF", round_corners=True, corner_radius=2.0)

    pdf.set_xy(bx_sig2 + 4.0, y_sig + 2.0)
    pdf.set_font(fname, "B", 7.8)
    pdf.set_text_color(*C_MINT_INK)
    pdf.cell(sig_w - 8.0, 4.0, "การรับรองเวชระเบียนอิเล็กทรอนิกส์ (SYSTEM ATTESTATION)", align="L")

    pdf.set_xy(bx_sig2 + 4.0, y_sig + 8.0)
    pdf.set_font(fname, "", 8.2)
    pdf.set_text_color(*C_INK_2)
    pdf.cell(sig_w - 8.0, 4.5, f"ประมวลผลด้วยโมเดล: {_clean_text(model_name)[:34]}", align="L")

    pdf.set_xy(bx_sig2 + 4.0, y_sig + 14.2)
    pdf.cell(sig_w - 8.0, 4.5, f"เวลาที่ออกเอกสาร: {now_str}  |  สถานะ: สมบูรณ์", align="L")

    return bytes(pdf.output())
