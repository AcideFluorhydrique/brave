"""把介面字串裡的產品名 Brave 換成 Timid。由 brand-timid.py 放進 grit，編譯每個字串時呼叫。"""
import re

NAME = "Timid"

# 整句換掉（所有語言都用這句）。上游寫的是「付費版、支持 Brave」，這個版本不是。
OVERRIDES = {
    "IDS_MENU_ORIGIN": NAME,
    "IDS_ORIGIN_DESCRIPTION_TITLE": f"{NAME} is an unofficial build of Brave",
    "IDS_ORIGIN_DESCRIPTION_BODY":
        f"{NAME} is built from Brave's open source code with the features above turned off by default. "
        "It is not made, endorsed or supported by Brave Software.",
}

# 講的是 Brave 這家公司或它的伺服器、付費方案，換掉就不是事實。
KEEP_NAME = re.compile(
    r"P3A|USAGE_PING|CRASH_REPORT|DIAGNOSTIC|UMA_OPTIN|WEB_DISCOVERY|BRAVE_ACCOUNT|EMAIL_ALIAS"
    r"|SPONSORED|CHAT_UI|SAFE_BROWSING|PASSPHRASE|PRELOAD_PAGES|SEND_INSIGHTS|IMAGE_DESCRIPTIONS"
    r"|TAKEOVER|COPYRIGHT|COMPANY_NAME|LICENSE|TERMS|PRIVACY_POLICY"
    r"|ORIGIN_(PAYWALL|BUY|ONE_TIME|GET_LOGIN|ACTIVATION|CONTACT|REQUEST|READY|PURCHASE|PROCESSING)"
    r"|BRAVE_ORIGIN|PURCHASE_TITLE_ORIGIN")
KEEP_TEXT = re.compile(
    r"\bto Brave('s)?( servers)?[.,;]?( to |$)|(sent|sends|send|report\w*|statistics|data) to Brave\b"
    r"|Brave('s)? (servers?|mission|team|support team|employees|privacy policy|terms)\b"
    # 這裡的 Brave 是搜尋引擎
    r"|\bsearch (with )?Brave\b|\bBrave search(es)?\b(?! engine)"
    r"|support(ing)? Brave\b|Brave Origin", re.I)
# 「to Brave」也可能只是「匯入到 Brave」這個瀏覽器
MOVES = re.compile(r"\b(import|add|switch|welcome|sign in|signed in|back|default browser|copied|move|moved)\b[^.]*\bto Brave\b", re.I)

SERVICE = (r"Search|AI|Wallet|Rewards|News|Talk|VPN|Vpn|Firewall|Leo|Ads|Private Ads|[Aa]ccount|Translate|Premium|Software|Authors"
           r"|Terms|Community|Support|Creators|Swap|Help Center|Inc|API")
# re.A：日文、中文沒有空格，「Braveを」的假名不能算成同一個單字
PRODUCT = re.compile(rf"\bBrave\b(?!(?:'s)?\s+(?:{SERVICE})\b)", re.A)
SERVICE_USE = re.compile(rf"\bBrave(?:'s)?\s+(?:{SERVICE})\b", re.A)


def rebrand(name, english, text):
    if name in OVERRIDES:
        return OVERRIDES[name]
    if "Brave" not in text:
        return text
    if KEEP_NAME.search(name):
        return text
    if KEEP_TEXT.search(english) and not MOVES.search(english):
        return text
    services = SERVICE_USE.findall(english)
    if services and text != english:
        # 翻譯裡服務名稱的寫法不一定（例如「Brave 搜尋」）。認得出一樣多個才逐一替換，否則整句不動。
        if len(SERVICE_USE.findall(text)) != len(services):
            return text
    return PRODUCT.sub(NAME, text)
