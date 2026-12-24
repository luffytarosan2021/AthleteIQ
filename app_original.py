import streamlit as st
import pandas as pd
import team_analysis
from agents import LLMChatAgent
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="AI Coach Dashboard", layout="wide")

st.title("AI Coach Dashboard")
st.markdown("AI-powered system to analyze athlete readiness and recommend optimal training.")
st.markdown("---")

# ===== 10-DAY SIMULATION =====
st.subheader("10-Day Training Simulation")

SPORTS = ["Running", "Swimming", "HIIT", "Weight Training", "Cycling",
          "Basketball", "Tennis", "Walking", "Dancing", "Yoga"]
selected_sport = st.selectbox("Select Sport", SPORTS)

if st.button(" Simulate 10-Day Training", type="primary"):
    with st.spinner(f"Simulating 10 days for {selected_sport} athletes..."):
        sim_team = team_analysis.simulate_team_over_days(selected_sport, athletes=5, days=10)

    st.success(f"✅ Simulation complete for {len(sim_team)} athletes")
    st.markdown("### 📈 Athlete Performance Over Time")

    for athlete in sim_team:
        latest = athlete["latest"]
        advice = athlete["advice"]
        decision = latest["Decision"]
        fatigue = latest["Fatigue"]
        trend = latest["Trend"]

        # Emoji + color helper
        if "High" in decision:
            status_emoji, status_fn = "🟢", st.success
        elif "Moderate" in decision:
            status_emoji, status_fn = "🟡", st.warning
        else:
            status_emoji, status_fn = "🔴", st.error

        with st.expander(f"Athlete {athlete['id']} — {athlete['sport']}  |  {status_emoji} {decision}"):

            col1, col2 = st.columns([1, 2])

            with col1:
                st.markdown("**🟡 Status**")
                st.markdown(f"- Fatigue (Day 10): **{fatigue} / 14**")
                st.markdown(f"- Readiness: **{latest.get('Readiness', 'N/A')}%**")
                st.markdown(f"- Injury Risk: **{latest.get('Risk', 'N/A')}%**")
                st.markdown(f"- Trend: **{trend}**")

                st.markdown("")
                st.markdown("**🧠 AI Decision**")
                status_fn(f"{status_emoji} {decision}")

                st.markdown("")
                st.markdown("**💡 Why**")
                st.info(advice["explanation"])

            with col2:
                do_col, avoid_col = st.columns(2)

                with do_col:
                    st.markdown("**🏋️ What To Do**")
                    for item in advice["do"]:
                        st.markdown(f"✅ {item}")

                with avoid_col:
                    st.markdown("**⚠️ What To Avoid**")
                    for item in advice["avoid"]:
                        st.markdown(f"❌ {item}")

            st.markdown("")
            st.markdown("**📈 Readiness & Fatigue Trend**")
            days_df = pd.DataFrame(athlete["days"])
            st.line_chart(days_df.set_index("Day")[["Readiness", "Fatigue"]], use_container_width=True)

            with st.expander("📋 Full 10-Day Log", expanded=False):
                def color_decision(val):
                    if "High" in val:
                        return "background-color: #d4edda"
                    elif "Moderate" in val:
                        return "background-color: #fff3cd"
                    return "background-color: #f8d7da"
                st.dataframe(
                    days_df.style.applymap(color_decision, subset=["Decision"]),
                    use_container_width=True
                )

# ─── AI COACH CHAT (LLM Integration) ─────────────────────────────
st.sidebar.title("💬 Chat with AI Coach")
if "messages" not in st.session_state:
    st.session_state.messages = []

# Sample context from current simulation (if available)
sim_context = None
if 'sim_team' in locals() and sim_team:
    sample_athlete = sim_team[0]["latest"] if sim_team else {}
    sim_context = {
        "fatigue": sample_athlete.get("Fatigue", "N/A"),
        "readiness": sample_athlete.get("Readiness", "N/A"),
        "injury_risk": sample_athlete.get("Risk", "N/A"),
        "decision": sample_athlete.get("Decision", "N/A"),
        "sport": selected_sport,
    }

for message in st.session_state.messages:
    with st.sidebar.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.sidebar.chat_input("Ask about training, fatigue, recovery..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.sidebar.chat_message("user"):
        st.markdown(prompt)

    try:
        agent = LLMChatAgent()
        ai_response = agent.generate_response(prompt, sim_context)
    except Exception as e:
        ai_response = f"LLM Error: {str(e)}"

    st.session_state.messages.append({"role": "assistant", "content": ai_response})
    with st.sidebar.chat_message("assistant"):
        st.markdown(ai_response)


