#!/usr/bin/env python3
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import requests
from bs4 import BeautifulSoup
import json
import re
import time

BASE_URL = "http://192.168.168.20:5000"  # Replace with your LDR server IP
USERNAME = "test"
PASSWORD = "test123"

session = requests.Session()
app = FastAPI(title="LDR API Wrapper")

class QueryRequest(BaseModel):
    query: str

# --- Login and CSRF ---
def login():
    login_page = session.get(f"{BASE_URL}/auth/login")
    soup = BeautifulSoup(login_page.text, "html.parser")
    csrf_input = soup.find("input", {"name": "csrf_token"})
    if not csrf_input:
        raise Exception("Could not find login CSRF token")
    login_csrf = csrf_input["value"]
    response = session.post(
        f"{BASE_URL}/auth/login",
        data={"username": USERNAME, "password": PASSWORD, "csrf_token": login_csrf},
        allow_redirects=True,
    )
    if response.status_code != 200 or "/auth/login" in response.url:
        raise Exception("Login failed")
    return True

def get_api_csrf():
    response = session.get(f"{BASE_URL}/auth/csrf-token")
    response.raise_for_status()
    return response.json()["csrf_token"]

# --- Research ---
def start_research(api_csrf, query):
    payload = {
        "query": query,
        "model": "qwen3:4b",
        "search_engines": ["Local RAG"],
        "iterations": 3,
        "questions_per_iteration": 5,
        "temperature": 0.7,
        "local_context": 32768,
        "web_context": 2000,
    }
    response = session.post(
        f"{BASE_URL}/api/start_research",
        json=payload,
        headers={"X-CSRF-Token": api_csrf, "Content-Type": "application/json"},
    )
    response.raise_for_status()
    return response.json()

def get_status(research_id):
    response = session.get(f"{BASE_URL}/api/research/{research_id}/status")
    response.raise_for_status()
    return response.json()

def get_report(research_id):
    response = session.get(f"{BASE_URL}/api/report/{research_id}")
    response.raise_for_status()
    return response.json()

def extract_sources(report):
    text = report.get("content", "") or report.get("summary", "")
    if "## ALL SOURCES:" in text:
        text = text.split("## ALL SOURCES:", 1)[1]
    md_files = re.findall(r"(\d{4}-\d{2}-\d{2}_.+?\.md)", text)
    seen = set()
    md_files = [x for x in md_files if not (x in seen or seen.add(x))]
    return md_files

def sort_sources_by_date(sources, descending=True):
    def extract_date(filename):
        match = re.match(r"(\d{4}-\d{2}-\d{2})", filename)
        if match:
            from datetime import datetime
            return datetime.strptime(match.group(1), "%Y-%m-%d")
        return None
    return sorted([s for s in sources if extract_date(s)], key=extract_date, reverse=descending)

def wait_for_result(research_id):
    while True:
        status = get_status(research_id)
        if status.get("status") == "completed":
            report = get_report(research_id)
            sources = extract_sources(report)
            sources = sort_sources_by_date(sources, descending=True)
            return {"research_id": research_id, "sources": sources}
        if status.get("status") == "failed":
            return {"research_id": research_id, "sources": [], "error": "Research failed"}
        time.sleep(3)

# --- API Endpoint ---
@app.post("/research")
def research_endpoint(request: QueryRequest):
    try:
        login()
        api_csrf = get_api_csrf()
        research = start_research(api_csrf, request.query)
        research_id = research.get("research_id") or research.get("id")
        if not research_id:
            raise HTTPException(status_code=500, detail="Could not find research ID")
        result = wait_for_result(research_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))