import secrets
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import store
from .models import ParseIn, Sheet
from .parser import parse_rules, parse_with_ai

STATIC = Path(__file__).resolve().parent.parent / "static"
app = FastAPI(title="Call Sheet")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/", include_in_schema=False)
def editor():
    return FileResponse(STATIC / "editor.html")


@app.get("/s/{sheet_id}", include_in_schema=False)
def view(sheet_id: str):
    return FileResponse(STATIC / "sheet.html")


@app.post("/api/sheets", status_code=201)
def create_sheet(sheet: Sheet):
    sheet_id, token = store.create(sheet.model_dump(mode="json"))
    return {"id": sheet_id, "edit_token": token}


@app.get("/api/sheets/{sheet_id}")
def get_sheet(sheet_id: str):
    found = store.get(sheet_id)
    if not found:
        raise HTTPException(404, "Call sheet not found")
    return found[0]


@app.put("/api/sheets/{sheet_id}")
def update_sheet(sheet_id: str, sheet: Sheet, x_edit_token: str = Header(default="")):
    found = store.get(sheet_id)
    if not found:
        raise HTTPException(404, "Call sheet not found")
    if not secrets.compare_digest(found[1], x_edit_token):
        raise HTTPException(403, "Invalid edit token")
    data = sheet.model_dump(mode="json")
    store.update(sheet_id, data)
    return data


@app.post("/api/parse")
async def parse(body: ParseIn):
    result = await parse_with_ai(body.text, body.default_time)
    source = "ai"
    if result is None:
        result, source = parse_rules(body.text, body.default_time), "rules"
    return {**result, "source": source}
