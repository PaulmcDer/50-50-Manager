import csv
from datetime import datetime
from html import escape
import io
from pathlib import Path
from zoneinfo import ZoneInfo
from clubspot_helper import fetch_clubspot_csv
from google.auth.exceptions import GoogleAuthError
from google.oauth2.service_account import Credentials
from wheel_helper import render_spinning_wheel
import gspread
from gspread.utils import ValueInputOption
import pandas as pd
from requests.exceptions import RequestException
import streamlit as st
import json

# --------------------------------------------------
# Page Setup
# --------------------------------------------------

SHEET_ID = "1umG0zNs4Uz9IqfZXPXEeAgfSWoRTzDDsEwlSRC-3PnM"

st.set_page_config(
    page_title="50-50 Draw Manager",
    page_icon="🎟️",
    layout="wide"
)
# --------------------------------------------------
# 50-50 google sheet
# --------------------------------------------------

SHEETS_SCOPE = ["https://www.googleapis.com/auth/spreadsheets"]

@st.cache_resource
def get_client():
    creds = Credentials.from_service_account_info(
        st.secrets["gcp_service_account"],
        scopes=SHEETS_SCOPE
    )

    client = gspread.authorize(creds)
    client.set_timeout((5, 20))
    return client

@st.cache_resource
def get_fifty_sheet():
    return get_client().open_by_key(SHEET_ID).worksheet("50-50")

name_col = "Player's name"

# --------------------------------------------------
# CSS Styles
# --------------------------------------------------

def load_css(file_name: str = "style.css") -> None:
  css_path = Path(__file__).parent / file_name
  st.markdown(
      f"<style>{css_path.read_text(encoding='utf-8')}</style>",
      unsafe_allow_html=True,
  )

load_css()

st.markdown(
    """
    <section class="app-hero">
        <div class="hero-kicker">Weekly draw · Committee tools</div>
        <h1>50-50 Draw Manager</h1>
        <p>Prepare your draw list, spin the wheel, find a winning entry, and send the prize
        details for payment — all in one place.</p>
    </section>
    """,
    unsafe_allow_html=True,
)

def show_message(text, icon="✅"):
  st.markdown(
      f"""
        <div class="status-card">
            {icon} {text}
        </div>
        """,
      unsafe_allow_html=True,
  )

def build_draw_list(
    raw_csv: str, auto_renew_only: bool, offline_count: int
) -> tuple[str, int]:
  """Parse cached CSV text into formatted draw entries."""
  entries = []
  reader = csv.reader(raw_csv.splitlines())
  next(reader, None)  # Skip header row

  for row in reader:
    ticket_number = row[2].strip() if len(row) >= 3 else ""
    player_name = row[3].strip() if len(row) >= 4 else ""
    entry = f"{player_name} T{ticket_number}" if ticket_number else player_name

    if auto_renew_only:
      col_h = row[7].strip() if len(row) >= 8 else ""
      if col_h.lower() == "enabled":
        entries.append(entry)
    else:
      entries.append(entry)

  if not auto_renew_only:
    for i in range(1, offline_count + 1):
      entries.append(f"Offline Entry {i}")

  return "\n".join(entries), len(entries)

# --------------------------------------------------
# Fetch ClubSpot CSV (With 8:00 PM - 9:00 PM Safety Lock)
# --------------------------------------------------

dublin_now = datetime.now(ZoneInfo("Europe/Dublin"))
is_cutover_window = (
    dublin_now.hour == 20
)  # True from 20:00 (8:00 PM) to 20:59 (8:59 PM)

fetch_col, upload_col = st.columns([2, 1])

