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


## Profile Data
#First st node -- For giving the overview of the column to the llm 
def profile_data(state:State):
    df=state['df']
    lines=[
        f"Shape{df.shape} of the dataframe"
        f"Duplicated rows {int(df.duplicated().sum())}"
        "Columns : dtype | nulls | name |unique|examples"
    ]

    for col in df.columns:
        dtype=df[col].dtype
        nulls=int(df[col].isnull().sum())
        unique=df[col].nunique()
        examples=df[col].dropna().astype(str).unique()[:5].tolist()

        lines.append(
            f"-col{col} unique {unique} ,examples{examples} , nulls {nulls} and dtype {dtype}"
        )

    return {"profile":"\n".join(lines),"attempts":0,"error":""}


# second Node -> writing code
def write_code(state:State):
    prompt = f"""You are a data cleaning expert.
Write a Python function named clean(df) that takes a pandas DataFrame
and returns a cleaned DataFrame.

Data profile:
{state['profile']}

Rules:
- Use only pd (pandas) and np (numpy). They are already imported. Do NOT import anything.
- Remove duplicate rows.
- Fix wrong dtypes (numbers stored as text, dates stored as text).
- Fix inconsistent text first (for example 'ERROR' and 'UNKNOWN' should become missing values).
- Fill missing values so NO nulls remain (numbers: median, text: 'Unknown').
"""
    if state['error']:
        prompt=f"""
your previous code
{state['code']}

and the error 
{state['error']}
Fix the code so the problem will be solved.
"""
        result=cleaningcode_llm.invoke(prompt)
        return{"code":result.code,"attempts":state['attempts'] + 1}


        
def run_code(state:State):
    code=state['code']

    
    
    
    namespace={'np':np,'pd':pd}
    try:

        exec(code,namespace)
        cleaned=namespace['clean'](state['df'].copy())
        if not isinstance(cleaned,pd.DataFrame):
            raise ValueError("clean(df) must return a pandas DataFrame")
        return {"cleaned_df":cleaned,"error":""}
    except Exception as e:
        return {'cleaned_df':None,"error":f"{type(e).__name__} :{e}"}

class review(BaseModel):
    problems:list[str]=Field(description='Real remaining data problems. Empty list if the data is clean')

review_llm=model.with_structured_output(review)














