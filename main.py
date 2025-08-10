from fastapi import FastAPI
from apscheduler.schedulers.background import BackgroundScheduler
from monitor import run_monitor

app = FastAPI()
scheduler = BackgroundScheduler()
scheduler.add_job(run_monitor, "interval", hours=4)
scheduler.start()

@app.get("/")
def home():
    return {"status": "Masoneilan Price Tracker Running"}

@app.get("/run-once")
def run_once():
    run_monitor()
    return {"status": "Monitor executed once"}