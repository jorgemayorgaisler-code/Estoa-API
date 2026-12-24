"""Optional SMTP delivery. No credentials or tokens in logs."""
import os
import json
from urllib.request import Request, urlopen
import ssl
import smtplib
from email.message import EmailMessage

def send_code(email,token,purpose):
    if purpose not in ("verify","reset"):
        raise ValueError("Unknown purpose")
    if os.environ.get("ESTOA_MAIL_PROVIDER") == "resend":
        if os.environ.get("ESTOA_MP_MODE") != "sandbox":
            raise RuntimeError("Resend preview requires sandbox mode")
        subject = "ESTOA: verifica tu cuenta" if purpose == "verify" else "ESTOA: recupera tu contraseña"
        body = {"from": os.environ["ESTOA_RESEND_FROM"], "to": [email],
                "subject": subject, "text": "Tu código ESTOA es: "+token+"\nVence en 30 minutos. Si no solicitaste este código, ignora este mensaje."}
        request = Request("https://api.resend.com/emails", data=json.dumps(body).encode("utf-8"),
                          headers={"Authorization": "Bearer "+os.environ["ESTOA_RESEND_API_KEY"],
                                   "Content-Type": "application/json", "User-Agent": "ESTOA/1.0"}, method="POST")
        with urlopen(request, timeout=10) as response:
            if not 200 <= response.status < 300:
                raise RuntimeError("Email delivery failed")
        return
    host=os.environ["ESTOA_SMTP_HOST"]
    sender=os.environ["ESTOA_SMTP_FROM"]
    user=os.environ["ESTOA_SMTP_USER"]
    password=os.environ["ESTOA_SMTP_PASSWORD"]
    msg=EmailMessage()
    msg["From"]=sender
    msg["To"]=email
    msg["Subject"]="ESTOA: verifica tu cuenta" if purpose=="verify" else "ESTOA: recupera tu contraseña"
    msg.set_content("Tu código ESTOA es: "+token+"\nVence en 30 minutos. Si no solicitaste este código, ignora este mensaje.")
    with smtplib.SMTP_SSL(host,int(os.environ.get("ESTOA_SMTP_PORT","465")),timeout=10,context=ssl.create_default_context()) as smtp:
        smtp.login(user,password)
        smtp.send_message(msg)
