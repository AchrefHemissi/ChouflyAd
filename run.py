"""Start the studio:  python run.py   then open http://127.0.0.1:8000"""
import webbrowser

import uvicorn

if __name__ == "__main__":
    try:
        webbrowser.open("http://127.0.0.1:8000/")
    except Exception:
        pass
    # log_config=None: the app sets up its own logs (app/infrastructure/logs.py)
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, log_config=None, access_log=False)
