#!/usr/bin/env python3

import time
import json
import re
import requests
from datetime import datetime
from bs4 import BeautifulSoup


BASE_URL = "http://192.168.168.20:5000"
USERNAME = "test"
PASSWORD = "test123"
COLLECTION_ID = "0dec8961-8248-4c96-8056-34a8c00b0a2f"
MODEL = "qwen3:4b"

session = requests.Session()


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
        raise Exception("Login failed. Check username/password.")

    print("Login successful")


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

    return {
        "id": match.group(1),
        "publication_date": match.group(2),
        "title": match.group(3).replace("_", " "),
        "filename": filename,
    }


def clean_fast_search_results(data):
    cleaned_results = []

    for item in data.get("results", []):
        filename = item.get("title", "")
        parsed = parse_filename(filename)

        cleaned_results.append({
            "id": parsed["id"],
            "publication_date": parsed["publication_date"],
            "title": parsed["title"],
            "filename": parsed["filename"],
            "similarity": float(item.get("similarity") or 0),
        })

    def sort_key(result):
        try:
            pub_date = datetime.strptime(result["publication_date"], "%Y-%m-%d")
        except Exception:
            pub_date = datetime.min

        return pub_date, result["similarity"]

    cleaned_results.sort(key=sort_key, reverse=True)

    return {
        "query": data.get("query"),
        "count": len(cleaned_results),
        "results": cleaned_results,
    }


# -------------------------
# FAST SEARCH CLIENT
# -------------------------

def fast_search(api_csrf):
    while True:
        query = input("\nFast search query, or type 'back': ").strip()

        if query.lower() in {"back", "b"}:
            break

        if not query:
            print("Query cannot be empty.")
            continue

        try:
            limit_text = input("Limit [50]: ").strip()
            limit = int(limit_text) if limit_text else 50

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

            print("\nStatus:", response.status_code)

            try:
                raw_data = response.json()
                cleaned_data = clean_fast_search_results(raw_data)
                print(json.dumps(cleaned_data, indent=2, ensure_ascii=False))
            except Exception:
                print(response.text)

        except Exception as e:
            print("\nFast search error:")
            print(e)


# -------------------------
# NORMAL RESEARCH CLIENT
# -------------------------

def start_research(api_csrf, query):
    payload = {
        "query": query,
        "model": MODEL,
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
        headers={
            "X-CSRF-Token": api_csrf,
            "Content-Type": "application/json",
        },
        timeout=60,
    )

    response.raise_for_status()
    return response.json()


def get_status(research_id):
    response = session.get(
        f"{BASE_URL}/api/research/{research_id}/status",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def get_report(research_id):
    response = session.get(
        f"{BASE_URL}/api/report/{research_id}",
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def extract_sources(report):
    text = report.get("content", "") or report.get("summary", "")

    if "## ALL SOURCES:" in text:
        text = text.split("## ALL SOURCES:", 1)[1]

    md_files = re.findall(r"(\d+_\d{4}-\d{2}-\d{2}_.+?\.md)", text)

    seen = set()
    unique_files = []

    for filename in md_files:
        if filename not in seen:
            unique_files.append(filename)
            seen.add(filename)

    return unique_files


def sort_sources_by_date(sources, descending=True):
    def extract_date(filename):
        match = re.search(r"(\d{4}-\d{2}-\d{2})", filename)
        if match:
            return datetime.strptime(match.group(1), "%Y-%m-%d")
        return datetime.min

    return sorted(sources, key=extract_date, reverse=descending)


def wait_for_result(research_id):
    while True:
        status = get_status(research_id)
        current_status = status.get("status")

        print("Status:", current_status)

        if current_status == "completed":
            report = get_report(research_id)
            sources = extract_sources(report)
            sources = sort_sources_by_date(sources, descending=True)

            return {
                "status": "completed",
                "research_id": research_id,
                "sources": sources,
            }

        if current_status == "failed":
            return {
                "status": "failed",
                "research_id": research_id,
                "details": status,
            }

        time.sleep(3)


def research_client(api_csrf):
    while True:
        query = input("\nResearch query, or type 'back': ").strip()

        if query.lower() in {"back", "b"}:
            break

        if not query:
            print("Query cannot be empty.")
            continue

        try:
            research = start_research(api_csrf, query)
            research_id = research.get("research_id") or research.get("id")

            if not research_id:
                result_json = {
                    "status": "error",
                    "message": "Could not find research ID",
                    "response": research,
                }
            else:
                result_json = wait_for_result(research_id)

            print("\nFinal result in JSON:")
            print(json.dumps(result_json, indent=2, ensure_ascii=False))

        except Exception as e:
            result_json = {
                "status": "error",
                "message": str(e),
            }

            print("\nFinal result in JSON:")
            print(json.dumps(result_json, indent=2, ensure_ascii=False))


# -------------------------
# MAIN MENU
# -------------------------

def main():
    print("LDR Client")
    print("=" * 40)
    print("Server:", BASE_URL)

    try:
        login()
        api_csrf = get_api_csrf()
        print("API CSRF ready")
    except Exception as e:
        print("\nStartup error:")
        print(e)
        input("\nPress Enter to close...")
        return

    while True:
        print("\nChoose mode:")
        print("1. Fast Search")
        print("2. Normal Research Client")
        print("3. Exit")

        choice = input("\nEnter choice: ").strip()

        if choice == "1":
            fast_search(api_csrf)
        elif choice == "2":
            research_client(api_csrf)
        elif choice == "3":
            print("Exiting.")
            break
        else:
            print("Invalid choice.")

    input("\nPress Enter to close...")


if __name__ == "__main__":
    main()