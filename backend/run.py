"""Start the API:  python run.py   (port 8000). The pages: `npm run dev` in frontend/, then http://localhost:5173"""
import webbrowser

import uvicorn

if __name__ == "__main__":
    try:
        webbrowser.open("http://localhost:5173/")   # the frontend dev server (it passes the API on to here)
    except Exception:
        pass
    # log_config=None: the app sets up its own logs (app/infrastructure/logs.py)
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, log_config=None, access_log=False)
