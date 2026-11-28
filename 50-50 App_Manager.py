import csv
import io
from html import escape
import pandas as pd
import streamlit as st
from st_copy_to_clipboard import st_copy_to_clipboard
from datetime import datetime
from google.oauth2.service_account import Credentials
from google.auth.exceptions import GoogleAuthError
import gspread
from gspread.utils import ValueInputOption
from requests.exceptions import RequestException
from pathlib import Path
from clubspot_helper import fetch_clubspot_csv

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
        <p>Prepare your draw list, find a winning entry, and send the prize
        details for payment — all in one place.</p>
    </section>
    """,
    unsafe_allow_html=True
)

def show_message(text, icon="✅"):
    st.markdown(
        f"""
        <div class="status-card">
            {icon} {text}
        </div>
        """,
        unsafe_allow_html=True
    )
# --------------------------------------------------
# Fetch ClubSpot CSV (Shared across both tabs)
# --------------------------------------------------

fetch_col, upload_col = st.columns([2, 1])

with fetch_col:
    if st.button(
        "🔄 Grab Latest ClubSpot CSV", type="primary", width="stretch"
    ):
        with st.spinner("Logging into ClubSpot & downloading latest entries..."):
            try:
                st.session_state["clubspot_csv"] = fetch_clubspot_csv()
                st.session_state.pop("draw_list", None)
                st.session_state.pop("winner_search_value", None)
                st.success("Latest ClubSpot draw loaded!")
            except KeyError:
                st.error(
                    "ClubSpot credentials missing. Add `[clubspot]` to Streamlit secrets."
                )
            except Exception as error:
                st.error(f"Could not download from ClubSpot: {error}")

with upload_col:
    with st.expander("📁 Manual CSV Upload"):
        manual_file = st.file_uploader(
            "Select ClubSpot CSV",
            type=["csv"],
            key="manual_csv_upload",
            label_visibility="collapsed",
        )
        if manual_file is not None:
            st.session_state["clubspot_csv"] = manual_file.getvalue().decode(
                "utf-8-sig"
            )

csv_data = st.session_state.get("clubspot_csv")

# --------------------------------------------------
# Tabs
# --------------------------------------------------

tab1, tab2 = st.tabs(
    ["🎟 Generate Draw List", "🏆 Winner Lookup"]
)

# ==================================================
# TAB 1 - DRAW LIST GENERATOR
# ==================================================

with tab1:

    st.subheader("1. Prepare your draw")
    st.caption(
        "Click 'Grab Latest ClubSpot CSV' above (or upload manually) to generate the draw list"
    )

    auto_renew = st.checkbox(
        "Auto Renew Draw Only",
        help="Only include names where Column H contains 'Enabled'."
    )

    if csv_data:

        draw_entries = []

        reader = csv.reader(csv_data.splitlines())

        # Skip header row
        next(reader, None)

        for row in reader:

            # Column C = Ticket Number
            ticket_number = row[2].strip() if len(row) >= 3 else ""

            # Column D = Player Name
            player_name = row[3].strip() if len(row) >= 4 else ""

            # Create entry
            if ticket_number:
                entry = f"{player_name} T{ticket_number}"
            else:
                entry = player_name

            if auto_renew:

                # Column H = Auto Renew Status
                col_h = row[7].strip() if len(row) >= 8 else ""

                if col_h.lower() == "enabled":
                    draw_entries.append(entry)

            else:
                draw_entries.append(entry)

        num_offline = 0

        if not auto_renew:

            num_offline = st.number_input(
                "Number of Offline Entries",
                min_value=0,
                value=0,
                step=1
            )

        if st.button("Generate Draw List", type="primary", width="stretch"):

            for i in range(1, num_offline + 1):
                draw_entries.append(f"Offline Entry {i}")

            st.session_state["draw_list"] = "\n".join(draw_entries)
            st.session_state["entry_count"] = len(draw_entries)

    if "draw_list" in st.session_state:

        st.subheader("2. Copy or download")
        show_message(
            f"Total Entries: {st.session_state['entry_count']}",
            "📊"
        )

        st.text_area(
            "Draw List",
            st.session_state["draw_list"],
            height=350
        )

        st_copy_to_clipboard(
            st.session_state["draw_list"],
            "📋 Copy Names to Clipboard"
        )

        st.download_button(
            label="📥 Download Draw List",
            data=st.session_state["draw_list"],
            file_name="draw_list.txt",
            mime="text/plain",
            width="stretch"
        )

# ==================================================
# TAB 2 - WINNER LOOKUP
# ==================================================

with tab2:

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
            "Player's phone number"
        ]
        missing = [col for col in required_columns if col not in df.columns]
        if missing:
            st.error(f"Missing required columns: {', '.join(missing)}")
            st.stop()

        lookup_df = df[
            [ticket_col, "Player's name", "Player's email", "Player's phone number"]
        ].copy()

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

        # 1. Only update the stored search state when Find Winner is actually submitted
        if submitted:
            if search_value.strip():
                st.session_state["winner_search_type"] = search_type
                st.session_state["winner_search_value"] = search_value.strip()
            else:
                st.session_state.pop("winner_search_value", None)
                st.warning(
                    "Please enter a player name or ticket number before searching."
                )

        # 2. Read from session_state so clicking "Send Winner For Payment" keeps results alive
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
                    .str.contains(
                        active_query.lower(), regex=False, na=False
                    )
                ]
            else:
                results = lookup_df[
                    lookup_df[ticket_col]
                    .astype(str)
                    .str.contains(active_query, regex=False, na=False)
                ]

            if len(results):
                st.dataframe(results, width="stretch", row_height=48)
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


        elif submitted:
            st.warning(
                "Please enter a player name or ticket number before searching."
            )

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
                    "✅ Send Winner For Payment", type="primary", width="stretch"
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

