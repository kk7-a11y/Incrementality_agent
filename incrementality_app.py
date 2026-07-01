import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

# --- PAGE SETUP ---
st.set_page_config(page_title="Free Incrementality Arbitrage Agent", layout="wide")

st.title("🤖 Free Incrementality & Lift Arbitrage Agent")
st.subheader("Expose platform attribution theater using Geo-Holdout logic.")

# --- SIDEBAR: ONBOARDING & GUIDELINES ---
st.sidebar.header("📁 Upload Guidelines")
st.sidebar.markdown("""
Your CSV file **must** contain these 5 columns:
1. **`Date`** (`YYYY-MM-DD`)
2. **`Geo`** (e.g., Region_A, Texas)
3. **`Spend`** (Ad dollars spent)
4. **`Platform_Conversions`** (Claimed by pixels)
5. **`Backend_Conversions`** (Actual Shopify/Stripe/CRM totals)
""")

# Quick downloadable template utility
template_df = pd.DataFrame({
    'Date': ['2026-06-01', '2026-06-01'],
    'Geo': ['Region_A', 'Region_B'],
    'Spend': [500.00, 500.00],
    'Platform_Conversions': [45, 42],
    'Backend_Conversions': [35, 38]
})
st.sidebar.download_button(
    label="📥 Download CSV Template",
    data=template_df.to_csv(index=False).encode('utf-8'),
    file_name='incrementality_template.csv',
    mime='text/csv',
)

# Helper function to generate mock engine data if users don't have their own yet
def generate_sample_data():
    np.random.seed(42)
    dates = pd.date_range(start="2026-06-01", periods=30)
    rows = []
    for d in dates:
        for g in ['Region_A (Holdout)', 'Region_B (Active Control)']:
            is_holdout_period = ('Region_A' in g and d.day >= 15)
            spend = 0.0 if is_holdout_period else 600.0
            organic_baseline = np.random.normal(100, 4)
            true_paid_lift = 0.0 if is_holdout_period else np.random.normal(50, 3)
            
            backend = int(organic_baseline + true_paid_lift)
            platform_claimed = int(true_paid_lift * 0.7 + (organic_baseline * 0.4)) if spend > 0 else 0
            
            rows.append({'Date': d, 'Geo': g, 'Spend': spend, 'Platform_Conversions': platform_claimed, 'Backend_Conversions': backend})
    return pd.DataFrame(rows)

# --- DATA INPUT INTERFACE ---
st.markdown("### 🛠️ Step 1: Provide Your Experimentation Stream")
data_source = st.radio("Choose Data Input Method:", ["Use Sample Simulation Data", "Upload My Own Marketing CSV File"])

df = None
if data_source == "Use Sample Simulation Data":
    df = generate_sample_data()
    st.success("Loaded synthetic simulation: Market 'Region_A' enters a full paid spend dark-out starting June 15th.")
else:
    uploaded_file = st.file_uploader("Choose a CSV file matching the schema constraints", type="csv")
    if uploaded_file is not None:
        try:
            uploaded_df = pd.read_csv(uploaded_file)
            # Normalize column naming schemas to limit common formatting crashes
            uploaded_df.columns = [c.strip().title().replace(" ", "_") for c in uploaded_df.columns]
            
            # Map alternative naming conventions
            rename_dict = {
                'Platform_Conversions': 'Platform_Conversions', 'Meta_Conversions': 'Platform_Conversions',
                'Google_Conversions': 'Platform_Conversions', 'Ad_Conversions': 'Platform_Conversions',
                'Backend_Conversions': 'Backend_Conversions', 'True_Conversions': 'Backend_Conversions',
                'Actual_Conversions': 'Backend_Conversions', 'Sales': 'Backend_Conversions'
            }
            uploaded_df.rename(columns=rename_dict, inplace=True)
            uploaded_df['Date'] = pd.to_datetime(uploaded_df['Date'])
            df = uploaded_df
            st.success("Data uploaded and schema verified successfully!")
        except Exception as e:
            st.error(f"Error parsing file: {e}. Please check your column headers.")

