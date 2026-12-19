"""Azure Functions v2 HTTP and timer entry points."""
import json
import azure.functions as func
import warehouse
from app import app as flask_app, storage

app = func.FunctionApp()
http = func.WsgiMiddleware(flask_app.wsgi_app)


@app.function_name(name="PublishNow")
@app.route(route="ops/publish", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def publish_now(req: func.HttpRequest) -> func.HttpResponse:
    return func.HttpResponse(json.dumps(warehouse.publish(storage(), "Manual")),
                             mimetype="application/json")


@app.function_name(name="FolioWeb")
@app.route(route="{*path}", methods=["GET", "POST", "HEAD"], auth_level=func.AuthLevel.ANONYMOUS)
def web(req: func.HttpRequest, context: func.Context) -> func.HttpResponse:
    return http.handle(req, context)


@app.function_name(name="PublishWarehouse")
@app.timer_trigger(schedule="%FOLIO_SCHEDULE%", arg_name="tick",
                   run_on_startup=False, use_monitor=True)
def scheduled(tick: func.TimerRequest):
    warehouse.publish(storage(), "Scheduled")
