import streamlit as st
import subprocess
import os

from book_reviewer import review_book

st.set_page_config(page_title="Book Reviewer Chatbot", layout="centered")
st.title("📚 Book Reviewer Chatbot")
st.write("Hello! I'm a polite book reviewer bot. I can help you find and review a book from your library.")

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

book_input = st.text_input("Which book would you like me to review?", key="book_name")

if st.button("Start Review"):
    if not book_input.strip():
        st.warning("Please enter a book name or query.")
    else:
        st.session_state.chat_history.append(("user", f"I want to review: {book_input}"))
        st.session_state.chat_history.append(("bot", "Got it! I am searching for your book now..."))

        try:
            review_text = review_book(book_name=book_input, base_url= "http://127.0.0.1:8000/api")
            st.session_state.chat_history.append(("bot", "Great news! I've generated a review for you."))
            st.session_state.chat_history.append(("bot", review_text))
        except Exception as e:
            error_msg = str(e)
            st.session_state.chat_history.append(("bot", f"Sorry, I encountered an issue: {error_msg}"))

st.markdown("---")
if st.session_state.chat_history:
    for sender, message in st.session_state.chat_history:
        if sender == "user":
            st.markdown(f"**You:** {message}")
        else:
            st.markdown(f"**Bot:** {message}")

st.markdown("---")
st.write("Thanks for using the Book Reviewer Chatbot. For best results, make sure your `mcp_server` is running and your `OPENAI_API_KEY` is configured.")
