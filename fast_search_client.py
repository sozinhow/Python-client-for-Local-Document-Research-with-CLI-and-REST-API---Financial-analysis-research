#!/usr/bin/env python3

import re
import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from bs4 import BeautifulSoup
from datetime import datetime


BASE_URL = "http://192.168.168.20:5000"
USERNAME = "test"
PASSWORD = "test123"
COLLECTION_ID = "0dec8961-8248-4c96-8056-34a8c00b0a2f"


session = requests.Session()
app = FastAPI(title="LDR Fast Search Wrapper")


class SearchRequest(BaseModel):
    query: str
    limit: int = 50


def login():
    login_page = session.get(f"{BASE_URL}/auth/login", timeout=20)
    login_page.raise_for_status()

    soup = BeautifulSoup(login_page.text, "html.parser")
    csrf_input = soup.find("input", {"name": "csrf_token"})

    if not csrf_input:
        raise Exception("Could not find login CSRF token")

    login_csrf = csrf_input["value"]

    response = session.post(
        f"{BASE_URL}/auth/login",
        data={
            "username": USERNAME,
            "password": PASSWORD,
            "csrf_token": login_csrf,
        },
        allow_redirects=True,
        timeout=20,
    )

    response.raise_for_status()

    if "/auth/login" in response.url:
        raise Exception("Login failed")

    return True


def get_api_csrf():
    response = session.get(f"{BASE_URL}/auth/csrf-token", timeout=20)
    response.raise_for_status()
    return response.json()["csrf_token"]


def parse_filename(filename):
    match = re.match(r"^(\d+)_(\d{4}-\d{2}-\d{2})_(.+)\.md$", filename)

    if not match:
        return {
            "id": None,
            "publication_date": None,
            "title": filename,
            "filename": filename,
        }

    title_id = match.group(1)
    publication_date = match.group(2)
    clean_title = match.group(3).replace("_", " ")

    return {
        "id": title_id,
        "publication_date": publication_date,
        "title": clean_title,
        "filename": filename,
    }


def clean_results(data):
    cleaned_results = []

    for item in data.get("results", []):
        filename = item.get("title", "")
        parsed = parse_filename(filename)

        cleaned_results.append(
            {
                "id": parsed["id"],
                "publication_date": parsed["publication_date"],
                "title": parsed["title"],
                "filename": parsed["filename"],
                "similarity": float(item.get("similarity") or 0),
            }
        )

    def sort_key(result):
        try:
            pub_date = datetime.strptime(
                result["publication_date"],
                "%Y-%m-%d"
            )
        except Exception:
            pub_date = datetime.min

        return (
            pub_date,                    # newest date first
            result["similarity"],        # highest similarity first
        )

    cleaned_results.sort(
        key=sort_key,
        reverse=True,
    )

    return {
        "query": data.get("query"),
        "count": len(cleaned_results),
        "results": cleaned_results,
    }

def ldr_fast_search(api_csrf, query, limit=50):
    response = session.post(
        f"{BASE_URL}/library/api/collections/{COLLECTION_ID}/search",
        json={
            "query": query,
            "limit": limit,
        },
        headers={
            "X-CSRF-Token": api_csrf,
            "X-CSRFToken": api_csrf,
            "Content-Type": "application/json",
        },
        timeout=60,
    )

    if response.status_code in (401, 403):
        login()
        api_csrf = get_api_csrf()

        response = session.post(
            f"{BASE_URL}/library/api/collections/{COLLECTION_ID}/search",
            json={
                "query": query,
                "limit": limit,
            },
            headers={
                "X-CSRF-Token": api_csrf,
                "X-CSRFToken": api_csrf,
                "Content-Type": "application/json",
            },
            timeout=60,
        )

    response.raise_for_status()
    return clean_results(response.json())


@app.on_event("startup")
def startup():
    login()


@app.get("/")
def home():
    return {
        "status": "ok",
        "base_url": BASE_URL,
        "collection_id": COLLECTION_ID,
        "endpoints": {
            "fast_search": "/fast-search",
            "docs": "/docs",
        },
    }


@app.post("/fast-search")
def fast_search_endpoint(request: SearchRequest):
    try:
        api_csrf = get_api_csrf()
        return ldr_fast_search(api_csrf, request.query, request.limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "ldr_fast_search_api:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
    )