from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel

from accounts_admin import admin_summary
from accounts_admin_mfa import AdminMFA
from accounts_rate_limits import allow_attempt
from accounts_store import session_account

NO_STORE = {"Cache-Control": "no-store"}
Purpose = Literal["enroll", "verify"]


class Assertion(BaseModel):
    credential: dict


def build_admin_router(origin):
    mfa = AdminMFA(origin)
    router = APIRouter(prefix="/admin")
    bearer = HTTPBearer(auto_error=False)

    def authenticated(response: Response, auth: HTTPAuthorizationCredentials = Depends(bearer)):
        response.headers.update(NO_STORE)
        account_id = session_account(auth.credentials) if auth else None
        if account_id is None:
            raise HTTPException(401, "Authentication required", headers=NO_STORE)
        return auth.credentials, account_id

    def throttled(session=Depends(authenticated)):
        if not allow_attempt("admin_mfa", str(session[1])):
            raise HTTPException(429, "Too many attempts", headers=NO_STORE)
        return session[0]

    @router.get("/summary")
    def summary(session=Depends(authenticated)):
        try:
            return admin_summary(session_token=session[0])
        except PermissionError:
            raise HTTPException(403, "Administrative access required", headers=NO_STORE)

    @router.post("/mfa/{purpose}/begin")
    def begin(purpose: Purpose, token=Depends(throttled)):
        try:
            return mfa.begin(token, purpose)
        except PermissionError:
            raise HTTPException(403, "Administrative access required", headers=NO_STORE)

    @router.post("/mfa/{purpose}/finish")
    def finish(purpose: Purpose, assertion: Assertion, token=Depends(throttled)):
        try:
            if mfa.finish(token, purpose, assertion.credential):
                return {"verified": True}
        except PermissionError:
            pass
        raise HTTPException(403, "Administrative verification failed", headers=NO_STORE)

    return router
