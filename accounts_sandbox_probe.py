"""Read-only diagnostic for sandbox credentials; never logs secrets."""
from accounts_payments import provider_request

def main():
    try:
        user=provider_request("/users/me")
        if str(user.get("id"))!="3753384627" or "test_user" not in user.get("tags",[]):
            raise RuntimeError("Unexpected seller")
        print("Sandbox seller identity verified")
    except Exception as exc:
        print("Sandbox identity check failed:",type(exc).__name__,getattr(exc,"code",""))
if __name__=="__main__":
    main()
