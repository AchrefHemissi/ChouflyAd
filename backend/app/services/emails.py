"""The emails the app sends, in French, English and Arabic: a subject, a plain-text version and a simple branded
HTML version (the brand colors of docs/assets/README.md). Email apps show HTML very unevenly: tables, inline
styles, no images, so it looks the same in Gmail, Outlook and on a phone."""
from html import escape

LANGS = ("fr", "en", "ar")

RESET = {
    "fr": {
        "subject": "Choisissez un nouveau mot de passe",
        "hello": "Bonjour {name},",
        "body": "Quelqu'un (vous, sans doute) a demandé à changer le mot de passe de votre compte chouflyAd.",
        "button": "Choisir un nouveau mot de passe",
        "expires": "Ce lien fonctionne une seule fois, pendant {minutes} minutes.",
        "not_you": "Ce n'est pas vous ? Ignorez cet email : votre mot de passe ne change pas.",
    },
    "en": {
        "subject": "Choose a new password",
        "hello": "Hello {name},",
        "body": "Someone (probably you) asked to change the password of your chouflyAd account.",
        "button": "Choose a new password",
        "expires": "This link works once, for {minutes} minutes.",
        "not_you": "Not you? Ignore this email: your password doesn't change.",
    },
    "ar": {
        "subject": "اختر كلمة مرور جديدة",
        "hello": "مرحبًا {name}،",
        "body": "طلب أحدهم (أنت على الأرجح) تغيير كلمة مرور حسابك على chouflyAd.",
        "button": "اختر كلمة مرور جديدة",
        "expires": "يعمل هذا الرابط مرة واحدة فقط، لمدة {minutes} دقيقة.",
        "not_you": "لست أنت؟ تجاهل هذا البريد: كلمة مرورك لن تتغيّر.",
    },
}

GRAPHITE, JASMINE, ZELLIGE, ZELLIGE_DEEP, MUTED = "#0F1011", "#F6F7F2", "#1FC7B0", "#12917F", "#5C6157"


def password_reset(lang: str, name: str, link: str, minutes: int) -> dict:
    """{"subject", "text", "html"} for the "choose a new password" email."""
    lang = lang if lang in LANGS else "fr"
    w = {k: v.format(name=name or "", minutes=minutes) for k, v in RESET[lang].items()}
    if not name:                                   # "Bonjour ," reads badly: drop the name and its comma
        w["hello"] = {"fr": "Bonjour,", "en": "Hello,", "ar": "مرحبًا،"}[lang]
    text = f"{w['hello']}\n\n{w['body']}\n\n{w['button']}:\n{link}\n\n{w['expires']}\n{w['not_you']}\n\n— chouflyAd\n"
    return {"subject": w["subject"], "text": text, "html": _html(lang, w, link)}


def _html(lang: str, w: dict, link: str) -> str:
    rtl = lang == "ar"
    e = {k: escape(v) for k, v in w.items()}
    href = escape(link, quote=True)
    align = "right" if rtl else "left"
    return f"""<!DOCTYPE html>
<html lang="{lang}" dir="{'rtl' if rtl else 'ltr'}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{e['subject']}</title></head>
<body style="margin:0;padding:0;background:{JASMINE};">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{JASMINE};">
<tr><td align="center" style="padding:32px 16px;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:480px;background:#ffffff;border-radius:16px;">
  <tr><td style="padding:28px 32px 8px;font-family:Arial,Helvetica,sans-serif;font-size:22px;color:{GRAPHITE};text-align:{align};" dir="ltr">
    choufly<b style="color:{ZELLIGE_DEEP};">Ad</b>
  </td></tr>
  <tr><td style="padding:8px 32px 0;font-family:Arial,Helvetica,sans-serif;font-size:16px;line-height:1.5;color:{GRAPHITE};text-align:{align};">
    <p style="margin:0 0 12px;">{e['hello']}</p>
    <p style="margin:0 0 24px;">{e['body']}</p>
  </td></tr>
  <tr><td align="center" style="padding:0 32px 24px;">
    <a href="{href}" style="display:inline-block;background:{ZELLIGE};color:{GRAPHITE};font-family:Arial,Helvetica,sans-serif;font-size:16px;font-weight:bold;text-decoration:none;padding:14px 28px;border-radius:999px;">{e['button']}</a>
  </td></tr>
  <tr><td style="padding:0 32px 28px;font-family:Arial,Helvetica,sans-serif;font-size:13px;line-height:1.5;color:{MUTED};text-align:{align};">
    <p style="margin:0 0 8px;">{e['expires']}</p>
    <p style="margin:0;">{e['not_you']}</p>
  </td></tr>
  </table>
</td></tr>
</table>
</body>
</html>
"""
