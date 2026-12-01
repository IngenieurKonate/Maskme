"""Point d'entrée de l'application Streamlit.

Lancement depuis la racine du projet : streamlit run src/app/app.py
"""

import streamlit as st

st.set_page_config(page_title="Maskme", layout="wide")

st.title("Maskme")
st.write("Masquage local des données personnelles avant envoi à un LLM.")
st.write("Choisissez une page dans le menu : **Masquage** ou **Chat**.")
