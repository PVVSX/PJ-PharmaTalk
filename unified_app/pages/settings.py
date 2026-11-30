# -*- coding: utf-8 -*-
"""Page 4 — Settings (ตั้งค่า)"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from unified_app.modules.emr_groq import check_credentials
from unified_app.modules.pharmacy_dict import add_custom_word, load_custom_dict, remove_custom_word
from unified_app.modules.task_api import get_core_health, set_role_rules

# ══════════════════════════════════════════════════════════════════════════════
#  PAGE CONTENT
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<div class="page-header">
  <span class="material-symbols-rounded page-header-icon">settings</span>
  <div>
    <h2 class="page-title">ตั้งค่าระบบ</h2>
    <p class="page-subtitle">System Settings & API Configuration</p>
  </div>
</div>
""", unsafe_allow_html=True)

t4L, t4R = st.columns([1, 1], gap="large")

# ── LEFT: Settings ──
with t4L:
    with st.container(border=True):
        st.markdown("""
        <div class="card-accent-bar accent-amber"></div>
        <div class="section-header">
           <div class="sh-icon sh-grey"><span class="material-symbols-rounded">key</span></div>
          <span class="section-title">ตั้งค่า Groq API</span>
          <span class="section-sub">สำหรับวิเคราะห์ EMR</span>
        </div>""", unsafe_allow_html=True)
        
        api_ok, _ = check_credentials()
        if api_ok:
            st.success("Groq API พร้อมใช้งานแล้ว", icon=":material/check_circle:")
        else:
            st.warning("ยังไม่ได้ตั้งค่า Groq API Key กรุณาตั้งค่าให้เรียบร้อยก่อนใช้งานฟังก์ชันสกัด EMR", icon=":material/info:")

        st.caption("หมายเหตุ: API Key ถูกอ่านจาก environment/config ของระบบ ไม่ควรเก็บไว้ในโค้ดหรือไฟล์โปรเจกต์")

    # ── Pharmacy dictionary: add a correction the shop keeps running into ──
    with st.container(border=True):
        st.markdown("""
        <div class="card-accent-bar accent-teal"></div>
        <div class="section-header">
          <div class="sh-icon sh-teal"><span class="material-symbols-rounded">menu_book</span></div>
          <span class="section-title">พจนานุกรมยาเพิ่มเติม</span>
          <span class="section-sub">แก้คำที่ระบบถอดเสียงผิดบ่อย</span>
        </div>""", unsafe_allow_html=True)

        custom = load_custom_dict()
        # st.rerun() below wipes any message written before it, so carry it across the rerun.
        flash = st.session_state.pop("dict_flash", None)
        if flash:
            st.success(flash, icon=":material/check_circle:")
        with st.form("add_word_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                wrong = st.text_input("คำที่ถอดได้ (ผิด)", placeholder="เช่น เด็กโตกด")
            with c2:
                right = st.text_input("คำที่ถูกต้อง", placeholder="เช่น Dextromethorphan")
            add = st.form_submit_button("เพิ่มคำลงพจนานุกรม", icon=":material/add_circle:",
                                        type="primary", use_container_width=True)
        if add:
            w, r = wrong.strip(), right.strip()
            if not w or not r:
                st.warning("กรอกให้ครบทั้งสองช่อง")
            elif w == r:
                st.warning("คำผิดกับคำถูกต้องเหมือนกัน ไม่ต้องเพิ่ม")
            else:
                try:
                    add_custom_word(w, r)
                    # correct_transcript() re-reads the file on every run, so Core API picks this
                    # up on the next recording without a restart.
                    st.session_state["dict_flash"] = f"เพิ่มแล้ว: {w} → {r} (มีผลกับงานถัดไปทันที)"
                    st.rerun()
                except Exception as exc:
                    st.error(f"เพิ่มคำไม่สำเร็จ: {exc}")

        if custom:
            st.caption(f"คำที่เพิ่มไว้แล้ว {len(custom)} คำ")
            for w, r in list(custom.items()):
                col_a, col_b = st.columns([5, 1])
                with col_a:
                    st.markdown(f"<div style='padding:4px 0;'><code>{w}</code> → <code>{r}</code></div>",
                                unsafe_allow_html=True)
                with col_b:
                    if st.button("ลบ", key=f"rm_{w}", use_container_width=True):
                        remove_custom_word(w)
                        st.rerun()
        else:
            st.caption("ยังไม่มีคำที่เพิ่มเอง — พจนานุกรมหลัก 136 คู่คำยังทำงานตามปกติ")


# ── RIGHT: System Diagnostics ──
with t4R:
    with st.container(border=True):
        st.markdown("""
        <div class="card-accent-bar accent-teal"></div>
        <div class="section-header">
          <div class="sh-icon sh-teal"><span class="material-symbols-rounded">monitor_heart</span></div>
          <span class="section-title">สถานะระบบ (Diagnostics)</span>
        </div>""", unsafe_allow_html=True)
        
        # Check Browser Audio Recorder Component
        st.markdown("""
        <div style="display:flex; justify-content:space-between; padding:10px 0; border-bottom:1px solid var(--grey-200);">
          <span style="font-weight:500;">ระบบอัดเสียง (Browser Audio Recorder)</span>
          <span class="status-pill pill-ok"><span class="status-dot dot-green"></span>พร้อมใช้งาน</span>
        </div>
        """, unsafe_allow_html=True)

        # Check ASR (from Core API)
        try:
            core_health = get_core_health()
            model_ok = bool(core_health.get("asr_loaded"))
            asr_avail = bool(core_health.get("asr_available"))
        except Exception:
            model_ok = False
            asr_avail = False
            
        st.markdown(f"""
        <div style="display:flex; justify-content:space-between; padding:10px 0; border-bottom:1px solid var(--grey-200);">
          <span style="font-weight:500;">โมเดลถอดเสียง (Typhoon ASR)</span>
          {
            '<span class="status-pill pill-ok"><span class="status-dot dot-green"></span>พร้อมใช้งาน (Core API)</span>' if model_ok
            else ('<span class="status-pill pill-warn"><span class="status-dot dot-amber"></span>กำลังโหลด / ไม่พร้อม</span>' if asr_avail else '<span class="status-pill pill-err"><span class="status-dot dot-red"></span>ไม่สามารถเชื่อมต่อ API ได้</span>')
          }
        </div>
        """, unsafe_allow_html=True)
        
        _h = core_health if 'core_health' in locals() and isinstance(core_health, dict) else {}
        if not _h:
            try:
                _h = get_core_health()
            except Exception:
                _h = {}
        _st_info = _h.get("audio_storage") or {}
        if _st_info.get("enabled"):
            _storage_label = f"พร้อมใช้งาน ({_st_info.get('bucket') or 'S3'})"
        elif _st_info.get("disabled"):
            _storage_label = "ปิดอยู่ (PHARMALOG_DISABLE_STORAGE=1)"
        else:
            _storage_label = "ยังตั้งค่าไม่ครบ"
        _rows = [
            ("โมเดลถอดเสียงที่ใช้", f"{_h.get('stt_model', '-')} ({_h.get('stt_engine', '-')}, {_h.get('stt_device', '-')})"),
            ("ระบบสำรองไฟล์เสียง (S3 Storage)", _storage_label),
        ]
        for _k, _v in _rows:
            st.markdown(f"""
        <div style="display:flex; justify-content:space-between; padding:10px 0; border-bottom:1px solid var(--grey-200);">
          <span style="font-weight:500;">{_k}</span><span>{_v}</span>
        </div>""", unsafe_allow_html=True)
        if _h.get("stt_error"):
            st.error(f"โหลดโมเดลถอดเสียงไม่สำเร็จ: {_h['stt_error']}")

        # ── Speaker-role rule pass: on by default, switchable so the two modes can be compared ──
        if _h:
            st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
            cur = bool(_h.get("role_rules"))
            want = st.toggle("กฎช่วยแยกบทบาทผู้พูด (rule-based)", value=cur,
                             key="role_rules_toggle",
                             help="ชั้นตรวจทานซ้ำหลังโมเดลภาษาแบ่งบทบาทแล้ว เช่น ประโยคบอกขนาดยา"
                                  "และวิธีใช้ต้องเป็นของเภสัชกร · มีผลกับงานถัดไป ไม่ย้อนแก้งานเดิม")
            if want != cur:
                try:
                    res = set_role_rules(want)
                    st.session_state["dict_flash_right"] = (
                        f"{'เปิด' if res.get('role_rules') else 'ปิด'}กฎแยกบทบาทผู้พูดแล้ว")
                    st.rerun()
                except Exception as exc:
                    st.error(f"เปลี่ยนค่าไม่สำเร็จ: {exc}")
            msg = st.session_state.pop("dict_flash_right", None)
            if msg:
                st.success(msg, icon=":material/check_circle:")
            st.caption("ปิดแล้วความถูกต้องของบทบาทลดลงประมาณ 13 จุด (วัดจาก 8 ไฟล์) "
                       "สวิตช์นี้มีไว้สาธิตความต่าง ค่าที่แนะนำคือเปิด")

        # Check API
        api_ok, api_msg = check_credentials()
        st.markdown(f"""
        <div style="display:flex; justify-content:space-between; padding:10px 0;">
          <span style="font-weight:500;">Groq API</span>
          {
            '<span class="status-pill pill-ok"><span class="status-dot dot-green"></span>ตั้งค่าแล้ว</span>' if api_ok
            else '<span class="status-pill pill-warn"><span class="status-dot dot-amber"></span>ยังไม่ได้ตั้งค่า</span>'
          }
        </div>
        """, unsafe_allow_html=True)
        
        if not api_ok and api_msg:
            st.info(api_msg, icon=":material/info:")

        st.markdown("<br>", unsafe_allow_html=True)
        
        if st.button("ตรวจสอบระบบใหม่ (Refresh)", icon=":material/refresh:", use_container_width=True):
            st.rerun()
