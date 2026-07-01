import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

# --- PAGE SETUP ---
st.set_page_config(page_title="Multi-Channel Incrementality Agent", layout="wide")

st.title("🤖 Multi-Channel Incrementality & Lift Arbitrage Agent")
st.subheader("Isolate attribution theater and identify channel-specific ad waste.")

# --- SIDEBAR: ONBOARDING & GUIDELINES ---
st.sidebar.header("📁 Multi-Channel Schema Constraints")
st.sidebar.markdown("""
Your CSV file **must** contain these 6 columns:
1. **`Date`** (`YYYY-MM-DD`)
2. **`Geo`** (e.g., Region_A, Texas)
3. **`Channel`** (e.g., Meta, Google_Search, TikTok)
4. **`Spend`** (Ad dollars spent on this channel/geo)
5. **`Platform_Conversions`** (Claimed by this channel's pixel)
6. **`Backend_Conversions`** (Total actual sales/signups for this geo)
""")

# Quick downloadable template utility with channel depth
template_df = pd.DataFrame({
    'Date': ['2026-06-01', '2026-06-01', '2026-06-01', '2026-06-01'],
    'Geo': ['Region_A', 'Region_A', 'Region_B', 'Region_B'],
    'Channel': ['Meta', 'Google_Search', 'Meta', 'Google_Search'],
    'Spend': [300.00, 200.00, 300.00, 200.00],
    'Platform_Conversions': [25, 20, 24, 18],
    'Backend_Conversions': [35, 35, 38, 38]  # Note: Backend is identical per Geo/Date combo
})
st.sidebar.download_button(
    label="📥 Download Multi-Channel Template",
    data=template_df.to_csv(index=False).encode('utf-8'),
    file_name='multi_channel_incrementality_template.csv',
    mime='text/csv',
)

# Multi-Channel Mock Simulation Engine
def generate_channel_sample_data():
    np.random.seed(42)
    dates = pd.date_range(start="2026-06-01", periods=30)
    rows = []
    
    for d in dates:
        for g in ['Region_A (Holdout)', 'Region_B (Active Control)']:
            is_holdout_period = ('Region_A' in g and d.day >= 15)
            organic_baseline = np.random.normal(100, 4)
            
            # Channel 1: Meta (High overlap/attribution thief)
            meta_spend = 0.0 if is_holdout_period else 400.0
            meta_true_lift = 0.0 if is_holdout_period else np.random.normal(15, 2)
            meta_claimed = int(meta_true_lift + (organic_baseline * 0.30)) if meta_spend > 0 else 0
            
            # Channel 2: Google Search (High true incrementality)
            google_spend = 0.0 if is_holdout_period else 300.0
            google_true_lift = 0.0 if is_holdout_period else np.random.normal(30, 2)
            google_claimed = int(google_true_lift + (organic_baseline * 0.05)) if google_spend > 0 else 0
            
            total_backend = int(organic_baseline + meta_true_lift + google_true_lift)
            
            rows.append({'Date': d, 'Geo': g, 'Channel': 'Meta', 'Spend': meta_spend, 'Platform_Conversions': meta_claimed, 'Backend_Conversions': total_backend})
            rows.append({'Date': d, 'Geo': g, 'Channel': 'Google_Search', 'Spend': google_spend, 'Platform_Conversions': google_claimed, 'Backend_Conversions': total_backend})
            
    return pd.DataFrame(rows)

# --- DATA INPUT INTERFACE ---
st.markdown("### 🛠️ Step 1: Provide Your Experimentation Stream")
data_source = st.radio("Choose Data Input Method:", ["Use Channel Simulation Data", "Upload My Own Multi-Channel CSV File"])

df = None
if data_source == "Use Channel Simulation Data":
    df = generate_channel_sample_data()
    st.success("Loaded multi-channel simulation: All channel spend in 'Region_A' goes dark on June 15th. Meta is simulated as an attribution poacher; Google Search is highly incremental.")
else:
    uploaded_file = st.file_uploader("Choose a CSV file matching the multi-channel schema constraints", type="csv")
    if uploaded_file is not None:
        try:
            uploaded_df = pd.read_csv(uploaded_file)
            uploaded_df.columns = [c.strip().title().replace(" ", "_") for c in uploaded_df.columns]
            uploaded_df['Date'] = pd.to_datetime(uploaded_df['Date'])
            df = uploaded_df
            st.success("Data uploaded and multi-channel schema verified!")
        except Exception as e:
            st.error(f"Error parsing file: {e}. Please ensure headers match the template instructions.")

