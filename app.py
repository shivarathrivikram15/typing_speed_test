"""Typing Speed Test - FastHTML interface.   Run:  python app.py"""
from pathlib import Path

from fasthtml.common import *
from starlette.responses import JSONResponse, Response

import typing_core as core

HERE = Path(__file__).parent
CSS = (HERE / "style.css").read_text(encoding="utf-8")
JS = (HERE / "script.js").read_text(encoding="utf-8")

app, rt = fast_app(pico=False, hdrs=(Style(CSS),))


def stat(label, ident, unit=""):
    return Div(Span(label, cls="label"),
               Div(Strong("0", id=ident), Small(unit), cls="value"), cls="stat")


@rt("/")
def get():
    levels = [Button(name.title(), type="button", cls="level", data_level=name)
              for name in core.LEVELS]
    return (
        Title("Typing Speed Test"),
        Main(
            Header(
                Div(H1("Typing Speed Test"),
                    P("Python Hackathon · Batch B-28 · PY-077")),
                Button("Light mode", id="theme", type="button", cls="ghost"),
            ),
            Section(
                Div(Div(*levels, cls="levels"),
                    Span("Timer starts when you type", id="status"), cls="bar"),
                Div(stat("Time", "time", "s"), stat("Speed", "wpm", "WPM"),
                    stat("Accuracy", "acc", "%"), cls="stats"),
                Div(Div(id="progress"), cls="track"),
                Div(id="sentence", aria_label="Sentence to type"),
                Textarea(id="input", rows="3", placeholder="Start typing here...",
                         spellcheck="false", autocomplete="off",
                         autocorrect="off", autocapitalize="off"),
                Div(Button("Finish", id="finish", type="button", cls="primary"),
                    Button("Restart", id="restart", type="button"),
                    Button("New sentence", id="next", type="button"),
                    Span("Enter = finish · Esc = restart", cls="hint"), cls="actions"),
                Div(id="result", role="status"),
                cls="card",
            ),
            Section(
                H2("Your progress"),
                Div(stat("Best score", "best", "WPM"), stat("Average", "average", "WPM"),
                    stat("Avg accuracy", "avgacc", "%"), stat("Attempts", "count"),
                    cls="stats four"),
                Div(id="chart"),
                cls="card",
            ),
            Section(
                Div(H2("Recent attempts"),
                    Div(A("Download CSV", href="/download", cls="btn"),
                        Button("Clear history", id="clear", type="button", cls="danger"),
                        cls="actions"), cls="bar"),
                Div(Table(
                    Thead(Tr(*[Th(h) for h in
                               ("Date", "Level", "WPM", "Accuracy", "Time", "Mistakes")])),
                    Tbody(id="history")), cls="scroll"),
                cls="card",
            ),
        ),
        Script(JS),
    )


@rt("/api/sentence")
def get(level: str = "easy", previous: str = "", repeat: str = ""):
    try:
        return JSONResponse(core.new_round(level, previous, repeat))
    except (OSError, ValueError) as error:
        return JSONResponse({"error": str(error)}, status_code=500)


@rt("/api/start")
async def post(request):
    data = await request.json()
    return JSONResponse({"ok": core.start_round(str(data.get("id", "")))})


@rt("/api/finish")
async def post(request):
    data = await request.json()
    result = core.finish_round(str(data.get("id", "")), str(data.get("typed", ""))[:1000])
    if result is None:
        return JSONResponse({"error": "This round expired. Press Restart."}, status_code=400)
    return JSONResponse(result)


@rt("/api/stats")
def get():
    return JSONResponse(core.stats())


@rt("/api/clear")
def post():
    core.clear_attempts()
    return JSONResponse({"ok": True})


@rt("/download")
def get():
    if core.ATTEMPTS_FILE.exists():
        body = core.ATTEMPTS_FILE.read_text(encoding="utf-8")
    else:
        body = ",".join(core.FIELDS) + "\n"
    return Response(body, media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="attempts.csv"'})


serve(reload=False)
