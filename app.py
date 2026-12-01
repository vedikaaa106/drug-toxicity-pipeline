"""Streamlit Web UI for Drug-Toxicity Extraction & Knowledge Graph Generation."""
import json
import os
import sys
import streamlit as st
import streamlit.components.v1 as components

# Ensure src/ is on sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from predict_paper import extract_single
from build_graph import build, export
from pubmed import fetch_records

st.set_page_config(page_title="Drug-Tox Knowledge Graph", page_icon="🧬", layout="wide")

st.title("🧬 Drug-Toxicity Literature Mining & Knowledge Graph Explorer")
st.markdown("Input any biomedical paper or abstract to automatically extract the causal toxicity chain (**Drug → Target → Mechanism → Toxicity**) and render an interactive Knowledge Graph.")

with st.sidebar:
    st.header("⚙️ Configuration")
    base_url = st.text_input("Ollama Base URL", value="http://localhost:11434/v1")
    model_name = st.text_input("Model Name", value="qwen2.5:7b-instruct")
    st.markdown("---")
    st.markdown("### Pre-loaded Examples")
    if st.button("Load Flucloxacillin & HLA (PMID 41516355)"):
        st.session_state["pmid_input"] = "41516355"
    if st.button("Load Atorvastatin & CYP3A (PMID 41677906)"):
        st.session_state["pmid_input"] = "41677906"
    if st.button("Load Amiodarone NASH (PMID 26436351)"):
        st.session_state["pmid_input"] = "26436351"

tab1, tab2 = st.tabs(["🔍 By PubMed ID", "✍️ Paste Custom Title & Abstract"])

title_input = ""
abstract_input = ""
pmid_val = "custom_paper"

with tab1:
    pmid_val = st.text_input("Enter PubMed ID (PMID):", value=st.session_state.get("pmid_input", "41516355"))
    if st.button("Fetch Abstract from PubMed"):
        with st.spinner(f"Fetching PMID {pmid_val} from NCBI..."):
            try:
                recs = list(fetch_records([pmid_val]))
                if recs:
                    st.session_state["fetched_title"] = recs[0]["title"]
                    st.session_state["fetched_abstract"] = recs[0]["abstract"]
                    st.success("Successfully fetched abstract!")
                else:
                    st.error(f"Could not find PubMed record for PMID {pmid_val}")
            except Exception as e:
                st.error(f"Error fetching from PubMed: {e}")

    title_input = st.session_state.get("fetched_title", "")
    abstract_input = st.session_state.get("fetched_abstract", "")
    if title_input:
        st.markdown(f"**Title**: *{title_input}*")
    if abstract_input:
        with st.expander("View Fetched Abstract Text", expanded=False):
            st.write(abstract_input)

with tab2:
    custom_title = st.text_input("Paper Title", value="")
    custom_abstract = st.text_area("Abstract Text", height=200, placeholder="Paste PubMed abstract text here...")
    if custom_abstract:
        title_input = custom_title
        abstract_input = custom_abstract
        pmid_val = "pasted_text"

st.markdown("---")

if st.button("🚀 Extract Toxicity Chain & Build Knowledge Graph", type="primary", use_container_width=True):
    if not abstract_input.strip():
        st.warning("Please fetch or paste an abstract text before analyzing.")
    else:
        with st.spinner("Analyzing text with local LLM (extracting causal chains and verifying evidence)..."):
            try:
                res = extract_single(title_input, abstract_input, pmid=pmid_val, base_url=base_url, model=model_name)
                records = res.get("records", [])

                if not records:
                    st.info("No drug-induced liver injury or hepatotoxicity mechanisms were found in this text.")
                else:
                    st.success(f"Successfully extracted {len(records)} Causal Toxicity Chain(s)!")

                    # Display Causal Chains
                    st.subheader("📋 Extracted Causal Chains")
                    for i, r in enumerate(records, 1):
                        drug = r.get("drug", "Unknown Drug")
                        targets = ", ".join(r.get("target_or_gene", [])) or "None identified"
                        mech = r.get("mechanism_or_pathway") or "Not reported"
                        tox = r.get("toxicity") or "Liver injury"
                        ev = r.get("evidence_sentence") or ""
                        verified = r.get("evidence_verified", False)

                        with st.container():
                            col1, col2 = st.columns([1, 4])
                            with col1:
                                st.markdown(f"### Chain {i}")
                                st.markdown(f"**Drug**: `{drug}`")
                                st.markdown(f"**Toxicity**: `{tox}`")
                                if verified:
                                    st.markdown("🟢 **Evidence Verified**")
                                else:
                                    st.markdown("🟡 **Unverified Evidence**")
                            with col2:
                                st.markdown(
                                    f"""
                                    <div style="background-color:#f0f2f6; padding:15px; border-radius:8px; margin-bottom:10px;">
                                      <b>Causal Pathway:</b><br>
                                      💊 <b>Drug:</b> {drug} &nbsp; ➔ &nbsp; 🎯 <b>Targets/Genes:</b> {targets} &nbsp; ➔ &nbsp; ⚙️ <b>Mechanism:</b> {mech} &nbsp; ➔ &nbsp; 🏥 <b>Outcome:</b> {tox}
                                      <hr style="margin:8px 0;">
                                      <b>Verbatim Text Evidence:</b><br>
                                      <i>"{ev}"</i>
                                    </div>
                                    """,
                                    unsafe_allow_html=True,
                                )

                    # Build and Render Knowledge Graph
                    st.markdown("---")
                    st.subheader("🕸️ Interactive Causal Knowledge Graph")
                    out_prefix = os.path.join("outputs", f"app_graph_{pmid_val}")
                    os.makedirs("outputs", exist_ok=True)
                    G = build([res])
                    export(G, out_prefix)
                    html_path = out_prefix + ".html"

                    if os.path.exists(html_path):
                        with open(html_path, "r", encoding="utf-8") as f:
                            graph_html = f.read()
                        components.html(graph_html, height=650, scrolling=True)

                        with open(html_path, "rb") as f:
                            st.download_button(
                                label="💾 Download Interactive Graph (HTML)",
                                data=f,
                                file_name=f"toxicity_graph_{pmid_val}.html",
                                mime="text/html",
                            )
            except Exception as e:
                st.error(f"Error during analysis: {e}")
