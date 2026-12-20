import sys
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.langflow_api import ask_salesintel

st.set_page_config(page_title="SalesIntel AI",page_icon="📊",layout="wide")
st.title("SalesIntel AI")
st.caption("AI Sales Analysis Workbench • Shipped sales only")
uploaded=st.sidebar.file_uploader("Upload sales CSV",type=["csv"])
try:
    frame=pd.read_csv(uploaded if uploaded is not None else ROOT/"data"/"sample_sales.csv")
    frame.columns=frame.columns.str.strip().str.upper()
    required={"ORDERDATE","PRODUCTLINE","SALES","STATUS"}
    missing=required-set(frame.columns)
    if missing:
        st.error("Missing required columns: "+", ".join(sorted(missing)))
        st.stop()
    if frame.empty or len(frame)>5000:
        st.error("Please upload a CSV with 1–5,000 rows.")
        st.stop()
    frame["ORDERDATE"]=pd.to_datetime(frame["ORDERDATE"],errors="coerce")
    frame["SALES"]=pd.to_numeric(frame["SALES"],errors="coerce")
    if frame[list(required)].isna().any().any() or not frame["SALES"].map(lambda x:abs(x)!=float("inf")).all():
        st.error("A required value is missing or invalid. Check the CSV and try again.")
        st.stop()
    frame["STATUS"]=frame["STATUS"].astype(str).str.strip()
    frame["PRODUCTLINE"]=frame["PRODUCTLINE"].astype(str).str.strip()
    if (frame["STATUS"]=="").any() or (frame["PRODUCTLINE"]=="").any():
        st.error("PRODUCTLINE and STATUS cannot be blank.")
        st.stop()
except Exception as exc:
    st.error("Cannot read the CSV: "+str(exc))
    st.stop()

shipped=frame[frame["STATUS"].str.lower()=="shipped"].copy()
cancelled=frame[frame["STATUS"].str.lower()=="cancelled"]
shipped["MONTH"]=shipped["ORDERDATE"].dt.strftime("%Y-%m")
monthly=shipped.groupby("MONTH",as_index=False)["SALES"].sum()
products=shipped.groupby("PRODUCTLINE",as_index=False)["SALES"].sum().sort_values("SALES",ascending=False)
a,b,c,d=st.columns(4)
a.metric("Shipped revenue",f"${shipped['SALES'].sum():,.2f}")
b.metric("Shipped orders",len(shipped))
c.metric("Cancelled orders",len(cancelled))
d.metric("Cancelled sales excluded",f"${cancelled['SALES'].sum():,.2f}")
left,right=st.columns(2)
with left:
    st.plotly_chart(px.line(monthly,x="MONTH",y="SALES",markers=True,title="Monthly shipped sales"),use_container_width=True)
with right:
    st.plotly_chart(px.bar(products,x="PRODUCTLINE",y="SALES",title="Product line contribution"),use_container_width=True)
with st.expander("Dataset and dashboard summaries"):
    st.dataframe(frame,use_container_width=True)
    st.dataframe(monthly,use_container_width=True)
    st.dataframe(products,use_container_width=True)
st.divider()
st.header("SalesIntel AI Assistant")
st.caption("Ask about monthly trends, product-line declines, total revenue or business rules.")
with st.form("sales_form"):
    question=st.text_area("Your sales question","Which product line lost the most shipped sales from September to October 2025?")
    search=st.checkbox("Search the web (optional)",value=False,help="Only a public U.S. Census retail query will be sent to Exa.")
    submit=st.form_submit_button("Analyze",type="primary")
if submit:
    if not question.strip():
        st.warning("Enter a question.")
        st.stop()
    records=frame.copy()
    records["ORDERDATE"]=records["ORDERDATE"].dt.strftime("%Y-%m-%d")
    records=records.astype(object).where(pd.notna(records),None)
    # Send only needed columns; never include unrelated CSV fields.
    keep=["ORDERDATE","PRODUCTLINE","SALES","STATUS"]+(["COST"] if "COST" in records.columns else [])
    payload={"question":question.strip(),"search":bool(search),"rows":records[keep].to_dict(orient="records")}
    try:
        with st.spinner("Langflow is analyzing your request..."):
            result=ask_salesintel(payload)
        if result.get("status")!="ok":
            st.warning(result.get("finding","Unable to complete analysis."))
        else:
            st.subheader("Analysis result")
            st.success(result.get("finding",""))
            rows=result.get("table",[])
            if rows:
                table=pd.DataFrame(rows)
                st.dataframe(table,use_container_width=True,hide_index=True)
                if "month" in table and "sales" in table:
                    st.plotly_chart(px.line(table,x="month",y="sales",markers=True,title="Selected monthly trend"),use_container_width=True)
                elif "product" in table:
                    periods=result.get("comparison_months",[])
                    if len(periods)==2:
                        st.plotly_chart(px.bar(table,x="product",y=periods,barmode="group",title="Selected product-line comparison"),use_container_width=True)
            st.info("Calculation rule: "+result.get("rule","REF-001"))
        st.subheader("Retrieved references")
        for source in result.get("sources",[]):
            st.write(source["id"]+" — "+source["title"])
        if result.get("retrieved_excerpts"):
            with st.expander("Retrieved reference excerpts"):
                st.text(result["retrieved_excerpts"])
        else:
            st.warning("No retrieved excerpts. Check the SalesIntel_Knowledge ingestion.")
        st.subheader("Market context")
        market=result.get("market_context",{})
        st.caption(market.get("status","Not available")+f" • Web requests: {market.get('web_search_requests',0)}")
        for source in market.get("sources",[]):
            st.markdown("**"+source["title"]+"**")
            st.write(source["url"])
            st.write(source["excerpt"])
    except Exception as exc:
        st.error(f"Langflow request failed: {exc}. Check URL, imported flow ID, credentials, and knowledge base.")
