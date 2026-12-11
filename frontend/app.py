import streamlit as st

from config import BACKEND_URL
from services.api_client import get_infrastructure_status

st.set_page_config(page_title="VeriClaim", page_icon="🛡️", layout="wide")
st.title("VeriClaim — Intelligent Insurance Claim Processing")
st.write(
    "A transparent infrastructure foundation for processing automobile insurance claims."
)
st.subheader("Infrastructure status")
st.caption(f"Status is retrieved from the backend at `{BACKEND_URL}`.")

if st.button("Refresh status", type="primary"):
    st.rerun()

status = get_infrastructure_status()
if not status["backend_available"]:
    st.error(f"Backend unavailable: {status['error']}")
    st.info("The application remains available. Check that the backend service is running.")
else:
    backend, vision, model = st.columns(3)
    with backend:
        st.metric("Backend", "Connected", help="Backend health endpoint responded.")
    with vision:
        st.metric("Vision service", "Connected" if status["vision_available"] else "Unavailable")
    with model:
        st.metric("Vision model", "Available" if status["model_available"] else "Not installed")
    if not status["vision_available"]:
        st.warning("The backend is healthy, but the vision service is currently unavailable.")
    elif not status["model_available"]:
        st.info("The vision service is ready. No model weights are installed yet.")
