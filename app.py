import streamlit as st
import pandas as pd
import numpy as np
import requests
import json
import os
import io
from google import genai
from google.genai import types

# Cấu hình trang Streamlit
st.set_page_config(
    page_title="TechRecruit AI - Sơ Loại Ứng Viên",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS để tạo giao diện hiện đại, sang trọng
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    /* Title styling */
    .main-title {
        font-size: 2.8rem;
        font-weight: 700;
        background: linear-gradient(135deg, #6C63FF 0%, #3F3D56 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.5rem;
    }
    
    .subtitle {
        font-size: 1.1rem;
        color: #6c757d;
        margin-bottom: 2rem;
    }
    
    /* Card styling cho KPI */
    .kpi-container {
        display: flex;
        gap: 1.5rem;
        margin-bottom: 2rem;
    }
    
    .kpi-card {
        flex: 1;
        background: rgba(255, 255, 255, 0.65);
        backdrop-filter: blur(10px);
        border-radius: 16px;
        padding: 24px;
        border: 1px solid rgba(225, 225, 225, 0.5);
        box-shadow: 0 8px 24px 0 rgba(31, 38, 135, 0.05);
        text-align: center;
        transition: all 0.3s ease;
    }
    
    .kpi-card:hover {
        transform: translateY(-4px);
        box-shadow: 0 12px 30px 0 rgba(31, 38, 135, 0.1);
    }
    
    .kpi-title {
        font-size: 0.9rem;
        color: #7d8597;
        text-transform: uppercase;
        font-weight: 600;
        margin-bottom: 8px;
        letter-spacing: 0.8px;
    }
    
    .kpi-value-total {
        font-size: 2.2rem;
        font-weight: 700;
        color: #4361EE;
    }
    
    .kpi-value-approve {
        font-size: 2.2rem;
        font-weight: 700;
        color: #2EC4B6;
    }
    
    .kpi-value-reject {
        font-size: 2.2rem;
        font-weight: 700;
        color: #E63946;
    }
</style>
""", unsafe_allow_html=True)

# Khởi tạo session state
if "df_candidates" not in st.session_state:
    st.session_state.df_candidates = None
if "api_key" not in st.session_state:
    st.session_state.api_key = os.environ.get("GEMINI_API_KEY", "")
if "sheet_url" not in st.session_state:
    st.session_state.sheet_url = "https://docs.google.com/spreadsheets/d/1SxBqRyYK67aiX_zkhqDf0aBt7Z4sgSnU6FXt554MAHM/edit?gid=241709816#gid=241709816"
if "apps_script_url" not in st.session_state:
    st.session_state.apps_script_url = ""

# Sidebar cấu hình
st.sidebar.image("https://img.icons8.com/color/96/artificial-intelligence.png", width=80)
st.sidebar.markdown("### **TechRecruit AI Config**")

# Input API Key
st.session_state.api_key = st.sidebar.text_input(
    "Gemini API Key", 
    value=st.session_state.api_key, 
    type="password",
    help="Nhập Gemini API Key của bạn để sử dụng mô hình 2.0 Flash."
)

# Input Google Sheet URL
st.session_state.sheet_url = st.sidebar.text_input(
    "Google Sheet URL", 
    value=st.session_state.sheet_url
)

# Input Apps Script URL
st.session_state.apps_script_url = st.sidebar.text_input(
    "Apps Script Web App URL (Tùy chọn)", 
    value=st.session_state.apps_script_url,
    placeholder="https://script.google.com/macros/s/.../exec",
    help="Dán URL triển khai Web App từ Apps Script để ghi đè dữ liệu trực tuyến."
)

# Hàm phân tích Google Sheet URL để lấy ID và gid
def parse_google_sheet_url(url):
    import re
    sheet_id = None
    gid = "0"
    
    id_match = re.search(r"/d/([a-zA-Z0-9-_]+)", url)
    if id_match:
        sheet_id = id_match.group(1)
        
    gid_match = re.search(r"gid=([0-9]+)", url)
    if gid_match:
        gid = gid_match.group(1)
        
    return sheet_id, gid

# Hàm tải dữ liệu từ Google Sheet công khai
def load_data():
    sheet_id, gid = parse_google_sheet_url(st.session_state.sheet_url)
    
    if not sheet_id:
        st.warning("Không thể phân tích URL Google Sheet. Đang chuyển sang sử dụng dữ liệu cục bộ...")
        return load_local_fallback()
        
    # Thử tải từ link gviz công khai
    gviz_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&gid={gid}"
    try:
        response = requests.get(gviz_url, timeout=10)
        if response.status_code == 200:
            df = pd.read_csv(io.StringIO(response.text))
            st.success("Tải dữ liệu trực tuyến thành công từ Google Sheets!")
            return df
        else:
            st.warning(f"Không thể tải trực tuyến (Mã lỗi HTTP: {response.status_code}). Đang dùng dữ liệu cục bộ...")
            return load_local_fallback()
    except Exception as e:
        st.warning(f"Lỗi kết nối khi tải trực tuyến: {str(e)}. Đang chuyển sang sử dụng dữ liệu cục bộ...")
        return load_local_fallback()

# Hàm tải dữ liệu Excel local làm fallback
def load_local_fallback():
    local_file = "du_lieu_gia_dinh_buoi_7.xlsx"
    if os.path.exists(local_file):
        try:
            df = pd.read_excel(local_file, sheet_name="Ung_Vien_Cong_Nghe")
            st.info("Đã tải dữ liệu thành công từ file Excel cục bộ!")
            return df
        except Exception as e:
            st.error(f"Không thể đọc file Excel cục bộ: {str(e)}")
            return None
    else:
        st.error(f"Không tìm thấy file Excel cục bộ '{local_file}' để fallback!")
        return None

# Hàm chấm điểm ứng viên bằng Gemini 2.0 Flash
def evaluate_candidates(df):
    if not st.session_state.api_key:
        st.error("Vui lòng cấu hình Gemini API Key trong Sidebar để bắt đầu chấm điểm!")
        return None
        
    candidates_list = []
    for idx, row in df.iterrows():
        candidates_list.append({
            "Ma_UV": str(row.get("Ma_UV", "")),
            "Ho_Ten": str(row.get("Ho_Ten", "")),
            "Kinh_Nghiem": int(row.get("Kinh_Nghiem", 0)) if pd.notna(row.get("Kinh_Nghiem")) else 0,
            "Ky_Nang": str(row.get("Ky_Nang", "")),
            "Gioi_Thieu": str(row.get("Gioi_Thieu", ""))
        })
        
    st.info("Đang gọi AI Agent chấm điểm CV bằng Gemini 2.0 Flash... Vui lòng đợi trong giây lát.")
    
    # Đọc tiêu chí lọc CV
    criteria = ""
    if os.path.exists("tieu_chi_loc_cv.txt"):
        with open("tieu_chi_loc_cv.txt", "r", encoding="utf-8") as f:
            criteria = f.read()
    else:
        criteria = """
        - Điểm khởi điểm: 0 điểm.
        - Kinh nghiệm làm việc từ 3 năm trở lên: Cộng 40 điểm.
        - Có kỹ năng lập trình Python hoặc React: Cộng 30 điểm.
        - Có phần giới thiệu bản thân rõ ràng, mạch lạc: Cộng 30 điểm.
        - Đề xuất kết quả:
          * Từ 70 điểm trở lên: Đề xuất "Duyệt" (Đủ tiêu chuẩn vào vòng phỏng vấn).
          * Dưới 70 điểm: Đề xuất "Loại" (Không phù hợp).
        """
        
    prompt = f"""
    Bạn là một chuyên gia tuyển dụng TechRecruit AI. Hãy đánh giá danh sách ứng viên công nghệ thông tin dưới đây dựa trên các tiêu chí chấm điểm sau:
    
    Tiêu chí chấm điểm:
    {criteria}
    
    Danh sách ứng viên (JSON):
    {json.dumps(candidates_list, ensure_ascii=False, indent=2)}
    
    Hãy chấm điểm chi tiết và giải thích lý do cụ thể cho từng tiêu chí trên. 
    Trả về kết quả dưới dạng một danh sách JSON duy nhất chứa kết quả đánh giá cho từng ứng viên với cấu trúc:
    [
      {{
        "Ma_UV": "<Mã ứng viên>",
        "Diem_AI": <số nguyên từ 0 đến 100>,
        "Ly_Do_AI": "<giải thích cụ thể, ví dụ: +0đ kinh nghiệm (2 năm < 3 năm); +30đ kỹ năng (có React); +30đ giới thiệu mạch lạc. Tổng 60đ.>",
        "De_Xuat_AI": "<'Duyệt' hoặc 'Loại'>"
      }},
      ...
    ]
    Đảm bảo định dạng JSON hợp lệ, không bao gồm ký tự Markdown ```json hay text giải thích ngoài JSON.
    """
    
    try:
        client = genai.Client(api_key=st.session_state.api_key)
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1
            )
        )
        
        evals = json.loads(response.text)
        eval_dict = {item["Ma_UV"]: item for item in evals}
        
        # Cập nhật DataFrame
        df_new = df.copy()
        
        # Tạo cột mới nếu chưa có
        for col in ["Diem_AI", "Ly_Do_AI", "De_Xuat_AI", "Trang_Thai_Duyet"]:
            if col not in df_new.columns:
                df_new[col] = None
                
        for idx, row in df_new.iterrows():
            ma_uv = str(row["Ma_UV"])
            if ma_uv in eval_dict:
                df_new.at[idx, "Diem_AI"] = eval_dict[ma_uv]["Diem_AI"]
                df_new.at[idx, "Ly_Do_AI"] = eval_dict[ma_uv]["Ly_Do_AI"]
                df_new.at[idx, "De_Xuat_AI"] = eval_dict[ma_uv]["De_Xuat_AI"]
                # Gán trạng thái duyệt ban đầu dựa trên đề xuất AI
                df_new.at[idx, "Trang_Thai_Duyet"] = "Đồng ý phỏng vấn" if eval_dict[ma_uv]["De_Xuat_AI"] == "Duyệt" else "Từ chối"
                
        st.success("AI Agent hoàn tất chấm điểm ứng viên thành công!")
        return df_new
    except Exception as e:
        st.error(f"Lỗi trong quá trình AI chấm điểm: {str(e)}")
        return None

# Tiêu đề giao diện chính
st.markdown('<h1 class="main-title">💼 TechRecruit AI Agent</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Hệ thống sơ loại ứng viên tự động kết nối Google Sheets & chấm điểm bằng Gemini 2.0 Flash</p>', unsafe_allow_html=True)

# Nút tải/Reload dữ liệu
col_load, col_run = st.columns([1, 4])
with col_load:
    if st.button("🔄 Tải lại dữ liệu Sheets", use_container_width=True):
        st.session_state.df_candidates = load_data()
with col_run:
    if st.session_state.df_candidates is not None:
        if st.button("🤖 Chạy AI Agent Chấm Điểm CV", type="primary", use_container_width=True):
            df_evaluated = evaluate_candidates(st.session_state.df_candidates)
            if df_evaluated is not None:
                st.session_state.df_candidates = df_evaluated

# Load dữ liệu mặc định lần đầu chạy app
if st.session_state.df_candidates is None:
    st.session_state.df_candidates = load_data()

# Giao diện chính sau khi load dữ liệu thành công
if st.session_state.df_candidates is not None:
    df = st.session_state.df_candidates
    
    # Kiểm tra xem đã chấm điểm AI chưa
    has_ai_cols = "Diem_AI" in df.columns
    
    # 3 Chỉ số đo lường KPI (chỉ tính toán khi đã chấm điểm AI)
    if has_ai_cols:
        total_cv = len(df)
        approved_cv = len(df[df["Trang_Thai_Duyet"] == "Đồng ý phỏng vấn"])
        rejected_cv = len(df[df["Trang_Thai_Duyet"] == "Từ chối"])
        pending_cv = len(df[df["Trang_Thai_Duyet"] == "Chờ xem xét"])
        
        st.markdown(f"""
        <div class="kpi-container">
            <div class="kpi-card">
                <div class="kpi-title">Tổng hồ sơ ứng tuyển</div>
                <div class="kpi-value-total">{total_cv}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-title">Đồng ý phỏng vấn</div>
                <div class="kpi-value-approve">{approved_cv}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-title">Từ chối ứng tuyển</div>
                <div class="kpi-value-reject">{rejected_cv}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    # Tạo tab giao diện
    tab_sheet, tab_guide = st.tabs(["📝 Bảng Checkpoint Trạng Thái", "📖 Hướng Dẫn Thiết Lập Google Sheet"])
    
    with tab_sheet:
        st.markdown("### **Danh sách ứng tuyển**")
        st.info("💡 Bạn có thể sửa trực tiếp trạng thái duyệt tại cột **Trang_Thai_Duyet** bên dưới bảng.")
        
        # Định cấu hình data_editor cho các cột
        column_config = {
            "Ma_UV": st.column_config.TextColumn("Mã UV", disabled=True),
            "Ho_Ten": st.column_config.TextColumn("Họ tên", disabled=True),
            "Kinh_Nghiem": st.column_config.NumberColumn("Kinh nghiệm", disabled=True),
            "Ky_Nang": st.column_config.TextColumn("Kỹ năng", disabled=True),
            "Gioi_Thieu": st.column_config.TextColumn("Giới thiệu", disabled=True),
        }
        
        if has_ai_cols:
            column_config.update({
                "Diem_AI": st.column_config.NumberColumn("Điểm AI", disabled=True, format="%d"),
                "Ly_Do_AI": st.column_config.TextColumn("Lý do chấm điểm", disabled=True),
                "De_Xuat_AI": st.column_config.TextColumn("Đề xuất AI", disabled=True),
                "Trang_Thai_Duyet": st.column_config.SelectboxColumn(
                    "Trang_Thai_Duyet",
                    help="Chọn trạng thái duyệt tuyển dụng",
                    options=["Đồng ý phỏng vấn", "Từ chối", "Chờ xem xét"],
                    required=True
                )
            })
            
        # Hiển thị data editor để cho phép sửa trực tiếp cột Trang_Thai_Duyet
        edited_df = st.data_editor(
            df,
            column_config=column_config,
            use_container_width=True,
            hide_index=True
        )
        
        # Cập nhật session state khi người dùng chỉnh sửa trạng thái duyệt
        if not edited_df.equals(df):
            st.session_state.df_candidates = edited_df
            st.rerun()
            
        # Nút bấm hành động lưu / xuất kết quả
        st.markdown("---")
        col_write_sheet, col_write_local, col_download = st.columns(3)
        
        with col_write_sheet:
            # 1. Cập nhật trực tuyến qua Apps Script (Không cần Google Cloud)
            if st.button("☁️ Cập nhật trực tuyến Google Sheets", type="primary", use_container_width=True):
                if not st.session_state.apps_script_url:
                    st.error("Vui lòng cấu hình URL Apps Script Web App trong Sidebar để thực hiện ghi trực tuyến!")
                elif not has_ai_cols:
                    st.error("Vui lòng bấm chạy AI chấm điểm trước khi cập nhật lên Sheets!")
                else:
                    try:
                        candidates_payload = []
                        for idx, row in edited_df.iterrows():
                            candidates_payload.append({
                                "Ma_UV": str(row["Ma_UV"]),
                                "Diem_AI": int(row["Diem_AI"]) if pd.notna(row["Diem_AI"]) else 0,
                                "Ly_Do_AI": str(row["Ly_Do_AI"]) if pd.notna(row["Ly_Do_AI"]) else "",
                                "De_Xuat_AI": str(row["De_Xuat_AI"]) if pd.notna(row["De_Xuat_AI"]) else "",
                                "Trang_Thai_Duyet": str(row["Trang_Thai_Duyet"]) if pd.notna(row["Trang_Thai_Duyet"]) else ""
                            })
                            
                        payload = {
                            "action": "update_candidates",
                            "candidates": candidates_payload
                        }
                        
                        response = requests.post(st.session_state.apps_script_url, json=payload, timeout=15)
                        if response.status_code == 200 and response.json().get("status") == "success":
                            st.success("Cập nhật kết quả lên Google Sheets online thành công!")
                        else:
                            st.error(f"Lỗi phản hồi từ Google Sheets: {response.text}")
                    except Exception as e:
                        st.error(f"Lỗi kết nối khi cập nhật Google Sheets: {str(e)}")
                        
        with col_write_local:
            # 2. Ghi đè vào file Excel cục bộ du_lieu_gia_dinh_buoi_7.xlsx
            if st.button("💾 Ghi đè file Excel cục bộ (.xlsx)", use_container_width=True):
                local_file = "du_lieu_gia_dinh_buoi_7.xlsx"
                try:
                    # Ghi đè chỉ riêng sheet Ung_Vien_Cong_Nghe và giữ nguyên sheet Ho_So_Tin_Dung
                    with pd.ExcelWriter(local_file, mode='a', engine='openpyxl', if_sheet_exists='replace') as writer:
                        edited_df.to_excel(writer, sheet_name="Ung_Vien_Cong_Nghe", index=False)
                    st.success(f"Ghi đè thành công vào sheet 'Ung_Vien_Cong_Nghe' của file '{local_file}'!")
                except Exception as e:
                    st.error(f"Lỗi khi ghi đè file Excel: {str(e)}")
                    
        with col_download:
            # 3. Xuất file kết quả xlsx để tải xuống (Quy tắc xuất file định dạng xlsx)
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine='xlsxwriter') as writer:
                edited_df.to_excel(writer, index=False, sheet_name='Ung_Vien_Da_Loc')
            
            st.download_button(
                label="📥 Tải xuống Excel kết quả (.xlsx)",
                data=buffer.getvalue(),
                file_name="Ung_Vien_Da_Loc_AI.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
            
    with tab_guide:
        st.markdown("""
        ### **Hướng dẫn thiết lập Google Sheet và Apps Script (Không cần Google Cloud)**
        
        Vì bạn không muốn dùng Google Cloud để thiết lập Service Account, Google Apps Script là giải pháp thay thế đơn giản và bảo mật:
        
        #### **Bước 1: Chuyển Google Sheet sang chế độ chia sẻ**
        1. Nhấn nút **Share** (Chia sẻ) ở góc phải trên của Google Sheet.
        2. Chuyển quyền truy cập thành **Anyone with the link can view** (Bất kỳ ai có liên kết đều có thể xem).
        
        #### **Bước 2: Cấu hình mã ghi trực tuyến**
        1. Nhấp vào **Extensions** (Tiện ích mở rộng) -> **Apps Script**.
        2. Dán đoạn mã Google Apps Script sau vào file `Code.gs`:
        ```javascript
        function doPost(e) {
          var sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName("Ung_Vien_Cong_Nghe");
          var data = JSON.parse(e.postData.contents);
          
          if (data.action === "update_candidates") {
            var candidates = data.candidates;
            var headers = sheet.getRange(1, 1, 1, sheet.getLastColumn()).getValues()[0];
            
            // Tìm hoặc thêm cột kết quả
            var colDiem = headers.indexOf("Diem_AI") + 1;
            var colLyDo = headers.indexOf("Ly_Do_AI") + 1;
            var colDeXuat = headers.indexOf("De_Xuat_AI") + 1;
            var colTrangThai = headers.indexOf("Trang_Thai_Duyet") + 1;
            
            if (colDiem === 0) { sheet.insertColumnAfter(sheet.getLastColumn()); sheet.getRange(1, sheet.getLastColumn() + 1).setValue("Diem_AI"); colDiem = sheet.getLastColumn() + 1; }
            if (colLyDo === 0) { sheet.insertColumnAfter(sheet.getLastColumn()); sheet.getRange(1, sheet.getLastColumn() + 1).setValue("Ly_Do_AI"); colLyDo = sheet.getLastColumn() + 1; }
            if (colDeXuat === 0) { sheet.insertColumnAfter(sheet.getLastColumn()); sheet.getRange(1, sheet.getLastColumn() + 1).setValue("De_Xuat_AI"); colDeXuat = sheet.getLastColumn() + 1; }
            if (colTrangThai === 0) { sheet.insertColumnAfter(sheet.getLastColumn()); sheet.getRange(1, sheet.getLastColumn() + 1).setValue("Trang_Thai_Duyet"); colTrangThai = sheet.getLastColumn() + 1; }
            
            var values = sheet.getDataRange().getValues();
            for (var i = 1; i < values.length; i++) {
              var maUV = values[i][0]; // Cột Ma_UV (cột A)
              var candidateData = candidates.find(function(c) { return c.Ma_UV === maUV; });
              if (candidateData) {
                sheet.getRange(i + 1, colDiem).setValue(candidateData.Diem_AI);
                sheet.getRange(i + 1, colLyDo).setValue(candidateData.Ly_Do_AI);
                sheet.getRange(i + 1, colDeXuat).setValue(candidateData.De_Xuat_AI);
                if (candidateData.Trang_Thai_Duyet) {
                  sheet.getRange(i + 1, colTrangThai).setValue(candidateData.Trang_Thai_Duyet);
                }
              }
            }
            return ContentService.createTextOutput(JSON.stringify({status: "success"})).setMimeType(ContentService.MimeType.JSON);
          }
          return ContentService.createTextOutput(JSON.stringify({status: "error", message: "Invalid action"})).setMimeType(ContentService.MimeType.JSON);
        }
        ```
        3. Nhấn nút lưu (biểu tượng Disk).
        4. Chọn **Deploy** -> **New deployment**.
        5. Chọn loại cấu hình **Web app**.
        6. Đặt cấu hình:
           - **Execute as**: `Me` (Tài khoản Google của bạn)
           - **Who has access**: `Anyone` (Bất kỳ ai - để Streamlit gọi không cần token)
        7. Nhấn **Deploy** và copy **Web app URL** vào ô cấu hình trong Sidebar của ứng dụng này để có thể cập nhật kết quả online trực tuyến chỉ bằng 1 nút bấm!
        """)
else:
    st.error("Không thể load dữ liệu từ bất cứ nguồn nào! Vui lòng cấu hình lại URL Google Sheet trong Sidebar hoặc kiểm tra file Excel cục bộ.")