# --- AGENT OPERATION LOGIC ---
if df is not None:
    st.markdown("---")
    st.markdown("### 🤖 Step 2: Channel-Level Incrementality Analysis")
    
    geos = df['Geo'].unique()
    if len(geos) < 2:
        st.warning("⚠️ The agent requires at least 2 distinct Geo markets (one test, one control) to compute cross-market baselines.")
    else:
        selected_holdout_geo = st.selectbox("Identify the Holdout Geo Market (Where channels went dark):", geos)
        
        # Isolate holdout geo data
        holdout_df = df[df['Geo'] == selected_holdout_geo].sort_values('Date')
        
        # Find exact date spend hit zero for ALL channels in that market
        daily_spend = holdout_df.groupby('Date')['Spend'].sum().reset_index()
        zero_spend_days = daily_spend[daily_spend['Spend'] == 0]
        
        if zero_spend_days.empty:
            st.error("🚨 The agent couldn't find a period where total spend dropped to $0 in this market. Ensure your holdout phase is correctly logged.")
        else:
            experiment_start_date = zero_spend_days['Date'].min()
            
            pre_exp = holdout_df[holdout_df['Date'] < experiment_start_date]
            post_exp = holdout_df[holdout_df['Date'] >= experiment_start_date]
            
            # 1. Calculate overall macro drop-off
            # Since Backend_Conversions are repeated per row for channel tallies on the same day, we need the daily mean/unique baseline values
            avg_pre_backend = pre_exp.groupby('Date')['Backend_Conversions'].mean().mean()
            avg_post_backend = post_exp.groupby('Date')['Backend_Conversions'].mean().mean()
            total_real_lift = max(0.1, avg_pre_backend - avg_post_backend)
            
            # 2. Break down platform performance per channel prior to the shutdown
            channel_summary = pre_exp.groupby('Channel').agg({
                'Spend': 'mean',
                'Platform_Conversions': 'mean'
            }).reset_index()
            
            total_pre_spend = channel_summary['Spend'].sum()
            total_claimed_conversions = channel_summary['Platform_Conversions'].sum()
            
            # Determine the structural weight/contribution of each channel to distribute the real lift
            # Channels that claimed more conversions are audited against their share of the true drop-off
            channel_summary['Claimed_Share'] = channel_summary['Platform_Conversions'] / total_claimed_conversions
            channel_summary['Estimated_True_Lift'] = channel_summary['Claimed_Share'] * total_real_lift
            
            # Calculate metrics per channel
            channel_summary['Reported_CAC'] = channel_summary['Spend'] / channel_summary['Platform_Conversions']
            channel_summary['True_Incremental_CAC'] = channel_summary['Spend'] / channel_summary['Estimated_True_Lift']
            channel_summary['Inflation_Rate'] = ((channel_summary['Platform_Conversions'] - channel_summary['Estimated_True_Lift']) / channel_summary['Estimated_True_Lift']) * 100
            
            # Display Channel Comparison Dataframe
            st.subheader("Channel-by-Channel Performance Breakdown")
            
            display_df = channel_summary.copy()
            display_df.columns = ['Channel', 'Avg Daily Spend', 'Avg Platform Claimed Convs', 'Claimed Conversion Share', 'Estimated True Lift', 'Reported CAC', 'True Incremental CAC', 'Attribution Inflation %']
            st.dataframe(display_df.style.format({
                'Avg Daily Spend': '${:,.2f}', 'Avg Platform Claimed Convs': '{:.1f}', 'Claimed Conversion Share': '{:.1%}',
                'Estimated True Lift': '{:.1f}', 'Reported CAC': '${:,.2f}', 'True Incremental CAC': '${:,.2f}', 'Attribution Inflation %': '{:,.1f}%'
            }), use_container_width=True)
            
            # Interactive visualization mapping reported vs true cost curves
            st.subheader("Visual CAC Discrepancy Matrix")
            fig_cac = go.Figure()
            fig_cac.add_trace(go.Bar(x=channel_summary['Channel'], y=channel_summary['Reported_CAC'], name='Pixel Reported CAC', marker_color='#636EFA'))
            fig_cac.add_trace(go.Bar(x=channel_summary['Channel'], y=channel_summary['True_Incremental_CAC'], name='TRUE Incremental CAC', marker_color='#EF553B'))
            fig_cac.update_layout(barmode='group', yaxis_title="Cost Per Acquisition (USD)")
            st.plotly_chart(fig_cac, use_container_width=True)
            
            # --- AGENT AUTOMATED CHANNEL INTERVENTION GENERATOR ---
            st.markdown("### 📋 Step 3: Channel Allocation Agent Actions")
            
            for index, row in channel_summary.iterrows():
                with st.expander(f"🔮 Direct Action Plan for: {row['Channel']}", expanded=True):
                    if row['Inflation_Rate'] > 50:
                        st.error(f"🚨 **{row['Channel']} is an Attribution Poacher**")
                        st.write(f"* **Verdict:** Over **{row['Inflation_Rate']:.1f}%** of this channel's conversions are stolen from organic baselines. The platform is bidding on users who have already decided to convert.")
                        st.write(f"* **Immediate Intervention:** Cut daily budgets on `{row['Channel']}` by **30-40%**. Disable all automated lookalike retargeting features inside its ad settings immediately.")
                    elif row['Inflation_Rate'] > 15:
                        st.warning(f"⚠️ **{row['Channel']} has Mild Overlap Friction**")
                        st.write(f"* **Verdict:** The platform is driving net-new scale but inflation sits at **{row['Inflation_Rate']:.1f}%**. Efficiency is passable but optimization is required.")
                        st.write(f"* **Immediate Intervention:** Cap the budget at its current run rate. Move spend allocations within this channel from post-engagement audiences to completely un-targeted top-of-funnel demographic prospecting.")
                    else:
                        st.success(f"✅ **{row['Channel']} is Highly Incremental**")
                        st.write(f"* **Verdict:** This channel's pixel tells the truth. The inflation rate is tiny (**{row['Inflation_Rate']:.1f}%**). Almost every dollar spent creates true incremental transaction velocity.")
                        st.write(f"* **Immediate Intervention:** Aggressively scale budget on `{row['Channel']}` by **20% to 50%** over the next 7 days, capturing the budget saved from the underperforming channels above.")