with fetch_col:
  if is_cutover_window:
    st.button(
        "🔒 ClubSpot Sync Locked (8:00 PM – 9:00 PM)",
        disabled=True,
        use_container_width=True,
    )
    st.warning(
        "ClubSpot switches over to next week's draw between **8:00 PM and 9:00 PM**. "
        "Please use **Manual CSV Upload** on the right during this window."
    )
  else:
    if st.button(
        "🔄 Grab Latest ClubSpot CSV", type="primary", use_container_width=True
    ):
      with st.spinner("Logging into ClubSpot & downloading latest entries..."):
        try:
          fetch_clubspot_csv.clear()
          st.session_state["clubspot_csv"] = fetch_clubspot_csv()
          st.session_state.pop("draw_list", None)
          st.session_state.pop("winner_search_value", None)
          st.session_state["offline_entries_count"] = 0
          st.success("Latest ClubSpot draw loaded! (Saved for all draw modes)")
        except KeyError:
          st.error(
              "ClubSpot credentials missing. Add `[clubspot]` to Streamlit"
              " secrets."
          )
        except Exception as error:
          st.error(f"Could not download from ClubSpot: {error}")

with upload_col:
  with st.expander("📁 Manual CSV Upload", expanded=is_cutover_window):
    manual_file = st.file_uploader(
        "Select ClubSpot CSV",
        type=["csv"],
        key="manual_csv_upload",
        label_visibility="collapsed",
    )
    if manual_file is not None:
      # Only reload and reset state when a NEW manual file is uploaded
      if st.session_state.get("last_manual_file_id") != manual_file.file_id:
        st.session_state["last_manual_file_id"] = manual_file.file_id
        st.session_state["clubspot_csv"] = manual_file.getvalue().decode(
            "utf-8-sig"
        )
        st.session_state.pop("draw_list", None)
        st.session_state["offline_entries_count"] = 0


csv_data = st.session_state.get("clubspot_csv")

# --------------------------------------------------
# Tabs
# --------------------------------------------------

tab1, tab2, tab3 = st.tabs(
    ["🎟 Generate Draw List", "🎡 Spin Wheel", "🏆 Winner Lookup"]
)

# ==================================================
# TAB 1 - DRAW LIST GENERATOR
# ==================================================

with tab1:

  st.subheader("1. Prepare your draw")
  st.caption(
      "Download the CSV once above — switch between Full Draw and Auto Renew"
      " anytime without re-downloading."
  )

  # Big, tap-friendly Draw Mode selector instead of a tiny checkbox
  draw_mode = st.radio(
      "Select Draw Type",
      options=["🎟️ Full Weekly Draw (All + Offline)", "🔁 Auto Renew Draw Only"],
      horizontal=True,
      key="draw_mode_selector",
  )
  auto_renew = draw_mode == "🔁 Auto Renew Draw Only"

  if csv_data:
    if auto_renew:
      # Automatically reset offline entries when switching to Auto Renew
      st.session_state["offline_entries_count"] = 0
      num_offline = 0
      st.info(
          "🔁 **Auto Renew Mode Active:** Showing only entries where Column H"
          " is `Enabled` (Offline entries cleared)."
      )
    else:
      num_offline = st.number_input(
          "Number of Offline Entries",
          min_value=0,
          step=1,
          key="offline_entries_count",
      )

    # Generate / Refresh button (and auto-updates if draw_list was already generated!)
    btn_label = (
        "🔄 Refresh / Generate Auto Renew List"
        if auto_renew
        else "🎟️ Generate Full Draw List"
    )
    if (
        st.button(btn_label, type="primary", use_container_width=True)
        or "draw_list" in st.session_state
    ):
      draw_text, total_count = build_draw_list(csv_data, auto_renew, num_offline)
      st.session_state["draw_list"] = draw_text
      st.session_state["entry_count"] = total_count
      st.session_state["active_auto_renew"] = auto_renew

  if "draw_list" in st.session_state:
    st.subheader("2. Copy or download")
    mode_badge = "Auto Renew Only" if auto_renew else "Full Weekly Draw"
    show_message(
        f"{mode_badge} — Total Entries: {st.session_state['entry_count']}",
        "📊",
    )

    st.text_area("Draw List", st.session_state["draw_list"], height=350)

    draw_list_json = json.dumps(st.session_state["draw_list"])
    st.iframe(
        f"""
        <button id="copy-btn" onclick="copyDrawList()" style="
            width: 100%;
            min-height: 52px;
            background-color: #111111;
            color: #ffd53d;
            border: 2px solid #f4c414;
            border-radius: 10px;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            font-size: 16px;
            font-weight: 700;
            cursor: pointer;
            box-shadow: 0 2px 6px rgba(25, 51, 44, 0.12);
        ">
            📋 Copy Names to Clipboard
        </button>
        <script>
        function copyDrawList() {{
            const text = {draw_list_json};
            const btn = document.getElementById("copy-btn");
                    navigator.clipboard.writeText(text).then(() => {{
            btn.innerText = "✅ Copied " + text.split("\\n").length + " Names!";
            btn.style.backgroundColor = "#f4c414";
            btn.style.color = "#111111";
            setTimeout(() => {{
                btn.innerText = "📋 Copy Names to Clipboard";
                btn.style.backgroundColor = "#111111";
                btn.style.color = "#ffd53d";
            }}, 2500);
        }}).catch(() => {{
            const ta = document.createElement("textarea");
            ta.value = text;
            document.body.appendChild(ta);
            ta.select();
            document.execCommand("copy");
            document.body.removeChild(ta);
            btn.innerText = "✅ Copied to Clipboard!";
            btn.style.backgroundColor = "#f4c414";
            btn.style.color = "#111111";
        }});

        }}
        </script>
        """,
        height=70,
    )
    col_jackpot, col_autorenew_prize = st.columns(2, vertical_alignment="bottom")

    with col_jackpot:
        st.number_input(
            "💰 Tonight's 50/50 Jackpot (€)",
            min_value=0.0,
            value=float(st.session_state.get("jackpot_amount", 0.0)),
            step=5.0,
            format="%.2f",
            key="jackpot_amount",
            help="Leave at 0.00 to hide on the wheel.",
        )

    with col_autorenew_prize:
        st.text_input(
            "🎁 Auto-Renew Prize (Optional)",
            value=st.session_state.get("autorenew_prize", ""),
            placeholder="Leave blank to hide (e.g. €50 Voucher / 5 Free Entries)",
            key="autorenew_prize",
            help="Only shown above the wheel during the Auto-Renew draw if filled in.",
        )

