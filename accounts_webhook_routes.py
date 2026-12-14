import os
from fastapi import APIRouter, Request, HTTPException
from accounts_webhook_inbox import receive_notification
from accounts_webhooks import diagnose_input_counts

def build_webhook_router():
    router=APIRouter()
    @router.post("/payments/webhook",status_code=200)
    def webhook(request: Request):
        if os.environ.get("ESTOA_MP_MODE")!="sandbox" or os.environ.get("ESTOA_WEBHOOK_PREVIEW")!="true":
            raise HTTPException(404)
        ids=request.query_params.getlist("data.id")
        request_ids=request.headers.getlist("x-request-id")
        signatures=request.headers.getlist("x-signature")
        if len(ids)!=1 or len(request_ids)!=1 or len(signatures)!=1:
            diagnose_input_counts(len(ids), len(request_ids), len(signatures))
        if len(ids)!=1:
            raise HTTPException(400,"Invalid resource identifier")
        if len(request_ids)!=1 or len(signatures)!=1:
            raise HTTPException(401,"Invalid signature")
        try:
            receive_notification(ids[0],request_ids[0],signatures[0])
        except PermissionError:
            raise HTTPException(401,"Invalid signature")
        except ValueError:
            raise HTTPException(409,"Notification conflict")
        return {"received":True}
    return router
