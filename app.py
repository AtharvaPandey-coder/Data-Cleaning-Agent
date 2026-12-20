import os
from dotenv import load_dotenv
from langgraph.graph import StateGraph,START,END
from pydantic import BaseModel,Field
from typing import TypedDict,Any
import pandas as pd
import numpy as np
from langchain_google_genai import ChatGoogleGenerativeAI
import streamlit as st


#Settings
load_dotenv()
model=ChatGoogleGenerativeAI(model='gemini-2.5-flash',google_api_key=os.getenv('GEMINI_API_KEY'))
MAX_ATTEMPTS=5


#State
class State(TypedDict):
    df:Any
    cleaned_df:Any
    profile:str
    code:str
    attempts:int
    error:str
    report:str

    