with tab2:
  if "draw_list" in st.session_state and st.session_state["draw_list"].strip():
    wheel_entries = [
        line.strip()
        for line in st.session_state["draw_list"].splitlines()
        if line.strip()
    ]
    is_auto_renew = bool(st.session_state.get("active_auto_renew", False))
    jackpot = float(st.session_state.get("jackpot_amount", 0.0))
    autorenew_prize = str(st.session_state.get("autorenew_prize", "")).strip()

    if is_auto_renew:
      prize_label = f"🎁 Prize: {autorenew_prize}" if autorenew_prize else ""
    elif jackpot > 0:
      prize_label = f"💰 Jackpot: €{jackpot:,.2f}"
    else:
      prize_label = ""

    st.markdown(
        f"##### 🎡 50-50 - Live Draw Wheel · **{len(wheel_entries)} tickets**"
    )
    render_spinning_wheel(
        wheel_entries,
        logo_filename="ballymore_logo.png",
        is_auto_renew=is_auto_renew,
        prize_label=prize_label,
    )

  else:
    st.info(
        "List is currently empty — generate your draw list in **🎟 Generate"
        " Draw List** first to load entries onto the wheel."
    )

# ==================================================
# TAB 3 - WINNER LOOKUP
# ==================================================

with tab3:

  st.subheader("1. Load your draw entries")
  st.caption(
      "Loaded automatically from ClubSpot above — search by player name "
      "or ticket number to confirm the winner's details."
  )

  if csv_data:

    df = pd.read_csv(io.StringIO(csv_data))

    if "Ticket number(s)" in df.columns:
      ticket_col = "Ticket number(s)"
    elif "Played number(s)" in df.columns:
      ticket_col = "Played number(s)"
    else:
      st.error("Could not find ticket number column.")
      st.stop()

    required_columns = [
        "Player's name",
        "Player's email",
        "Player's phone number",
    ]
    missing = [col for col in required_columns if col not in df.columns]
    if missing:
      st.error(f"Missing required columns: {', '.join(missing)}")
      st.stop()

    lookup_df = df[[
        ticket_col,
        "Player's name",
        "Player's email",
        "Player's phone number",
    ]].copy()

    show_message(f"{len(lookup_df)} Entries Loaded", "📂")
    st.divider()

    st.subheader("2. Find the winning entry")

    with st.form(key="winner_lookup_form"):
      search_type = st.radio(
          "Search By", ["Name", "Ticket Number"], horizontal=True
      )
      search_value = st.text_input(
          "Search Value",
          placeholder="Enter a player name or ticket number...",
      )
      submitted = st.form_submit_button("🔍 Find Winner", type="primary")

    if submitted:
      if search_value.strip():
        st.session_state["winner_search_type"] = search_type
        st.session_state["winner_search_value"] = search_value.strip()
      else:
        st.session_state.pop("winner_search_value", None)
        st.warning(
            "Please enter a player name or ticket number before searching."
        )

    active_query = st.session_state.get("winner_search_value", "")
    active_type = st.session_state.get("winner_search_type", "Name")

    selected_row = None

    if active_query:
      if active_type == "Name":
        results = lookup_df[
            lookup_df["Player's name"]
            .astype(str)
            .str.strip()
            .str.lower()
            .str.contains(active_query.lower(), regex=False, na=False)
        ]
      else:
        results = lookup_df[
            lookup_df[ticket_col]
            .astype(str)
            .str.contains(active_query, regex=False, na=False)
        ]

      if len(results):
        st.dataframe(results, use_container_width=True, row_height=48)
        if len(results) > 1:
          winner_options = [
              f"{row['Player\'s name']} | {row[ticket_col]}"
              for _, row in results.iterrows()
          ]
          selected_winner = st.selectbox(
              "Select Winning Entry", winner_options
          )
          selected_row = results.iloc[winner_options.index(selected_winner)]
        else:
          selected_row = results.iloc[0]
      else:
        st.warning("No matching record found.")

    if selected_row is not None:
      phone_number = (
          str(selected_row["Player's phone number"]).strip().replace("+", "")
      )
      if phone_number.startswith("353"):
        phone_number = "0" + phone_number[3:]

      winner_name = selected_row["Player's name"]

      st.subheader("3. Send for payment")
      st.markdown(
          f"""<section class="winner-card">
                    <div class="winner-label">Selected winner</div>
                    <h3>{escape(str(winner_name))}</h3>
                    <div class="winner-details">
                        <span><strong>Phone</strong><br>{escape(phone_number)}</span>
                        <span><strong>Ticket</strong><br>{escape(str(selected_row[ticket_col]))}</span>
                    </div>
                </section>""",
          unsafe_allow_html=True,
      )

      jackpot_amount = st.number_input(
          "Jackpot Amount (€)", min_value=0.0, step=10.0
      )

      if st.button(
          "✅ Send Winner For Payment", type="primary", use_container_width=True
      ):
        if jackpot_amount <= 0:
          st.error("Please enter the jackpot amount before submitting.")
        else:
          try:
            with st.spinner("Sending winner to Treasurer..."):
              get_fifty_sheet().append_row(
                  [
                      datetime.now().strftime("%d/%m/%Y"),
                      str(selected_row["Player's name"]),
                      phone_number,
                      str(selected_row[ticket_col]),
                      float(jackpot_amount),
                      "Pending",
                  ],
                  value_input_option=ValueInputOption.raw,
                  include_values_in_response=False,
              )
          except KeyError:
            st.error(
                "Google Sheets credentials are not configured. "
                "Add `gcp_service_account` to Streamlit secrets."
            )
          except (
              GoogleAuthError,
              gspread.exceptions.GSpreadException,
              RequestException,
              ValueError,
          ) as error:
            st.error(f"Could not send winner to Google Sheets: {error}")
          else:
            st.success("Winner sent to Treasurer successfully.")

    st.divider()