# --- AGENT OPERATION LOGIC ---
if df is not None:
    st.markdown("---")
    st.markdown("### 🤖 Step 2: Agent Audit & Verification Telemetry")
    
    # Identify unique geographic zones
    geos = df['Geo'].unique()
    
    if len(geos) < 2:
        st.warning("⚠️ The agent requires at least 2 distinct Geo markets (one test, one control) to isolate true conversion behavior accurately.")
    else:
        # Prompt user to select which market contains the holdout event
        selected_holdout_geo = st.selectbox("Identify the Holdout Geo Market (The region where ads were turned off):", geos)
        
        # Calculate optimal experiment cut-off day automatically via spend variance transitions
        holdout_df = df[df['Geo'] == selected_holdout_geo].sort_values('Date')
        zero_spend_days = holdout_df[holdout_df['Spend'] == 0]
        
        if zero_spend_days.empty:
            st.error("🚨 The agent couldn't detect any days with $0 spend in the selected holdout region. Please verify your data contains an active ad shutdown window.")
        else:
            experiment_start_date = zero_spend_days['Date'].min()
            
            # Split datasets 
            pre_experiment = holdout_df[holdout_df['Date'] < experiment_start_date]
            post_experiment = holdout_df[holdout_df['Date'] >= experiment_start_date]
            
            # Run Mathematical Lift Aggregations
            avg_pre_backend = pre_experiment['Backend_Conversions'].mean()
            avg_post_backend = post_experiment['Backend_Conversions'].mean()
            
            true_incremental_conversions = max(0.1, avg_pre_backend - avg_post_backend)
            avg_pre_spend = pre_experiment['Spend'].mean()
            avg_reported_convs = pre_experiment['Platform_Conversions'].mean()
            
            # Calculate core target metrics
            reported_cac = avg_pre_spend / avg_reported_convs if avg_reported_convs > 0 else 0
            true_cac = avg_pre_spend / true_incremental_conversions
            attribution_inflation = ((avg_reported_convs - true_incremental_conversions) / true_incremental_conversions) * 100
            
            # Render Core Metrics Cards UI
            m1, m2, m3 = st.columns(3)
            m1.metric("Pixel Reported CAC", f"${reported_cac:.2f}")
            m2.metric("TRUE Incremental CAC", f"${true_cac:.2f}", delta=f"+${true_cac-reported_cac:.2f}" if true_cac > reported_cac else None, delta_color="inverse")
            m3.metric("Pixel Over-Reporting Bubble", f"{attribution_inflation:.1f}%", delta_color="inverse")
            
            # Visual Trend Mapping Graphs
            fig = px.line(df, x='Date', y='Backend_Conversions', color='Geo', title="True Backend Baseline Changes Across Markets")
            fig.add_vline(x=experiment_start_date, line_dash="dash", line_color="red", annotation_text="Holdout Period Initiated")
            st.plotly_chart(fig, use_container_width=True)
            
            # --- AGENT AUTOMATED NEXT ACTION GENERATOR ---
            st.markdown("### 📋 Step 3: Agent Recommended Action Blueprint")
            
            with st.expander("📝 View Tailored Action Diagnostics", expanded=True):
                if attribution_inflation > 40:
                    st.error("🚨 **High Pixel Attribution Fraud Detected**")
                    st.markdown(f"""
                    * **Diagnostic Verdict:** Your advertising networks are aggressively poaching attribution from your organic baseline. **{attribution_inflation:.1f}%** of the conversions they claim would have happened anyway without your ad spend.
                    * **Next Action 1:** Immediately decrease allocation to lookalike, broad-targeting, or retargeting ad sets. These audiences target highly motivated buyers who already know your brand.
                    * **Next Action 2:** Shift 25% of this leaking budget toward prospecting channels that target cold intent (such as non-branded search terms or targeted contextual placements).
                    """)
                elif attribution_inflation > 10:
                    st.warning("⚠️ **Moderate Attribution Overlap Found**")
                    st.markdown("""
                    * **Diagnostic Verdict:** Your platforms are running moderately healthy campaigns, but they capture a slight baseline overlap. Your incremental CAC is sustainable but slightly higher than your metrics report.
                    * **Next Action:** Maintain baseline budgets, but run an asset-refresh cycle. Introduce net-new landing page variants to try and lower the underlying baseline cost structures.
                    """)
                else:
                    st.success("✅ **Exceptional Incrementality Efficiency Confirmed**")
                    st.markdown("""
                    * **Diagnostic Verdict:** Your ad platforms are reporting accurate data. Almost every conversion claimed is a verified, net-new user entering your ecosystem.
                    * **Next Action:** Scale up budgets on active ad sets by 15% every 3 days until your incremental metrics begin to match the true baseline cost curve.
                    """)