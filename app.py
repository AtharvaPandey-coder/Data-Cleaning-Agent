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

#getting the code 
class Cleaningcode(TypedDict):
    code:str=Field(description='Python code that defines clean(df).No imports No markdown fences')
    explaination:str=Field(description='one line or one senteces explaination like what the code does')

cleaningcode_llm=model.with_structured_output(Cleaningcode)


#State
class State(TypedDict):
    df:Any
    cleaned_df:Any
    profile:str
    code:str
    attempts:int
    error:str
    report:str















