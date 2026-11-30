"""View: Chat."""

# Claude is used as pair programmer

import httpx
import streamlit as st

from cvoice_frontend.api_client import chat

st.title("Chat")

# Streamlit runs this whole file again every time the user does something.
# Normal variables are reset each time; st.session_state is kept between runs.

# ============================================================
# STUB START: remove when the upload view sets
# st.session_state["profile_id"] after a successful upload
# ============================================================
# Temporary field so the chat can be tested with the fake profiles
# in vector_store.py (test-anna, test-erik)

st.sidebar.text_input("Profile id (dev only)", key="profile_id", value="test-anna")
# ============================================================
# STUB END
# ============================================================

# Which person we are chatting with. Set by the upload view.
profile_id = st.session_state.get("profile_id")

# Without a profile there is nothing to chat with, so stop drawing the page here

if not profile_id:
    st.info("Upload a CV first to start chatting.")
    st.stop()
    
# First run, or a new profile: start with an empty history.
# Without the profile check, a new person would get the previous person's chat.

if st.session_state.get("chat_profile_id") != profile_id:
    st.session_state["messages"] = []
    st.session_state["chat_profile_id"] = profile_id
    
# Draw all earlier messages. Each is {"role": "user" or "assistant", "content": "..."}
for message in st.session_state["messages"]:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        
# st.chat_input returns the text when the user presses enter, otherwise None
question = st.chat_input("Ask me something")

if question:
    
    # Copy the history before a new questions i added.
    history = list(st.session_state["messages"])
    
    # Show the question and save it in the history
    st.session_state["messages"].append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
        
    with st.chat_message("assistant"):
        try:
            # Show a spinner while the backend and the language model work
            with st.spinner("Thinking..."):
                answer = chat(profile_id, question, history)
        except httpx.HTTPError as error:
            
            # Backend down, timeout or an error answer: show it and remove the
            # question again, so the history only holds answered questions
            st.error(f"Could not get an answer: {error}")
            st.session_state["messages"].pop()
            
        else:
            # Only runs if there was no error: show and save the answer
            st.markdown(answer)
            st.session_state["messages"].append({"role": "assistent", "content": answer})
            
            
    